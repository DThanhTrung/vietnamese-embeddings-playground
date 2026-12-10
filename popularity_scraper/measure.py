"""
Bước 2 của pipeline: LẤY CHỈ SỐ THỊ TRƯỜNG cho từng thực thể.

Ba nguồn dữ liệu, tất cả đều giới hạn trong cửa sổ [START_DATE, END_DATE]:

  (A) XTools ArticleInfo  -> watchers, last_edit, bytes, total revisions
                            (đây là stats TỔNG vòng đời, không phân cửa sổ).
  (B) MediaWiki Revisions -> đếm offline (chạy trong Python, tại client):
                            revisions, distinct_editors, minor_edits
                            trong đúng cửa sổ thời gian.
  (C) Wikipedia Clickstream -> số lượt truy cập mỗi tháng, cộng dồn các
                            file theo tháng trong cửa sổ khảo sát.

Lưu ý quan trọng:
  - ArticleInfo KHÔNG cho revisions theo cửa sổ hay distinct_editors/minor;
    muốn các số đó theo [1/1/2022..31/10/2026] thì phải liệt kê và đếm
    revisions bằng MediaWiki API (hàm measure_revisions bên dưới).
  - Clickstream NHẤT THIẾT phải tổng hợp nhiều file tháng riêng lẻ, không
    có API tổng hợp sẵn → hàm aggregate_clickstream làm việc này.
"""

import re
import urllib.parse
from collections import defaultdict
from pathlib import Path

from .config import (
    CLICKSTREAM_DIR,
    CLICKSTREAM_PREFIX,
    CLICKSTREAM_TYPE_FILTER,
    END_DATE,
    START_DATE,
    WIKI_HOST,
    XTOOLS_BASE_URL,
)
from .http import fetch_json


# ---------------------------------------------------------------------------
# (A) XTOOLS ARTICLEINFO
# ---------------------------------------------------------------------------
def fetch_articleinfo(title: str, host: str = WIKI_HOST) -> dict:
    """
    Gọi XTools page/articleinfo cho một bài viết.

    Trả về dict các trường thô mà XTools cung cấp. Một số trường có thể
    vắng mặt (vd watchers bị ẩn = null), nên hàm luôn thêm đủ key với
    giá trị None để CSV không thiếu cột.

    API:  GET {XTOOLS_BASE}/page/articleinfo/{host}/{title}
    """
    url = f"{XTOOLS_BASE_URL}/page/articleinfo/{host}/{urllib.parse.quote(title, safe='')}"
    try:
        data = fetch_json(url, name=f"articleinfo:{title}")
    except Exception:
        # Không tra cứu được (404/xoá) -> trả về toàn None để pipeline xử lý.
        data = {}

    # Helper đọc một key an toàn, có fallback nhiều tên khả dĩ.
    def _g(*keys):
        for k in keys:
            if k in data:
                return data[k]
        return None

    return {
        "watchers": _g("watchers", "watchers_count"),
        "last_edit": _g("modified_at", "modified_time"),
        "bytes": _g("total_bytes", "bytes", "size"),
        "revisions_total": _g("revisions_count"),
        "created_at": _g("created_at"),
        "page_id": _g("page_id"),
    }


# ---------------------------------------------------------------------------
# (B) MEDIAWIKI REVISIONS API — ĐẾM TRONG CỬA SỔ
# ---------------------------------------------------------------------------
# Revisions API không có "thống kê gộp theo khoảng thời gian", nên chúng ta
# liệt kê từng revision rồi đếm offline. Mỗi request tối đa `MAX_REV` revision,
# nếu nhiều hơn thì dùng tiếp `rvcontinue` để lấy trang kế tiếp.
_MAX_REV = 500


