"""The dwarf king's crown: heroic armour and its twelve powers.

Data and wording: :mod:`game.data.crown`.  The powers run through the same
resolvers as the talents (:mod:`game.core.talents`); what lasts for a while
lives in the hero's ``TalentState`` and is not saved.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core import class_talents as more
from game.core import wands
from game.core.dice_and_rules import Dice
from game.core.entities import AttackStyle
from game.core.status import make_effect
from game.data.crown import KEY, TAG, choices, is_hero_armor
from game.data.items import ARMORS, split_tag, split_upgrade
from game.data.wands import WANDS, is_wand

GOLD = (250, 212, 104)
#: Wand -> (damage type, lasting effect, its seconds, colour) of the blast.
ELEMENTS = {
    "wand_fireblast": ("fire", "burn", 5.0, (250, 140, 56)),
    "wand_frost": ("cold", "freeze", 3.0, (150, 216, 250)),
    "wand_lightning": ("lightning", "stun", 1.5, (190, 210, 255)),
    "wand_corrosion": ("acid", "corrosion", 6.0, (170, 220, 90)),
    "wand_blast_wave": ("physical", "stun", 2.0, (214, 206, 190)),
    "wand_regrowth": ("magic", "root", 4.0, (120, 206, 110)),
    "wand_living_earth": ("physical", "cripple", 4.0, (170, 140, 96)),
    "wand_prismatic_light": ("magic", "blind", 4.0, (250, 246, 210)),
    "wand_transfusion": ("necrotic", "weaken", 6.0, (226, 70, 96)),
    "wand_disintegration": ("magic", "", 0.0, (196, 90, 240)),
}
FIRE = ELEMENTS["wand_fireblast"]


# --- the crown and the armour ---------------------------------------------------
def refusal_to_wear(player) -> str:
    """Why the crown cannot be used now ("" when it can)."""
    if player.crown_power:
        return "A korona hatalma már a tiéd."
    if not player.is_kensai and not _armor(player):
        return "Nincs rajtad páncél: a koronának nincs mit átalakítania."
    return ""


def _armor(player) -> str:
    return player.armor_key if split_upgrade(player.armor_key or "")[0] in ARMORS else ""


def accept(player, power: str) -> bool:
    """Spend the crown: the power is his, the worn armour becomes heroic."""
    if refusal_to_wear(player) or power not in {entry.key for entry in choices(player.hero_class)} \
            or not player.consume(KEY):
        return False
    player.crown_power = power
    if not player.is_kensai:
        _touch(player, player.armor_key)
    player.refresh_abilities()
    player._seat_ability(power)
    return True


def _touch(player, key: str) -> str:
    """This one piece becomes the heroic armour; nothing else about it changes."""
    new = f"{split_tag(key)[0]}?{TAG}"
    if new == key:
        return key
    player.inventory[key] = player.inventory.get(key, 1) - 1
    if player.inventory[key] <= 0:
        del player.inventory[key]
    player.inventory[new] = 1
    if key in player.armor_upgrades:
        player.armor_upgrades[new] = player.armor_upgrades[key]
    player._carry_gear_knowledge(key, new)
    player.mark_gear_known(new)                 # the crown's light shows all of it
    player.equipped_gear_seen.add(new)
    if player.armor_key == key:
        player.armor_key = new
    return new


def transfer(player, old: str) -> bool:
    """Move the crown's magic from ``old`` to the armour he wears now."""
    if not is_hero_armor(old) or not _armor(player) or player.armor_key == old \
            or not player.consume(old):
        return False                            # the old armour is gone for good
    _touch(player, player.armor_key)
    return True


def ready(player) -> bool:
    """The power answers only while the heroic armour is worn."""
    return bool(player.crown_power) and (player.is_kensai or is_hero_armor(player.armor_key))


# --- questions of the engine ------------------------------------------------------
def soften(player, amount: float) -> float:
    """Kitartás: three quarters of a wound are held back, and remembered."""
    if player.t.endure <= 0.0 or amount <= 0:
        return amount
    player.t.endured += amount * 0.75
    return amount * 0.25


def before_melee(engine, player, strike) -> None:
    t = player.t
    if t.payback > 0:
        t.payback -= 1
        strike.flat += t.payback_blow
        more._note(engine, player, f"VISSZAVÁGÁS +{t.payback_blow}", GOLD, 54)


def hold_back(engine, target, amount: int) -> bool:
    """Halálítélet: the wound waits until the sentence is carried out."""
    doom = getattr(target, "doom", None)
    if doom is None or amount <= 0:
        return False
    doom["sum"] += amount
    return True


def pace(player) -> float:
    """A természet ereje: how much faster he walks and strikes."""
    return 1.5 if player.t.nature > 0.0 else 1.0


