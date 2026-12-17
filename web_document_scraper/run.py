"""CLI chạy pipeline tải nội dung từ danh sách URL Brave Search."""

import argparse
from pathlib import Path

from .config import (
    DEFAULT_ENTITY_SLEEP_SECONDS,
    DEFAULT_ERRORS,
    DEFAULT_INPUT,
    DEFAULT_OUTPUT,
    DEFAULT_TIMEOUT_SECONDS,
)
from .pipeline import run_pipeline


def main(argv: list[str] | None = None) -> None:
    """Đọc tùy chọn CLI, xác nhận file đầu vào và khởi chạy pipeline."""
    parser = argparse.ArgumentParser(
        description=(
            "Tải các URL Brave có result_language=vi và lưu toàn bộ text "
            "hiển thị theo từng record JSONL."
        )
    )
    parser.add_argument("--input", default=DEFAULT_INPUT, help="JSONL kết quả Brave nguồn.")
    parser.add_argument("--out", default=DEFAULT_OUTPUT, help="JSONL record text đầu ra.")
    parser.add_argument("--errors-out", default=DEFAULT_ERRORS, help="JSONL lỗi tải/đọc.")
    parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Timeout HTTP theo giây (mặc định {DEFAULT_TIMEOUT_SECONDS}).",
    )
    parser.add_argument("--sleep", type=float, default=1.0, help="Khoảng nghỉ giữa các URL.")
    parser.add_argument(
        "--entity-sleep",
        type=float,
        default=DEFAULT_ENTITY_SLEEP_SECONDS,
        help=f"Khoảng nghỉ giữa các thực thể (mặc định {DEFAULT_ENTITY_SLEEP_SECONDS} giây).",
    )
    parser.add_argument("--start", type=int, default=0, help="QID bắt đầu, chỉ số từ 0.")
    parser.add_argument("--limit", type=int, help="Số QID tối đa; mặc định xử lý toàn bộ.")
    args = parser.parse_args(argv)

    if not Path(args.input).is_file():
        parser.error(f"File JSONL không tồn tại: {args.input}")

    run_pipeline(
        input_path=args.input,
        output_path=args.out,
        errors_path=args.errors_out,
        timeout_seconds=args.timeout,
        sleep_seconds=args.sleep,
        start=args.start,
        limit=args.limit,
        entity_sleep_seconds=args.entity_sleep,
    )


if __name__ == "__main__":
    main()