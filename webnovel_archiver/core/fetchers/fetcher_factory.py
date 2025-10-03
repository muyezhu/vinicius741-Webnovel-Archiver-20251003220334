from urllib.parse import urlparse

from .base_fetcher import BaseFetcher
from .royalroad_fetcher import RoyalRoadFetcher
from ..exceptions import UnsupportedSourceError


class FetcherFactory:
    @staticmethod
    def get_fetcher(url: str) -> BaseFetcher:
        """
        Selects and returns the correct fetcher based on the story URL.

        Args:
            url: The URL of the story.

        Returns:
            An instance of a BaseFetcher subclass.

        Raises:
            UnsupportedSourceError: If the URL is from an unsupported source.
        """
        hostname = urlparse(url).hostname
        if hostname and 'royalroad.com' in hostname:
            return RoyalRoadFetcher()
        else:
            raise UnsupportedSourceError(f"No fetcher available for URL: {url}")