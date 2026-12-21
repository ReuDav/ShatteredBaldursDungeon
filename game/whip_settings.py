"""Whip model variant selection shared by models, UI icons and tests.

Three variants exist side by side:

* ``A`` - Fonott bőr ostor (classic braided leather),
* ``B`` - Szegecselt / fémszálas ostor (reinforced chain-tipped),
* ``C`` - Szalagos ostor (segmented dual-strand).

The active variant comes from ``config.WHIP_VARIANT`` (or the
``SBD_WHIP_VARIANT`` environment variable) and can be switched at runtime
with ``set_whip_variant`` for side-by-side comparison.
"""

from __future__ import annotations

import os

from game import config

VARIANTS: tuple[str, ...] = ("A", "B", "C")
VARIANT_NAMES: dict[str, str] = {
    "A": "Fonott bőr ostor",
    "B": "Szegecselt fémszálas ostor",
    "C": "Szalagos ostor",
}
VARIANT_NOTES: dict[str, str] = {
    "A": "Klasszikus, enyhén kopott barna bőr markolat, fém gyűrűk, "
         "fokozatosan vékonyodó fonott szíj és apró csapóvég.",
    "B": "Sötétebb, acélbetétes szegmensek, markáns csat és nehéz "
         "acél csapóvég, erősebb sziluett sötét háttér előtt.",
    "C": "Két párhuzamos szálból álló, aranyveretes nemesi ostor finom "
         "fényhangsúllyal és ritmikus szegmensekkel.",
}

_override: str | None = None


def normalize(variant: str | None) -> str:
    value = str(variant or "").strip().upper()
    return value if value in VARIANTS else "A"


def whip_variant() -> str:
    """Active whip variant letter (A, B or C)."""
    if _override is not None:
        return _override
    env = os.environ.get("SBD_WHIP_VARIANT")
    if env:
        return normalize(env)
    return normalize(getattr(config, "WHIP_VARIANT", "A"))


def set_whip_variant(variant: str) -> str:
    """Switch the active variant for all surfaces and clear nothing else."""
    global _override
    _override = normalize(variant)
    return _override


def cycle_whip_variant() -> str:
    current = whip_variant()
    index = VARIANTS.index(current)
    return set_whip_variant(VARIANTS[(index + 1) % len(VARIANTS)])


def reset_whip_variant() -> None:
    """Drop the runtime override and fall back to config/environment."""
    global _override
    _override = None


def whip_sprite(variant: str | None = None) -> str:
    """Model/sprite key for the given (or active) whip variant."""
    letter = normalize(variant) if variant is not None else whip_variant()
    return f"item_whip_{letter.lower()}"


def whip_illustration_name(variant: str | None = None) -> str:
    """PNG file stem (without extension) for the examiner illustration."""
    letter = normalize(variant) if variant is not None else whip_variant()
    return f"whip_{letter.lower()}"
