"""Install the SFX library under assets/audio/sfx from the SPD 3.3.8 assets.

The game's sound effects are the original SPD 3.3.8 sounds
(``spd-3.3.8/core/src/main/assets/sounds/*.mp3``).  ``game.audio`` maps its
own SFX keys onto those files, so this script only has to keep the folder in
sync with the SPD asset folder:

* every ``*.wav`` in ``assets/audio/sfx`` is removed (the old synthetic set);
* every ``*.mp3`` of the SPD sounds folder is copied into ``assets/audio/sfx``.

Usage::

    python helper/generate_sfx.py [path/to/spd-3.3.8/core/src/main/assets/sounds]

Without an argument the script looks for the usual SPD locations (a
``spd-3.3.8`` folder next to the project, or in ``~/Downloads``).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game.audio import SFX_SPD_NAMES  # noqa: E402  (single source of truth)

OUT = ROOT / "assets" / "audio" / "sfx"

CANDIDATES = (
    ROOT.parent / "spd-3.3.8" / "core" / "src" / "main" / "assets" / "sounds",
    Path.home() / "Downloads" / "spd-3.3.8" / "core" / "src" / "main" / "assets" / "sounds",
)

def find_source(argv: list[str]) -> Path:
    if len(argv) > 1:
        return Path(argv[1]).expanduser().resolve()
    for candidate in CANDIDATES:
        if candidate.is_dir():
            return candidate
    raise SystemExit(
        "SPD 3.3.8 sounds folder not found. Pass it as an argument:\n"
        "  python helper/generate_sfx.py <spd-3.3.8>/core/src/main/assets/sounds"
    )


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv if argv is None else argv
    source = find_source(argv)
    mp3s = sorted(source.glob("*.mp3"))
    if not mp3s:
        raise SystemExit(f"No *.mp3 files in {source}")
    names = {p.stem for p in mp3s}
    missing = sorted(SFX_SPD_NAMES - names)
    if missing:
        raise SystemExit(f"SPD folder is missing sounds: {', '.join(missing)}")

    OUT.mkdir(parents=True, exist_ok=True)
    removed = 0
    for old in OUT.glob("*.wav"):
        old.unlink()
        removed += 1
    for mp3 in mp3s:
        shutil.copy2(mp3, OUT / mp3.name)
    extra = sorted(p.name for p in OUT.glob("*.mp3") if p.stem not in names)
    for name in extra:
        (OUT / name).unlink()
    print(f"SPD SFX installed into {OUT}: {len(mp3s)} mp3 copied, "
          f"{removed} wav removed, {len(extra)} stale mp3 removed")


if __name__ == "__main__":
    main()
