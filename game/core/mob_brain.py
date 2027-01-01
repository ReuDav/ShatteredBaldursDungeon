"""How enemies fight: a place of their own around the hero, and their species.

* **Posts.**  Every melee enemy that hunts the hero gets one of the eight tiles
  around him, two never share one; whoever finds no free tile waits a step
  further out.  Bodies that still touch are pushed apart.
* **Facing.**  An enemy that fights keeps looking at its target, also while its
  blow recovers and while it backs away.
* **Species.**  The rules come from the mobs of the original game; one turn
  there is one second here.

The combat engine calls :func:`frame`, :func:`decide`, :func:`struck`,
:func:`shot`, :func:`wounded`, :func:`parries` and :func:`died`.
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, replace

from game.config import TILE
from game.core import demon_spawner, gore
from game.core.dice_and_rules import Dice
from game.core.status import make_effect
from game.core.world import CHASM

AROUND = tuple((dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
#: Closest two bodies may stand to each other, in tiles.
BODY_GAP = 0.86
HERO_GAP = 0.78
POST_REFRESH = 0.15

SCORPIONS = ("scorpio", "acidic_scorpio")
THIEVES = ("crazy_thief", "crazy_bandit")
MONKS = ("dwarf_monk", "senior_monk")
SPINNERS = ("cave_spinner", "spider")
SLIMES = ("slime", "caustic_slime")
SUCCUBI = ("succubus", "elite_succubus")
WHIP_BLEED_CHANCE = 0.67
#: Casters that hit with their hands when the hero stands next to them.
HAND_TO_HAND = ("dwarf_warlock", "dwarf_evoker", "gnoll_shaman", "cultist", "abyss_mage", "wraith")
#: Leap of a ripper: how often, how long it crouches and flies, how far it
#: reaches, how close it must land to hit, and how long the wound bleeds.
LEAP_WAIT, LEAP_CROUCH, LEAP_FLIGHT = (0.8, 1.7), 0.8, 0.42
LEAP_RANGE, LEAP_HIT, LEAP_BLEED = (1.5, 6.0), 0.95, 12.0
#: What an evil eye leaves behind: a seed that helps, or else two dewdrops.
EYE_SEED_CHANCE = 0.67
KIND_SEEDS = ("sungrass", "earthroot", "swiftthistle", "mageroyal", "starflower", "fadeleaf")
ELEMENTALS = ("elemental_fire", "elemental_frost", "elemental_shock", "elemental_chaos")
#: Never stolen: they decide a run or open something.
KEPT = frozenset(("skull_key", "tengu_mask", "kings_crown", "ankh", "upgrade_scroll", "strength_potion", "amulet", "alchemy_kit"))

#: Seconds the falling itself takes; everybody else needs ``FALL_SECONDS``.
FALL_SECONDS = 0.95
SLOW_FALLS = {"dwarf_king": 2.6, "golem": 1.5, "dm100": 1.4, "dm200": 1.7, "dm201": 1.7, "dm300": 2.4,
              "yog": 2.6, "goo": 1.6, "tengu": 1.8, "succubus": 1.3, "elite_succubus": 1.3, "skeleton": 1.1, "bone_skeleton": 1.1}
LIE_SECONDS, FADE_SECONDS = 1.6, 0.7


@dataclass
class Fallen:
    """An enemy on its way to the floor; only a picture."""
    entity: object
    seconds: float
    rises: bool = False         # a ghoul: its corpse takes over from here
    age: float = 0.0

    @property
    def share(self) -> float:
        return min(1.0, self.age / self.seconds)

    @property
    def fade(self) -> float:
        return 1.0 - min(1.0, max(0.0, self.age - self.seconds - LIE_SECONDS) / FADE_SECONDS)

    @property
    def over(self) -> bool:
        return self.age >= self.seconds + (0.0 if self.rises else LIE_SECONDS + FADE_SECONDS)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _key(monster) -> str:
    return getattr(monster, "template_key", "") or ""


def _clock(monster, name: str) -> float:
    """Seconds left on one of the creature's own timers."""
    return getattr(monster, "clocks", {}).get(name, 0.0)


