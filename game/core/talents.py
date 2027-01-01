"""Skill tree rules at play: the hooks, and the Zsivány's own talents.

``game.data.talents`` holds the names and numbers shown to the player, this
module makes them work.  The combat engine calls the small hooks below, the
same way it uses :mod:`game.core.gladiator`; a hero without talents passes
through all of them untouched.  The rules of the Harcos, the Varázsló and the
Kóborló live in :mod:`game.core.class_talents`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from game.config import TILE
from game.core import class_talents as more, crown_powers, surprise
from game.core.entities import AttackStyle
from game.core.status import make_effect

ABILITY_KINDS = frozenset(
    ("roll", "knives", "decoy", "death_mark", "rush", "cloak", "freerun",
     *more.RESOLVERS, *crown_powers.RESOLVERS))
ROLL_STAMINA = 15.0
KNIFE_MODEL = "item_throwing_knife"
SURPRISE_COLOR = (226, 206, 150)
SHADOW = (150, 136, 196)
WIND = (126, 206, 170)

# --- Bérgyilkos: preparation (SPD's Preparation buff, 1 turn = 1 second) ----
PREP_SECONDS = (1.0, 3.0, 5.0, 9.0)
PREP_BONUS = (0.10, 0.20, 0.35, 0.50)
PREP_ROLLS = (1, 1, 2, 3)
# [preparation level][Fokozott halálosság rank]
KILL_BELOW = ((.03, .04, .05, .06), (.10, .13, .17, .20),
              (.20, .27, .33, .40), (.50, .67, .83, 1.0))
BLINK_TILES = ((1, 1, 2, 2), (2, 3, 4, 5), (3, 4, 6, 7), (4, 6, 8, 10))
BOUNTY = ((0, .02, .04, .06), (0, .04, .08, .12),
          (0, .08, .16, .24), (0, .16, .32, .48))
VANISH = (0.0, 0.30, 0.50, 0.70)
CLOAK_COOLDOWN = 30.0

# --- Szabadfutó: momentum ----------------------------------------------------
MAX_MOMENTUM = 10.0
FREERUN_SPEED = 2.0
MAX_DODGE = 0.60


@dataclass
class Strike:
    """What talents add to one melee blow of the hero."""
    flat: int = 0
    mult: float = 1.0
    rolls: int = 1
    crit: bool = False
    prep: int = 0                   # preparation level 1-4, 0: unprepared
    surprise: bool = False


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------
def prep_level(player) -> int:
    """Preparation level 0-4 of an invisible Bérgyilkos."""
    if getattr(player, "hero_class", "") != "bergyilkos" \
            or not player.statuses.has("invisible"):
        return 0
    return sum(1 for seconds in PREP_SECONDS if player.prep_time >= seconds)


def blink_range(player) -> float:
    level = prep_level(player)
    if not level:
        return 0.0
    return float(BLINK_TILES[level - 1][player.talent("assassins_reach")])


def dodge_chance(player) -> float:
    """Full evasion: the freerunning Szabadfutó (0..0.6), a Kensai's stance."""
    if getattr(player, "freerun_left", 0.0) <= 0.0:
        return 0.05 * more.stance_rank(player)
    points = player.level / 2.0
    rank = player.talent("evasive_armor")
    if rank and player.armor_key:
        # Cloth and leather ask for nothing; they count as a 10 STR armour.
        need = player.armor_str_req(player.armor_key) or 10
        points += rank * max(0, player.strength - need)
    return min(MAX_DODGE, points / 100.0)


def dodges(engine, player) -> bool:
    """Roll the freerunner's evasion against one blow or missile."""
    if engine.rng.random() >= dodge_chance(player):
        return False
    engine.add_floating(player.x, player.y - 30, "KITÉRÉS", WIND)
    name = "Szabadfutás" if player.freerun_left > 0.0 else "Áramló állás"
    engine.log.add(f"{name}: kitértél a támadás elől.", "combat")
    return True


