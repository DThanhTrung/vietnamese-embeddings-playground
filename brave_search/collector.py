"""Đọc entity từ TSV và thu kết quả tìm kiếm Brave theo từng entity."""

import csv
import math

from .client import BraveSearchClient


ITEM_ID_COLUMN = "item"
ITEM_LABEL_COLUMN = "item_label"
WIKITITLE_COLUMN = "wikititle"
SCORE_COLUMN = "popularity_score"
RESULT_COUNT = 20


def load_eligible_entities(
    tsv_path: str,
    threshold: float,
) -> tuple[list[str], list[dict[str, str]]]:
    """Đọc TSV, giữ nguyên các cột và chọn entity có score >= threshold.

    `item` là QID ổn định trong file popularity và được dùng trực tiếp làm
    định danh; không tạo/copy sang một ID mới.
    """
    entities: list[dict[str, str]] = []
    with open(tsv_path, "r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source, delimiter="\t")
        headers = reader.fieldnames or []
        required = {ITEM_ID_COLUMN, WIKITITLE_COLUMN, SCORE_COLUMN}
        missing = required.difference(headers)
        if missing:
            raise ValueError(
                f"TSV thiếu cột bắt buộc: {', '.join(sorted(missing))}. "
                f"Các cột hiện có: {headers}"
            )

        for line_number, row in enumerate(reader, start=2):
            try:
                score = float(row.get(SCORE_COLUMN, ""))
            except (TypeError, ValueError):
                continue
            if not math.isfinite(score) or score < threshold:
                continue
            qid = (row.get(ITEM_ID_COLUMN) or "").strip()
            vietnamese_name = (row.get(WIKITITLE_COLUMN) or "").strip()
            if not qid or not vietnamese_name:
                print(f"Bỏ dòng {line_number}: thiếu item hoặc wikititle.")
                continue
            entities.append(dict(row))
    return headers, entities


def collect_entity_results(
    client: BraveSearchClient,
    wikititle: str,
    count: int = RESULT_COUNT,
    group_name: str | None = None,
):
    """Gửi một query gồm tên thực thể và tên nhóm, rồi yield URL kết quả.

    Tên thực thể tiếng Việt lấy từ `wikititle`. Nếu có `group_name`, tên nhóm
    được thêm vào query để cung cấp ngữ cảnh. Mỗi URL đầy đủ được giữ trong
    kết quả để pipeline có thể tải nội dung trang tương ứng.
    """
    clean_name = wikititle.strip()
    if not clean_name:
        raise ValueError("wikititle không được để trống.")
    clean_group_name = (group_name or "").strip()
    if not 1 <= count <= RESULT_COUNT:
        raise ValueError(f"count phải nằm trong khoảng 1..{RESULT_COUNT}.")

    query = f'"{clean_name}"'
    # if clean_group_name:
    #     query = f'"{clean_group_name}" ' + query
    payload = client.search(
        q=query,
        count=count,
        search_lang="vi",
        extra_snippets=True,
    )
    seen_urls: set[str] = set()
    for result in client.extract_results(payload):
        url = result.get("url")
        if not isinstance(url, str) or not url.strip() or url in seen_urls:
            continue
        seen_urls.add(url)
        yield {
            **result,
            "url": url,
            "query": query,
            "query_name": clean_name,
            "query_language": "vi",
            "offset": 0,
        }