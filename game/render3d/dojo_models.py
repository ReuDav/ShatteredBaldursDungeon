"""Training dummies of the dojo: straw man, armoured post, round target.

Few, large faces; the front looks along local +Y like every other creature.
"""

from __future__ import annotations

from game.render3d.geometry import Mesh, box, shade

STRAW = (206, 168, 88)
SACK = (188, 158, 112)
ROPE = (112, 78, 46)
POST = (106, 74, 46)
IRON = (150, 154, 164)


def _stand(mesh: Mesh) -> None:
    mesh.add(box(0.62, 0.12, 0.07, shade(POST, 0.82)))
    mesh.add(box(0.12, 0.22, 0.07, shade(POST, 0.90)), offset=(0.0, 0.17, 0.0))
    mesh.add(box(0.12, 0.22, 0.07, shade(POST, 0.90)), offset=(0.0, -0.17, 0.0))
    mesh.add(box(0.09, 0.09, 0.27, POST, z0=0.07))


def _straw_dummy(color=None, accent=None) -> Mesh:
    mesh = Mesh()
    _stand(mesh)
    for x, tone in ((-0.12, 0.86), (0.0, 1.0), (0.12, 0.92)):   # loose straw
        mesh.add(box(0.11, 0.22, 0.09, shade(STRAW, tone), z0=0.34),
                 offset=(x, 0.0, 0.0))
    mesh.add(box(0.40, 0.28, 0.16, SACK, z0=0.43))
    mesh.add(box(0.43, 0.31, 0.04, ROPE, z0=0.59))
    mesh.add(box(0.46, 0.30, 0.20, shade(SACK, 1.06), z0=0.63))
    # Painted ring on the chest.
    mesh.add(box(0.20, 0.012, 0.16, (178, 48, 42), z0=0.65), offset=(0.0, 0.158, 0.0))
    mesh.add(box(0.10, 0.012, 0.08, (238, 226, 196), z0=0.69), offset=(0.0, 0.171, 0.0))
    for side in (-1, 1):
        mesh.add(box(0.22, 0.08, 0.08, POST, z0=0.71), offset=(side * 0.34, 0.0, 0.0))
        mesh.add(box(0.12, 0.15, 0.15, STRAW, z0=0.675), offset=(side * 0.51, 0.0, 0.0))
    mesh.add(box(0.12, 0.12, 0.05, ROPE, z0=0.83))
    mesh.add(box(0.27, 0.25, 0.25, SACK, z0=0.88))
    for side in (-1, 1):                # stitched eyes
        mesh.add(box(0.05, 0.012, 0.05, (52, 38, 30), z0=1.01),
                 offset=(side * 0.065, 0.131, 0.0))
    mesh.add(box(0.13, 0.012, 0.022, (52, 38, 30), z0=0.93), offset=(0.0, 0.131, 0.0))
    mesh.add(box(0.14, 0.14, 0.06, STRAW, z0=1.13))
    return mesh


def _armored_dummy(color=None, accent=None) -> Mesh:
    mesh = Mesh()
    _stand(mesh)
    mesh.add(box(0.34, 0.24, 0.10, (92, 62, 44), z0=0.34))
    mesh.add(box(0.44, 0.32, 0.38, IRON, z0=0.44))
    mesh.add(box(0.05, 0.016, 0.34, shade(IRON, 1.25), z0=0.46), offset=(0.0, 0.168, 0.0))
    for z in (0.52, 0.66):
        mesh.add(box(0.36, 0.010, 0.025, shade(IRON, 0.66), z0=z), offset=(0.0, 0.165, 0.0))
    for side in (-1, 1):
        mesh.add(box(0.17, 0.26, 0.15, shade(IRON, 1.10), z0=0.72), offset=(side * 0.305, 0.0, 0.0))
        mesh.add(box(0.09, 0.09, 0.20, POST, z0=0.52), offset=(side * 0.33, 0.0, 0.0))
    # Round shield on the left arm.
    mesh.add(box(0.30, 0.05, 0.30, (128, 58, 48), z0=0.44), offset=(-0.33, 0.20, 0.0))
    mesh.add(box(0.11, 0.03, 0.11, (214, 178, 92), z0=0.535), offset=(-0.33, 0.24, 0.0))
    mesh.add(box(0.13, 0.13, 0.06, (92, 62, 44), z0=0.82))
    mesh.add(box(0.29, 0.29, 0.26, shade(IRON, 1.05), z0=0.88))
    mesh.add(box(0.23, 0.014, 0.045, (24, 22, 26), z0=1.00), offset=(0.0, 0.152, 0.0))
    mesh.add(box(0.05, 0.26, 0.10, (168, 44, 40), z0=1.14))
    return mesh


def _round_target(color=None, accent=None) -> Mesh:
    mesh = Mesh()
    for side in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.98, POST), offset=(side * 0.30, -0.10, 0.0))
    mesh.add(box(0.08, 0.30, 0.07, shade(POST, 0.85)), offset=(0.0, -0.28, 0.0))
    # Stepped discs, each a little nearer than the one behind it.
    rings = (((228, 214, 180), 0.92), ((196, 52, 46), 0.68),
             ((236, 224, 194), 0.44), ((232, 186, 66), 0.20))
    y = -0.03
    for tone, size in rings:
        third = size / 3.0
        mesh.add(box(size, 0.028, third * 1.25, tone, z0=0.62 - third * 0.625),
                 offset=(0.0, y, 0.0))
        for up in (-1, 1):
            z0 = 0.62 + (third * 0.625 if up > 0 else -third * 1.5)
            mesh.add(box(size * 0.62, 0.028, third * 0.875, shade(tone, 1.0 + up * 0.05),
                         z0=z0), offset=(0.0, y, 0.0))
        y += 0.030
    return mesh


BUILDERS = {"dummy_straw": _straw_dummy, "dummy_armor": _armored_dummy,
            "dummy_target": _round_target}


def install(models) -> None:
    models._BUILDERS.update(BUILDERS)