def is_surprised(player, target, engine=None) -> bool:
    """An enemy that has not noticed the hero, or cannot see the blow coming."""
    if engine is not None and target.team == "enemy" and surprise.unseen(engine, player, target):
        return True
    if player.statuses.has("invisible"):
        return True
    if target.statuses.has("blind") or target.statuses.stunned:
        return True
    return not (getattr(target, "provoked", False)
                or getattr(target, "_detect_played", False))


def detection_factor(player) -> float:
    return (1.0, 0.70, 0.50)[player.talent("silent_steps")]


# ---------------------------------------------------------------------------
# Hooks of the combat engine
# ---------------------------------------------------------------------------
def before_melee(engine, player, target) -> Strike:
    strike = Strike(prep=prep_level(player), surprise=is_surprised(player, target, engine))
    if strike.prep:
        strike.mult += PREP_BONUS[strike.prep - 1]
        strike.rolls = PREP_ROLLS[strike.prep - 1]
        target.loot_bonus = BOUNTY[strike.prep - 1][player.talent("bounty_hunter")]
        engine.add_floating(target.x, target.y - 48,
                            f"FELKÉSZÜLT CSAPÁS {'I' * strike.prep if strike.prep < 4 else 'IV'}",
                            SHADOW)
    rank = player.talent("sucker_punch")
    if rank and strike.surprise and not getattr(target, "sucker_punched", False):
        target.sucker_punched = True
        strike.flat += 2 if rank == 2 else engine.rng.randint(1, 2)
        engine.add_floating(target.x, target.y - 40, "ORVUL", SURPRISE_COLOR)
    more.before_melee(engine, player, target, strike)
    crown_powers.before_melee(engine, player, strike)
    return strike


def after_melee(engine, player, target, dealt: int, strike: Strike) -> None:
    """Execution, poison and the echo blow of a landed melee hit."""
    if strike.prep and target.alive:
        _try_execute(engine, player, target, strike.prep)
    if target.alive:
        chance = (0.0, 0.20, 0.30, 0.40)[player.talent("poisoner")]
        if chance and engine.rng.random() < chance \
                and "undead" not in getattr(target, "traits", ()) \
                and not getattr(target, "inanimate", False):
            effect = target.statuses.add(make_effect("poison"))
            engine.add_floating(target.x, target.y - 34, "MÉREG", effect.color)
    rank = player.talent("thousand_blades")
    if rank and dealt > 0:
        player.blade_count += 1
        if player.blade_count >= 6 - rank:
            player.blade_count = 0
            if target.alive:
                engine.add_floating(target.x, target.y - 44, "EZER PENGE",
                                    SURPRISE_COLOR)
                engine.apply_damage(target, max(1, round(dealt * 0.40)),
                                    "physical", player)
    if strike.prep and not target.alive:
        cut = VANISH[player.talent("vanish")]
        if cut:
            left = player.cooldowns.get("shadow_cloak", 0.0)
            player.cooldowns["shadow_cloak"] = max(0.0, left - CLOAK_COOLDOWN * cut)
            engine.log.add("Nyomtalanul: az Árnyékköpeny hamarabb visszatér.", "magic")
    target.loot_bonus = 0.0
    more.after_melee(engine, player, target, dealt)


def _try_execute(engine, player, target, level: int) -> None:
    if getattr(target, "inanimate", False) or getattr(target, "training_dummy", False) \
            or target.damage_multiplier() <= 0.0:
        return
    limit = KILL_BELOW[level - 1][player.talent("enhanced_lethality")]
    if getattr(target, "is_boss", False):
        limit /= 5.0
    if target.hp / max(1, target.max_hp) >= limit:
        return
    engine.log.add(f"Kivégzés: {target.name}.", "combat")
    engine.add_floating(target.x, target.y - 56, "KIVÉGZÉS", (244, 64, 64))
    engine.add_fx("slashx", target.x, target.y, 0.45, (232, 52, 56))
    engine.apply_damage(target, target.hp, "physical", player, show=False)


def break_stealth(engine, player) -> None:
    """Any attack ends a Bérgyilkos' invisibility and his preparation."""
    if getattr(player, "hero_class", "") != "bergyilkos":
        return
    player.prep_time = 0.0
    if player.statuses.remove("invisible") is not None:
        engine.add_floating(player.x, player.y - 34, "ELŐBUKKANSZ", SHADOW)


