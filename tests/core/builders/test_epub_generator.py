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
