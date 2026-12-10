"""
Bước 3 của pipeline: TÍNH ĐIỂM ĐỘ NỔI TIẾNG.

Chuẩn hoá và gộp điểm theo đúng yêu cầu:

  1. Lấy các chỉ số THÔ (clickstream views, revisions) của mọi thực thể.
  2. Chuẩn hoá THEO QUANTILE về [0, 1] (percentile rank trong toàn tập).
     - quantile giúp đưa về cùng thang 0..1 và không bị ảnh hưởng bởi outlier.
     - KHÔNG dùng bước ln(1+x) nữa (đã bỏ theo yêu cầu).
  3. Cộng tổng CÓ TRỌNG SỐ các phần đã chuẩn hoá.
     - Chỉ dùng 2 thước: views và revisions, mỗi thước trọng số 0.5.
     - distinct_editors không góp vào điểm nhưng vẫn giữ RAW trong CSV.
"""

import bisect

from .config import POPULARITY_WEIGHTS


def quantile_norm(scores: dict) -> dict:
    """
    Chuẩn hoá một dict {item -> giá trị thô} theo QUANTILE (percentile rank) 0..1.

    Trả về {item -> norm} với norm thuộc [0,1]; thiếu dữ liệu nhận 0.
    """
    items = list(scores.keys())

    # Giá trị None coi như -inf để khi xếp hạng nó đứng thấp nhất (norm 0).
    filled = [scores[it] if scores[it] is not None else -float("inf") for it in items]
    ordered = sorted(filled)
    n = len(ordered)
    if n == 0:
        return {}

    norm = {}
    for it, v in zip(items, filled):
        # rank = (số phần tử <= v) / n. -inf -> bisect_right trả 0 -> norm 0.
        rank = bisect.bisect_right(ordered, v)
        norm[it] = rank / n
    return norm


def compute_popularity(records: list) -> list:
    """
    Tính và bổ sung các trường chuẩn hoá + điểm tổng hợp vào mỗi record.

    `records` là list[dict] mỗi dict đã chứa ít nhất:
      - "item"                : QID
      - "clickstream_views"   : int (thô)
      - "revisions"           : int (thô, trong cửa sổ)

    Thường làm việc này DUY NHẤT MỘT LẦN trên toàn bộ dữ liệu (mọi nhóm) để
    percentile của các nhóm là tương đồng nhau và so sánh được.

    Trả về records với các key mới:
      norm_views, norm_revisions, popularity_score.
    """
    # Gom giá trị thô theo ITEM (unique), để mỗi item chỉ được tính rank 1 lần
    # dù có thể xuất hiện ở nhiều dòng (thuộc nhiều nhóm/con trỏ).
    views_raw = {}
    rev_raw = {}
    for r in records:
        views_raw.setdefault(r["item"], r.get("clickstream_views") or 0)
        rev_raw.setdefault(r["item"], r.get("revisions") or 0)

    # Chuẩn hoá quantile cho từng thước.
    norm_views = quantile_norm(views_raw)
    norm_revs = quantile_norm(rev_raw)

    # Gộp có trọng số rồi gắn về từng record.
    w_views = POPULARITY_WEIGHTS["views"]
    w_revs = POPULARITY_WEIGHTS["revisions"]

    for r in records:
        nv = norm_views.get(r["item"], 0.0)
        nr = norm_revs.get(r["item"], 0.0)
        r["norm_views"] = round(nv, 6)
        r["norm_revisions"] = round(nr, 6)
        # Điểm tổng hợp = trọng số * giá trị chuẩn hoá (0..1).
        r["popularity_score"] = round(w_views * nv + w_revs * nr, 6)

    return records