"""Surprise attacks, after Shattered Pixel Dungeon.

There a creature that did not see the hero when it acted last cannot dodge: the
blow always lands and a yellow exclamation mark jumps up.  Time runs on here, so
"last acted" became ``REACTION``: whoever has only just caught sight of the hero
(behind a corner, a door, tall grass) is still surprised.  One ambush surprises
once; the same creature must lose sight of the hero again first.
"""

from __future__ import annotations

from game.config import TILE
from game.data.items import split_upgrade

REACTION = 0.6                  # seconds from the first sight to the guard
AGAIN = 1.5                     # seconds before one creature can be surprised anew
SIGN_SECONDS = 1.0
YELLOW = (255, 222, 48)
#: Blades made for it strike in the upper part of their damage: the best of so
#: many rolls.
SNEAK = {"dagger": 4, "poisoned_dagger": 4, "dirk": 3, "assassins_blade": 2}
#: A swinging chain is far too slow to surprise anybody.
CLUMSY = {"flail"}


def watch(engine, monster, player) -> None:
    """Note since when this creature has had the hero in sight."""
    level = engine.level
    hidden = player.statuses.has("invisible") or monster.statuses.has("blind")
    if not hidden and level.has_los((monster.x, monster.y), (player.x, player.y)):
        if getattr(monster, "sight_since", None) is None:
            monster.sight_since = engine.time
    else:
        monster.sight_since = None
    monster.watching = True


def can_surprise(player, weapon_key=None) -> bool:
    key = weapon_key or player.weapon_key
    if not key:
        return True
    return split_upgrade(key)[0] not in CLUMSY and not player.weapon_missing(key)


def unseen(engine, player, target) -> bool:
    """The creature does not see the blow coming."""
    if player.statuses.has("invisible") or target.statuses.has("blind"):
        return True
    if not (getattr(target, "provoked", False) or getattr(target, "_detect_played", False)):
        return True
    if getattr(target, "is_boss", False) or not getattr(target, "watching", False):
        return False
    if engine.time - getattr(target, "ambushed_at", -99.0) < AGAIN:
        return False
    since = target.sight_since
    return since is None or engine.time - since < REACTION


def aim(engine, player, target) -> None:
    """A blow begins: what counts is whether it was seen coming."""
    if target is not None and unseen(engine, player, target):
        player.ambush = (target, engine.time)


def strikes(engine, player, target, weapon_key=None) -> bool:
    """Does this blow of the hero take the creature by surprise?"""
    if target.team != "enemy" or getattr(target, "inanimate", False) \
            or getattr(target, "sprite", "") == "dummy" or not can_surprise(player, weapon_key):
        return False
    begun = getattr(player, "ambush", None)
    player.ambush = None
    fresh = begun is not None and begun[0] is target and engine.time - begun[1] < AGAIN
    return fresh or unseen(engine, player, target)


def land(engine, target) -> None:
    """The yellow mark above the head, and the end of the ambush."""
    target.ambushed_at = engine.time
    engine.add_fx("surprise", target.x, target.y, SIGN_SECONDS, YELLOW)
    engine.log.add(f"Meglepetés! {target.name} nem látta jönni a csapást.", "combat")


def rolls(weapon_key) -> int:
    """How many rolls a blade takes the best of against an unguarded back."""
    return SNEAK.get(split_upgrade(weapon_key or "")[0], 1)


def tread(engine, monster) -> None:
    """Creatures flatten the tall grass they walk through, like the hero."""
    tile = (int(monster.x // TILE), int(monster.y // TILE))
    before, monster.grass_tile = getattr(monster, "grass_tile", tile), tile
    level = engine.level
    if tile == before or tile not in level.vegetation_blocks or getattr(level, "boss_floor", False) \
            or "flying" in getattr(monster, "traits", ()):
        return
    level.flatten_grass(*tile)


__all__ = ["AGAIN", "REACTION", "SNEAK", "aim", "can_surprise", "land", "rolls", "strikes", "tread",
           "unseen", "watch"]
