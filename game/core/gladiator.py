"""Gladiator combo system (Tengu-mask Harcos path).

The Gladiator builds a combo counter with every landed melee hit.  Each
successful hit refreshes a 7.5 second window; if the window runs out the
counter drops to zero.  Every third stack opens the next combo, and using a
combo resets the counter.  Combos are bound to the 1-7 shortcut keys/slots.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core.status import make_effect

COMBO_STEP = 3
COMBO_TIMEOUT = 7.5

# (key, name, description, color) - index 0 is the "1" shortcut.
COMBO_DEFS: tuple[tuple[str, str, str, tuple[int, int, int]], ...] = (
    ("cleave", "Hasítás", "Minden közeli ellenfélre csap (2 csempe).", (226, 170, 90)),
    ("clobber", "Súlyos ütés", "+4 sebzés és 1,2 mp kábítás.", (224, 132, 84)),
    ("slam", "Földre sújtás", "+6 sebzés és 2 mp kábítás.", (210, 110, 70)),
    ("parry", "Hárítás", "-3 AC 6 mp-re, és +2 sebzésű vágás.", (120, 190, 226)),
    ("shockwave", "Lökéshullám", "3 csempén belül mindenkit sebez és lassít.", (160, 150, 236)),
    ("crush", "Zúzás", "Garantált kritikus csapás, +4 sebzés.", (232, 92, 76)),
    ("execution", "Kivégzés", "Garantált kritikus, +12 sebzés.", (244, 64, 64)),
)

COMBO_COUNT = len(COMBO_DEFS)


def unlocked_combos(stacks: int) -> int:
    """How many combos are open at this combo counter value (0-7)."""
    return max(0, min(COMBO_COUNT, int(stacks) // COMBO_STEP))


def combo_ready(player, index: int) -> bool:
    if player is None or not getattr(player, "is_gladiator", False):
        return False
    return 0 <= index < unlocked_combos(int(getattr(player, "combo_stacks", 0)))


def _enemies_within(engine, player, radius_tiles: float):
    found = []
    for entity in engine.all_entities():
        if not getattr(entity, "alive", False) or entity.team == player.team:
            continue
        distance = math.hypot(entity.x - player.x, entity.y - player.y)
        if distance <= radius_tiles * TILE + entity.radius:
            found.append((distance, entity))
    found.sort(key=lambda pair: pair[0])
    return [entity for _distance, entity in found]


def _show_combo(engine, player, key: str, target, color) -> None:
    """The combo's movement and picture; the rules are already resolved."""
    player.combo_move = (key, engine.time)
    dx, dy = target.x - player.x, target.y - player.y
    length = math.hypot(dx, dy)
    if length > 1e-6 and key != "cleave":
        player.facing = (dx / length, dy / length)
    fx, fy = player.facing
    wait = 0.15                         # the visible blow needs this long
    if key in ("clobber", "slam", "crush"):
        engine.add_fx("crack", target.x, target.y, 0.80, color, wait=wait,
                      radius=1.7 if key == "slam" else 1.2)
    elif key == "cleave":
        engine.add_fx("wave", player.x, player.y, 0.45, color, wait=0.05, radius=2.0,
                      calm=True)
    elif key == "parry":
        engine.add_fx("bash", player.x, player.y, 0.40, color, wait=wait, dx=fx, dy=fy)
    elif key == "shockwave":
        engine.add_fx("wave", player.x, player.y, 0.75, color, wait=wait, radius=3.0)
    elif key == "execution":
        engine.add_fx("crack", target.x, target.y, 0.90, color, wait=wait, radius=1.6)
        engine.add_fx("slashx", target.x, target.y, 0.50, color, wait=wait, radius=0.85)


