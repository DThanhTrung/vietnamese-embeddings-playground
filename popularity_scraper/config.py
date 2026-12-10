"""
Cấu hình cho pipeline đo độ nổi tiếng thực thể.

Toàn bộ các hằng số "vặn được" nằm ở đây để dễ điều chỉnh mà không phải
sửa lung tung trong code. Có 3 phần chính:

  (1) Khoảng thời gian khảo sát — toàn pipeline (revisions, clickstream)
      đều lấy dữ liệu trong đúng khoảng này.
  (2) Dự án Wikipedia / Clickstream — chọn en.wikipedia làm đại diện
      (clickstream en là đầy đủ nhất). Nếu muốn cào tiếng Việt thì đổi
      WIKI_HOST và CLICKSTREAM_PREFIX ở đây.
  (3) Trọng số điểm độ nổi tiếng.
"""

# ---------------------------------------------------------------------------
# (1) KHOẢNG THỜI GIAN KHẢO SÁT
# ---------------------------------------------------------------------------
# Điểm mốc đầu: 1/1/2022.
START_DATE = "2022-01-01"
# Điểm mốc cuối: 31/10/2026 (đã trôi qua đủ xa, clickstream tháng này đã có
# đủ dữ liệu — giúp kết quả tái lập được khi chạy lại).
END_DATE = "2026-11-30"

# ---------------------------------------------------------------------------
# (2) DỰ ÁN WIKIPEDIA / CLICKSTREAM DÙNG ĐỂ ĐO
# ---------------------------------------------------------------------------
# Host Wikipedia cho XTools + MediaWiki Revisions API (dùng article title).
WIKI_HOST = "vi.wikipedia.org"
# Tiền tố tên file clickstream (theo tên dự án). VD: enwiki, viwiki.
CLICKSTREAM_PREFIX = "viwiki"
# Thư mục local chứa các file clickstream ĐÃ TẢI + GIẢI NÉN sẵn (.tsv bản thô).
CLICKSTREAM_DIR = "data/clickstream"
# Thư mục gốc chứa các dump clickstream theo tháng trên dumps.wikimedia.org
# (chỉ dùng khi tải lại — xem download_clickstream.py).
CLICKSTREAM_BASE_URL = "https://dumps.wikimedia.org/other/clickstream"

# ---------------------------------------------------------------------------
# CÀO THỰC THỂ (WIKIDATA)
# ---------------------------------------------------------------------------
# Giới hạn số thực thể mỗi nhóm — quét tối đa bấy nhiêu QID.
MAX_ENTITIES_PER_GROUP = 40000
# Kích thước mỗi trang kết quả SPARQL — giữ nhỏ để không vượt giới hạn 60s.
WIKIDATA_PAGE_SIZE = 40000

# ---------------------------------------------------------------------------
# API NGUỒN NGOÀI
# ---------------------------------------------------------------------------
# Base URL của XTools (đo stats bài viết: watchers, last_edit, bytes...).
XTOOLS_BASE_URL = "https://xtools.wmcloud.org/api"
# MediaWiki chỉ nhận request có User-Agent mô tả; thiếu sẽ bị 403.
# Nên để contact thật của bạn.
USER_AGENT = "vietnamese-embeddings-playground/0.2 (contact: 24020001@vnu.edu.vn)"
# Ngủ giữa các request không nằm trong cùng nhóm (tránh spam rate-limit).
DEFAULT_SLEEP_SECONDS = 1.0

# ---------------------------------------------------------------------------
# (3) ĐIỂM ĐỘ NỔI TIẾNG (COMPOSITE SCORE)
# ---------------------------------------------------------------------------
# Trong văn bản chốt chỉ dùng 2 thước: lượt xem clickstream + revisions.
# Mỗi phần trọng số 0.5 (đã chuẩn hoá quantile). editors vẫn giữ raw, không
# góp vào điểm.
POPULARITY_WEIGHTS = {
    "views": 0.5,       # norm(clickstream views)
    "revisions": 0.5,   # norm(revisions trong cửa sổ)
}

# ---------------------------------------------------------------------------
# CLICKSTREAM — LỌC THEO NGUỒN (type)
# ---------------------------------------------------------------------------
# Clickstream có cột `type`: "link", "external", "other", "search-engine".
# - None      : cộng MỌI loại (tổng lượt truy cập).
# - "search-engine" : chỉ cộng lượt truy cập đến từ công cụ tìm kiếm.
# (Nếu trước đây bạn muốn "lượt tìm kiếm" thì đặt là "search-engine".)
CLICKSTREAM_TYPE_FILTER = None