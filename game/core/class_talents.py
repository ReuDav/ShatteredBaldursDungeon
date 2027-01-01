"""Talents and mask paths of the Harcos, the Varázsló and the Kóborló.

:mod:`game.core.talents` owns the hooks the combat engine calls (and the
Zsivány's rules); it passes them on to the functions here.  Names and numbers
shown to the player live in :mod:`game.data.talents`, the running state of a
hero in :mod:`game.core.talent_state`.  One SPD turn is one second.
"""

from __future__ import annotations

import math
import random

from game.config import TILE
from game.core import jewels, wands
from game.core.dice_and_rules import Dice, ability_mod, roll_damage
from game.core.entities import AttackStyle, PendingAttack
from game.core.status import make_effect
from game.core.talent_state import Cast
from game.data.abilities import ABILITIES, CLASS_ABILITIES
from game.data.items import (WEAPONS, enchantment_of, is_thrown_weapon, item_category,
                             item_display_name, item_is_equipment, ranged_ammo_model,
                             split_upgrade)

STEEL = (214, 226, 240)
GOLD = (248, 214, 92)
EMBER = (250, 160, 80)
ARCANE = (190, 150, 255)
SOUL = (178, 78, 206)
BONE = (226, 214, 186)
LEAF = (126, 196, 96)
BLOOD = (226, 60, 74)

SPELL_KINDS = frozenset(("projectile", "nova", "chain", "cone", "gravity", "meteor"))
SKELETON_LIFE, SKELETON_LEASH = 60.0, 10.0
SERVANT_LIFE, SERVANT_LIMIT = 20.0, 2
REMAINS_LIMIT = 14
LIFE_TAP = 0.40                 # Életszívás: 2 HP for every 5 damage
STILL_ENOUGH = 1.0
CROSSBOWS = ("crossbow", "light_crossbow", "heavy_crossbow")
SHOOTERS = ("shortbow", "bow", "longbow", "composite_longbow", "sling", *CROSSBOWS)
TIPPED_DARTS = ("tipped_dart", "incendiary_dart", "curare_dart")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _pct(player, share: float) -> int:
    return max(1, int(round(player.max_hp * share)))


