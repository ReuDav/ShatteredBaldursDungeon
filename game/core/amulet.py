"""Yendor's amulet: the long hall below Yog-Dzewa and the climb back up.

Yog-Dzewa's death opens a stairway in the wall behind it.  The amulet lies at
the end of the hall below.  Whoever takes it may end the run there, or carry
it all the way up to the surface.

The amulet is cursed.  On every floor without a boss three enemies must fall
after the hero has arrived with it; leaving with fewer makes the curse one
stage worse, for good:

* green:  it sleeps;
* yellow: now and then it calls an enemy within 35 tiles, and all of them are
  as strong as in the ascension challenge of Shattered Pixel Dungeon;
* orange: 75 tiles, faster enemies, the hero is 20% slower;
* red:    everything on the floor knows where the hero is and runs 35% faster,
  the hero is 50% slower and loses 1-2 health a second.

On the boss floors the curse rests: they fill, heal and cleanse the hero.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.config import TILE
from game.core.world import FLOOR
from game.data import spd_parity as parity
from game.data.bestiary import make_monster
from game.data.zones import BOSS_FLOORS

KEY = "amulet"
HALL = 27                       # the floor below the eye's throne room
QUOTA = 3
REST_FLOORS = (20, 15, 10, 5)


@dataclass(frozen=True)
class Stage:
    name: str
    color: tuple[int, int, int]
    reach: float                # tiles from which enemies are called
    pause: float                # seconds between two calls
    hero_speed: float
    foe_speed: float
    effect: str


STAGES = (
    Stage("zöld", (92, 214, 112), 0.0, 0.0, 1.0, 1.0, "Az átok alszik."),
    Stage("sárga", (244, 214, 74), 35.0, 5.0, 1.0, 1.0,
          "35 mezőről hívja az ellenségeket, és azok erősebbek."),
    Stage("narancs", (246, 146, 48), 75.0, 2.5, 0.8, 1.2,
          "75 mezőről hívja az erősebb, gyorsabb ellenségeket. Te 20%-kal lassabb vagy."),
    Stage("piros", (236, 58, 48), math.inf, 0.0, 0.5, 1.35,
          "Az egész szint tudja, hol vagy. Az ellenségek 35%-kal gyorsabbak, te fele olyan "
          "gyors vagy, és másodpercenként 1-2 életerőt veszítesz."),
)

#: Health and damage factor of each kind (AscensionChallenge.modifiers).
POWER = {
    "rat": 10.0, "albino_rat": 10.0, "sewer_snake": 9.0, "gnoll": 9.0, "gnoll_exile": 9.0,
    "swarm_of_flies": 8.5, "crab": 8.0, "hermit_crab": 8.0, "slime": 8.0, "caustic_slime": 8.0,
    "skeleton": 5.0, "crazy_thief": 5.0, "crazy_bandit": 5.0, "dm100": 4.5,
    "ghoul_warden": 4.0, "necromancer": 4.0, "spectral_necromancer": 4.0,
    "bat": 2.5, "gnoll_brute": 2.25, "armored_brute": 2.25, "gnoll_shaman": 2.25,
    "cave_spinner": 2.0, "dm200": 2.0, "dm201": 2.0,
    "ghoul_dwarf": 1.67, "elemental_fire": 1.67, "elemental_frost": 1.67,
    "elemental_shock": 1.67, "elemental_chaos": 1.67, "dwarf_warlock": 1.5,
    "dwarf_monk": 1.5, "senior_monk": 1.5, "golem": 1.33,
    "ripper": 1.2, "succubus": 1.2, "elite_succubus": 1.2, "evil_eye": 1.1,
    "scorpio": 1.1, "acidic_scorpio": 1.1,
}


@dataclass
class Ascent:
    """The hero's climb; lives on the player and in the save."""

    stage: int = 0
    kills: dict[int, int] = field(default_factory=dict)
    settled: set[int] = field(default_factory=set)
    rested: set[int] = field(default_factory=set)
    call_timer: float = 0.0
    bite_timer: float = 1.0

    def to_text(self) -> str:
        return "|".join((
            str(self.stage),
            ",".join(f"{floor}:{count}" for floor, count in sorted(self.kills.items())),
            ",".join(map(str, sorted(self.settled))),
            ",".join(map(str, sorted(self.rested)))))

    @classmethod
    def from_text(cls, text: str) -> "Ascent | None":
        parts = str(text or "").split("|")
        if len(parts) != 4 or not parts[0].strip().isdigit():
            return None

        def floors(chunk: str) -> set[int]:
            return {int(n) for n in chunk.split(",") if n.strip().isdigit() and 1 <= int(n) <= HALL}

        kills = {}
        for chunk in parts[1].split(","):
            floor, _, count = chunk.partition(":")
            if floor.strip().isdigit() and count.strip().isdigit():
                kills[int(floor)] = int(count)
        return cls(min(len(STAGES) - 1, int(parts[0])), kills, floors(parts[2]), floors(parts[3]))


