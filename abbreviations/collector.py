"""Load Vietnamese entity names, request abbreviations in batches, and save JSONL."""

import csv
import json
import math
from pathlib import Path

from .client import AbbreviationsClient
from .config import (
    DEFAULT_BATCH_SIZE,
    DEFAULT_MODEL,
    DEFAULT_OUT,
    DEFAULT_TSV,
    MIN_POPULARITY_SCORE,
)


def load_entities(
    tsv_path: str | Path = DEFAULT_TSV,
    start: int = 0,
    limit: int | None = None,
) -> list[str]:
    """Load unique titles whose popularity score meets the configured minimum."""
    if start < 0:
        raise ValueError("start phải lớn hơn hoặc bằng 0")
    if limit is not None and limit < 0:
        raise ValueError("limit phải lớn hơn hoặc bằng 0")

    entities: list[str] = []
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

            entity = (row.get("wikititle") or "").strip()
            if not entity or entity in seen:
                continue
            seen.add(entity)
            entities.append(entity)

    return entities[start:] if limit is None else entities[start:start + limit]


def collect_abbreviations(
    tsv_path: str | Path = DEFAULT_TSV,
    output_path: str | Path = DEFAULT_OUT,
    model: str = DEFAULT_MODEL,
    batch_size: int = DEFAULT_BATCH_SIZE,
    start: int = 0,
    limit: int | None = None,
    api_key: str | None = None,
    client: AbbreviationsClient | None = None,
) -> int:
    """Generate and write one JSON object per entity to a JSONL output file."""
    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0")

    entities = load_entities(tsv_path, start=start, limit=limit)
    if not entities:
        print("Không có thực thể nào cần xử lý.")
        return 0

    model_client = client or AbbreviationsClient(api_key=api_key, model=model)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    processed = 0
    with output.open("w", encoding="utf-8", newline="\n") as destination:
        for offset in range(0, len(entities), batch_size):
            batch = entities[offset:offset + batch_size]
            results = model_client.generate_batch(batch)
            for result in results:
                destination.write(json.dumps(result, ensure_ascii=False) + "\n")
            destination.flush()
            processed += len(batch)
            print(f"Đã xử lý {processed}/{len(entities)} thực thể.")

    print(f"Đã ghi {processed} kết quả vào {output}.")
    return processed