def _tile(entity) -> tuple[int, int]:
    return int(entity.x // TILE), int(entity.y // TILE)


def _foes(engine, player):
    return [foe for foe in engine.all_entities()
            if foe.team != player.team and not getattr(foe, "dormant", False)]


def _sees(engine, player, target) -> bool:
    return engine.level.has_los((player.x, player.y), (target.x, target.y))


def _within(engine, player, x, y, tiles):
    """Enemies of the hero whose body reaches into the circle."""
    return [foe for foe in _foes(engine, player)
            if math.hypot(foe.x - x, foe.y - y) <= tiles * TILE + foe.radius]


def _afflict(engine, target, key: str, seconds: float) -> None:
    """A talent's effect always lands; only bosses may resist it."""
    if not target.alive or getattr(target, "inanimate", False):
        return
    if key in ("poison", "bleed") and "undead" in getattr(target, "traits", ()):
        return
    if key in target.statuses.immune:
        return
    engine._scroll_status(target, key, seconds)


def _note(engine, entity, text: str, color, rise: int = 40) -> None:
    engine.add_floating(entity.x, entity.y - rise, text, color)


def _shield(engine, player, amount: float, name: str) -> None:
    amount = int(round(amount))
    player.grant_barrier(amount)
    _note(engine, player, f"PAJZSPONT {amount}", (150, 206, 240), 46)
    engine.log.add(f"{name}: {amount} pajzspont.", "magic")


def _face(player, x: float, y: float) -> tuple[float, float]:
    dx, dy = x - player.x, y - player.y
    length = math.hypot(dx, dy)
    if length < 1.0:
        dx, dy = player.facing
        length = math.hypot(dx, dy) or 1.0
    player.facing = (dx / length, dy / length)
    return player.facing


def _aim(player, pending) -> tuple[float, float]:
    if pending.target is not None and pending.target.alive:
        return pending.target.x, pending.target.y
    return pending.aim or (player.x + player.facing[0] * 2 * TILE,
                           player.y + player.facing[1] * 2 * TILE)


def _aim_within(player, aim, tiles: float) -> tuple[float, float]:
    dx, dy = aim[0] - player.x, aim[1] - player.y
    length = math.hypot(dx, dy)
    if length <= tiles * TILE:
        return aim
    return (player.x + dx / length * tiles * TILE, player.y + dy / length * tiles * TILE)


def pick_target(engine, player, aim, target, tiles: float):
    """The enemy that is meant: the clicked one, or the nearest to the aim."""
    if target is None or not target.alive or target.team == player.team:
        aim = aim or (player.x, player.y)
        near = [foe for foe in _within(engine, player, *aim, 2.0)
                if _sees(engine, player, foe)]
        target = min(near, key=lambda foe: math.hypot(foe.x - aim[0], foe.y - aim[1]),
                     default=None)
    if target is None or player.distance_tiles(target) > tiles + target.radius / TILE \
            or not _sees(engine, player, target):
        return None
    return target


def nearest_seen(engine, player, tiles: float):
    seen = [foe for foe in _within(engine, player, player.x, player.y, tiles)
            if _sees(engine, player, foe)]
    return min(seen, key=player.distance_to, default=None)


def beside(engine, player, target):
    """A free place next to ``target``, on the hero's side if possible."""
    base = math.atan2(player.y - target.y, player.x - target.x)
    gap = max(target.radius + player.radius + 2, 0.9 * TILE)
    for step in (0, 1, -1, 2, -2, 3, -3, 4):
        angle = base + step * math.pi / 4
        spot = (target.x + math.cos(angle) * gap, target.y + math.sin(angle) * gap)
        if engine.level.can_stand(*spot, player.radius):
            return spot
    return None


def _move_hero(engine, player, spot, color, kind: str = "step") -> None:
    engine.add_fx(kind, player.x, player.y, 0.60, color, tx=spot[0], ty=spot[1])
    player.x, player.y = spot
    player.z = 0.0
    engine.level.update_fov(*spot, force=True)


def in_grass(level, entity) -> bool:
    """On living, or freshly trodden, tall grass."""
    tile = _tile(entity)
    return tile in level.vegetation_blocks or any(
        (veg.tx, veg.ty) == tile and not veg.charred for veg in level.vegetation)


def is_shooter(key: str | None) -> bool:
    """A bow, a crossbow or the sling."""
    return split_upgrade(key or "")[0] in SHOOTERS


def later(player, seconds: float, action) -> None:
    player.t.tasks.append([seconds, action])


def shot_style(player) -> tuple[AttackStyle, str, str | None]:
    """The weapon a talent shoots with, the missile that is seen, its key.

    The one in hand if it shoots, else the best carried bow, crossbow or
    sling; a hero without any hurls a blade with his weapon's damage.
    """
    style, key = player.attack_style(), player.weapon_key
    if not is_shooter(key):
        ready = [other for other in player.weapons if player.item_count(other) > 0
                 and is_shooter(other)]
        if ready:
            key = max(ready, key=lambda other: _average(player.upgraded_dice(other)))
            held, player.weapon_key = player.weapon_key, key
            try:
                style = player.attack_style()
            finally:
                player.weapon_key = held
        else:
            key = None
    return AttackStyle(style.name, style.dice, 0.0, 0.0, reach=12.0, ranged=True,
                       projectile_speed=style.projectile_speed or 640.0,
                       damage_type=style.damage_type, color=style.color), \
        ((ranged_ammo_model(key) or "item_dart") if key else "item_throwing_knife"), key


def _average(dice) -> float:
    return dice.count * (dice.sides + 1) / 2 + dice.bonus


def _shoot(engine, player, aim, power: float, label: str, turn: float = 0.0):
    """One missile of ``power`` times the weapon's damage; returns it."""
    style, ammo, _key = shot_style(player)
    ux, uy = _face(player, *aim)
    c, s = math.cos(turn), math.sin(turn)
    spot = (player.x + (ux * c - uy * s) * 5 * TILE, player.y + (ux * s + uy * c) * 5 * TILE)
    if not engine.fire_projectile(player, style, spot, label=label, ammo_key=ammo):
        return None
    missile = engine.projectiles[-1]
    missile.power *= power
    return missile


# ---------------------------------------------------------------------------
# Questions other modules ask
# ---------------------------------------------------------------------------
def mark_bonus(target) -> int:
    """Extra damage of the Vadászjel on this creature."""
    mark = target.statuses.get("marked")
    return 0 if mark is None else int(mark.potency or 4)


def prey_factor(player, target) -> float:
    """Ragadozó: a badly wounded creature takes more from the hero."""
    rank = player.talent("predator")
    if rank and target.hp < 0.35 * target.max_hp:
        return 1.05 + 0.10 * rank
    return 1.0


def stance_rank(player) -> int:
    """Áramló állás counts with a melee weapon and no shield."""
    if player.active_shield_key or player.weapon.ranged:
        return 0
    return player.talent("flowing_stance")


def armour_bonus(player) -> int:
    """How much talents improve (lower) the armour class."""
    still = player.talent("hold_fast") if player.t.still >= STILL_ENOUGH else 0
    return still + stance_rank(player)


def decay_rate(player) -> float:
    """Szilárd állás slows the combo's and the shield points' decay."""
    if player.t.still < STILL_ENOUGH:
        return 1.0
    return (1.0, 0.5, 0.25, 0.0)[player.talent("hold_fast")]


def strength(player) -> int:
    raw = int(player.stats.get("STR", 10))
    return max(3, raw * (100 + (0, 8, 13, 18)[player.talent("strongman")]) // 100 + jewels.power(player, "might"))


def sight(player) -> int:
    return int(10 * (1.0 + 0.25 * player.talent("farsight")))


def durability_factor(player, key: str) -> float:
    base = split_upgrade(key)[0]
    factor = (1.0, 1.5, 1.75)[player.talent("durable_projectiles")]
    if base in TIPPED_DARTS:
        factor *= 1 + player.talent("durable_tips")
    return factor * jewels.durability(player)


def gear_id_rate(player, key: str) -> float:
    """How fast one worn piece gives up its secrets."""
    rank = player.talent("veterans_intuition")
    base = split_upgrade(key)[0]
    if base in WEAPONS:
        rate = (1.0, 1.75, 2.5)[rank]
        if player.talent("survivalists_intuition") and WEAPONS[base].ranged:
            rate = max(rate, 3.0)
        return rate
    return 2.5 if rank else 1.0


def sniper_allows(key: str | None) -> bool:
    """Mesterlövész: bows, crossbows, the sling and one-handed blades only."""
    from game.data.items import weapon_is_two_handed
    base = split_upgrade(key or "")[0]
    if base not in WEAPONS or is_shooter(base):
        return True
    return not (WEAPONS[base].ranged or is_thrown_weapon(base)
                or weapon_is_two_handed(base) or base in ("wand", "quarterstaff"))


def item_added(player, key: str) -> None:
    """Scrolls and armour the hero may know the moment he picks them up."""
    from game.data.items import ARMORS, SCROLL_KEYS, SHIELDS
    base = split_upgrade(key)[0]
    if base in SCROLL_KEYS and base not in player.identified_scrolls:
        chance = (0.0, 0.33, 0.66)[player.talent("scholars_intuition")]
        if chance and random.random() < chance and player.identify_scroll(base):
            player.recognised.append(base)
    elif (base in ARMORS or base in SHIELDS) and player.talent("veterans_intuition") >= 2 \
            and not player.gear_fully_identified(key):
        player.identify_gear(key)


def chips(player) -> list[tuple[str, tuple[int, int, int]]]:
    """Running talent states for the row of status chips."""
    t, out = player.t, []
    for left, name, color in ((t.anger, "Dühös válasz", EMBER), (t.iron, "Vasgyomor", STEEL),
                              (t.wall, "Pajzsfal", STEEL), (t.arena, "Aréna királya", GOLD),
                              (t.wrath, "Erdő haragja", LEAF)):
        if left > 0.0:
            out.append((f"{name} {left:.0f}s", color))
    for count, name, color in ((t.pact, "Vérpaktum", BLOOD),
                               (t.inscribed, "Beírt hatalom", ARCANE),
                               (t.meal_spells, "Erőt adó étkezés", EMBER),
                               (int(t.bark), "Kéregbőr", (170, 132, 84))):
        if count > 0:
            out.append((f"{name} {count}", color))
    if t.special:
        out.append(("Különleges lövés!", (236, 92, 76)))
    return out


# ---------------------------------------------------------------------------
# Melee
# ---------------------------------------------------------------------------
def before_melee(engine, player, target, strike) -> None:
    t = player.t
    if t.anger > 0.0:
        strike.flat += (0, 3, 5)[player.talent("provoked_anger")]
    if t.lingering:
        rank = player.talent("lingering_magic")
        strike.flat += 2 if rank == 2 else (engine.rng.randint(1, 2) if rank else 0)
    if getattr(target, "followup", False):
        strike.flat += (0, 2, 3)[player.talent("followup_strike")]
    rank = player.talent("first_strike")
    if rank and not getattr(target, "first_struck", False):
        strike.mult += 0.25 * rank
        strike.crit = rank >= 3
        _note(engine, target, "ELSŐ CSAPÁS", STEEL, 50)
    strike.mult *= prey_factor(player, target)


def after_melee(engine, player, target, dealt: int) -> None:
    t = player.t
    t.anger, t.lingering = 0.0, False
    target.followup, target.first_struck = False, True
    rank = player.talent("armor_break")
    if rank and target.alive:
        old = target.statuses.get("armor_break")
        stacks = min(1 + rank, (old.ac_mod if old is not None else 0) + 1)
        target.statuses.add(make_effect("armor_break", stacks=stacks))
    if player.hero_class == "mesterlovesz" and player.talent("shared_enchantment"):
        bow = shared_bow(player)
        if bow and engine.rng.random() < (0.0, 0.33, 0.67, 1.0)[
                player.talent("shared_enchantment")]:
            engine._proc_enchantment(player, target, dealt, bow)
    if target.alive:
        return
    if engine.rng.random() < (0.0, 0.67, 1.0)[player.talent("lethal_momentum")]:
        player.attack_cooldown = 0.0
        _note(engine, player, "LENDÜLET", GOLD)
    stretch_combo(player)


def shared_bow(player) -> str | None:
    """The carried bow whose enchantment the blade may borrow."""
    if is_shooter(player.weapon_key):
        return None                     # the bow itself is in hand
    return next((key for key in player.weapons if player.item_count(key) > 0
                 and is_shooter(key) and enchantment_of(key) is not None), None)


def stretch_combo(player) -> None:
    rank = player.talent("bleeding_momentum")
    if rank and player.is_gladiator and player.combo_stacks > 0:
        player.combo_timer = max(player.combo_timer, 7.5 + 7.5 * rank)


def shield_blocked(engine, player) -> None:
    _provoke_anger(engine, player)


def barrier_broken(engine, player) -> None:
    _provoke_anger(engine, player)


def _provoke_anger(engine, player) -> None:
    if player.talent("provoked_anger"):
        player.t.anger = 6.0
        _note(engine, player, "DÜHÖS VÁLASZ", EMBER, 50)


# ---------------------------------------------------------------------------
# Damage
# ---------------------------------------------------------------------------
def damage_taken(player, source) -> float:
    """Share of a wound that reaches the hero."""
    t, share = player.t, 1.0 - 0.05 * player.talent("arcane_body")
    if t.iron > 0.0:
        share *= (1.0, 0.25, 0.0)[player.talent("iron_stomach")]
    if t.wall > 0.0 and source is not None and source is not player:
        dx, dy = source.x - player.x, source.y - player.y
        if dx * player.facing[0] + dy * player.facing[1] >= 0.0:
            share *= 1.0 - t.wall_cut
    return share


def absorb_with_bark(engine, player, amount: int) -> int:
    bark = int(player.t.bark)
    if bark <= 0 or amount <= 0:
        return amount
    return max(0, amount - engine.rng.randint(0, bark))


def last_stand(engine, player, amount: int) -> int:
    """Utolsó bástya: the deadly blow leaves one hit point."""
    rank = player.talent("last_bastion")
    if not rank or amount < player.hp or player.talent_timers.get("last_bastion", 0.0) > 0.0:
        return amount
    player.talent_timers["last_bastion"] = (240.0, 200.0, 160.0)[rank - 1]
    engine.add_burst(player.x, player.y, GOLD, life=1.2, radius=2.4)
    _note(engine, player, "UTOLSÓ BÁSTYA", GOLD, 58)
    later(player, 0.0, lambda: _shield(engine, player, _pct(player, 0.05 + 0.10 * rank),
                                       "Utolsó bástya"))
    return player.hp - 1


def hero_hurt(engine, player) -> None:
    pending = player.pending
    if pending is not None and pending.ability == "headshot":
        player.pending = None
        player.cooldowns["headshot"] = player.cooldowns.get("headshot", 0.0) * 0.5
        _note(engine, player, "MEGSZAKÍTVA", (230, 200, 120))
        engine.log.add("Fejlövés: a sebzés megszakította a célzást.", "combat")


def dealt_damage(engine, player, target, dealt: int, damage_type: str, source) -> None:
    """Warlock: what a marked creature loses, its hunter gains."""
    if player.hero_class != "warlock" or dealt <= 0 or not target.statuses.has("soul_mark"):
        return
    siphon = (0.0, 0.13, 0.27, 0.40)[player.talent("soul_siphon")]
    direct = source is player and damage_type == "physical"
    player.t.siphon += dealt * LIFE_TAP * (1.0 if direct else siphon)
    whole = int(player.t.siphon + 1e-6)
    if whole:
        player.t.siphon -= whole
        healed = player.heal(whole)
        if healed:
            _note(engine, player, f"+{healed}", (210, 96, 150), 34)
    if direct:
        rank = player.talent("soul_eater")
        if rank:
            player.hunger = max(0.0, player.hunger - dealt * (0.0, 0.33, 0.67, 1.0)[rank])


def can_be_marked(target) -> bool:
    return not (getattr(target, "inanimate", False) or getattr(target, "is_crystal", False)
                or {"undead", "construct"} & set(getattr(target, "traits", ())))


# ---------------------------------------------------------------------------
# Spells
# ---------------------------------------------------------------------------
def spell_begins(player, ability) -> None:
    """Gather every bonus of the coming spell; they add up, never multiply."""
    t = player.t
    t.casting = ability.key
    if ability.scale != "INT" or ability.kind not in SPELL_KINDS:
        return
    if t.echo is not None:
        t.cast, t.echo = t.echo, None
        return
    cast = Cast()
    if t.meal_spells > 0:
        t.meal_spells -= 1
        cast.flat += 1 + player.talent("empowering_meal")
    if t.inscribed > 0:
        t.inscribed -= 1
        cast.mult += 0.25
    if t.pact > 0:
        t.pact -= 1
        cast.mult += t.pact_bonus
    if player.hp < 0.30 * player.max_hp:
        cast.mult += 0.15 * player.talent("desperate_power")
    t.cast = cast


def spell_ends(engine, player, pending, ability, echoed: bool) -> None:
    t = player.t
    cast, t.cast, t.casting = t.cast, None, ""
    if ability.scale == "INT" and player.talent("lingering_magic"):
        t.lingering = True
    if cast is None or echoed:
        return
    if engine.rng.random() >= (0.0, 0.15, 0.25, 0.35)[player.talent("spell_echo")]:
        return

    def again() -> None:
        if player.alive:
            t.echo = Cast(cast.flat, cast.mult * 0.5)
            _note(engine, player, "VISSZHANG", ARCANE, 50)
            engine._resolve_ability(player, pending, ability)
    later(player, 0.25, again)


def spell_damage(player, amount: int) -> int:
    cast = player.t.cast
    if cast is None:
        return amount
    return max(0, int(round((amount + cast.flat) * cast.mult)))


def spell_hit(engine, player, target) -> None:
    rank = player.talent("arcane_vision")
    if rank:
        target.seen_until = engine.time + 5.0 + 5.0 * rank
    if player.hero_class == "warlock" and target.alive and can_be_marked(target):
        steps = player.level // 5
        if engine.rng.random() < 1.07 - 0.92 ** (steps + 1):
            _soul_mark(engine, player, target)


def _soul_mark(engine, player, target) -> None:
    if can_be_marked(target):
        target.statuses.add(make_effect("soul_mark", duration=10.0 + player.level // 5))
        _note(engine, target, "LÉLEKJEL", SOUL, 46)


# ---------------------------------------------------------------------------
# Missiles
# ---------------------------------------------------------------------------
def tune_projectile(player, missile) -> None:
    t = player.t
    missile.ability = t.casting
    if t.cast is not None:
        missile.spell = True
        missile.flat_bonus += t.cast.flat
        missile.power *= t.cast.mult
        return
    if missile.model_key:
        return
    if is_shooter(player.weapon_key):
        missile.power *= 1.0 + 0.08 * player.talent("strong_string")
    rank = player.talent("steady_breath")
    if rank and t.still >= STILL_ENOUGH:
        missile.power *= 1.0 + 0.10 * rank
        missile.radius += 2 * rank          # missiles hit what they touch
    rank = player.talent("piercing_shot")
    if rank:
        t.shots += 1
        if t.shots >= 6 - rank:
            t.shots = 0
            missile.pierce = rank


def ignores_armour(player, missile) -> bool:
    return player.hero_class == "mesterlovesz" and not missile.spell \
        and not missile.model_key


def special_hit(engine, missile, target) -> bool:
    """Missiles that carry something else than damage."""
    if missile.payload is None:
        return False
    _afflict(engine, target, "blind", missile.payload["blind"])
    if target.pending is not None:
        engine._interrupt(target, "rögtönzött dobás")
    engine.add_fx("hit", target.x, target.y, 0.20, missile.color, crit=False)
    engine._provoke(target, missile.source)
    return True


def missile_gone(engine, missile) -> None:
    """A thrown everyday thing comes to rest where it flew."""
    key = (missile.payload or {}).get("item")
    if key:
        spot = engine.level.snap_to_floor(missile.x, missile.y, 8) or \
            (engine.player.x, engine.player.y)
        engine.level.drop_item(key, item_category(key), *spot, dropped=True)
        missile.payload = None


def projectile_hit(engine, player, missile, target) -> None:
    if missile.spell:
        spell_hit(engine, player, target)
        return
    target.followup = True
    if player.talent("survivalists_intuition") >= 2:
        key = missile.model_key or player.weapon_key
        if item_is_equipment(key or "") and not player.gear_fully_identified(key):
            player.identify_gear(key)
    if not target.alive:
        return
    if player.hero_class == "mesterlovesz" and missile.ability == "aimed_shot":
        target.statuses.add(make_effect("sniper_mark"))
        _note(engine, target, "CÉLPONT", (236, 92, 76), 46)
    if player.t.wrath > 0.0 and in_grass(engine.level, player) \
            and engine.rng.random() < player.t.wrath_chance:
        _afflict(engine, target, "root", 1.0)
        _afflict(engine, target, "poison", 8.0)


# ---------------------------------------------------------------------------
# Meals, scrolls, potions, grass, deaths
# ---------------------------------------------------------------------------
def meal_eaten(engine, player) -> None:
    t = player.t
    rank = player.talent("hearty_meal")
    if rank and player.hp * 3 <= player.max_hp:
        healed = player.heal(2 + 2 * rank)
        engine.spawn_heal_effect(player, healed)
        engine.log.add(f"Kiadós étkezés: +{healed} HP.", "heal")
    if player.talent("iron_stomach"):
        t.iron = 2.0
    if player.talent("empowering_meal"):
        t.meal_spells = 3
    rank = player.talent("energizing_meal")
    if rank:
        player.cooldown_rush = max(player.cooldown_rush, 2.0 + 3.0 * rank)
        engine.log.add(f"Feltöltő étkezés: {player.cooldown_rush:.0f} mp-ig gyorsabb "
                       "várakozás.", "magic")
    rank = player.talent("invigorating_meal")
    if rank:
        player.statuses.add(make_effect("haste", duration=1.0 + 2.0 * rank))


def scroll_read(player, key: str) -> None:
    rank = player.talent("inscribed_power")
    if rank:
        player.t.inscribed = max(player.t.inscribed,
                                 (1 + rank) * (2 if key == "upgrade_scroll" else 1))


def potion_drunk(engine, player, key: str) -> None:
    rank = player.talent("liquid_willpower")
    if rank:
        share = (0.065, 0.10)[rank - 1] * (2 if key in ("strength_potion", "might",
                                                        "experience") else 1)
        _shield(engine, player, _pct(player, share), "Folyékony akaraterő")


def grass_trampled(engine, player, tx: int, ty: int) -> None:
    rank = player.talent("natures_aid")
    if rank:
        player.statuses.add(make_effect("bark", duration=1.0 + 2.0 * rank, ac_bonus=rank))
    if player.ration_stock > 0 and player.talent("natures_bounty") \
            and engine.rng.random() < 0.12:
        player.ration_stock -= 1
        engine.level.drop_item("fruit", "consumable", (tx + 0.5) * TILE, (ty + 0.5) * TILE)
        engine.log.add("Természet kincse: erdei gyümölcs a fűben.", "loot")


def dew_at_full_health(player, amount: int) -> int:
    """Harmatpajzs: shield points a dewdrop gives an unhurt Vadőr."""
    rank = player.talent("shielding_dew")
    if not rank or player.hp < player.max_hp:
        return 0
    before = int(player.barrier)
    after = min(_pct(player, 0.20 * rank), before + max(1, int(amount)))
    if after > before:
        player.grant_barrier(after)
    return max(0, after - before)


def enemy_died(engine, player, target, source) -> None:
    rank = player.talent("born_hunter")
    if rank and target.statuses.has("marked") and "hunters_mark" in player.cooldowns:
        player.cooldowns["hunters_mark"] *= (0.7, 0.4, 0.0)[rank - 1]
    stretch_combo(player)
    if player.hero_class == "warlock" and target.statuses.has("soul_mark"):
        if engine.rng.random() < 0.10 * player.talent("soul_eater"):
            engine.log.add("Lélekfaló: az áldozat lelke jóllakat.", "magic")
            meal_eaten(engine, player)
    if player.hero_class != "nekromanta":
        return
    remains = engine.level.remains
    remains.append((target.x, target.y))
    del remains[:-REMAINS_LIMIT]
    rank = player.talent("soul_servants")
    mine = source is player or getattr(source, "ally_kind", "") == "skeleton"
    if rank and mine and not getattr(target, "is_boss", False) \
            and engine.rng.random() < (0.13, 0.27, 0.40)[rank - 1] \
            and len(allies(engine, "servant")) < SERVANT_LIMIT:
        spot = engine.level.snap_to_floor(target.x, target.y, 11) or (player.x, player.y)
        ghost = wands.add_ally(engine, "wraith", spot, "servant", "Lélekszolga")
        ghost.expires = engine.time + SERVANT_LIFE
        engine.add_burst(*spot, ARCANE, life=0.8, radius=1.5)
        engine.log.add("Lélekszolga kel fel a holttestből.", "magic")


# ---------------------------------------------------------------------------
# Every frame
# ---------------------------------------------------------------------------
def update(engine, player, dt: float) -> None:
    t, level = player.t, engine.level
    t.still = 0.0 if player.moving else t.still + dt
    for name in ("anger", "iron", "wall", "arena", "wrath"):
        setattr(t, name, max(0.0, getattr(t, name) - dt))
    due = []
    for task in list(t.tasks):
        task[0] -= dt
        if task[0] <= 0.0:
            t.tasks.remove(task)
            due.append(task[1])
    for action in due:
        action()
    for key in player.recognised:
        engine.log.add(f"Tudós ösztöne: ez {item_display_name(key, player)}.", "magic")
        _note(engine, player, "FELISMERVE", (236, 224, 150))
    player.recognised.clear()
    _tick_hexes(engine, player, dt)
    _tick_grass(player, level, dt)
    _tick_sight(engine, player, level, dt)
    if player.talent("backup_barrier"):
        _backup_barrier(engine, player)
    if player.hero_class == "nekromanta":
        _lead_skeletons(engine, player)
    if player.hero_class == "mesterlovesz":
        t.special = marked_target(engine, player) is not None
    t.hunt = _hunting_speed(engine, player)
    from game.core import crown_powers
    crown_powers.update(engine, player, dt)


def _tick_hexes(engine, player, dt: float) -> None:
    for hexed in list(player.t.hexes):
        target, dice = hexed["target"], hexed["dice"]
        if not target.alive or target not in engine.level.entities:
            player.t.hexes.remove(hexed)
            continue
        hexed["next"] -= dt
        if hexed["next"] <= 1e-6:
            hexed["next"] += 2.0
            hexed["left"] -= 1
            if hexed["left"] <= 0:
                player.t.hexes.remove(hexed)
            amount = engine.roller.roll_dice(Dice(*dice)).total
            engine.apply_damage(target, amount, "necrotic", player, show=False)
            _note(engine, target, f"-{amount}", SOUL, 30)


def _tick_grass(player, level, dt: float) -> None:
    t, rank = player.t, player.talent("barkskin")
    if not rank:
        return
    tile = _tile(player)
    if tile != t.grass_tile:
        t.grass_tile = tile
        if in_grass(level, player):
            t.bark = max(t.bark, 1.0, player.level * 0.10 * rank)
            return
    t.bark = max(0.0, t.bark - dt)


def _tick_sight(engine, player, level, dt: float) -> None:
    t = player.t
    reach, clear = sight(player), player.hero_class == "vador"
    changed = level.hero_sight != reach or level.grass_sight != clear
    level.hero_sight, level.grass_sight = reach, clear
    level.furrows = player.hero_class in ("koborlo", "mesterlovesz", "vador")
    if t.scry > 0.0:
        t.scry -= dt
        if t.scry <= 0.0:
            level.scry_tiles = frozenset()
            changed = True
    if changed:
        level.update_fov(player.x, player.y, force=True)
    senses = (0.0, 2.0, 3.0)[player.talent("heightened_senses")]
    if senses or player.talent("arcane_vision"):
        t.sensed = tuple(foe for foe in _foes(engine, player)
                         if getattr(foe, "seen_until", -1.0) > engine.time
                         or player.distance_tiles(foe) <= senses)


def _backup_barrier(engine, player) -> None:
    if player.talent_timers.get("backup_barrier", 0.0) > 0.0 or \
            any(player.cooldowns.get(key, 0.0) <= 0.0
                for key in CLASS_ABILITIES[player.hero_class]):
        return
    player.talent_timers["backup_barrier"] = 15.0
    rank = player.talent("backup_barrier")
    _shield(engine, player, 3 + player.level // 3 if rank == 1 else 5 + player.level // 2,
            "Tartalék pajzs")


def _hunting_speed(engine, player) -> float:
    rank = player.talent("predator")
    if not rank or not player.moving:
        return 0.0
    fx, fy = player.facing
    for foe in _foes(engine, player):
        if foe.hp < 0.35 * foe.max_hp:
            gap = player.distance_to(foe)
            if gap < 10 * TILE and ((foe.x - player.x) * fx + (foe.y - player.y) * fy) \
                    > 0.5 * gap and _sees(engine, player, foe):
                return 0.05 + 0.05 * rank
    return 0.0


# ---------------------------------------------------------------------------
# Nekromanta: the army
# ---------------------------------------------------------------------------
def allies(engine, kind: str) -> list:
    return [ally for ally in engine.level.allies if ally.alive and ally.ally_kind == kind]


def army_limit(player) -> int:
    return (2, 3, 3, 4)[player.talent("bone_army")]


def raise_skeleton(engine, player, spot):
    bones = wands.add_ally(engine, "bone_skeleton", spot, "skeleton", "Csontváz")
    bones.max_hp = 24 + 3 * player.level
    if player.talent("bone_army") >= 2:
        bones.max_hp = int(bones.max_hp * 1.2)
    bones.hp = bones.max_hp
    bones.ac = 8 - player.level // 6
    bones.thac0 = player.thac0
    style = bones.attack
    bones.attack = AttackStyle(style.name, Dice(1, 6, player.level // 8), style.windup, 1.6,
                               reach=style.reach, damage_type=style.damage_type,
                               color=style.color)
    bones.expires = engine.time + SKELETON_LIFE
    return bones


def _lead_skeletons(engine, player) -> None:
    for bones in allies(engine, "skeleton"):
        if player.distance_tiles(bones) > SKELETON_LEASH:
            _call_home(engine, bones)


def _call_home(engine, bones) -> None:
    spot = engine._mirror_spot(engine.rng.uniform(0.0, math.tau))
    if spot is not None:
        bones.x, bones.y = spot
        bones.pending = bones.ai_path = None
        engine.add_burst(*spot, ABILITIES["dark_bond"].color, life=0.6, radius=1.2)


def leave_floor(engine) -> list:
    """Hű szolgák: the skeletons that take the stairs with their master."""
    if engine is None or engine.player.hero_class != "nekromanta":
        return []
    party = [(bones, bones.expires - engine.time) for bones in allies(engine, "skeleton")]
    for bones, _left in party:
        engine.level.allies.remove(bones)
        engine.level.entities.remove(bones)
    return party


def arrive(engine, party) -> None:
    for bones, left in party:
        bones.expires = engine.time + left
        bones.pending = bones.ai_path = None
        engine.level.entities.append(bones)
        engine.level.allies.append(bones)
        spot = engine._mirror_spot(engine.rng.uniform(0.0, math.tau))
        bones.x, bones.y = spot or (engine.player.x, engine.player.y)


# ---------------------------------------------------------------------------
# Mesterlövész: spending the mark
# ---------------------------------------------------------------------------
def marked_target(engine, player):
    marked = [foe for foe in _foes(engine, player) if foe.statuses.has("sniper_mark")
              and _sees(engine, player, foe)]
    return min(marked, key=player.distance_to, default=None)


def special_shot(engine, player) -> bool:
    """The second press of Célzott lövés, while the mark burns."""
    if player.hero_class != "mesterlovesz" or player.pending is not None:
        return False
    target = marked_target(engine, player)
    if target is None:
        return False
    target.statuses.remove("sniper_mark")
    player.t.special = False
    _face(player, target.x, target.y)
    weapon, _ammo, key = shot_style(player)
    bow = split_upgrade(key or "")[0]
    if bow in CROSSBOWS:
        style = AttackStyle("Különleges lövés", weapon.dice, 2.0, 0.0, reach=16.0,
                            ranged=True, color=(236, 92, 76))
        player.pending = PendingAttack(style=style, timer=2.0, duration=2.0, target=target,
                                       aim=(target.x, target.y), kind="snipe")
        engine.log.add("Különleges lövés: 2 mp célzás.", "combat")
        return True
    shots, power = (3, 0.5) if bow == "sling" else (1, 2.0 / 3.0)
    for index in range(shots):
        later(player, 0.12 * index,
              lambda: target.alive and _shoot(engine, player, (target.x, target.y), power,
                                              "Különleges lövés"))
    return True


def resolve_snipe(engine, player, pending) -> None:
    target = pending.target
    if target is None or not target.alive or not _sees(engine, player, target):
        engine.log.add("Különleges lövés: a célpont eltűnt.", "combat")
        return
    gap = player.distance_tiles(target)
    _sure_shot(engine, player, target, min(3.0, 1.2 * 1.125 ** max(0.0, gap - 1.0)),
               "Különleges lövés")


def _sure_shot(engine, player, target, power: float, label: str) -> None:
    """A shot that cannot miss: the damage lands with the flash."""
    style, ammo, _key = shot_style(player)
    _face(player, target.x, target.y)
    missile = engine.make_missile(player, style, label, ammo)
    tune_projectile(player, missile)
    missile.x, missile.y = target.x, target.y
    missile.power *= power
    engine.add_fx("beam", player.x, player.y, 0.28, (255, 226, 190), tx=target.x,
                  ty=target.y, width=0.5)
    engine._player_weapon_sfx("attack", volume=0.95)
    engine._hit_with_projectile(missile, target)


# ---------------------------------------------------------------------------
# Active talents: may it start?
# ---------------------------------------------------------------------------
def refusal(engine, player, ability, aim, target) -> str:
    """Why the ability cannot start now ("" when it can)."""
    kind = ability.kind
    if kind in ("charge", "improvise", "headshot", "hex"):
        found = pick_target(engine, player, aim, target, ability.reach)
        if found is None:
            return f"nincs látható ellenfél {ability.reach:.0f} csempén belül."
        if kind == "charge" and charge_spot(engine, player, found) is None:
            return "nincs szabad út a célpontig."
    elif kind == "leap" and leap_spot(engine, player, aim, ability.reach) is None:
        return "nincs hová leugrani."
    elif kind == "blink" and blink_spot(engine, player, aim, ability.reach) is None:
        return "nem látható vagy foglalt hely."
    elif kind == "hop" and nearest_seen(engine, player, 12.0) is None:
        return "nincs látható ellenfél."
    elif kind == "raise" and len(allies(engine, "skeleton")) >= army_limit(player):
        return f"már {army_limit(player)} csontváz szolgál."
    elif kind == "raise" and not _remains_near(engine, player, ability.reach) \
            and player.hp <= 1:
        return "nincs maradvány, és életerőd sem hozzá."
    elif kind in ("bond", "boneblast") and not allies(engine, "skeleton"):
        return "nincs csontvázad."
    elif kind == "pact" and player.hp <= 1:
        return "nincs miből fizetned."
    return ""


def charge_spot(engine, player, target):
    """Where a straight run at the target ends; None if something blocks it."""
    dx, dy = target.x - player.x, target.y - player.y
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    run = max(0.0, length - target.radius - player.radius - 4)
    travelled = 0.0
    while travelled < run:
        travelled = min(run, travelled + 6.0)
        if not engine.level.can_stand(player.x + ux * travelled, player.y + uy * travelled,
                                      player.radius):
            return None
    return player.x + ux * run, player.y + uy * run


def leap_spot(engine, player, aim, reach: float):
    """The landing place nearest to the aim; walls stop the flight."""
    aim = _aim_within(player, aim or (player.x, player.y), reach)
    dx, dy = aim[0] - player.x, aim[1] - player.y
    length = math.hypot(dx, dy)
    if length < 0.8 * TILE:
        return None
    ux, uy = dx / length, dy / length
    _x, _y, clear = engine.level.raycast(player.x, player.y, math.atan2(uy, ux), length)
    travel = min(length, clear - player.radius - 2)
    while travel >= 0.8 * TILE:
        spot = (player.x + ux * travel, player.y + uy * travel)
        if engine.level.can_stand(*spot, player.radius):
            return spot
        travel -= 8.0
    return None


def blink_spot(engine, player, aim, reach: float):
    level = engine.level
    aim = _aim_within(player, aim or (player.x, player.y), reach)
    spot = aim if level.can_stand(*aim, player.radius) else \
        level.snap_to_floor(*aim, player.radius, max_ring=1)
    if spot is None or not level.is_visible_px(*spot) \
            or not level.has_los((player.x, player.y), spot) \
            or math.hypot(spot[0] - player.x, spot[1] - player.y) < 0.6 * TILE:
        return None
    return spot


def _remains_near(engine, player, tiles: float):
    """``(gap, place, corpse or None)`` of the nearest thing with bones."""
    level = engine.level
    found = [(math.hypot(x - player.x, y - player.y), (x, y), None)
             for x, y in level.remains]
    found += [(math.hypot(body.x - player.x, body.y - player.y), (body.x, body.y), body)
              for body in level.corpses]
    found = [entry for entry in found if entry[0] <= tiles * TILE]
    return min(found, key=lambda entry: entry[0], default=None)


# ---------------------------------------------------------------------------
# Active talents: Harcos
# ---------------------------------------------------------------------------
def _charge(engine, player, pending, ability) -> None:
    target = pick_target(engine, player, pending.aim, pending.target, ability.reach + 1.0)
    spot = charge_spot(engine, player, target) if target is not None else None
    if spot is None:
        engine.log.add(f"{ability.name}: a célpont elugrott.", "combat")
        return
    _face(player, target.x, target.y)
    _move_hero(engine, player, spot, ability.color)
    engine._melee_attack(player, target, player.attack_style(), label=ability.name,
                         power=ability.power)
    _afflict(engine, target, "stun", ability.status_duration)


def improvised_item(player) -> str | None:
    """The cheapest thing in the bag that is safe to throw."""
    from game.data.items import CONSUMABLES, item_base_price
    worn = {player.weapon_key, player.armor_key, player.helm_key, player.shield_key}
    fit = []
    for key, count in player.inventory.items():
        base = split_upgrade(key)[0]
        kind = getattr(CONSUMABLES.get(base), "kind", "")
        gear = item_is_equipment(key) and not is_thrown_weapon(key) and key not in worn
        if count > 0 and (gear or kind == "food"):
            fit.append((item_base_price(key), key))
    return min(fit)[1] if fit else None


def _improvise(engine, player, pending, ability) -> None:
    target = pick_target(engine, player, pending.aim, pending.target, ability.reach + 1.0)
    aim = (target.x, target.y) if target is not None else _aim(player, pending)
    _face(player, *aim)
    key = improvised_item(player)
    if key is not None:
        player.remove_item(key)
    style = AttackStyle(ability.name, player.attack_style().dice, 0.0, 0.0,
                        reach=ability.reach, ranged=True,
                        projectile_speed=ability.projectile_speed, color=ability.color)
    model = f"item_{split_upgrade(key)[0]}" if key else "item_throwing_stone"
    if engine.fire_projectile(player, style, aim, label=ability.name, ammo_key=model):
        engine.projectiles[-1].payload = {"blind": ability.status_duration, "item": key}
    thing = item_display_name(key, player) if key else "egy kő"
    engine.log.add(f"{ability.name}: {thing}.", "combat")


def _quake(engine, player, pending, ability) -> None:
    hits = _within(engine, player, player.x, player.y, ability.radius)
    engine.add_fx("wave", player.x, player.y, 0.60, ability.color, radius=ability.radius)
    engine.add_fx("crack", player.x, player.y, 0.90, ability.color, radius=ability.radius)
    for foe in hits:
        engine._melee_attack(player, foe, player.attack_style(), label=ability.name,
                             power=ability.power)
        _afflict(engine, foe, "slow", ability.status_duration)
    engine.log.add(f"{ability.name}: {len(hits)} ellenfél.", "combat")


def _wall(engine, player, pending, ability) -> None:
    held = player.active_shield_key is not None
    player.t.wall = ability.duration
    player.t.wall_cut = ability.power * (1.0 if held else 0.5)
    _face(player, *_aim(player, pending))
    engine.add_fx("bash", player.x, player.y, 0.5, ability.color, dx=player.facing[0],
                  dy=player.facing[1])
    engine.log.add(f"{ability.name}: elölről -{player.t.wall_cut * 100:.0f}% sebzés, "
                   f"{ability.duration:.0f} mp.", "combat")


def _leap(engine, player, pending, ability) -> None:
    spot = leap_spot(engine, player, _aim(player, pending), ability.reach)
    if spot is None:
        engine.log.add(f"{ability.name}: nincs hová leugrani.", "combat")
        return
    _face(player, *spot)
    _move_hero(engine, player, spot, ability.color, "leap")
    engine.add_fx("wave", *spot, 0.70, ability.color, wait=0.12, radius=ability.radius)
    for foe in _within(engine, player, *spot, ability.radius):
        engine._melee_attack(player, foe, player.attack_style(), label=ability.name,
                             power=ability.power)
        _afflict(engine, foe, "stun", ability.status_duration)


def _arena(engine, player, pending, ability) -> None:
    player.t.arena = ability.duration
    engine.add_fx("shout", player.x, player.y, 0.80, ability.color)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp-ig dupla kombópont.", "magic")


def _wind(engine, player, pending, ability) -> None:
    ux, uy = _face(player, *_aim(player, pending))
    x1, y1, _far = engine.level.raycast(player.x, player.y, math.atan2(uy, ux),
                                        ability.reach * TILE)
    engine.add_fx("wind", player.x, player.y, 0.45, ability.color, tx=x1, ty=y1)
    hits = 0
    for foe in _foes(engine, player):
        if engine._point_segment_distance(foe.x, foe.y, player.x, player.y, x1, y1) \
                <= foe.radius + 14:
            engine._melee_attack(player, foe, player.attack_style(), label=ability.name,
                                 power=ability.power)
            hits += 1
    engine.log.add(f"{ability.name}: {hits} ellenfél.", "combat")


# ---------------------------------------------------------------------------
# Active talents: Varázsló, Nekromanta, Warlock
# ---------------------------------------------------------------------------
def _spell_dice(player, ability) -> tuple[Dice, int]:
    mod = max(0, player.stat_mod("INT")) * ability.scale_mult
    return Dice(*ability.dice), mod


def _cone(engine, player, pending, ability) -> None:
    ux, uy = _face(player, *_aim(player, pending))
    dice, mod = _spell_dice(player, ability)
    engine.add_fx("sparks", player.x, player.y, 0.65, ability.color, dx=ux, dy=uy,
                  radius=ability.reach)
    hits = 0
    for foe in _within(engine, player, player.x, player.y, ability.reach):
        gap = max(1.0, player.distance_to(foe))
        side = ((foe.x - player.x) * ux + (foe.y - player.y) * uy) / gap
        if side < math.cos(math.radians(30)) and gap > foe.radius + player.radius + 6:
            continue
        if side > 0.0 and _sees(engine, player, foe):
            engine._ability_damage(player, foe, dice, mod, ability)
            hits += 1
    engine.log.add(f"{ability.name}: {hits} célpont.", "magic")


def _blink(engine, player, pending, ability) -> None:
    spot = blink_spot(engine, player, pending.aim, ability.reach)
    if spot is None:
        engine.log.add(f"{ability.name}: nem látható vagy foglalt hely.", "combat")
        return
    _move_hero(engine, player, spot, ability.color)
    engine.add_burst(*spot, ability.color, life=0.6, radius=1.6)


def _mana(engine, player, pending, ability) -> None:
    for key in CLASS_ABILITIES[player.hero_class]:
        player.cooldowns[key] = max(4.0, player.cooldowns.get(key, 0.0))
    engine.add_fx("wave", player.x, player.y, 0.6, ability.color, radius=1.4, calm=True)
    _shield(engine, player, _pct(player, ability.power), ability.name)


def _gravity(engine, player, pending, ability) -> None:
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    x, y = engine.level.snap_to_floor(x, y, 8) or (player.x, player.y)
    dice, mod = _spell_dice(player, ability)
    engine.add_fx("vortex", x, y, 1.0, ability.color, radius=ability.radius)
    caught = _within(engine, player, x, y, ability.radius)
    for foe in caught:
        fixed = (getattr(foe, "is_boss", False) or getattr(foe, "immobile", False)
                 or getattr(foe, "inanimate", False)
                 or getattr(foe, "can_be_displaced", True) is False)
        if not fixed:
            foe.pending = foe.ai_path = None
            for _ in range(int(ability.radius * TILE / 4) + 8):
                dx, dy = x - foe.x, y - foe.y
                gap = math.hypot(dx, dy)
                if gap <= 0.55 * TILE:
                    break
                step = foe.x + dx / gap * 4.0, foe.y + dy / gap * 4.0
                if not foe.can_move_to(engine.level, *step):
                    break
                foe.x, foe.y = step
        engine._ability_damage(player, foe, dice, mod, ability)
        if not fixed:
            _afflict(engine, foe, "root", ability.status_duration)
    engine.log.add(f"{ability.name}: {len(caught)} ellenfél.", "magic")


def _meteor(engine, player, pending, ability) -> None:
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    x, y = engine.level.snap_to_floor(x, y, 8) or (x, y)
    dice, mod = _spell_dice(player, ability)
    cast = player.t.cast or Cast()
    circle = engine.spawn_circle(
        x, y, ability.radius, ability.duration,
        Dice(dice.count, dice.sides, dice.bonus + mod + cast.flat), player,
        label=ability.name, color=ability.color, damage_type=ability.damage_type)
    circle.power, circle.spell = cast.mult, True
    engine.add_fx("meteor", x, y, ability.duration + 0.8, ability.color,
                  fall=ability.duration, radius=ability.radius)


def _raise(engine, player, pending, ability) -> None:
    near = _remains_near(engine, player, ability.reach)
    if near is not None:
        _gap, place, corpse = near
        if corpse is not None:
            engine.level.corpses.remove(corpse)
        else:
            engine.level.remains.remove(place)
        spot = engine.level.snap_to_floor(*place, 11) or place
    else:
        cost = min(player.hp - 1, max(1, player.hp // 10))
        player.hp -= cost
        spot = engine._mirror_spot(engine.rng.uniform(0.0, math.tau)) or (player.x, player.y)
        _note(engine, player, f"-{cost} HP", BLOOD, 34)
    bones = raise_skeleton(engine, player, spot)
    engine.add_burst(*spot, ability.color, life=0.9, radius=1.8)
    engine.add_fx("smoke", *spot, 0.9, (92, 80, 112), radius=0.9)
    engine.log.add(f"{ability.name}: {bones.max_hp} HP-s csontváz szolgál, "
                   f"{SKELETON_LIFE:.0f} mp.", "magic")


def _bond(engine, player, pending, ability) -> None:
    for bones in allies(engine, "skeleton"):
        _call_home(engine, bones)
        before = bones.hp
        bones.hp = min(bones.max_hp, bones.hp + round(bones.max_hp * ability.power))
        if bones.hp > before:
            engine.spawn_heal_effect(bones, bones.hp - before)
            _note(engine, bones, f"+{bones.hp - before}", (206, 168, 246), 30)
    engine.add_fx("wave", player.x, player.y, 0.6, ability.color, radius=2.0, calm=True)
    engine.log.add(f"{ability.name}: a csontvázaid melletted állnak.", "magic")


def _bone_blast(engine, player, pending, ability) -> None:
    army = allies(engine, "skeleton")
    if not army:
        engine.log.add(f"{ability.name}: nincs csontvázad.", "combat")
        return
    aim = _aim(player, pending)
    bones = min(army, key=lambda ally: math.hypot(ally.x - aim[0], ally.y - aim[1]))
    amount = max(1, round(bones.max_hp * ability.power))
    engine.level.allies.remove(bones)
    engine.level.entities.remove(bones)
    bones.alive, bones.hp = False, 0
    engine.add_fx("bones", bones.x, bones.y, 0.8, ability.color, radius=ability.radius)
    engine.add_fx("wave", bones.x, bones.y, 0.5, ability.color, radius=ability.radius)
    hits = _within(engine, player, bones.x, bones.y, ability.radius)
    for foe in hits:
        dealt = engine.apply_damage(foe, amount, ability.damage_type, bones)
        _note(engine, foe, f"-{dealt}", ability.color, 26)
    engine.log.add(f"{ability.name}: {amount} sebzés, {len(hits)} ellenfél.", "magic")


def _pact(engine, player, pending, ability) -> None:
    cost = min(player.hp - 1, max(1, round(player.hp * ability.potency / 100)))
    player.hp -= max(0, cost)
    player.t.pact, player.t.pact_bonus = 3, ability.power
    engine.add_fx("flames", player.x, player.y, 0.9, ability.color)
    _note(engine, player, f"-{cost} HP", BLOOD, 34)
    engine.log.add(f"{ability.name}: {cost} HP-ért 3 varázslat +{ability.power * 100:.0f}% "
                   "sebzésű.", "magic")


def _hex(engine, player, pending, ability) -> None:
    target = pick_target(engine, player, pending.aim, pending.target, ability.reach + 1.0)
    if target is None:
        engine.log.add(f"{ability.name}: a célpont eltűnt.", "combat")
        return
    target.statuses.remove("hex")
    target.statuses.add(make_effect("hex", duration=ability.status_duration,
                                    potency=ability.potency))
    player.t.hexes = [entry for entry in player.t.hexes if entry["target"] is not target]
    player.t.hexes.append({"target": target, "next": 2.0, "left": 4, "dice": ability.dice})
    _soul_mark(engine, player, target)
    engine._provoke(target, player)
    engine.add_fx("mark", target.x, target.y, 0.85, ability.color, target=target)
    engine.log.add(f"{ability.name}: {target.name} {ability.potency}%-kal gyengébben üt.",
                   "magic")


# ---------------------------------------------------------------------------
# Active talents: Kóborló, Vadőr, Mesterlövész
# ---------------------------------------------------------------------------
def _hop(engine, player, pending, ability) -> None:
    foe = nearest_seen(engine, player, 12.0)
    if foe is None:
        return
    _shoot(engine, player, (foe.x, foe.y), ability.power, ability.name)
    ux, uy = _face(player, foe.x, foe.y)
    travel, best = 0.0, None
    while travel < ability.reach * TILE:
        travel += 6.0
        spot = (player.x - ux * travel, player.y - uy * travel)
        if not engine.level.can_stand(*spot, player.radius):
            break
        best = spot
    if best is not None:
        _move_hero(engine, player, best, ability.color)
        player.facing = (ux, uy)


def _volley(engine, player, pending, ability) -> None:
    aim = _aim(player, pending)
    for turn in (-10.0, 0.0, 10.0):
        _shoot(engine, player, aim, ability.power, ability.name, math.radians(turn))


def _seer(engine, player, pending, ability) -> None:
    from game.core.traps import uncover
    level = engine.level
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    tx, ty = int(x // TILE), int(y // TILE)
    level.scry_tiles = frozenset((tx + ox, ty + oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1)
                                 if level.in_bounds(tx + ox, ty + oy))
    player.t.scry = ability.duration
    level.update_fov(player.x, player.y, force=True)
    for trap in level.traps:
        if not trap.revealed and _tile(trap) in level.scry_tiles:
            uncover(engine, trap)
    engine.add_fx("arrows", x, y, 0.6, ability.color, radius=0.4, count=1)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp belátás.", "magic")


def _net(engine, player, pending, ability) -> None:
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    x, y = engine.level.snap_to_floor(x, y, 8) or (x, y)
    engine.add_fx("thorns", x, y, ability.duration + 1.6, ability.color,
                  radius=ability.radius, delay=ability.duration)

    def snap() -> None:
        hits = _within(engine, player, x, y, ability.radius)
        for foe in hits:
            engine._ability_damage(player, foe, Dice(*ability.dice), 0, ability)
            _afflict(engine, foe, "root", ability.status_duration)
            _afflict(engine, foe, "bleed", 4.0)
        engine.log.add(f"{ability.name}: {len(hits)} ellenfél.", "combat")
    later(player, ability.duration, snap)


def _rain(engine, player, pending, ability) -> None:
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    x, y = engine.level.snap_to_floor(x, y, 8) or (x, y)
    style, _ammo, _key = shot_style(player)
    engine.add_fx("arrows", x, y, 3.3, ability.color, radius=ability.radius, count=16)

    def wave() -> None:
        for foe in _within(engine, player, x, y, ability.radius):
            damage = roll_damage(engine.roller, style.dice, buff_mod=mark_bonus(foe),
                                 flat_dr=foe.flat_dr, resist_pct=foe.resist_pct)
            amount = max(1, round(damage.final * ability.power * prey_factor(player, foe)))
            engine.apply_damage(foe, amount, style.damage_type, player)
            _note(engine, foe, f"-{amount}", ability.color, 26)
    for index in range(6):
        later(player, 0.5 * (index + 1), wave)
    engine.log.add(f"{ability.name}: 3 mp nyílzápor.", "combat")


def _overgrow(engine, player, pending, ability) -> None:
    level = engine.level
    x, y = _aim_within(player, _aim(player, pending), ability.reach)
    tx, ty = int(x // TILE), int(y // TILE)
    tiles = {(tx + ox, ty + oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1)}
    grown = sum(level.grow_grass(*tile) for tile in tiles)
    for foe in _foes(engine, player):
        if _tile(foe) in tiles:
            _afflict(engine, foe, "root", ability.status_duration)
            engine._provoke(foe, player)
    level.update_fov(player.x, player.y, force=True)
    engine.add_fx("wave", (tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.6, ability.color,
                  radius=1.6, calm=True)
    engine.log.add(f"{ability.name}: {grown} csempe magas fű.", "magic")


def _wrath(engine, player, pending, ability) -> None:
    player.t.wrath, player.t.wrath_chance = ability.duration, ability.power
    engine.add_fx("shout", player.x, player.y, 0.8, ability.color)
    engine.log.add(f"{ability.name}: {ability.duration:.0f} mp-ig a fűből leadott lövések "
                   "gyökereztetnek és mérgeznek.", "magic")


def _headshot(engine, player, pending, ability) -> None:
    target = pick_target(engine, player, pending.aim, pending.target, ability.reach + 1.0)
    if target is None:
        engine.log.add(f"{ability.name}: a célpont fedezékbe húzódott.", "combat")
        return
    _sure_shot(engine, player, target, ability.power, ability.name)
    _note(engine, target, "FEJLÖVÉS", ability.color, 54)


RESOLVERS = {
    "charge": _charge, "improvise": _improvise, "quake": _quake, "wall": _wall,
    "leap": _leap, "arena": _arena, "wind": _wind,
    "cone": _cone, "blink": _blink, "mana": _mana, "gravity": _gravity,
    "meteor": _meteor, "raise": _raise, "bond": _bond, "boneblast": _bone_blast,
    "pact": _pact, "hex": _hex,
    "hop": _hop, "volley": _volley, "seer": _seer, "net": _net, "rain": _rain,
    "overgrow": _overgrow, "wrath": _wrath, "headshot": _headshot,
}
