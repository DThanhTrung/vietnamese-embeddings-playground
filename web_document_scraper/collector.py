"""Đọc JSONL Brave, chỉ giữ kết quả tiếng Việt và nhóm URL theo QID."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def load_vietnamese_results(
    input_path: str | Path,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]], int]:
    """Đọc nguồn JSONL, lọc `result_language == vi`, nhóm URL theo QID.

    Trả về (groups, input_errors, skipped_non_vietnamese). Lỗi một dòng JSON
    hoặc record thiếu QID/URL được ghi lại để pipeline chính vẫn tiếp tục.
    """
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    input_errors: list[dict[str, Any]] = []
    skipped_non_vietnamese = 0

    with Path(input_path).open("r", encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                input_errors.append({
                    "input_line": line_number,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                })
                continue

            if str(record.get("result_language", "")).strip().lower() != "vi":
                skipped_non_vietnamese += 1
                continue

            qid = str(record.get("qid") or record.get("item") or "").strip()
            source_url = str(record.get("url") or "").strip()
            if not qid or not source_url:
                input_errors.append({
                    "input_line": line_number,
                    "qid": qid,
                    "source_url": source_url,
                    "error_type": "InvalidInputRecord",
                    "error": "Thiếu qid/item hoặc url trong record tiếng Việt.",
                })
                continue

            groups[qid].append({
                **record,
                "qid": qid,
                "source_url": source_url,
                "input_line": line_number,
            })

    return dict(groups), input_errors, skipped_non_vietnamese