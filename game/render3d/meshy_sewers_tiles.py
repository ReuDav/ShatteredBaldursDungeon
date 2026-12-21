"""Isolated sewer floor/sludge candidates; not registered with the game.

Coordinates follow the game's Mesh: X/Y horizontal, +Z up; one tile is 1x1.
build_tile(kind, variant) returns the game's native Mesh/Face representation.
The GLB previews are triangulated for viewing; their triangle counts are not the
same as the native renderer's polygon/Face counts. Do not install automatically.
"""
from __future__ import annotations

import math
from game.render3d.geometry import Face, Mesh

BASE = (43, 44, 41)
STONES = ((77, 77, 72), (82, 82, 76), (72, 73, 68), (86, 86, 78),
          (77, 78, 71), (70, 72, 68), (80, 80, 74), (75, 76, 71), (84, 83, 76))
MOSS = (91, 98, 33)
MOSS_DARK = (67, 73, 31)
MOSS_LIGHT = (119, 125, 41)


def _face(mesh: Mesh, points, color):
    start = len(mesh.vertices)
    mesh.vertices.extend(points)
    mesh.faces.append(Face(tuple(range(start, start + len(points))), color))


def _stone(mesh: Mesh, x0, x1, y0, y1, idx):
    # Four visible vertical courses, four chamfered perimeter strips, one top.
    # The edge remains flush with the common tile boundary; only internal
    # stone faces are chamfered. The dark grout surface is just below them.
    base = STONES[idx % len(STONES)]
    z0, z1, z2 = -.021, -.007, 0.0
    bevel = min(.012, (x1-x0)/8, (y1-y0)/8)
    o = [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]
    inn = [(x0+bevel,y0+bevel), (x1-bevel,y0+bevel),
           (x1-bevel,y1-bevel), (x0+bevel,y1-bevel)]
    def tone(mult): return tuple(max(0,min(255,round(c*mult))) for c in base)
    for i in range(4):
        j = (i+1)%4
        _face(mesh, [(o[i][0],o[i][1],z0), (o[j][0],o[j][1],z0),
                     (o[j][0],o[j][1],z1), (o[i][0],o[i][1],z1)], tone((.72,.80,.83,.76)[i]))
        _face(mesh, [(o[i][0],o[i][1],z1), (o[j][0],o[j][1],z1),
                     (inn[j][0],inn[j][1],z2), (inn[i][0],inn[i][1],z2)], tone((.91,.94,1.02,.88)[i]))
    _face(mesh, [(x,y,z2) for x,y in inn], base)
    # Two irregular, low-contrast stone wear facets, kept well inside each
    # slab so neighbouring tiles still join at their common perimeter.
    width, depth = x1-x0, y1-y0
    px=x0+width*(.23 + .09*(idx%3))
    py=y0+depth*(.28 + .11*(idx%2))
    sx=min(.045,width*.12); sy=min(.026,depth*.08)
    _face(mesh, [(px-sx,py-sy,z2+.00015),(px+sx*.8,py-sy*.5,z2+.00015),
                 (px+sx,py+sy*.35,z2+.00015),(px-sx*.6,py+sy,z2+.00015)], tone(.91))
    qx=x0+width*(.70 - .04*(idx%2)); qy=y0+depth*(.72 - .08*(idx%3))
    _face(mesh, [(qx-sx*.55,qy-sy*.45,z2+.00017),(qx+sx*.55,qy-sy*.65,z2+.00017),
                 (qx+sx*.35,qy+sy*.65,z2+.00017),(qx-sx*.65,qy+sy*.4,z2+.00017)], tone(1.06))


def _poly(mesh, pts, color, z):
    _face(mesh, [(x,y,z) for x,y in pts], color)


def _pool(mesh, cx, cy, rx, ry, variant, z=.0025):
    n = 12
    points = []
    for i in range(n):
        a = math.tau*i/n
        r = (1, .84, .96, .79, 1.04, .86, .95, .8, 1.05, .85, .95, .83)[(i+variant)%n]
        points.append((cx + rx*r*math.cos(a), cy + ry*r*math.sin(a)))
    # Distinct beveled dark edge and olive pool, as actual native polygons.
    for i in range(n):
        j=(i+1)%n
        p,q=points[i],points[j]
        pi=(cx+(p[0]-cx)*.83, cy+(p[1]-cy)*.83)
        qi=(cx+(q[0]-cx)*.83, cy+(q[1]-cy)*.83)
        _face(mesh, [(p[0],p[1],z), (q[0],q[1],z), (qi[0],qi[1],z+.001), (pi[0],pi[1],z+.001)], MOSS_DARK)
        _face(mesh, [(cx,cy,z+.001), (pi[0],pi[1],z+.001), (qi[0],qi[1],z+.001)], MOSS)


