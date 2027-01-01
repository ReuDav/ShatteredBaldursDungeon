"""Zapping wands, the allies they make and the fire they set.

:mod:`game.data.wands` holds every number; this module turns them into
effects.  The combat engine calls ``zap`` (a quick slot or an aimed click),
``resolve`` when the short windup is over, and ``update`` every frame for the
hero's allies: corrupted enemies, the stone guardian and the wards.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core import plants
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle, PendingAttack
from game.core.status import make_effect
from game.core.world import CHASM, FLOOR, Vegetation
from game.data.items import item_display_name, split_upgrade
from game.data.plants import random_plant
from game.data.wands import (WANDS, is_wand, power_step, recharge_time, wand_level,
                             wand_stats)

WINDUP = 0.22
ALLY_SIGHT = 9.0
ALLY_LEASH = 12.0
WARD_MAX_TIER = 6
#: Tier 1-3 is a ward that fades after this many shots; tier 4-6 is a sentry
#: with a body of its own that pays for every shot with hit points.
WARD_SHOTS = {1: 1, 2: 3, 3: 5}
SENTRY_LIFE = {4: 35, 5: 54, 6: 84}
SENTRY_COST = {4: 5, 5: 6, 6: 7}
WARD_REPAIR = {2: (1, 1), 3: (1, 2), 4: (9, 9), 5: (12, 12), 6: (16, 16)}
WARD_SECONDS = 1.0
GREEN = (126, 206, 130)


# ---------------------------------------------------------------------------
# Casting
# ---------------------------------------------------------------------------
def zap(engine, key: str, aim, target=None) -> bool:
    """Point a carried wand at ``aim`` and start the zap."""
    player = engine.player
    if not is_wand(key) or player.item_count(key) <= 0:
        return False
    if not player.alive or player.statuses.stunned or player.pending is not None:
        return False
    if player.hero_class == "mesterlovesz":
        engine.log.add("A Mesterlövész nem használ varázspálcát.", "system")
        return False
    name = item_display_name(key, player)
    left = player.wand_charge.get(key, 0.0)
    free = engine._cooldown_free(player)
    if left > 0.0 and not free:
        engine.log.add(f"{name}: még {left:.1f} mp a feltöltődésig.", "system")
        engine.add_floating(player.x, player.y - 30, "TÖLTŐDIK", (236, 196, 112))
        return False
    if target is not None and getattr(target, "alive", False):
        aim = (target.x, target.y)
    if aim is None:
        aim = (player.x + player.facing[0] * 4 * TILE,
               player.y + player.facing[1] * 4 * TILE)
    if split_upgrade(key)[0] == "wand_warding" and not _ward_room(engine, key, aim):
        return False
    dx, dy = aim[0] - player.x, aim[1] - player.y
    length = math.hypot(dx, dy)
    if length > 1.0:
        player.facing = (dx / length, dy / length)
    if not free:
        player.wand_charge[key] = recharge_time(key)
    player.zapping = key
    player.zap_time = engine.time
    pending = PendingAttack(
        style=AttackStyle(name, Dice(1, 4), WINDUP, 0.0, 1.0, ranged=True),
        timer=WINDUP, duration=WINDUP, target=target, aim=tuple(aim),
        kind="wand", ability="zap")
    wand = WANDS[split_upgrade(key)[0]]
    engine.add_fx("gather", player.x, player.y, WINDUP, wand.color, target=player)
    if free:
        resolve(engine, player, pending)
        player.combo_move = ("zap", engine.time)
    else:
        player.pending = pending
    return True


def in_hand(engine, player) -> str | None:
    """The wand the hero holds up right now; a moment later the weapon is back."""
    key = getattr(player, "zapping", None)
    return key if key and 0.0 <= engine.time - player.zap_time < 0.65 else None


def resolve(engine, player, pending) -> None:
    key = player.zapping
    if not key:
        return
    base = split_upgrade(key)[0]
    level = wand_level(key)
    boost = player.wand_boost
    if boost is not None:
        # Magic Missile's lingering charge lifts one weaker, different wand.
        lent, until, giver = boost
        if giver != base:
            player.wand_boost = None
            if engine.time <= until and lent > level:
                level = lent
                engine.add_floating(player.x, player.y - 44, f"+{level} SZINTEN",
                                    WANDS[giver].color)
    engine._sfx("scroll", 0.6)
    aim = pending.aim
    target = pending.target
    if target is not None and target.alive:
        aim = (target.x, target.y)
    Zap(engine, player, base, level, aim).run()


class Zap:
    """One discharge: the numbers of its level and the line it travels."""

    def __init__(self, engine, player, base: str, level: int, aim) -> None:
        self.engine, self.player, self.base, self.level = engine, player, base, level
        self.stats = wand_stats(base, level)
        self.color = WANDS[base].color
        dx, dy = aim[0] - player.x, aim[1] - player.y
        self.length = math.hypot(dx, dy)
        if self.length < 1.0:
            dx, dy = player.facing
        size = math.hypot(dx, dy) or 1.0
        self.ux, self.uy = dx / size, dy / size
        self.aim = (float(aim[0]), float(aim[1]))

    def run(self) -> None:
        _EFFECTS[self.base](self)

    # --- helpers -------------------------------------------------------------
    @property
    def world(self):
        return self.engine.level

    def roll(self) -> int:
        low, high = self.stats["damage"]
        return self.engine.rng.randint(low, high)

    def foes(self) -> list:
        return [e for e in self.world.entities
                if e.alive and e.team != self.player.team
                and not getattr(e, "dormant", False)]

    def hurt(self, target, amount: float, kind: str) -> int:
        amount = max(1, int(round(amount)))
        dealt = self.engine.apply_damage(target, amount, kind, self.player, show=False)
        self.engine.add_floating(target.x, target.y - 26, f"-{dealt}", self.color)
        self.engine.log.add(f"{WANDS[self.base].name}: {target.name} -{dealt}.",
                            "damage")
        return dealt

    def afflict(self, target, key: str, seconds: float) -> None:
        if target.alive and seconds > 0.0:
            self.engine._scroll_status(target, key, seconds)

    def reach_px(self) -> float:
        return self.stats["reach"] * TILE

    def bolt(self, allies: bool = False, stop_at_aim: bool = False):
        """First creature on the line, and where the bolt ends."""
        player, limit = self.player, self.reach_px()
        if stop_at_aim:
            limit = min(limit, self.length)
        _x, _y, clear = self.world.raycast(player.x, player.y,
                                           math.atan2(self.uy, self.ux), limit)
        best, hit = min(limit, clear), None
        for entity in self.world.entities:
            if entity is player or not entity.alive or getattr(entity, "dormant", False):
                continue
            if entity.team == player.team and not (allies and _is_ally(entity)):
                continue
            along = ((entity.x - player.x) * self.ux + (entity.y - player.y) * self.uy)
            side = abs((entity.x - player.x) * self.uy - (entity.y - player.y) * self.ux)
            if 0.0 < along < best + entity.radius and side <= entity.radius + 7:
                best, hit = min(along, best), entity
        end = (player.x + self.ux * best, player.y + self.uy * best)
        if hit is not None:
            end = (hit.x, hit.y)
        return hit, end

    def beam_fx(self, end, width: float = 1.0, life: float = 0.35) -> None:
        self.engine.add_fx("beam", self.player.x, self.player.y, life, self.color,
                           tx=end[0], ty=end[1], width=width)

    def cone_tiles(self) -> list[tuple[int, int]]:
        """Open tiles and burnable furniture inside the cone, nearest first."""
        player, level = self.player, self.world
        reach = self.stats["reach"]
        half = math.radians(self.stats["angle"]) / 2.0
        found = []
        span = int(reach) + 1
        px, py = int(player.x // TILE), int(player.y // TILE)
        for ty in range(py - span, py + span + 1):
            for tx in range(px - span, px + span + 1):
                if not level.in_bounds(tx, ty) or (tx, ty) == (px, py):
                    continue
                cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                dx, dy = cx - player.x, cy - player.y
                gap = math.hypot(dx, dy)
                if gap > (reach + 0.3) * TILE or gap < 1.0:
                    continue
                cosine = (dx * self.ux + dy * self.uy) / gap
                # A tile counts when any part of it touches the cone.
                if math.acos(max(-1.0, min(1.0, cosine))) \
                        > half + math.atan2(0.45 * TILE, gap):
                    continue
                # The furniture itself blocks sight: look at its near face.
                near = max(0.0, gap - 0.75 * TILE) / gap
                if not level.has_los((player.x, player.y),
                                     (player.x + dx * near, player.y + dy * near)):
                    continue
                found.append((gap, tx, ty))
        return [(tx, ty) for _gap, tx, ty in sorted(found)]


# ---------------------------------------------------------------------------
# The thirteen effects
# ---------------------------------------------------------------------------
def _magic_missile(z: Zap) -> None:
    hit, end = z.bolt()
    z.beam_fx(end, 1.2)
    if hit is None:
        return
    z.hurt(hit, z.roll(), "arcane")
    z.player.wand_boost = (z.level, z.engine.time + z.stats["boost_seconds"], z.base)


def _fireblast(z: Zap) -> None:
    engine, level = z.engine, z.world
    tiles = z.cone_tiles()
    lit = sum(level.ignite_tile(tx, ty) for tx, ty in tiles)
    for tile in tiles:
        plants.wither(engine, tile)         # burnt before anybody treads on it
    for index, (tx, ty) in enumerate(tiles):
        if index % 2 == 0 and not level.is_solid_tile(tx, ty):
            engine.add_fx("flames", (tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.7, z.color,
                          wait=0.03 * math.hypot(tx - z.player.x / TILE,
                                                 ty - z.player.y / TILE))
    cone = set(tiles)
    for foe in z.foes():
        if (int(foe.x // TILE), int(foe.y // TILE)) not in cone:
            continue
        z.hurt(foe, z.roll(), "fire")
        if foe.alive and not foe.fire_immune:
            foe.statuses.add(make_effect("burn", duration=z.stats["burn"]))
        z.afflict(foe, "cripple", z.stats["cripple"])
        z.afflict(foe, "stun", z.stats["stun"])
    if lit:
        engine.log.add(f"A tűzcsapás {lit} éghető dolgot gyújtott meg.", "magic")


def _frost(z: Zap) -> None:
    hit, end = z.bolt()
    z.beam_fx(end, 1.3)
    tx, ty = int(end[0] // TILE), int(end[1] // TILE)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            z.world.douse_tile(tx + ox, ty + oy)
    if hit is None:
        return
    amount = z.roll()
    chilled = hit.statuses.get("slow")
    if chilled is not None:
        amount *= 0.9333 ** min(10.0, chilled.remaining)
    hit.statuses.remove("burn")
    z.hurt(hit, amount, "cold")
    wet = z.world.is_water(hit.x, hit.y)
    z.afflict(hit, "slow", z.stats["chill_water" if wet else "chill"])


def _lightning(z: Zap) -> None:
    hit, end = z.bolt()
    if hit is None:
        z.engine.add_fx("bolt", z.player.x, z.player.y, 0.5, z.color, points=[end])
        return
    struck, queue = [hit], [hit]
    while queue:
        source = queue.pop(0)
        wet = z.world.is_water(source.x, source.y)
        jump = z.stats["jump_water" if wet else "jump"] * TILE
        near = sorted((foe for foe in z.foes() if foe not in struck
                       and source.distance_to(foe) <= jump + foe.radius),
                      key=source.distance_to)
        struck += near
        queue += near
    share = 0.4 + 0.6 / len(struck)
    if z.world.is_water(hit.x, hit.y):
        share = 1.0
    z.engine.add_fx("bolt", z.player.x, z.player.y, 0.6, z.color,
                    points=[(foe.x, foe.y) for foe in struck[:6]])
    hero = z.player
    shocked = z.world.is_water(hero.x, hero.y) and any(
        z.world.is_water(foe.x, foe.y)
        and foe.distance_to(hero) <= z.stats["jump_water"] * TILE for foe in struck)
    for foe in struck:
        z.hurt(foe, z.roll() * share, "lightning")
    if shocked:
        dealt = z.engine.apply_damage(hero, max(1, round(z.roll() * share * 0.5)),
                                      "lightning", None)
        z.engine.log.add(f"A villám a vízen át téged is megráz: {dealt} sebzés.",
                         "damage")


def _disintegration(z: Zap) -> None:
    player, reach = z.player, z.reach_px()
    line = []
    for foe in z.foes():
        along = (foe.x - player.x) * z.ux + (foe.y - player.y) * z.uy
        side = abs((foe.x - player.x) * z.uy - (foe.y - player.y) * z.ux)
        if 0.0 < along <= reach and side <= foe.radius + 7:
            line.append((along, id(foe), foe))
    for step in range(1, int(reach / (TILE / 2)) + 1):
        tx = int((player.x + z.ux * step * TILE / 2) // TILE)
        ty = int((player.y + z.uy * step * TILE / 2) // TILE)
        z.world.crumble_tile(tx, ty)
        plants.wither(z.engine, (tx, ty))
    z.beam_fx((player.x + z.ux * reach, player.y + z.uy * reach), 1.8, 0.45)
    z.stats = wand_stats(z.base, z.level + max(0, len(line) - 1))
    for _along, _id, foe in sorted(line):
        z.hurt(foe, z.roll(), "arcane")


def _prismatic_light(z: Zap) -> None:
    hit, end = z.bolt()
    level, player = z.world, z.player
    z.beam_fx(end, 1.6, 0.5)
    steps = int(math.hypot(end[0] - player.x, end[1] - player.y) / (TILE / 2)) + 1
    seen = set()
    for step in range(steps + 1):
        cx = int((player.x + z.ux * step * TILE / 2) // TILE)
        cy = int((player.y + z.uy * step * TILE / 2) // TILE)
        seen.update((cx + ox, cy + oy) for ox in range(-2, 3) for oy in range(-2, 3)
                    if level.in_bounds(cx + ox, cy + oy))
    if not seen <= level.explored:
        level.explored.update(seen)
        level.explored_version += 1
    for trap in level.traps:
        if not trap.revealed and (int(trap.x // TILE), int(trap.y // TILE)) in seen:
            trap.revealed = True
            z.engine.log.add(f"A fény csapdát tár fel: {trap.name}.", "system")
    if hit is None:
        return
    evil = {"undead", "demon"} & set(getattr(hit, "traits", ()))
    z.hurt(hit, z.roll() * (z.stats["holy"] if evil else 1.0), "arcane")
    if z.engine.rng.random() < z.stats["blind_chance"]:
        z.afflict(hit, "blind", z.stats["blind"])


def _corrosion(z: Zap) -> None:
    """A lane of gas like DM-300's: it starts narrow and spreads sideways."""
    _hit, end = z.bolt(stop_at_aim=True)
    player = z.player
    # The jet overshoots its mark by a tile, but no wall lets it through.
    length = max(3.0 * TILE, math.hypot(end[0] - player.x, end[1] - player.y) + TILE)
    end = z.world.raycast(player.x, player.y, math.atan2(z.uy, z.ux), length)[:2]
    widest = 2.0 * z.stats["radius"]
    effect = {
        "kind": "wand_gas", "x0": player.x, "y0": player.y, "x": end[0], "y": end[1],
        "age": 0.0, "life": z.stats["seconds"], "stage": -1,
        "stages": (1.0, 1.0 + (widest - 1.0) * 0.55, widest), "stage_seconds": 1.0,
        "damage": z.stats["damage"][0], "timer": 0.0, "color": z.color,
        "inside": set(), "source": player}
    _widen(z.engine, effect)
    z.engine.ground_effects.append(effect)
    z.engine.add_burst(player.x + z.ux * TILE, player.y + z.uy * TILE, z.color,
                       life=0.5, radius=1.0)


