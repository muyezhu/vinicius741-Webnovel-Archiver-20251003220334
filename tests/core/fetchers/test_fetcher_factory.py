"""Unit tests for the FetcherFactory class."""
import pytest
from unittest.mock import Mock, patch

from webnovel_archiver.core.fetchers import (
    FetcherFactory, 
    get_fetcher_for_url,
    UnsupportedSourceError,
    RoyalRoadFetcher,
    BaseFetcher
)


class TestFetcherFactory:
    """Test cases for the FetcherFactory class."""
    
    def setup_method(self):
        """Clear the registry before each test to ensure isolation."""
        FetcherFactory.clear_registry()
    
    def teardown_method(self):
        """Clear the registry after each test."""
        FetcherFactory.clear_registry()
    
    def test_royalroad_url_returns_royalroad_fetcher(self):
        """Test that RoyalRoad URLs return a RoyalRoadFetcher instance."""
        test_urls = [
            "https://www.royalroad.com/fiction/123456/test-story",
            "http://www.royalroad.com/fiction/789/another-story",
            "https://royalroad.com/fiction/999999/story-without-www",
            "HTTPS://WWW.ROYALROAD.COM/FICTION/111/UPPERCASE-URL"  # Test case insensitivity
        ]
        
        for url in test_urls:
            fetcher = FetcherFactory.get_fetcher(url)
            assert isinstance(fetcher, RoyalRoadFetcher), f"Failed for URL: {url}"
    
    def test_unsupported_url_raises_exception(self):
        """Test that unsupported URLs raise UnsupportedSourceError."""
        unsupported_urls = [
            "https://www.scribblehub.com/series/123/test-story/",
            "https://www.webnovel.com/book/123456",
            "https://www.wattpad.com/story/123456-test",
            "https://example.com/story/123",
            "not-a-valid-url",
            ""
        ]
        
        for url in unsupported_urls:
            with pytest.raises(UnsupportedSourceError) as exc_info:
                FetcherFactory.get_fetcher(url)
            
            # Check that the exception contains the domain and has the URL attribute
            error_message = str(exc_info.value)
            assert "No fetcher registered for domain:" in error_message
            assert "Supported sources:" in error_message
            assert exc_info.value.url == url
    
    def test_custom_fetcher_registration(self):
        """Test registering a custom fetcher."""
        # Create a mock fetcher class
        class MockFetcher(BaseFetcher):
            def get_story_metadata(self, url: str):
                pass
            
            def get_chapter_urls(self, story_url: str):
                pass
            
            def download_chapter_content(self, chapter_url: str):
                pass
        
        # First ensure RoyalRoad is registered (since we clear registry in setup)
        FetcherFactory._initialize_registry()
        
        # Register the mock fetcher
        FetcherFactory.register_fetcher(
            pattern=r'^https?://(?:www\.)?mocksite\.com/story/\d+',
            fetcher_class=MockFetcher
        )
        
        # Test that it returns the correct fetcher
        fetcher = FetcherFactory.get_fetcher("https://www.mocksite.com/story/123")
        assert isinstance(fetcher, MockFetcher)
        
        # Test that RoyalRoad still works
        rr_fetcher = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/test")
        assert isinstance(rr_fetcher, RoyalRoadFetcher)
    
    def test_get_supported_sources(self):
        """Test getting list of supported sources."""
        sources = FetcherFactory.get_supported_sources()
        assert 'royalroad.com' in sources
    
    def test_convenience_function(self):
        """Test the get_fetcher_for_url convenience function."""
        fetcher = get_fetcher_for_url("https://www.royalroad.com/fiction/123/test")
        assert isinstance(fetcher, RoyalRoadFetcher)
        
        with pytest.raises(UnsupportedSourceError):
            get_fetcher_for_url("https://unsupported.com/story/123")
    
    def test_url_normalization(self):
        """Test that URLs are normalized (stripped of whitespace)."""
        urls_with_whitespace = [
            "  https://www.royalroad.com/fiction/123/test  ",
            "\nhttps://www.royalroad.com/fiction/123/test\n",
            "\t\thttps://www.royalroad.com/fiction/123/test\t\t"
        ]
        
        for url in urls_with_whitespace:
            fetcher = FetcherFactory.get_fetcher(url)
            assert isinstance(fetcher, RoyalRoadFetcher)
    
    def test_invalid_royalroad_patterns_raise_exception(self):
        """Test that invalid RoyalRoad URL patterns raise exception."""
        invalid_patterns = [
            "https://www.royalroad.com/",  # No fiction path
            "https://www.royalroad.com/fiction/",  # No ID
            "https://www.royalroad.com/fiction/abc/test",  # Non-numeric ID
            "https://www.royalroad.com/user/123456",  # User profile, not fiction
            "https://www.royalroad.com/fiction/123456",  # Missing story slug (still valid for our pattern)
        ]
        
        # Note: The last URL is actually valid according to our pattern
        # Only test the truly invalid ones
        for url in invalid_patterns[:-1]:
            with pytest.raises(UnsupportedSourceError):
                FetcherFactory.get_fetcher(url)
    
    def test_edge_cases(self):
        """Test edge cases for URL handling."""
        # Test URL with query parameters
        fetcher = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/test?chapter=1")
        assert isinstance(fetcher, RoyalRoadFetcher)
        
        # Test URL with fragment
        fetcher = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/test#comment-section")
        assert isinstance(fetcher, RoyalRoadFetcher)
    
    def test_registry_persistence(self):
        """Test that the registry persists across multiple calls."""
        # First call initializes registry
        fetcher1 = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/test")
        assert isinstance(fetcher1, RoyalRoadFetcher)
        
        # Second call should use existing registry
        fetcher2 = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/456/another")
        assert isinstance(fetcher2, RoyalRoadFetcher)
        
        # Different instances but same class
        assert fetcher1 is not fetcher2
        assert type(fetcher1) is type(fetcher2)
    
    @patch('webnovel_archiver.core.fetchers.fetcher_factory.logger')
    def test_logging(self, mock_logger):
        """Test that appropriate log messages are generated."""
        # Test successful selection
        FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/test")
        mock_logger.info.assert_called()
        
        # Test error case
        with pytest.raises(UnsupportedSourceError):
            FetcherFactory.get_fetcher("https://unsupported.com/story/123")
        mock_logger.error.assert_called()