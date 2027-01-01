"""A wide flight of steps that one really walks down (floor 10, to the caves).

``level.stairwell`` is ``(x, y, w, h)`` in tiles: STAIRS tiles that lead south
and sink with every step.  Everywhere else the floor lies at height 0.
No pygame here.
"""

from __future__ import annotations

from game.config import TILE

#: One step, in tiles: how deep it is and how far it drops.
RUN, DROP = 0.5, 0.2
#: This many rows before the bottom the next floor takes over.
LAST_ROWS = 1.6


def height_at(level, px: float, py: float) -> float:
    """Height of the ground under a point, in tiles (0, or less on the steps)."""
    well = getattr(level, "stairwell", None)
    if well is None:
        return 0.0
    x, y, w, h = well
    along = py / TILE - y
    if along <= 0.0 or along > h or not x <= px / TILE < x + w:
        return 0.0
    # Evened out, so that neither the hero nor the camera hops.
    return -min(along * 1.2, DROP * (along / RUN + 0.5), DROP * h / RUN)


def at_the_bottom(level, px: float, py: float) -> bool:
    well = getattr(level, "stairwell", None)
    if well is None:
        return False
    x, y, w, h = well
    return x <= px / TILE < x + w and y + h - LAST_ROWS <= py / TILE <= y + h
