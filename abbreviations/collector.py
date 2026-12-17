"""Load Vietnamese entity names, request abbreviations in batches, and save JSONL."""

import csv
import json
import math
import threading
import time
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
    REQUEST_DELAY_SECONDS,
)


def load_entities(
    tsv_path: str | Path = DEFAULT_TSV,
    start: int = 0,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Load unique entities (name + popularity_score) above the minimum score."""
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


def _build_score_map(entities: list[dict[str, Any]]) -> dict[str, float]:
    """Map entity name to its popularity_score for post-processing."""
    return {
        entity["name"]: entity["popularity_score"]
        for entity in entities
    }


def _attach_popularity(
    results: list[dict[str, Any]],
    score_map: dict[str, float],
) -> list[dict[str, Any]]:
    """Add popularity_score to each LLM result after generation."""
    enriched: list[dict[str, Any]] = []
    for result in results:
        enriched_result = dict(result)
        entity_name = enriched_result.get("entity")
        if isinstance(entity_name, str) and entity_name in score_map:
            enriched_result["popularity_score"] = score_map[entity_name]
        enriched.append(enriched_result)
    return enriched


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
) -> int:
    """Generate and write one JSON object per entity to a JSONL output file."""
    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    failed_path = output.with_name(f"{output.stem}.failed.jsonl")

    score_map: dict[str, float] = {}
    if retry_failed:
        pending_batches = _load_failed_batches(failed_path)
        if not pending_batches:
            print(f"Không có batch lỗi trong {failed_path}.")
            return 0
        output_mode = "a"
        batches = [batch["entities"] for batch in pending_batches]
        try:
            score_map = _build_score_map(load_entities(tsv_path))
        except FileNotFoundError:
            print(
                f"Không tìm thấy {tsv_path}; thử lại không kèm popularity_score."
            )
    else:
        entities = load_entities(tsv_path, start=start, limit=limit)
        if not entities:
            print("Không có thực thể nào cần xử lý.")
            return 0
        output_mode = "w"
        score_map = _build_score_map(entities)
        batches = [
            [entity["name"] for entity in entities[offset:offset + batch_size]]
            for offset in range(0, len(entities), batch_size)
        ]

    model_client = client or AbbreviationsClient(api_key=api_key, model=model)
    processed = 0
    failed_batches: list[dict[str, Any]] = []
    with output.open(output_mode, encoding="utf-8", newline="\n") as destination:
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
                results = _attach_popularity(results, score_map)
                for result in results:
                    destination.write(json.dumps(result, ensure_ascii=False) + "\n")
                destination.flush()
                processed += len(batch)
                print(f"Đã xử lý thành công {processed} thực thể.")
            finally:
                if batch_number < len(batches):
                    print(f"Chờ {REQUEST_DELAY_SECONDS} giây trước request tiếp theo.")
                    time.sleep(REQUEST_DELAY_SECONDS)

    if retry_failed:
        _write_failed_batches(failed_path, failed_batches)

    print(f"Đã ghi {processed} kết quả vào {output}.")
    if failed_batches:
        print(f"Còn {len(failed_batches)} batch lỗi trong {failed_path}.")
    return processed
