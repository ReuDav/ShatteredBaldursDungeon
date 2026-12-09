"""Unit tests.  Run with: python -m unittest discover -s tests -t ."""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

from game.paths import SAVE_DIR_ENV

# Every test resolves saves into a throwaway ``saves/`` folder.  The save menu,
# the slot list and the legacy migration normally work on ``<game>/saves``;
# redirecting them here keeps a test run from migrating or deleting a real save.
_TEMP_ROOT = Path(tempfile.mkdtemp(prefix="sbd-tests-"))
os.environ[SAVE_DIR_ENV] = str(_TEMP_ROOT / "saves")
atexit.register(shutil.rmtree, _TEMP_ROOT, True)
