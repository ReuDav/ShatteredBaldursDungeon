"""Wearing rings and necklaces (see ``game.data.jewelry`` for the pieces)."""

from __future__ import annotations

import math

from game.data.jewelry import FIELDS, JEWELRY, NECKLACE, SLOTS, slot_fits


def worn(player) -> list:
    keys = (getattr(player, field, None) for field in FIELDS.values())
    return [JEWELRY[key] for key in keys if key in JEWELRY]


def total(player, field: str) -> int:
    return sum(getattr(jewel, field) for jewel in worn(player))


def share(player, field: str) -> float:
    return math.prod(getattr(jewel, field) for jewel in worn(player))


def worn_count(player, key: str) -> int:
    return sum(getattr(player, field, None) == key for field in FIELDS.values())


def slot_for(player, key: str) -> str | None:
    """Where a piece goes by itself: an empty finger first."""
    jewel = JEWELRY.get(key)
    if jewel is None:
        return None
    if jewel.kind == NECKLACE:
        return "necklace"
    return next((slot for slot in ("ring_1", "ring_2") if not getattr(player, FIELDS[slot], None)), "ring_1")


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
    setattr(player, field, key)
    settle(player)
    return True


def take_off(player, slot: str) -> str | None:
    field = FIELDS.get(slot)
    key = getattr(player, field, None) if field else None
    if key:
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


__all__ = ["SLOTS", "put_on", "settle", "share", "slot_for", "swap_rings", "take_off", "total", "worn", "worn_count"]
