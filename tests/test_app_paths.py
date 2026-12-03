import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from app_paths import get_data_dir


class AppPathTests(unittest.TestCase):
    def test_development_data_stays_with_project(self):
        project_dir = Path(__file__).resolve().parents[1]
        self.assertEqual(get_data_dir(), project_dir)

    def test_packaged_macos_data_uses_application_support(self):
        home = Path("/Users/example")
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "platform", "darwin"),
            patch.object(Path, "home", return_value=home),
        ):
            self.assertEqual(
                get_data_dir(),
                home / "Library" / "Application Support" / "LarneTestChecker",
            )


if __name__ == "__main__":
    unittest.main()
