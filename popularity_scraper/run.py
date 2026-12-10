"""
CLI chạy pipeline đo độ nổi tiếng — dùng tham số MẶC ĐỊNH khai báo sẵn
(không dùng argparse). Muốn đổi, sửa trực tiếp các biến DEFAULT_* bên dưới.

Lưu ý: mặc định mỗi nhóm tới 40.000 thực thể và xử lý hàng chục file
clickstream hàng trăm MB — rất nặng. Nên chạy thử với nhóm nhỏ trước.
"""

import os

from .pipeline import run_pipeline

# ---------------------------------------------------------------------------
# THAM SỐ MẶC ĐỊNH (chỉnh trực tiếp tại đây, không cần CLI flags)
# ---------------------------------------------------------------------------
# Chỉ chạy các nhóm này. None = chạy TẤT CẢ nhóm đã khai báo trong
# wikidata_scraper.config.ENTITY_GROUPS. VD: ["airport", "university"].
DEFAULT_GROUPS = None

# Giới hạn số thực thể/nhóm. None = dùng config (40000/nhóm).
DEFAULT_MAX_ENTITIES = None

# Đường dẫn file ghi kết quả (mặc định data/popularity_entities.tsv).
DEFAULT_OUT_CSV = "data/popularity_entities_vi.tsv"


def main():
    """Chạy pipeline với các tham số mặc định khai báo ở đầu file."""
    # None hiểu là "chạy tất cả nhóm" / "dùng giới hạn từ config".
    run_pipeline(
        out_csv=DEFAULT_OUT_CSV,
        group_names=DEFAULT_GROUPS,
        max_entities=DEFAULT_MAX_ENTITIES,
    )


if __name__ == "__main__":
    main()