def _widen(engine, effect: dict) -> None:
    """The next width of the lane, and the open tiles it reaches."""
    stage = min(len(effect["stages"]) - 1, int(effect["age"] / effect["stage_seconds"]))
    if stage == effect["stage"]:
        return
    effect["stage"] = stage
    effect["radius"] = effect["stages"][stage] * 0.5 * TILE
    lane = set(engine._toxic_cloud_tiles(effect))
    seen = {(int(effect["x0"] // TILE), int(effect["y0"] // TILE))}
    queue = list(seen)
    while queue:                    # gas creeps around corners, not through walls
        tx, ty = queue.pop()
        for near in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)):
            if near in lane and near not in seen:
                seen.add(near)
                queue.append(near)
    effect["tiles"] = sorted(seen)


def update_gas(engine, effect: dict, dt: float) -> bool:
    """Tick one corrosive lane; False when it has faded."""
    _widen(engine, effect)
    effect["timer"] += dt
    if effect["timer"] >= 1.0 - 1e-9:
        effect["timer"] -= 1.0
        for foe in list(engine.level.entities):
            if not foe.alive or foe.team == engine.player.team \
                    or (int(foe.x // TILE), int(foe.y // TILE)) not in effect["tiles"]:
                continue
            dealt = engine.apply_damage(foe, effect["damage"], "acid",
                                        effect["source"], show=False)
            engine.add_floating(foe.x, foe.y - 26, f"-{dealt}", effect["color"])
            if foe.alive:
                foe.statuses.add(make_effect("corrosion", duration=3.0))
    return effect["age"] < effect["life"]


def _living_earth(z: Zap) -> None:
    engine, player = z.engine, z.player
    hit, end = z.bolt()
    z.beam_fx(end, 1.4)
    if hit is None:
        return
    amount = z.roll()
    z.hurt(hit, amount, "physical")
    guardian = next((ally for ally in engine.level.allies
                     if ally.alive and ally.ally_kind == "guardian"), None)
    if guardian is not None:
        guardian.max_hp = max(guardian.max_hp, z.stats["armor"])
        guardian.hp = min(guardian.max_hp, guardian.hp + amount)
        return
    player.stone_armor = min(z.stats["armor"], player.stone_armor + amount)
    player.grant_barrier(max(player.barrier, player.stone_armor))
    if player.stone_armor < z.stats["armor"]:
        return
    spot = engine._mirror_spot(math.atan2(z.uy, z.ux))
    if spot is None:
        return
    player.stone_armor = 0
    player.barrier = 0.0
    guard = add_ally(engine, "golem", spot, "guardian", "Kőőrző")
    guard.max_hp = guard.hp = z.stats["armor"]
    guard.ac = max(0, 6 - z.level // 3)
    guard.attack = AttackStyle("Kőököl", Dice(1, 4, 1 + engine.level.floor // 4),
                               0.35, 1.2, reach=1.5)
    guard.speed = 2.8
    engine.log.add("A kövek Kőőrzővé állnak össze.", "magic")


def _blast_wave(z: Zap) -> None:
    engine = z.engine
    hit, end = z.bolt(stop_at_aim=True)
    z.beam_fx(end)
    engine.add_fx("wave", end[0], end[1], 0.6, z.color, radius=z.stats["radius"] + 0.6)
    engine.trigger_shake(0.25, 0.2)
    centre = (int(end[0] // TILE), int(end[1] // TILE))
    for spot in plants._around(centre, own=True):   # it treads on every plant
        plants.press(engine, spot, next(iter(plants._standing_on(engine, spot)), None))
    for foe in z.foes():
        gap = math.hypot(foe.x - end[0], foe.y - end[1])
        if foe is not hit and gap > z.stats["radius"] * TILE + foe.radius:
            continue
        z.hurt(foe, z.roll(), "physical")
        if not foe.alive:
            continue
        if foe is hit:
            push(engine, foe, z.ux, z.uy, z.stats["push"], z.player, z.stats["stun"])
        else:
            push(engine, foe, foe.x - end[0], foe.y - end[1], z.stats["push_near"],
                 z.player, z.stats["stun"])
    # The blast knows no friends (SPD): a hero too close to it is thrown back
    # unhurt - into a wall, or over the rim of a chasm.
    hero = z.player
    if math.hypot(hero.x - end[0], hero.y - end[1]) \
            <= z.stats["radius"] * TILE + hero.radius:
        push(engine, hero, hero.x - end[0] or -z.ux, hero.y - end[1] or -z.uy,
             z.stats["push_near"], None)


def push(engine, entity, dx: float, dy: float, tiles: float, source,
         stun: float = 0.0) -> float:
    """Hurl a creature; returns the distance flown in tiles.

    Everyone thrown is stunned for ``stun`` seconds, longer after hitting a
    wall.  Over a chasm monsters fall to their death; for the hero the fall
    itself is left to the game (``engine.hero_fall``).
    """
    if entity.alive and stun > 0.0:
        engine._scroll_status(entity, "stun", stun)
    if any(getattr(entity, flag, False) for flag in
           ("immobile", "inanimate", "is_crystal")) or \
            getattr(entity, "can_be_displaced", True) is False or \
            entity.statuses.has("root") or getattr(entity, "viewer_invulnerable", False):
        return 0.0
    if getattr(entity, "is_boss", False):
        tiles = (tiles + 1.0) / 2.0
    size = math.hypot(dx, dy)
    ux, uy = (dx / size, dy / size) if size > 1e-6 else (1.0, 0.0)
    flown, step, slammed = 0.0, 4.0, False
    while flown < tiles * TILE:
        nx, ny = entity.x + ux * step, entity.y + uy * step
        # The leading edge counts: bodies are stopped before their middle
        # would get over the rim.
        edge = entity.radius + step
        if engine.level.tile_at_px(entity.x + ux * edge, entity.y + uy * edge) \
                == CHASM and not entity.is_aquatic \
                and not getattr(entity, "is_boss", False) \
                and not entity.statuses.has("levitate") \
                and "flying" not in getattr(entity, "traits", ()):
            if entity.is_player:
                entity.pending = None
                engine.hero_fall = True
                engine.add_floating(entity.x, entity.y - 30, "LEZUHANSZ", (232, 174, 150))
                engine.log.add("A lökéshullám a szakadékba taszít!", "combat")
                return flown / TILE
            entity.x += ux * edge
            entity.y += uy * edge
            engine.add_floating(entity.x, entity.y - 30, "LEZUHAN", (196, 174, 232))
            engine.log.add(f"{entity.name} a szakadékba zuhan.", "combat")
            entity.raging = True        # not even a brute comes back from there
            engine.apply_damage(entity, entity.hp + 9999, "physical", source,
                                show=False)
            return flown / TILE
        if not entity.can_move_to(engine.level, nx, ny):
            slammed = True
            break
        entity.x, entity.y = nx, ny
        flown += step
    entity.ai_path = None
    entity.pending = None
    distance = flown / TILE
    if slammed and entity.alive:
        base = max(1, int(round(distance)))
        engine.apply_damage(entity, engine.rng.randint(base, 2 * base), "physical",
                            source)
        if entity.alive:
            engine._scroll_status(entity, "stun",
                                  min(5.0, max(1.0, stun) + distance / 2.0))
    return distance


MAJOR, MINOR = ("stun", "slow", "terror"), ("weaken", "blind", "cripple")


def corruption_resist(enemy) -> float:
    """SPD: 1 + XP, times up to five at full health, less for debuffs."""
    share = enemy.hp / max(1, enemy.max_hp)
    resist = (1.0 + max(0, enemy.xp)) * (1.0 + 4.0 * share ** 2)
    for key, effect in enemy.statuses.effects.items():
        if key in MAJOR or key in ("freeze", "charm"):
            resist *= 0.5
        elif "buff" not in effect.tags:
            resist *= 0.75
    return resist


def _corruption(z: Zap) -> None:
    engine = z.engine
    hit, end = z.bolt()
    z.beam_fx(end, 1.2, 0.5)
    if hit is None or getattr(hit, "inanimate", False) \
            or getattr(hit, "training_dummy", False):
        return
    resist = corruption_resist(hit)
    if z.stats["power"] > resist and not getattr(hit, "is_boss", False):
        corrupt(engine, hit)
        return
    strong = engine.rng.random() < z.stats["power"] / resist
    pool = [key for key in (MAJOR if strong else MINOR) if not hit.statuses.has(key)]
    key = engine.rng.choice(pool or MINOR)
    # A stun as long as the other curses would decide every fight.
    z.afflict(hit, key, min(4.0, z.stats["weaken"]) if key == "stun"
              else z.stats["weaken"])
    engine._provoke(hit, z.player)
    engine.log.add(f"{hit.name} ellenáll a megrontásnak, de meggyengül.", "magic")


def corrupt(engine, enemy) -> None:
    """The enemy changes sides for good; its reward is paid at once."""
    engine.grant_xp(enemy.xp)
    if enemy.uid is not None:
        engine.level.dead_uids.add(int(enemy.uid))
        enemy.uid = None
    enemy.xp = 0
    enemy.gold = 0
    enemy.loot = []
    enemy.team = engine.player.team
    enemy.ally_kind = "corrupted"
    enemy.expires = None
    enemy.pending = None
    enemy.ai_dir = None
    enemy.hp = enemy.max_hp
    enemy.name = f"Megrontott {enemy.name}"
    enemy.statuses.clear_all()
    enemy.home = None
    engine.level.allies.append(enemy)
    engine.add_burst(enemy.x, enemy.y, (118, 62, 150), life=1.0, radius=2.0)
    engine.add_floating(enemy.x, enemy.y - 34, "MEGRONTVA", (176, 116, 214))
    engine.log.add(f"{enemy.name} mostantól melletted harcol.", "magic")


def _wards(engine) -> list:
    return [ally for ally in engine.level.allies
            if ally.alive and ally.ally_kind == "ward"]


def _ward_at(engine, aim):
    return next((ward for ward in _wards(engine)
                 if math.hypot(ward.x - aim[0], ward.y - aim[1]) <= 0.8 * TILE), None)


def _ward_room(engine, key: str, aim) -> bool:
    used = sum(ward.tier for ward in _wards(engine))
    ward = _ward_at(engine, aim)
    # Without energy to spare a sentry can still be mended.
    if used < wand_stats(key)["energy"] or (ward is not None and ward.tier > 3):
        return True
    engine.log.add("Őrszem pálcája: nincs több őrszem-energia.", "system")
    engine.add_floating(engine.player.x, engine.player.y - 30, "NINCS ENERGIA",
                        (236, 196, 112))
    return False


def ward_range(tier: int) -> float:
    """How far a ward sees, in tiles: 4 at tier 1, 9 at tier 6."""
    return 3.0 + tier


def _warding(z: Zap) -> None:
    engine = z.engine
    ward = _ward_at(engine, z.aim)
    if ward is None:
        _set_ward(z)
        return
    z.beam_fx((ward.x, ward.y))
    used = sum(other.tier for other in _wards(engine))
    ward.wand_level = max(ward.wand_level, z.level)
    if used < z.stats["energy"] and ward.tier < WARD_MAX_TIER:
        _raise_ward(engine, ward)
        engine.log.add(f"Őrszem: {ward.tier}. fokozat.", "magic")
    else:
        _mend_ward(engine, ward)
    engine.add_burst(ward.x, ward.y, z.color, life=0.7, radius=1.4)


def _set_ward(z: Zap) -> None:
    engine, level = z.engine, z.world
    reach = min(z.length, z.reach_px())
    _x, _y, clear = level.raycast(z.player.x, z.player.y, math.atan2(z.uy, z.ux),
                                  max(1.0, reach))
    reach = max(0.0, min(reach, clear - 14))
    # A creature in the way: the ward grows on the last free tile before it.
    spot = None
    while reach > 0.0:
        x, y = z.player.x + z.ux * reach, z.player.y + z.uy * reach
        tile = int(x // TILE), int(y // TILE)
        if tile != (int(z.player.x // TILE), int(z.player.y // TILE)) \
                and level.tile(*tile) != CHASM and not level.is_solid_tile(*tile) \
                and not plants._standing_on(engine, tile):
            spot = (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE
            break
        reach -= TILE / 2.0
    if spot is None:
        engine.log.add("Ide nem kerülhet őrszem.", "system")
        z.beam_fx(z.aim)
        return
    z.beam_fx(spot)
    ward = add_ally(engine, "golem", spot, "ward", "Őrszem")
    ward.color, ward.radius = z.color, 8
    ward.attack, ward.immobile = None, True
    ward.tier, ward.shots, ward.wand_level = 0, 0, z.level
    ward.shot_timer = 0.6
    _raise_ward(engine, ward)
    engine.add_burst(ward.x, ward.y, z.color, life=0.7, radius=1.4)
    engine.log.add("Őrszem: 1. fokozat.", "magic")


def _raise_ward(engine, ward) -> None:
    ward.tier += 1
    ward.sprite = f"wand_ward_{ward.tier}"
    if ward.tier < 4:
        ward.max_hp = ward.hp = 1
        return
    ward.name = "Nagy őrszem"
    gained = SENTRY_LIFE[ward.tier] - SENTRY_LIFE.get(ward.tier - 1, 0)
    ward.max_hp = SENTRY_LIFE[ward.tier]
    if ward.tier == 4:                  # shots left in the ward become life
        ward.hp = 15 + (WARD_SHOTS[3] - ward.shots) * 4
    else:
        ward.hp = min(ward.max_hp, ward.hp + gained)


def _mend_ward(engine, ward) -> None:
    amount = engine.rng.randint(*WARD_REPAIR.get(ward.tier, (0, 0)))
    if ward.tier <= 3:
        ward.shots = max(0, ward.shots - amount)
    else:
        ward.hp = min(ward.max_hp, ward.hp + amount)
        engine.spawn_heal_effect(ward, amount)
    engine.log.add(f"{ward.name}: feltöltve.", "magic")


def _regrowth(z: Zap) -> None:
    engine, level = z.engine, z.world
    left, grown = z.stats["grass"], []
    tiles = z.cone_tiles()
    # SPD: a Lotus from three charges on, maybe a pod and a random plant; the
    # tall grass comes after them.
    free = [tile for tile in tiles if tile not in level.plants
            and plants.can_grow(level, tile) and level.tile(*tile) == FLOOR
            and not plants._standing_on(engine, tile)]
    if power_step(z.level) >= 3 and free:
        spot = min(free, key=lambda t: math.hypot((t[0] + 0.5) * TILE - z.aim[0],
                                                  (t[1] + 0.5) * TILE - z.aim[1]))
        free.remove(spot)
        plants.add_lotus(engine, spot, z.level)
    engine.rng.shuffle(free)
    if free and engine.rng.random() < z.stats["pod"]:
        plants.plant(engine, engine.rng.choice(("seedpod", "dewcatcher")), free.pop())
    if free and engine.rng.random() < z.stats["plant"]:
        plants.plant(engine, random_plant(engine.rng), free.pop())
    for tx, ty in tiles:
        if left > 0 and level.grow_grass(tx, ty):
            grown.append((tx, ty))
            left -= 1
    cone = set(tiles)
    for foe in z.foes():
        if (int(foe.x // TILE), int(foe.y // TILE)) in cone:
            z.afflict(foe, "root", z.stats["root"])
            engine._provoke(foe, z.player)
    engine.add_fx("wave", z.player.x, z.player.y, 0.6, z.color, radius=2.0, calm=True)
    engine.log.add(f"Újranövés: {len(grown)} csempe magas fű.", "magic")


def _transfusion(z: Zap) -> None:
    engine, player = z.engine, z.player
    hit, end = z.bolt(allies=True)
    z.beam_fx(end, 1.2, 0.5)
    if hit is None:
        return
    if _is_ally(hit):
        cost = max(1, round(player.max_hp * z.stats["self_cost"]))
        if player.hp <= cost:
            engine.log.add("Túl kevés az életerőd az átömlesztéshez.", "system")
            return
        player.hp -= cost
        hit.hp = min(hit.max_hp, hit.hp + cost + z.stats["heal_extra"])
        engine.spawn_heal_effect(hit, cost)
        engine.log.add(f"Átömlesztés: -{cost} HP, {hit.name} gyógyul.", "magic")
        return
    player.grant_barrier(max(player.barrier, z.stats["barrier"]))
    if "undead" in getattr(hit, "traits", ()):
        z.hurt(hit, z.roll(), "necrotic")
    else:
        z.afflict(hit, "stun", z.stats["charm"])
        engine._provoke(hit, player)
        engine.add_floating(hit.x, hit.y - 34, "ELBŰVÖLVE", z.color)


_EFFECTS = {
    "wand_magic_missile": _magic_missile, "wand_fireblast": _fireblast,
    "wand_frost": _frost, "wand_lightning": _lightning,
    "wand_disintegration": _disintegration, "wand_prismatic_light": _prismatic_light,
    "wand_corrosion": _corrosion, "wand_living_earth": _living_earth,
    "wand_blast_wave": _blast_wave, "wand_corruption": _corruption,
    "wand_warding": _warding, "wand_regrowth": _regrowth,
    "wand_transfusion": _transfusion,
}


# ---------------------------------------------------------------------------
# Allies
# ---------------------------------------------------------------------------
def _is_ally(entity) -> bool:
    return getattr(entity, "ally_kind", None) is not None


def add_ally(engine, template: str, spot, kind: str, name: str):
    from game.data.bestiary import make_monster
    ally = make_monster(template, spot[0], spot[1], engine.level.floor)
    ally.name, ally.team, ally.ally_kind = name, engine.player.team, kind
    ally.xp = ally.gold = 0
    ally.loot = []
    ally.summoned = True
    ally.expires = None
    engine.level.entities.append(ally)
    engine.level.allies.append(ally)
    return ally


def ally_fell(engine, ally) -> None:
    """An ally's end is no kill: no XP, no loot, no corpse."""
    engine.add_burst(ally.x, ally.y, tuple(ally.color[:3]), life=0.6, radius=1.4)
    engine.log.add(f"{ally.name} elpusztult.", "combat")
    if ally in engine.level.allies:
        engine.level.allies.remove(ally)


def update(engine, dt: float) -> None:
    for ally in list(engine.level.allies):
        if not ally.alive or ally not in engine.level.entities:
            if ally in engine.level.allies:
                engine.level.allies.remove(ally)
            continue
        if ally.expires is not None and engine.time >= ally.expires:
            ally.alive = False
            ally.hp = 0
            engine.add_floating(ally.x, ally.y - 30, "ELHALVÁNYUL", (190, 190, 214))
            engine.level.allies.remove(ally)
            continue
        if ally.statuses.stunned or ally.pending is not None:
            ally.moving = False
            continue
        if ally.ally_kind == "ward":
            _ward_turn(engine, ally, dt)
        elif ally.attack is not None:
            _fighter_turn(engine, ally, dt)


def _nearest_foe(engine, ally, tiles: float):
    best, found = tiles * TILE, None
    for foe in engine.level.entities:
        if not foe.alive or foe.team == ally.team or getattr(foe, "dormant", False):
            continue
        gap = ally.distance_to(foe)
        if gap < best and engine.level.has_los((ally.x, ally.y), (foe.x, foe.y)):
            best, found = gap, foe
    return found


def _ward_turn(engine, ward, dt: float) -> None:
    ward.shot_timer -= dt
    if ward.shot_timer > 0.0:
        return
    foe = _nearest_foe(engine, ward, ward_range(ward.tier))
    if foe is None:
        ward.shot_timer = 0.2
        return
    ward.shot_timer = WARD_SECONDS
    gap = max(1.0, ward.distance_to(foe))
    ward.facing = (foe.x - ward.x) / gap, (foe.y - ward.y) / gap
    low, high = wand_stats("wand_warding", ward.wand_level)["damage"]
    engine.add_fx("beam", ward.x, ward.y, 0.25, ward.color, tx=foe.x, ty=foe.y,
                  width=0.5 + 0.15 * ward.tier)
    dealt = engine.apply_damage(foe, engine.rng.randint(low, high), "arcane",
                                engine.player, show=False)
    engine.add_floating(foe.x, foe.y - 26, f"-{dealt}", ward.color)
    ward.shots += 1
    if ward.tier <= 3:
        spent = ward.shots >= WARD_SHOTS[ward.tier]
    else:
        ward.hp -= SENTRY_COST[ward.tier]
        spent = ward.hp <= 0
    if spent:
        ward.hp, ward.alive = 0, False
        engine.add_burst(ward.x, ward.y, ward.color, life=0.6, radius=1.2)
        engine.add_floating(ward.x, ward.y - 30, "ELHALVÁNYUL", (190, 190, 214))
        engine.level.allies.remove(ward)


def _fighter_turn(engine, ally, dt: float) -> None:
    style, hero = ally.attack, engine.player
    foe = _nearest_foe(engine, ally, ALLY_SIGHT)
    ally.moving = False
    if foe is not None:
        gap = ally.distance_tiles(foe)
        reach = (style.reach * 0.8 if style.ranged
                 else style.reach * 0.85 + foe.radius / TILE)
        if gap <= reach:
            ally.facing = ((foe.x - ally.x) / max(1.0, gap * TILE),
                           (foe.y - ally.y) / max(1.0, gap * TILE))
            if ally.attack_cooldown <= 0.0:
                engine.begin_attack(ally, foe, style)
            return
        goal = foe
    else:
        gap = ally.distance_tiles(hero)
        if gap <= 2.0:
            return
        if gap > ALLY_LEASH:
            spot = engine._mirror_spot(engine.rng.uniform(0.0, math.tau))
            if spot is not None:
                ally.x, ally.y = spot
            return
        goal = hero
    direction = engine._chase_direction(ally, goal.x, goal.y)
    if direction is not None:
        ally.moving = bool(ally.move(engine.level, direction[0], direction[1], dt))


# ---------------------------------------------------------------------------
# Burnable furniture (methods of Level, kept next to the wand that needs them)
# ---------------------------------------------------------------------------
BURNABLE_DECOR = frozenset(("sewer_barrel", "ritual_banner"))
BURNABLE_BARRICADE = "barricade"
DECOR_BURN_SECONDS = 3.0


def burnable_decor(level, tile) -> bool:
    """Wooden barrels and barricades, cloth banners and loose carpets."""
    return (any((p[0], p[1]) == tile and p[3] in BURNABLE_DECOR
                for p in level.decor_props)
            or any((p[0], p[1]) == tile and p[2] == BURNABLE_BARRICADE
                   for p in level.barricades)
            or (tile in level.carpets and tile not in level.boss_carpet_tiles))


def remove_decor(level, tile, ember: bool = True) -> None:
    """Take the burnt piece away; ``ember`` leaves glowing coals behind."""
    keep = [p for p in level.decor_props
            if (p[0], p[1]) != tile or p[3] not in BURNABLE_DECOR]
    wood = [p for p in level.barricades
            if (p[0], p[1]) != tile or p[2] != BURNABLE_BARRICADE]
    if len(keep) != len(level.decor_props) or len(wood) != len(level.barricades):
        level.solid_props.discard(tile)
    level.decor_props, level.barricades = keep, wood
    if tile not in level.boss_carpet_tiles:
        level.carpets.pop(tile, None)
    level.burning_decor.pop(tile, None)
    level.burned_decor[tile] = bool(ember)
    level._last_fov_pos = None          # what stood behind it is visible now


def grow(level, tile, height: float = 1.05) -> bool:
    tx, ty = tile
    if level.tile(tx, ty) != FLOOR or level.is_solid_tile(tx, ty) \
            or tile in level.carpets or tile in level.plants \
            or any((lotus["tx"], lotus["ty"]) == tile for lotus in level.lotuses):
        return False
    if any((int(x // TILE), int(y // TILE)) == tile
           for x, y in (level.stairs, level.stairs_up)):
        return False
    for veg in level.vegetation:
        if (veg.tx, veg.ty) == tile:
            if not (veg.charred or veg.trampled):
                return False
            veg.charred = veg.trampled = veg.furrowed = False
            veg.burning = 0.0
            break
    else:
        veg = Vegetation(tx, ty, height)
        veg.grown = True
        level.vegetation.append(veg)
    level.vegetation_blocks.add(tile)
    level.burned_decor.pop(tile, None)
    return True
