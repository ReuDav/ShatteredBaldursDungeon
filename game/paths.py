"""Operating system independent user-data and save locations.

Settings live in the platform's per-user data directory.  Save games live in a
``saves/`` folder next to the game itself (the project root in a source
checkout, the folder that holds the executable in a PyInstaller build), so a
portable copy of the game carries its saves with it.  On Windows this resolves
to a ``C:\\...`` path whenever the game itself is on ``C:``; if that folder is
read-only the per-user data directory is used as a fallback.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_DIR_NAME = "dungeon-of-the-eye"
SAVE_DIR_ENV = "DOTEYE_SAVE_DIR"
SETTINGS_DIR_ENV = "DOTEYE_SETTINGS_DIR"


def user_data_dir() -> Path:
    """Return (and create) the per-user data directory for this game."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = Path(base) / "DungeonOfTheEye"
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "DungeonOfTheEye"
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
        path = Path(base) / APP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def project_root() -> Path:
    """Folder that holds the game: the exe's folder, or the repository root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _override_dir(env_name: str) -> Path | None:
    """Return (and create) the folder named by an environment override."""
    override = os.environ.get(env_name, "").strip()
    if not override:
        return None
    path = Path(override).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    """Path of ``settings.json``, optionally redirected for tests.

    ``DOTEYE_SETTINGS_DIR`` points the file at a throwaway folder, which the
    test suite sets so no test can read or overwrite real settings.
    """
    override = _override_dir(SETTINGS_DIR_ENV)
    if override is not None:
        return override / "settings.json"
    return user_data_dir() / "settings.json"


def save_dir() -> Path:
    """Directory for the encrypted save slots (``<game>/saves``).

    Created on demand.  ``DOTEYE_SAVE_DIR`` redirects it, which the test suite
    uses so its save-menu tests get a throwaway folder instead of the real
    slots.  A read-only installation falls back to the per-user data directory
    instead of failing the save.
    """
    override = _override_dir(SAVE_DIR_ENV)
    if override is not None:
        return override
    path = project_root() / "saves"
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        with probe.open("w", encoding="utf-8") as fh:
            fh.write("ok")
        probe.unlink(missing_ok=True)
        return path
    except OSError:
        fallback = user_data_dir() / "saves"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def load_settings() -> dict:
    try:
        with settings_path().open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data: dict) -> None:
    try:
        with settings_path().open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except OSError:
        # Losing settings must never crash a run.
        pass
