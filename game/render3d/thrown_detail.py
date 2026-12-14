"""Isolated thrown-weapon surface-facet draft; integration hook in README.

Subdivides selected existing planar quads and recolors selected facets, keeping
all original vertices, exact extents, part IDs, order, orientation and grips.
It adds no floating geometry, no new editable parts, and no gameplay logic.
The explicit face indices are intentionally checked against the source revision.
"""
import hashlib
from dataclasses import replace
from functools import wraps
from game.render3d.geometry import Face, Mesh, shade

_COUNTS = {
    'bolas':119, 'boomerang':50, 'curare_dart':72, 'dart':51,
    'fishing_spear':62, 'force_cube':55, 'heavy_boomerang':70,
    'incendiary_dart':72, 'javelin':66, 'shuriken':70,
    'throwing_club':91, 'throwing_hammer':55, 'throwing_spear':57,
    'throwing_stone':64, 'tipped_dart':72, 'trident':85, 'sling_stone':46,
}

_FINGERPRINTS = {
    'bolas': 'b93ae4c2b77b43964f15039be2d1d5f50c411b6072e6ed0a22dfe68d39063701',
    'boomerang': '8d05b3996cfdf62f5b137d7fe83a2c8f8dea9aa5795fe8d9d266477d8192f003',
    'curare_dart': 'e16b4226213eab363eada5caf18d872bacb603faef76574ba4e076a3a3d05702',
    'dart': '0f00b8e0b6dbf1a8613d710556b1b83332cc053876efa61417f9ec4b28bd454e',
    'fishing_spear': '5ab54e714e12393b4fbe14e2794ecd3a4be6a783d0b0b1d831b31cce9ee96a0c',
    'force_cube': '90cd15b66da9db0c06f1995cad0e84dfad8b45b055e3511209cb40625efcc8b0',
    'heavy_boomerang': '6ad723558f4cd2a60be98f968082b370cd2c72e5b02ab78ed5d079856a0e67b9',
    'incendiary_dart': 'd09983847fbca54a5598096202739d04cca44c4f05ac03f479f74edd639d0848',
    'javelin': '8488ab5825bc3f7304c7adb68d0a5f5da80abd1803e4f8056557d31617e3dd08',
    'shuriken': '074c95bbfe3964aa05641f389ab1bade969f981fcc9c5972e2d8012a49da994b',
    'throwing_club': '93acc89bf2dd8f59fa9dd0aca24420a2bcb679317ab23503c3198d9a31f13ce0',
    'throwing_hammer': '99ac02e87e53dae27a7410f7a1603e3b5673a1b095968cbf52e6a0947e150faf',
    'throwing_spear': '492d3593ec05802b7102af80737fcb0e67440e1d4e69652761ff6b6c208468f3',
    'throwing_stone': '27dc8db79a15af3381515a5b6b56abd4698be350e17410871f88cd8a4baf9b9c',
    'tipped_dart': 'fdd29371eb9abd8a9a8e04c5728ad27315eaf3adc612b0f24d7efca5b8ae3c93',
    'trident': '7596060948512d225c3650723b0e19a04ff34d3e627553999e80116347b0a13d',
    'sling_stone': '8d1c894734a715db96803f08ebfd4c986d0b9f5feb258870d9722a84dfabe7a5',
}

# Model-specific original face indices: opposite broad faces of each feature.
# A diagonal facet creates a readable ridge without changing the silhouette.
_SPLIT = {
    'boomerang': [1,3,21,23],
    'heavy_boomerang': [1,3,21,23],
    'dart': [38,40,43,45,48,50],
    'curare_dart': [59,61,64,66,69,71],
    'incendiary_dart': [59,61,64,66,69,71],
    'tipped_dart': [59,61,64,66,69,71],
    'fishing_spear': [44,46,49,51,54,56],
    'throwing_spear': [44,46],
    'javelin': [53,55],
    'trident': [44,46,58,60,72,74],
    'shuriken': [10,25,40,55],
    'throwing_hammer': [31,33,36,38,41,43],
}
# Broad top faces of the two carved boomerang arms, plus the three cords.
_STRIP = {'boomerang':[0,20], 'heavy_boomerang':[0,20], 'bolas':[26,57,88],
          'javelin':[0,2,4,6,8,10,12], 'throwing_spear':[0,2,4,6,8,10,12]}
# Four sides of the dark body; the inset diamond is a flush tessellation.
_PANEL = {'force_cube':[1,2,3,4]}
# Selected original triangular stone facets, not extra overlay cubes.
_CHIPS = {'bolas': [i for start in (31,62,93) for i in range(start,start+21)],
          'throwing_club': list(range(30,62)),
          'throwing_stone':[0,4,8,12,16,20,24,28,32,36],
          'sling_stone':[0,4,8,12,16,20,24]}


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


def _mesh_fingerprint(mesh):
    data=repr((mesh.vertices,[(f.indices,f.color,f.glow) for f in mesh.faces],
               mesh.face_parts,[(p.id,p.offset,p.scale,p.rotation,p.color,p.hidden)
                                 for p in mesh.parts])).encode()
    return hashlib.sha256(data).hexdigest()


def source_mismatches(builders, color=(180,160,130)):
    """Return the targets whose base mesh no longer matches the recipe.

    Tests call this so a later model edit is reported, not raised during
    import.  Wrapped builders are unwrapped back to the undecorated source.
    """
    out = {}
    for key, expected in _FINGERPRINTS.items():
        builder = builders.get('item_'+key)
        if builder is None:
            out[key] = ('missing builder', expected)
            continue
        actual = _mesh_fingerprint(getattr(builder, '__wrapped__', builder)(color, None))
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
