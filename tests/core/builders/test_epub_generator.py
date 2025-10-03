import unittest
import os
import tempfile
import shutil
import json
import datetime
from unittest.mock import patch, MagicMock

from webnovel_archiver.core.builders.epub_generator import EPUBGenerator
from webnovel_archiver.core.storage.progress_manager import save_progress


class TestEPUBGenerator(unittest.TestCase):
    """Unit tests for EPUBGenerator class."""
    
    def setUp(self):
        """Set up test environment."""
        self.test_workspace = tempfile.mkdtemp()
        self.test_story_id = "test-story-123"
        self.generator = EPUBGenerator(workspace_root=self.test_workspace)
        
        # Create necessary directories
        os.makedirs(os.path.join(self.test_workspace, "archival_status", self.test_story_id), exist_ok=True)
        os.makedirs(os.path.join(self.test_workspace, "processed_content", self.test_story_id), exist_ok=True)
        
    def tearDown(self):
        """Clean up test environment."""
        if os.path.exists(self.test_workspace):
            shutil.rmtree(self.test_workspace)
            
    def _create_test_progress_data(self, num_chapters=3):
        """Create test progress data with specified number of chapters."""
        chapters = []
        for i in range(num_chapters):
            chapters.append({
                "source_chapter_id": f"ch{i+1}",
                "download_order": i+1,
                "chapter_url": f"https://example.com/story/chapter/{i+1}",
                "chapter_title": f"Chapter {i+1}: Test Chapter",
                "local_raw_filename": f"chapter_{str(i+1).zfill(5)}_ch{i+1}.html",
                "local_processed_filename": f"chapter_{str(i+1).zfill(5)}_ch{i+1}_clean.html",
                "download_timestamp": datetime.datetime.utcnow().isoformat() + "Z"
            })
            
        return {
            "story_id": self.test_story_id,
            "story_url": "https://example.com/story/123",
            "original_title": "Test Story",
            "original_author": "Test Author",
            "cover_image_url": "https://example.com/cover.jpg",
            "synopsis": "This is a test story synopsis.",
            "estimated_total_chapters_source": num_chapters,
            "downloaded_chapters": chapters
        }
        
    def _create_test_html_files(self, num_chapters=3):
        """Create test HTML files for chapters."""
        for i in range(num_chapters):
            filename = f"chapter_{str(i+1).zfill(5)}_ch{i+1}_clean.html"
            filepath = os.path.join(self.test_workspace, "processed_content", self.test_story_id, filename)
            content = f"<p>This is the content of chapter {i+1}.</p>"
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
                
    def test_extract_metadata(self):
        """Test metadata extraction from progress data."""
        progress_data = self._create_test_progress_data()
        
        # Test without custom title
        metadata = self.generator._extract_metadata(progress_data, None)
        self.assertEqual(metadata['title'], 'Test Story')
        self.assertEqual(metadata['author'], 'Test Author')
        self.assertEqual(metadata['story_url'], 'https://example.com/story/123')
        self.assertEqual(metadata['story_id'], self.test_story_id)
        
        # Test with custom title
        metadata = self.generator._extract_metadata(progress_data, 'Custom Title')
        self.assertEqual(metadata['title'], 'Custom Title')
        
    def test_get_processed_chapters(self):
        """Test getting processed chapters from progress data."""
        progress_data = self._create_test_progress_data(5)
        
        # Test with all chapters having processed files
        chapters = self.generator._get_processed_chapters(progress_data)
        self.assertEqual(len(chapters), 5)
        self.assertEqual(chapters[0]['chapter_title'], 'Chapter 1: Test Chapter')
        self.assertEqual(chapters[-1]['chapter_title'], 'Chapter 5: Test Chapter')
        
        # Test with some chapters missing processed files
        progress_data['downloaded_chapters'][2]['local_processed_filename'] = None
        chapters = self.generator._get_processed_chapters(progress_data)
        self.assertEqual(len(chapters), 4)  # One chapter excluded
        
    def test_split_into_volumes(self):
        """Test splitting chapters into volumes."""
        chapters = [{'id': i} for i in range(10)]
        
        # Test even split
        volumes = self.generator._split_into_volumes(chapters, 5)
        self.assertEqual(len(volumes), 2)
        self.assertEqual(len(volumes[0]), 5)
        self.assertEqual(len(volumes[1]), 5)
        
        # Test uneven split
        volumes = self.generator._split_into_volumes(chapters, 3)
        self.assertEqual(len(volumes), 4)
        self.assertEqual(len(volumes[0]), 3)
        self.assertEqual(len(volumes[1]), 3)
        self.assertEqual(len(volumes[2]), 3)
        self.assertEqual(len(volumes[3]), 1)
        
        # Test single volume (chapters_per_volume > total chapters)
        volumes = self.generator._split_into_volumes(chapters, 20)
        self.assertEqual(len(volumes), 1)
        self.assertEqual(len(volumes[0]), 10)
        
    def test_create_epub_chapter(self):
        """Test creating an EPUB chapter from HTML content."""
        # Create test HTML file
        self._create_test_html_files(1)
        
        chapter_data = {
            'chapter_title': 'Test Chapter',
            'local_processed_filename': 'chapter_00001_ch1_clean.html',
            'source_chapter_id': 'ch1'
        }
        
        epub_chapter = self.generator._create_epub_chapter(self.test_story_id, chapter_data, 1)
        
        self.assertIsNotNone(epub_chapter)
        self.assertEqual(epub_chapter.title, 'Test Chapter')
        self.assertIn('<p>This is the content of chapter 1.</p>', epub_chapter.content)
        self.assertIn('<title>Test Chapter</title>', epub_chapter.content)
        
    def test_create_epub_chapter_missing_file(self):
        """Test handling of missing chapter file."""
        chapter_data = {
            'chapter_title': 'Missing Chapter',
            'local_processed_filename': 'nonexistent.html',
            'source_chapter_id': 'ch_missing'
        }
        
        epub_chapter = self.generator._create_epub_chapter(self.test_story_id, chapter_data, 1)
        self.assertIsNone(epub_chapter)
        
    def test_generate_epub_single_volume(self):
        """Test generating a single-volume EPUB."""
        # Create test data
        progress_data = self._create_test_progress_data(3)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        self._create_test_html_files(3)
        
        # Generate EPUB
        generated_files = self.generator.generate_epub(self.test_story_id)
        
        self.assertEqual(len(generated_files), 1)
        self.assertEqual(generated_files[0], f"{self.test_story_id}.epub")
        
        # Verify file exists
        epub_path = os.path.join(self.test_workspace, "ebooks", self.test_story_id, generated_files[0])
        self.assertTrue(os.path.exists(epub_path))
        
        # Verify progress was updated
        updated_progress = self._load_progress()
        self.assertIsNotNone(updated_progress['last_epub_processing'])
        self.assertEqual(updated_progress['last_epub_processing']['chapters_included_in_last_volume'], 3)
        self.assertEqual(updated_progress['last_epub_processing']['generated_epub_files'], generated_files)
        
    def test_generate_epub_multi_volume(self):
        """Test generating multi-volume EPUBs."""
        # Create test data for 5 chapters
        progress_data = self._create_test_progress_data(5)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        self._create_test_html_files(5)
        
        # Generate EPUBs with 2 chapters per volume
        generated_files = self.generator.generate_epub(self.test_story_id, chapters_per_volume=2)
        
        self.assertEqual(len(generated_files), 3)  # 5 chapters / 2 per volume = 3 volumes
        self.assertEqual(generated_files[0], f"{self.test_story_id}_volume_001.epub")
        self.assertEqual(generated_files[1], f"{self.test_story_id}_volume_002.epub")
        self.assertEqual(generated_files[2], f"{self.test_story_id}_volume_003.epub")
        
        # Verify all files exist
        for filename in generated_files:
            epub_path = os.path.join(self.test_workspace, "ebooks", self.test_story_id, filename)
            self.assertTrue(os.path.exists(epub_path))
            
    def test_generate_epub_no_chapters(self):
        """Test handling when no chapters are available."""
        # Create progress data with no chapters
        progress_data = self._create_test_progress_data(0)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        
        # Generate EPUB
        generated_files = self.generator.generate_epub(self.test_story_id)
        
        self.assertEqual(len(generated_files), 0)
        
    def test_generate_epub_custom_title(self):
        """Test generating EPUB with custom title."""
        # Create test data
        progress_data = self._create_test_progress_data(1)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        self._create_test_html_files(1)
        
        # Generate EPUB with custom title
        custom_title = "My Custom Title"
        generated_files = self.generator.generate_epub(
            self.test_story_id, 
            custom_title=custom_title
        )
        
        self.assertEqual(len(generated_files), 1)
        # Note: We can't easily verify the title inside the EPUB without parsing it,
        # but we've tested that the metadata extraction works correctly
        
    def test_update_existing_volumes(self):
        """Test updating volumes when new chapters are added."""
        # Create initial data with 3 chapters
        progress_data = self._create_test_progress_data(3)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        self._create_test_html_files(3)
        
        # Generate initial EPUB
        initial_files = self.generator.generate_epub(self.test_story_id, chapters_per_volume=2)
        self.assertEqual(len(initial_files), 2)  # 3 chapters -> 2 volumes
        
        # Add 2 more chapters
        progress_data = self._create_test_progress_data(5)
        save_progress(self.test_story_id, progress_data, self.test_workspace)
        self._create_test_html_files(5)
        
        # Update volumes
        updated_files = self.generator.update_existing_volumes(self.test_story_id, chapters_per_volume=2)
        self.assertEqual(len(updated_files), 3)  # 5 chapters -> 3 volumes
        
    def test_update_progress_data(self):
        """Test updating progress data with EPUB information."""
        progress_data = {}
        generated_files = ['test_volume_001.epub', 'test_volume_002.epub']
        
        self.generator._update_progress_data(progress_data, generated_files, 10)
        
        self.assertIn('last_epub_processing', progress_data)
        self.assertEqual(progress_data['last_epub_processing']['chapters_included_in_last_volume'], 10)
        self.assertEqual(progress_data['last_epub_processing']['generated_epub_files'], generated_files)
        self.assertIsNotNone(progress_data['last_epub_processing']['timestamp'])
        
    def _load_progress(self):
        """Helper to load progress data."""
        progress_path = os.path.join(
            self.test_workspace, 
            "archival_status", 
            self.test_story_id, 
            "progress_status.json"
        )
        with open(progress_path, 'r', encoding='utf-8') as f:
            return json.load(f)


if __name__ == '__main__':
    unittest.main()