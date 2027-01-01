"""A blow far beyond what the enemy had left tears it to pieces.

When a critical hit of the hero deals at least ``OVERKILL`` times the life the
enemy still had, it does not fall over: it bursts, and its remains lie about
for a while.  During Kai every blow is a perfect one, so there the amount
alone decides, and whoever stands near the hero runs from him for
``FEAR_SECONDS``.  Bosses have their own endings, and a ghoul that is going to
rise again stays in one piece.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.config import TILE
from game.core.status import make_effect

OVERKILL = 1.5
FEAR_SECONDS = 3.0
FEAR_TILES = 6.0
LIE_SECONDS, FADE_SECONDS = 26.0, 2.5
JOLT_SECONDS, JOLT_PIXELS = 0.45, 15.0
MOST = 8                        # heaps of remains at one time


@dataclass
class Remains:
    """Something that burst; ``pieces`` is cut by the renderer on first sight."""
    entity: object
    push: tuple[float, float]   # the way the blow went
    stuff: str                  # flesh, bone, stone or spark
    seed: int
    age: float = 0.0
    pieces: object = field(default=None, repr=False)

    @property
    def fade(self) -> float:
        return max(0.0, min(1.0, (LIE_SECONDS - self.age) / FADE_SECONDS))


def stuff_of(monster) -> str:
    traits = getattr(monster, "traits", ()) or ()
    if "skeleton" in traits:
        return "bone"
    if "construct" in traits:
        return "stone"
    if "elemental" in traits:
        return "spark"
    return "flesh"


def judge(engine, target, source, amount: float, perfect: bool) -> None:
    """Called right before the damage lands: would this be too much by far?"""
    target.burst = bool(
        perfect and source is engine.player and target.team == "enemy" and target.hp > 0
        and amount >= OVERKILL * target.hp and not getattr(target, "is_boss", False)
        and not getattr(target, "inanimate", False) and not getattr(target, "training_dummy", False))


def burst(engine, target) -> None:
    hero = engine.player
    dx, dy = target.x - hero.x, target.y - hero.y
    gap = math.hypot(dx, dy) or 1.0
    stuff = stuff_of(target)
    engine.remains.append(Remains(target, (dx / gap, dy / gap), stuff, engine.kills * 7919 + int(target.x + target.y)))
    del engine.remains[:-MOST]
    engine._sfx("bones" if stuff == "bone" else "hit_crush", 1.0)
    engine.jolt = (JOLT_SECONDS, JOLT_PIXELS)
    engine.log.add(f"{target.name} darabokra szakadt a csapástól!", "combat")
    if hero.statuses.has("kai"):
        frighten(engine, hero)


def frighten(engine, hero) -> int:
    """Everybody near the Kensai who can run does so."""
    scared = 0
    for foe in list(engine.level.entities):
        if foe is hero or not foe.alive or foe.team != "enemy" or getattr(foe, "is_boss", False) \
                or getattr(foe, "inanimate", False) or getattr(foe, "immobile", False) \
                or getattr(foe, "dormant", False) or getattr(foe, "ai_kind", "") == "stationary" \
                or foe.distance_tiles(hero) > FEAR_TILES or "terror" in foe.statuses.immune:
            continue
        foe.statuses.remove("terror")
        foe.statuses.add(make_effect("terror", duration=FEAR_SECONDS))
        foe.pending, foe.ai_path, foe.ai_timer = None, [], 0.0
        engine._provoke(foe, hero)
        engine.add_floating(foe.x, foe.y - 34, "RÉMÜLET!", (196, 120, 210))
        scared += 1
    if scared:
        engine.log.add(f"A Kai vérfagyasztó csapása: {scared} ellenfél menekül előled!", "magic")
    return scared


def tick(engine, dt: float) -> None:
    engine.jolt = (max(0.0, engine.jolt[0] - dt), engine.jolt[1])
    for remains in engine.remains:
        remains.age += dt
    engine.remains[:] = [one for one in engine.remains if one.age < LIE_SECONDS]


__all__ = ["JOLT_SECONDS", "FEAR_SECONDS", "FEAR_TILES", "MOST", "OVERKILL", "Remains", "burst", "frighten", "judge",
           "stuff_of", "tick"]
