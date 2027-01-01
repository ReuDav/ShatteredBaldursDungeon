"""How long every weapon is in the hero's hand.

One table for all of them, so that their lengths relate to each other like the
real ones: a katana is half as long again as a wakizashi, a dagger stays a
dagger and a great sword nearly reaches the hero's chin.  The hero stands
about 1.05 tiles tall; 1 cm of a real weapon is some 0.0075 tiles here.

The held mesh has the palm at z = 0.  Blades grow between the guard and the
point, so that hilt and guard keep their shape; the others grow as a whole.
The long hafts live in ``models._LONG_HELD`` (only the shaft grows there).
"""

from __future__ import annotations

from game.render3d.geometry import Mesh
from game.render3d.weapon_pose import guard_height

#: Blades: (pommel below the palm, point above the palm), in tiles.
BLADES: dict[str, tuple[float, float]] = {
    "dagger": (0.055, 0.235), "poisoned_dagger": (0.055, 0.235), "dirk": (0.065, 0.265),
    "sai": (0.070, 0.300), "sickle": (0.080, 0.300), "assassins_blade": (0.080, 0.380),
    "worn_shortsword": (0.070, 0.370), "shortsword": (0.072, 0.405), "wakizashi": (0.085, 0.410),
    "ninjato": (0.105, 0.480), "scimitar": (0.080, 0.570), "sword": (0.090, 0.570),
    "longsword": (0.105, 0.620), "runic_blade": (0.095, 0.610), "rapier": (0.085, 0.680),
    "katana": (0.150, 0.640), "bastard_sword": (0.130, 0.690),
}
#: The others, as a whole: how many times the size they were drawn in.
SIZES: dict[str, float] = {
    "mace": 1.18, "flail": 1.14, "hand_axe": 1.10, "tomahawk": 1.06, "light_hammer": 1.08,
    "shortbow": 1.16, "bow": 1.14, "longbow": 1.24, "composite_longbow": 1.16,
    "light_crossbow": 1.16, "crossbow": 1.10, "heavy_crossbow": 1.10,
}


def fitted(mesh: Mesh, stem: str) -> Mesh:
    """The held ``mesh`` in the size of this table."""
    if stem in SIZES:
        return mesh.scaled(SIZES[stem])
    if stem not in BLADES:
        return mesh
    below, above = BLADES[stem]
    low, high = min(v[2] for v in mesh.vertices), max(v[2] for v in mesh.vertices)
    guard = min(guard_height(stem), high - 0.01)
    grow = (above - guard) / (high - guard)
    wide = max(1.0, grow) ** 0.45               # a longer blade is a broader one, too

    def place(x, y, z):
        if z < 0.0:
            return x, y, z * below / -low
        if z <= guard:
            return x, y, z
        return x * wide, y * wide, guard + (z - guard) * grow

    out = Mesh([place(*v) for v in mesh.vertices], list(mesh.faces))
    out.face_parts = list(mesh.face_parts)
    return out


def install(models) -> None:
    """Wrap ``build_weapon_in_hand``; called once, after every other fitting."""
    drawn, kept = models.build_weapon_in_hand, {}

    def weapon_in_hand(weapon_key, color):
        key = (str(weapon_key), tuple(color))
        if key not in kept:
            kept[key] = fitted(drawn(weapon_key, color), models.split_upgrade(str(weapon_key))[0])
        return kept[key]

    models.build_weapon_in_hand = weapon_in_hand


__all__ = ["BLADES", "SIZES", "fitted", "install"]
