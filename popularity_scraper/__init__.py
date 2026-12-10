"""
popularity_scraper — Pipeline đo độ nổi tiếng của thực thể.

Gồm:
  - config.py      : hằng số cấu hình (khoảng thời gian, dự án, trọng số...).
  - http.py        : HTTP client dùng chung (MediaWiki, XTools, tải clickstream).
  - wikidata.py    : bước 1 — cào thực thể theo nhóm + map QID -> title Wikipedia.
  - measure.py     : bước 2 — XTools articleinfo, MediaWiki revisions, clickstream.
  - scoring.py     : bước 3 — chuẩn hoá ln+quantile rồi gộp trọng số.
  - pipeline.py    : điều phối toàn bộ + ghi CSV.
  - run.py         : CLI entry point.

Chạy nhanh (thử nhỏ trước):
    python -m popularity_scraper.run --groups airport --max-entities 50
"""

from .pipeline import run_pipeline  # noqa: F401 — tiện dùng ngoài CLI

__all__ = ["run_pipeline"]