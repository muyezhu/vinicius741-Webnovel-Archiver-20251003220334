import os
import datetime
from typing import Dict, List, Any, Optional, Tuple
from ebooklib import epub
import uuid

from webnovel_archiver.utils.logger import get_logger
from webnovel_archiver.core.storage.progress_manager import (
    load_progress,
    save_progress,
    DEFAULT_WORKSPACE_ROOT
)

# Constants
PROCESSED_CONTENT_DIR = "processed_content"
EBOOKS_DIR = "ebooks"

logger = get_logger(__name__)


class EPUBGenerator:
    """
    Generates EPUB files from processed HTML content.
    Supports both single-volume and multi-volume generation.
    """
    
    def __init__(self, workspace_root: str = DEFAULT_WORKSPACE_ROOT):
        self.workspace_root = workspace_root
        
    def generate_epub(
        self, 
        story_id: str, 
        chapters_per_volume: Optional[int] = None,
        custom_title: Optional[str] = None,
        force_regenerate: bool = False
    ) -> List[str]:
        """
        Generate EPUB file(s) for a story.
        
        Args:
            story_id: The unique identifier for the story
            chapters_per_volume: If set, split into multiple volumes with this many chapters each
            custom_title: Override the title from metadata
            force_regenerate: Regenerate even if EPUBs already exist
            
        Returns:
            List of generated EPUB filenames
        """
        logger.info(f"Starting EPUB generation for story_id: {story_id}")
        
        # Load progress data
        progress_data = load_progress(story_id, self.workspace_root)
        
        # Get story metadata
        metadata = self._extract_metadata(progress_data, custom_title)
        
        # Get list of processed chapters
        chapters = self._get_processed_chapters(progress_data)
        
        if not chapters:
            logger.warning(f"No processed chapters found for story_id: {story_id}")
            return []
            
        logger.info(f"Found {len(chapters)} processed chapters")
        
        # Determine volume strategy
        if chapters_per_volume and chapters_per_volume > 0:
            volumes = self._split_into_volumes(chapters, chapters_per_volume)
            logger.info(f"Splitting into {len(volumes)} volumes with up to {chapters_per_volume} chapters each")
        else:
            volumes = [chapters]  # Single volume with all chapters
            logger.info("Creating single volume with all chapters")
            
        # Generate EPUBs
        generated_files = []
        for volume_num, volume_chapters in enumerate(volumes, 1):
            epub_filename = self._generate_single_epub(
                story_id,
                metadata,
                volume_chapters,
                volume_num if len(volumes) > 1 else None,
                len(volumes) if len(volumes) > 1 else None
            )
            generated_files.append(epub_filename)
            
        # Update progress data
        self._update_progress_data(progress_data, generated_files, len(chapters))
        save_progress(story_id, progress_data, self.workspace_root)
        
        logger.info(f"EPUB generation completed. Generated {len(generated_files)} file(s)")
        return generated_files
        
    def _extract_metadata(self, progress_data: Dict[str, Any], custom_title: Optional[str]) -> Dict[str, str]:
        """Extract story metadata from progress data."""
        return {
            'title': custom_title or progress_data.get('original_title', 'Unknown Title'),
            'author': progress_data.get('original_author', 'Unknown Author'),
            'story_url': progress_data.get('story_url', ''),
            'cover_image_url': progress_data.get('cover_image_url', ''),
            'synopsis': progress_data.get('synopsis', ''),
            'story_id': progress_data.get('story_id', '')
        }
        
    def _get_processed_chapters(self, progress_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get list of processed chapters sorted by download order."""
        chapters = []
        for chapter_data in progress_data.get('downloaded_chapters', []):
            if chapter_data.get('local_processed_filename'):
                chapters.append(chapter_data)
                
        # Sort by download_order
        chapters.sort(key=lambda x: x.get('download_order', 0))
        return chapters
        
    def _split_into_volumes(self, chapters: List[Dict[str, Any]], chapters_per_volume: int) -> List[List[Dict[str, Any]]]:
        """Split chapters into volumes."""
        volumes = []
        for i in range(0, len(chapters), chapters_per_volume):
            volumes.append(chapters[i:i + chapters_per_volume])
        return volumes
        
    def _generate_single_epub(
        self,
        story_id: str,
        metadata: Dict[str, str],
        chapters: List[Dict[str, Any]],
        volume_num: Optional[int] = None,
        total_volumes: Optional[int] = None
    ) -> str:
        """Generate a single EPUB file."""
        # Create EPUB book
        book = epub.EpubBook()
        
        # Set metadata
        title = metadata['title']
        if volume_num:
            title = f"{title} - Volume {volume_num}"
            
        book.set_identifier(f"{metadata['story_id']}-{uuid.uuid4()}")
        book.set_title(title)
        book.set_language('en')
        book.add_author(metadata['author'])
        
        if metadata['story_url']:
            book.add_metadata('DC', 'source', metadata['story_url'])
            
        # Add description/synopsis if available
        if metadata['synopsis']:
            book.add_metadata('DC', 'description', metadata['synopsis'])
            
        # Create chapters
        epub_chapters = []
        spine = ['nav']  # Navigation will be first in spine
        
        for idx, chapter_data in enumerate(chapters):
            epub_chapter = self._create_epub_chapter(story_id, chapter_data, idx + 1)
            if epub_chapter:
                book.add_item(epub_chapter)
                epub_chapters.append(epub_chapter)
                spine.append(epub_chapter)
                
        # Add navigation
        book.toc = epub_chapters
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        
        # Set spine
        book.spine = spine
        
        # Generate filename
        if volume_num:
            filename = f"{story_id}_volume_{str(volume_num).zfill(3)}.epub"
        else:
            filename = f"{story_id}.epub"
            
        # Ensure ebooks directory exists
        ebooks_path = os.path.join(self.workspace_root, EBOOKS_DIR, story_id)
        os.makedirs(ebooks_path, exist_ok=True)
        
        # Write EPUB file
        epub_filepath = os.path.join(ebooks_path, filename)
        epub.write_epub(epub_filepath, book, {})
        
        logger.info(f"Generated EPUB: {epub_filepath}")
        return filename
        
    def _create_epub_chapter(self, story_id: str, chapter_data: Dict[str, Any], chapter_num: int) -> Optional[epub.EpubHtml]:
        """Create an EPUB chapter from processed HTML."""
        # Read processed HTML content
        processed_filepath = os.path.join(
            self.workspace_root,
            PROCESSED_CONTENT_DIR,
            story_id,
            chapter_data['local_processed_filename']
        )
        
        try:
            with open(processed_filepath, 'r', encoding='utf-8') as f:
                html_content = f.read()
        except IOError as e:
            logger.error(f"Failed to read processed file {processed_filepath}: {e}")
            return None
            
        # Create EPUB chapter
        chapter_id = f"chapter_{str(chapter_num).zfill(4)}"
        epub_chapter = epub.EpubHtml(
            title=chapter_data.get('chapter_title', f'Chapter {chapter_num}'),
            file_name=f"{chapter_id}.xhtml",
            lang='en'
        )
        
        # Wrap content in proper HTML structure if needed
        if not html_content.strip().startswith('<!DOCTYPE') and not html_content.strip().startswith('<html'):
            html_content = f"""<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
    <title>{chapter_data.get('chapter_title', f'Chapter {chapter_num}')}</title>
</head>
<body>
    <h1>{chapter_data.get('chapter_title', f'Chapter {chapter_num}')}</h1>
    {html_content}
</body>
</html>"""
        
        epub_chapter.content = html_content
        return epub_chapter
        
    def _update_progress_data(self, progress_data: Dict[str, Any], generated_files: List[str], chapters_included: int):
        """Update progress data with EPUB generation information."""
        progress_data['last_epub_processing'] = {
            'timestamp': datetime.datetime.utcnow().isoformat() + 'Z',
            'chapters_included_in_last_volume': chapters_included,
            'generated_epub_files': generated_files
        }
        

    def update_existing_volumes(
        self,
        story_id: str,
        chapters_per_volume: int,
        custom_title: Optional[str] = None
    ) -> List[str]:
        """
        Update existing volumes or create new ones when adding more chapters to a story.
        
        This method checks if new chapters have been added since the last EPUB generation
        and either updates the last volume or creates new volumes as needed.
        """
        logger.info(f"Checking for volume updates for story_id: {story_id}")
        
        # Load progress data
        progress_data = load_progress(story_id, self.workspace_root)
        
        # Get last EPUB processing info
        last_epub_info = progress_data.get('last_epub_processing', {})
        last_generated_files = last_epub_info.get('generated_epub_files', [])
        last_chapter_count = last_epub_info.get('chapters_included_in_last_volume', 0)
        
        # Get current chapter count
        current_chapters = self._get_processed_chapters(progress_data)
        current_chapter_count = len(current_chapters)
        
        if current_chapter_count <= last_chapter_count:
            logger.info("No new chapters to process")
            return last_generated_files
            
        # Determine which chapters need to be added
        new_chapters_count = current_chapter_count - last_chapter_count
        logger.info(f"Found {new_chapters_count} new chapters to add")
        
        # Re-generate all volumes with new chapter distribution
        return self.generate_epub(
            story_id,
            chapters_per_volume=chapters_per_volume,
            custom_title=custom_title,
            force_regenerate=True
        )


if __name__ == '__main__':
    # Basic test
    import tempfile
    import shutil
    import json
    
    # Create a temporary workspace for testing
    test_workspace = tempfile.mkdtemp()
    
    try:
        # Create test story structure
        test_story_id = "test-story-123"
        
        # Create directories
        os.makedirs(os.path.join(test_workspace, "archival_status", test_story_id), exist_ok=True)
        os.makedirs(os.path.join(test_workspace, "processed_content", test_story_id), exist_ok=True)
        
        # Create test processed content
        test_chapters = [
            {"filename": "chapter_00001_ch1_clean.html", "title": "Chapter 1: The Beginning", "content": "<p>This is chapter 1 content.</p>"},
            {"filename": "chapter_00002_ch2_clean.html", "title": "Chapter 2: The Journey", "content": "<p>This is chapter 2 content.</p>"},
            {"filename": "chapter_00003_ch3_clean.html", "title": "Chapter 3: The End", "content": "<p>This is chapter 3 content.</p>"},
        ]
        
        for chapter in test_chapters:
            filepath = os.path.join(test_workspace, "processed_content", test_story_id, chapter["filename"])
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(chapter["content"])
                
        # Create test progress data
        progress_data = {
            "story_id": test_story_id,
            "story_url": "https://example.com/story/123",
            "original_title": "Test Story",
            "original_author": "Test Author",
            "synopsis": "This is a test story for EPUB generation.",
            "downloaded_chapters": [
                {
                    "source_chapter_id": f"ch{i+1}",
                    "download_order": i+1,
                    "chapter_url": f"https://example.com/story/123/chapter/{i+1}",
                    "chapter_title": chapter["title"],
                    "local_processed_filename": chapter["filename"],
                    "download_timestamp": datetime.datetime.utcnow().isoformat() + "Z"
                }
                for i, chapter in enumerate(test_chapters)
            ]
        }
        
        # Save progress data
        progress_filepath = os.path.join(test_workspace, "archival_status", test_story_id, "progress_status.json")
        with open(progress_filepath, 'w', encoding='utf-8') as f:
            json.dump(progress_data, f, indent=2)
            
        # Test EPUB generation
        logger.info("Testing EPUB generation...")
        generator = EPUBGenerator(workspace_root=test_workspace)
        
        # Test single volume
        logger.info("Testing single volume generation...")
        generated_files = generator.generate_epub(test_story_id)
        logger.info(f"Generated files: {generated_files}")
        
        # Verify file exists
        epub_path = os.path.join(test_workspace, "ebooks", test_story_id, generated_files[0])
        assert os.path.exists(epub_path), f"EPUB file not found: {epub_path}"
        logger.info(f"✓ Single volume EPUB created successfully: {epub_path}")
        
        # Test multi-volume
        logger.info("\nTesting multi-volume generation...")
        generated_files = generator.generate_epub(test_story_id, chapters_per_volume=2)
        logger.info(f"Generated files: {generated_files}")
        
        assert len(generated_files) == 2, f"Expected 2 volumes, got {len(generated_files)}"
        for file in generated_files:
            epub_path = os.path.join(test_workspace, "ebooks", test_story_id, file)
            assert os.path.exists(epub_path), f"EPUB file not found: {epub_path}"
        logger.info("✓ Multi-volume EPUBs created successfully")
        
        logger.info("\nAll tests passed!")
        
    finally:
        # Clean up
        shutil.rmtree(test_workspace)
        logger.info("Test workspace cleaned up")