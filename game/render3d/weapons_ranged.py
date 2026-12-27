"""Surface bands for twelve ranged/compact weapons.

models.py calls ``install`` at the end of its module, after the registries and
``build_weapon_in_hand`` exist.  Only the named entries and the bow-in-hand
path change; original vertices, silhouettes, part IDs, grips and palettes stay
as they were.  Detail is flat-shaded bands inside existing faces, not extra
overlapping polygons.
"""
from game.render3d.geometry import Face, shade

BOWS = frozenset(('bow', 'shortbow', 'longbow', 'composite_longbow'))
TARGETS = BOWS | frozenset(('crossbow', 'light_crossbow', 'heavy_crossbow',
    'sling', 'knuckleduster', 'stone_gauntlet', 'pickaxe', 'wand'))

# (face part ID, minimum fractional weapon height, band intervals, dark tone)
# Each pair of cuts forms a real, colored quad strip, sharing the old plane.
STYLES = {
    'bow': ('part_0', .10, ((.30,.39),(.57,.66)), .66),
    'shortbow': ('part_0', .10, ((.30,.39),(.57,.66)), .66),
    'longbow': ('part_0', .10, ((.30,.39),(.57,.66)), .66),
    'composite_longbow': ('part_0', .10, ((.30,.39),(.57,.66)), .66),
    'crossbow': ('part_1', .48, ((.17,.22),(.32,.37)), .62),
    'light_crossbow': ('part_1', .48, ((.17,.22),(.32,.37)), .62),
    'heavy_crossbow': ('part_1', .48, ((.17,.22),(.32,.37)), .62),
    'sling': ('part_0', .25, ((.27,.36),(.58,.67)), .65),
    'knuckleduster': ('part_0', .20, ((.35,.48),), .60),
    'stone_gauntlet': ('part_0', .20, ((.35,.48),), .65),
    'pickaxe': ('part_0', .50, ((.055,.075),(.16,.18),(.27,.29)), .68),
    'wand': ('part_0', .50, ((.08,.13),(.20,.25),(.70,.73)), .68),
}

def _clip(poly, z, keep_above):
    """Clip a convex polygon with a horizontal plane, retaining winding."""
    out = []
    for a,b in zip(poly,poly[1:] + poly[:1]):
        ina = a[2] >= z - 1e-10 if keep_above else a[2] <= z + 1e-10
        inb = b[2] >= z - 1e-10 if keep_above else b[2] <= z + 1e-10
        if ina != inb:
            t = (z-a[2]) / (b[2]-a[2])
            out.append(tuple(a[i]+(b[i]-a[i])*t for i in range(3)))
        if inb: out.append(b)
    clean=[]
    for v in out:
        if not clean or sum((v[i]-clean[-1][i])**2 for i in range(3)) > 1e-20: clean.append(v)
    if len(clean)>1 and sum((clean[0][i]-clean[-1][i])**2 for i in range(3)) < 1e-20: clean.pop()
    return clean

def _refine(mesh, style, full_height, forced_pid=None):
    part, min_height, bands, tone = style
    new_faces=[]; new_ids=[]
    ids=mesh.face_parts if len(mesh.face_parts)==len(mesh.faces) else ['']*len(mesh.faces)
    for face,pid in zip(mesh.faces,ids):
        poly=[mesh.vertices[i] for i in face.indices]
        z0=min(v[2] for v in poly); z1=max(v[2] for v in poly)
        if (forced_pid or pid) != part or len(poly)!=4 or z1-z0 < min_height*full_height:
            new_faces.append(face);new_ids.append(pid);continue
        cuts=[0.0]+[v for band in bands for v in band]+[1.0]
        for lo,hi in zip(cuts,cuts[1:]):
            lo_z=z0+(z1-z0)*lo; hi_z=z0+(z1-z0)*hi
            piece=_clip(_clip(poly,lo_z,True),hi_z,False)
            if len(piece)<3: continue
            indices=[]
            for v in piece:
                indices.append(len(mesh.vertices));mesh.vertices.append(v)
            dark=any(a <= (lo+hi)*0.5 <= b for a,b in bands)
            new_faces.append(Face(tuple(indices),shade(face.color,tone) if dark else face.color,face.glow))
            new_ids.append(pid)
    mesh.faces=new_faces; mesh.face_parts=new_ids
    return mesh

def decorate(stem, mesh):
    """Refine the freshly built mesh without adding or renaming editor parts."""
    style=STYLES[stem]
    height=max(v[2] for v in mesh.vertices)-min(v[2] for v in mesh.vertices)
    # Wand is the sole target with recorded parts: update the corresponding
    # primitive as well, so editor/override reconstruction retains the bands.
    for part in mesh.parts:
        if part.id == style[0] and part.mesh is not None:
            _refine(part.mesh,style,height,forced_pid=part.id)
    _refine(mesh,style,height)
    if stem in BOWS:
        # A pair of lighter laminated limb wraps remains visible when the
        # palm obscures the central serving. Composite limb IDs differ.
        lower = 'part_19' if stem == 'composite_longbow' else 'part_14'
        for pid in ('part_4', lower):
            _refine(mesh, (pid,.05,((.30,.70),),1.45), height)
    return mesh

def install(models):
    """Wrap the twelve builders and the bow-in-hand path; called once."""
    for stem in TARGETS:
        key='item_'+stem
        original=models._BUILDERS[key]
        def builder(color, accent=None, _orig=original, _stem=stem):
            return decorate(_stem, _orig(color,accent))
        models._BUILDERS[key]=builder
        # The crafted registry is also a public source of builder identities.
        if stem in models._CRAFTED_WEAPONS:
            models._CRAFTED_WEAPONS[stem]=builder
    original_hand=models.build_weapon_in_hand
    def weapon_in_hand(weapon_key,color):
        stem,_ = models.split_upgrade(str(weapon_key))
        if stem not in BOWS:
            return original_hand(weapon_key,color)
        key=(str(weapon_key),tuple(color))
        cached=models._HAND_CACHE.get(key)
        if cached is not None: return cached
        bow=(models._bow_mesh() if stem=='bow' else models._bow_mesh(**models._BOW_SPECS[stem]))
        mesh=decorate(stem,bow).scaled(.62)
        # The palm closes on the middle of the riser: equal limbs above and below.
        heights=[v[2] for v in mesh.vertices]
        mesh=mesh.translated((0.0,0.0,-(min(heights)+max(heights))/2))
        models._HAND_CACHE[key]=mesh
        return mesh
    models.build_weapon_in_hand=weapon_in_hand
