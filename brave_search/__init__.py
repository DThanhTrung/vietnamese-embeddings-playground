"""Brave Search pipeline: tìm và tải tài liệu gắn với các entity tiếng Việt."""

from .client import BraveSearchClient
from .pipeline import run_pipeline

__all__ = ["BraveSearchClient", "run_pipeline"]
__version__ = "0.2.0"