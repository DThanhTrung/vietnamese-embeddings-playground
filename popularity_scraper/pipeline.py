"""
Pipeline tổng thể (điều phối) + ghi CSV.

Quy trình đầy đủ:

  1. Cào thực thể theo nhóm (Wikidata) -> (qid, itemLabel, nhóm).
  2. Map QID -> title Wikipedia (en) để XTools/Clickstream nhận diện.
  3. Gộp Clickstream theo tháng -> {title: tổng lượt truy cập}.
  4. Với mỗi thực thể có bài: gọi XTools ArticleInfo + MediaWiki Revisions
     -> gom các chỉ số THÔ.
  5. Chuẩn hoá quantile + gộp trọng số -> `popularity_score`.
  6. Lấy số `wikibase:statements` của thực thể theo từng lô.
  7. Ghi CSV với đủ trường RAW (phục vụ trực quan/báo cáo) + trường chuẩn
     hoá + điểm tổng hợp.

Mọi trường thô đều được GIỮ NGUYÊN trong CSV; trường tổng hợp là các cột
`norm_*` và `popularity_score`.
"""

import csv
import os
import re

from wikidata_scraper.client import WikidataSparqlClient

from .measure import aggregate_clickstream, measure_entity
from .scoring import compute_popularity
from .wikidata import collect_entity_groups


# Số QID mỗi truy vấn: vừa giảm số request, vừa giữ truy vấn nhỏ để hạn chế
# timeout của Wikidata Query Service.
_STATEMENT_BATCH_SIZE = 500


# ---------------------------------------------------------------------------
# CỘT CSV DÙNG Ở GIAI ĐOẠN HIỆN TẠI
# Bước 4 (XTools/revisions) và 5 (scoring) tạm thời BỊ COMMENT vì quá chậm —
# ghi metadata, clickstream_views (bước 3) và wikibase_statements (bước 6).
# ---------------------------------------------------------------------------
CSV_HEADERS = [
    # ---- metadata nhóm & thực thể (bước 1+2) ----
    "group", "group_description", "class_qids",
    "item", "item_label", "wikititle",
    # ---- dữ liệu bước 3: Clickstream ----
    "clickstream_views",  # tổng lượt truy cập trong các file local (bước 3)
    # ---- dữ liệu bước 6: Wikidata ----
    "wikibase_statements",  # số statement khai báo trên Wikidata
]


# ---------------------------------------------------------------------------
# (GIỮ LẠI CHO GIAI ĐOẠN SAU) CỘT CSV ĐẦY ĐỦ khi bật lại bước 4 + 5.
# ---------------------------------------------------------------------------
# CSV_HEADERS_FULL = [
#     # ---- metadata nhóm & thực thể ----
#     "group", "group_description", "class_qids",
#     "item", "item_label", "wikititle",
#     # ---- chỉ số THÔ (bước 4, giữ nguyên phục vụ báo cáo) ----
#     "watchers",           # XTools: số người theo dõi (thường ẩn)
#     "last_edit",          # XTools: mốc chỉnh sửa gần nhất (ISO)
#     "bytes",              # XTools: độ dài bài (bytes), toàn vòng đời
#     "revisions_total",    # XTools: tổng revisions từ khi tạo bài
#     "revisions",          # MediaWiki: số revisions TRONG cửa sổ 2022-01-01..2026-10-31
#     "distinct_editors",   # MediaWiki: số NB tác giả khác nhau trong cửa sổ (giữ raw)
#     "minor_edits",        # MediaWiki: số lần sửa minor trong cửa sổ (giữ raw)
#     "clickstream_views",  # Clickstream: tổng lượt truy cập trong cửa sổ
#     # ---- chỉ số đã chuẩn hoá + điểm gộp (bước 5) ----
#     "norm_views",         # quantile(views) 0..1
#     "norm_revisions",     # quantile(revisions) 0..1
#     "popularity_score",   # 0.5*norm_views + 0.5*norm_revisions
# ]


