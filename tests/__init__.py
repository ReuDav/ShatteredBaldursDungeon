"""Unit tests.  Run with: python -m unittest discover -s tests -t ."""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

from game.paths import SAVE_DIR_ENV, SETTINGS_DIR_ENV

# Every test resolves saves and settings into throwaway folders.  The save
# menu, the slot list and the legacy migration normally work on
# ``<game>/saves``; settings normally live in the per-user data directory.
# Redirecting both here keeps a test run from migrating or deleting a real
# save, and from reading or overwriting the developer's real settings.json.
_TEMP_ROOT = Path(tempfile.mkdtemp(prefix="sbd-tests-"))
os.environ[SAVE_DIR_ENV] = str(_TEMP_ROOT / "saves")
os.environ[SETTINGS_DIR_ENV] = str(_TEMP_ROOT / "settings")
atexit.register(shutil.rmtree, _TEMP_ROOT, True)
