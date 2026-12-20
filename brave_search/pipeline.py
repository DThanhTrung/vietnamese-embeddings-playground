"""Điều phối thu thập entity và tài liệu từ Brave Search.

Pipeline:
  1. Đọc TSV popularity và lọc popularity_score >= threshold.
    2. Ghi các entity đạt ngưỡng ra TSV, giữ nguyên metadata nguồn.
    3. Với mỗi entity, gửi đúng một query gồm tên tiếng Việt và tên nhóm.
    4. Loại URL trùng trong kết quả query.
    5. Ghi từng cặp QID-URL thành một dòng JSONL; chưa tải HTML.
    6. Nếu entity chưa có URL vi.wikipedia.org, bổ sung URL bài viết
       tiếng Việt dựng từ wikititle (dấu `source = vi_wikipedia_fallback`).
"""

import csv
import json
import os
from urllib.parse import quote, unquote

from .client import BraveSearchClient
from .collector import collect_entity_results, load_eligible_entities
from .config import load_brave_api_key
from wikidata_scraper.config import ENTITY_GROUPS


DEFAULT_INPUT = os.path.join("data", "popularity_entities_vi.tsv")
DEFAULT_ENTITIES_OUT = os.path.join("data", "brave_search_entities_vi.tsv")
DEFAULT_DOCUMENTS_OUT = os.path.join("data", "brave_search_entity_documents_vi.jsonl")
DEFAULT_QUERY_ERRORS_OUT = os.path.join("data", "brave_search_query_errors_vi.tsv")
DEFAULT_THRESHOLD = 0.85
DEFAULT_RESULT_COUNT = 20
ENTITY_GROUP_NAMES = {
    group_id: display_name
    for group_id, display_name, *_ in ENTITY_GROUPS
}
VI_WIKIPEDIA_PREFIX = "https://vi.wikipedia.org/wiki/"


def _same_wiki_article(url: str, own_url: str) -> bool:
    """True nếu `url` là cùng bài viết với URL wiki dựng từ wikititle.

    So sánh phần tiêu đề bài viết sau `/wiki/` (đã giải mã, bỏ qua khác biệt
    dấu gạch dưới / khoảng trắng và hoa/thường).
    """
    if "vi.wikipedia.org" not in url:
        return False
    try:
        left = unquote(url.split("/wiki/", 1)[1])
        right = unquote(own_url.split("/wiki/", 1)[1])
    except IndexError:
        return False
    normalize = lambda s: s.replace("_", " ").strip().lower()
    return normalize(left) == normalize(right)


