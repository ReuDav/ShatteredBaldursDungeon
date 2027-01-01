"""Bolting a wooden door with one key press.

A bolted door (``Level.bolts``: tile -> blows it still stands) is locked for
everybody.  Whoever hunts the hero walks up to it and hammers on it until the
bolt gives way, so it buys time and a blow from behind, never safety.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core.world import DOOR

#: Blows a fresh bolt stands, and the seconds between two of one creature.
STRENGTH = 7
BLOW_SECONDS = 1.0
REACH = 1.9                     # tiles between the hero and the door
WOOD = (206, 178, 120)


def middle(tile) -> tuple[float, float]:
    return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def nearest_door(level, player) -> tuple[int, int] | None:
    px, py = int(player.x // TILE), int(player.y // TILE)
    doors = [(math.hypot(middle((tx, ty))[0] - player.x, middle((tx, ty))[1] - player.y), (tx, ty))
             for ty in range(py - 2, py + 3) for tx in range(px - 2, px + 3)
             if level.tile(tx, ty) == DOOR]
    near = min(doors, default=None)
    return near[1] if near is not None and near[0] <= REACH * TILE else None


def _in_the_way(level, player, tile):
    """Somebody whose body reaches into the doorway."""
    cx, cy = middle(tile)
    for entity in (player, *level.entities):
        if entity.alive and abs(entity.x - cx) < TILE / 2 + entity.radius \
                and abs(entity.y - cy) < TILE / 2 + entity.radius:
            return entity
    return None


def toggle(engine) -> str | None:
    """Bolt or unbolt the door next to the hero; the message to show."""
    level, player = engine.level, engine.player
    tile = nearest_door(level, player)
    if tile is None:
        return None
    x, y = middle(tile)
    if tile in level.bolts:
        unbolt(level, tile)
        level.open_door(*tile)
        engine._sfx("door_open", 0.85)
        word, text = "NYITVA", "Félrehúzod a reteszt, az ajtó kinyílik."
    elif getattr(level, "boss_floor", False) or tile in level.locked_doors:
        return "Ezen az ajtón nincs retesz."
    else:
        body = _in_the_way(level, player, tile)
        if body is not None:
            return ("Lépj arrébb, útban vagy az ajtónak." if body is player
                    else f"{body.name} útban van az ajtónak.")
        level.opened_doors.discard(tile)
        level.bolts[tile] = STRENGTH
        level.locked_doors.add(tile)
        engine._sfx("door_close", 0.95)
        word, text = "RETESZELVE", "Becsukod és bereteszeled az ajtót."
    level.update_fov(player.x, player.y, force=True)
    engine.add_floating(x, y - 20, word, WOOD)
    engine.log.add(text, "system")
    return ""


def unbolt(level, tile) -> None:
    level.bolts.pop(tile, None)
    level.locked_doors.discard(tile)


def hammer(engine, monster, tile) -> None:
    """One creature in front of the door strikes it, once a second."""
    now = engine.time
    if now < getattr(monster, "next_knock", 0.0) or tile not in engine.level.bolts:
        return
    monster.next_knock = now + BLOW_SECONDS
    level, (x, y) = engine.level, middle(tile)
    monster.facing = (x - monster.x, y - monster.y)
    level.bolts[tile] -= 1
    engine.play_attack_anim(monster, 0.15, 0.3, "melee")
    engine.add_floating(x, y - 22, "DÖNG!", WOOD)
    if level.bolts[tile] > 0:
        engine._sfx("door_close", 0.7)
        return
    unbolt(level, tile)
    level.open_door(*tile)
    engine._sfx("door_open", 1.0)
    engine.add_fx("motes", x, y, 0.6, WOOD)
    engine.log.add(f"{monster.name} betöri a bereteszelt ajtót!", "combat")
    level.update_fov(engine.player.x, engine.player.y, force=True)


__all__ = ["BLOW_SECONDS", "REACH", "STRENGTH", "hammer", "middle", "nearest_door", "toggle", "unbolt"]
