"""How strong a hero must be for every weapon and piece of armour.

The ladder is Shattered Pixel Dungeon's: 10, 12, 14, 16 and 18 for the tiers 1
to 5, one less for what is thrown.  Heroes start at 10 and find two draughts of
strength in every region.
"""

from __future__ import annotations

#: The few that stand off the ladder.  A hunter's own bow asks for 10, as in the
#: original, a spark wand for nothing; the great weapons all ask for 20.
SPECIAL = {"shortbow": 10, "wand": 0,
           "battle_axe": 20, "greatsword": 20, "greataxe": 20, "war_hammer": 20}


def needed(key: str, tier: int, thrown: bool = False) -> int:
    """Strength an unimproved piece of this tier asks for."""
    return SPECIAL.get(key, 8 + 2 * tier - bool(thrown))


#: Share of the usual chance to hit when 1, 2, 3 ... points are missing.  On
#: top of it every missing point costs 3 on the roll, and nothing is critical.
WEAK_GRIP = (1.0, 0.55, 0.40, 0.30, 0.20)


def eased(base: int, level: int) -> int:
    """An upgraded piece is easier to use: -1 from +1, -2 from +3."""
    return max(0, int(base) - (2 if level >= 3 else 1 if level >= 1 else 0))


def grip_share(missing: int) -> float:
    return WEAK_GRIP[max(0, min(len(WEAK_GRIP) - 1, int(missing)))]


def weak_grip_text(missing: int) -> str:
    """What the missing points cost, for the tooltips."""
    return f"találat ×{grip_share(missing):.2f}".replace(".", ",") + " · 0% kritikus"


__all__ = ["SPECIAL", "WEAK_GRIP", "eased", "grip_share", "needed", "weak_grip_text"]