def blink_to(engine, player, target, style) -> bool:
    """Shadow blink: step beside a target that the prepared hero can reach."""
    reach = blink_range(player)
    if not reach or style.ranged or target is None or not target.alive:
        return False
    if player.distance_tiles(target) > reach + style.reach:
        return False
    if not engine.level.has_los((player.x, player.y), (target.x, target.y)):
        return False
    return step_beside(engine, player, target, SHADOW)


def step_beside(engine, player, target, color) -> bool:
    """Appear on the nearest free place next to ``target``."""
    spot = more.beside(engine, player, target)
    if spot is None:
        return False
    engine.add_fx("step", player.x, player.y, 0.60, color, tx=spot[0], ty=spot[1])
    player.x, player.y = spot
    length = math.hypot(target.x - spot[0], target.y - spot[1]) or 1.0
    player.facing = ((target.x - spot[0]) / length, (target.y - spot[1]) / length)
    engine.level.update_fov(player.x, player.y, force=True)
    return True


def hero_hurt(engine, player) -> None:
    """Szellemalak: vanish when a wound brings the hero below 30 %."""
    more.hero_hurt(engine, player)
    rank = player.talent("ghost_form")
    if not rank or not player.alive or player.hp >= player.max_hp * 0.30 \
            or player.talent_timers.get("ghost_form", 0.0) > 0.0:
        return
    player.talent_timers["ghost_form"] = (90.0, 75.0, 60.0)[rank - 1]
    player.statuses.add(make_effect("invisible", duration=1.0 + rank))
    for key in ("bleed", "poison"):
        player.statuses.remove(key)
    engine.add_burst(player.x, player.y, SHADOW, life=0.9, radius=1.8)
    engine.add_floating(player.x, player.y - 40, "SZELLEMALAK", SHADOW)
    engine.log.add("Szellemalak: eltűnsz az ellenfelek elől.", "magic")


def enemy_died(engine, player, target, source) -> None:
    """A victim that falls under the Death Mark halves the ability's wait."""
    more.enemy_died(engine, player, target, source)
    if target.statuses.has("death_mark") and "death_mark" in player.cooldowns:
        player.cooldowns["death_mark"] *= 0.5


def scroll_read(engine, player, key: str) -> None:
    more.scroll_read(player, key)
    rank = player.talent("inscribed_stealth")
    if not rank:
        return
    seconds = (3.0, 5.0)[rank - 1] * (2.0 if key == "upgrade_scroll" else 1.0)
    player.statuses.add(make_effect("invisible", duration=seconds))
    engine.log.add(f"Beírt lopakodás: {seconds:.0f} mp láthatatlanság.", "magic")


def meal_eaten(engine, player) -> None:
    more.meal_eaten(engine, player)
    rank = player.talent("mystical_meal")
    if rank:
        player.cooldown_rush = (3.0, 5.0)[rank - 1]
        engine.log.add(f"Titokzatos étkezés: {player.cooldown_rush:.0f} mp-ig "
                       "gyorsabb várakozás.", "magic")


def tune_projectile(player, projectile) -> None:
    """Lövedéklendület: thrown weapons of a freerunning hero."""
    rank = player.talent("projectile_momentum")
    if rank and projectile.model_key and player.freerun_left > 0.0:
        projectile.power *= 1.0 + 0.15 * rank
        projectile.radius = round(projectile.radius * (1.0 + 0.5 * rank))
    more.tune_projectile(player, projectile)


