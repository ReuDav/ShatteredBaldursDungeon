"""Surface details of the Dwarf King.

The first editable parts come from the original builder, unchanged and in the
original order. Surface details are appended in groups. The original builders
can be passed explicitly during integration, also allowing the old geometry
to remain as the medium-distance LOD. No global registry is modified here.
"""
from __future__ import annotations

from game.render3d.geometry import Color, Face, Mesh, box, shade, sphere
from game.render3d.detail_kit import loft, slab


def _flat(mesh: Mesh, points, color: Color) -> None:
    """One outward-facing flat surface; points supplied in winding order."""
    mesh.add(Mesh(list(points), [Face(tuple(range(len(points))), color)]), _record=False)


def _box(mesh: Mesh, w, d, h, color, x, y, z) -> None:
    mesh.add(box(w, d, h, color, z0=z), offset=(x, y, 0), _record=False)


def _front_band(mesh: Mesh, x0, x1, z0, z1, y, width, color):
    # Thin diagonal strip across a -Y facing plane; outward winding.
    _flat(mesh, [(x0, y, z0), (x1, y, z1),
                 (x1 + width, y, z1 + width), (x0 + width, y, z0 + width)], color)


def build_dwarf_king(color: Color, accent: Color | None = None, *, base_builder=None) -> Mesh:
    """Original king plus independently editable plate, braid, crown and cape detail."""
    if base_builder is None:
        from game.render3d.models import _build_dwarf_king as base_builder
    mesh = base_builder(color, accent)
    accent = accent or shade(color, 0.70)
    steel = shade(color, 1.12)
    gold = (204, 164, 74)  # the existing trim color

    # A shallow gold-edged panel, facing the same local -Y as the original.
    armor = Mesh()
    for sign in (-1, 1):
        x = sign * .15
        # Greave bands and rivets sit on the original foot and shin surfaces.
        for z in (.17, .27, .35):
            _box(armor, .13, .012, .018, shade(steel, .64), x, -.106, z)
        for z in (.19, .31):
            for dx in (-.052, .052):
                _box(armor, .014, .014, .014, gold, x + dx, -.114, z)
        _box(armor, .14, .012, .022, shade(gold, .78), x, -.117, .075)
        # Raised trim and rivets are confined to the gold pauldron.
        x = sign * .30
        for z in (.728, .80):
            _box(armor, .18, .012, .014, shade(gold, .75), x, -.145, z)
        for dx in (-.070, .070):
            _box(armor, .015, .013, .015, shade(gold, 1.16), x + dx, -.153, .757)
        # Stacked gauntlet plates on original arm.
        for z in (.425, .49, .555, .62):
            _box(armor, .125, .012, .014, shade(steel, .66), sign*.36, -.091, z)
    # Breastplate side engraving, deliberately clear of the beard and ruby.
    for sign in (-1, 1):
        x = sign * .21
        _box(armor, .018, .012, .15, shade(gold, .77), x, -.196, .44)
        for z in (.45, .54, .61):
            _box(armor, .035, .014, .016, shade(gold, 1.04), x, -.202, z)
    mesh.add(armor)

    # Plait pattern laid on each existing rectangular beard strand.
    for idx, x in enumerate((-.12, 0., .12)):
        braid = Mesh()
        for j in range(6):
            z = .515 + j * .043
            if z > .76 - idx*.03:
                break
            direction = 1 if j % 2 else -1
            _front_band(braid, x-direction*.034, x+direction*.023, z, z+.028,
                        -.211, .008, (105, 72, 43) if idx % 2 else (135, 95, 56))
            # highlighted braid surface, no geometry beyond the beard outline
            _front_band(braid, x-direction*.030, x+direction*.026, z+.008, z+.036,
                        -.212, .006, (220, 177, 119) if idx != 1 else (179, 131, 79))
        for dx in (-.022, .022):
            _box(braid, .009, .012, .025, shade(gold, .84), x+dx, -.207,
                 .425 - idx*.02)
        mesh.add(braid)

    # A filleted-looking inlay and a pair of small rubies on the crown band.
    crown = Mesh()
    for x in (-.105, .0, .105):
        _box(crown, .018, .012, .028, (154, 35, 43), x, -.177, .999)
        _box(crown, .010, .008, .010, (225, 82, 75), x, -.185, 1.010)
    mesh.add(crown)

    # Rear cape folds sit outside the original rear face rather than being
    # rotated independently; no front/back swap when the model turns.
    cape = Mesh()
    for x in (-.15, -.075, 0., .075, .15):
        _box(cape, .012, .009, .45, shade(accent, .64), x, .250, .315)
        _box(cape, .009, .009, .20, shade(accent, .57), x, .265, .11)
    mesh.add(cape)

    hammer = Mesh()
    # Grip wraps, front hammerhead edge, and tiny corner rivets.
    for z in (.08, .14, .20, .27, .33, .39, .45, .51):
        _box(hammer, .054, .009, .011, (74, 52, 34), .46, -.092, z)
    for z in (.60, .685):
        _box(hammer, .23, .012, .012, shade(gold, .77), .46, -.147, z)
    for x in (.365, .555):
        for z in (.62, .67):
            _box(hammer, .018, .012, .018, shade(gold, 1.08), x, -.154, z)
    mesh.add(hammer)
    return mesh
