"""Isolated draft for the dwarf king and Yog fists.

The first editable parts come from the original builder, unchanged and in the
original order. Surface details are appended in groups. The original builders
can be passed explicitly during integration, also allowing the old geometry
to remain as the medium-distance LOD. No global registry is modified here.
"""
from __future__ import annotations

from game.render3d.geometry import Color, Face, Mesh, box, shade, sphere
from game.render3d.detail_kit import loft, slab


FIST_BASES = {
    "earth": (132, 104, 66),
    "fire": (176, 74, 32),
    "dark": (92, 66, 142),
    "hunger": (146, 50, 70),
}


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


def build_fist(base: Color, kind: str | None = None, *, base_builder=None) -> Mesh:
    """Original fist plus contained surface cues; base is the registry hue.

    kind is explicit in registry wrappers; when omitted, known palette colors
    infer it. Unknown colors use the earth-style markings.
    """
    if base_builder is None:
        from game.render3d.models import _build_fist as base_builder
    if kind is None:
        kind = next((key for key, c in FIST_BASES.items() if tuple(base) == c), "earth")
    if kind not in FIST_BASES:
        raise ValueError("unknown Yog fist kind: " + kind)
    original = base_builder(base)
    mesh = Mesh()
    # Rebuild the palm and four knuckles at their original editor IDs and
    # pivots. Clipped corners and tapered palm planes make the hand read less
    # like one cube without changing its dimensions or colour family.
    palm = loft([(.20,.425,.325),(.31,.47,.36),(.49,.475,.375),
                 (.72,.465,.37),(.87,.435,.35),(.95,.37,.30)],
                base,sides=8,tones=(.82,.94,1.0,1.04,1.08))
    for i, part in enumerate(original.parts):
        geometry = part.mesh
        if i == 0:
            geometry = palm
        elif 1 <= i <= 4:
            geometry = slab((0,0,.28),.19,.20,.24,shade(base,1.18),bevel=.04)
        elif i == 5:
            geometry = slab((0,0,.49),.20,.22,.30,shade(base,.8),bevel=.04)
        mesh.add(geometry, offset=part.offset, scale=part.scale)

    # Four articulated, flat facets over the original forward knuckle boxes.
    knuckles = Mesh()
    for i in range(4):
        x = -.30 + i*.20
        _box(knuckles, .145, .012, .025, shade(base, .74), x, -.506, .22)
        _box(knuckles, .145, .012, .018, shade(base, 1.30), x, -.506, .34)
        _box(knuckles, .018, .014, .065, shade(base, .88), x-.060, -.510, .25)
        _box(knuckles, .018, .014, .065, shade(base, .88), x+.060, -.510, .25)
    mesh.add(knuckles)

    # Fist back: shallow strokes on the existing top and front faces. Each
    # element has its own restrained visual language without extra silhouette.
    detail = Mesh()
    if kind == "earth":
        tone = shade(base, .61)
        lines = [(-.39,-.19,-.15,.04), (-.15,.04,-.25,.22),
                 (-.15,.04,.04,.17), (.05,.16,.27,.28),
                 (.28,-.27,.17,-.09)]
    elif kind == "fire":
        tone = (244, 151, 54)
        lines = [(-.38,-.25,-.27,-.10), (-.27,-.10,-.32,.07),
                 (-.05,-.30,.05,-.10), (.05,-.10,-.01,.08),
                 (.22,-.25,.31,-.07), (.31,-.07,.24,.10)]
    elif kind == "dark":
        tone = shade(base, .55)
        lines = [(-.36,-.20,-.14,.05), (-.29,-.23,-.08,.01),
                 (-.01,-.22,.18,.02), (.06,-.24,.25,0),
                 (.23,.05,.39,.24)]
    else:  # hunger: furrowed flesh, not a new mouth or teeth
        tone = shade(base, .57)
        lines = [(-.37,-.18,-.15,-.05), (-.36,-.08,-.15,.05),
                 (-.05,-.20,.14,-.08), (-.04,-.08,.15,.04),
                 (.20,-.12,.39,.02), (.20,-.02,.37,.12)]
    for x0,y0,x1,y1 in lines:
        # Keep the pattern inside the smaller flat top of the tapered palm.
        x0,y0,x1,y1=(v*.62 for v in (x0,y0,x1,y1))
        dx,dy=x1-x0,y1-y0
        length=(dx*dx+dy*dy)**.5 or 1
        wx,wy=-dy/length*.008,dx/length*.008
        _flat(detail, [(x0-wx,y0-wy,.951),(x1-wx,y1-wy,.951),
                       (x1+wx,y1+wy,.951),(x0+wx,y0+wy,.951)], tone)
    mesh.add(detail)

    # One facet belongs to the existing side thumb; the original pale sphere
    # is left untouched rather than inventing an eye or another object.
    thumb = Mesh()
    _box(thumb,.008,.15,.018,shade(base,1.13),.583,0.,.48)
    mesh.add(thumb)
    return mesh


def build_fist_earth(color: Color, accent: Color | None = None, *, base_builder=None) -> Mesh:
    return build_fist(FIST_BASES['earth'], 'earth', base_builder=base_builder)


def build_fist_fire(color: Color, accent: Color | None = None, *, base_builder=None) -> Mesh:
    return build_fist(FIST_BASES['fire'], 'fire', base_builder=base_builder)


def build_fist_dark(color: Color, accent: Color | None = None, *, base_builder=None) -> Mesh:
    return build_fist(FIST_BASES['dark'], 'dark', base_builder=base_builder)


def build_fist_hunger(color: Color, accent: Color | None = None, *, base_builder=None) -> Mesh:
    return build_fist(FIST_BASES['hunger'], 'hunger', base_builder=base_builder)
