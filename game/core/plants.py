"""Planting, treading and burning plants (rules of SPD's ``Plant``).

``Level.plants`` maps a tile to a plant key.  The combat engine calls
``update`` once per frame; a plant fires when a creature *enters* its tile, so
a seed planted under somebody waits until that tile is entered again.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core.status import make_effect
from game.core.world import CHASM, FLOOR, WALKABLE
from game.data.plants import (BLESS_SECONDS, BLIND_SECONDS, BUBBLE_KEY, BUBBLE_SECONDS, HEAL_PER_SECOND,
                              BURN_SECONDS, CONFUSION_SECONDS, FREEZE_SECONDS,
                              FREEZE_WET_SECONDS, HERB_ARMOR_KEY, HERB_HEAL_KEY,
                              PLANT_SECONDS, PLANTS, SEED_PREFIX, THROW_RANGE,
                              WARDEN_SECONDS, armor_block, is_seed, lotus_preservation,
                              lotus_seconds, plant_of, poison_dose, random_seed)

#: SPD ``PotionOfHealing.cure``.
CURED = ("poison", "cripple", "weaken", "bleed", "blind", "slow", "chill", "confusion")
LEAF = (96, 170, 74)


def tile_of(entity) -> tuple[int, int]:
    return int(entity.x // TILE), int(entity.y // TILE)


def _centre(tile) -> tuple[float, float]:
    return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE


def _around(tile, own: bool = False):
    return [(tile[0] + ox, tile[1] + oy) for oy in (-1, 0, 1) for ox in (-1, 0, 1)
            if own or ox or oy]


def _on_ground(entity) -> bool:
    return (entity.alive and not entity.statuses.has("levitate")
            and "flying" not in getattr(entity, "traits", ())
            and not getattr(entity, "viewer_invulnerable", False))


def _standing_on(engine, tile) -> list:
    return [e for e in engine.level.entities if e.alive and tile_of(e) == tile]


# ---------------------------------------------------------------------------
# Seeds
# ---------------------------------------------------------------------------
def can_grow(level, tile) -> bool:
    """SPD refuses pits, traps and pots; stairs and furniture are ours."""
    tx, ty = tile
    if not level.in_bounds(tx, ty) or level.tile(tx, ty) not in WALKABLE \
            or level.tile(tx, ty) == CHASM or level.is_solid_tile(tx, ty):
        return False
    if any((int(x // TILE), int(y // TILE)) == tile
           for x, y in (level.stairs, level.stairs_up)):
        return False
    return not any((int(trap.x // TILE), int(trap.y // TILE)) == tile
                   for trap in level.traps if trap.armed)


def seed_target(level, player, aim) -> tuple[tuple[int, int], str]:
    """The tile a seed aimed there lands on, and what becomes of it.

    ``"grows"``, ``"lies"`` (on the ground, to be picked up again) or ``"no"``:
    out of reach, or a place that would swallow it.
    """
    dx, dy = aim[0] - player.x, aim[1] - player.y
    gap = math.hypot(dx, dy)
    tile = (int(aim[0] // TILE), int(aim[1] // TILE))
    if tile != tile_of(player):
        # Planting goes by whole tiles: only the tile's own middle counts.
        x, y = _centre(tile)
        if math.hypot(x - player.x, y - player.y) > (THROW_RANGE + 0.5) * TILE:
            return tile, "no"
        # A wall or a closed door stops the throw in front of it.
        _x, _y, clear = level.raycast(player.x, player.y, math.atan2(dy, dx), gap)
        if clear < gap - 1.0:
            reach = max(0.0, clear - TILE * 0.3)
            tile = (int((player.x + dx / gap * reach) // TILE), int((player.y + dy / gap * reach) // TILE))
    if can_grow(level, tile):
        return tile, "grows"
    from game.data.zones import boss_for
    if not level.in_bounds(*tile) or level.tile(*tile) not in WALKABLE or level.tile(*tile) == CHASM \
            or level.boss_floor or boss_for(level.floor) is not None:
        return tile, "no"
    return tile, "lies"


def throw_seed(engine, key: str, aim) -> bool:
    """Throw a carried seed; aimed at the hero's own tile it is planted."""
    player, level = engine.player, engine.level
    if not is_seed(key) or player.item_count(key) <= 0 or not player.alive:
        return False
    if player.pending is not None or player.statuses.stunned:
        return False
    if player.use_cooldown > 0.0:
        engine.log.add(f"Használat: még {player.use_cooldown:.1f} mp.", "system")
        return False
    tile, fate = seed_target(level, player, aim)
    name = PLANTS[plant_of(key)].name
    if fate == "no":
        far = math.hypot(aim[0] - player.x, aim[1] - player.y) > THROW_RANGE * TILE
        engine.log.add("Túl messze (legfeljebb 8 csempe)." if far else
                       f"Oda nem dobhatod: {name} magja elveszne. Nálad marad.", "system")
        return False
    if tile != tile_of(player):
        dx, dy = aim[0] - player.x, aim[1] - player.y
        gap = math.hypot(dx, dy) or 1.0
        player.facing = (dx / gap, dy / gap)
    player.consume(key)
    if not getattr(player, "no_ability_cooldown", False):
        player.use_cooldown = max(player.use_cooldown, PLANT_SECONDS)
    if fate == "lies":
        level.drop_item(key, "consumable", *_centre(tile), dropped=True)
        engine.log.add(f"{name} magja itt nem ered meg, de felveheted.", "system")
        return True
    plant(engine, plant_of(key), tile)
    engine.log.add(f"{name} nőtt ki a földből.", "magic")
    return True


