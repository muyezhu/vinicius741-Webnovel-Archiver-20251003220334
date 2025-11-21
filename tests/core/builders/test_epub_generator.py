from pathlib import Path

import pytest

from webnovel_archiver.core.builders.epub_generator import EPUBGenerator


@pytest.fixture
def sample_progress():
    return {
        "story_id": "test-story",
        "story_url": "https://example.com/story",
        "original_title": "My Story",
        "original_author": "Author Name",
        "downloaded_chapters": [],
        "last_epub_processing": {},
    }


def _write_chapter_files(workspace: Path, story_id: str, chapters: int) -> list[dict]:
    processed_dir = workspace / "processed_content" / story_id
    processed_dir.mkdir(parents=True, exist_ok=True)

    chapter_entries = []
    for index in range(1, chapters + 1):
        processed_name = f"chapter_{index:05d}_clean.html"
        (processed_dir / processed_name).write_text(
            f"<h1>Chapter {index}</h1><p>Content {index}</p>",
            encoding="utf-8",
        )
        chapter_entries.append(
            {
                "source_chapter_id": f"chap-{index}",
                "download_order": index,
                "chapter_url": f"https://example.com/story/{index}",
                "chapter_title": f"Chapter {index}",
                "local_raw_filename": f"chapter_{index:05d}.html",
                "local_processed_filename": processed_name,
                "download_timestamp": "2024-01-01T00:00:00Z",
            }
        )
    return chapter_entries


def test_generate_single_volume(tmp_path: Path, sample_progress: dict) -> None:
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    chapters = _write_chapter_files(workspace, story_id, 3)
    sample_progress["downloaded_chapters"] = chapters

    generator = EPUBGenerator(str(workspace))
    result = generator.generate(story_id, sample_progress)

    ebooks_dir = workspace / "ebooks" / story_id
    output_file = ebooks_dir / "my_story.epub"

    assert output_file.exists(), "Expected single volume EPUB to be created"
    assert result.chapters_included_in_last_volume == 3
    assert result.generated_epub_files == ["my_story.epub"]


def test_generate_multi_volume(tmp_path: Path, sample_progress: dict) -> None:
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    chapters = _write_chapter_files(workspace, story_id, 5)
    sample_progress["downloaded_chapters"] = chapters

    # create stale epub to ensure cleanup occurs
    stale_dir = workspace / "ebooks" / story_id
    stale_dir.mkdir(parents=True, exist_ok=True)
    stale_file = stale_dir / "old_file.epub"
    stale_file.write_text("stale", encoding="utf-8")

    generator = EPUBGenerator(str(workspace))
    result = generator.generate(story_id, sample_progress, chapters_per_volume=2)

    expected_files = {
        "my_story_Vol_01.epub",
        "my_story_Vol_02.epub",
        "my_story_Vol_03.epub",
    }
    generated = set(result.generated_epub_files)

    assert generated == expected_files
    for file_name in expected_files:
        assert (stale_dir / file_name).exists()
    assert not stale_file.exists(), "Obsolete EPUB files should be removed"
    assert result.chapters_included_in_last_volume == 1


def test_generate_requires_processed_chapters(tmp_path: Path, sample_progress: dict) -> None:
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    generator = EPUBGenerator(str(workspace))

    with pytest.raises(ValueError):
        generator.generate(story_id, sample_progress)

def test_generate_raises_on_missing_processed_file(
    tmp_path: Path, sample_progress: dict
) -> None:
    """Verify that generation fails if a chapter file is missing from disk."""
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    # Write two chapter files, but the progress data will reference three.
    chapters = _write_chapter_files(workspace, story_id, 2)
    chapters.append(
        {
            "source_chapter_id": "chap-3",
            "download_order": 3,
            "chapter_title": "Chapter 3",
            "local_processed_filename": "chapter_00003_clean.html",
        }
    )
    sample_progress["downloaded_chapters"] = chapters

    generator = EPUBGenerator(str(workspace))

    # The file for chapter 3 does not exist, so this should fail.
    with pytest.raises(FileNotFoundError):
        generator.generate(story_id, sample_progress)


@pytest.mark.parametrize(
    ("original_title", "expected_filename"),
    [
        ("My Story", "my_story.epub"),  # Falls back to original_title
        (None, "test-story.epub"),  # Falls back to story_id
        ("  ", "test-story.epub"),  # Whitespace title, falls back to story_id
    ],
)
def test_generate_uses_fallback_title(
    tmp_path: Path,
    sample_progress: dict,
    original_title: str | None,
    expected_filename: str,
) -> None:
    """Verify the EPUB filename falls back correctly when no title is provided."""
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    chapters = _write_chapter_files(workspace, story_id, 1)
    sample_progress["downloaded_chapters"] = chapters
    sample_progress["original_title"] = original_title

    generator = EPUBGenerator(str(workspace))
    # Call generate without the ebook_title argument to test the fallback.
    generator.generate(story_id, sample_progress)

    output_file = workspace / "ebooks" / story_id / expected_filename
    assert output_file.exists()

def test_generate_handles_malformed_progress_data(
    tmp_path: Path, sample_progress: dict
) -> None:
    """Verify the generator ignores invalid entries in 'downloaded_chapters'."""
    workspace = tmp_path / "workspace"
    story_id = "test-story"
    # Create one valid chapter file.
    valid_chapters = _write_chapter_files(workspace, story_id, 1)

    # Mix valid data with malformed entries.
    sample_progress["downloaded_chapters"] = [
        None,  # Invalid entry
        valid_chapters[0],  # Valid entry
        "a string",  # Invalid entry
        {"download_order": 3, "local_processed_filename": None},  # Missing filename
    ]

    generator = EPUBGenerator(str(workspace))
    # The generator should succeed by only processing the one valid chapter.
    result = generator.generate(story_id, sample_progress)

    assert len(result.generated_epub_files) == 1
    assert result.chapters_included_in_last_volume == 1