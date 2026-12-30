"""Surface facets for the sling stone, plus the source check for thrown weapons.

The 16 thrown weapons are now voxel models (``voxel_weapons_rest``) and carry
their own built-in facets, so no extra decoration is applied to them.  The
sling stone still uses its old builder; its planar quads are subdivided and
recolored here, keeping all original vertices, extents, part IDs, order and
grips.  It adds no floating geometry, no new editable parts and no gameplay
logic.  ``source_mismatches`` reports any later model edit to the test suite,
and ``_decorate`` then leaves the mesh plain.
"""
import hashlib
from dataclasses import replace
from functools import wraps
from game.render3d.geometry import Face, Mesh, shade

_COUNTS = {
    'bolas':72, 'boomerang':44, 'curare_dart':46, 'dart':46,
    'fishing_spear':50, 'force_cube':58, 'heavy_boomerang':57,
    'incendiary_dart':46, 'javelin':38, 'shuriken':72,
    'throwing_club':70, 'throwing_hammer':54, 'throwing_spear':52,
    'throwing_stone':40, 'tipped_dart':46, 'trident':56, 'sling_stone':46,
}

_FINGERPRINTS = {
    'bolas': '73969b1ddcc1cf48961227b17177ce49e528e8c561df2d310be20066814aa439',
    'boomerang': '538c8d2f38bc2edf77d725f66339c7fa076b1258cb820714dbeffd2dfdfddf5b',
    'curare_dart': 'e4907ed08679196639d5adb2535ec16ecb201e6152e327a6b538ebb036800d15',
    'dart': '93b8094ec7259070fef0f9444c95a2fdcfac8a5e509307a71dc90ffbed70af64',
    'fishing_spear': '45b659fd549a3395dfc1f7ac5fc693cb02a7167154f91373d394b044f10aaff6',
    'force_cube': '0c537de637ad804d2d7b9b6a90c72edb9ea39e174e3571233f5f2e50d90ef327',
    'heavy_boomerang': '48c2ae9ba265630756eafc91e1e823ec6432fcc64e5ef1403f2b459dc3a20d8e',
    'incendiary_dart': 'bcad1cde8d72eeaea171791422f1fb1010277899af1af135a05f921308160256',
    'javelin': '44ad219f5337953d1b91c41def3868436939ad4b5d55f0e590ed0ebff3cf72d2',
    'shuriken': '1e4fa1139a0def78927b401cf7e500b2d8ac1555b3179dc62b98d7e257a38bde',
    'throwing_club': '9a6d863f907034b2e55ac3f16eaec40bd434715bc2b73ff7e2893d4b66a6ad78',
    'throwing_hammer': '042653744928dab1b9330405e977bfb5d627717d4f87feb8a85e36cbab6eb16e',
    'throwing_spear': '2343e7df88a20a5caf22a780847f86e9786216777ff4ffbf34f003eb34d7dc15',
    'throwing_stone': '2a9c3b709e4e1f3ab250e9a8a76c7e5c3e369b442652d7e8c242b6894a993ec9',
    'tipped_dart': 'fbd6c7324430eda594ae705cfa43e493988f88197c3476a4cb39e28332fb273b',
    'trident': '575e51ed7c551a4799c7e57702934bd8b4114afd99b208880c1344f09ac7da71',
    'sling_stone': '8d1c894734a715db96803f08ebfd4c986d0b9f5feb258870d9722a84dfabe7a5',
}

# Facet recipes.  The voxel thrown weapons have their facets built into the
# mesh, so only the sling stone (old builder) is subdivided here.
# Selected original triangular stone facets, not extra overlay cubes.
_SPLIT = {}
_STRIP = {}
_PANEL = {}
_CHIPS = {'sling_stone':[0,4,8,12,16,20,24]}


def _mix(a,b,t):
    return tuple(a[k]*(1-t)+b[k]*t for k in range(3))


