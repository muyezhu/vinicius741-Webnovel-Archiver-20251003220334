"""Utilities for selecting the appropriate fetcher implementation based on a story URL."""

from urllib.parse import urlparse
from typing import Callable, Dict

from .base_fetcher import BaseFetcher
from .royalroad_fetcher import RoyalRoadFetcher


class UnsupportedSourceError(ValueError):
    """Raised when the provided story URL does not match any supported source."""


FetcherBuilder = Callable[[], BaseFetcher]


# Map domains to their corresponding fetcher constructors.
FETCHER_REGISTRY: Dict[str, FetcherBuilder] = {
    "royalroad.com": RoyalRoadFetcher,
}


def _normalize_hostname(hostname: str) -> str:
    """Return a normalized hostname suitable for comparison."""
    return hostname.lower()


def get_fetcher_for_url(story_url: str) -> BaseFetcher:
    """Return the appropriate fetcher instance for the supplied ``story_url``.

    Args:
        story_url: URL of the story to archive.

    Raises:
        UnsupportedSourceError: If the URL's hostname is not recognized.
    """

    parsed_url = urlparse(story_url)
    hostname = _normalize_hostname(parsed_url.netloc)

    if not hostname:
        raise UnsupportedSourceError(f"Unable to determine source for URL: {story_url}")

    for domain, fetcher_builder in FETCHER_REGISTRY.items():
        if hostname == domain or hostname.endswith(f".{domain}"):
            return fetcher_builder()

    raise UnsupportedSourceError(f"Unsupported story source for URL: {story_url}")


__all__ = [
    "UnsupportedSourceError",
    "get_fetcher_for_url",
]
