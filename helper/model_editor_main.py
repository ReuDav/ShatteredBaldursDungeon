"""Entry point for the standalone model editor executable."""
from __future__ import annotations

import os
import sys

# Ensure project root is on sys.path when running frozen or from helper/.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("SDL_VIDEODRIVER", "windows")
# Allow headless-ish import of pygame.
try:
    import pygame  # noqa: F401
except Exception:
    pass

from helper.model_editor import main

if __name__ == "__main__":
    main()