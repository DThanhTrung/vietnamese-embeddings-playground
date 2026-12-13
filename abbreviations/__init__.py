"""Generate and persist Vietnamese entity abbreviations with a chat model."""

from .collector import collect_abbreviations, load_entities

__all__ = ["collect_abbreviations", "load_entities"]