def update(engine, player, dt: float) -> None:
    t = player.t
    t.nature = max(0.0, t.nature - dt)
    if t.endure > 0.0:
        t.endure = max(0.0, t.endure - dt)
        if t.endure <= 0.0 and t.endured >= 1.0:
            t.payback, t.payback_blow = 3, max(1, round(t.endured / 6.0))
            engine.log.add(f"Kitartás: {t.endured:.0f} sebzést fogtál fel, a következő 3 ütésed "
                           f"+{t.payback_blow}.", "magic")
            engine.add_burst(player.x, player.y, GOLD, life=0.9, radius=2.0)
    for hawk in more.allies(engine, "crown_hawk"):
        _reveal(engine, hawk, 8.0)


def _reveal(engine, around, tiles: float) -> None:
    level, span = engine.level, int(tiles)
    cx, cy = int(around.x // TILE), int(around.y // TILE)
    if getattr(around, "last_look", None) == (cx, cy):
        return
    around.last_look = (cx, cy)
    before = len(level.explored)
    for ty in range(cy - span, cy + span + 1):
        for tx in range(cx - span, cx + span + 1):
            if level.in_bounds(tx, ty) and math.hypot(tx - cx, ty - cy) <= tiles:
                level.explored.add((tx, ty))
    if len(level.explored) != before:
        level.explored_version += 1


def refusal(engine, player, ability, aim, target) -> str:
    if not ready(player):
        return "csak a hősi páncélodban működik."
    kind = ability.kind
    if kind == "crown_leap" and more.leap_spot(engine, player, aim, ability.reach) is None:
        return "nincs hová leugrani."
    if kind == "crown_smoke" and more.blink_spot(engine, player, aim, ability.reach) is None:
        return "nem látható vagy foglalt hely."
    if kind == "crown_verdict" and more.pick_target(engine, player, aim, target, ability.reach) is None:
        return f"nincs látható ellenfél {ability.reach:.0f} csempén belül."
    if kind == "crown_blades" and more.nearest_seen(engine, player, ability.reach) is None:
        return f"nincs látható ellenfél {ability.reach:.0f} csempén belül."
    return ""


# --- Harcos --------------------------------------------------------------------
def _leap(engine, player, pending, ability) -> None:
    spot = more.leap_spot(engine, player, more._aim(player, pending), ability.reach)
    if spot is None:
        return _again(engine, player, ability, "nincs hová leugrani")
    more._face(player, *spot)
    more._move_hero(engine, player, spot, ability.color, "leap")
    engine.add_fx("wave", *spot, 0.80, ability.color, wait=0.12, radius=ability.radius)
    engine.trigger_shake(0.5, 0.25)
    for foe in more._within(engine, player, *spot, ability.radius):
        _strike(engine, player, foe, ability, "STR")
        more._afflict(engine, foe, "stun", ability.status_duration)


def _shockwave(engine, player, pending, ability) -> None:
    ux, uy = more._face(player, *more._aim(player, pending))
    engine.add_fx("sparks", player.x, player.y, 0.70, ability.color, dx=ux, dy=uy, radius=ability.reach)
    engine.add_fx("wave", player.x, player.y, 0.60, ability.color, radius=2.0)
    engine.trigger_shake(0.6, 0.35)
    hits = 0
    for foe in more._within(engine, player, player.x, player.y, ability.reach):
        gap = max(1.0, player.distance_to(foe))
        ahead = ((foe.x - player.x) * ux + (foe.y - player.y) * uy) / gap
        if ahead < math.cos(math.radians(45)) or not more._sees(engine, player, foe):
            continue
        _strike(engine, player, foe, ability, "STR")
        more._afflict(engine, foe, "cripple", ability.status_duration)
        hits += 1
    engine.log.add(f"{ability.name}: {hits} ellenfél.", "combat")


def _endure(engine, player, pending, ability) -> None:
    player.t.endure, player.t.endured, player.t.payback = ability.duration, 0.0, 0
    engine.add_fx("shout", player.x, player.y, 0.80, ability.color)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp-ig állod a csapásokat.", "magic")


# --- Varázsló ------------------------------------------------------------------
def own_wands(player) -> list[str]:
    """The wands he carries, the strongest first; those that plant wards stay out."""
    keys = [key for key in player.inventory if is_wand(key) and player.item_count(key) > 0
            and split_upgrade(key)[0] in WANDS and split_upgrade(key)[0] != "wand_warding"]
    return sorted(keys, key=lambda key: (-split_upgrade(key)[1], key))


def _blast(engine, player, pending, ability) -> None:
    from dataclasses import replace
    wand = next(iter(own_wands(player)), None)
    kind, status, seconds, color = ELEMENTS.get(split_upgrade(wand or "")[0], FIRE)
    ability = replace(ability, damage_type=kind, color=color)
    engine.add_fx("wave", player.x, player.y, 0.9, color, radius=ability.radius)
    engine.add_burst(player.x, player.y, color, life=1.2, radius=ability.radius)
    engine.trigger_shake(0.5, 0.3)
    for foe in more._within(engine, player, player.x, player.y, ability.radius):
        if more._sees(engine, player, foe):
            _strike(engine, player, foe, ability, "INT")
            if status:
                more._afflict(engine, foe, status, seconds)


def _wild_magic(engine, player, pending, ability) -> None:
    aim = more._aim(player, pending)
    more._face(player, *aim)
    keys = own_wands(player) or ["wand_magic_missile"]

    def shoot():
        if not player.alive:
            return
        key = engine.rng.choice(keys)
        base, level = split_upgrade(key)
        wobble = engine.rng.uniform(-0.12, 0.12)
        dx, dy = aim[0] - player.x, aim[1] - player.y
        c, s = math.cos(wobble), math.sin(wobble)
        wands.Zap(engine, player, base, level,
                  (player.x + dx * c - dy * s, player.y + dx * s + dy * c)).run()
    for number in range(4):
        more.later(player, 0.14 * number, shoot)


def _beacon(engine, player, pending, ability) -> None:
    here = player.t.beacon
    floor = engine.level.floor
    if here is None or here[0] != floor:
        player.t.beacon = (floor, player.x, player.y)
        player.cooldowns[ability.key] = min(1.0, player.cooldowns.get(ability.key, 0.0))
        engine.add_fx("mark", player.x, player.y, 1.2, ability.color, target=player)
        engine.log.add(f"{ability.name}: a jelző a helyén. Nyomd meg újra, és visszaugrasz ide.", "magic")
        return
    player.t.beacon = None
    spot = here[1:] if engine.level.can_stand(here[1], here[2], player.radius) else \
        engine.level.snap_to_floor(here[1], here[2], player.radius) or (player.x, player.y)
    more._move_hero(engine, player, spot, ability.color)
    engine.hero_moved = True
    engine.add_burst(*spot, ability.color, life=0.9, radius=2.0)
    engine.log.add(f"{ability.name}: visszatértél a jelzőhöz.", "magic")


# --- Zsivány -------------------------------------------------------------------
def _smoke(engine, player, pending, ability) -> None:
    old = player.x, player.y
    spot = more.blink_spot(engine, player, pending.aim, ability.reach)
    if spot is None:
        return _again(engine, player, ability, "nem látható vagy foglalt hely")
    blinded = more._within(engine, player, *old, ability.radius)
    more._move_hero(engine, player, spot, ability.color)
    engine.add_fx("smoke", *old, 1.6, ability.color, radius=ability.radius)
    for foe in blinded:
        more._afflict(engine, foe, "blind", ability.status_duration)
    engine.log.add(f"{ability.name}: {len(blinded)} ellenfél vakoskodik.", "combat")


def _verdict(engine, player, pending, ability) -> None:
    target = more.pick_target(engine, player, pending.aim, pending.target, ability.reach + 1.0)
    if target is None:
        return _again(engine, player, ability, "nincs kit elítélni")
    target.doom = doom = {"sum": 0}
    target.statuses.add(make_effect("death_mark", duration=ability.duration, potency=round(ability.power * 100)))
    engine.add_fx("mark", target.x, target.y, 1.0, ability.color, target=target)
    engine.log.add(f"{ability.name}: {target.name} sorsa {ability.duration:.0f} mp múlva teljesedik be.", "combat")

    def carry_out():
        if getattr(target, "doom", None) is not doom:
            return
        target.doom = None
        target.statuses.remove("death_mark")
        if not target.alive or target not in engine.level.entities or doom["sum"] <= 0:
            return
        engine.add_burst(target.x, target.y, ability.color, life=1.0, radius=2.0)
        more._note(engine, target, "ÍTÉLET", ability.color, 56)
        engine.apply_damage(target, doom["sum"], "necrotic", player, crit=True)
    more.later(player, ability.duration, carry_out)


def _clone(engine, player, pending, ability) -> None:
    style = player.attack_style()
    weapon = style.dice
    full = weapon.count * (weapon.sides + 1) / 2 + weapon.bonus + player.damage_bonus()
    shade = _summon(engine, player, "wraith", "crown_clone", "Árnymás", ability)
    shade.sprite, shade.color, shade.accent_color = player.sprite, ability.color, player.accent_color
    shade.scale, shade.radius, shade.speed = 1.0, player.radius, player.speed * 1.15
    shade.max_hp = shade.hp = max(20, player.max_hp // 2)
    shade.thac0 = player.thac0
    share = max(1.0, full * ability.power)      # mean damage of one of its blows
    count = max(1, int(share / 2.5))
    shade.attack = AttackStyle("Árnymás", Dice(count, 4, round(share - count * 2.5)),
                               max(0.15, style.windup), max(0.5, style.cooldown), reach=1.8,
                               color=ability.color)


# --- Kóborló -------------------------------------------------------------------
def _blades(engine, player, pending, ability) -> None:
    weapon = player.attack_style()
    style = AttackStyle(ability.name, weapon.dice, 0.0, 0.0, reach=ability.reach, ranged=True,
                        projectile_speed=ability.projectile_speed, hit_bonus=4, damage_type="physical",
                        color=ability.color)
    seen = sorted((foe for foe in more._within(engine, player, player.x, player.y, ability.reach)
                   if more._sees(engine, player, foe)), key=player.distance_to)[:ability.max_targets]
    for foe in seen:
        more._face(player, foe.x, foe.y)
        engine.fire_projectile(player, style, (foe.x, foe.y), label=ability.name,
                               ammo_key="item_throwing_knife", flat_bonus=player.damage_bonus())
    engine.log.add(f"{ability.name}: {len(seen)} célpont.", "combat")


def _nature(engine, player, pending, ability) -> None:
    player.t.nature = ability.duration
    engine.add_fx("wave", player.x, player.y, 0.8, ability.color, radius=2.2, calm=True)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp-ig szélsebes vagy.", "magic")


def _hawk(engine, player, pending, ability) -> None:
    hawk = _summon(engine, player, "bat", "crown_hawk", "Szellemsólyom", ability)
    hawk.color, hawk.speed, hawk.thac0 = ability.color, 6.0, 8
    hawk.max_hp = hawk.hp = 60
    hawk.attack = AttackStyle("Szellemsólyom", Dice(2, 6, max(0, player.stat_mod("DEX"))), 0.15, 0.9,
                              reach=1.4, color=ability.color)
    hawk.last_look = None


# --- shared --------------------------------------------------------------------
def _strike(engine, player, foe, ability, stat: str) -> None:
    engine._ability_damage(player, foe, Dice(*ability.dice), max(0, player.stat_mod(stat)), ability)


def _again(engine, player, ability, reason: str) -> None:
    """It came to nothing: the long wait is not spent."""
    engine.log.add(f"{ability.name}: {reason}.", "combat")
    player.cooldowns[ability.key] = min(1.0, player.cooldowns.get(ability.key, 0.0))


def _summon(engine, player, template: str, kind: str, name: str, ability):
    for old in more.allies(engine, kind):       # never two of them
        old.expires = engine.time
    spot = engine._mirror_spot(engine.rng.uniform(0.0, math.tau)) or (player.x, player.y)
    ally = wands.add_ally(engine, template, spot, kind, name)
    ally.expires = engine.time + ability.duration
    engine.add_fx("smoke", *spot, 0.9, ability.color, radius=1.0)
    engine.log.add(f"{name}: {ability.duration:.0f} mp-ig szolgál.", "magic")
    return ally


RESOLVERS = {
    "crown_leap": _leap, "crown_shockwave": _shockwave, "crown_endure": _endure,
    "crown_blast": _blast, "crown_wild_magic": _wild_magic, "crown_beacon": _beacon,
    "crown_smoke": _smoke, "crown_verdict": _verdict, "crown_clone": _clone,
    "crown_blades": _blades, "crown_nature": _nature, "crown_hawk": _hawk,
}


# --- where the crown lies ---------------------------------------------------------
def drop(level, x: float, y: float) -> tuple[float, float]:
    spot = ((int(x // TILE) + 0.5) * TILE, (int(y // TILE) + 0.5) * TILE)
    if not level.can_stand(*spot, 4):
        spot = level.snap_to_floor(x, y, 8) or spot
    level.drop_item(KEY, "consumable", *spot, allow_boss=True)
    return spot


def leave_for_old_heroes(level, player) -> None:
    """A save whose king fell before he had a crown: it lies before his throne."""
    if level.floor != 20 or not getattr(level, "boss_defeated", False) or player is None \
            or player.crown_power or player.item_count(KEY) > 0 \
            or any(item.key == KEY for item in level.items):
        return
    throne = getattr(level, "throne", None) or (int(level.stairs_up[0] // TILE), int(level.stairs_up[1] // TILE))
    drop(level, (throne[0] + 0.5) * TILE, (throne[1] + 1.5) * TILE)