def _set_clock(monster, name: str, seconds: float) -> None:
    if not hasattr(monster, "clocks"):
        monster.clocks = {}
    monster.clocks[name] = seconds


def _hex(engine, target, key: str, seconds: float, label: str, **more) -> None:
    """A curse of the original game: it needs no saving throw."""
    if not target.alive or key in target.statuses.immune:
        return
    effect = make_effect(key, duration=seconds, **more)
    target.statuses.add(effect)
    engine.add_floating(target.x, target.y - 34, label, effect.color)


def _later(engine, seconds: float, action) -> None:
    engine.mob_tasks.append([seconds, action])


def _is_hunter(engine, monster) -> bool:
    return (monster.alive and monster is not engine.player and monster.team != engine.player.team
            and monster.attack is not None and not getattr(monster, "is_boss", False)
            and not getattr(monster, "immobile", False) and not getattr(monster, "no_ai", False)
            and not getattr(monster, "concealed", False))


# ---------------------------------------------------------------------------
# Every frame
# ---------------------------------------------------------------------------
def frame(engine, dt: float) -> None:
    """Timers, promised effects, posts, elbow room and the fallen."""
    gore.tick(engine, dt)
    for fallen in list(engine.fallen):
        fallen.age += dt
        if fallen.over:
            engine.fallen.remove(fallen)
    for task in list(engine.mob_tasks):
        task[0] -= dt
        if task[0] <= 0.0:
            engine.mob_tasks.remove(task)
            task[1]()
    crowd = []
    hero = engine.player
    _watch_hero(engine, hero, dt)
    for monster in engine.level.entities:
        clocks = getattr(monster, "clocks", None)
        if clocks:
            for name, left in clocks.items():
                clocks[name] = max(0.0, left - dt)
        charge = getattr(monster, "gathering", None)
        if charge is not None:
            charge[0] -= dt
            if charge[0] <= 0.0 or not monster.alive:
                monster.gathering = None
        if _is_hunter(engine, monster) and monster.distance_to(hero) < 9 * TILE:
            crowd.append(monster)
    _dash(engine, crowd, dt)
    engine.post_timer -= dt
    if engine.post_timer <= 0.0:
        engine.post_timer = POST_REFRESH
        _share_posts(engine, crowd)
    _elbow_room(engine, crowd, dt)