# ---------------------------------------------------------------------------
# Every frame
# ---------------------------------------------------------------------------
def update(engine, dt: float) -> None:
    player = engine.player
    if player is None or not player.alive or not hasattr(player, "talents"):
        return
    _update_barrier(player, dt)
    player.dodge_timer = max(0.0, player.dodge_timer - dt)
    player.cooldown_rush = max(0.0, player.cooldown_rush - dt)
    for key in list(player.talent_timers):
        player.talent_timers[key] -= dt
        if player.talent_timers[key] <= 0.0:
            del player.talent_timers[key]
    hidden = player.statuses.has("invisible")
    _update_roll(engine, player, dt)
    _update_shadows(player, hidden, dt)
    if player.hero_class == "bergyilkos":
        player.prep_time = player.prep_time + dt if hidden else 0.0
        if player.cloak_active:
            if hidden:
                player.cooldowns["shadow_cloak"] = CLOAK_COOLDOWN
            else:
                player.cloak_active = False
    elif player.hero_class == "szabadfuto":
        _update_momentum(engine, player, hidden, dt)
    for copy in list(getattr(engine.level, "mirror_images", ()) or ()):
        expires = getattr(copy, "expires", None)
        if expires is not None and engine.time >= expires:
            engine.add_burst(copy.x, copy.y, copy.color, life=0.5, radius=1.2)
            engine._release_mirror(copy)
    if player.talent("thiefs_intuition"):
        _sense_mimics(engine, player, dt)
    more.update(engine, player, dt)


def _update_barrier(player, dt: float) -> None:
    dt *= more.decay_rate(player)
    if player.barrier <= 0.0:
        return
    if player.barrier_hold > 0.0:
        player.barrier_hold -= dt
    else:
        player.barrier = max(0.0, player.barrier - dt)


def _update_shadows(player, hidden: bool, dt: float) -> None:
    rank = player.talent("protective_shadows")
    if not rank or not hidden:
        player.shadow_timer = 0.0
        return
    player.shadow_timer += dt
    step, limit = ((2.0, 3), (1.0, 5))[rank - 1]
    while player.shadow_timer + 1e-9 >= step:
        player.shadow_timer -= step
        if player.barrier < limit:
            player.grant_barrier(min(limit, math.floor(player.barrier) + 1))


def _update_roll(engine, player, dt: float) -> None:
    if player.roll_move is None:
        return
    ux, uy, speed, left = player.roll_move
    step = min(dt, left)
    if player.statuses.stunned:
        player.roll_move = None
        return
    nx, ny = player.x + ux * speed * step, player.y + uy * speed * step
    if player.can_move_to(engine.level, nx, player.y):
        player.x = nx
    if player.can_move_to(engine.level, player.x, ny):
        player.y = ny
    player.moving = True
    left -= dt
    player.roll_move = (ux, uy, speed, left) if left > 0.0 else None


def _update_momentum(engine, player, hidden: bool, dt: float) -> None:
    stealth = player.talent("speedy_stealth")
    if player.freerun_left > 0.0:
        wait = 10.0 + 4.0 * player.freerun_spent
        player.cooldowns["freerun"] = wait
        if not (hidden and stealth >= 2):
            player.freerun_left = max(0.0, player.freerun_left - dt)
        if player.freerun_left <= 0.0:
            engine.log.add(f"Szabadfutás vége: {wait:.0f} mp várakozás.", "system")
        return
    if player.cooldowns.get("freerun", 0.0) > 0.0:
        return
    gain = 2.0 if hidden and stealth else (1.0 if player.moving else 0.0)
    if gain:
        player.momentum_idle = 0.0
        player.momentum = min(MAX_MOMENTUM, player.momentum + gain * dt)
    elif player.momentum > 0.0:
        player.momentum_idle += dt
        if player.momentum_idle >= 1.0:
            player.momentum_idle -= 1.0
            player.momentum = float(max(0, min(math.floor(player.momentum) - 1,
                                               round(player.momentum * 0.667))))


def _sense_mimics(engine, player, dt: float) -> None:
    player.mimic_timer -= dt
    if player.mimic_timer > 0.0:
        return
    player.mimic_timer = 2.0
    reach = 3.0 * player.talent("thiefs_intuition") * TILE
    for chest in getattr(engine.level, "chests", ()):
        if not getattr(chest, "mimic", False) or chest.opened \
                or getattr(chest, "consumed", False):
            continue
        if math.hypot(chest.x - player.x, chest.y - player.y) > reach \
                or not engine.level.is_visible_px(chest.x, chest.y):
            continue
        engine.add_floating(chest.x, chest.y - 26, "MIMIC!", (236, 120, 86))
        if not getattr(chest, "suspected", False):
            chest.suspected = True
            engine.log.add("Tolvajösztön: ez a láda él! Mimic rejtőzik benne.",
                           "warning")


