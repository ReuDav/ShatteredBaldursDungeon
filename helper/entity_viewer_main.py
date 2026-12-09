"""Frozen entry point for the standalone enemy / boss / NPC 3D viewer."""

from __future__ import annotations

import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from helper.entity_viewer import main  # noqa: E402


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
