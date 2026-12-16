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
                    "content": "Hãy xử lý danh sách thực thể sau:\n"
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
        if not isinstance(result, dict) or set(result) != {"entity", "abbreviations"}:
            raise ValueError(f"Kết quả thứ {index + 1} không đúng cấu trúc")
        if result["entity"] != expected_entity:
            raise ValueError(f"Thực thể thứ {index + 1} không khớp với đầu vào")

        abbreviations = result["abbreviations"]
        if not isinstance(abbreviations, list) or any(
            not isinstance(value, str) for value in abbreviations
        ):
            raise ValueError(f"Danh sách viết tắt thứ {index + 1} không hợp lệ")

        unique_abbreviations: list[str] = []
        seen_abbreviations: set[str] = set()
        for abbreviation in abbreviations:
            abbreviation = abbreviation.strip()
            if (
                abbreviation
                and abbreviation != expected_entity
                and abbreviation not in seen_abbreviations
            ):
                seen_abbreviations.add(abbreviation)
                unique_abbreviations.append(abbreviation)

        normalized.append({
            "entity": expected_entity,
            "abbreviations": unique_abbreviations,
        })

    return normalized
