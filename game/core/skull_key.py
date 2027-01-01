"""The worn bronze key with the skull ("Szintkulcs") of the first two bosses.

Goo carries it: a grate bars the way down from floor 5 and opens only to this
key, which stays in the lock.  On floor 10 another one waits in one of the four
side cells and opens Tengu's cell.  No key leaves its floor by the way down.

Nothing of this is stored apart from the key itself: a lock without a key on
the floor or in the bag is no lock, so a hero of an older save never gets stuck.
No pygame here.
"""

from __future__ import annotations

import random

from game.config import TILE

KEY = "skull_key"
GOO_FLOOR, TENGU_FLOOR = 5, 10
#: How near the hero must come, and how long the grate takes to swing open.
REACH, SWING = 0.9 * TILE, 0.9
#: The four side cells of the prison block (top left corners are in the map).
CELLS = ((7, 12), (13, 12), (7, 18), (13, 18))


def lies_here(level) -> bool:
    return any(item.key == KEY for item in level.items)


def gate_tile(level) -> tuple[int, int]:
    """The niche of floor 5 with the steps: the grate stands in its mouth."""
    return int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)


def before_gate(level) -> tuple[float, float]:
    tx, ty = gate_tile(level)
    return (tx + 0.5) * TILE, (ty + 1.5) * TILE


def bars_exit(level, player) -> bool:
    """Is the way down still shut because Goo's key was not picked up?"""
    return level.floor == GOO_FLOOR and player.item_count(KEY) <= 0 and lies_here(level)


def tend_gate(engine, dt: float) -> None:
    """Keep the grate of floor 5 shut until the hero brings the key to it.

    Shut is it while Goo lives and while the key is still about; once the key
    is used up, nothing says "locked" any more, also after loading a game.
    """
    level, player = engine.level, engine.player
    tile = gate_tile(level)
    shut = level.boss_alive() or lies_here(level) or player.item_count(KEY) > 0
    near = player.distance_to(before_gate(level)) <= REACH
    if shut and near and not level.boss_alive() and player.item_count(KEY) > 0:
        open_exit(engine)
        shut = lies_here(level)
    if shut:
        level.gate_open = 0.0
        level.locked_doors.add(tile)
        if not near:
            level.gate_told = False
        elif not getattr(level, "gate_told", False):
            level.gate_told = True
            engine.log.add("A rács zárva.", "system")
            engine.add_floating(*before_gate(level), "ZÁRVA", (206, 168, 92))
        return
    level.locked_doors.discard(tile)
    level.gate_open = 1.0 if level.gate_open is None else min(1.0, level.gate_open + dt / SWING)


def leave_behind(level, player, came_from) -> None:
    """A key of the floors above opens nothing further down."""
    if player is None or player.item_count(KEY) <= 0 or came_from is None:
        return
    if (level.floor > GOO_FLOOR >= came_from or level.floor > TENGU_FLOOR
            or (level.floor == TENGU_FLOOR and lies_here(level))):
        while player.consume(KEY):
            pass


def open_exit(engine) -> None:
    """The hero stands at the gate of floor 5: the key turns, if there is one."""
    if engine.level.floor == GOO_FLOOR and engine.player.consume(KEY):
        engine._sfx("key", 0.9)
        engine.log.add("A kulcs elfordul, és a zárban marad. A rács kinyílik.", "loot")


def drop_from(boss, engine) -> None:
    level = engine.level
    x, y = (int(boss.x // TILE) + 0.5) * TILE, (int(boss.y // TILE) + 0.5) * TILE
    if not level.can_stand(x, y, 4):
        x, y = level.snap_to_floor(boss.x, boss.y, 8) or (engine.player.x, engine.player.y)
    level.drop_item(KEY, "key", x, y, allow_boss=True)
    engine.log.add("Goo testéből egy koponyás bronzkulcs koppan a kőre.", "loot")
    engine.add_floating(x, y - 26, "SZINTKULCS", (214, 160, 98))


def hide_in_cells(level) -> None:
    """Lay Tengu's key into one of the four cells, the same one for every seed."""
    tx, ty = random.Random(f"{level.seed}:tengu-key").choice(CELLS)
    level.drop_item(KEY, "key", (tx + 0.5) * TILE, (ty + 0.5) * TILE, allow_boss=True)


def clear(level) -> None:
    level.items[:] = [item for item in level.items if item.key != KEY]
