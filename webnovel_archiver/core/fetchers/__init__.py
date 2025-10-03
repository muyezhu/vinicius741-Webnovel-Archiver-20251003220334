from .base_fetcher import BaseFetcher, StoryMetadata, ChapterInfo
from .royalroad_fetcher import RoyalRoadFetcher

# Exceptions
class UnsupportedSourceError(Exception):
    """Raised when a URL from an unsupported source is provided to the fetcher factory."""
    def __init__(self, url: str, message: str = None):
        self.url = url
        if message is None:
            message = f"No fetcher available for URL: {url}"
        super().__init__(message)

# Import factory after exception definition
from .fetcher_factory import FetcherFactory, get_fetcher_for_url

__all__ = [
    'BaseFetcher', 
    'StoryMetadata', 
    'ChapterInfo', 
    'RoyalRoadFetcher', 
    'UnsupportedSourceError',
    'FetcherFactory',
    'get_fetcher_for_url'
]