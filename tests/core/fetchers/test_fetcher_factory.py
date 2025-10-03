import unittest
from webnovel_archiver.core.fetchers.fetcher_factory import FetcherFactory
from webnovel_archiver.core.fetchers.royalroad_fetcher import RoyalRoadFetcher
from webnovel_archiver.core.exceptions import UnsupportedSourceError


class TestFetcherFactory(unittest.TestCase):
    def test_get_fetcher_for_royalroad(self):
        """
        Tests that the correct fetcher is returned for a RoyalRoad URL.
        """
        url = "https://www.royalroad.com/fiction/12345/some-story"
        fetcher = FetcherFactory.get_fetcher(url)
        self.assertIsInstance(fetcher, RoyalRoadFetcher)

    def test_get_fetcher_for_unsupported_url(self):
        """
        Tests that an UnsupportedSourceError is raised for an unsupported URL.
        """
        url = "https://www.unsupported.com/fiction/12345/some-story"
        with self.assertRaises(UnsupportedSourceError):
            FetcherFactory.get_fetcher(url)

    def test_get_fetcher_for_malformed_url(self):
        """
        Tests that an UnsupportedSourceError is raised for a malformed URL.
        """
        url = "not a url"
        with self.assertRaises(UnsupportedSourceError):
            FetcherFactory.get_fetcher(url)

if __name__ == '__main__':
    unittest.main()