def plant(engine, plant_key: str, tile) -> None:
    """Grow a plant at once; one already standing there withers first."""
    level = engine.level
    if tile in level.plants:
        wither(engine, tile)
    settle(level, plant_key, tile)
    x, y = _centre(tile)
    engine._sfx("plant", 0.8)
    engine.add_burst(x, y, PLANTS[plant_key].color, life=0.6, radius=1.0)
    here = _standing_on(engine, tile)
    for entity in here:
        entity.plant_tile = tile        # already inside: must enter again
    if here and any(_lotus_reaches(lotus, tile) for lotus in level.lotuses):
        trigger(engine, tile, here[0])


def settle(level, plant_key: str, tile) -> None:
    """Put a plant on a tile; tall grass there becomes short grass."""
    level.plants[tile] = plant_key
    level.vegetation_blocks.discard(tile)
    for veg in level.vegetation:
        if (veg.tx, veg.ty) == tile and not veg.charred:
            veg.trampled, veg.burning = True, 0.0


# ---------------------------------------------------------------------------
# Treading
# ---------------------------------------------------------------------------
def press(engine, tile, entity=None) -> bool:
    """Somebody (or a thrown thing) touches a tile."""
    if tile not in engine.level.plants:
        return False
    trigger(engine, tile, entity)
    return True


def wither(engine, tile) -> None:
    """The plant is gone; a Lotus nearby may save its seed."""
    level = engine.level
    key = level.plants.pop(tile, None)
    if key is None:
        return
    x, y = _centre(tile)
    engine.add_burst(x, y, LEAF, life=0.5, radius=0.8)
    chance = max((lotus_preservation(lotus["level"]) for lotus in level.lotuses
                  if _lotus_reaches(lotus, tile)), default=0.0)
    if PLANTS[key].weight and engine.rng.random() < chance:
        level.drop_item(SEED_PREFIX + key, "consumable", x, y, dropped=True)


def trigger(engine, tile, entity=None) -> None:
    key = engine.level.plants.get(tile)
    if key is None:
        return
    wither(engine, tile)
    engine.add_fx("plant", *_centre(tile), 1.3, PLANTS[key].color, plant=key)
    if engine.level.is_visible_px(*_centre(tile)):
        engine._sfx("trample", 0.7)
        who = "" if entity is None else f" ({entity.name})"
        engine.log.add(f"{PLANTS[key].name}{who}.", "combat")
    _EFFECTS[key](engine, tile, entity)


def _afflict(engine, entity, key: str, seconds: float, **more) -> None:
    """Bosses may still resist, like with every other area effect."""
    if entity is None or not entity.alive:
        return
    if getattr(entity, "is_boss", False):
        engine.try_status(entity, key, dc=13, stat="CON", duration=min(3.0, seconds))
        return
    effect = make_effect(key, duration=seconds, **more)
    entity.statuses.add(effect)
    engine.add_floating(entity.x, entity.y - 32, effect.name, effect.color)


def _sungrass(engine, tile, entity) -> None:
    if entity is None:
        return
    seconds = float(entity.max_hp)
    old = entity.statuses.get(HERB_HEAL_KEY)
    effect = entity.statuses.add(make_effect(HERB_HEAL_KEY, duration=seconds))
    if old is not None:
        effect.remaining = old.remaining + seconds
    entity.herb_tile, entity.herb_away = tile, 0.0
    if entity.is_player:
        engine.log.add(f"A Napfű {seconds:.0f} mp-ig gyógyít, amíg itt maradsz.", "heal")