# ---------------------------------------------------------------------------
# Active talents
# ---------------------------------------------------------------------------
def can_begin(engine, player, ability, aim=None, target=None) -> bool:
    """Requirements beyond the cooldown; explains a refusal in the log."""
    reason = ""
    if ability.kind == "roll" and player.stamina < ROLL_STAMINA \
            and not player.godmode:
        reason = f"nincs elég állóképesség ({ROLL_STAMINA:.0f} kell)."
    elif ability.kind == "freerun" and player.momentum < 1.0:
        reason = "nincs lendületed - fuss egy kicsit."
    elif ability.kind == "decoy" and engine.mirror_image_count() >= 2:
        reason = "már két tükörkép él."
    elif ability.kind == "knives" and not _knife_targets(engine, player, ability):
        reason = "nincs látható ellenfél 6 csempén belül."
    elif ability.kind in more.RESOLVERS:
        reason = more.refusal(engine, player, ability, aim, target)
    elif ability.kind in crown_powers.RESOLVERS:
        reason = crown_powers.refusal(engine, player, ability, aim, target)
    if reason:
        engine.log.add(f"{ability.name}: {reason}", "combat")
        engine.add_floating(player.x, player.y - 30, "MOST NEM", (236, 196, 112))
    return not reason


def resolve(engine, player, pending, ability) -> None:
    _RESOLVERS[ability.kind](engine, player, pending, ability)


def _direction(player, pending) -> tuple[float, float]:
    aim = pending.aim or (player.x, player.y)
    dx, dy = aim[0] - player.x, aim[1] - player.y
    length = math.hypot(dx, dy)
    if length < 1.0:
        dx, dy = player.facing
        length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


def _roll(engine, player, pending, ability) -> None:
    ux, uy = player.facing if player.moving else _direction(player, pending)
    length = math.hypot(ux, uy) or 1.0
    if not player.godmode:
        player.stamina = max(0.0, player.stamina - ROLL_STAMINA)
        player.stamina_delay = player.STAMINA_REGEN_DELAY
    speed = ability.reach * TILE / ability.duration
    player.facing = (ux / length, uy / length)
    player.roll_move = (ux / length, uy / length, speed, ability.duration)
    player.dodge_timer = ability.duration


def _knife_targets(engine, player, ability) -> list:
    found = []
    for enemy in engine.level.entities:
        if not enemy.alive or enemy.team == player.team \
                or getattr(enemy, "dormant", False):
            continue
        gap = player.distance_tiles(enemy)
        if gap <= ability.reach and engine.level.has_los(
                (player.x, player.y), (enemy.x, enemy.y)):
            found.append((gap, id(enemy), enemy))
    return [enemy for _gap, _id, enemy in sorted(found)[:ability.max_targets]]


def _knives(engine, player, pending, ability) -> None:
    weapon = player.attack_style()
    style = AttackStyle(ability.name, weapon.dice, 0.0, 0.0, reach=ability.reach,
                        ranged=True, projectile_speed=ability.projectile_speed,
                        damage_type="physical", color=ability.color)
    targets = _knife_targets(engine, player, ability)
    for enemy in targets:
        gap = max(1.0, player.distance_to(enemy))
        player.facing = ((enemy.x - player.x) / gap, (enemy.y - player.y) / gap)
        if engine.fire_projectile(player, style, (enemy.x, enemy.y),
                                  label=ability.name, ammo_key=KNIFE_MODEL,
                                  flat_bonus=player.damage_bonus()):
            engine.projectiles[-1].power = ability.power
    engine.log.add(f"{ability.name}: {len(targets)} penge.", "combat")
    break_stealth(engine, player)


