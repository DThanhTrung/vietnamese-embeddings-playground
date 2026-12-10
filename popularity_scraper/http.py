"""
HTTP client dùng chung cho các API trả text/JSON (MediaWiki, XTools) và
việc tải file dump clickstream.

Khác với client của wikidata_scraper (dùng cho SPARQL), ở đây chủ yếu là
"GET trả JSON" (head/params) hoặc "GET tải binary". Chỉ dùng thư viện
chuẩn `urllib`. Có retry + exponential backoff khi gặp 429/5xx và luôn gửi
một User-Agent mô tả rõ (MediaWiki bắt buộc).
"""

import gzip
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import DEFAULT_SLEEP_SECONDS, USER_AGENT

# Số lần thử lại tối đa cho mỗi request khi gặp lỗi tạm thời.
_MAX_RETRIES = 6
# Socket timeout (giây). File clickstream rất lớn nên cần timeout khá dài.
_SOCKET_TIMEOUT = 120.0


class HttpFetchError(RuntimeError):
    """Lỗi khi gọi HTTP API hoặc tải file."""


def _build_request(url: str):
    """Tạo HTTP Request với User-Agent tiêu chuẩn (tránh bị 403)."""
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def fetch_bytes(url: str, name: str = "download") -> bytes:
    """
    Tải toàn bộ nội dung `url` về dạng bytes, có retry.

    Lưu ý: chỉ phù hợp file nhỏ (JSON response). File clickstream gz rất
    lớn nên KHÔNG đi qua hàm này — xem `fetch_clickstream_month` bên dưới.
    """
    last_error = None
    for attempt in range(1, _MAX_RETRIES + 1):
        time.sleep(DEFAULT_SLEEP_SECONDS)
        req = _build_request(url)
        try:
            with urllib.request.urlopen(req, timeout=_SOCKET_TIMEOUT) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 429:
                wait = 2 ** attempt
                print(f"[{name}] rate-limit, chờ {wait}s (HTTP 429)")
                time.sleep(wait)
                continue
            if exc.code == 404:
                # Không tồn tại (bài/san phẩm không có) -> không retry.
                raise HttpFetchError(f"[{name}] 404 Not Found: {url}")
            print(f"[{name}] HTTP {exc.code} (attempt {attempt}), retry...")
        except urllib.error.URLError as exc:
            last_error = exc
            print(f"[{name}] URLError (attempt {attempt}): {exc.reason}")
        except TimeoutError as exc:
            last_error = exc
            print(f"[{name}] timeout (attempt {attempt})")
    raise HttpFetchError(f"[{name}] thất bại sau {_MAX_RETRIES} lần: {last_error}")


def fetch_json(url: str, name: str = "json"):
    """Tải một JSON response và parse. Trả về dict."""
    raw = fetch_bytes(url, name)
    try:
        return json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HttpFetchError(f"[{name}] parse JSON lỗi: {exc}")


def fetch_clickstream_month(url: str, name: str = "clickstream"):
    """
    Tải một file dump clickstream theo tháng (`.tsv.gz` trên đĩa) và trả về
    một iterable các dòng (list[str] fields). Dùng streaming để không giữ
    toàn bộ file trong RAM.

    Clickstream tháng là file gz chứa TSV, mỗi dòng 4 cột:
        prev \t curr \t type \t count
    (prev: trang nguồn, curr: trang đích - chính là article title dạng
    gạch dưới, type: link/external/other/search-engine, count: số lần.)
    """
    req = _build_request(url)
    try:
        resp = urllib.request.urlopen(req, timeout=_SOCKET_TIMEOUT)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            time.sleep(2)
            resp = None
            raise HttpFetchError(f"[{name}] HTTP {exc.code}")
        raise HttpFetchError(f"[{name}] HTTP {exc.code}: {url}")
    except urllib.error.URLError as exc:
        raise HttpFetchError(f"[{name}] URLError: {exc.reason}")

    # Giải nén gz và đọc dòng cho tới khi hết file.
    with gzip.GzipFile(fileobj=resp, mode="rb") as gz:
        for raw_line in gz:
            line = raw_line.decode("utf-8", errors="replace").rstrip("\n")
            if not line:
                continue
            yield line.split("\t")