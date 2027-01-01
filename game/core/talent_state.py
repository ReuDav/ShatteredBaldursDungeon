"""The running state of the Harcos, Varázsló and Kóborló talents on one hero.

Nothing here is saved: like the other short timers it starts afresh when a
game is loaded.  The rules live in :mod:`game.core.class_talents`.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cast:
    """What talents add to the spell that is being resolved."""
    flat: int = 0
    mult: float = 1.0


@dataclass
class TalentState:
    still: float = 0.0              # seconds without a step
    # Harcos
    anger: float = 0.0              # Dühös válasz: seconds left
    iron: float = 0.0               # Vasgyomor: seconds left
    wall: float = 0.0               # Pajzsfal: seconds left ...
    wall_cut: float = 0.0           # ... and the share it takes off
    arena: float = 0.0              # Aréna királya: seconds left
    # Varázsló
    cast: Cast | None = None        # only while a damaging spell resolves
    casting: str = ""               # key of the ability that resolves now
    echo: Cast | None = None        # the next spell is this one's echo
    lingering: bool = False
    meal_spells: int = 0
    inscribed: int = 0
    pact: int = 0
    pact_bonus: float = 0.0
    siphon: float = 0.0             # life drained, not yet a whole point
    hexes: list = field(default_factory=list)
    # Kóborló
    bark: float = 0.0
    grass_tile: tuple[int, int] | None = None
    wrath: float = 0.0
    wrath_chance: float = 0.0
    shots: int = 0
    hunt: float = 0.0               # extra speed towards wounded prey
    special: bool = False           # a sniper's mark may be spent
    scry: float = 0.0
    # The dwarf king's crown (game.core.crown_powers)
    endure: float = 0.0             # Kitartás: seconds left ...
    endured: float = 0.0            # ... and what it has held back
    payback: int = 0                # blows that still give it back ...
    payback_blow: int = 0           # ... this much each
    nature: float = 0.0             # A természet ereje: seconds left
    beacon: tuple | None = None     # Térugró jelző: (floor, x, y)
    # Shared
    sensed: tuple = ()              # enemies felt through the walls
    tasks: list = field(default_factory=list)       # [seconds left, action]
