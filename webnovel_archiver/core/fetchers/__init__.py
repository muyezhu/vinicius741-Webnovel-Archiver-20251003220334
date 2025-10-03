"""Fetcher implementations and utilities."""

from .base_fetcher import BaseFetcher, ChapterInfo, StoryMetadata
from .fetcher_factory import UnsupportedSourceError, get_fetcher_for_url
from .royalroad_fetcher import RoyalRoadFetcher

__all__ = [
    "BaseFetcher",
    "ChapterInfo",
    "StoryMetadata",
    "UnsupportedSourceError",
    "get_fetcher_for_url",
    "RoyalRoadFetcher",
]
