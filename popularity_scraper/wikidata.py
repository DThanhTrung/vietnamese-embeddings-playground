"""
Bước 1 của pipeline: cào thực thể từ Wikidata theo các NHÓM đã định nghĩa
trong wikidata_scraper.config.ENTITY_GROUPS.

Khác với collector cũ — bỏ hẳn:
  - bộ lọc sitelinks (không đo độ nổi tiếng qua sitelinks nữa);
  - các thuộc tính mã/từ viết tắt (P1813...) và cột `abbreviation`.

Kết quả chỉ gồm: `item` (QID), `itemLabel` (tên thực thể chính), kèm nhóm.
Ngoài ra hàm `resolve_wikititles` chuyển QID -> tên bài viết Wikipedia trên
dự án đã chọn (vd en.wikipedia), bởi vì XTools/Clickstream đều khóa theo
tên bài viết chứ không theo QID.
"""

from typing import List, Optional, Tuple

from wikidata_scraper.client import WikidataSparqlClient
from wikidata_scraper.config import ENTITY_GROUPS, TEST_ENTITY_GROUPS
from wikidata_scraper.queries import normalize_wikidata_url

from .config import WIKIDATA_PAGE_SIZE, WIKI_HOST


def build_entity_query(
    group_classes: List[str],
    page_size: int,
    offset: int,
) -> str:
    """
    SPARQL trả về (item, itemLabel) cho mọi thực thể là instance-of / subclass
    của một trong các class trong nhóm. Không lấy thêm thuộc tính viết tắt.
    """
    values_cls = " ".join(f"wd:{c}" for c in group_classes)
    return f"""
        SELECT ?item ?itemLabel WHERE {{
            VALUES ?class {{ {values_cls} }}
            ?item wdt:P31/wdt:P279? ?class .
            SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,vi". }}
        }}
        LIMIT {page_size} OFFSET {offset}
    """


def scrape_entities(
    client: WikidataSparqlClient,
    classes: List[str],
    max_entities: int,
    page_size: int = WIKIDATA_PAGE_SIZE,
) -> List[Tuple[str, str]]:
    """
    Quét phân trang (LIMIT/OFFSET) tới tối đa `max_entities` QID cho một nhóm.

    Trả về list[(qid, itemLabel)]. Dedupe theo QID. Dừng sớm khi:
      - trang trả về ít hơn `page_size` (hết dữ liệu), hoặc
      - đã đủ `max_entities`.
    """
    items: List[Tuple[str, str]] = []
    seen = set()
    offset = 0

    while len(seen) < max_entities:
        query = build_entity_query(classes, page_size, offset)
        bindings, _ = client.query(query, query_name=f"entities.p{offset // page_size}")

        # Không còn kết quả nữa -> hết dữ liệu của nhóm.
        if not bindings:
            break

        for b in bindings:
            qid = normalize_wikidata_url(client.binding_value(b, "item") or "")
            label = client.binding_value(b, "itemLabel") or ""
            if qid and qid not in seen:
                seen.add(qid)
                items.append((qid, label))

        print(
            f"      page {offset // page_size + 1}: {len(bindings)} hàng, "
            f"lũy kế {len(seen)}/{max_entities} thực thể"
        )
        offset += page_size

        # Hết trang -> đủ max_entities, không quét thêm.
        if len(bindings) < page_size or len(seen) >= (max_entities * 9) // 10:
            break

    return items


def resolve_wikititles(
    client: WikidataSparqlClient,
    qids: List[str],
    host: str = WIKI_HOST,
    chunk: int = 10000,
) -> dict:
    """
    Map QID -> tên bài viết Wikipedia (article title) trên dự án `host`.

    Lý do cần bước này: XTools và Clickstream đều dùng `title` chứ không
    dùng QID. Query dùng hệ `schema:about / schema:isPartOf / schema:name`
    để lấy title của sitelink Wikipedia tương ứng. Thực thể không có bài
    trên dự án đó sẽ KHÔNG xuất hiện trong kết quả → trả None.

    QUAN TRỌNG: biến cho "trang Wikipedia" phải KHÁC biến cho "thực thể".
    `schema:about` có chủ ngữ là trang wiki và tân ngữ là thực thể; nếu
    viết `?item schema:about ?item` thì buộc trang == thực thể nên luôn trả
    0 dòng (lỗi này đã được kiểm chứng trên Wikidata).
    """
    title_map = {}
    for i in range(0, len(qids), chunk):
        batch = qids[i:i + chunk]
        values = " ".join(f"wd:{q}" for q in batch)
        query = f"""
            SELECT ?item ?title WHERE {{
                VALUES ?item {{ {values} }}
                ?article schema:about ?item .
                ?article schema:isPartOf <https://{host}/> .
                ?article schema:name ?title .
            }}
        """
        bindings, _ = client.query(query, query_name=f"titles.b{i // chunk}")
        for b in bindings:
            qid = normalize_wikidata_url(client.binding_value(b, "item") or "")
            title = client.binding_value(b, "title") or ""
            if qid and title and qid not in title_map:
                title_map[qid] = title
        print(f"      [titles] batch {i // chunk + 1}: có {len(title_map)}/{len(qids)}")
    return title_map


def collect_entity_groups(
    client: Optional[WikidataSparqlClient] = None,
    group_names: Optional[List[str]] = None,
    max_entities: int = None,
):
    """
    Cào toàn bộ nhóm (hoặc chỉ các nhóm trong `group_names`) rồi map title.

    Trả về tuple:
      rows: list[dict] mỗi dict {group, group_description, class_qids,
                                  item, item_label}
      title_map: dict QID -> Wikipedia title (chỉ các thực thể có bài).
    """
    client = client or WikidataSparqlClient()

    # Chọn nhóm cần chạy (mặc định chạy tất cả ENTITY_GROUPS).
    groups = ENTITY_GROUPS
    if group_names is not None:
        names = set(group_names)
        groups = [g for g in ENTITY_GROUPS if g[0] in names]

    # Giới hạn mặc định: nếu không truyền thì dùng config (40000/nhóm).
    limit = max_entities if max_entities is not None else 40000

    rows = []
    for group_name, label, desc, classes in groups:
        print(f"\n=== Nhóm: {label} ({group_name}) — classes {classes}")
        items = scrape_entities(client, classes, limit)
        for qid, item_label in items:
            rows.append({
                "group": group_name,
                "group_description": desc,
                "class_qids": ",".join(classes),
                "item": qid,
                "item_label": item_label,
            })
        print(f"  → {group_name}: {len(items)} thực thể")

    # Map QID -> title cho toàn bộ QID đã cào.
    all_qids = sorted({r["item"] for r in rows})
    print(f"\n=== Map QID -> Wikipedia title ({len(all_qids)} QID riêng) ===")
    title_map = resolve_wikititles(client, all_qids)

    return rows, title_map