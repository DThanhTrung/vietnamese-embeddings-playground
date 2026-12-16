"""
Cấu hình cho Brave Search API.

Đọc API key từ biến môi trường `BRAVE_API_KEY` hoặc từ file `.env`
(dòng dạng `BRAVE_API_KEY=xxxx`). Không hardcode key trong source.
"""

import os

# Endpoint web search của Brave.
SEARCH_ENDPOINT = "https://api.search.brave.com/res/v1/web/search"

# Tên biến môi trường / key trong file .env chứa API key.
API_KEY_ENV = "BRAVE_API_KEY"

# Đường dẫn file .env (đã có trong .gitignore).
DOTENV_PATH = ".env"

# Top-level type của kết quả Brave trả về.
RESULT_FIELD = "web"
RESULT_KEY = "results"


def load_brave_api_key() -> str:
    """Trả về API key của Brave từ môi trường hoặc file .env."""
    key = os.environ.get(API_KEY_ENV)
    if key:
        return key.strip()

    # Đọc thủ công file .env (tránh dependency python-dotenv).
    try:
        with open(DOTENV_PATH, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                name, _, value = line.partition("=")
                if name.strip() == API_KEY_ENV:
                    return value.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass

    raise RuntimeError(
        f"Không tìm thấy API key. Đặt biến môi trường {API_KEY_ENV} "
        f"hoặc thêm dòng '{API_KEY_ENV}=xxx' vào file {DOTENV_PATH}."
    )