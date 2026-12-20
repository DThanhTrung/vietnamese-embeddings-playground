"""Load Vietnamese entities, ask a chat model for alternatives, refine, save JSONL."""

import csv
import json
import math
import re
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any

from .client import AbbreviationsClient
from .config import (
    BATCH_TIMEOUT_SECONDS,
    DEFAULT_BATCH_SIZE,
    DEFAULT_MODEL,
    DEFAULT_OUT,
    DEFAULT_TSV,
    MIN_POPULARITY_SCORE,
    OVERLAP_THRESHOLD,
    REFINE_BATCH_SIZE,
    REFINE_DEFAULT_MODEL,
    REFINE_SYSTEM_PROMPT,
    REQUEST_DELAY_SECONDS,
)

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


# ---------------------------------------------------------------------------
# Alias filters
# ---------------------------------------------------------------------------
def is_latin_alias(text: str) -> bool:
    """True nếu alias chỉ chứa ký tự Latin (có dấu/tiếng Việt vẫn tính là Latin)."""
    for ch in text:
        if not ch.isalpha():
            continue
        base = "".join(
            c for c in unicodedata.normalize("NFD", ch)
            if not unicodedata.combining(c)
        )
        if base and not all(ord(c) < 0x250 for c in base):
            return False
    return True


def split_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)


def overlap_score(entity_name: str, alias: str) -> float:
    """Tỉ lệ từ của alias nằm trong tên thực thể (trong [0, 1])."""
    name_words = set(split_words(entity_name))
    alias_words = split_words(alias)
    if not alias_words:
        return 0.0
    return sum(1 for w in alias_words if w in name_words) / len(alias_words)


def contains_entity_name(entity_name: str, alias: str) -> bool:
    """True nếu alias chứa TOÀN BỘ các từ của tên thực thể."""
    name_words = set(split_words(entity_name))
    alias_words = set(split_words(alias))
    return bool(name_words) and name_words.issubset(alias_words)


def filter_aliases(
    entity_name: str,
    aliases: list[str],
    overlap_threshold: float = OVERLAP_THRESHOLD,
) -> list[str]:
    """Giữ alias Latin, overlap < threshold và không bao trọn tên thực thể."""
    return [
        alias
        for alias in aliases
        if isinstance(alias, str)
        and is_latin_alias(alias)
        and overlap_score(entity_name, alias) < overlap_threshold
        and not contains_entity_name(entity_name, alias)
    ]


def postprocess_results(
    results: list[dict[str, Any]],
    overlap_threshold: float = OVERLAP_THRESHOLD,
) -> list[dict[str, Any]]:
    """Lọc alias từng bản ghi, bỏ thực thể không còn alias, sắp popularity giảm dần."""
    kept: list[dict[str, Any]] = []
    for record in results:
        entity_name = record.get("entity")
        aliases = record.get("aliases") or []
        if not isinstance(entity_name, str) or not aliases:
            continue
        filtered = filter_aliases(entity_name, aliases, overlap_threshold)
        if filtered:
            kept.append({**record, "aliases": filtered})
    kept.sort(key=lambda r: r.get("popularity_score") or 0.0, reverse=True)
    return kept


# ---------------------------------------------------------------------------
# Loading / saving
# ---------------------------------------------------------------------------
def load_entity_rows(tsv_path: str | Path = DEFAULT_TSV) -> list[dict[str, Any]]:
    """Đọc toàn bộ dòng entity từ TSV, giữ nguyên mọi trường (kể cả popularity_score)."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    with Path(tsv_path).open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, delimiter="\t")
        required = {"wikititle", "popularity_score"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("TSV phải có cột 'wikititle' và 'popularity_score'")

        for row in reader:
            try:
                score = float(row.get("popularity_score", ""))
            except (TypeError, ValueError):
                continue
            if not math.isfinite(score):
                continue

            name = (row.get("wikititle") or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)

            record: dict[str, Any] = dict(row)
            record["name"] = name
            record["qid"] = row.get("item", "")
            record["group"] = row.get("group", "")
            record["popularity_score"] = score
            rows.append(record)
    return rows


def load_entities(
    tsv_path: str | Path = DEFAULT_TSV,
    start: int = 0,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Load unique entities (name, qid, group, popularity_score) above the minimum score."""
    if start < 0:
        raise ValueError("start phải lớn hơn hoặc bằng 0")
    if limit is not None and limit < 0:
        raise ValueError("limit phải lớn hơn hoặc bằng 0")

    entities = [
        row for row in load_entity_rows(tsv_path)
        if row["popularity_score"] >= MIN_POPULARITY_SCORE
    ]
    return entities[start:] if limit is None else entities[start:start + limit]


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    source = Path(path)
    if not source.exists():
        return records
    with source.open("r", encoding="utf-8") as file:
        for line in file:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records


