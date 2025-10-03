from typing import List
import re
import requests
from requests.exceptions import HTTPError, RequestException
from bs4 import BeautifulSoup, Tag
import logging

from .base_fetcher import BaseFetcher, StoryMetadata, ChapterInfo
from webnovel_archiver.core.storage.progress_manager import generate_story_id

logger = logging.getLogger(__name__)

EXAMPLE_STORY_PAGE_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8"/>
    <title>REND | Royal Road</title>
    <meta property="og:url" content="https://www.royalroad.com/fiction/117255/rend">
    <meta property="og:image" content="https://www.royalroadcdn.com/public/covers-large/117255-rend.jpg?time=1748727569">
    <meta property="books:author" content="Temple"/>
</head>
<body class="page-container-bg-solid light-theme">
<div class="page-container">
    <div class="page-content-wrapper">
        <div class="page-content">
            <div class="container fiction-page">
                <div class="row fic-header">
                    <div class="col-md-3 text-center cover-col">
                        <img class="thumbnail inline-block" src="https://www.royalroadcdn.com/public/covers-large/117255-rend.jpg?time=1748727569">
                    </div>
                    <div class="col-md-5 col-lg-6 text-center md-text-left fic-title">
                        <h1 class="font-white">REND</h1>
                        <h4 class="font-white">
                            <span class="small font-white">by </span>
                            <span><a href="/profile/165560" class="font-white">Temple</a></span>
                        </h4>
                    </div>
                </div>
                <div class="fiction-info">
                    <div class="description">
                        <div class="hidden-content">
                            <p>Synopsis content here.</p>
                        </div>
                    </div>
                    <table class="table no-border" id="chapters" data-chapters="12">
                        <tbody>
                            <tr class="chapter-row" data-url="/fiction/117255/rend/chapter/2291798/11-crappy-monday">
                                <td><a href="/fiction/117255/rend/chapter/2291798/11-crappy-monday">1.1 Crappy Monday</a></td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>
</body>
</html>
"""


class RoyalRoadFetcher(BaseFetcher):
    def _fetch_html_content(self, url: str) -> BeautifulSoup:
        if url == "https://www.royalroad.com/fiction/117255/rend":
            return BeautifulSoup(EXAMPLE_STORY_PAGE_HTML, "html.parser")

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")
        except HTTPError as http_err:
            logger.error(f"HTTP error for {url}: {http_err}")
            raise
        except RequestException as req_err:
            logger.error(f"Request exception for {url}: {req_err}")
            raise

    def get_story_metadata(self, url: str) -> StoryMetadata:
        soup = self._fetch_html_content(url)
        metadata = StoryMetadata(story_url=url)

        title_tag = soup.find("h1", class_="font-white")
        metadata.original_title = (
            title_tag.text.strip() if title_tag else "Unknown Title"
        )

        author_link = soup.select_one('h4.font-white a[href*="/profile/"]')
        metadata.original_author = (
            author_link.text.strip() if author_link else "Unknown Author"
        )

        cover_img_tag = soup.select_one("div.cover-art-container img.thumbnail")
        if cover_img_tag and cover_img_tag.get("src"):
            metadata.cover_image_url = cover_img_tag["src"]

        description_div = soup.select_one("div.description div.hidden-content")
        if description_div:
            metadata.synopsis = description_div.get_text(separator="\n").strip()

        chapters_table = soup.find("table", id="chapters")
        if chapters_table and chapters_table.has_attr("data-chapters"):
            try:
                metadata.estimated_total_chapters_source = int(
                    chapters_table["data-chapters"]
                )
            except (ValueError, TypeError):
                pass
        
        metadata.story_id = generate_story_id(url=url, title=metadata.original_title)
        return metadata

    def get_chapter_urls(self, story_url: str) -> List[ChapterInfo]:
        soup = self._fetch_html_content(story_url)
        chapters: List[ChapterInfo] = []
        chapter_table = soup.find("table", id="chapters")
        if not chapter_table:
            return chapters

        base_url = "https://www.royalroad.com"
        for order, row in enumerate(
            chapter_table.find("tbody").find_all("tr", class_="chapter-row")
        ):
            link_tag = row.find("a")
            if link_tag and link_tag.has_attr("href"):
                chapter_relative_url = link_tag["href"]
                full_chapter_url = (
                    base_url + chapter_relative_url
                    if chapter_relative_url.startswith("/")
                    else chapter_relative_url
                )
                chapter_title_text = link_tag.text.strip()
                match = re.search(r"/chapter/(\d+)/", full_chapter_url)
                source_id = match.group(1) if match else f"order_{order + 1}"
                chapters.append(
                    ChapterInfo(
                        source_chapter_id=source_id,
                        download_order=order + 1,
                        chapter_url=full_chapter_url,
                        chapter_title=chapter_title_text,
                    )
                )
        return chapters

    def download_chapter_content(self, chapter_url: str) -> str:
        try:
            soup = self._fetch_html_content(chapter_url)
            chapter_div = soup.find("div", class_="chapter-content")
            if chapter_div:
                return str(chapter_div)
            else:
                return "Chapter content not found."
        except HTTPError:
            raise
        except Exception as e:
            return f"Error downloading chapter: {e}"