def measure_revisions(title: str, host: str = WIKI_HOST) -> dict:
    """
    Liệt kê và đếm revisions của `title` trong [START_DATE, END_DATE].

    Trả về dict:
      revisions          : tổng số lần chỉnh sửa trong cửa sổ.
      distinct_editors   : số NB tác giả KHÁC NHAU đã sửa trong cửa sổ.
      minor_edits        : số lần chỉnh sửa "minor" trong cửa sổ.

    Cách hoạt động:
      - Gọi w/api.php với prop=revisions, giới hạn theo rvstart/rvend.
      - rvdir=older: duyệt từ revision mới nhất (rvstart=END) về cũ (rvend=START).
      - Với mỗi revision: tăng bộ đếm revisions; nếu `minor` thì tăng minor;
        thu thập `user` vào set để đếm distinct_editors.
      - Duyệt tiếp tục qua rvcontinue cho tới khi hết (không còn key continue).
    """
    api_url = f"https://{host}/w/api.php"
    counts = {
        "revisions": 0,
        "minor_edits": 0,
        "users": set(),
    }

    params = {
        "action": "query",
        "format": "json",
        "prop": "revisions",
        "titles": title,
        "rvprop": "ids|user|timestamp|minor|size",
        "rvstart": f"{END_DATE}T23:59:59Z",  # mốc trên (mới nhất)
        "rvend": f"{START_DATE}T00:00:00Z",   # mốc dưới (cũ nhất)
        "rvdir": "older",                     # duyệt từ mới xuống cũ
        "rvlimit": str(_MAX_REV),
    }

    pages_seen = 0
    while True:
        # Thêm nối tiếp (rvcontinue) nếu còn trang tiếp theo.
        url = api_url + "?" + urllib.parse.urlencode(params)
        data = fetch_json(url, name=f"revisions:{title}")

        # Revisions API trả dạng {query: {pages: {pageid: {revisions: [...]}}}}.
        try:
            pages = data["query"]["pages"]
        except (KeyError, TypeError):
            pages = {}

        for _pageid, page in pages.items():
            for rev in page.get("revisions", []):
                counts["revisions"] += 1
                if rev.get("minor"):
                    counts["minor_edits"] += 1
                user = rev.get("user")
                if user:
                    counts["users"].add(user)
            pages_seen += 1

        # Nếu không còn `continue` -> đã duyệt hết, thoát vòng lặp.
        cont = data.get("continue", {})
        if not cont or "rvcontinue" not in cont:
            break
        params["rvcontinue"] = cont["rvcontinue"]

        # Phòng chống vòng lặp vô hạn nếu API trả trùng trang.
        if pages_seen > 100000:
            break

    return {
        "revisions": counts["revisions"],
        "distinct_editors": len(counts["users"]),
        "minor_edits": counts["minor_edits"],
    }


