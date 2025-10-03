import json
import os
import re
import datetime
from typing import Dict, Optional, Any
from urllib.parse import urlparse

from webnovel_archiver.core.fetchers.base_fetcher import StoryMetadata, ChapterInfo

DEFAULT_WORKSPACE_ROOT = "workspace"
ARCHIVAL_STATUS_DIR = "archival_status"


class ProgressManager:
    def __init__(self, story_id: str, workspace: str = DEFAULT_WORKSPACE_ROOT):
        self.story_id = story_id
        self.workspace = workspace
        self.progress_filepath = os.path.join(
            workspace, ARCHIVAL_STATUS_DIR, story_id, "progress_status.json"
        )
        self.progress_data = self._load_progress()

    def _get_new_progress_structure(self) -> Dict[str, Any]:
        return {
            "story_id": self.story_id,
            "story_url": None,
            "original_title": None,
            "original_author": None,
            "cover_image_url": None,
            "synopsis": None,
            "estimated_total_chapters_source": None,
            "last_downloaded_chapter_url": None,
            "next_chapter_to_download_url": None,
            "downloaded_chapters": [],
            "last_epub_processing": {
                "timestamp": None,
                "chapters_included_in_last_volume": None,
                "generated_epub_files": [],
            },
            "sentence_removal_config_used": None,
            "cloud_backup_status": {
                "last_successful_sync_timestamp": None,
                "service_name": None,
                "uploaded_epubs": [],
                "progress_file_uploaded_timestamp": None,
                "cloud_progress_file_id": None,
            },
        }

    def _load_progress(self) -> Dict[str, Any]:
        if os.path.exists(self.progress_filepath):
            try:
                with open(self.progress_filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return self._get_new_progress_structure()
        else:
            return self._get_new_progress_structure()

    def save_progress(self) -> None:
        os.makedirs(os.path.dirname(self.progress_filepath), exist_ok=True)
        with open(self.progress_filepath, "w", encoding="utf-8") as f:
            json.dump(self.progress_data, f, indent=2, ensure_ascii=False)

    def get_progress(self) -> Dict[str, Any]:
        return self.progress_data

    def update_metadata(self, metadata: StoryMetadata) -> None:
        self.progress_data["story_url"] = metadata.story_url
        self.progress_data["original_title"] = metadata.original_title
        self.progress_data["original_author"] = metadata.original_author
        self.progress_data["cover_image_url"] = metadata.cover_image_url
        self.progress_data["synopsis"] = metadata.synopsis
        self.progress_data[
            "estimated_total_chapters_source"
        ] = metadata.estimated_total_chapters_source

    def add_chapter(
        self,
        chapter_info: ChapterInfo,
        raw_filename: str,
        processed_filename: Optional[str],
    ) -> None:
        chapter_detail_entry = {
            "source_chapter_id": chapter_info.source_chapter_id,
            "download_order": chapter_info.download_order,
            "chapter_url": chapter_info.chapter_url,
            "chapter_title": chapter_info.chapter_title,
            "local_raw_filename": raw_filename,
            "local_processed_filename": processed_filename,
            "download_timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        }
        self.progress_data["downloaded_chapters"].append(chapter_detail_entry)
        self.progress_data["last_downloaded_chapter_url"] = chapter_info.chapter_url

    def update_epub_processing_status(self, epub_processing_info: Dict[str, Any]):
        self.progress_data["last_epub_processing"] = epub_processing_info


def generate_story_id(url: Optional[str] = None, title: Optional[str] = None) -> str:
    if url:
        parsed_url = urlparse(url)
        path_parts = [part for part in parsed_url.path.split("/") if part]

        if "royalroad.com" in parsed_url.netloc and "fiction" in path_parts:
            try:
                fiction_index = path_parts.index("fiction")
                if fiction_index + 1 < len(path_parts):
                    return path_parts[fiction_index + 2]
            except (ValueError, IndexError):
                pass

        if path_parts:
            base_id = path_parts[-1]
        else:
            base_id = parsed_url.netloc.replace("www.", "")
    elif title:
        base_id = title
    else:
        return f"story_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"

    s_id = base_id.lower()
    s_id = re.sub(r"\s+", "-", s_id)
    s_id = re.sub(r"[^a-z0-9_-]", "", s_id)
    s_id = s_id[:50]

    if not s_id:
        return f"story_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"

    return s_id.strip("-_")