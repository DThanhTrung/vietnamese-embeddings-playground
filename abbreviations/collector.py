"""Load Vietnamese entity names, request abbreviations in batches, and save JSONL."""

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
    DEFAULT_BATCH_SIZE,
    DEFAULT_MODEL,
    DEFAULT_OUT,
    DEFAULT_TSV,
    BATCH_TIMEOUT_SECONDS,
    MIN_POPULARITY_SCORE,
    OVERLAP_THRESHOLD,
    REQUEST_DELAY_SECONDS,
)

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


def is_latin_alias(text: str) -> bool:
    """True nếu alias chỉ chứa ký tự Latin (có dấu/tiếng Việt vẫn tính là Latin)."""
    for ch in text:
        if not ch.isalpha():
            continue
        base = "".join(
            c for c in unicodedata.normalize("NFD", ch)
            if not unicodedata.combining(c)
        )
        if not base:
            continue
        if not all(ord(c) < 0x250 for c in base):
            return False
    return True


def split_words(text: str) -> list[str]:
    """Tách text thành các từ, giữ nguyên chữ hoa / dấu tiếng Việt."""
    return _WORD_RE.findall(text)


def overlap_score(entity_name: str, alias: str) -> float:
    """Tỉ lệ từ của alias nằm trong tên thực thể (trong [0, 1])."""
    name_words = set(split_words(entity_name))
    alias_words = split_words(alias)
    if not alias_words:
        return 0.0
    shared = sum(1 for w in alias_words if w in name_words)
    return shared / len(alias_words)


def contains_entity_name(entity_name: str, alias: str) -> bool:
    """True nếu alias chứa TOÀN BỘ các từ của tên thực thể (bao trọn tên)."""
    name_words = set(split_words(entity_name))
    alias_words = set(split_words(alias))
    return bool(name_words) and name_words.issubset(alias_words)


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

    entities: list[dict[str, Any]] = []
    seen: set[str] = set()
    with Path(tsv_path).open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, delimiter="\t")
        required_columns = {"wikititle", "popularity_score"}
        if reader.fieldnames is None or not required_columns.issubset(reader.fieldnames):
            raise ValueError(
                "TSV phải có cột 'wikititle' và 'popularity_score'"
            )

        for row in reader:
            try:
                popularity_score = float(row.get("popularity_score", ""))
            except (TypeError, ValueError):
                continue
            if not math.isfinite(popularity_score) or popularity_score < MIN_POPULARITY_SCORE:
                continue

            entity_name = row.get("wikititle", "").strip()
            if not entity_name or entity_name in seen:
                continue
            seen.add(entity_name)

            entities.append({
                "name": entity_name,
                "qid": row.get("item", ""),
                "group": row.get("group", ""),
                "popularity_score": popularity_score,
            })

    return entities[start:] if limit is None else entities[start:start + limit]


def _generate_batch_with_timeout(
    client: AbbreviationsClient,
    batch: list[str],
) -> list[dict[str, Any]]:
    """Run one request with a hard wait limit, without blocking later batches."""
    completed = threading.Event()
    outcome: dict[str, Any] = {}

    def generate() -> None:
        try:
            outcome["results"] = client.generate_batch(batch)
        except Exception as error:
            outcome["error"] = error
        finally:
            completed.set()

    threading.Thread(target=generate, daemon=True).start()
    if not completed.wait(BATCH_TIMEOUT_SECONDS):
        raise TimeoutError(f"Batch vượt quá {BATCH_TIMEOUT_SECONDS} giây")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["results"]


