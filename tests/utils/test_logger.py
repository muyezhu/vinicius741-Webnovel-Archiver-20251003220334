import unittest
import os
import logging
import shutil
import importlib

from webnovel_archiver.utils import logger as logger_module
from webnovel_archiver.utils.logger import get_logger, WORKSPACE_PATH, DEFAULT_LOGS_DIR_NAME, DEFAULT_LOG_FILE_NAME

EXPECTED_LOG_DIR = os.path.join(WORKSPACE_PATH, DEFAULT_LOGS_DIR_NAME)
EXPECTED_LOG_FILE = os.path.join(EXPECTED_LOG_DIR, DEFAULT_LOG_FILE_NAME)

class TestLogger(unittest.TestCase):

    def setUp(self):
        self.log_dir = EXPECTED_LOG_DIR
        self.log_file = EXPECTED_LOG_FILE

        # Ensure the global logger state is clean before each test
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            handler.close()
            root_logger.removeHandler(handler)
        
        # Clean up the log directory if it exists from a previous run
        if os.path.exists(self.log_dir):
            shutil.rmtree(self.log_dir)

    def tearDown(self):
        # Clean up after each test
        if os.path.exists(self.log_dir):
            shutil.rmtree(self.log_dir)

    def test_log_file_creation_and_content(self):
        # We will create a temporary handler for this test to avoid global state issues
        test_log_file = os.path.join(self.log_dir, "test_log.log")
        os.makedirs(self.log_dir, exist_ok=True)

        logger = get_logger('TestLogger')
        
        # Remove any existing handlers to ensure a clean slate
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        handler = logging.FileHandler(test_log_file)
        formatter = logging.Formatter('%(name)s - %(levelname)s - %(module)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        test_message = "This is a test log message from test_log_file_creation_and_content."
        logger.info(test_message)

        # Close the handler to ensure the log is written to disk
        handler.close()
        logger.removeHandler(handler)

        self.assertTrue(os.path.exists(test_log_file))

        with open(test_log_file, 'r', encoding='utf-8') as f:
            log_content = f.read()

        self.assertIn(test_message, log_content)
        self.assertIn("TestLogger", log_content)
        self.assertIn("INFO", log_content)
        self.assertIn("test_logger", log_content)

    def test_log_directory_creation_by_logger_module(self):
        # Reload the logger module to trigger its initialization code
        importlib.reload(logger_module)
        self.assertTrue(os.path.exists(self.log_dir),
                        f"Log directory '{self.log_dir}' was not created by the logger module.")

if __name__ == '__main__':
    unittest.main()