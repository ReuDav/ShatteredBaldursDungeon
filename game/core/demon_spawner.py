"""The demon spawner: a red orb of flesh on each of the five halls floors.

* It hangs in its own chamber and never moves; every 12.5 to 32.5 seconds a
  ripper crawls out of it.
* Wounds open it: one more ripper comes when it falls below 67% of its health,
  another one below 33%.
* It bursts when it dies and leaves a greater healing potion behind.
* Yog-Dzewa calls its rippers through these orbs.  Each destroyed one takes a
  fifth of the chance away that anything but a larva or a fist joins the fight.
"""

from __future__ import annotations

import math
import random

from game.config import TILE

KEY = "demon_spawner"
CHILD = "ripper"
#: Its number on a floor, far above every counted creature.
UID = 900_000
SPAWN_SECONDS = (12.5, 32.5)
WOUND_STEPS = (0.67, 0.33)
REWARD = "greater_heal"
FLOORS = range(21, 26)
SHARE_PER_ORB = 1.0 / len(FLOORS)
RED = (224, 34, 30)


def orb_of(level):
    """The living spawner of a floor, or None."""
    return next((e for e in level.entities
                 if e.alive and getattr(e, "template_key", "") == KEY), None)


def reinforcement_share(player) -> float:
    """1.0 with every orb alive, 0.0 when all five are gone."""
    gone = len(set(getattr(player, "spawners_destroyed", ()) or ()) & set(FLOORS))
    return max(0.0, 1.0 - gone * SHARE_PER_ORB)


def birth(engine, orb):
    """One ripper crawls out next to the orb."""
    demon = engine.spawn_near(CHILD, orb.x, orb.y, 2.2, force_in_fov=True)
    if demon is None:
        return None
    demon.home = (orb.x, orb.y)
    demon.spawner_child = True
    engine.add_burst(demon.x, demon.y, RED, life=0.8, radius=1.4)
    engine.add_fx("gather", orb.x, orb.y, 0.5, RED, target=orb)
    if engine.level.is_visible_px(orb.x, orb.y):
        engine.log.add("A démonidézőből hasító démon mászik elő!", "boss")
    return demon


def tick(engine, dt: float) -> None:
    """The slow, steady stream of demons."""
    level = engine.level
    orb = orb_of(level) if level.demon_spawn_room is not None else None
    if orb is None:
        return
    level.demon_spawn_timer -= dt
    if level.demon_spawn_timer > 0.0:
        return
    level.demon_spawn_timer = engine.rng.uniform(*SPAWN_SECONDS)
    living = sum(1 for e in level.entities if e.alive and getattr(e, "spawner_child", False))
    if living < level.demon_spawn_limit:
        birth(engine, orb)


def wounded(engine, orb, dealt: int) -> None:
    """A blow that carries it over a threshold calls help at once."""
    if not orb.alive or orb.max_hp <= 0:
        return
    now, before = orb.hp / orb.max_hp, (orb.hp + dealt) / orb.max_hp
    for step in WOUND_STEPS:
        if now < step <= before:
            birth(engine, orb)


def died(engine, orb) -> None:
    level, player = engine.level, engine.player
    level.drop_item(REWARD, "consumable", orb.x, orb.y)
    engine.add_fx("spawner_burst", orb.x, orb.y, 1.1, RED, radius=2.6)
    engine.add_burst(orb.x, orb.y, RED, life=1.0, radius=2.6)
    engine.trigger_shake(0.6, 0.45)
    if level.floor in FLOORS and getattr(orb, "uid", None) == UID:
        player.spawners_destroyed = set(getattr(player, "spawners_destroyed", ()) or ()) | {level.floor}
        gone = len(player.spawners_destroyed)
        engine.log.add(f"A démonidéző szétrobbant ({gone}/{len(FLOORS)}): Yog-Dzewa kevesebb démont hívhat.", "boss")


def thin_guards(level, player) -> None:
    """The demons waiting around Yog-Dzewa came through the same orbs."""
    share = reinforcement_share(player)
    if level.floor != 26 or share >= 1.0:
        return
    level.entities = [e for e in level.entities if getattr(e, "template_key", "") != "demon_guard"
                      or random.Random((level.seed or 0) * 31 + int(e.uid or 0)).random() < share]


__all__ = ["KEY", "UID", "birth", "died", "orb_of", "reinforcement_share", "thin_guards", "tick", "wounded"]
