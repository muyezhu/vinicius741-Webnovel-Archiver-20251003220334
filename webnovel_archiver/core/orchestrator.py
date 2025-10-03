import os
import datetime
from typing import Optional
import requests
import shutil

from webnovel_archiver.utils.logger import get_logger
from .fetchers.royalroad_fetcher import RoyalRoadFetcher
from .storage.progress_manager import ProgressManager
from .parsers.html_cleaner import HTMLCleaner
from .builders.epub_generator import EPUBGenerator

logger = get_logger(__name__)

RAW_CONTENT_DIR = "raw_content"
PROCESSED_CONTENT_DIR = "processed_content"


def archive_story(
    story_url: str,
    workspace_root: str,
    ebook_title: Optional[str] = None,
    chapters_per_volume: Optional[int] = None,
) -> None:
    logger.info(f"Starting archiving process for: {story_url}")

    fetcher = RoyalRoadFetcher()

    try:
        metadata = fetcher.get_story_metadata(story_url)
        logger.info(f"Successfully fetched metadata. Title: {metadata.original_title}")
    except requests.exceptions.RequestException as e:
        logger.error(
            f"Failed to fetch story metadata for URL: {story_url}. Network error: {e}"
        )
        return
    except Exception as e:
        logger.error(
            f"An unexpected error occurred while fetching story metadata for URL: {story_url}. Error: {e}"
        )
        return

    progress_manager = ProgressManager(metadata.story_id, workspace_root)
    progress_manager.update_metadata(metadata)

    try:
        chapters_info_list = fetcher.get_chapter_urls(story_url)
        logger.info(f"Found {len(chapters_info_list)} chapters.")
        if not chapters_info_list:
            logger.warning("No chapters found. Aborting archival for this story.")
            return
    except requests.exceptions.RequestException as e:
        logger.error(
            f"Failed to fetch chapter list for: {metadata.original_title}. Network error: {e}"
        )
        return
    except Exception as e:
        logger.error(
            f"An unexpected error occurred while fetching chapter list for: {metadata.original_title}. Error: {e}"
        )
        return

    html_cleaner = HTMLCleaner()

    for chapter_info in chapters_info_list:
        logger.info(
            f"Processing chapter: {chapter_info.chapter_title} (URL: {chapter_info.chapter_url})"
        )

        try:
            raw_html_content = fetcher.download_chapter_content(chapter_info.chapter_url)
            if raw_html_content == "Chapter content not found.":
                logger.warning(
                    f"Content div not found for chapter: {chapter_info.chapter_title}. Skipping."
                )
                continue
        except requests.exceptions.HTTPError as e:
            logger.error(
                f"Failed to download chapter: {chapter_info.chapter_title}. HTTP Error: {e}"
            )
            continue
        except Exception as e:
            logger.error(
                f"An unexpected error occurred while downloading chapter: {chapter_info.chapter_title}. Error: {e}"
            )
            continue

        raw_filename = f"chapter_{str(chapter_info.download_order).zfill(5)}_{chapter_info.source_chapter_id}.html"
        raw_file_directory = os.path.join(
            workspace_root, RAW_CONTENT_DIR, metadata.story_id
        )
        os.makedirs(raw_file_directory, exist_ok=True)
        raw_filepath = os.path.join(raw_file_directory, raw_filename)

        try:
            with open(raw_filepath, "w", encoding="utf-8") as f:
                f.write(raw_html_content)
        except IOError as e:
            logger.error(
                f"Error saving raw content for {chapter_info.chapter_title} to {raw_filepath}: {e}"
            )
            continue

        cleaned_html_content = html_cleaner.clean_html(
            raw_html_content, source_site="royalroad"
        )
        processed_filename = f"chapter_{str(chapter_info.download_order).zfill(5)}_{chapter_info.source_chapter_id}_clean.html"
        processed_file_directory = os.path.join(
            workspace_root, PROCESSED_CONTENT_DIR, metadata.story_id
        )
        os.makedirs(processed_file_directory, exist_ok=True)
        processed_filepath = os.path.join(processed_file_directory, processed_filename)

        try:
            with open(processed_filepath, "w", encoding="utf-8") as f:
                f.write(cleaned_html_content)
        except IOError as e:
            logger.error(
                f"Error saving processed content for {chapter_info.chapter_title} to {processed_filepath}: {e}"
            )
            processed_filename = None

        progress_manager.add_chapter(chapter_info, raw_filename, processed_filename)

    progress_manager.save_progress()

    epub_generator = EPUBGenerator(progress_manager)
    final_ebook_title = (
        ebook_title or progress_manager.get_progress()["original_title"]
    )
    generated_epub_paths = epub_generator.generate_epub(
        final_ebook_title, chapters_per_volume=chapters_per_volume
    )

    if generated_epub_paths:
        epub_processing_info = {
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "chapters_included_in_last_run": len(
                progress_manager.get_progress()["downloaded_chapters"]
            ),
            "generated_epub_files": [
                os.path.basename(p) for p in generated_epub_paths
            ],
        }
        progress_manager.update_epub_processing_status(epub_processing_info)
        progress_manager.save_progress()

    logger.info(f"Archiving process completed for story ID: {metadata.story_id}")


if __name__ == "__main__":
    test_story_url = "https://www.royalroad.com/fiction/117255/rend"
    test_workspace = "temp_workspace_orchestrator_tests"
    story_id_for_run = "rend"

    logger.info(
        f"--- Preparing Test Environment: Cleaning workspace '{test_workspace}' ---"
    )
    if os.path.exists(test_workspace):
        shutil.rmtree(test_workspace)
    os.makedirs(test_workspace, exist_ok=True)

    logger.info(
        f"--- Running Orchestrator Test for: {test_story_url} (with volume division) ---"
    )
    archive_story(
        test_story_url,
        workspace_root=test_workspace,
        chapters_per_volume=5,
    )
    logger.info("--- Orchestrator Test Run Finished ---")

    logger.info("--- Verifying Created Files (Basic Checks) ---")
    progress_file_path = os.path.join(
        test_workspace, "archival_status", story_id_for_run, "progress_status.json"
    )
    ebook_dir_path = os.path.join(test_workspace, "ebooks", story_id_for_run)

    if os.path.exists(progress_file_path):
        logger.info(f"SUCCESS: Progress file found at {progress_file_path}")
    else:
        logger.error(f"FAILURE: Progress file NOT found at {progress_file_path}")

    if os.path.exists(ebook_dir_path) and os.listdir(ebook_dir_path):
        logger.info(
            f"SUCCESS: Ebook directory found and is not empty: {ebook_dir_path}"
        )
        epub_files = [f for f in os.listdir(ebook_dir_path) if f.endswith(".epub")]
        if len(epub_files) > 1:
            logger.info("SUCCESS: Multiple EPUB volumes were created as expected.")
        else:
            logger.error(
                "FAILURE: Expected multiple EPUB volumes, but only found one."
            )
    else:
        logger.error(
            f"FAILURE: Ebook directory NOT found or is empty: {ebook_dir_path}"
        )

    if os.path.exists(test_workspace):
        shutil.rmtree(test_workspace)