def _share_posts(engine, crowd) -> None:
    """Hand out the tiles around the hero, nearest hunter first."""
    level, hero = engine.level, engine.player
    hx, hy = int(hero.x // TILE), int(hero.y // TILE)
    hunters = [m for m in crowd if getattr(m, "hunts", None) is hero and not m.attack.ranged
               and not m.is_aquatic]
    for monster in crowd:
        if monster not in hunters:
            monster.post = None
    taken: set[tuple[int, int]] = set()
    for monster in engine.level.entities:       # a boss needs its ground alone
        if monster.alive and monster is not hero and (getattr(monster, "is_boss", False)
                                                      or getattr(monster, "immobile", False)):
            taken.add((int(monster.x // TILE), int(monster.y // TILE)))
    rings = {1: [], 2: []}
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            ring = max(abs(dx), abs(dy))
            tile = (hx + dx, hy + dy)
            if ring == 0 or tile in taken:
                continue
            spot = ((tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE)
            if not level.can_stand(*spot, 10) or not level.has_los(spot, (hero.x, hero.y)):
                continue
            if ring == 1 and dx and dy and level.is_solid_tile(hx + dx, hy) \
                    and level.is_solid_tile(hx, hy + dy):
                continue
            rings[ring].append((tile, spot))
    hunters.sort(key=lambda m: (getattr(m, "post", None) is None, m.distance_to(hero)))
    for ring in (1, 2):
        free = rings[ring]
        for monster in list(hunters):
            if not free:
                break
            old = getattr(monster, "post", None)
            best = min(free, key=lambda spot: monster.distance_to(spot[1])
                       - (0.45 * TILE if old is not None and old[0] == spot[0] else 0.0))
            free.remove(best)
            hunters.remove(monster)
            monster.post = (best[0], best[1], ring)
    for monster in hunters:
        monster.post = None


def _elbow_room(engine, crowd, dt: float) -> None:
    """Two bodies never stand in the same place."""
    level, hero = engine.level, engine.player
    speed = min(1.0, dt * 16.0)
    for i, one in enumerate(crowd):
        for other in crowd[i + 1:]:
            _part(level, one, other, BODY_GAP * TILE * _girth(one, other), speed)
        if one.pending is None and not one.is_aquatic:
            gap = HERO_GAP * TILE
            dx, dy = one.x - hero.x, one.y - hero.y
            dist = math.hypot(dx, dy)
            if 1e-3 < dist < gap:
                _shift(level, one, dx / dist * (gap - dist) * speed, dy / dist * (gap - dist) * speed)


def _girth(one, other) -> float:
    return max(0.72, min(1.35, (one.radius + other.radius) / 22.0))


def _part(level, one, other, gap: float, speed: float) -> None:
    dx, dy = other.x - one.x, other.y - one.y
    dist = math.hypot(dx, dy)
    if dist >= gap:
        return
    if dist < 1e-3:                             # exactly on top: any way out will do
        angle = (id(one) // 64) % 360
        dx, dy, dist = math.cos(angle), math.sin(angle), 1.0
        push = gap * 0.5 * speed
    else:
        push = (gap - dist) * 0.5 * speed
    ux, uy = dx / dist, dy / dist
    # Whoever is in the middle of a blow stands firm; the other gives way.
    first = 0.0 if one.pending is not None and other.pending is None else 1.0
    second = 0.0 if other.pending is not None and one.pending is None else 1.0
    share = 2.0 / max(1.0, first + second)
    _shift(level, one, -ux * push * first * share, -uy * push * first * share)
    _shift(level, other, ux * push * second * share, uy * push * second * share)


def _shift(level, monster, dx: float, dy: float) -> None:
    if (dx or dy) and monster.can_move_to(level, monster.x + dx, monster.y + dy):
        monster.x += dx
        monster.y += dy


def _dash(engine, crowd, dt: float) -> None:
    """A leaping creature flies over chasms too, and may come down in one."""
    for monster in crowd:
        leap = getattr(monster, "leap", None)
        if leap is None:
            continue
        x, y, left, whole = leap
        step = min(1.0, dt / max(dt, left))
        nx, ny = monster.x + (x - monster.x) * step, monster.y + (y - monster.y) * step
        if engine.level.can_stand(nx, ny, monster.radius, allow_chasm=True):
            monster.x, monster.y = nx, ny
            left -= dt
        else:
            left = 0.0
        monster.z = max(0.0, 0.9 * math.sin(min(1.0, left / whole) * math.pi)) if left > 0.0 else 0.0
        monster.leap = (x, y, left, whole) if left > 0.0 else None
        if left <= 0.0:
            _land(engine, monster)


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------
def melee_step(engine, monster, target, style, has_los: bool) -> None:
    """Walk to the own post and strike from there."""
    post = getattr(monster, "post", None) if target is engine.player else None
    ready = has_los and engine.in_reach(monster, target, style)
    if post is not None:
        tile, spot, ring = post
        # Short arms stand closer than the middle of a diagonal tile.
        reach = (style.reach * TILE + target.radius) * 0.90
        dx, dy = spot[0] - target.x, spot[1] - target.y
        far = math.hypot(dx, dy)
        if ring == 1 and far > reach:
            spot = (target.x + dx / far * reach, target.y + dy / far * reach)
        gap = monster.distance_to(spot)
        if ready and ring == 1 and monster.attack_cooldown <= 0.0 and gap < 0.55 * TILE:
            engine.begin_attack(monster, target, style)
            return
        if gap > 0.16 * TILE:
            monster.ai_dir = engine._chase_direction(monster, *spot)
        return
    if ready and monster.distance_to(target) <= style.reach * TILE * 0.82 + target.radius * 0.5:
        if monster.attack_cooldown <= 0.0:
            engine.begin_attack(monster, target, style)
        return
    monster.ai_dir = engine._chase_direction(monster, target.x, target.y)


def _back_off(engine, monster, target) -> bool:
    away = engine._safe_direction(monster, monster.x - target.x, monster.y - target.y)
    if away is None:
        return False
    # A corner leaves only ways that lead towards the hero: then it stands.
    if away[0] * (monster.x - target.x) + away[1] * (monster.y - target.y) < -0.2 * TILE:
        return False
    monster.ai_dir = away
    return True


def decide(engine, monster, target, dist: float, style, has_los: bool) -> bool:
    """The plan of a special creature; False leaves it to the common rules."""
    key = _key(monster)
    if _clock(monster, "flee") > 0.0:
        _back_off(engine, monster, target)
        return True
    if key in SCORPIONS:
        return _scorpion(engine, monster, target, dist, style, has_los)
    if key in THIEVES and getattr(monster, "stolen", None):
        return _run_with_loot(engine, monster, target, dist, has_los)
    if key in HAND_TO_HAND and has_los and dist < 1.55 and target.alive:
        if monster.attack_cooldown <= 0.0:
            fist = replace(style, ranged=False, reach=1.45, windup=0.35, cooldown=1.2, status_key=None)
            engine.begin_attack(monster, target, fist)
        return True
    if not has_los or target is not engine.player:
        return False
    if key == "elite_succubus" and engine.in_reach(monster, target, style):
        # The whip reaches over a comrade: no need to push into the front row.
        if monster.attack_cooldown <= 0.0:
            engine.begin_attack(monster, target, style)
        return True
    if key in SPINNERS and 2.0 < dist < 6.5 and _clock(monster, "web") <= 0.0:
        _set_clock(monster, "web", 10.0)
        web = replace(style, name="Pókháló", ranged=True, projectile_speed=250.0, dice=Dice(1, 4), windup=0.5,
                      cooldown=0.8, status_key=None, color=(232, 238, 232))
        engine.begin_attack(monster, target, web)
        monster.shot_kind = "web"
        return True
    if key in ELEMENTALS and 1.9 < dist < 6.0 and _clock(monster, "bolt") <= 0.0:
        _set_clock(monster, "bolt", engine.rng.uniform(3.0, 5.0))
        engine.begin_attack(monster, target, replace(style, name=monster.name, ranged=True, status_key=None,
                                                     projectile_speed=300.0, windup=0.55, cooldown=1.0))
        return True
    if key == "dm100" and 1.7 < dist < 6.0:
        if monster.attack_cooldown <= 0.0:
            engine.begin_attack(monster, target, replace(style, name="Villámcsapás", ranged=True, projectile_speed=640.0,
                                                         color=(255, 244, 140), windup=0.6, cooldown=1.6))
        return True
    if key in ("dm200", "dm201") and 2.0 < dist < 6.0 and _clock(monster, "vent") <= 0.0:
        return _vent(engine, monster, target, key)
    if key == "golem" and 2.4 < dist < 7.0 and _clock(monster, "pull") <= 0.0:
        return _pull(engine, monster, target)
    if key == "ripper":
        if _clock(monster, "crouch") > 0.0:
            return True
        if "leap" not in getattr(monster, "clocks", {}):
            _set_clock(monster, "leap", engine.rng.uniform(0.0, 0.4))
        if LEAP_RANGE[0] < dist < LEAP_RANGE[1] and _clock(monster, "leap") <= 0.0:
            return _leap(engine, monster, target)
    if key == "evil_eye" and getattr(monster, "gathering", None) is not None:
        return True
    return False


def _scorpion(engine, monster, target, dist, style, has_los) -> bool:
    """It only shoots, never at arm's length, and always wants more room."""
    if not has_los:
        if dist > 4.0:
            monster.ai_dir = engine._chase_direction(monster, target.x, target.y)
        return True
    if dist > style.reach * 0.92:
        monster.ai_dir = engine._chase_direction(monster, target.x, target.y)
        return True
    if monster.attack_cooldown <= 0.0 and dist > 1.7:
        engine._face_aim(monster, (target.x, target.y))
        engine.begin_attack(monster, target, style)
    elif dist < 6.0:
        _back_off(engine, monster, target)
    return True


def _run_with_loot(engine, monster, target, dist, has_los) -> bool:
    """The thief is off; out of sight and far enough he is gone for good."""
    monster.speed = getattr(monster, "own_speed", monster.speed) * 5.0 / 6.0
    if not has_los and dist > 6.0 and not engine.level.is_visible_px(monster.x, monster.y):
        engine.log.add(f"{monster.name} elszökött a zsákmánnyal.", "system")
        engine.add_burst(monster.x, monster.y, (190, 190, 200), life=0.7, radius=1.6)
        monster.stolen = None
        monster.speed = monster.own_speed
        engine.level.entities.remove(monster)
        return True
    if not _back_off(engine, monster, target) and dist < 1.5 and monster.attack_cooldown <= 0.0:
        engine.begin_attack(monster, target, monster.attack)
    return True


def _vent(engine, monster, target, key: str) -> bool:
    """The DM-200 vents gas where the hero stands; the DM-201 lobs acid."""
    _set_clock(monster, "vent", 9.0)
    acid = key == "dm201"
    color = (188, 206, 60) if acid else (96, 176, 72)
    x, y = target.x, target.y
    engine.play_attack_anim(monster, 0.8, 0.4, "ranged")
    monster.attack_cooldown = max(monster.attack_cooldown, 1.4)
    engine.spawn_circle(x, y, 1.5, 0.9, Dice(1, 4), monster, label="Savgránát" if acid else "Mérges gőz", color=color,
                        damage_type="acid" if acid else "poison")

    def cloud() -> None:
        if monster.alive:
            engine.add_hazard(x, y, 1.5, 4.0, 3.0, "acid" if acid else "poison", monster.team, color,
                              status_key="corrosion" if acid else "poison")
    _later(engine, 0.9, cloud)
    return True


def _pull(engine, monster, target) -> bool:
    """The golem calls the hero to itself; one second of warning."""
    _set_clock(monster, "pull", 20.0)
    engine.play_attack_anim(monster, 1.0, 0.5, "ranged")
    monster.attack_cooldown = max(monster.attack_cooldown, 1.6)
    engine.add_fx("gather", target.x, target.y, 1.0, (255, 196, 44), target=target)
    engine.add_floating(monster.x, monster.y - 40, "HÍVÁS", (255, 206, 90))

    def pull() -> None:
        if not monster.alive or not target.alive \
                or not engine.level.has_los((monster.x, monster.y), (target.x, target.y)) \
                or monster.distance_tiles(target) > 8.0:
            return
        spots = [(monster.x + dx * 1.15 * TILE, monster.y + dy * 1.15 * TILE) for dx, dy in AROUND]
        spots = [spot for spot in spots if engine.level.can_stand(*spot, target.radius)]
        if not spots or getattr(target, "godmode", False):
            return
        old = (target.x, target.y)
        target.x, target.y = max(spots, key=target.distance_to)
        target.pending = None
        engine.hero_moved = True
        engine.level.update_fov(target.x, target.y, force=True)
        for x, y in (old, (target.x, target.y)):
            engine.add_burst(x, y, (255, 196, 44), life=0.8, radius=1.8)
        engine.log.add(f"{monster.name} magához teleportált.", "combat")
    _later(engine, 1.0, pull)
    return True


def _watch_hero(engine, hero, dt: float) -> None:
    """How fast the hero really moves, whoever or whatever moves them."""
    was, pace = getattr(engine, "hero_trail", ((hero.x, hero.y), (0.0, 0.0)))
    if dt > 0.0:
        vx, vy = (hero.x - was[0]) / dt, (hero.y - was[1]) / dt
        if math.hypot(vx, vy) > 14 * TILE:          # a teleport is no run
            vx = vy = 0.0
        blend = min(1.0, dt * 8.0)
        pace = (pace[0] + (vx - pace[0]) * blend, pace[1] + (vy - pace[1]) * blend)
    engine.hero_trail = ((hero.x, hero.y), pace)


def _leap(engine, monster, target) -> bool:
    """The ripper crouches; a red cross shows where it will come down.

    It aims where the hero is running to, even when that is a chasm.
    """
    _set_clock(monster, "leap", LEAP_CROUCH + LEAP_FLIGHT + engine.rng.uniform(*LEAP_WAIT))
    level, (vx, vy) = engine.level, engine.hero_trail[1]
    x, y = target.x, target.y
    lead = LEAP_CROUCH * 0.6
    for share in (1.0, 0.5):
        nx, ny = target.x + vx * lead * share, target.y + vy * lead * share
        if level.can_stand(nx, ny, monster.radius, allow_chasm=True) and level.has_los((monster.x, monster.y), (nx, ny)):
            x, y = nx, ny
            break
    _set_clock(monster, "crouch", LEAP_CROUCH + LEAP_FLIGHT)
    monster.ai_dir, monster.pending = None, None
    flat = math.hypot(x - monster.x, y - monster.y) or 1.0
    monster.facing = ((x - monster.x) / flat, (y - monster.y) / flat)
    engine.play_attack_anim(monster, LEAP_CROUCH, 0.35)
    monster.attack_cooldown = max(monster.attack_cooldown, LEAP_CROUCH + LEAP_FLIGHT)
    engine.add_fx("leap_mark", x, y, LEAP_CROUCH + LEAP_FLIGHT, (236, 22, 18), owner=monster)

    def jump() -> None:
        if not monster.alive or monster.statuses.stunned or monster.statuses.has("root"):
            _set_clock(monster, "crouch", 0.0)
            engine.fx[:] = [fx for fx in engine.fx if fx.get("owner") is not monster]
            return
        monster.leap = (x, y, LEAP_FLIGHT, LEAP_FLIGHT)
    _later(engine, LEAP_CROUCH, jump)
    return True


def _land(engine, monster) -> None:
    """Down again: on the hero, beside them, or into the depths."""
    level, hero = engine.level, engine.player
    _set_clock(monster, "crouch", 0.0)
    if hero.alive and hero.z < 0.5 and monster.distance_to(hero) <= LEAP_HIT * TILE:
        hurt = max(1, engine.rng.randint(4, 14) + level.floor // 4 - hero.flat_dr)
        dealt = engine.apply_damage(hero, hurt, "physical", monster, show=False)
        engine.add_floating(hero.x, hero.y - 26, f"-{dealt}", (240, 96, 84))
        engine.add_fx("slashx", hero.x, hero.y, 0.4, (236, 60, 44))
        engine.trigger_shake(0.25, 0.25)
        _hex(engine, hero, "bleed", LEAP_BLEED, "VÉRZÉS")
        engine.log.add(f"{monster.name} rád ugrott: {LEAP_BLEED:.0f} mp vérzés.", "damage")
        monster.attack_cooldown = 0.8
    if not level.can_stand(monster.x, monster.y, monster.radius) \
            and level.tile_at_px(monster.x, monster.y) == CHASM:
        engine.log.add(f"{monster.name} a szakadékba ugrott.", "combat")
        engine.apply_damage(monster, monster.hp + 9999, "physical", None, show=False)


def start_charge(engine, monster, seconds: float) -> None:
    """An evil eye gathers light; the pictures read ``gathering``."""
    monster.gathering = [seconds, seconds]
    monster.ai_dir = None
    engine.play_attack_anim(monster, seconds, 0.45, "ranged")


def lost_charge(source) -> bool:
    """A dead or stunned eye never lets its ray go."""
    if _key(source) != "evil_eye" or source.alive and not source.statuses.stunned:
        return False
    source.gathering = None
    return True


# ---------------------------------------------------------------------------
# What happens on a hit
# ---------------------------------------------------------------------------
def struck(engine, attacker, target, dealt: int) -> None:
    """An enemy's melee blow has landed."""
    if not target.is_player or not attacker.alive:
        return
    key, chance = _key(attacker), engine.rng.random
    if key in THIEVES and not getattr(attacker, "stolen", None):
        _steal(engine, attacker, target, key)
    elif key in SPINNERS:
        if chance() < 0.5:
            _hex(engine, target, "poison", 7.0, "MÉREG")
            _set_clock(attacker, "flee", 4.0)
            _set_clock(attacker, "web", 0.0)
    elif key == "bat" and dealt > 4:
        _drink(engine, attacker, dealt - 4)
        _set_clock(attacker, "flee", 0.7)       # it flutters off after every bite
    elif key in SUCCUBI:
        if key == "elite_succubus" and chance() < WHIP_BLEED_CHANCE:
            _hex(engine, target, "bleed", 4.0, "VÉRZÉS")
        if target.statuses.has("charm"):
            _drink(engine, attacker, 5 + dealt)
        elif chance() < 1.0 / 3.0:
            engine._charm_hero(attacker, target)
    elif key == "ripper" and chance() < 0.5 and not target.statuses.has("bleed"):
        _hex(engine, target, "bleed", 4.0, "VÉRZÉS")
    elif key == "albino_rat" and chance() < 0.5:
        _hex(engine, target, "bleed", 3.0, "VÉRZÉS", damage=1)
    elif key == "crab" and chance() < 0.10:
        _hex(engine, target, "cripple", 1.5, "BECSÍPVE")


def shot(engine, projectile, target) -> None:
    """An enemy's missile has landed."""
    source = projectile.source
    if not target.is_player or source is None:
        return
    key, chance = _key(source), engine.rng.random
    if getattr(source, "shot_kind", None) == "web":
        source.shot_kind = None
        _hex(engine, target, "root", 3.0, "HÁLÓ")
        engine.add_hazard(target.x, target.y, 1.0, 4.0, 0.0, "physical", source.team, (226, 232, 226))
    elif key in SCORPIONS:
        if chance() < 0.5:
            _hex(engine, target, "cripple", 6.0, "LEROKKANTVA")
        if key == "acidic_scorpio":
            _hex(engine, target, "corrosion", 3.0, "SAV")
    elif key in ("dwarf_warlock", "dwarf_evoker") and chance() < 0.5:
        _hex(engine, target, "weaken", 12.0, "GYENGÜLÉS")
    elif key == "gnoll_shaman" and chance() < 0.5:
        curse = ("weaken", "armor_break", "hex")[(getattr(source, "uid", None) or 0) % 3]
        _hex(engine, target, curse, 10.0, {"weaken": "GYENGÜLÉS", "armor_break": "SEBEZHETŐ", "hex": "RONTÁS"}[curse])


def _drink(engine, monster, amount: int) -> None:
    gain = min(monster.max_hp - monster.hp, max(0, int(amount)))
    if gain > 0:
        monster.hp += gain
        engine.add_floating(monster.x, monster.y - 30, f"+{gain}", (120, 220, 130))


def _steal(engine, thief, hero, key: str) -> None:
    """One unworn thing of little fame changes hands; then he runs."""
    from game.data.items import KEYS, item_display_name, split_upgrade
    worn = {getattr(hero, name, None) for name in ("weapon_key", "armor_key", "shield_key", "helm_key", "active_shield_key",
                                                      "ring_key_1", "ring_key_2", "necklace_key")}
    pack = [item for item, count in hero.inventory.items()
            if count > 0 and item not in worn and item not in KEPT and item not in KEYS and split_upgrade(item)[1] < 1]
    if not pack:
        return
    item = engine.rng.choice(sorted(pack))
    if not hero.remove_item(item):
        return
    thief.stolen = item
    thief.own_speed = thief.speed
    thief.post = None
    engine.log.add(f"{thief.name} ellopta: {item_display_name(item, hero)}! Kapd el, mielőtt eltűnik.", "combat")
    engine.add_floating(thief.x, thief.y - 40, "ELLOPVA!", (246, 214, 90))
    if key == "crazy_bandit":
        _hex(engine, hero, "blind", 3.0, "VAKSÁG")
        _hex(engine, hero, "poison", 5.0, "MÉREG")
        _hex(engine, hero, "cripple", 4.0, "SÁNTULÁS")


def wounded(engine, monster, dealt: int, source) -> None:
    """The hero has hurt this enemy."""
    if _key(monster) == demon_spawner.KEY and dealt > 0:
        demon_spawner.wounded(engine, monster, dealt)
    if getattr(monster, "stolen", None) and monster.alive and dealt > 0 and source is engine.player:
        gold = engine.player.gain_gold(engine.rng.randint(3, 9))
        engine.add_floating(monster.x, monster.y - 30, f"+{gold} ARANY", (236, 204, 104))


def soak(monster, amount: float) -> float:
    """Slimes swallow heavy blows: beyond 4 every point counts less and less.

    The flesh of a demon spawner does the same beyond 19.
    """
    if _key(monster) == demon_spawner.KEY and amount > 19:
        return 19.0 + (math.sqrt(8.0 * (amount - 19.0) + 1.0) - 1.0) / 2.0
    if _key(monster) in SLIMES and amount > 4:
        return 4.0 + (math.sqrt(8.0 * (amount - 4.0) + 1.0) - 1.0) / 2.0
    return amount


def parries(engine, monster) -> bool:
    """A monk in focus turns the next blow aside, whatever it is."""
    if _key(monster) not in MONKS or not getattr(monster, "hunts", None) or monster.statuses.stunned \
            or _clock(monster, "focus") > 0.0:
        return False
    _set_clock(monster, "focus", engine.rng.uniform(6.0, 7.0) * (0.75 if _key(monster) == "senior_monk" else 1.0))
    engine.add_floating(monster.x, monster.y - 34, "HÁRÍTÁS", (150, 240, 220))
    engine.add_fx("bash", monster.x, monster.y, 0.30, (150, 240, 220), dx=monster.facing[0], dy=monster.facing[1])
    engine.log.add(f"{monster.name} kivédte a csapást.", "combat")
    return True


# ---------------------------------------------------------------------------
# The end
# ---------------------------------------------------------------------------
def fall(engine, monster, rises: bool = False) -> None:
    """Show how it dies; the rules have already let go of it."""
    engine.fallen.append(Fallen(monster, SLOW_FALLS.get(getattr(monster, "sprite", ""), FALL_SECONDS), rises))
    if len(engine.fallen) > 24:
        del engine.fallen[0]


def _eye_loot(engine, monster) -> None:
    from game.data.plants import SEED_PREFIX
    level = engine.level
    x, y = level.snap_to_floor(monster.x, monster.y, 8) or (monster.x, monster.y)
    if engine.rng.random() < EYE_SEED_CHANCE:
        level.drop_item(SEED_PREFIX + engine.rng.choice(KIND_SEEDS), "consumable", x, y)
        return
    tx, ty = int(x // TILE), int(y // TILE)
    spots = [(tx + dx, ty + dy) for dx, dy in ((0, 0), *AROUND)
             if level.can_stand((tx + dx + 0.5) * TILE, (ty + dy + 0.5) * TILE, 8)] or [(tx, ty)]
    for i in range(2):
        spot = spots[i % len(spots)]
        level.floor_dewdrops.append({"tx": spot[0], "ty": spot[1], "variant": engine.rng.randrange(3)})


def died(engine, monster) -> None:
    """Loot of a thief, the last burst of a skeleton."""
    item = getattr(monster, "stolen", None)
    if item:
        from game.data.items import item_category
        spot = engine.level.snap_to_floor(monster.x, monster.y, 8) or (monster.x, monster.y)
        engine.level.drop_item(item, item_category(item), *spot)
        monster.stolen = None
    if _key(monster) == demon_spawner.KEY:
        demon_spawner.died(engine, monster)
    if _key(monster) == "evil_eye":
        _eye_loot(engine, monster)
    if _key(monster) == "skeleton":
        x, y = monster.x, monster.y

        def burst() -> None:
            hero = engine.player
            engine.add_fx("bones", x, y, 0.7, (232, 226, 204), radius=1.5)
            if hero.alive and math.hypot(hero.x - x, hero.y - y) <= 1.5 * TILE:
                hurt = max(0, engine.rng.randint(5, 10) - 2 * hero.flat_dr)
                dealt = engine.apply_damage(hero, hurt, "physical", None)
                engine.add_floating(hero.x, hero.y - 26, f"-{dealt}", (230, 220, 200))
                engine.log.add("A széteső csontváz szilánkjai eltalálnak.", "damage")
        _later(engine, 0.45, burst)


@contextmanager
def loot_on_the_floor(level):
    """While a game is saved, stolen things lie where their thief stands.

    A thief is not part of a save, his loot must not be lost with him.
    """
    from game.data.items import item_category
    if level is None:
        yield
        return
    before = list(level.items)
    for monster in level.entities:
        item = getattr(monster, "stolen", None)
        if item and monster.alive:
            level.drop_item(item, item_category(item), monster.x, monster.y)
    try:
        yield
    finally:
        level.items[:] = before


__all__ = ["Fallen", "frame", "decide", "melee_step", "struck", "shot", "wounded", "soak", "parries", "fall", "died",
           "loot_on_the_floor"]