# ---------------------------------------------------------------------------
# (C) WIKIPEDIA CLICKSTREAM
# ---------------------------------------------------------------------------
def aggregate_clickstream(
    titles: list,
    clickstream_dir: str = None,
    prefix: str = None,
    month_start: str = None,
    month_end: str = None,
) -> dict:
    """
    Cộng dồn số lượt truy cập của các `titles` từ CÁC FILE CLICKSTREAM ĐÃ TẢI
    SẴN trên đĩa (_.tsv bản thô), thay vì stream qua mạng.

    File clickstream chia theo tháng, nằm trong thư mục local
    (mặc định CLICKSTREAM_DIR) dạng:
        clickstream-{prefix}-{YYYY-MM}.tsv

    Hàm này:
      - Tự DÒ các file khớp mẫu `clickstream-{prefix}-*.tsv` trong thư mục
        local -> DẢI THỜI GIAN theo đúng những file đã có trên đĩa (không    
        còn phụ thuộc START/END cứng; với viwiki hiện tại là 2024-08..2026-11);
      - (tuỳ chọn) lọc theo `month_start`/`month_end` dạng "YYYY-MM" nếu muốn
        chỉ xét một đoạn con;
      - chỉ giữ các dòng có `curr` thuộc set `titles` (lọc sớm để tiết kiệm
        bộ nhớ);
      - cộng `count` (tuỳ chọn lọc theo CLICKSTREAM_TYPE_FILTER).

    `titles` cần chuẩn hoá dạng gạch dưới (Clickstream dùng "_" thay khoảng
    trắng). Trả về dict {title -> tổng lượt}.
    """
    clickstream_dir = clickstream_dir or CLICKSTREAM_DIR
    prefix = prefix or CLICKSTREAM_PREFIX

    # Dựng set các title cần theo dõi, dạng gạch dưới để so khớp file.
    want = {t.replace(" ", "_") for t in titles}
    totals = defaultdict(int)

    # Regex nhận diện tên file theo mẫu, tách phần tháng YYYY-MM ra.
    name_re = re.compile(rf"^clickstream-{re.escape(prefix)}-(\d{{4}}-\d{{2}})\.tsv$")

    # Duyệt mọi file .tsv trong thư mục local, sắp theo tháng.
    for path in sorted(Path(clickstream_dir).glob(f"clickstream-{prefix}-*.tsv")):
        m = name_re.match(path.name)
        if not m:
            continue                       # tên không đúng quy ước -> bỏ.
        month = m.group(1)
        # Lọc theo đoạn tháng tuỳ chọn (nếu có).
        if month_start and month < month_start:
            continue
        if month_end and month > month_end:
            continue

        print(f"   [clickstream] đọc {path.name}")
        # Đọc từng dòng file .tsv bản thô (4 cột: prev, curr, type, count).
        # Dùng streaming (encoding + errors thay thế ký tự lỗi) để không
        # nạp cả file vào RAM.
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.rstrip("\n")
                    if not line:
                        continue
                    cols = line.split("\t")
                    if len(cols) < 4:
                        continue
                    _prev, curr, vtype, count_s = cols[0], cols[1], cols[2], cols[3]
                    # Bỏ dòng không thuộc các title ta quan tâm.
                    if curr not in want:
                        continue
                    # Tuỳ chọn: chỉ giữ 1 loại nguồn (vd "search-engine").
                    if CLICKSTREAM_TYPE_FILTER is not None and vtype != CLICKSTREAM_TYPE_FILTER:
                        continue
                    try:
                        totals[curr] += int(count_s)
                    except ValueError:
                        pass  # dòng lỗi định dạng -> bỏ qua.
        except FileNotFoundError:
            print(f"   [clickstream] KHÔNG TÌM THẤY {path} — bỏ qua")
        except Exception as exc:
            print(f"   [clickstream] lỗi khi đọc {path.name}: {exc}")

    return dict(totals)


# ---------------------------------------------------------------------------
# GOM MỌI CHỈ SỐ CHO MỘT THỰC THỂ (TIỆN SỬ DỤNG)
# ---------------------------------------------------------------------------
def measure_entity(qid: str, title: str, views: int = 0) -> dict:
    """
    Gọi XTools articleinfo + MediaWiki revisions để gom hết chỉ số JSON
    về 1 dict phẳng (chỉ chứa kiểu đơn giản, sẵn sàng ghi CSV).

    `views` truyền từ kết quả clickstream (số lượt truy cập đã tổng hợp).

    Một thực thể không có bài Wikipedia về cơ bản đã bị loại ở bước resolve
    title; các trường quy về 0/Nones nếu API không trả về.
    """
    info = fetch_articleinfo(title)
    revs = measure_revisions(title)

    return {
        "wikititle": title,
        "watchers": info.get("watchers"),
        "last_edit": info.get("last_edit"),
        "bytes": info.get("bytes"),
        "revisions_total": info.get("revisions_total"),
        "revisions": revs["revisions"],
        "distinct_editors": revs["distinct_editors"],
        "minor_edits": revs["minor_edits"],
        "clickstream_views": int(views or 0),
    }