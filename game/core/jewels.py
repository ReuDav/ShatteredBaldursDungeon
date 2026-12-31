"""Wearing rings and necklaces (see ``game.data.jewelry`` for the pieces)."""

from __future__ import annotations

import math
from dataclasses import replace
from functools import lru_cache

from game.core.dice_and_rules import Dice
from game.data import jewelry as J
from game.data.items import (UNARMED, curse_level, gear_curse_visible, gear_fully_identified, is_cursed,
                             item_display_name, split_upgrade)
from game.data.jewelry import FIELDS, NECKLACE, SLOTS, jewel_of, slot_fits

#: Weapons that are little more than a harder fist.
FIST_WEAPONS = frozenset(("knuckleduster", "stone_gauntlet"))


def worn(player) -> list:
    keys = (getattr(player, field, None) for field in FIELDS.values())
    return [jewel for jewel in map(jewel_of, keys) if jewel is not None]


@lru_cache(maxsize=1024)
def ring_power(key: str) -> int:
    return J.power_of(split_upgrade(key)[1], curse_level(key))


def power(player, kind: str) -> int:
    """Summed power of the worn rings of one kind (``"might"``)."""
    total_power, name = 0, f"ring_{kind}"
    for field in ("ring_key_1", "ring_key_2"):
        key = getattr(player, field, None)
        if key and J.base_of(key) == name:
            total_power += ring_power(key)
    return total_power


def total(player, field: str) -> int:
    value = sum(getattr(jewel, field) for jewel in worn(player))
    if field == "hit":
        value += 2 * power(player, "accuracy")
    elif field == "hp":
        value += J.MIGHT_LIFE * power(player, "might")
    return value


def share(player, field: str) -> float:
    return math.prod(getattr(jewel, field) for jewel in worn(player))


# --- what the rings do ------------------------------------------------------------
def _factor(player, kind: str, per_point: float, least: float = 0.0, most: float = 99.0) -> float:
    points = power(player, kind)
    return 1.0 if not points else max(least, min(most, per_point ** points))


def enchant_luck(player) -> float:
    return _factor(player, "arcana", J.ARCANA)


def recharge_pace(player) -> float:
    return _factor(player, "energy", J.ENERGY, most=J.MOST_ENERGY)


def hit_share(player) -> float:
    """Share of the blows and shots aimed at the hero that still find him."""
    return _factor(player, "evasion", 1.0 / J.EVASION, least=J.LEAST_HIT)


def attack_pace(player) -> float:
    return _factor(player, "furor", J.FUROR, most=J.MOST_FUROR)


def walk_pace(player) -> float:
    return _factor(player, "haste", J.HASTE, most=J.MOST_HASTE)


def durability(player) -> float:
    return _factor(player, "sharpshooting", J.DURABLE)


def wealth(player) -> float:
    return _factor(player, "wealth", J.WEALTH, most=J.MOST_WEALTH)


def damage_share(player, damage_type: str) -> float:
    """Share of a wound that gets through the rings and necklaces."""
    result = 1.0
    if damage_type != "physical":
        result *= _factor(player, "elements", J.ELEMENTS, least=J.LEAST_ELEMENTS)
        if damage_type == "poison":
            result *= share(player, "poison")
        elif damage_type in ("fire", "burn"):
            result *= share(player, "fire")
    points = power(player, "tenacity")
    if points:
        lost = 1.0 - player.hp / max(1, player.max_hp)
        result *= max(J.LEAST_TENACITY, J.TENACITY ** (points * lost))
    return result


#: Dice of a fist with a ring of force, by how strong the arm is.
_FISTS = (Dice(1, 4, 2), Dice(1, 6, 2), Dice(1, 6, 3), Dice(1, 8, 3), Dice(1, 8, 4), Dice(1, 10, 4), Dice(1, 10, 5))


@lru_cache(maxsize=512)
def _fists(points: int, strength: int):
    if points <= 0:
        return replace(UNARMED, dice=Dice(1, 4, points)) if points else UNARMED
    tier = max(1.0, (strength - 8) / 2.0)
    tier = tier if tier <= 5.0 else 5.0 + (tier - 5.0) / 2.0
    dice = _FISTS[min(len(_FISTS), int(tier)) - 1]
    return replace(UNARMED, dice=Dice(dice.count, dice.sides, dice.bonus + int(0.8 * (points - 1) + 0.5)),
                   tier=min(5, int(tier)))


