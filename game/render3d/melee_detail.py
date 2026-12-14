"""Isolated melee-only registry decorator. Integrate after _BUILDERS is populated.

This module deliberately works in the existing, post-_fit_height coordinates.
It appends small actual low-poly fittings, never rescales or relocates the base,
and changes no grip, gameplay, renderer, original face, or original part ID.
"""
from game.render3d.geometry import Mesh, box, cylinder

STEMS = ('club', 'cudgel', 'flail', 'mace', 'mage_staff', 'morning_star',
         'quarterstaff', 'spear', 'war_hammer', 'whip')


def _cyl(radius, height, color, z, segments=6):
    return cylinder(radius, height, color, segments=segments, z0=z)


def _details(stem):
    # All dimensions are model units AFTER the original builder's _fit_height.
    # Existing face IDs are preserved. Cudgel's bands belong to the original
    # head part; the nine originally partless meshes retain their old fallback.
    if stem == 'club':
        return [('part_3', _cyl(.064, .022, (150, 146, 140), z, 8))
                for z in (.543, .659)]
    if stem == 'cudgel':
        return [('part_1', _cyl(.0857, .028, (88, 65, 42), z, 8))
                for z in (.415, .658)]
    if stem == 'flail':
        return [('part_0', _cyl(.032, .028, (139, 130, 28), z))
                for z in (.27, .53)]
    if stem == 'mace':
        return [('part_0', _cyl(.033, .028, (122, 88, 46), z))
                for z in (.205, .275)]
    if stem == 'mage_staff':
        return [('part_0', _cyl(.028, .028, (183, 156, 20), .670)),
                ('part_4', _cyl(.035, .028, (150, 120, 60), .795))]
    if stem == 'morning_star':
        return [('part_0', _cyl(.033, .028, (150, 120, 60), z))
                for z in (.36, .48)]
    if stem == 'quarterstaff':
        return [('part_5', _cyl(.0305, .028, (150, 120, 60), z, 8))
                for z in (.43, .53)]
    if stem == 'spear':
        # Raised blade rib: physically proud of the blade on both faces.
        return [('part_4', box(.018, .034, .098, (151, 151, 157), z0=.81))]
    if stem == 'war_hammer':
        # Narrow forged bands bridge the broad front and rear of the head.
        return [('part_3', box(.021, .124, .119, (120, 122, 128), z0=.618)
                 .translated((x, 0, 0))) for x in (-.066, .066)]
    if stem == 'whip':
        return [('part_1', _cyl(.023, .026, (183, 156, 20), z))
                for z in (.064, .182)]
    return []


def _wrap(stem, original):
    def builder(color, accent=None):
        mesh = original(color, accent)
        if stem == 'cudgel':
            # The bands belong to the original head part, part_1: copy its
            # primitive so an override of that part carries them too.  If a
            # later source revision moves the head, skip the bands instead of
            # putting world-space geometry in the wrong local frame.
            head = next((part for part in mesh.parts if part.id == 'part_1'), None)
            if (head is not None and head.mesh is not None
                    and head.offset == (0.0, 0.0, 0.0)
                    and head.scale == (1.0, 1.0, 1.0)
                    and head.rotation == (0.0, 0.0, 0.0)):
                head.mesh = Mesh(list(head.mesh.vertices), list(head.mesh.faces))
                for _pid, detail in _details(stem):
                    head.mesh.add(detail, _record=False)
                    mesh.add(detail, _record=False)
                    mesh.face_parts[-len(detail.faces):] = [head.id] * len(detail.faces)
        else:
            # _fit_height drops parts in the original code. Do not create
            # partial parts metadata, which would break the whole fallback.
            for pid, detail in _details(stem):
                mesh.add(detail, _record=False)
                mesh.face_parts[-len(detail.faces):] = [pid] * len(detail.faces)
        return mesh
    builder.__name__ = 'melee_detail_' + stem
    return builder


def install(models):
    """Wrap the ten melee builders; called once while models.py loads."""
    for stem in STEMS:
        key = 'item_' + stem
        builder = _wrap(stem, models._BUILDERS[key])
        models._BUILDERS[key] = builder
        if stem in models._CRAFTED_WEAPONS:
            models._CRAFTED_WEAPONS[stem] = builder
