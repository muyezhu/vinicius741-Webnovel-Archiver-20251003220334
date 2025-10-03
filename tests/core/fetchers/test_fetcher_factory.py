import pytest

from webnovel_archiver.core.fetchers import (
    RoyalRoadFetcher,
    UnsupportedSourceError,
    get_fetcher_for_url,
)


@pytest.mark.parametrize(
    "story_url",
    [
        "https://www.royalroad.com/fiction/12345/example-story",
        "https://royalroad.com/fiction/12345/example-story",
        "https://subdomain.royalroad.com/fiction/12345/example-story",
    ],
)
def test_get_fetcher_for_url_supported(story_url):
    fetcher = get_fetcher_for_url(story_url)
    assert isinstance(fetcher, RoyalRoadFetcher)


def test_get_fetcher_for_url_unsupported():
    with pytest.raises(UnsupportedSourceError):
        get_fetcher_for_url("https://www.example.com/story/1")


def test_get_fetcher_for_url_invalid_url():
    with pytest.raises(UnsupportedSourceError):
        get_fetcher_for_url("not-a-valid-url")
