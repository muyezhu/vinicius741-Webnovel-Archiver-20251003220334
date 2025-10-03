import unittest
import os
import shutil
import json
import re # Not strictly needed for these tests yet, but good for consistency
from unittest.mock import patch, MagicMock, call # Added call for checking multiple echo calls

from webnovel_archiver.cli.handlers import migration_handler
import webnovel_archiver.core.storage.progress_manager as pm
from webnovel_archiver.core.path_manager import PathManager
from webnovel_archiver.core.storage.progress_manager import (
    PROGRESS_FILE_VERSION # For verifying progress file structure if needed
)

# Define a specific test workspace to avoid conflicts
TEST_MIGRATION_WORKSPACE = "test_migration_workspace_cli_handler"

class TestMigrationHandler(unittest.TestCase):
    def setUp(self):
        self.test_workspace = TEST_MIGRATION_WORKSPACE
        if os.path.exists(self.test_workspace):
            shutil.rmtree(self.test_workspace)

        self.archival_status_path = os.path.join(self.test_workspace, PathManager.ARCHIVAL_STATUS_DIR_NAME)
        self.ebooks_path = os.path.join(self.test_workspace, PathManager.EBOOKS_DIR_NAME)

        os.makedirs(self.archival_status_path, exist_ok=True)
        os.makedirs(self.ebooks_path, exist_ok=True)

        # Patch ConfigManager for all tests in this class
        self.config_manager_patch = patch('webnovel_archiver.cli.contexts.ConfigManager')
        self.mock_config_manager_constructor = self.config_manager_patch.start()
        self.mock_config_instance = self.mock_config_manager_constructor.return_value
        self.mock_config_instance.get_workspace_path.return_value = self.test_workspace

        # Patch click.style to make assertions on echo easier
        self.click_style_patch = patch('click.style', side_effect=lambda text, **kwargs: text)
        self.mock_click_style = self.click_style_patch.start()

    def tearDown(self):
        self.config_manager_patch.stop()
        self.click_style_patch.stop()
        if os.path.exists(self.test_workspace):
            shutil.rmtree(self.test_workspace)

    def _create_legacy_story(self, legacy_id: str, numerical_id: str, json_story_id_override: str = None, create_ebook_dir: bool = True, story_url_segment: str = None):
        story_archival_path = os.path.join(self.archival_status_path, legacy_id)
        os.makedirs(story_archival_path, exist_ok=True)

        # Determine the story_id to be written into the JSON file
        actual_json_story_id = json_story_id_override if json_story_id_override else legacy_id

        progress_data = pm._get_new_progress_structure(actual_json_story_id) # Use the determined ID for the structure

        # Use a consistent or provided slug for the URL
        slug_for_url = story_url_segment if story_url_segment else legacy_id.split('-', 1)[1] if '-' in legacy_id else "test-slug"
        progress_data["story_url"] = f"https://www.royalroad.com/fiction/{numerical_id}/{slug_for_url}"
        progress_data["original_title"] = f"Title for {legacy_id}"

        progress_file_path = os.path.join(story_archival_path, "progress_status.json")
        with open(progress_file_path, 'w', encoding='utf-8') as f:
            json.dump(progress_data, f, indent=2)

        if create_ebook_dir:
            story_ebook_path = os.path.join(self.ebooks_path, legacy_id)
            os.makedirs(story_ebook_path, exist_ok=True)
            # Create a dummy file in ebook dir to check if it's moved
            with open(os.path.join(story_ebook_path, "dummy.epub"), 'w') as f:
                 f.write("dummy content")

        return story_archival_path, progress_file_path

    @patch('click.echo')
    def test_single_story_migration_success(self, mock_click_echo):
        legacy_id = "12345-old-title"
        numerical_id = "12345"
        new_id = f"royalroad-{numerical_id}"
        self._create_legacy_story(legacy_id, numerical_id)

        migration_handler(story_id=legacy_id, migration_type="royalroad-legacy-id")

        self.assertFalse(os.path.exists(os.path.join(self.archival_status_path, legacy_id)), "Legacy archival directory should be removed.")
        self.assertFalse(os.path.exists(os.path.join(self.ebooks_path, legacy_id)), "Legacy ebooks directory should be removed.")

        new_archival_path = os.path.join(self.archival_status_path, new_id)
        new_ebook_path = os.path.join(self.ebooks_path, new_id)
        self.assertTrue(os.path.isdir(new_archival_path), "New archival directory should exist.")
        self.assertTrue(os.path.isdir(new_ebook_path), "New ebooks directory should exist.")
        self.assertTrue(os.path.exists(os.path.join(new_ebook_path, "dummy.epub")), "Dummy epub file should be in new ebook path.")


        progress_file_in_new_dir = os.path.join(new_archival_path, "progress_status.json")
        self.assertTrue(os.path.exists(progress_file_in_new_dir), "Progress file should exist in new directory.")
        with open(progress_file_in_new_dir, 'r') as f:
            content = json.load(f)
        self.assertEqual(content.get("story_id"), new_id, "Story ID in progress file should be updated.")
        mock_click_echo.assert_any_call(f"\nSuccessfully completed full migration for 1 story/stories.")


    @patch('click.echo')
    def test_all_stories_migration_success(self, mock_click_echo):
        # Story 1: Standard legacy
        self._create_legacy_story("111-one", "111", story_url_segment="one")
        # Story 2: Another standard legacy
        self._create_legacy_story("222-two", "222", story_url_segment="two")
        # Story 3: Non-matching format (should be ignored by scan)
        self._create_legacy_story("other-source-story", "000", story_url_segment="other-source") # Numerical ID 000 for consistency
        # Story 4: Already migrated format (should be ignored by scan, or if processed, handled gracefully)
        self._create_legacy_story("royalroad-777", "777", json_story_id_override="royalroad-777", story_url_segment="already-migrated")

        migration_handler(story_id=None, migration_type="royalroad-legacy-id")

        # Assert Story 1 migrated
        self.assertFalse(os.path.exists(os.path.join(self.archival_status_path, "111-one")))
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, "royalroad-111")))
        with open(os.path.join(self.archival_status_path, "royalroad-111", "progress_status.json"), 'r') as f:
            self.assertEqual(json.load(f).get("story_id"), "royalroad-111")

        # Assert Story 2 migrated
        self.assertFalse(os.path.exists(os.path.join(self.archival_status_path, "222-two")))
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, "royalroad-222")))
        with open(os.path.join(self.archival_status_path, "royalroad-222", "progress_status.json"), 'r') as f:
            self.assertEqual(json.load(f).get("story_id"), "royalroad-222")

        # Assert Story 3 (non-matching) is untouched
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, "other-source-story")))
        with open(os.path.join(self.archival_status_path, "other-source-story", "progress_status.json"), 'r') as f:
            self.assertEqual(json.load(f).get("story_id"), "other-source-story") # Should remain original

        # Assert Story 4 (already migrated) is untouched (or handled gracefully)
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, "royalroad-777")))
        with open(os.path.join(self.archival_status_path, "royalroad-777", "progress_status.json"), 'r') as f:
            self.assertEqual(json.load(f).get("story_id"), "royalroad-777")

        mock_click_echo.assert_any_call(f"\nSuccessfully completed full migration for 2 story/stories.")


    @patch('click.echo')
    def test_migration_non_existent_story_id(self, mock_click_echo):
        story_id = "99999-non-existent"
        migration_handler(story_id=story_id, migration_type="royalroad-legacy-id")
        
        expected_error_msg = f"Error: Specified legacy story ID directory '{story_id}' not found in {self.archival_status_path}."
        mock_click_echo.assert_any_call(expected_error_msg, err=True)


    @patch('click.echo')
    def test_migration_invalid_migration_type(self, mock_click_echo):
        self._create_legacy_story("123-to-ignore", "123")
        migration_handler(story_id="123-to-ignore", migration_type="invalid-type")

        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, "123-to-ignore")), "Story directory should not be changed.")
        
        expected_error_msg = (
            "Error: Migration type 'invalid-type' is not supported. "
            "Currently, only 'royalroad-legacy-id' is available."
        )
        mock_click_echo.assert_any_call(expected_error_msg, err=True)

    @patch('click.echo')
    def test_migration_idempotency(self, mock_click_echo):
        legacy_id = "333-idem-test"
        numerical_id = "333"
        new_id = f"royalroad-{numerical_id}"
        self._create_legacy_story(legacy_id, numerical_id)

        # First migration
        migration_handler(story_id=legacy_id, migration_type="royalroad-legacy-id")
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, new_id)))
        self.assertFalse(os.path.isdir(os.path.join(self.archival_status_path, legacy_id)))
        mock_click_echo.assert_any_call(f"\nSuccessfully completed full migration for 1 story/stories.")

        # Call again with the old ID (should find nothing to process with this ID)
        migration_handler(story_id=legacy_id, migration_type="royalroad-legacy-id")
        expected_error_msg = f"Error: Specified legacy story ID directory '{legacy_id}' not found in {self.archival_status_path}."
        mock_click_echo.assert_any_call(expected_error_msg, err=True)

        # Call again with story_id=None (scan mode)
        migration_handler(story_id=None, migration_type="royalroad-legacy-id")
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, new_id))) # Still there
        mock_click_echo.assert_any_call("No legacy stories found matching the criteria for migration.")


        # Call with the new ID (should be skipped gracefully)
        migration_handler(story_id=new_id, migration_type="royalroad-legacy-id")
        expected_warning_msg = (f"Provided story ID '{new_id}' does not match the expected legacy RoyalRoad format "
                                f"(e.g., '12345-some-title'). Skipping this ID.")
        mock_click_echo.assert_any_call(expected_warning_msg, err=True)


    @patch('click.echo')
    def test_migration_target_exists_warning(self, mock_click_echo):
        legacy_id = "444-conflict"
        numerical_id = "444"
        new_id = f"royalroad-{numerical_id}"

        self._create_legacy_story(legacy_id, numerical_id)
        # Manually create the target directory for archival_status
        os.makedirs(os.path.join(self.archival_status_path, new_id), exist_ok=True)
        # Also for ebooks to make the test consistent
        os.makedirs(os.path.join(self.ebooks_path, new_id), exist_ok=True)


        migration_handler(story_id=legacy_id, migration_type="royalroad-legacy-id")

        # Assert legacy archival path still exists because target existed
        self.assertTrue(os.path.isdir(os.path.join(self.archival_status_path, legacy_id)))
        # Assert legacy ebook path might also exist if that rename was also skipped
        self.assertTrue(os.path.isdir(os.path.join(self.ebooks_path, legacy_id)))

        # Check for warning message
        mock_click_echo.assert_any_call(f"  Warning: Target directory '{os.path.join(self.archival_status_path, new_id)}' already exists. Skipping rename for this path. Manual check may be required.", err=True)
        
        # Check for the final summary message
        expected_summary = f"Migration for story ID '{legacy_id}' was not completed. Check previous messages for details (e.g., if it was invalid, not found, or failed during processing)."
        mock_click_echo.assert_any_call(expected_summary)


    @patch('click.echo')
    def test_migration_story_id_in_json_already_correct(self, mock_click_echo):
        legacy_id = "555-json-ok"
        numerical_id = "555"
        new_id = f"royalroad-{numerical_id}"

        # Create legacy story but override the story_id in its progress.json to be the *new* ID
        self._create_legacy_story(legacy_id, numerical_id, json_story_id_override=new_id)

        migration_handler(story_id=legacy_id, migration_type="royalroad-legacy-id")

        # Directories should be renamed
        self.assertFalse(os.path.exists(os.path.join(self.archival_status_path, legacy_id)))
        new_archival_path = os.path.join(self.archival_status_path, new_id)
        self.assertTrue(os.path.isdir(new_archival_path))

        # JSON story_id should remain new_id, and handler should indicate no update was needed for JSON content
        progress_file_in_new_dir = os.path.join(new_archival_path, "progress_status.json")
        with open(progress_file_in_new_dir, 'r') as f:
            content = json.load(f)
        self.assertEqual(content.get("story_id"), new_id)

        mock_click_echo.assert_any_call(f"  INFO: Story ID in '{progress_file_in_new_dir}' is already '{new_id}'. No update needed.")
        mock_click_echo.assert_any_call(f"\nSuccessfully completed full migration for 1 story/stories.")


if __name__ == '__main__':
    unittest.main()