def fists(player):
    """The bare hand as a weapon; strength only tells with a ring of force."""
    return _fists(power(player, "force"), player.strength)


def fist_bonus(player) -> int:
    """What a ring of force adds to knuckles of iron or stone."""
    if J.base_of(getattr(player, "weapon_key", None)) not in FIST_WEAPONS:
        return 0
    points = power(player, "force")
    return points if points <= 1 else int(0.8 * points + 0.7)


# --- what the hero knows ----------------------------------------------------------
def effect_text(key: str, player=None) -> str:
    """The effect of a piece as far as the hero knows it."""
    jewel = jewel_of(key)
    if jewel is None:
        return ""
    if jewel.exact is None:
        return jewel.effect
    if player is None:
        return jewel.exact(1)
    if gear_fully_identified(key, player):
        return jewel.exact(ring_power(key))
    if gear_curse_visible(key, player):
        return "0% vagy -???%" if is_cursed(key) else "+???%"
    return "???%"


# --- putting on and taking off ----------------------------------------------------
def worn_count(player, key: str) -> int:
    return sum(getattr(player, field, None) == key for field in FIELDS.values())


def stuck(player, slot: str) -> str:
    """Why the piece in a slot cannot be taken off ("" when it can)."""
    key = getattr(player, FIELDS[slot], None)
    if key and is_cursed(key):
        return f"{item_display_name(key, player)}: átok - nem vehető le."
    return ""


def slot_for(player, key: str) -> str | None:
    """Where a piece goes by itself: an empty finger, then one without a curse."""
    jewel = jewel_of(key)
    if jewel is None:
        return None
    if jewel.kind == NECKLACE:
        return "necklace"
    fingers = ("ring_1", "ring_2")
    return next((slot for slot in fingers if not getattr(player, FIELDS[slot], None)),
                next((slot for slot in fingers if not stuck(player, slot)), "ring_1"))


def put_on(player, key: str, slot: str | None = None) -> bool:
    slot = slot or slot_for(player, key)
    if slot is None or not slot_fits(slot, key):
        return False
    field = FIELDS[slot]
    if getattr(player, field, None) == key:
        return True
    if worn_count(player, key) >= player.item_count(key):
        player.last_equip_error = f"Csak {player.item_count(key)} darab van belőle, és már viseled."
        return False
    player.last_equip_error = stuck(player, slot)
    if player.last_equip_error:
        return False
    setattr(player, field, key)
    player.reveal_gear_on_equip(key)
    settle(player)
    return True


def take_off(player, slot: str) -> str | None:
    field = FIELDS.get(slot)
    key = getattr(player, field, None) if field else None
    if key:
        player.last_equip_error = stuck(player, slot)
        if player.last_equip_error:
            return None
        setattr(player, field, None)
        settle(player)
    return key


def swap_rings(player) -> None:
    player.ring_key_1, player.ring_key_2 = player.ring_key_2, player.ring_key_1


def settle(player) -> None:
    """Drop what is no longer owned, then fit the hero's life to what is worn."""
    for slot, field in FIELDS.items():
        key = getattr(player, field, None)
        if key and (not slot_fits(slot, key) or worn_count(player, key) > player.item_count(key)):
            setattr(player, field, None)
    change = total(player, "hp") - player.jewel_hp
    if change:
        player.jewel_hp += change
        player.max_hp = max(1, player.max_hp + change)
        # Taking a ring off never kills, putting it on is no healing potion.
        player.hp = max(1, min(player.max_hp, player.hp)) if player.alive else player.hp


def rekey(player, old: str, new: str) -> None:
    """One copy of a ring becomes another (upgraded, cursed or freed)."""
    slot = next((field for field in ("ring_key_1", "ring_key_2") if getattr(player, field, None) == old), None)
    left = player.inventory.get(old, 0) - 1
    if left > 0:
        player.inventory[old] = left
    else:
        player.inventory.pop(old, None)
    player.inventory[new] = player.inventory.get(new, 0) + 1
    player._carry_gear_knowledge(old, new)
    if slot:
        setattr(player, slot, new)
    settle(player)


__all__ = ["FIST_WEAPONS", "SLOTS", "attack_pace", "damage_share", "durability", "effect_text", "enchant_luck",
           "fist_bonus", "fists", "hit_share", "power", "put_on", "recharge_pace", "rekey", "ring_power", "settle",
           "share", "slot_for", "stuck", "swap_rings", "take_off", "total", "walk_pace", "wealth", "worn", "worn_count"]
