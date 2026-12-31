"""What a sprung trap does.

:mod:`game.data.traps` holds the regions and the numbers.  ``spring`` runs one
trap; everything that lingers (gas, fire, lightning, frost, a floor about to
give way) becomes a *field*: a ground effect made of tiles with a strength,
which :func:`update_field` moves on once a second, as the original does.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core import plants
from game.core.status import make_effect
from game.core.world import CHASM, DOOR, FLOOR, WALKABLE, Trap
from game.data.plants import FREEZE_SECONDS
from game.data.traps import (LIFE_SCALE, TRAP_TYPES, poison_turns, trap_color,
                             trap_damage)

AIM_TILES = 8.0
#: A paralysing field that lasts ten or twenty turns would be a death sentence
#: in real time, so lightning is shorter here.
SHOCK_SECONDS, STORM_SECONDS = 4, 6
STUN_SECONDS = 3.0
FIELD = "trap_field"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _tile(thing) -> tuple[int, int]:
    return int(thing.x // TILE), int(thing.y // TILE)


def _middle(tile) -> tuple[float, float]:
    return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def _roll(engine, low: int, high: int) -> int:
    """Two dice averaged: the middle of the range is the most likely."""
    rng = engine.rng
    return low + int((rng.random() + rng.random()) * (high - low + 1) / 2.0)


def _hurt(engine, entity, amount: float, kind: str, armoured: bool = True) -> int:
    if armoured and entity.is_player:
        amount = max(0, amount - entity.flat_dr) * (1.0 - min(0.95, max(0.0, entity.resist_pct)))
    amount = int(round(amount))
    if amount <= 0:
        return 0
    dealt = engine.apply_damage(entity, amount, kind, None, show=False)
    if dealt:
        engine.add_floating(entity.x, entity.y - 26, f"-{dealt}", (230, 100, 80))
    return dealt


def _passable(level, tile) -> bool:
    """Fields and creatures get through here (a shut door holds them back)."""
    tx, ty = tile
    return (level.in_bounds(tx, ty) and not level.is_solid_tile(tx, ty)
            and (level.tile(tx, ty) != DOOR or tile in level.opened_doors))


def reach(level, tile, steps: int) -> dict[tuple[int, int], int]:
    """Tiles within ``steps`` moves (diagonals count as one), walls respected."""
    found, edge = {tile: 0}, [tile]
    for step in range(1, steps + 1):
        fresh = []
        for spot in edge:
            for near in plants._around(spot):
                if near not in found and _passable(level, near):
                    found[near] = step
                    fresh.append(near)
        edge = fresh
    return found


def _creatures(engine, tiles):
    return [e for e in list(engine.level.entities) if e.alive and _tile(e) in tiles
            and getattr(e, "ally_kind", None) != "sheep"]


def _grounded(entity) -> bool:
    return plants._on_ground(entity)


def _afflict(engine, entity, key: str, seconds: float, **data) -> None:
    if getattr(entity, "viewer_invulnerable", False) or (
            entity.is_player and getattr(entity, "godmode", False)):
        return
    if key in ("stun", "freeze") and getattr(entity, "is_boss", False):
        seconds *= 0.5
    if key == "freeze" and entity.is_player:
        engine.freeze_hero(entity, seconds)
        return
    entity.statuses.add(make_effect(key, duration=seconds, **data))


def _aimed(engine, trap, victim):
    """Who gets the dart: whoever stands on the plate, else the nearest in sight."""
    tile = _tile(trap)
    standing = [e for e in _creatures(engine, {tile}) if e is victim] or \
        _creatures(engine, {tile})
    if standing:
        return standing[0]
    best, found = AIM_TILES * TILE, None
    for entity in engine.level.entities:
        gap = entity.distance_to((trap.x, trap.y))
        if entity.alive and gap < best and engine.level.has_los(
                (trap.x, trap.y), (entity.x, entity.y)):
            best, found = gap, entity
    return found


def _shoot(engine, trap, victim, color, width: float = 0.5):
    target = _aimed(engine, trap, victim)
    if target is not None:
        angle = (trap.x * 7 + trap.y * 3) % math.tau
        engine.add_fx("beam", trap.x + math.cos(angle) * TILE * 1.4,
                      trap.y + math.sin(angle) * TILE * 1.4, 0.3, color,
                      tx=target.x, ty=target.y, width=width)
    return target


# ---------------------------------------------------------------------------
# Fields
# ---------------------------------------------------------------------------
def add_field(engine, kind: str, tile, cells: dict, color) -> dict:
    x, y = _middle(tile)
    field = {"kind": FIELD, "field": kind, "x": x, "y": y, "age": 0.0, "life": 90.0,
             "radius": 2.5 * TILE, "timer": 1.0, "cells": dict(cells), "color": color,
             "doses": {}, "source": None, "inside": set()}
    engine.ground_effects.append(field)
    return field


def _spread_gas(level, cells: dict) -> dict:
    """One turn of diffusion: every tile averages with its open neighbours."""
    around = set(cells)
    for tx, ty in cells:
        around.update(near for near in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1))
                      if near not in around and _passable(level, near))
    fresh = {}
    for tx, ty in around:
        total, count = cells.get((tx, ty), 0), 1
        for near in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)):
            if near in around or _passable(level, near):
                total += cells.get(near, 0)
                count += 1
        amount = total // count - 1 if total >= count else 0
        if amount > 0:
            fresh[(tx, ty)] = amount
    return fresh


def update_field(engine, field: dict, dt: float) -> bool:
    """Move one field on; False when nothing of it is left."""
    level, kind = engine.level, field["field"]
    field["timer"] += dt
    if field["timer"] < 1.0 - 1e-9:
        return bool(field["cells"])
    field["timer"] -= 1.0
    cells = field["cells"]
    if kind == "pit":
        return _pit_turn(engine, field)
    if kind in ("toxic", "paralytic", "corrosive"):
        cells = field["cells"] = _spread_gas(level, cells)
    elif kind == "shock":
        edge = list(cells)
        while edge:                     # the whole pool is live at once
            tx, ty = edge.pop()
            for near in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)):
                if near not in cells and level.in_bounds(*near) \
                        and level.is_water(*_middle(near)):
                    cells[near] = cells[(tx, ty)]
                    edge.append(near)
    for entity in _creatures(engine, cells):
        _FIELD_TOUCH[kind](engine, field, entity, cells[_tile(entity)])
    for key in [key for key, dose in field["doses"].items()
                if dose["entity"].alive and _tile(dose["entity"]) not in cells]:
        # Out of the acid it eats on for two more seconds.
        dose = field["doses"].pop(key)
        _afflict(engine, dose["entity"], "corrosion", 2.0, damage=max(1, int(dose["power"])))
    if kind == "frost":
        for spot in cells:
            level.douse_tile(*spot)
    if kind in ("fire", "shock", "frost"):
        field["cells"] = {spot: left - 1 for spot, left in cells.items() if left > 1}
    if field["cells"]:
        field["x"], field["y"] = _middle(min(field["cells"], key=lambda t: math.hypot(
            t[0] - field["x"] / TILE, t[1] - field["y"] / TILE)))
        field["radius"] = TILE * (1.0 + max(
            math.hypot(t[0] + 0.5 - field["x"] / TILE, t[1] + 0.5 - field["y"] / TILE)
            for t in field["cells"]))
    return bool(field["cells"])


def _touch_toxic(engine, field, entity, _amount) -> None:
    if "undead" not in getattr(entity, "traits", ()) \
            and not getattr(entity, "gas_immune", False):
        low, high = trap_damage("toxic_gas", engine.level.floor)
        _hurt(engine, entity, _roll(engine, low, high), "poison", armoured=False)


def _touch_paralytic(engine, field, entity, _amount) -> None:
    """Stiff for three seconds, then four seconds to stagger out of the cloud."""
    if getattr(entity, "gas_immune", False) or getattr(entity, "is_boss", False):
        return
    limber = field.setdefault("limber", {})
    if field["age"] < limber.get(id(entity), -1.0) or entity.statuses.has("stun"):
        return
    limber[id(entity)] = field["age"] + STUN_SECONDS + 4.0
    _afflict(engine, entity, "stun", STUN_SECONDS)
    if entity.is_player:
        engine.log.add("Bénító gáz: megmerevedsz.", "damage")


def _touch_corrosive(engine, field, entity, _amount) -> None:
    low, high = trap_damage("corrosive_gas", engine.level.floor)
    dose = field["doses"].setdefault(id(entity), {"entity": entity, "power": float(low)})
    _afflict(engine, entity, "corrosion", 1.2, damage=0)
    _hurt(engine, entity, dose["power"], "acid", armoured=False)
    dose["power"] += LIFE_SCALE if dose["power"] < high else LIFE_SCALE / 2.0


def _touch_shock(engine, field, entity, amount) -> None:
    if not entity.statuses.has("stun"):
        _afflict(engine, entity, "stun", float(amount))
    if amount % 2:
        low, high = trap_damage("shocking", engine.level.floor)
        _hurt(engine, entity, engine.rng.randint(low, high), "lightning", armoured=False)


def _touch_frost(engine, field, entity, _amount) -> None:
    entity.statuses.remove("burn")
    if entity.statuses.has("freeze") or entity.is_player and engine.just_thawed(entity):
        return
    # The hero sees it coming: snow falls on him before the ice closes.
    key = "chill" if entity.is_player else "slow"
    chill = entity.statuses.get(key)
    cold = (chill.remaining if chill is not None else 0.0) + (
        6.0 if engine.level.is_water(entity.x, entity.y) else 4.0)
    if cold >= 11.0:
        entity.statuses.remove(key)
        _afflict(engine, entity, "freeze", FREEZE_SECONDS)
    elif chill is None or not chill.potency:
        _afflict(engine, entity, key, cold)


def _touch_fire(engine, field, entity, _amount) -> None:
    if getattr(entity, "fire_immune", False) or engine.level.is_water(entity.x, entity.y):
        return
    low, high = trap_damage("burning", engine.level.floor)
    _afflict(engine, entity, "burn", 8.0, damage=max(1, round((low + high) / 2)))


_FIELD_TOUCH = {"toxic": _touch_toxic, "paralytic": _touch_paralytic,
                "corrosive": _touch_corrosive, "shock": _touch_shock,
                "frost": _touch_frost, "fire": _touch_fire}


def _pit_turn(engine, field) -> bool:
    """The first turn only cracks the floor; on the second it gives way."""
    if not field.get("cracked"):
        field["cracked"] = True
        return True
    engine.trigger_shake(0.6, 0.35)
    for entity in _creatures(engine, field["cells"]):
        if not _grounded(entity) or getattr(entity, "immobile", False) \
                or getattr(entity, "is_boss", False):
            continue
        if entity.is_player:
            engine.hero_fall = True
            engine.log.add("Beszakad alattad a padló!", "damage")
        else:
            engine.log.add(f"{entity.name} a mélybe zuhan.", "combat")
            entity.raging = True
            engine.apply_damage(entity, entity.hp + 9999, "physical", None, show=False)
    return False


# ---------------------------------------------------------------------------
# The traps
# ---------------------------------------------------------------------------
def spring(engine, trap: Trap, victim=None) -> None:
    """Set the mechanism off, whoever stepped on it."""
    data = TRAP_TYPES[trap.key]
    trap.armed = False
    trap.waiting = data.rearms
    trap.revealed = True
    trap.trigger_anim = 0.75
    engine._sfx("trap", 0.95)
    engine.log.add(f"Csapda! {data.name} aktiválódott.", "combat")
    engine.add_burst(trap.x, trap.y, data.color, life=0.9, radius=2.2)
    _EFFECTS[trap.key](engine, trap, victim)


def rearm(engine, trap: Trap) -> None:
    """Jaws open again once nobody stands between them."""
    if trap.waiting and trap.trigger_anim <= 0.0 \
            and not _creatures(engine, {_tile(trap)}):
        trap.waiting, trap.armed = False, True


def _field_trap(kind: str, steps: int, amount: int, sound: str):
    def run(engine, trap, _victim) -> None:
        tile = _tile(trap)
        cells = {spot: amount for spot in reach(engine.level, tile, steps)}
        engine._sfx(sound, 0.9)
        field = add_field(engine, kind, tile, cells, trap_color(trap.key))
        if kind == "fire":
            for spot in cells:
                engine.level.ignite_tile(*spot)
                if engine.level.tile(*spot) not in (FLOOR, DOOR):
                    cells[spot] = field["cells"][spot] = 1
            engine.add_fx("flames", trap.x, trap.y, 1.0, (244, 116, 44))
        update_field(engine, field, 0.0)
    return run


def _gas_trap(kind: str, base: int, per_floor: int):
    def run(engine, trap, _victim) -> None:
        engine._sfx("gas", 0.9)
        field = add_field(engine, kind, _tile(trap),
                          {_tile(trap): base + per_floor * engine.level.floor},
                          trap_color(trap.key))
        update_field(engine, field, 0.0)
    return run


def _worn_dart(engine, trap, victim) -> None:
    target = _shoot(engine, trap, victim, (176, 160, 136))
    if target is not None:
        _hurt(engine, target, _roll(engine, *trap_damage("worn_dart", 1)), "physical")


def _poison_dart(engine, trap, victim) -> None:
    target = _shoot(engine, trap, victim, (92, 200, 104))
    if target is None:
        return
    _hurt(engine, target, _roll(engine, *trap_damage("poison_dart", 1)), "physical")
    if target.alive and "undead" not in getattr(target, "traits", ()):
        turns = poison_turns(engine.level.floor)
        total = sum(left // 3 + 1 for left in range(1, turns + 1)) * LIFE_SCALE
        _afflict(engine, target, "poison", float(turns),
                 damage=max(1, round(total * 1.5 / turns)))


def _disintegration(engine, trap, victim) -> None:
    target = _shoot(engine, trap, victim, (219, 39, 119), 1.6)
    if target is not None:
        engine._sfx("ray", 0.9)
        _hurt(engine, target, _roll(engine, *trap_damage(trap.key, engine.level.floor)),
              "arcane", armoured=False)


def _grim(engine, trap, victim) -> None:
    target = _shoot(engine, trap, victim, (60, 52, 66), 1.4)
    if target is None:
        return
    engine._sfx("cursed", 0.9)
    blow = target.max_hp / 2.0 + target.hp / 2.0
    if target.is_player:
        blow = min(blow, target.max_hp * 0.9)
        engine.add_floating(target.x, target.y - 34, "KASZA", (240, 72, 84))
    _hurt(engine, target, blow, "necrotic", armoured=False)


def _alarm(engine, trap, _victim) -> None:
    engine._sfx("alert", 0.95)
    engine.add_fx("shout", trap.x, trap.y, 0.8, (225, 60, 72))
    for monster in list(engine.level.entities):
        if not getattr(monster, "is_boss", False):
            engine._provoke(monster, engine.player)
    engine.log.add("Riasztás: minden szörny a nyomodban.", "combat")


def _guardian(engine, trap, _victim) -> None:
    _alarm(engine, trap, _victim)
    level = engine.level
    for _ in range(max(1, (level.floor - 5) // 5)):
        guard = engine.spawn_near("gnoll_brute", trap.x, trap.y, 6.0)
        if guard is None:
            continue
        guard.name, guard.sprite, guard.color = "Kőőr", "dwarf_statue", (112, 128, 176)
        guard.max_hp = guard.hp = 15 + 5 * level.floor
        guard.xp, guard.gold, guard.loot = 0, 0, []
        guard.raging = True                 # stone does not get angry twice
        engine._provoke(guard, engine.player)
    engine.log.add("Kőőrök indulnak feléd.", "combat")


def _extra_mobs(rng) -> int:
    """None, one or two more, each half as likely as the one before."""
    return 0 if rng.random() < 0.5 else 1 if rng.random() < 0.5 else 2


def _call(engine, trap, keys) -> None:
    for key in keys:
        monster = engine.spawn_near(key, trap.x, trap.y, 1.8, force_in_fov=True)
        if monster is not None:
            engine.add_burst(monster.x, monster.y, trap_color(trap.key), life=0.8, radius=1.5)


def _pick(engine, zone) -> str:
    table = list(getattr(zone, "monsters", ()) or (("rat", 1),))
    return engine.rng.choices([row[0] for row in table],
                              weights=[max(1, int(row[1])) for row in table], k=1)[0]


def _summoning(engine, trap, _victim) -> None:
    count = 1 + _extra_mobs(engine.rng)
    _call(engine, trap, [_pick(engine, engine.level.zone) for _ in range(count)])
    engine.log.add(f"Idézőkör: {count} lény.", "combat")


def _distortion(engine, trap, _victim) -> None:
    """Creatures from other depths, but the halls keep their own to themselves."""
    from game.data.zones import ZONES
    zones = [zone for zone in ZONES if zone.key != "hell"
             or engine.level.zone.key == "hell"]
    count = 3 + _extra_mobs(engine.rng)
    _call(engine, trap, [_pick(engine, engine.rng.choice(zones)) for _ in range(count)])
    engine.log.add(f"Torzul a tér: {count} idegen lény.", "combat")


def _flock(engine, trap, _victim) -> None:
    from game.core.wands import add_ally
    level, taken = engine.level, {_tile(e) for e in engine.level.entities if e.alive}
    spots = [spot for spot in reach(level, _tile(trap), 2)
             if spot not in taken and level.tile(*spot) in WALKABLE
             and level.tile(*spot) != CHASM]
    engine.rng.shuffle(spots)
    engine._sfx("sheep", 0.9)
    for spot in spots[:9]:
        sheep = add_ally(engine, "rat", _middle(spot), "sheep", "Bárány")
        sheep.sprite, sheep.color, sheep.attack = "sheep", (236, 230, 216), None
        sheep.radius, sheep.immobile = 13, True
        sheep.max_hp = sheep.hp = 999
        sheep.expires = engine.time + 6.0
    engine.log.add("Bee! Egy egész nyáj állja el az utat.", "combat")


def _teleportation(engine, trap, _victim) -> None:
    engine._sfx("teleport", 0.9)
    for entity in _creatures(engine, reach(engine.level, _tile(trap), 1)):
        if plants.teleport(engine, entity) and not entity.is_player:
            plants.lose_track(engine, entity)
    engine.log.add("A csapda máshová repít.", "magic")


def _warping(engine, trap, victim) -> None:
    level = engine.level
    level.explored.clear()
    level.explored_version += 1
    _teleportation(engine, trap, victim)
    level.update_fov(engine.player.x, engine.player.y, force=True)
    engine.log.add("Elfelejted, merre jártál: a térkép elhalványul.", "magic")


def _gateway(engine, trap, _victim) -> None:
    """The first jump decides where this gate leads for good."""
    level = engine.level
    engine._sfx("teleport", 0.9)
    for entity in _creatures(engine, reach(level, _tile(trap), 1)):
        if trap.gate is None:
            if plants.teleport(engine, entity):
                trap.gate = _tile(entity)
            continue
        if getattr(entity, "immobile", False) or getattr(entity, "is_boss", False):
            continue
        x, y = _middle(trap.gate)
        spot = level.snap_to_floor(x, y, entity.radius)
        if spot is None:
            continue
        entity.x, entity.y = spot
        entity.pending, entity.ai_path = None, []
        if entity.is_player:
            level.update_fov(entity.x, entity.y, force=True)
        else:
            plants.lose_track(engine, entity)
    engine.log.add("A kapu átránt a szint másik részébe.", "magic")


def _disarming(engine, trap, victim) -> None:
    from game.data.items import find_item, is_cursed
    player, level = engine.player, engine.level
    key = player.weapon_key
    if victim is not player or not key or player.item_count(key) <= 0 or is_cursed(key):
        return
    spots = [spot for room in level.rooms for spot in (
        (engine.rng.randrange(room.x, room.x + room.w),
         engine.rng.randrange(room.y, room.y + room.h)) for _ in range(4))
        if level.tile(*spot) == FLOOR and not level.is_solid_tile(*spot)]
    far = [spot for spot in spots
           if 10 <= math.hypot(spot[0] - trap.x / TILE, spot[1] - trap.y / TILE) <= 20]
    if not (far or spots) or not player.consume_thrown_weapon(key):
        return
    spot = engine.rng.choice(far or spots)
    level.drop_item(key, "weapon", *_middle(spot), dropped=True)
    level.explored.update(near for near in plants._around(spot, own=True)
                          if level.in_bounds(*near))
    level.explored_version += 1
    engine._sfx("teleport", 0.9)
    engine.add_floating(player.x, player.y - 30, "LEFEGYVERZVE", (220, 204, 160))
    engine.log.add(f"{find_item(key).name}: kirepül a kezedből. A térkép mutatja, "
                   "hová esett.", "combat")


def _jaws(blind: bool):
    def run(engine, trap, _victim) -> None:
        for entity in _creatures(engine, {_tile(trap)}):
            if not _grounded(entity):
                continue
            wound = trap_damage(trap.key, engine.level.floor)[0]
            if entity.is_player:
                wound = max(0, wound - entity.flat_dr // 2)
            if wound:
                # The wound closes slowly: about twice its size in all.
                _afflict(engine, entity, "bleed", 4.0, damage=max(1, round(wound / 2)))
            _afflict(engine, entity, "cripple", 20.0 if blind else 10.0)
            if blind:
                _afflict(engine, entity, "blind", 10.0)
                if not entity.is_player:
                    plants.lose_track(engine, entity)
        if blind:
            engine.add_fx("nova", trap.x, trap.y, 0.5, (255, 255, 240), radius=2.5)
    return run


def _ooze(engine, trap, _victim) -> None:
    _low, high = trap_damage("ooze", engine.level.floor)
    for entity in _creatures(engine, reach(engine.level, _tile(trap), 1)):
        if _grounded(entity) and not engine.level.is_water(entity.x, entity.y):
            _afflict(engine, entity, "corrosion", 20.0, damage=high)
    engine.log.add("Maró nyálka fröccsen rád: a víz lemossa.", "combat")


def _explosive(engine, trap, _victim) -> None:
    engine.trigger_shake(0.8, 0.35)
    engine._sfx("blast", 0.95)
    engine.add_fx("wave", trap.x, trap.y, 0.5, (246, 150, 60), radius=1.8)
    zone = reach(engine.level, _tile(trap), 1)
    for spot in zone:
        engine.level.ignite_tile(*spot)
    for entity in _creatures(engine, zone):
        _hurt(engine, entity, _roll(engine, *trap_damage("explosive", engine.level.floor)),
              "fire")


def _geyser(engine, trap, _victim) -> None:
    from game.core.wands import push
    level, centre = engine.level, _tile(trap)
    engine._sfx("gas", 0.9)
    engine.add_fx("wave", trap.x, trap.y, 0.7, (91, 193, 227), radius=2.4, calm=True)
    zone = reach(level, centre, 2)
    for spot in zone:
        level.douse_tile(*spot)
    for entity in _creatures(engine, reach(level, centre, 1)):
        entity.statuses.remove("burn")
        if getattr(entity, "fire_immune", False):
            _hurt(engine, entity, _roll(engine, *trap_damage("geyser", level.floor)), "cold")
        if not entity.alive:
            continue
        if _tile(entity) == centre:
            # Never into a pit or onto another plate, if there is a way around.
            bad = {_tile(other) for other in level.traps if other.armed}
            ways = [(ox, oy) for ox, oy in plants._around((0, 0))
                    if all(_passable(level, (centre[0] + ox * n, centre[1] + oy * n))
                           and level.tile(centre[0] + ox * n, centre[1] + oy * n) != CHASM
                           and (centre[0] + ox * n, centre[1] + oy * n) not in bad
                           for n in (1, 2))]
            dx, dy = engine.rng.choice(ways or [(0, 0)])
        else:
            dx, dy = entity.x - trap.x, entity.y - trap.y
        if dx or dy:
            push(engine, entity, dx, dy, 2.0, None)


def _pitfall(engine, trap, _victim) -> None:
    level, tile = engine.level, _tile(trap)
    if trap.power:                      # a weak floor breaks at once
        engine.hero_fall = True
        engine.log.add("Beszakad alattad a padló!", "damage")
        return
    if level.floor >= 26:
        engine.log.add("A padló recseg, de kitart.", "system")
        return
    field = add_field(engine, "pit", tile, {spot: 1 for spot in reach(level, tile, 1)},
                      (20, 16, 14))
    field["timer"] = 0.0
    engine.log.add("Reped a padló a lábad alatt: ugorj el!", "damage")
    engine.add_floating(trap.x, trap.y - 30, "REPED!", (232, 174, 150))


def _rockfall(engine, trap, _victim) -> None:
    level, tile = engine.level, _tile(trap)
    room = next((room for room in level.rooms if room.contains(*tile)), None)
    zone = reach(level, tile, 2) if room is None else {
        (x, y) for x in range(room.x, room.x + room.w)
        for y in range(room.y, room.y + room.h) if not level.is_solid_tile(x, y)}
    engine.trigger_shake(1.0, 0.5)
    engine._sfx("rocks", 0.95)
    for spot in engine.rng.sample(sorted(zone), min(14, len(zone))):
        engine.add_fx("rocks", *_middle(spot), 0.9, (132, 122, 112))
    for entity in _creatures(engine, zone):
        _hurt(engine, entity, _roll(engine, *trap_damage("rockfall", level.floor)), "physical")
        if entity.alive:
            _afflict(engine, entity, "stun", STUN_SECONDS)


def _cursing(engine, trap, victim) -> None:
    player = engine.player
    if victim is not player:
        return
    engine._sfx("cursed", 0.9)
    if player.curse_worn_piece(1):
        engine.spawn_curse_smoke(player, "in", life=1.6)
        engine.log.add("Csapda: átok a felszerelésen.", "damage")


def _weakening(engine, trap, _victim) -> None:
    for entity in _creatures(engine, {_tile(trap)}):
        _afflict(engine, entity, "weaken", 10.0 if getattr(entity, "is_boss", False) else 60.0)


_EFFECTS = {
    "burning": _field_trap("fire", 1, 2, "burning"),
    "blazing": _field_trap("fire", 2, 5, "burning"),
    "chilling": _field_trap("frost", 1, 10, "shatter"),
    "frost": _field_trap("frost", 2, 20, "shatter"),
    "shocking": _field_trap("shock", 1, SHOCK_SECONDS, "lightning"),
    "storm": _field_trap("shock", 2, STORM_SECONDS, "lightning"),
    "confusion_gas": _gas_trap("paralytic", 300, 20),
    "toxic_gas": _gas_trap("toxic", 300, 20),
    "corrosive_gas": _gas_trap("corrosive", 80, 5),
    "flock": _flock, "alarm": _alarm, "guardian": _guardian, "summoning": _summoning,
    "distortion": _distortion, "disarming": _disarming,
    "teleportation": _teleportation, "warping": _warping,
    "gripping": _jaws(False), "flashing": _jaws(True), "gateway": _gateway,
    "worn_dart": _worn_dart, "poison_dart": _poison_dart,
    "disintegration": _disintegration, "grim": _grim,
    "explosive": _explosive, "geyser": _geyser, "ooze": _ooze, "pitfall": _pitfall,
    "rockfall": _rockfall, "cursing": _cursing, "weakening": _weakening,
}


# ---------------------------------------------------------------------------
# Finding traps
# ---------------------------------------------------------------------------
def sight_range(player) -> int:
    """Tiles around the hero that are looked over; a thief looks farther."""
    from game.data.classes import base_class_key
    return 3 if base_class_key(getattr(player, "hero_class", "")) == "zsivany" else 2


def notice(level, engine) -> None:
    """A walking hero spots a hidden plate at each step with 40% - 30%."""
    player = engine.player
    tile = _tile(player)
    if tile == level.trap_step:
        return
    level.trap_step = tile
    chance, near = 0.4 - level.floor / 250.0, sight_range(player)
    for trap in level.traps:
        if trap.revealed or not trap.armed:
            continue
        spot = _tile(trap)
        if spot != tile and max(abs(spot[0] - tile[0]), abs(spot[1] - tile[1])) <= near \
                and engine.rng.random() < chance \
                and level.has_los((player.x, player.y), (trap.x, trap.y)):
            uncover(engine, trap)


def uncover(engine, trap) -> None:
    trap.revealed = True
    engine.log.add(f"Csapdát fedezel fel: {trap.name}.", "system")
    engine.add_burst(trap.x, trap.y, trap_color(trap.key), life=0.6, radius=1.0)
