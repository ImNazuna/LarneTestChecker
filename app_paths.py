"""Paths for development runs and packaged desktop builds."""

import os
import sys
from pathlib import Path

APP_NAME = "LarneTestChecker"


def get_data_dir():
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME

    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_NAME


DATA_DIR = get_data_dir()
CONFIG_PATH = DATA_DIR / "config.json"
LOG_DIR = DATA_DIR / "logs"
