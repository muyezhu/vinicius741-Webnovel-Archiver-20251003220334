# Fetcher Module Documentation

## Overview

The fetcher module is responsible for extracting story metadata and chapter content from various webnovel sources. It uses a factory pattern to dynamically select the appropriate fetcher based on the story URL.

## Architecture

### Key Components

1. **BaseFetcher** (`base_fetcher.py`): Abstract base class defining the interface all fetchers must implement
2. **FetcherFactory** (`fetcher_factory.py`): Factory class that selects the appropriate fetcher based on URL patterns
3. **Source-specific fetchers** (e.g., `royalroad_fetcher.py`): Concrete implementations for each supported source

### Factory Pattern

The `FetcherFactory` uses URL pattern matching to determine which fetcher to instantiate:

```python
from webnovel_archiver.core.fetchers import FetcherFactory

# Automatically selects the correct fetcher
fetcher = FetcherFactory.get_fetcher("https://www.royalroad.com/fiction/123/story")
# Returns: RoyalRoadFetcher instance
```

## Adding a New Source

To add support for a new webnovel source, follow these steps:

### 1. Create a New Fetcher Class

Create a new file `yoursite_fetcher.py` in the `fetchers` directory:

```python
from typing import List
import requests
from bs4 import BeautifulSoup

from .base_fetcher import BaseFetcher, StoryMetadata, ChapterInfo
from webnovel_archiver.utils.logger import get_logger

logger = get_logger(__name__)

class YourSiteFetcher(BaseFetcher):
    def get_story_metadata(self, url: str) -> StoryMetadata:
        """Fetch and parse story metadata from the main story page."""
        # Implementation details
        pass
    
    def get_chapter_urls(self, story_url: str) -> List[ChapterInfo]:
        """Fetch and parse the list of chapters."""
        # Implementation details
        pass
    
    def download_chapter_content(self, chapter_url: str) -> str:
        """Download raw HTML content of a single chapter."""
        # Implementation details
        pass
```

### 2. Register the Fetcher

Update `fetcher_factory.py` to register your new fetcher:

```python
# In FetcherFactory._initialize_registry() method, add:
cls.register_fetcher(
    pattern=r'^https?://(?:www\.)?yoursite\.com/story/\d+',
    fetcher_class=YourSiteFetcher
)
```

Also update the `get_supported_sources` method:

```python
# In the pattern matching logic, add:
elif 'yoursite' in pattern_str.lower():
    supported.append('yoursite.com')
```

### 3. Write Tests

Create `test_yoursite_fetcher.py` in the `tests/core/fetchers/` directory:

```python
import unittest
from webnovel_archiver.core.fetchers.yoursite_fetcher import YourSiteFetcher

class TestYourSiteFetcher(unittest.TestCase):
    def setUp(self):
        self.fetcher = YourSiteFetcher()
    
    def test_get_story_metadata(self):
        # Test metadata extraction
        pass
    
    def test_get_chapter_urls(self):
        # Test chapter list extraction
        pass
    
    def test_download_chapter_content(self):
        # Test chapter content download
        pass
```

### 4. Update Documentation

Add your source to the list of supported sources in the main README.

## Error Handling

When no fetcher is available for a URL, the factory raises `UnsupportedSourceError`:

```python
from webnovel_archiver.core.fetchers import FetcherFactory, UnsupportedSourceError

try:
    fetcher = FetcherFactory.get_fetcher("https://unsupported.com/story/123")
except UnsupportedSourceError as e:
    print(f"Error: {e}")
    # Output: Error: No fetcher registered for domain: unsupported.com. Supported sources: ['royalroad.com']
```

## Best Practices

1. **Use logging**: Always log important operations and errors using the module logger
2. **Handle errors gracefully**: Catch and handle network errors, parsing errors, etc.
3. **Respect rate limits**: Add appropriate delays between requests to avoid overloading servers
4. **Test with real data**: Include integration tests with actual story URLs when possible
5. **Follow the interface**: Ensure your fetcher implements all methods from `BaseFetcher`

## Currently Supported Sources

- **RoyalRoad** (`royalroad.com`): Full support for story metadata, chapter lists, and content download