def ascent_of(player) -> Ascent | None:
    return getattr(player, "ascent", None)


def begin(player) -> Ascent:
    if ascent_of(player) is None:
        player.ascent = Ascent()
    return player.ascent


def calm_floor(floor: int) -> bool:
    """Boss floors and the hall: the curse neither acts nor grows here."""
    return floor in BOSS_FLOORS or floor >= HALL


def acting_stage(player, floor: int) -> Stage:
    """The stage whose effects are felt on this floor."""
    ascent = ascent_of(player)
    return STAGES[0] if ascent is None or calm_floor(floor) else STAGES[ascent.stage]


def left_to_kill(player, floor: int) -> int:
    ascent = ascent_of(player)
    if ascent is None or calm_floor(floor) or floor in ascent.settled:
        return 0
    return max(0, QUOTA - ascent.kills.get(floor, 0))


def _is_foe(entity) -> bool:
    return (entity.alive and getattr(entity, "team", "") == "enemy"
            and not getattr(entity, "is_boss", False)
            and getattr(entity, "template_key", "") in POWER)


# ------------------------------------------------------------------ the climb
def leave_upwards(engine, floor: int) -> None:
    """The hero climbs out of a floor: too few fallen enemies feed the curse."""
    ascent = ascent_of(engine.player)
    if ascent is None or calm_floor(floor) or floor in ascent.settled:
        return
    missing = left_to_kill(engine.player, floor)
    ascent.settled.add(floor)
    if missing and ascent.stage < len(STAGES) - 1:
        ascent.stage += 1
        stage = STAGES[ascent.stage]
        engine.log.add(f"Az amulett átka erősödik: {stage.name}.", "damage")
        for line in stage.effect.split(". "):
            engine.log.add(line, "damage")


def arrive(engine) -> bool:
    """A floor has been loaded; True when a boss floor refreshed the hero."""
    player, level = engine.player, engine.level
    ascent = begin(player) if player.item_count(KEY) > 0 else ascent_of(player)
    player.curse_speed = 1.0
    if ascent is None:
        return False
    ascent.call_timer, ascent.bite_timer = 2.0, 1.0
    floor = level.floor
    if floor in REST_FLOORS and floor not in ascent.rested:
        ascent.rested.add(floor)
        rest(engine)
        return True
    if not calm_floor(floor):
        ascent.kills.setdefault(floor, 0)
        if left_to_kill(player, floor):
            _restock(engine)
    tick(engine, 0.0)
    return False


def rest(engine) -> None:
    player = engine.player
    player.statuses.clear_all()
    player.hunger = 0.0
    player.hp = player.max_hp
    player.stamina = float(player.max_stamina)
    player.stamina_exhausted = False
    engine.add_burst(player.x, player.y, (150, 236, 150), life=1.6, radius=2.6)
    engine.add_floating(player.x, player.y - 34, "MEGPIHENTÉL", (150, 236, 150))
    engine.log.add("Itt pihen az átok: jóllaktál, a sebeid és a bajaid elmúltak.", "loot")


def _restock(engine) -> None:
    """Fresh enemies wait on each floor, so that three can always be found."""
    level = engine.level
    want = 10 if level.floor == 1 else max(
        6, round(1.35 * parity.spd_mob_limit(level.floor, engine.rng.randint(0, 2))))
    living = sum(1 for entity in level.entities if _is_foe(entity))
    for _ in range(max(0, want - living)):
        spot = engine._respawn_spot() or _any_spot(engine)
        if spot is None:
            return
        key = parity.weighted_monster_key(engine.rng, level.floor)
        monster = make_monster(key, spot[0], spot[1], level.floor)
        monster.home = spot
        monster.uid = level.next_uid
        level.next_uid += 1
        monster.respawned = True
        level.entities.append(monster)


