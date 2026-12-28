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
    'bolas': '177c3ecd1e999588f8292d845385a526bbb4d0bd8f11c336cebefc677c7c3c79',
    'boomerang': 'd7504181576f3ed891dde182ccb0fb9b82737c6ad8381a54c98baef7bc1151cc',
    'curare_dart': '8e7bc91438e5b9698b3637fb36a6196d01d26179ff30c0fb2efbf57d83cea3e0',
    'dart': '165f655c7b7376c5e5e26af9038baf7f14e3d7877ddf09458642d2d082425cd1',
    'fishing_spear': '3f5de32fca51395d87aeea43422b6d769aa2a8e7848681e87ee239cbb2d07636',
    'force_cube': 'ee5625d8e80094a93213abed5ab1f74d957abf2fab064f9eecf6457ec0e341b2',
    'heavy_boomerang': '4924eaa9c00461258da9ae1569f731faf9566727bc8f608ae360dca259edba0b',
    'incendiary_dart': 'a3550b722b38907e34aae872763d38416f87707d7c839b74437efd01302f7826',
    'javelin': 'e1bbacf0e2fec82f2ee887ebe407d84d1ca1dab380acd730f4895612c0f952ed',
    'shuriken': 'a420cabec7e99b5262ef3c65cfa43852bf29ad8e3bf3eeee63ae90f91e4cbbcf',
    'throwing_club': '7dad2239cfa00b1314d93cd373e2aaa91cd4a8bdbe1d26736e5f15f4ae115bfd',
    'throwing_hammer': '919dce52c92bf9a18b74fc6367e142f01267d49504c462d115f24b67a6a8fec0',
    'throwing_spear': 'f9e5f22aac3380951492d3b25ed4a909d3c01d8c35d0e38518e79b0681588090',
    'throwing_stone': '01a0a7a5f2e478e7484297a02bee2a40052eb409ddce786fea01de904364e343',
    'tipped_dart': 'c14f9156cfa5bab11b504d587bfa3482ddec18f86731dea73e84233df11704f3',
    'trident': 'adfe4587a7ceef0b9edea2148e114b56d4c024cd21d5c5e463dfa92cb4a65709',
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
