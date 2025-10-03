import unittest
import os
import shutil
from ebooklib import epub
from unittest.mock import MagicMock

from webnovel_archiver.core.builders.epub_generator import EPUBGenerator
from webnovel_archiver.core.storage.progress_manager import ProgressManager


class TestEPUBGenerator(unittest.TestCase):
    def setUp(self):
        self.test_workspace = "temp_test_workspace"
        self.story_id = "test_story"
        self.ebook_title = "Test Story Title"

        self.mock_progress_manager = MagicMock(spec=ProgressManager)
        self.mock_progress_manager.workspace = self.test_workspace
        self.mock_progress_manager.story_id = self.story_id

        self.processed_content_dir = os.path.join(
            self.test_workspace, "processed_content", self.story_id
        )
        os.makedirs(self.processed_content_dir, exist_ok=True)

    def tearDown(self):
        if os.path.exists(self.test_workspace):
            shutil.rmtree(self.test_workspace)

    def _create_dummy_chapter_files(self, count):
        chapters = []
        for i in range(1, count + 1):
            chapter_data = {
                "download_order": i,
                "chapter_title": f"Chapter {i}",
                "local_processed_filename": f"chap_{i}_clean.html",
            }
            chapters.append(chapter_data)
            filepath = os.path.join(
                self.processed_content_dir, chapter_data["local_processed_filename"]
            )
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"<html><body><h1>Chapter {i}</h1></body></html>")
        return chapters

    def test_generate_single_epub(self):
        chapters = self._create_dummy_chapter_files(3)
        mock_progress = {
            "original_author": "Test Author",
            "downloaded_chapters": chapters,
        }
        self.mock_progress_manager.get_progress.return_value = mock_progress

        generator = EPUBGenerator(self.mock_progress_manager)
        generated_files = generator.generate_epub(self.ebook_title)

        self.assertEqual(len(generated_files), 1)
        epub_path = generated_files[0]
        self.assertTrue(os.path.exists(epub_path))
        
        book = epub.read_epub(epub_path)
        self.assertEqual(len(list(book.get_items_of_type(epub.EpubHtml))), 3)

    def test_generate_multiple_volumes(self):
        chapters = self._create_dummy_chapter_files(5)
        mock_progress = {
            "original_author": "Test Author",
            "downloaded_chapters": chapters,
        }
        self.mock_progress_manager.get_progress.return_value = mock_progress

        generator = EPUBGenerator(self.mock_progress_manager)
        generated_files = generator.generate_epub(self.ebook_title, chapters_per_volume=2)

        self.assertEqual(len(generated_files), 3)

        book1 = epub.read_epub(generated_files[0])
        self.assertEqual(len(list(book1.get_items_of_type(epub.EpubHtml))), 2)

        book3 = epub.read_epub(generated_files[2])
        self.assertEqual(len(list(book3.get_items_of_type(epub.EpubHtml))), 1)

    def test_generate_epub_no_chapters(self):
        mock_progress = {"original_author": "Test Author", "downloaded_chapters": []}
        self.mock_progress_manager.get_progress.return_value = mock_progress

        generator = EPUBGenerator(self.mock_progress_manager)
        generated_files = generator.generate_epub(self.ebook_title)

        self.assertEqual(len(generated_files), 0)


if __name__ == "__main__":
    unittest.main()