def _bubble(mesh, cx, cy, r, height):
    n=7
    low=[(cx+r*math.cos(math.tau*i/n),cy+r*math.sin(math.tau*i/n),.004) for i in range(n)]
    high=[(cx+r*.62*math.cos(math.tau*i/n),cy+r*.62*math.sin(math.tau*i/n),.004+height) for i in range(n)]
    for i in range(n):
        j=(i+1)%n
        _face(mesh,[low[i],low[j],high[j],high[i]], MOSS_LIGHT if i<3 else MOSS)
        _face(mesh,[high[i],high[j],(cx,cy,.004+height*1.07)],MOSS_LIGHT)


def build_tile(kind: str, variant: int) -> Mesh:
    if kind not in ('floor', 'sludge') or variant not in (1, 2, 3):
        raise ValueError('kind must be floor or sludge; variant must be 1, 2, or 3')
    m = Mesh()
    # Staggered individual stones; outer dimensions always exactly one tile.
    # Grout is built only inside the real gaps; a large underneath quad caused
    # visible overdraw with the game's painter-sorted software renderer.
    rows = {
        1: ((-.50,-.19,.11,.50),(-.50,-.05,.50),(-.50,-.28,.08,.50)),
        2: ((-.50,-.09,.50),(-.50,-.23,.17,.50),(-.50,.02,.50)),
        3: ((-.50,-.27,.13,.50),(-.50,-.10,.23,.50),(-.50,.10,.50)),
    }[variant]
    ys = (-.50,-.17,.18,.50)
    gap=.012
    for y in ys[1:-1]:
        _poly(m,[(-.5,y-gap),(.5,y-gap),(.5,y+gap),(-.5,y+gap)],BASE,-.0215)
    for row,cuts in enumerate(rows):
        low=ys[row]+(gap if row else 0)
        high=ys[row+1]-(gap if row<2 else 0)
        for x in cuts[1:-1]:
            _poly(m,[(x-gap,low),(x+gap,low),(x+gap,high),(x-gap,high)],BASE,-.0215)
    for row, cuts in enumerate(rows):
        for col in range(len(cuts)-1):
            x0,x1=cuts[col],cuts[col+1]
            y0,y1=ys[row],ys[row+1]
            gap=.012
            x0 += gap if x0>-.5 else 0
            x1 -= gap if x1<.5 else 0
            y0 += gap if y0>-.5 else 0
            y1 -= gap if y1<.5 else 0
            _stone(m,x0,x1,y0,y1,variant*3+row*4+col)
    if kind == 'sludge':
        if variant == 1:
            # A narrow seep follows joints, with two little moss stains.
            _poly(m,[(-.45,-.175),(.05,-.175),(.06,-.148),(-.45,-.153)],MOSS_DARK,.0014)
            _poly(m,[(-.24,-.17),(-.205,-.17),(-.20,.17),(-.225,.17)],MOSS,.0016)
            _pool(m,.24,.02,.070,.040,1)
            _pool(m,-.31,.30,.050,.032,2)
        elif variant == 2:
            _pool(m,.015,-.01,.33,.235,2)
            _pool(m,-.27,.27,.080,.050,1)
            _bubble(m,-.06,.00,.042,.027)
            _bubble(m,.13,.08,.027,.018)
            _bubble(m,.04,-.10,.020,.014)
        else:
            _pool(m,.00,.00,.40,.36,3)
            _pool(m,-.32,-.26,.12,.09,1)
            _pool(m,.31,.22,.10,.08,2)
            _bubble(m,-.12,.02,.045,.025)
            _bubble(m,.16,-.12,.032,.019)
            _bubble(m,.14,.15,.024,.015)
            _poly(m,[(-.34,.25),(-.22,.30),(-.14,.29),(-.18,.24)],MOSS_LIGHT,.004)
    return m
