"""Standalone entry point for the weapon-fit harness executable.

Build: python helper/build_exe.py --build --target weapon_fit
Output: weapon_fit_harness.exe in the project root.

The harness only reads the real weapon models, grip annotations, attack
timelines and the default whip variant (A).  It never opens or writes the
normal game saves or profiles; reports go next to the executable.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


ROOT = _root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--smoke-test" in args or "--capture" in args or "--analyze" in args:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    from helper.weapon_fit_harness import main as harness_main
    return harness_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
