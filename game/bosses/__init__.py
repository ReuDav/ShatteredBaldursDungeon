"""Boss state machines for floors 5, 10, 15, 20 and 26."""

from __future__ import annotations


def spawn_boss(key: str, x: float, y: float, floor: int):
    from game.bosses.dm300 import DM300
    from game.bosses.dwarf_king import DwarfKing
    from game.bosses.goo import Goo
    from game.bosses.tengu import Tengu
    from game.bosses.yog_dzewa import YogDzewa

    table = {
        "goo": Goo,
        "tengu": Tengu,
        "dm300": DM300,
        "dwarf_king": DwarfKing,
        "yog_dzewa": YogDzewa,
    }
    if key not in table:
        raise KeyError(f"unknown boss: {key}")
    return table[key](x, y, floor=floor)