def run_pipeline(
    out_csv="data/popularity_entities_vi.tsv",
    group_names=None,
    max_entities=None,
):
    """
    Chạy toàn pipeline và ghi CSV. Trả về list[dict] các record cuối cùng.

    Tham số:
      out_csv      : đường dẫn file ghi kết quả (mặc định data/popularity_entities.tsv)
      group_names  : chỉ chạy các nhóm này (list[str]); None = tất cả nhóm đã khai báo.
      max_entities : giới hạn số thực thể/nhóm; None = dùng config (40000/nhóm).
    """
    client = WikidataSparqlClient()

    # ---------------- Bước 1 + 2: cào thực thể + map title ----------------
    print("=== BƯỚC 1+2: cào thực thể theo nhóm & map QID->title ===")
    rows, title_map = collect_entity_groups(
        client=client, group_names=group_names, max_entities=max_entities,
    )
    # Chỉ giữ những thực thể có bài Wikipedia trên dự án đang xét.
    rows = [r for r in rows if r["item"] in title_map]

    # Khử thực thể xuất hiện ở nhiều nhóm theo thứ tự từ trên xuống.
    # Giữ lần xuất hiện đầu tiên và bỏ các lần xuất hiện ở nhóm phía sau.
    seen_items = set()
    unique_rows = []
    duplicate_count = 0
    for row in rows:
        qid = row["item"]
        if qid in seen_items:
            duplicate_count += 1
            continue
        seen_items.add(qid)
        unique_rows.append(row)
    rows = unique_rows
    print(f"Đã bỏ {duplicate_count} bản ghi thực thể trùng ở nhóm phía sau.")

    # ---------------- Bước 3: gộp Clickstream theo tháng + dựng record -----
    print("\n=== BƯỚC 3: tổng hợp Clickstream theo tháng ===")
    all_titles = [title_map[r["item"]] for r in rows]
    views = aggregate_clickstream(all_titles)

    # Dựng record cơ bản: metadata + title + clickstream_views (bước 3).
    # Không có dòng clickstream nào khớp thì views = 0.
    records = []
    for r in rows:
        title = title_map[r["item"]]
        records.append({
            **r,
            "wikititle": title,
            "clickstream_views": views.get(title.replace(" ", "_"), 0),
        })

    # -----------------------------------------------------------------------
    # [BƯỚC 4] Đo từng thực thể (XTools articleinfo + MediaWiki revisions).
    #   QUÁ CHẬM (3–4s/thực thể) so với ~144k thực thể nên tạm COMMENT để chạy
    #   nhanh và phân tích bước 3. Bật lại khi đã thu gọn tập đầu vào.
    # -----------------------------------------------------------------------
    # print("\n=== BƯỚC 4: đo từng thực thể (articleinfo + revisions) ===")
    # for idx, r in enumerate(records, 1):
    #     qid = r["item"]
    #     title = title_map[qid]
    #     v = views.get(title.replace(" ", "_"), 0)
    #     m = measure_entity(qid, title, views=v)
    #     r.update(m)
    #     if idx % 100 == 0:
    #         print(f"   ... {idx}/{len(records)}: {qid} {title}")

    # -----------------------------------------------------------------------
    # [BƯỚC 5] Chuẩn hoá quantile + gộp trọng số => popularity_score.
    #   Cũng tạm COMMENT, chỉ cần khi đã có dữ liệu từ bước 4.
    # -----------------------------------------------------------------------
    # print("\n=== BƯỚC 5: tính điểm độ nổi tiếng ===")
    # records = compute_popularity(records)

    # ---------------- Bước 6: lấy số Wikidata statements theo lô ---------
    print("\n=== BƯỚC 6: lấy wikibase:statements theo lô ===")
    statement_counts = {r["item"]: None for r in records}
    qids = list(statement_counts)
    valid_qids = [qid for qid in qids if re.fullmatch(r"Q\d+", qid)]
    total_batches = (len(valid_qids) + _STATEMENT_BATCH_SIZE - 1) // _STATEMENT_BATCH_SIZE

    for batch_start in range(0, len(valid_qids), _STATEMENT_BATCH_SIZE):
        batch = valid_qids[batch_start:batch_start + _STATEMENT_BATCH_SIZE]
        values = " ".join(f"wd:{qid}" for qid in batch)
        query = f"""
        SELECT ?item ?statements WHERE {{
          VALUES ?item {{ {values} }}
          OPTIONAL {{ ?item wikibase:statements ?statements. }}
        }}
        """
        batch_number = batch_start // _STATEMENT_BATCH_SIZE + 1
        try:
            bindings, _ = client.query(
                query,
                query_name=f"statement-counts:{batch_number}/{total_batches}",
            )
        except Exception as exc:
            # Giữ None cho lô lỗi để phân biệt dữ liệu không truy vấn được
            # với một thực thể có 0 statement; các lô còn lại vẫn tiếp tục.
            print(f"   [statements] lô {batch_number}/{total_batches} lỗi: {exc}")
            continue

        for binding in bindings:
            item_uri = client.binding_value(binding, "item")
            qid = item_uri.rsplit("/", 1)[-1] if item_uri else None
            raw_count = client.binding_value(binding, "statements")
            if qid in statement_counts:
                try:
                    statement_counts[qid] = int(raw_count) if raw_count is not None else 0
                except (TypeError, ValueError):
                    statement_counts[qid] = None

        print(f"   ... lô {batch_number}/{total_batches}: {len(batch)} thực thể")

    for record in records:
        record["wikibase_statements"] = statement_counts.get(record["item"])

    # ---------------- Bước 7: ghi CSV (TSV) -------------------------------
    print(f"\n=== BƯỚC 7: ghi CSV -> {out_csv} ===")
    os.makedirs(os.path.dirname(out_csv) or ".", exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS, delimiter="\t")
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in CSV_HEADERS})

    print(f"Xong. Ghi {len(records)} bản ghi ({len(set(r['item'] for r in records))} thực thể) vào {out_csv}")
    return records


if __name__ == "__main__":
    run_pipeline()