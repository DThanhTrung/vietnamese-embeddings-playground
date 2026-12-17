"""Điều phối tải và trích nội dung chính cho các kết quả Brave tiếng Việt.

Pipeline đọc JSONL Brave, lọc ngôn ngữ vi, nhóm theo QID, tải các URL theo
từng thực thể, dùng Trafilatura trích nội dung chính và ghi một record JSONL
cho mỗi URL thành công hoặc thất bại. Khi một URL lỗi, ghi lỗi rồi tiếp tục
tải các URL còn lại của cùng thực thể.
"""

import json
import os
import time
from pathlib import Path
from typing import Any

import requests

from .collector import load_vietnamese_results
from .config import (
    DEFAULT_ENTITY_SLEEP_SECONDS,
    DEFAULT_ERRORS,
    DEFAULT_INPUT,
    DEFAULT_OUTPUT,
    DEFAULT_TIMEOUT_SECONDS,
    USER_AGENT,
)
from .content import PageFetchError, fetch_main_content


OUTPUT_FIELDS = (
    "qid", "item_label", "wikititle", "source_url", "final_url",
    "http_status", "error", "title", "text",
)


def _make_output_record(
    source: dict[str, Any],
    final_url: str,
    http_status: int | None,
    error: str,
    title: str,
    text: str,
) -> dict[str, Any]:
    """Tạo record chuẩn, bảo đảm mọi dòng đầu ra có cùng các trường."""
    return {
        "qid": source["qid"],
        "item_label": source.get("item_label", ""),
        "wikititle": source.get("wikititle", ""),
        "source_url": source["source_url"],
        "final_url": final_url,
        "http_status": http_status,
        "error": error,
        "title": title,
        "text": text,
    }


def run_pipeline(
    input_path: str | Path = DEFAULT_INPUT,
    output_path: str | Path = DEFAULT_OUTPUT,
    errors_path: str | Path = DEFAULT_ERRORS,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    sleep_seconds: float = 1.0,
    start: int = 0,
    limit: int | None = None,
    entity_sleep_seconds: float = DEFAULT_ENTITY_SLEEP_SECONDS,
) -> dict[str, int]:
    """Tải URL tiếng Việt và lưu phần nội dung chính; trả thống kê pipeline.

    `start` và `limit` tính theo số QID sau khi lọc ngôn ngữ. Nếu tải URL nào
    bị exception, ghi lỗi cho URL đó rồi tiếp tục URL kế tiếp trong cùng QID.
    Nghỉ `entity_sleep_seconds` giữa các QID để giới hạn tốc độ request.
    """
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds phải lớn hơn 0.")
    if sleep_seconds < 0:
        raise ValueError("sleep_seconds không được âm.")
    if entity_sleep_seconds < 0:
        raise ValueError("entity_sleep_seconds không được âm.")
    if start < 0 or (limit is not None and limit < 0):
        raise ValueError("start và limit không được âm.")

    groups, input_errors, skipped_non_vietnamese = load_vietnamese_results(input_path)
    qids = list(groups)
    selected_qids = qids[start:] if limit is None else qids[start:start + limit]

    for output_file in (output_path, errors_path):
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
    })

    records_written = 0
    pages_fetched = 0
    entity_errors = 0
    url_errors = 0
    with Path(output_path).open("w", encoding="utf-8", newline="\n") as output:
        with Path(errors_path).open("w", encoding="utf-8", newline="\n") as errors:
            for input_error in input_errors:
                errors.write(json.dumps(input_error, ensure_ascii=False) + "\n")

            for entity_index, qid in enumerate(selected_qids, start=1):
                entity_had_error = False
                seen_urls: set[str] = set()
                for source in groups[qid]:
                    source_url = source["source_url"]
                    if source_url in seen_urls:
                        continue
                    seen_urls.add(source_url)
                    fallback_title = str(source.get("title") or "")

                    try:
                        page = fetch_main_content(
                            source_url,
                            fallback_title=fallback_title,
                            session=session,
                            timeout_seconds=timeout_seconds,
                        )
                        pages_fetched += 1
                        record = _make_output_record(
                            source=source,
                            final_url=str(page["final_url"]),
                            http_status=int(page["http_status"]),
                            error="",
                            title=str(page["title"]),
                            text=str(page["text"]),
                        )
                    except Exception as exc:
                        entity_had_error = True
                        url_errors += 1
                        response = getattr(exc, "response", None)
                        http_status = getattr(exc, "http_status", None)
                        if http_status is None and response is not None:
                            http_status = response.status_code
                        final_url = getattr(exc, "final_url", None)
                        if final_url is None and response is not None:
                            final_url = response.url
                        error_message = f"{type(exc).__name__}: {exc}"
                        record = _make_output_record(
                            source=source,
                            final_url=str(final_url or source_url),
                            http_status=http_status,
                            error=error_message,
                            title=fallback_title,
                            text="",
                        )
                        errors.write(json.dumps(record, ensure_ascii=False) + "\n")
                        errors.flush()

                    output.write(json.dumps(record, ensure_ascii=False) + "\n")
                    output.flush()
                    records_written += 1
                    if sleep_seconds:
                        time.sleep(sleep_seconds)

                if entity_had_error:
                    entity_errors += 1
                    print(
                        f"[{entity_index}/{len(selected_qids)}] {qid}: "
                        "hoàn tất, có URL tải lỗi đã được ghi nhận."
                    )
                else:
                    print(f"[{entity_index}/{len(selected_qids)}] {qid}: hoàn tất.")
                if entity_sleep_seconds and entity_index < len(selected_qids):
                    time.sleep(entity_sleep_seconds)

    session.close()

    summary = {
        "eligible_entities": len(groups),
        "processed_entities": len(selected_qids),
        "records_written": records_written,
        "pages_fetched": pages_fetched,
        "entity_errors": entity_errors,
        "url_errors": url_errors,
        "input_errors": len(input_errors),
        "skipped_non_vietnamese": skipped_non_vietnamese,
    }
    print(
        f"Hoàn tất: {pages_fetched} trang tải thành công, "
        f"{records_written} record được ghi, {url_errors} URL lỗi "
        f"trong {entity_errors} entity, "
        f"{len(input_errors)} lỗi dữ liệu đầu vào, "
        f"bỏ qua {skipped_non_vietnamese} kết quả không phải tiếng Việt.\n"
        f"Văn bản: {output_path}\nLỗi: {errors_path}"
    )
    return summary