def run_pipeline(
    input_tsv: str = DEFAULT_INPUT,
    entities_out: str = DEFAULT_ENTITIES_OUT,
    documents_out: str = DEFAULT_DOCUMENTS_OUT,
    query_errors_out: str = DEFAULT_QUERY_ERRORS_OUT,
    threshold: float = DEFAULT_THRESHOLD,
    count: int = DEFAULT_RESULT_COUNT,
    sleep_seconds: float = 1.0,
    limit: int | None = None,
    start: int = 0,
    api_key: str | None = None,
) -> dict[str, int]:
    """Chạy toàn bộ pipeline và trả số entity/document đã xử lý.

    Mỗi entity gửi đúng một query Brave Search gồm tên tiếng Việt và tên nhóm
    lấy từ `wikidata_scraper.config.ENTITY_GROUPS`, với `search_lang=vi`,
    `extra_snippets=True` và tối đa `count` kết quả. Chỉ lưu URL cùng metadata
    liên kết; không tải HTML hay trích text ở bước này.
    `limit` chỉ dùng để chạy thử, mặc định xử lý toàn bộ entity đạt ngưỡng.
    """
    if not 1 <= count <= DEFAULT_RESULT_COUNT:
        raise ValueError(f"count phải nằm trong khoảng 1..{DEFAULT_RESULT_COUNT}.")
    if sleep_seconds < 0:
        raise ValueError("sleep_seconds phải >= 0.")
    if start < 0 or (limit is not None and limit < 0):
        raise ValueError("start và limit phải >= 0.")

    headers, entities = load_eligible_entities(input_tsv, threshold)
    selected = entities[start:] if limit is None else entities[start:start + limit]
    os.makedirs(os.path.dirname(entities_out) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(documents_out) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(query_errors_out) or ".", exist_ok=True)

    # Ghi TSV riêng, giữ nguyên các cột metadata và QID gốc trong cột `item`.
    entity_headers = headers
    with open(entities_out, "w", newline="", encoding="utf-8") as entity_file:
        writer = csv.DictWriter(
            entity_file, fieldnames=entity_headers, delimiter="\t",
            extrasaction="ignore",
        )
        writer.writeheader()
        for entity in selected:
            writer.writerow(entity)

    key = api_key or load_brave_api_key()
    search_client = BraveSearchClient(key, sleep_seconds=sleep_seconds)

    urls_written = 0
    query_errors = 0
    wiki_urls_added = 0

    def _process_results(entity, qid, label, vietnamese_name, results):
        """Ghi các kết quả Brave; thêm URL vi.wikipedia nếu entity chưa có."""
        nonlocal urls_written, wiki_urls_added
        # Chỉ tính là đã có bài vi.wikipedia của chính thực thể khi URL == bài
        # viết dựng từ wikititle (không tính bài vi.wikipedia của chủ đề khác).
        own_wiki_url = VI_WIKIPEDIA_PREFIX + quote(
            vietnamese_name.replace(" ", "_"), safe=""
        )
        has_vi_wiki = any(
            isinstance(r.get("url"), str)
            and _same_wiki_article(r["url"], own_wiki_url)
            for r in results
        )
        for result in results:
            url = result.get("url")
            if not url:
                continue
            record = {
                "qid": qid,
                "item_label": label,
                "wikititle": vietnamese_name,
                "popularity_score": entity.get("popularity_score", ""),
                "query": result["query"],
                "query_language": result["query_language"],
                "result_language": result["language"],
                "url": url,
                "title": result.get("title"),
                "description": result.get("description"),
                "extra_snippets": result.get("extra_snippets", []) or [],
            }
            document_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            urls_written += 1
            if urls_written % 25 == 0:
                document_file.flush()

        if not has_vi_wiki:
            # Entity chưa có bài vi.wikipedia của chính nó trong kết quả Brave:
            # thêm URL bài viết tương ứng (dựng từ wikititle).
            wiki_url = own_wiki_url
            wiki_record = {
                "qid": qid,
                "item_label": label,
                "wikititle": vietnamese_name,
                "popularity_score": entity.get("popularity_score", ""),
                "query": "",
                "query_language": "vi",
                "result_language": "vi",
                "url": wiki_url,
                "title": vietnamese_name + " – Wikipedia tiếng Việt",
                "description": None,
                "extra_snippets": [],
                "source": "vi_wikipedia_fallback",
            }
            document_file.write(json.dumps(wiki_record, ensure_ascii=False) + "\n")
            urls_written += 1
            wiki_urls_added += 1

    print(
        f"Có {len(entities)} entity đạt ngưỡng {threshold:.3f}; "
        f"đang xử lý {len(selected)} entity, mỗi entity một query, "
        f"tối đa {count} kết quả."
    )
    with open(documents_out, "w", encoding="utf-8") as document_file:
        with open(query_errors_out, "w", newline="", encoding="utf-8") as error_file:
            error_headers = [*headers, "query_error_type", "query_error"]
            error_writer = csv.DictWriter(
                error_file,
                fieldnames=error_headers,
                delimiter="\t",
                extrasaction="ignore",
            )
            error_writer.writeheader()

            for entity_number, entity in enumerate(selected, 1):
                qid = entity["item"].strip()
                label = entity.get("item_label", "")
                vietnamese_name = entity["wikititle"].strip()
                group_id = (entity.get("group") or "").strip()
                group_name = ENTITY_GROUP_NAMES.get(group_id, group_id)
                try:
                    results = list(collect_entity_results(
                        search_client,
                        vietnamese_name,
                        group_name=group_name,
                        count=count,
                    ))
                except Exception as exc:
                    query_errors += 1
                    error_writer.writerow({
                        **entity,
                        "query_error_type": type(exc).__name__,
                        "query_error": str(exc),
                    })
                    error_file.flush()
                    print(
                        f"  [{entity_number}/{len(selected)}] {qid}: query lỗi "
                        f"({type(exc).__name__}); vẫn ghi URL vi.wikipedia của entity."
                    )
                    results = []

                _process_results(entity, qid, label, vietnamese_name, results)

                print(f"  [{entity_number}/{len(selected)}] {qid}: {label}")
                document_file.flush()

    search_client.session.close()

    summary = {
        "eligible_entities": len(entities),
        "processed_entities": len(selected),
        "urls": urls_written,
        "query_errors": query_errors,
        "vi_wikipedia_added": wiki_urls_added,
    }
    print(
        f"Hoàn tất: {summary['processed_entities']} entity, "
        f"{urls_written} URL, {query_errors} lỗi query, "
        f"{wiki_urls_added} URL vi.wikipedia bổ sung.\n"
        f"Entity TSV: {entities_out}\nTài liệu JSONL: {documents_out}\n"
        f"Danh sách lỗi query: {query_errors_out}"
    )
    return summary