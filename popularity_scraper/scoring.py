"""
Bước 6 của pipeline: TÍNH ĐIỂM ĐỘ NỔI TIẾNG.

Chuẩn hoá và gộp điểm theo đúng yêu cầu:

    1. Lấy các chỉ số THÔ (clickstream views, Wikidata statements) của mọi thực thể.
  2. Chuẩn hoá THEO QUANTILE về [0, 1] (percentile rank trong toàn tập).
     - quantile giúp đưa về cùng thang 0..1 và không bị ảnh hưởng bởi outlier.
     - KHÔNG dùng bước ln(1+x) nữa (đã bỏ theo yêu cầu).
  3. Cộng tổng CÓ TRỌNG SỐ các phần đã chuẩn hoá.
        - Chỉ dùng 2 thước: views và statements, mỗi thước trọng số 0.5.
"""

import bisect

from .config import POPULARITY_WEIGHTS


def quantile_norm(scores: dict) -> dict:
    """
    Chuẩn hoá một dict {item -> giá trị thô} theo QUANTILE (percentile rank) 0..1.

    Trả về {item -> norm} với norm thuộc [0,1]; thiếu dữ liệu nhận 0.
    """
    items = list(scores.keys())

    # Loại dữ liệu thiếu khỏi phân phối; thiếu dữ liệu luôn nhận norm 0.
    valid_items = [it for it in items if scores[it] is not None]
    ordered = sorted(scores[it] for it in valid_items)
    n = len(ordered)
    if n == 0:
        return {it: 0.0 for it in items}

    norm = {it: 0.0 for it in items if scores[it] is None}
    for it in valid_items:
        v = scores[it]
        # rank = (số phần tử hợp lệ <= v) / số phần tử hợp lệ.
        norm[it] = bisect.bisect_right(ordered, v) / n
    return norm


def compute_popularity(records: list) -> list:
    """
    Tính và bổ sung các trường chuẩn hoá + điểm tổng hợp vào mỗi record.

    `records` là list[dict] mỗi dict đã chứa ít nhất:
      - "item"                : QID
            - "clickstream_views"   : int (thô)
            - "wikibase_statements" : int (thô)

    Thường làm việc này DUY NHẤT MỘT LẦN trên toàn bộ dữ liệu (mọi nhóm) để
    percentile của các nhóm là tương đồng nhau và so sánh được.

    Trả về records với các key mới:
    norm_views, norm_statements, popularity_score.
    """
    # Gom giá trị thô theo ITEM (unique), để mỗi item chỉ được tính rank 1 lần
    # dù có thể xuất hiện ở nhiều dòng (thuộc nhiều nhóm/con trỏ).
    views_raw = {}
    statements_raw = {}
    for r in records:
        views_raw.setdefault(r["item"], _to_number(r.get("clickstream_views")))
        statements_raw.setdefault(r["item"], _to_number(r.get("wikibase_statements")))

    # Chuẩn hoá quantile cho từng thước.
    norm_views = quantile_norm(views_raw)
    norm_statements = quantile_norm(statements_raw)

    # Gộp có trọng số rồi gắn về từng record.
    w_views = POPULARITY_WEIGHTS["views"]
    w_statements = POPULARITY_WEIGHTS["statements"]

    for r in records:
        nv = norm_views.get(r["item"], 0.0)
        ns = norm_statements.get(r["item"], 0.0)
        r["norm_views"] = round(nv, 6)
        r["norm_statements"] = round(ns, 6)
        # Điểm tổng hợp = trọng số * giá trị chuẩn hoá (0..1).
        r["popularity_score"] = round(w_views * nv + w_statements * ns, 6)

    return records


def _to_number(value):
    """Chuyển số đếm (kể cả giá trị đọc từ TSV) sang int; dữ liệu thiếu -> None."""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None