def _earthroot(engine, tile, entity) -> None:
    if entity is None:
        return
    # ``remaining`` is the armour left, in damage points.
    entity.statuses.add(make_effect(HERB_ARMOR_KEY, duration=float(entity.max_hp)))
    entity.herb_tile = tile
    engine.trigger_shake(0.4, 0.12)


def _fadeleaf(engine, tile, entity) -> None:
    if entity is None or not teleport(engine, entity):
        return
    if entity.is_player:
        engine.log.add("Az illólevél máshová sodor.", "magic")
    else:
        lose_track(engine, entity)


def teleport(engine, entity) -> bool:
    """A random open spot anywhere on the floor (SPD ``teleportChar``)."""
    if getattr(entity, "immobile", False) or getattr(entity, "is_boss", False) \
            or getattr(entity, "inanimate", False):
        return False
    level = engine.level
    rooms = [room for room in level.rooms if room is not level.diamond_room]
    for _ in range(120 if rooms else 0):
        room = engine.rng.choice(rooms)
        x = (engine.rng.randrange(room.x, room.x + room.w) + 0.5) * TILE
        y = (engine.rng.randrange(room.y, room.y + room.h) + 0.5) * TILE
        if entity.distance_to((x, y)) < 4 * TILE or not entity.can_move_to(level, x, y) \
                or (int(x // TILE), int(y // TILE)) in level.plants:
            continue
        engine.add_burst(entity.x, entity.y, (206, 222, 226), life=0.7, radius=1.4)
        entity.x, entity.y = x, y
        entity.pending = None
        entity.ai_path = []
        engine.add_burst(x, y, (206, 222, 226), life=0.7, radius=1.4)
        if entity.is_player:
            level.update_fov(x, y, force=True)
        return True
    return False


def _icecap(engine, tile, _entity) -> None:
    level = engine.level
    ring = set(_around(tile, own=True))
    for tx, ty in ring:
        level.douse_tile(tx, ty)
    x, y = _centre(tile)
    engine.add_burst(x, y, (176, 224, 246), life=0.9, radius=1.8)
    for entity in list(level.entities):
        if not entity.alive or tile_of(entity) not in ring:
            continue
        entity.statuses.remove("burn")
        wet = level.is_water(entity.x, entity.y)
        if entity.is_player:
            engine.chill_hero(entity)
        else:
            _afflict(engine, entity, "freeze", FREEZE_WET_SECONDS if wet else FREEZE_SECONDS)


def _firebloom(engine, tile, entity) -> None:
    level = engine.level
    x, y = _centre(tile)
    engine.add_fx("flames", x, y, 1.0, (244, 116, 44))
    level.ignite_tile(*tile)
    for spot in _around(tile):
        level.ignite_tile(*spot)
    if entity is not None and not entity.fire_immune \
            and not level.is_water(entity.x, entity.y):
        entity.statuses.add(make_effect("burn", duration=BURN_SECONDS))


def _sorrowmoss(engine, _tile, entity) -> None:
    if entity is None or "undead" in getattr(entity, "traits", ()):
        return
    seconds, damage = poison_dose(engine.level.floor)
    _afflict(engine, entity, "poison", seconds, damage=damage)


def _swiftthistle(engine, _tile, entity) -> None:
    if entity is None:
        return
    if entity.is_player:
        entity.statuses.add(make_effect(BUBBLE_KEY, duration=BUBBLE_SECONDS))
        engine.log.add("Megáll körülötted az idő: amíg nem támadsz, szabadon "
                       "mozoghatsz.", "magic")
    else:
        # Six free turns at once cannot be shown in real time: a short rush.
        entity.statuses.add(make_effect("haste", duration=3.0, multiplier=2.2))


def _blindweed(engine, _tile, entity) -> None:
    _afflict(engine, entity, "blind", BLIND_SECONDS)
    _afflict(engine, entity, "cripple", BLIND_SECONDS)
    if entity is not None and not entity.is_player:
        lose_track(engine, entity)


def lose_track(engine, monster) -> None:
    """A hunting creature forgets the hero and wanders off."""
    if getattr(monster, "is_boss", False):
        return
    monster.aggro = monster.provoked = False
    if hasattr(monster, "alerted"):
        monster.alerted = False
    monster.pending = None
    monster.ai_dir = None
    monster.ai_path = []


def _stormvine(engine, _tile, entity) -> None:
    _afflict(engine, entity, "confusion", CONFUSION_SECONDS)


def _mageroyal(engine, _tile, entity) -> None:
    if entity is None:
        return
    gone = [key for key in CURED if entity.statuses.remove(key) is not None]
    if entity.is_player:
        engine.log.add("Felfrissültél: a bajok elmúltak." if gone
                       else "Felfrissültél.", "heal")


def _starflower(engine, _tile, entity) -> None:
    if entity is not None:
        entity.statuses.add(make_effect("bless", duration=BLESS_SECONDS))
        engine.add_burst(entity.x, entity.y, (255, 240, 120), life=1.2, radius=1.8)


def _open_spots(engine, tile, count: int) -> list:
    level = engine.level
    spots = [spot for spot in _around(tile)
             if level.in_bounds(*spot) and level.tile(*spot) in WALKABLE
             and level.tile(*spot) != CHASM and not level.is_solid_tile(*spot)]
    engine.rng.shuffle(spots)
    return spots[:count]


def _dewcatcher(engine, tile, _entity) -> None:
    for tx, ty in _open_spots(engine, tile, engine.rng.randint(3, 6)):
        engine.level.floor_dewdrops.append(
            {"tx": tx, "ty": ty, "variant": engine.rng.randrange(3)})


def _seedpod(engine, tile, _entity) -> None:
    for spot in _open_spots(engine, tile, engine.rng.randint(2, 4)):
        engine.level.drop_item(random_seed(engine.rng), "consumable", *_centre(spot),
                               dropped=True)


_EFFECTS = {
    "sungrass": _sungrass, "fadeleaf": _fadeleaf, "icecap": _icecap,
    "firebloom": _firebloom, "sorrowmoss": _sorrowmoss, "swiftthistle": _swiftthistle,
    "blindweed": _blindweed, "stormvine": _stormvine, "earthroot": _earthroot,
    "mageroyal": _mageroyal, "starflower": _starflower, "dewcatcher": _dewcatcher,
    "seedpod": _seedpod,
}


# ---------------------------------------------------------------------------
# Every frame
# ---------------------------------------------------------------------------
def update(engine, dt: float) -> None:
    level = engine.level
    for lotus in list(level.lotuses):
        lotus["life"] -= dt
        if lotus["life"] <= 0.0:
            level.lotuses.remove(lotus)
            engine.add_burst(*_centre((lotus["tx"], lotus["ty"])), (240, 200, 60),
                             life=0.6, radius=1.0)
    _herbs(engine, dt)
    if not level.plants:
        return
    for tile in [tile for tile in level.plants if _on_fire(engine, tile)]:
        wither(engine, tile)
    for entity in list(level.entities):
        if not entity.alive:
            continue
        tile = tile_of(entity)
        if getattr(entity, "plant_tile", None) == tile:
            continue
        if not _on_ground(entity):
            entity.plant_tile = None        # landing here counts as entering
            continue
        entity.plant_tile = tile
        press(engine, tile, entity)


def _on_fire(engine, tile) -> bool:
    """Fire on the plant, or on grass right beside it, destroys it."""
    level = engine.level
    if tile in level.burning_decor:
        return True
    near = {tile, *((tile[0] + ox, tile[1] + oy)
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
    if any(veg.burning > 0.0 and (veg.tx, veg.ty) in near for veg in level.vegetation):
        return True
    x, y = _centre(tile)
    return any(pool["kind"] == "fire"
               and math.hypot(pool["x"] - x, pool["y"] - y) <= pool["radius"]
               for pool in engine.ground_effects)


def _herbs(engine, dt: float) -> None:
    """Sungrass and Earthroot hold only while their owner stays put."""
    for entity in engine.level.entities:
        effects = entity.statuses.effects
        if HERB_HEAL_KEY not in effects and HERB_ARMOR_KEY not in effects:
            continue
        tile = tile_of(entity)
        if getattr(entity, "herb_tile", None) is None:
            entity.herb_tile = tile         # restored from a save
        if entity.herb_tile == tile:
            entity.herb_away = 0.0
        elif HERB_HEAL_KEY in effects and getattr(entity, "hero_class", "") == "vador" \
                and getattr(entity, "herb_away", 0.0) < WARDEN_SECONDS:
            # The forest's child carries the herb's strength along for a while;
            # the armour of roots stays where it grew.
            if not getattr(entity, "herb_away", 0.0):
                engine.log.add(f"A Napfű ereje még {WARDEN_SECONDS:.0f} mp-ig veled marad.", "heal")
            entity.herb_away = getattr(entity, "herb_away", 0.0) + dt
            entity.statuses.remove(HERB_ARMOR_KEY)
        else:
            entity.statuses.remove(HERB_HEAL_KEY)
            entity.statuses.remove(HERB_ARMOR_KEY)
            entity.herb_tile = None
            if entity.is_player:
                engine.log.add("Elléptél: a növény hatása megszűnt.", "system")
            continue
        armor = effects.get(HERB_ARMOR_KEY)
        if armor is not None:
            armor.remaining += dt           # only blows wear it down
        if HERB_HEAL_KEY in effects:
            part = getattr(entity, "herb_part", 0.0) + HEAL_PER_SECOND * dt
            whole = int(part)
            entity.herb_part = part - whole
            if whole and entity.hp < entity.max_hp:
                entity.hp = min(entity.max_hp, entity.hp + whole)
                engine.add_floating(entity.x, entity.y - 24, f"+{whole}", (124, 226, 110))


def absorb(engine, target, amount: int) -> int:
    """Earthroot armour takes its share of a physical blow."""
    armor = target.statuses.get(HERB_ARMOR_KEY)
    if armor is None or amount <= 0:
        return amount
    block = min(amount, armor_block(engine.level.floor))
    armor.remaining -= block
    if armor.remaining <= 0.0:
        target.statuses.remove(HERB_ARMOR_KEY)
    engine.add_floating(target.x, target.y - 42, f"GYÖKÉR -{block}", (170, 140, 92))
    return amount - block


# ---------------------------------------------------------------------------
# Swiftthistle's time bubble
# ---------------------------------------------------------------------------
def bubble_active(engine) -> bool:
    return engine.player.statuses.has(BUBBLE_KEY)


def bubble_tick(engine, dt: float) -> bool:
    """Run the hero's private time; False once the world moves again.

    An attack or a spell bursts the bubble.  Plants and traps he crossed meanwhile
    go off when it ends.
    """
    player, level = engine.player, engine.level
    bubble = player.statuses.get(BUBBLE_KEY)
    if bubble is None:
        return False
    crossed = engine.bubble_presses
    tile = tile_of(player)
    if tile != getattr(player, "plant_tile", None):
        player.plant_tile = tile
        if _on_ground(player) and tile not in crossed:
            crossed.append(tile)
    bubble.remaining -= dt
    struck = player.pending is not None or any(
        shot.team == player.team for shot in engine.projectiles)
    if bubble.remaining > 0.0 and not struck and player.alive:
        return True
    player.statuses.remove(BUBBLE_KEY)
    engine.log.add("Az idő újra elindul.", "magic")
    engine.bubble_presses = []
    for spot in crossed:
        here = next((e for e in _standing_on(engine, spot) if _on_ground(e)), None)
        press(engine, spot, here)
        for trap in level.traps:
            # The hero is long gone: the mechanism snaps at empty air.
            if trap.armed and (int(trap.x // TILE), int(trap.y // TILE)) == spot \
                    and spot != tile_of(player):
                trap.armed, trap.revealed, trap.trigger_anim = False, True, 0.75
                engine._sfx("trap", 0.5)
    return False


# ---------------------------------------------------------------------------
# Lotus and planted corners
# ---------------------------------------------------------------------------
def _lotus_reaches(lotus, tile) -> bool:
    return math.hypot(lotus["tx"] - tile[0], lotus["ty"] - tile[1]) <= lotus["level"]


def add_lotus(engine, tile, level: int) -> None:
    engine.level.lotuses.append({"tx": tile[0], "ty": tile[1], "level": int(level),
                                 "life": lotus_seconds(level)})
    engine.add_burst(*_centre(tile), (250, 214, 70), life=1.0, radius=1.6)


def bare(level, tile) -> bool:
    """Free, plain floor for something that grows while the floor is built."""
    taken = {(int(o.x // TILE), int(o.y // TILE)) for o in
             (*level.items, *level.chests, *level.bone_piles, *level.traps,
              *level.entities)}
    return (level.tile(*tile) == FLOOR and tile not in taken and tile not in level.plants
            and tile not in level.carpets and tile not in level.torch_tiles
            and can_grow(level, tile))