def _any_spot(engine):
    """A free floor tile out of the hero's sight, for cramped floors."""
    level, player = engine.level, engine.player
    for _ in range(200):
        tx, ty = engine.rng.randrange(level.w), engine.rng.randrange(level.h)
        x, y = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        if (level.tile(tx, ty) == FLOOR and (tx, ty) not in level.visible
                and level.can_stand(x, y, 11) and not engine._in_refuge_tile(x, y)
                and math.hypot(x - player.x, y - player.y) > 8 * TILE
                and not engine._spawn_overlaps(x, y)):
            return x, y
    return None


def enemy_fell(engine, foe) -> None:
    """Called for every enemy that stays dead."""
    player, floor = engine.player, engine.level.floor
    ascent = ascent_of(player)
    if ascent is None or calm_floor(floor) or getattr(foe, "template_key", "") not in POWER:
        return
    before = left_to_kill(player, floor)
    ascent.kills[floor] = ascent.kills.get(floor, 0) + 1
    if before:
        left = before - 1
        engine.add_floating(player.x, player.y - 44, f"{QUOTA - left}/{QUOTA}",
                            STAGES[ascent.stage].color)
        if not left:
            engine.log.add("Az amulett jóllakott ezen a szinten: nyugodtan mehetsz tovább.", "loot")


# ---------------------------------------------------------------- every frame
def _strengthen(foe) -> None:
    factor = POWER[foe.template_key]
    foe.curse_power = factor
    foe.max_hp = max(1, int(round(foe.max_hp * factor)))
    foe.hp = max(1, int(round(foe.hp * factor)))
    foe.damage_scale = float(getattr(foe, "damage_scale", 1.0)) * factor


def tick(engine, dt: float) -> None:
    player, level = engine.player, engine.level
    ascent = ascent_of(player)
    if ascent is None or not player.alive:
        return
    stage = acting_stage(player, level.floor)
    player.curse_speed = stage.hero_speed
    if stage is STAGES[0]:
        return
    foes = [entity for entity in level.entities if _is_foe(entity)]
    for foe in foes:
        if getattr(foe, "curse_power", 1.0) == 1.0:
            _strengthen(foe)
        foe.curse_speed = stage.foe_speed
    _call(engine, ascent, stage, foes, dt)
    if stage is STAGES[3]:
        _bite(engine, ascent, dt)


def _call(engine, ascent: Ascent, stage: Stage, foes, dt: float) -> None:
    ascent.call_timer -= dt
    if stage.pause and ascent.call_timer > 0.0:
        return
    ascent.call_timer = stage.pause
    player = engine.player
    deaf = sorted((foe.distance_tiles(player), id(foe), foe) for foe in foes
                  if not getattr(foe, "provoked", False)
                  and foe.distance_tiles(player) <= stage.reach)
    for _gap, _tie, foe in deaf if not stage.pause else deaf[:1]:
        foe.provoked = True
        engine.add_floating(foe.x, foe.y - 30, "!", stage.color)


def _bite(engine, ascent: Ascent, dt: float) -> None:
    ascent.bite_timer -= dt
    player = engine.player
    if ascent.bite_timer > 0.0 or getattr(player, "invulnerable_timer", 0.0) > 0.0 \
            or getattr(player, "godmode", False):
        return
    ascent.bite_timer += 1.0
    dealt = player.take_damage(engine.rng.randint(1, 2))
    if dealt:
        engine.damage_taken += dealt
        engine.add_floating(player.x, player.y - 26, f"-{dealt}", STAGES[3].color)
    if not player.alive:
        engine.log.add("Az amulett átka felemésztett.", "damage")
        engine._on_death(player, None)


__all__ = ["Ascent", "HALL", "KEY", "POWER", "QUOTA", "REST_FLOORS", "STAGES", "acting_stage",
           "arrive", "ascent_of", "begin", "calm_floor", "enemy_fell", "leave_upwards",
           "left_to_kill", "rest", "tick"]
