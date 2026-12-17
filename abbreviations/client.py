"""OpenRouter chat client and response validation."""

import json
import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from .config import (
    API_BASE_URL,
    API_KEY_ENV,
    BATCH_TIMEOUT_SECONDS,
    DEFAULT_MODEL,
    SYSTEM_PROMPT,
)


class AbbreviationsClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        client: OpenAI | None = None,
    ) -> None:
        self.model = model
        if client is not None:
            self.client = client
            return

        load_dotenv()
        api_key = api_key or os.getenv(API_KEY_ENV)
        if not api_key:
            raise RuntimeError(
                f"Thiếu {API_KEY_ENV} trong môi trường hoặc file .env"
            )
        self.client = OpenAI(
            base_url=API_BASE_URL,
            api_key=api_key,
            timeout=BATCH_TIMEOUT_SECONDS,
            max_retries=0,
        )

    def generate_batch(self, entities: list[str]) -> list[dict[str, Any]]:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "Hãy tìm các tên gọi khác đang được dùng phổ biến cho các thực thể sau. "
                    "Trả về kết quả theo đúng định dạng JSON yêu cầu:\n"
                    + json.dumps(entities, ensure_ascii=False),
                },
            ],
        )
        return parse_batch_response(response.choices[0].message.content, entities)


def parse_batch_response(
    content: str | None,
    expected_entities: list[str],
) -> list[dict[str, Any]]:
    if not content:
        raise ValueError("Mô hình trả về nội dung rỗng")

    try:
        payload = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Phản hồi mô hình không phải JSON hợp lệ") from error

    if not isinstance(payload, dict) or set(payload) != {"results"}:
        raise ValueError("JSON phải có đúng một khóa 'results'")

    results = payload["results"]
    if not isinstance(results, list) or len(results) != len(expected_entities):
        raise ValueError("Số kết quả không khớp số thực thể trong batch")

    normalized: list[dict[str, Any]] = []
    for index, (result, expected_entity) in enumerate(zip(results, expected_entities)):
        if not isinstance(result, dict) or set(result) != {"entity", "aliases"}:
            raise ValueError(f"Kết quả thứ {index + 1} không đúng cấu trúc")
        if result["entity"] != expected_entity:
            raise ValueError(f"Thực thể thứ {index + 1} không khớp với đầu vào")

        aliases = result["aliases"]
        if not isinstance(aliases, list) or any(
            not isinstance(value, str) for value in aliases
        ):
            raise ValueError(f"Danh sách tên thay thế thứ {index + 1} không hợp lệ")

        unique_aliases: list[str] = []
        seen_aliases: set[str] = set()
        for alias in aliases:
            alias = alias.strip()
            if (
                alias
                and alias != expected_entity
                and alias not in seen_aliases
            ):
                seen_aliases.add(alias)
                unique_aliases.append(alias)

        normalized.append({
            "entity": expected_entity,
            "aliases": unique_aliases,
        })

    return normalized
