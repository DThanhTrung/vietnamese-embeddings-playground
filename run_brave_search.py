"""
Entry point ở thư mục CHÍNH, gọi package Brave Search.

Test nhanh 1 thực thể (chạy 1 trang offset=0):

    python run_brave_search.py --limit 1 --last-offset 0

Chạy 3 thực thể, mỗi thực thể offset 0..5:

    python run_brave_search.py --limit 3

Chạy toàn bộ:

    python run_brave_search.py

Xem đầy đủ tham số: python run_brave_search.py --help
"""

import sys

sys.path.insert(0, ".")

from brave_search.run import main as brave_search_main  # noqa: E402

def main() :
    brave_search_main()

if __name__ == "__main__":
    main()