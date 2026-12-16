"""CLI cho pipeline lọc entity và thu nội dung trang từ Brave Search."""

import argparse
import os

from .pipeline import (
    DEFAULT_DOCUMENTS_OUT,
    DEFAULT_ENTITIES_OUT,
    DEFAULT_INPUT,
    DEFAULT_QUERY_ERRORS_OUT,
    DEFAULT_RESULT_COUNT,
    DEFAULT_THRESHOLD,
    run_pipeline,
)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Lọc entity theo popularity_score, tìm tài liệu bằng Brave Search "
            "và tải text từ các URL kết quả."
        )
    )
    parser.add_argument("--input", "--tsv", dest="input_tsv", default=DEFAULT_INPUT,
                        help="TSV entity có popularity_score (mặc định %(default)s).")
    parser.add_argument("--entities-out", default=DEFAULT_ENTITIES_OUT,
                        help="TSV entity đã lọc, giữ metadata (mặc định %(default)s).")
    parser.add_argument("--documents-out", default=DEFAULT_DOCUMENTS_OUT,
                        help="JSONL các cặp entity-document (mặc định %(default)s).")
    parser.add_argument("--query-errors-out", default=DEFAULT_QUERY_ERRORS_OUT,
                        help="TSV ghi các entity Brave query thất bại (mặc định %(default)s).")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD,
                        help="Ngưỡng popularity_score tối thiểu (mặc định %(default)s).")
    parser.add_argument("--count", type=int, default=DEFAULT_RESULT_COUNT,
                        help=f"Số kết quả tối đa cho mỗi entity (1..{DEFAULT_RESULT_COUNT}, "
                             f"mặc định {DEFAULT_RESULT_COUNT}; một request/entity).")
    parser.add_argument("--sleep", type=float, default=1.0,
                        help="Giây nghỉ giữa các request/tải trang (mặc định 1.0).")
    parser.add_argument("--limit", type=int, default=None,
                        help="Giới hạn entity để chạy thử; mặc định xử lý toàn bộ.")
    parser.add_argument("--start", type=int, default=0,
                        help="Chỉ xử lý các thực thể từ chỉ số start trở đi.")

    args = parser.parse_args(argv)

    if not os.path.exists(args.input_tsv):
        parser.error(f"File TSV không tồn tại: {args.input_tsv}")

    run_pipeline(
        input_tsv=args.input_tsv,
        entities_out=args.entities_out,
        documents_out=args.documents_out,
        query_errors_out=args.query_errors_out,
        threshold=args.threshold,
        count=args.count,
        sleep_seconds=args.sleep,
        limit=args.limit,
        start=args.start,
    )


if __name__ == "__main__":
    main()