def _write_failed_batches(path: Path, batches: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as destination:
        for batch in batches:
            destination.write(json.dumps(batch, ensure_ascii=False) + "\n")


def _load_failed_batches(path: Path) -> list[dict[str, Any]]:
    batches: list[dict[str, Any]] = []
    if not path.exists():
        return batches
    with path.open("r", encoding="utf-8") as source:
        for line in source:
            try:
                batch = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (
                isinstance(batch, dict)
                and isinstance(batch.get("entities"), list)
                and all(isinstance(entity, str) for entity in batch["entities"])
            ):
                batches.append(batch)
    return batches


def _build_metadata_map(entities: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Map entity name to its metadata (qid, group, popularity_score)."""
    return {
        entity["name"]: {
            "qid": entity.get("qid", ""),
            "group": entity.get("group", ""),
            "popularity_score": entity.get("popularity_score"),
        }
        for entity in entities
    }


def _attach_metadata(
    results: list[dict[str, Any]],
    metadata_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Add qid, group, popularity_score to each LLM result after generation."""
    enriched: list[dict[str, Any]] = []
    for result in results:
        enriched_result = dict(result)
        entity_name = enriched_result.get("entity")
        metadata = metadata_map.get(entity_name) if isinstance(entity_name, str) else None
        if metadata is not None:
            enriched_result["popularity_score"] = metadata["popularity_score"]
            enriched_result["qid"] = metadata["qid"]
            enriched_result["group"] = metadata["group"]
        enriched.append(enriched_result)
    return enriched


def postprocess_result(
    result: dict[str, Any],
    overlap_threshold: float = OVERLAP_THRESHOLD,
) -> dict[str, Any] | None:
    """Apply the 3-step alias filter to one record.

    Steps (mirrors run_assess_alias_ranking.filter_and_build_cases):
      1. keep only Latin-script aliases;
      2. require min(overlap_score) over the remaining aliases < threshold;
      3. reject when the best (lowest-overlap) alias contains every word of
         the entity name.

    Returns the record with filtered aliases, or None if the entity fails.
    """
    entity_name = result.get("entity")
    aliases = result.get("aliases") or []
    if not isinstance(entity_name, str) or not aliases:
        return None

    latin_aliases = [a for a in aliases if isinstance(a, str) and is_latin_alias(a)]
    if not latin_aliases:
        return None

    scored = [(overlap_score(entity_name, a), a) for a in latin_aliases]
    min_score = min(score for score, _ in scored)
    best_alias = next(a for score, a in scored if score == min_score)

    if min_score >= overlap_threshold:
        return None
    if contains_entity_name(entity_name, best_alias):
        return None

    return {**result, "aliases": latin_aliases}


def postprocess_results(
    results: list[dict[str, Any]],
    overlap_threshold: float = OVERLAP_THRESHOLD,
) -> list[dict[str, Any]]:
    """Filter records and sort them by popularity_score descending."""
    kept = [
        filtered
        for filtered in (postprocess_result(r, overlap_threshold) for r in results)
        if filtered is not None
    ]
    kept.sort(key=lambda record: record.get("popularity_score") or 0.0, reverse=True)
    return kept


def _read_existing_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8") as source:
        for line in source:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records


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
) -> int:
    """Generate abbreviations for entities, then post-process and write JSONL."""
    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    failed_path = output.with_name(f"{output.stem}.failed.jsonl")

    metadata_map: dict[str, dict[str, Any]] = {}
    existing_records: list[dict[str, Any]] = []
    if retry_failed:
        pending_batches = _load_failed_batches(failed_path)
        if not pending_batches:
            print(f"Không có batch lỗi trong {failed_path}.")
            return 0
        batches = [batch["entities"] for batch in pending_batches]
        existing_records = _read_existing_records(output)
        try:
            metadata_map = _build_metadata_map(load_entities(tsv_path))
        except FileNotFoundError:
            print(
                f"Không tìm thấy {tsv_path}; thử lại không kèm qid/group/popularity_score."
            )
    else:
        entities = load_entities(tsv_path, start=start, limit=limit)
        if not entities:
            print("Không có thực thể nào cần xử lý.")
            return 0
        metadata_map = _build_metadata_map(entities)
        batches = [
            [entity["name"] for entity in entities[offset:offset + batch_size]]
            for offset in range(0, len(entities), batch_size)
        ]

    model_client = client or AbbreviationsClient(api_key=api_key, model=model)
    processed = 0
    new_records: list[dict[str, Any]] = []
    failed_batches: list[dict[str, Any]] = []
    for batch_number, batch in enumerate(batches, start=1):
        try:
            results = _generate_batch_with_timeout(model_client, batch)
        except Exception as error:
            failed_batches.append({
                "batch": batch_number,
                "entities": batch,
                "error": f"{type(error).__name__}: {error}",
            })
            if not retry_failed:
                with failed_path.open("a", encoding="utf-8", newline="\n") as failures:
                    failures.write(
                        json.dumps(failed_batches[-1], ensure_ascii=False) + "\n"
                    )
                    failures.flush()
            print(
                f"Bỏ qua batch {batch_number}/{len(batches)} "
                f"({type(error).__name__}); đã lưu để thử lại."
            )
        else:
            new_records.extend(_attach_metadata(results, metadata_map))
            processed += len(batch)
            print(f"Đã xử lý thành công {processed} thực thể.")
        finally:
            if batch_number < len(batches):
                print(f"Chờ {REQUEST_DELAY_SECONDS} giây trước request tiếp theo.")
                time.sleep(REQUEST_DELAY_SECONDS)

    final_records = postprocess_results(
        existing_records + new_records, overlap_threshold
    )
    with output.open("w", encoding="utf-8", newline="\n") as destination:
        for record in final_records:
            destination.write(json.dumps(record, ensure_ascii=False) + "\n")

    if retry_failed:
        _write_failed_batches(failed_path, failed_batches)

    print(f"Đã ghi {len(final_records)} kết quả vào {output}.")
    if failed_batches:
        print(f"Còn {len(failed_batches)} batch lỗi trong {failed_path}.")
    return processed
