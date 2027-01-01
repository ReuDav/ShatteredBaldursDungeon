"""The worn bronze key with the skull ("Szintkulcs") of the first two bosses.

Goo carries it: the way down from floor 5 opens only to its key.  On floor 10
it waits in one of the four side cells and opens Tengu's cell.

Nothing of this is stored apart from the key itself: a lock without a key on
the floor or in the bag is no lock, so a hero of an older save never gets stuck.
No pygame here.
"""

from __future__ import annotations

import random

from game.config import TILE

KEY = "skull_key"
GOO_FLOOR, TENGU_FLOOR = 5, 10
#: The four side cells of the prison block (top left corners are in the map).
CELLS = ((7, 12), (13, 12), (7, 18), (13, 18))


def lies_here(level) -> bool:
    return any(item.key == KEY for item in level.items)


def bars_exit(level, player) -> bool:
    """Is the way down still shut because Goo's key was not picked up?"""
    return level.floor == GOO_FLOOR and player.item_count(KEY) <= 0 and lies_here(level)


def open_exit(engine) -> None:
    """The hero stands at the gate of floor 5: the key turns, if there is one."""
    if engine.level.floor == GOO_FLOOR and engine.player.consume(KEY):
        engine._sfx("key", 0.9)
        engine.log.add("A szintkulcs elfordult: a lejárat kinyílt.", "loot")


def drop_from(boss, engine) -> None:
    level = engine.level
    x, y = (int(boss.x // TILE) + 0.5) * TILE, (int(boss.y // TILE) + 0.5) * TILE
    if not level.can_stand(x, y, 4):
        x, y = level.snap_to_floor(boss.x, boss.y, 8) or (engine.player.x, engine.player.y)
    level.drop_item(KEY, "key", x, y, allow_boss=True)
    engine.log.add("Goo testéből egy koponyás bronzkulcs koppan a kőre: ez nyitja a lejáratot.", "loot")
    engine.add_floating(x, y - 26, "SZINTKULCS", (214, 160, 98))


def hide_in_cells(level) -> None:
    """Lay Tengu's key into one of the four cells, the same one for every seed."""
    tx, ty = random.Random(f"{level.seed}:tengu-key").choice(CELLS)
    level.drop_item(KEY, "key", (tx + 0.5) * TILE, (ty + 0.5) * TILE, allow_boss=True)


def clear(level) -> None:
    level.items[:] = [item for item in level.items if item.key != KEY]
