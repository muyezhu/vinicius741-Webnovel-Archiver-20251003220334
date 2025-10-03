"""
Fetcher Factory module for dynamically selecting the appropriate fetcher based on URL patterns.
"""
import re
from typing import Dict, Type, Pattern
from urllib.parse import urlparse

from webnovel_archiver.utils.logger import get_logger
from .base_fetcher import BaseFetcher
from .royalroad_fetcher import RoyalRoadFetcher
from . import UnsupportedSourceError

logger = get_logger(__name__)


class FetcherFactory:
    """
    Factory class that selects the appropriate fetcher implementation based on the story URL.
    
    This factory uses URL pattern matching to determine which fetcher to instantiate.
    New sources can be added by registering their URL patterns and corresponding fetcher classes.
    """
    
    # Registry mapping compiled regex patterns to fetcher classes
    _fetcher_registry: Dict[Pattern, Type[BaseFetcher]] = {}
    
    @classmethod
    def _initialize_registry(cls):
        """Initialize the fetcher registry with default patterns."""
        if not cls._fetcher_registry:
            # Register RoyalRoad fetcher
            cls.register_fetcher(
                pattern=r'^https?://(?:www\.)?royalroad\.com/fiction/\d+',
                fetcher_class=RoyalRoadFetcher
            )
            logger.debug("Fetcher registry initialized with default patterns")
    
    @classmethod
    def register_fetcher(cls, pattern: str, fetcher_class: Type[BaseFetcher]):
        """
        Register a new fetcher with its URL pattern.
        
        Args:
            pattern: Regular expression pattern to match URLs
            fetcher_class: The fetcher class to instantiate for matching URLs
        """
        compiled_pattern = re.compile(pattern, re.IGNORECASE)
        cls._fetcher_registry[compiled_pattern] = fetcher_class
        logger.info(f"Registered fetcher {fetcher_class.__name__} for pattern: {pattern}")
    
    @classmethod
    def get_fetcher(cls, story_url: str) -> BaseFetcher:
        """
        Get the appropriate fetcher instance for the given story URL.
        
        Args:
            story_url: The URL of the story to fetch
            
        Returns:
            An instance of the appropriate fetcher class
            
        Raises:
            UnsupportedSourceError: If no fetcher is registered for the URL pattern
        """
        cls._initialize_registry()
        
        # Normalize URL
        story_url = story_url.strip()
        
        # Log the URL being processed
        logger.debug(f"Selecting fetcher for URL: {story_url}")
        
        # Try to match against registered patterns
        for pattern, fetcher_class in cls._fetcher_registry.items():
            if pattern.match(story_url):
                logger.info(f"Selected {fetcher_class.__name__} for URL: {story_url}")
                return fetcher_class()
        
        # No matching pattern found
        parsed_url = urlparse(story_url)
        domain = parsed_url.netloc
        logger.error(f"No fetcher found for domain: {domain} (URL: {story_url})")
        raise UnsupportedSourceError(
            url=story_url,
            message=f"No fetcher registered for domain: {domain}. Supported sources: {cls.get_supported_sources()}"
        )
    
    @classmethod
    def get_supported_sources(cls) -> list:
        """
        Get a list of supported source domains.
        
        Returns:
            List of supported domain names
        """
        cls._initialize_registry()
        
        supported = []
        for pattern in cls._fetcher_registry.keys():
            # Extract domain hints from patterns
            pattern_str = pattern.pattern
            if 'royalroad' in pattern_str.lower():
                supported.append('royalroad.com')
            elif 'mocksite' in pattern_str.lower():
                supported.append('mocksite.com')
            # Add more domain extraction logic as new fetchers are added
            
        return list(set(supported))  # Remove duplicates
    
    @classmethod
    def clear_registry(cls):
        """Clear the fetcher registry. Mainly useful for testing."""
        cls._fetcher_registry.clear()
        logger.debug("Fetcher registry cleared")


# Optional: Create convenience function
def get_fetcher_for_url(story_url: str) -> BaseFetcher:
    """
    Convenience function to get a fetcher for a URL.
    
    Args:
        story_url: The URL of the story to fetch
        
    Returns:
        An instance of the appropriate fetcher class
        
    Raises:
        UnsupportedSourceError: If no fetcher is registered for the URL pattern
    """
    return FetcherFactory.get_fetcher(story_url)