def _decorate(mesh, key):
    expected = _COUNTS[key]
    # A later model edit must not crash the game.  When the source layout no
    # longer matches the recipe, keep the original mesh and let the revision
    # test report the mismatch instead.
    if len(mesh.faces) != expected or len(mesh.face_parts) != expected:
        return mesh
    split = set(_SPLIT.get(key, ()))
    strip = set(_STRIP.get(key, ()))
    panel = set(_PANEL.get(key, ()))
    chips = set(_CHIPS.get(key, ()))
    if not (split or strip or panel or chips):
        return mesh
    old_faces, old_ids = list(mesh.faces), list(mesh.face_parts)
    faces, ids = [], []
    def emit(indices, color, glow, pid):
        faces.append(Face(tuple(indices), color, glow)); ids.append(pid)
    def point(v):
        mesh.vertices.append(v); return len(mesh.vertices)-1
    for i, (face, pid) in enumerate(zip(old_faces, old_ids)):
        f, c, g = face.indices, face.color, face.glow
        if i in split and len(f) == 4:
            emit((f[0],f[1],f[2]), shade(c,1.14),g,pid)
            emit((f[0],f[2],f[3]), shade(c,0.79),g,pid)
        elif i in strip and len(f) == 4:
            v = [mesh.vertices[j] for j in f]
            # Across the short edge, preserve all original corner positions.
            a,b = point(_mix(v[0],v[3],.34)),point(_mix(v[1],v[2],.34))
            d,e = point(_mix(v[0],v[3],.64)),point(_mix(v[1],v[2],.64))
            emit((f[0],f[1],b,a),c,g,pid)
            emit((a,b,e,d),shade(c,0.70),g,pid)
            emit((d,e,f[2],f[3]),shade(c,1.04),g,pid)
        elif i in panel and len(f) == 4:
            v = [mesh.vertices[j] for j in f]
            # Inner diamond and four boundary pieces share edges, never overlap.
            a,b,d,e = [point(_mix(v[j],v[(j+1)%4],.5)) for j in range(4)]
            emit((f[0],a,e),shade(c,1.14),g,pid)
            emit((a,f[1],b),shade(c,1.04),g,pid)
            emit((b,f[2],d),shade(c,.82),g,pid)
            emit((d,f[3],e),shade(c,.90),g,pid)
            emit((a,b,d,e),shade(c,1.24),g,pid)
        else:
            if i in chips:
                # Stronger alternation makes the tiny bolas weights and club
                # head read as facets even in the small inventory view.
                factor = (0.72 if i % 4 == 0 else 1.24) if key in ('bolas','throwing_club') else (0.82 if i%8==0 else 1.12)
                c=shade(c,factor)
            emit(f,c,g,pid)
    mesh.faces,mesh.face_parts = faces,ids
    if key == 'sling_stone' and mesh.parts and mesh.parts[0].mesh is not None:
        # The projectile's two part records are actually editable. Keep the
        # relative primitive synchronized with the transformed face colors.
        p=mesh.parts[0]; primitive=Mesh(list(p.mesh.vertices),list(p.mesh.faces))
        primitive.face_parts=list(p.mesh.face_parts)
        primitive.faces=[Face(f.indices, shade(f.color,0.82 if i%8==0 else 1.12),f.glow)
                         if i in chips else f for i,f in enumerate(primitive.faces)]
        mesh.parts[0]=replace(p,mesh=primitive)
    return mesh


def source_mismatches(builders, color=(180,160,130)):
    """Return the targets whose base mesh no longer matches the recipe.

    Tests call this so a later model edit is reported, not raised during
    import.  Wrapped builders are unwrapped back to the undecorated source.
    """
    out = {}
    for key, expected in _FINGERPRINTS.items():
        mesh = getattr(builders['item_'+key], '__wrapped__', builders['item_'+key])(color, None)
        data = repr((mesh.vertices,[(f.indices,f.color,f.glow) for f in mesh.faces],
                     mesh.face_parts,[(p.id,p.offset,p.scale,p.rotation,p.color,p.hidden)
                                       for p in mesh.parts])).encode()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            out[key] = (actual, expected)
    return out


def install(builders, thrown, crafted):
    """Wrap the 16 thrown builders and the sling stone; called once.

    The source check lives in tests (``source_mismatches``): a later model
    edit degrades to the plain original mesh instead of stopping the game.
    """
    for key in _COUNTS:
        sprite='item_'+key
        @wraps(builders[sprite])
        def build(color, accent=None, _orig=builders[sprite], _stem=key):
            return _decorate(_orig(color, accent), _stem)
        builders[sprite]=build
        if key != 'sling_stone':
            thrown[key]=build
            crafted[key]=build
