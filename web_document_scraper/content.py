"""Tải HTML và trích phần nội dung chính của trang bằng Trafilatura."""

import requests
import trafilatura
from bs4 import BeautifulSoup

from .config import DEFAULT_TIMEOUT_SECONDS, HTML_CONTENT_TYPES


TIMEOUT_SECONDS = DEFAULT_TIMEOUT_SECONDS


class PageFetchError(RuntimeError):
    """Lỗi tải/trích trang, kèm status và URL cuối nếu server đã phản hồi."""

    def __init__(
        self,
        message: str,
        http_status: int | None = None,
        final_url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.final_url = final_url


def _extract_page_title(soup: BeautifulSoup, fallback_title: str = "") -> str:
    """Lấy title HTML, ưu tiên og:title rồi fallback sang title từ Brave."""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        return str(og_title["content"]).strip()
    if soup.title:
        title = soup.title.get_text(" ", strip=True)
        if title:
            return title
    return fallback_title


def fetch_main_content(
    source_url: str,
    fallback_title: str,
    session: requests.Session,
    timeout_seconds: int = TIMEOUT_SECONDS,
) -> dict[str, str | int]:
    """Tải trang và trích nội dung chính bằng Trafilatura.

    Giữ URL cuối, status HTTP và title trang. Nếu Trafilatura không nhận diện
    được main content thì trả chuỗi text rỗng (không tự thay bằng toàn trang).
    """
    try:
        response = session.get(
            source_url,
            timeout=timeout_seconds,
            allow_redirects=True,
        )
        final_url = response.url
        http_status = response.status_code
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()
        if not any(media_type in content_type for media_type in HTML_CONTENT_TYPES):
            raise PageFetchError(
                f"URL không trả về HTML (Content-Type: {content_type or 'không rõ'}).",
                http_status=http_status,
                final_url=final_url,
            )

        soup = BeautifulSoup(response.text, "lxml")
        title = _extract_page_title(soup, fallback_title)
        main_text = trafilatura.extract(
            response.text,
            url=final_url,
            output_format="txt",
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
        return {
            "final_url": final_url,
            "http_status": http_status,
            "title": title,
            "text": main_text.strip() if main_text else "",
        }
    except PageFetchError:
        raise
    except requests.RequestException as exc:
        response = exc.response
        raise PageFetchError(
            str(exc),
            http_status=response.status_code if response is not None else None,
            final_url=response.url if response is not None else None,
        ) from exc