def _decoy(engine, player, pending, ability) -> None:
    before = set(map(id, getattr(engine.level, "mirror_images", ()) or ()))
    created = engine.summon_mirror_images(
        min(2, engine.mirror_image_count() + ability.max_targets))
    for copy in engine.level.mirror_images:
        if id(copy) not in before:
            copy.expires = engine.time + ability.duration
    engine.log.add(f"{ability.name}: {created} hasonmás, {ability.duration:.0f} mp.",
                   "magic")


def _death_mark(engine, player, pending, ability) -> None:
    target = pending.target
    aim = pending.aim or (player.x, player.y)
    if target is None or not target.alive:
        target = engine.nearest_enemy(aim[0], aim[1], 2.0 * TILE)
    if target is None or player.distance_tiles(target) > ability.reach + 0.5 \
            or not engine.level.has_los((player.x, player.y), (target.x, target.y)):
        engine.log.add(f"{ability.name}: nincs megjelölhető célpont.", "combat")
        player.cooldowns[ability.key] = min(1.0, player.cooldowns.get(ability.key, 0.0))
        return
    potency = round(ability.power * 100)
    effect = target.statuses.add(make_effect(
        "death_mark", duration=ability.status_duration, potency=potency))
    engine.add_fx("mark", target.x, target.y, 0.85, ability.color, target=target)
    engine.add_floating(target.x, target.y - 34, effect.name.upper(), effect.color)
    engine.log.add(f"{ability.name}: {target.name} +{potency}% sebzést kap, "
                   f"{ability.status_duration:.0f} mp.", "combat")


def _rush(engine, player, pending, ability) -> None:
    """Run through every enemy on a straight line and cut each of them."""
    ux, uy = _direction(player, pending)
    _x, _y, clear = engine.level.raycast(player.x, player.y, math.atan2(uy, ux),
                                         ability.reach * TILE)
    travel = min(ability.reach * TILE, max(0.0, clear - player.radius - 2))
    while travel > 12 and not engine.level.can_stand(
            player.x + ux * travel, player.y + uy * travel, player.radius):
        travel -= 8
    if travel <= 12:
        engine.log.add(f"{ability.name}: nincs szabad hely abban az irányban.", "combat")
        player.cooldowns[ability.key] = min(1.0, player.cooldowns.get(ability.key, 0.0))
        return
    x0, y0 = player.x, player.y
    x1, y1 = x0 + ux * travel, y0 + uy * travel
    engine.add_fx("step", x0, y0, 0.60, ability.color, tx=x1, ty=y1)
    player.x, player.y = x1, y1
    player.facing = (ux, uy)
    engine.level.update_fov(x1, y1, force=True)
    style, hits = player.attack_style(), 0
    for enemy in list(engine.level.entities):
        if not enemy.alive or enemy.team == player.team:
            continue
        if engine._point_segment_distance(enemy.x, enemy.y, x0, y0, x1, y1) \
                <= enemy.radius + player.radius + 6:
            engine._melee_attack(player, enemy, style, label=ability.name,
                                 power=ability.power)
            hits += 1
    engine.log.add(f"{ability.name}: {travel / TILE:.1f} csempe, {hits} ellenfél.",
                   "combat")


def _cloak(engine, player, pending, ability) -> None:
    player.statuses.add(make_effect("invisible", duration=ability.duration))
    player.cloak_active = True
    engine.add_fx("smoke", player.x, player.y, 1.0, ability.color, radius=1.2)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp láthatatlanság - "
                   "készülj a csapásra.", "magic")


def _freerun(engine, player, pending, ability) -> None:
    spent = int(player.momentum + 1e-6)
    player.momentum = 0.0
    player.freerun_spent = spent
    player.freerun_left = 2.0 * spent
    engine.log.add(f"{ability.name}: {player.freerun_left:.0f} mp, "
                   f"{dodge_chance(player) * 100:.0f}% kitérés.", "magic")


_RESOLVERS = {"roll": _roll, "knives": _knives, "decoy": _decoy,
              "death_mark": _death_mark, "rush": _rush, "cloak": _cloak,
              "freerun": _freerun, **more.RESOLVERS, **crown_powers.RESOLVERS}
