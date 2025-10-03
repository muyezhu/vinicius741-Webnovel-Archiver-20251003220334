"""EPUB generation utilities for the Webnovel Archiver."""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from ebooklib import epub

from webnovel_archiver.core.storage.progress_manager import DEFAULT_WORKSPACE_ROOT

PROCESSED_CONTENT_DIR = "processed_content"
EBOOKS_DIR = "ebooks"


@dataclass
class EPUBGenerationResult:
    """Metadata about the outcome of the EPUB generation process."""

    timestamp: str
    chapters_included_in_last_volume: int
    generated_epub_files: List[str]

    def to_progress_dict(self) -> Dict[str, object]:
        return {
            "timestamp": self.timestamp,
            "chapters_included_in_last_volume": self.chapters_included_in_last_volume,
            "generated_epub_files": list(self.generated_epub_files),
        }


class EPUBGenerator:
    """Generate EPUB files for a story based on processed HTML content."""

    def __init__(self, workspace_root: str = DEFAULT_WORKSPACE_ROOT) -> None:
        self.workspace_root = workspace_root

    def generate(
        self,
        story_id: str,
        progress_data: Dict[str, object],
        *,
        chapters_per_volume: Optional[int] = None,
        ebook_title: Optional[str] = None,
    ) -> EPUBGenerationResult:
        """Generate EPUB volumes for the provided story.

        Args:
            story_id: Identifier for the story, used for locating content folders.
            progress_data: Current progress information for the story. The structure
                is the same as the JSON saved via ``ProgressManager``.
            chapters_per_volume: Optional maximum number of chapters per volume. If
                ``None`` or ``<= 0`` all chapters are placed in a single volume.
            ebook_title: Optional human friendly title for the EPUB. If omitted the
                ``original_title`` from ``progress_data`` is used, falling back to
                ``story_id``.

        Returns:
            An :class:`EPUBGenerationResult` with information for
            ``progress_status.json`` updates.
        """

        if chapters_per_volume is not None and chapters_per_volume <= 0:
            chapters_per_volume = None

        chapters = self._collect_chapters(progress_data)
        if not chapters:
            raise ValueError("No processed chapters available for EPUB generation.")

        processed_dir = Path(self.workspace_root) / PROCESSED_CONTENT_DIR / story_id
        if not processed_dir.exists():
            raise FileNotFoundError(
                f"Processed content directory does not exist: {processed_dir}"
            )

        chapter_groups = self._group_chapters(chapters, chapters_per_volume)

        ebooks_dir = Path(self.workspace_root) / EBOOKS_DIR / story_id
        ebooks_dir.mkdir(parents=True, exist_ok=True)

        base_title = self._determine_title(progress_data, ebook_title, story_id)
        safe_filename_prefix = self._slugify(base_title)

        generated_files: List[str] = []
        for volume_index, volume_chapters in enumerate(chapter_groups, start=1):
            book = epub.EpubBook()
            book.set_identifier(f"{story_id}-vol-{volume_index}")
            book.set_language("en")

            volume_title = (
                f"{base_title} - Volume {volume_index}"
                if len(chapter_groups) > 1
                else base_title
            )
            book.set_title(volume_title)

            author = (progress_data.get("original_author") or "Unknown Author")
            if isinstance(author, str):
                book.add_author(author)

            # Add metadata for the source as custom fields for reference.
            original_url = progress_data.get("story_url")
            if isinstance(original_url, str):
                book.add_metadata("DC", "source", original_url)

            toc_entries = []
            spine_items: List[epub.EpubHtml] = []

            for chapter in volume_chapters:
                processed_filename = chapter["local_processed_filename"]
                chapter_title = chapter.get("chapter_title") or "Untitled Chapter"

                processed_path = processed_dir / processed_filename
                if not processed_path.exists():
                    raise FileNotFoundError(
                        f"Processed chapter file missing: {processed_path}"
                    )

                chapter_content = processed_path.read_text(encoding="utf-8")

                # Ensure file names in the EPUB are unique and end with .xhtml.
                xhtml_filename = self._generate_xhtml_filename(chapter)

                epub_chapter = epub.EpubHtml(
                    title=chapter_title,
                    file_name=xhtml_filename,
                    lang="en",
                )
                epub_chapter.content = chapter_content

                book.add_item(epub_chapter)
                toc_entries.append(epub_chapter)
                spine_items.append(epub_chapter)

            book.toc = toc_entries
            book.spine = ["nav", *spine_items]

            # Required navigation files.
            book.add_item(epub.EpubNcx())
            book.add_item(epub.EpubNav())

            file_name = (
                f"{safe_filename_prefix}_Vol_{volume_index:02d}.epub"
                if len(chapter_groups) > 1
                else f"{safe_filename_prefix}.epub"
            )

            output_path = ebooks_dir / file_name
            epub.write_epub(str(output_path), book)
            generated_files.append(file_name)

        self._clean_obsolete_epubs(ebooks_dir, generated_files)

        result = EPUBGenerationResult(
            timestamp=datetime.datetime.now(datetime.UTC).isoformat().replace(
                "+00:00", "Z"
            ),
            chapters_included_in_last_volume=len(chapter_groups[-1]),
            generated_epub_files=generated_files,
        )
        return result

    def _collect_chapters(self, progress_data: Dict[str, object]) -> List[Dict[str, object]]:
        chapters = []
        downloaded = progress_data.get("downloaded_chapters", [])
        if not isinstance(downloaded, Iterable):
            return chapters

        for entry in downloaded:
            if not isinstance(entry, dict):
                continue
            filename = entry.get("local_processed_filename")
            if not filename:
                continue
            chapters.append(entry)
        chapters.sort(key=lambda c: c.get("download_order", 0))
        return chapters

    def _group_chapters(
        self,
        chapters: List[Dict[str, object]],
        chapters_per_volume: Optional[int],
    ) -> List[List[Dict[str, object]]]:
        if chapters_per_volume is None:
            return [chapters]

        grouped: List[List[Dict[str, object]]] = []
        current: List[Dict[str, object]] = []
        for chapter in chapters:
            current.append(chapter)
            if len(current) == chapters_per_volume:
                grouped.append(current)
                current = []
        if current:
            grouped.append(current)
        return grouped

    def _determine_title(
        self,
        progress_data: Dict[str, object],
        ebook_title: Optional[str],
        story_id: str,
    ) -> str:
        if ebook_title:
            return ebook_title
        original_title = progress_data.get("original_title")
        if isinstance(original_title, str) and original_title.strip():
            return original_title.strip()
        return story_id

    def _slugify(self, value: str) -> str:
        # A simple slugifier for filenames: replace whitespace with underscore,
        # remove problematic characters and collapse repeats.
        import re

        value = value.strip().lower()
        value = re.sub(r"\s+", "_", value)
        value = re.sub(r"[^a-z0-9_\-]+", "", value)
        value = re.sub(r"_+", "_", value).strip("_")
        return value or "story"

    def _generate_xhtml_filename(self, chapter: Dict[str, object]) -> str:
        order = chapter.get("download_order")
        if isinstance(order, int):
            base = f"chapter_{order:05d}"
        else:
            base = self._slugify(str(chapter.get("source_chapter_id", "chapter")))
        return f"{base}.xhtml"

    def _clean_obsolete_epubs(self, ebooks_dir: Path, generated: Iterable[str]) -> None:
        desired = set(generated)
        for file in ebooks_dir.glob("*.epub"):
            if file.name not in desired:
                try:
                    file.unlink()
                except OSError:
                    # If the file cannot be removed, ignore quietly for now.
                    pass