def perform_combo(engine, index: int) -> bool:
    """Execute combo ``index`` (0-6).  Returns True when it landed."""
    player = engine.player
    if player is None or not player.alive or player.pending is not None:
        return False
    if player.statuses.stunned or not getattr(player, "is_gladiator", False):
        return False
    if not (0 <= index < COMBO_COUNT):
        return False
    unlocked = unlocked_combos(player.combo_stacks)
    if index >= unlocked:
        need = COMBO_STEP * (index + 1)
        engine.log.add(
            f"{COMBO_DEFS[index][1]}: még {need - player.combo_stacks} találat (..{player.combo_stacks}).", "combat")
        return False

    from game.core import talents, wands
    key, name, _description, color = COMBO_DEFS[index]
    style = player.attack_style()
    enhanced = player.talent("enhanced_combo")
    near = max(2.0, style.reach)
    targets = _enemies_within(engine, player, near)
    if not targets and enhanced >= 3 and key in ("slam", "crush", "execution"):
        # Fejlett kombók +3: leap at a target one tile away for every 3 points.
        for far in _enemies_within(engine, player, player.combo_stacks / 3.0):
            if engine.level.has_los((player.x, player.y), (far.x, far.y)) \
                    and talents.step_beside(engine, player, far, color):
                targets = [far]
                break
    kills = engine.kills
    if not targets:
        engine.log.add(f"{name}: nincs ellenfél a közelben.", "combat")
        return False

    if key == "cleave":
        hit = 0
        for enemy in _enemies_within(engine, player, 2.0):
            engine._melee_attack(player, enemy, style, label=name)
            hit += 1
        engine.log.add(f"{name}: {hit} ellenfélre csapva.", "combat")
    elif key == "clobber":
        target = targets[0]
        engine._melee_attack(player, target, style, label=name, bonus_damage=4)
        if target.alive:
            engine.try_status(target, "stun", dc=14, stat="CON", duration=1.2)
            if enhanced:
                wands.push(engine, target, target.x - player.x, target.y - player.y,
                           3.0, player)
    elif key == "slam":
        target = targets[0]
        engine._melee_attack(player, target, style, label=name, bonus_damage=6)
        if target.alive:
            engine.try_status(target, "stun", dc=14, stat="CON", duration=2.0)
    elif key == "parry":
        player.statuses.add(make_effect("shield", duration=6.0,
                                        ac_bonus=5 if enhanced >= 2 else 3))
        engine._melee_attack(player, targets[0], style, label=name, bonus_damage=2)
        engine.add_floating(player.x, player.y - 34, "HÁRÍTÁS", color)
    elif key == "shockwave":
        hit = 0
        for enemy in _enemies_within(engine, player, 3.0):
            engine._melee_attack(player, enemy, style, label=name, bonus_damage=2)
            if enemy.alive:
                engine.try_status(enemy, "slow", dc=14, stat="CON", duration=2.0)
            hit += 1
        engine.add_burst(player.x, player.y, color, life=0.8, radius=2.4)
        engine.log.add(f"{name}: {hit} ellenfél hullámzik.", "combat")
    elif key == "crush":
        engine._melee_attack(player, targets[0], style, label=name,
                             bonus_damage=4, force_crit=True)
    elif key == "execution":
        target = targets[0]
        engine._melee_attack(player, target, style, label=name,
                             bonus_damage=12, force_crit=True)
        if target.alive and target.hp <= target.max_hp * 0.25:
            engine.apply_damage(target, target.hp + 999, style.damage_type, player)
            engine.add_floating(target.x, target.y - 36, "KIVÉGEZVE", color)

    _show_combo(engine, player, key, targets[0], color)
    player.reset_combo()
    rank = player.talent("lethal_defense")
    if rank and engine.kills > kills:
        if "shield_bash" in player.cooldowns:
            player.cooldowns["shield_bash"] *= (0.5, 0.25, 0.0)[rank - 1]
        player.grant_barrier(round(player.max_hp * 0.05 * rank))
        engine.add_floating(player.x, player.y - 52, "HALÁLOS VÉDELEM", (150, 206, 240))
    player.attack_cooldown = max(player.attack_cooldown, 0.45)
    engine.log.add(f"{name}! Kombó nullázva (..0).", "combat")
    engine.add_floating(player.x, player.y - 36, f"{name.upper()}!", color)
    return True
