"""
HTTP client cho Brave Search API.

Dùng thư viện `requests` (đã có trong requirements.txt).
Xử lý:
  - Header `X-Subscription-Token` chứa API key.
  - Extra snippet (extra_snippets=true) trả thêm đoạn trích mở rộng.
  - Rate limiting / timeout / retry cơ bản khi gặp lỗi 5xx hoặc 429.
"""

import json
import time

import requests

from .config import RESULT_FIELD, RESULT_KEY, SEARCH_ENDPOINT

_SOCKET_TIMEOUT = 30.0
_MAX_RETRIES = 4
_TIMEOUT_CODES = {408, 429}


class BraveSearchError(RuntimeError):
    """Lỗi chung khi gọi Brave Search API."""


class BraveSearchClient:
    """Client gọi web search endpoint của Brave với các tham số đã đặt."""

    def __init__(
        self,
        api_key: str,
        sleep_seconds: float = 1.0,
        max_retries: int = _MAX_RETRIES,
    ):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "X-Subscription-Token": api_key,
        })
        self.sleep_seconds = sleep_seconds
        self.max_retries = max_retries

    # -- request chính ------------------------------------------------------
    def search(
        self,
        q: str,
        offset: int = 0,
        count: int = 20,
        search_lang: str = "vi",
        extra_snippets: bool = True,
    ) -> dict:
        """
        Gửi một request web search.

        Trả về payload JSON đầy đủ của Brave (dict). Kết quả web nằm ở
        payload[RESULT_FIELD][RESULT_KEY] (danh sách các mục kết quả).
        """
        params = {
            "q": q,
            "offset": offset,
            "count": count,
            "search_lang": search_lang,
            "extra_snippets": str(extra_snippets).lower(),
        }

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            if attempt > 1:
                time.sleep(self.sleep_seconds)
            try:
                resp = self.session.get(
                    SEARCH_ENDPOINT,
                    params=params,
                    timeout=_SOCKET_TIMEOUT,
                )
            except requests.RequestException as exc:
                last_error = exc
                print(f"  [Brave] lỗi mạng (attempt {attempt}): {exc}")
                time.sleep(self.sleep_seconds)
                continue

            if resp.status_code == 200:
                try:
                    return resp.json()
                except json.JSONDecodeError as exc:
                    last_error = exc
                    print(f"  [Brave] lỗi decode JSON (attempt {attempt})")
                    continue

            last_error = (resp.status_code, resp.text[:300])
            if resp.status_code in _TIMEOUT_CODES or resp.status_code >= 500:
                wait = 2 ** attempt
                print(f"  [Brave] HTTP {resp.status_code}, chờ {wait}s và thử lại...")
                time.sleep(wait)
                continue
            if resp.status_code in (401, 403):
                raise BraveSearchError(
                    "API key không hợp lệ hoặc hết hạn (HTTP "
                    f"{resp.status_code})."
                )
            raise BraveSearchError(
                f"Brave trả lỗi HTTP {resp.status_code}: {resp.text[:300]}"
            )

        raise BraveSearchError(
            f"Thất bại sau {self.max_retries} lần thử: {last_error}"
        )

    # -- hái kết quả cần dùng ---------------------------------------------
    @staticmethod
    def extract_results(payload: dict) -> list[dict]:
        """
        Lấy danh sách các MỤC KẾT QUẢ từ payload.

        Mỗi mục trích ra các trường (nếu có):
          - title           : tiêu đề trang.
          - url             : địa chỉ URL.
          - language        : ngôn ngữ (có thể rỗng nếu Brave không gắn cờ).
          - description     : đoạn mô tả từ trang.
          - extra_snippets  : danh sách các đoạn trích bổ sung (extra_snippets).
        """
        try:
            items = payload[RESULT_FIELD][RESULT_KEY]
        except (KeyError, TypeError):
            return []

        results = []
        for item in items or []:
            results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                # Field "language" của Brave có thể không có -> trả về chuỗi rỗng.
                "language": item.get("language", ""),
                "description": item.get("description"),
                # extra_snippets là một LIST các đoạn trích mở rộng.
                "extra_snippets": item.get("extra_snippets", []) or [],
            })
        return results