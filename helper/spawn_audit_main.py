"""Entry point of the standalone SBD_SpawnAudit executable.

Usage:
    SBD_SpawnAudit.exe --headless
    SBD_SpawnAudit.exe --visual
    SBD_SpawnAudit.exe --headless --seeds 100 --depths 1-26
"""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path


def _ensure_root() -> None:
    if getattr(sys, "frozen", False):
        # Onefile PyInstaller: bundled modules live in _MEIPASS; the report
        # folder is resolved relative to the current working directory.
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        if str(base) not in sys.path:
            sys.path.insert(0, str(base))
    else:
        root = Path(__file__).resolve().parents[1]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))


_ensure_root()

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from tools.spawn_audit.runner import main
    sys.exit(main())
