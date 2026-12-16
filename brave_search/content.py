"""Tải nội dung trang web và chuyển HTML thành văn bản thuần."""

from html.parser import HTMLParser
import re

import requests


_BLOCKED_TAGS = {
    "head", "script", "style", "noscript", "template", "svg", "canvas",
    "iframe", "nav", "aside", "footer", "header"
}
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class _VisibleTextParser(HTMLParser):
    """Lấy text hiển thị, bỏ các vùng chứa code hoặc nội dung bị ẩn."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, bool]] = []
        self._all_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        style = (attr_map.get("style") or "").replace(" ", "").lower()
        hidden = (
            "hidden" in attr_map
            or attr_map.get("aria-hidden", "").lower() == "true"
            or "display:none" in style
            or "visibility:hidden" in style
        )
        blocked = tag in _BLOCKED_TAGS or hidden
        if tag not in _VOID_TAGS:
            self._stack.append((tag, blocked))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if not data.strip() or any(blocked for _, blocked in self._stack):
            return
        self._all_text.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._all_text)).strip()


def html_to_text(html: str) -> str:
    """Trích toàn bộ text hiển thị từ HTML, bỏ code và nội dung ẩn."""
    parser = _VisibleTextParser()
    parser.feed(html)
    parser.close()
    return parser.get_text()


def fetch_document(url: str, session: requests.Session) -> dict:
    """Tải URL và trả metadata phản hồi cùng toàn bộ text trích được.

    Lỗi tải hoặc trang không phải HTML được giữ trong `fetch_error`; pipeline
    vẫn ghi lại URL để không làm mất kết quả tìm kiếm.
    """
    result = {
        "final_url": url,
        "http_status": None,
        "content_type": "",
        "text": "",
        "fetch_error": "",
    }
    try:
        response = session.get(url, timeout=30, allow_redirects=True)
        result["final_url"] = response.url
        result["http_status"] = response.status_code
        result["content_type"] = response.headers.get("Content-Type", "")
        response.raise_for_status()
        if "html" not in result["content_type"].lower():
            result["fetch_error"] = "Response không phải HTML."
            return result
        result["text"] = html_to_text(response.text)
    except requests.RequestException as exc:
        result["fetch_error"] = f"{type(exc).__name__}: {exc}"
    return result