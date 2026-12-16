"""Command-line entry point for abbreviation collection."""

import argparse
import os

from .collector import collect_abbreviations
from .config import DEFAULT_BATCH_SIZE, DEFAULT_MODEL, DEFAULT_OUT, DEFAULT_TSV


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Tạo tên viết tắt cho tên thực thể tiếng Việt bằng mô hình chat."
    )
    parser.add_argument("--tsv", default=DEFAULT_TSV, help="File TSV nguồn")
    parser.add_argument("--out", default=DEFAULT_OUT, help="File JSONL đầu ra")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Model OpenRouter")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="Số thực thể gửi trong mỗi request",
    )
    parser.add_argument("--start", type=int, default=0, help="Vị trí bắt đầu, từ 0")
    parser.add_argument("--limit", type=int, help="Số thực thể tối đa cần xử lý")
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        default=False,
        help="Thử lại các batch lỗi đã lưu cạnh file đầu ra",
    )
    args = parser.parse_args(argv)

    if not args.retry_failed and not os.path.exists(args.tsv):
        parser.error(f"File TSV không tồn tại: {args.tsv}")

    collect_abbreviations(
        tsv_path=args.tsv,
        output_path=args.out,
        model=args.model,
        batch_size=args.batch_size,
        start=args.start,
        limit=args.limit,
        retry_failed=args.retry_failed,
    )


if __name__ == "__main__":
    main()
