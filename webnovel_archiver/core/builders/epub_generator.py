import logging
import os
from typing import List, Optional
from ebooklib import epub
from webnovel_archiver.core.storage.progress_manager import ProgressManager

logger = logging.getLogger(__name__)


class EPUBGenerator:
    def __init__(self, progress_manager: ProgressManager):
        self.progress_manager = progress_manager
        self.output_path = os.path.join(
            self.progress_manager.workspace,
            "ebooks",
            self.progress_manager.story_id,
        )
        os.makedirs(self.output_path, exist_ok=True)

    def generate_epub(
        self, ebook_title: str, chapters_per_volume: Optional[int] = None
    ) -> List[str]:
        logger.info(
            "Starting EPUB generation for story: %s", self.progress_manager.story_id
        )

        progress_data = self.progress_manager.get_progress()
        all_chapters_data = sorted(
            progress_data["downloaded_chapters"], key=lambda x: x["download_order"]
        )

        if not all_chapters_data:
            logger.warning("No chapters downloaded, skipping EPUB generation.")
            return []

        generated_files = []

        if chapters_per_volume and chapters_per_volume > 0:
            volume_chunks = [
                all_chapters_data[i : i + chapters_per_volume]
                for i in range(0, len(all_chapters_data), chapters_per_volume)
            ]
        else:
            volume_chunks = [all_chapters_data]

        for i, chapter_chunk in enumerate(volume_chunks):
            volume_num = i + 1
            is_multi_volume = len(volume_chunks) > 1

            book = epub.EpubBook()
            book.set_identifier(f"{self.progress_manager.story_id}_vol_{volume_num}")
            volume_title = (
                f"{ebook_title} Vol {volume_num}" if is_multi_volume else ebook_title
            )
            book.set_title(volume_title)
            book.set_language("en")
            book.add_author(progress_data.get("original_author", "Unknown Author"))

            epub_chapters = []
            for chapter_data in chapter_chunk:
                if not chapter_data.get("local_processed_filename"):
                    logger.warning(
                        "Chapter %s is missing processed filename, skipping.",
                        chapter_data.get("chapter_title", "Unknown"),
                    )
                    continue

                processed_content_path = os.path.join(
                    self.progress_manager.workspace,
                    "processed_content",
                    self.progress_manager.story_id,
                    chapter_data["local_processed_filename"],
                )

                if not os.path.exists(processed_content_path):
                    logger.warning(
                        "Processed content for chapter %s not found. Skipping.",
                        chapter_data["chapter_title"],
                    )
                    continue

                with open(processed_content_path, "r", encoding="utf-8") as f:
                    content = f.read()

                file_name = f'chap_{chapter_data["download_order"]}.xhtml'
                epub_chapter = epub.EpubHtml(
                    title=chapter_data["chapter_title"],
                    file_name=file_name,
                    lang="en",
                )
                epub_chapter.set_content(content)
                
                # Monkey-patching to fix EbookLib's inconsistent API
                # The NCX generator requires a 'uid' attribute on TOC items.
                uid = file_name.replace(".xhtml", "")
                epub_chapter.id = uid
                epub_chapter.uid = uid
                
                epub_chapters.append(epub_chapter)

            for chapter in epub_chapters:
                book.add_item(chapter)

            book.toc = tuple(epub_chapters)
            book.spine = ["nav"] + epub_chapters
            book.add_item(epub.EpubNcx())
            book.add_item(epub.EpubNav())

            epub_filename = (
                f"{ebook_title}_Vol_{volume_num}.epub"
                if is_multi_volume
                else f"{ebook_title}.epub"
            )
            epub_filepath = os.path.join(self.output_path, epub_filename)
            epub.write_epub(epub_filepath, book, {})
            generated_files.append(epub_filepath)
            logger.info("EPUB volume generated successfully at: %s", epub_filepath)

        return generated_files