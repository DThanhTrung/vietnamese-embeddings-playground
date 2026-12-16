"""Các đường dẫn và cấu hình mặc định cho pipeline tải trang web."""

import os


DEFAULT_INPUT = os.path.join("data", "brave_search_entity_documents_vi.jsonl")
DEFAULT_OUTPUT = os.path.join("data", "brave_search_page_text_vi.jsonl")
DEFAULT_ERRORS = os.path.join("data", "brave_search_page_errors_vi.jsonl")
DEFAULT_TIMEOUT_SECONDS = 30
USER_AGENT = (
    "Mozilla/5.0 (compatible; VietnameseEmbeddingsPlayground/1.0; "
    "+https://github.com/)"
)
HTML_CONTENT_TYPES = ("text/html", "application/xhtml+xml")