def write_jsonl(path: str | Path, records: list[dict[str, Any]]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_failed_batches(path: Path) -> list[dict[str, Any]]:
    return [
        batch
        for batch in read_jsonl(path)
        if isinstance(batch.get("entities"), list)
        and all(isinstance(e, str) for e in batch["entities"])
    ]


# ---------------------------------------------------------------------------
# Batch runner
# ---------------------------------------------------------------------------
def run_batch_with_timeout(
    call: Any,
) -> list[dict[str, Any]]:
    """Chạy một request với thời hạn tối đa, không chặn các batch sau."""
    completed = threading.Event()
    outcome: dict[str, Any] = {}

    def worker() -> None:
        try:
            outcome["results"] = call()
        except Exception as error:  # noqa: BLE001
            outcome["error"] = error
        finally:
            completed.set()

    threading.Thread(target=worker, daemon=True).start()
    if not completed.wait(BATCH_TIMEOUT_SECONDS):
        raise TimeoutError(f"Batch vượt quá {BATCH_TIMEOUT_SECONDS} giây")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["results"]


def run_batches(
    batches: list[list[dict[str, Any]]],
    call: Any,
    failed_path: Path,
    retry_failed: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Gọi `call` theo batch, ghi batch lỗi vào `failed_path` khi không phải retry."""
    results: list[dict[str, Any]] = []
    failed_batches: list[dict[str, Any]] = []
    processed = 0
    for batch_number, batch in enumerate(batches, start=1):
        try:
            batch_results = run_batch_with_timeout(lambda b=batch: call(b))
        except Exception as error:  # noqa: BLE001
            failed = {
                "batch": batch_number,
                "entities": [item["entity"] for item in batch],
                "error": f"{type(error).__name__}: {error}",
            }
            failed_batches.append(failed)
            if not retry_failed:
                with failed_path.open("a", encoding="utf-8", newline="\n") as file:
                    file.write(json.dumps(failed, ensure_ascii=False) + "\n")
            print(
                f"Bỏ qua batch {batch_number}/{len(batches)} "
                f"({type(error).__name__}); đã lưu để thử lại."
            )
        else:
            results.extend(batch_results)
            processed += len(batch)
            print(f"Đã xử lý thành công {processed} thực thể.")
        finally:
            if batch_number < len(batches):
                print(f"Chờ {REQUEST_DELAY_SECONDS} giây trước request tiếp theo.")
                time.sleep(REQUEST_DELAY_SECONDS)
    return results, failed_batches, processed


# ---------------------------------------------------------------------------
# Model steps
# ---------------------------------------------------------------------------
def refine_response(
    content: str | None,
    expected_entities: list[str],
    allowed_aliases: dict[str, list[str]],
) -> list[dict[str, Any]]:
    """Kiểm tra phản hồi tinh chỉnh: chỉ chấp nhận alias có trong danh sách đầu vào."""
    if not content:
        raise ValueError("Mô hình trả về nội dung rỗng")
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Phản hồi mô hình không phải JSON hợp lệ") from error
    if not isinstance(payload, dict) or set(payload) != {"results"}:
        raise ValueError("JSON phải có đúng một khóa 'results'")
    results = payload["results"]
    if not isinstance(results, list) or len(results) != len(expected_entities):
        raise ValueError("Số kết quả không khớp số thực thể trong batch")

    normalized: list[dict[str, Any]] = []
    for index, (result, expected) in enumerate(zip(results, expected_entities)):
        if not isinstance(result, dict) or set(result) != {"entity", "aliases"}:
            raise ValueError(f"Kết quả thứ {index + 1} không đúng cấu trúc")
        if result["entity"] != expected:
            raise ValueError(f"Thực thể thứ {index + 1} không khớp với đầu vào")
        aliases = result["aliases"]
        if not isinstance(aliases, list) or any(not isinstance(a, str) for a in aliases):
            raise ValueError(f"Danh sách tên thay thế thứ {index + 1} không hợp lệ")

        allowed = {a.strip() for a in allowed_aliases[expected]}
        unique: list[str] = []
        seen: set[str] = set()
        for alias in aliases:
            alias = alias.strip()
            if alias and alias != expected and alias in allowed and alias not in seen:
                seen.add(alias)
                unique.append(alias)
        normalized.append({"entity": expected, "aliases": unique})
    return normalized


def refine_batch(
    client: AbbreviationsClient,
    pairs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    expected = [pair["entity"] for pair in pairs]
    allowed = {pair["entity"]: list(pair["aliases"]) for pair in pairs}
    response = client.client.chat.completions.create(
        model=client.model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": REFINE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Hãy xem xét và tinh chỉnh danh sách tên gọi khác "
                "cho các thực thể sau. Trả về kết quả theo đúng định dạng JSON "
                "yêu cầu:\n" + json.dumps(pairs, ensure_ascii=False),
            },
        ],
    )
    return refine_response(response.choices[0].message.content, expected, allowed)


def _metadata_fields(rows: list[dict[str, Any]]) -> list[str]:
    """Các trường metadata cần ánh xạ từ dòng TSV sang bản ghi cuối."""
    fields = ["qid", "group", "popularity_score"]
    if rows:
        for key in rows[0]:
            if key not in fields and key not in {
                "name", "wikititle", "item", "entity", "aliases"
            }:
                fields.append(key)
    return fields


def _attach_metadata(
    results: list[dict[str, Any]],
    metadata: dict[str, dict[str, Any]],
    metadata_fields: list[str],
) -> list[dict[str, Any]]:
    """Ánh xạ nguyên các trường metadata (qid, group, popularity_score...) vào bản ghi."""
    enriched: list[dict[str, Any]] = []
    for result in results:
        entity_name = result.get("entity")
        source = metadata.get(entity_name) if isinstance(entity_name, str) else None
        record = {"entity": entity_name, "aliases": list(result.get("aliases") or [])}
        if source is not None:
            for field in metadata_fields:
                if field in source:
                    record[field] = source[field]
        enriched.append(record)
    return enriched


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
def collect_abbreviations(
    tsv_path: str | Path = DEFAULT_TSV,
    output_path: str | Path = DEFAULT_OUT,
    model: str = DEFAULT_MODEL,
    batch_size: int = DEFAULT_BATCH_SIZE,
    start: int = 0,
    limit: int | None = None,
    api_key: str | None = None,
    client: AbbreviationsClient | None = None,
    retry_failed: bool = False,
    overlap_threshold: float = OVERLAP_THRESHOLD,
    refine_model: str = REFINE_DEFAULT_MODEL,
    refine_batch_size: int = REFINE_BATCH_SIZE,
) -> int:
    """Generate aliases -> post-process -> refine -> write JSONL."""
    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0")

    output = Path(output_path)
    failed_path = output.with_name(f"{output.stem}.failed.jsonl")

    existing_records: list[dict[str, Any]] = []
    metadata: dict[str, dict[str, Any]] = {}
    metadata_fields: list[str] = []

    if retry_failed:
        pending = load_failed_batches(failed_path)
        if not pending:
            print(f"Không có batch lỗi trong {failed_path}.")
            return 0
        batches = [[{"entity": name} for name in b["entities"]] for b in pending]
        existing_records = read_jsonl(output)
        try:
            rows = load_entity_rows(tsv_path)
        except FileNotFoundError:
            rows = []
            print(f"Không tìm thấy {tsv_path}; thử lại không kèm metadata.")
        metadata = {row["name"]: row for row in rows}
        metadata_fields = _metadata_fields(rows)
    else:
        entities = load_entities(tsv_path, start=start, limit=limit)
        if not entities:
            print("Không có thực thể nào cần xử lý.")
            return 0
        metadata = {e["name"]: e for e in entities}
        metadata_fields = _metadata_fields(entities)
        batches = [
            [{"entity": e["name"]} for e in entities[offset:offset + batch_size]]
            for offset in range(0, len(entities), batch_size)
        ]

    model_client = client or AbbreviationsClient(api_key=api_key, model=model)
    results, failed_batches, processed = run_batches(
        batches,
        lambda batch: model_client.generate_batch([b["entity"] for b in batch]),
        failed_path,
        retry_failed,
    )

    collected = postprocess_results(
        existing_records + _attach_metadata(results, metadata, metadata_fields),
        overlap_threshold,
    )

    # Refine step: review the collected aliases with a stronger model.
    if collected:
        print(f"Bắt đầu tinh chỉnh {len(collected)} thực thể.")
        refine_client = AbbreviationsClient(api_key=api_key, model=refine_model)
        refine_batches = [
            [
                {"entity": r["entity"], "aliases": list(r["aliases"])}
                for r in collected[offset:offset + refine_batch_size]
            ]
            for offset in range(0, len(collected), refine_batch_size)
        ]
        refined, refine_failed, _ = run_batches(
            refine_batches,
            lambda batch: refine_batch(refine_client, batch),
            failed_path,
            retry_failed=False,
        )
        refined_by_entity = {r["entity"]: r for r in refined}
        collected = [
            refined_by_entity.get(record["entity"], record)
            for record in collected
        ]
        # Bước ánh xạ trường: gắn lại nguyên vẹn popularity_score, qid, group...
        # vào bản ghi cuối (phòng khi bước refine làm mất/ thay đổi metadata).
        collected = [
            _attach_metadata([record], metadata, metadata_fields)[0]
            for record in collected
        ]
        collected = postprocess_results(collected, overlap_threshold)
        failed_batches.extend(refine_failed)

    write_jsonl(output, collected)

    if retry_failed:
        write_jsonl(failed_path, failed_batches)

    print(f"Đã ghi {len(collected)} kết quả vào {output}.")
    if failed_batches:
        print(f"Còn {len(failed_batches)} batch lỗi trong {failed_path}.")
    return processed
