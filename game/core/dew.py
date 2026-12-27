"""Dew Vial / Dewdrop / Blessed Ankh rules.

Pure constants and small helpers shared by the item data, the combat engine,
the models and the tests, so every surface agrees on the same numbers.
"""

from __future__ import annotations

import math

DEW_VIAL_KEY = "dew_vial"
DEW_VIAL_MAX = 20
DEWDROP_DROP_CHANCE = 0.10
DEWDROP_VARIANT_COUNT = 3
DEWDROP_SPRITES = ("dewdrop_1", "dewdrop_2", "dewdrop_3")

# Exact compact line when a full 20/20 vial and full HP leave a Dewdrop
# waiting on the floor.
DEW_FULL_HP_MESSAGE = "Teljesen egészséges vagy."

DEW_STAGE_EMPTY = "empty"
DEW_STAGE_HALF = "half"
DEW_STAGE_FULL = "full"
# 0-6/20: empty/low, 7-19/20: half/mid, 20/20: full.
DEW_STAGE_EMPTY_MAX = 6
DEW_VARIANT_SPRITES = {
    DEW_STAGE_EMPTY: "item_dew_vial_empty",
    DEW_STAGE_HALF: "item_dew_vial_half",
    DEW_STAGE_FULL: "item_dew_vial_full",
}

BLESSED_ANKH_SPRITE = "item_ankh_blessed"
BLESSED_ANKH_FX_LIFE = 2.0
BLESSED_ANKH_REVIVE_MIN_FRACTION = 0.70
BLESSED_ANKH_REVIVE_MAX_FRACTION = 1.00
BLESSED_ANKH_INVULNERABLE_SECONDS = 5.0
STANDARD_ANKH_SAFE_TILES = 20.0


def clamp_dew(charge) -> int:
    try:
        value = int(charge)
    except (TypeError, ValueError):
        value = 0
    return max(0, min(DEW_VIAL_MAX, value))


def dew_vial_stage(charge) -> str:
    """0-6/20 empty, 7-19/20 half, 20/20 full."""
    value = clamp_dew(charge)
    if value >= DEW_VIAL_MAX:
        return DEW_STAGE_FULL
    if value <= DEW_STAGE_EMPTY_MAX:
        return DEW_STAGE_EMPTY
    return DEW_STAGE_HALF


def dew_vial_sprite(charge) -> str:
    return DEW_VARIANT_SPRITES[dew_vial_stage(charge)]


def dew_vial_heal_amount(max_hp: int, charge) -> int:
    """Strictly proportional heal: round(maxHP * charge / 20)."""
    value = clamp_dew(charge)
    if value <= 0:
        return 0
    return int(round(max(1, int(max_hp)) * (value / float(DEW_VIAL_MAX))))


def dewdrop_drink_heal(hero_level) -> int:
    """Instant heal of one Dewdrop drunk while the vial is full (20/20).

    ``healAmount = 1 + floor(heroLevel / 3)``: levels 1-2 heal 1 HP,
    3-5 heal 2 HP, 6-8 heal 3 HP, and so on.
    """
    try:
        level = int(hero_level)
    except (TypeError, ValueError):
        level = 1
    return 1 + max(0, level) // 3


def dew_fill_fraction(charge) -> float:
    return clamp_dew(charge) / float(DEW_VIAL_MAX)


def dew_label(charge) -> str:
    return f"{clamp_dew(charge)}/{DEW_VIAL_MAX}"


def format_dew_charge(charge) -> str:
    return f"{clamp_dew(charge)}/{DEW_VIAL_MAX}"


def dewdrop_variant_for_roll(roll: float) -> int:
    """Deterministic variant choice for a random value in [0, 1)."""
    return max(0, min(DEWDROP_VARIANT_COUNT - 1,
                      int(roll * DEWDROP_VARIANT_COUNT)))


def drop_chance_hit(roll: float) -> bool:
    """True when a random roll in [0, 1) triggers a dewdrop (10%)."""
    return roll < DEWDROP_DROP_CHANCE


def min_distance_to_hostiles_tiles(x: float, y: float, hostiles, tile: int = 32) -> float:
    """Smallest tile distance to any hostile position (math.inf if none)."""
    best = math.inf
    for hx, hy in hostiles:
        distance = math.hypot(hx - x, hy - y) / float(tile)
        if distance < best:
            best = distance
    return best
