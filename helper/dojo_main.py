"""Entry point of the standalone SBD_Dojo executable.

Usage:
    SBD_Dojo.exe
    SBD_Dojo.exe --smoke-test
    SBD_Dojo.exe --headless --screenshot verification_screenshots/dojo_smoke.png
"""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path


def _ensure_root() -> None:
    if getattr(sys, "frozen", False):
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
    from tools.dojo.runner import main
    sys.exit(main())
