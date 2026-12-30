"""All jointed creature models by sprite name, near and far copies."""

from __future__ import annotations

from game.render3d import mob_beasts, mob_machines, mob_people
from game.render3d.geometry import Color, Mesh

#: How much detail the copy keeps that is drawn at an ordinary distance.
FAR_QUALITY = 0.5

MOB_BUILDERS = {**mob_people.BUILDERS, **mob_beasts.BUILDERS, **mob_machines.BUILDERS}


def build_far(sprite: str, color: Color, accent: Color | None = None) -> Mesh:
    return MOB_BUILDERS[sprite](color, accent, FAR_QUALITY)


__all__ = ["MOB_BUILDERS", "build_far", "FAR_QUALITY"]
