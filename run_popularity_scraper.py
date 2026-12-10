"""
Entry point ở thư mục CHÍNH, gọi pipeline đo độ nổi tiếng.

Pipeline chạy với tham số MẶC ĐỊNH khai báo trong `popularity_scraper/run.py`
(không dùng argparse). Muốn chạy thử nhóm NHỎ thì sửa DEFAULT_GROUPS /
DEFAULT_MAX_ENTITIES ở đầu file đó.

Chạy đơn giản:

    python run_popularity_scraper.py
"""

import sys

sys.path.insert(0, ".")

from popularity_scraper.run import main  # noqa: E402

if __name__ == "__main__":
    main()