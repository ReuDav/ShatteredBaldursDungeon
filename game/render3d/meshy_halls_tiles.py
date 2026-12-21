"""Demon Halls tile candidates, NOT registered with the game.

build_tile('wall'|'floor', 1|2|3) returns native game Mesh / Face objects.
Coordinates: X/Y horizontal, Z up. Origin is centered in each tile; a wall
spans z=0..1.368 and a floor spans z=-.025..0. Boundary pattern and heights
are identical for all variants. No external textures or runtime dependencies.
"""
from __future__ import annotations
from game.render3d.geometry import Mesh, Face

WALL_HEIGHT = 1.368
# Pixel-reference palette, with small neighboring tones for facet legibility.
RIB = (162, 148, 125)
RIB_DARK = (141, 122, 107)
PANEL = (102, 83, 76)
PANEL_LIGHT = (108, 87, 79)
RECESS = (89, 72, 71)
FLOOR_BASE = (46, 31, 31)
FLOOR_DARK = (26, 17, 17)
FLOOR_RED = (57, 31, 31)
FLOOR_LIGHT = (57, 41, 41)


def face(m, points, color):
    i = len(m.vertices)
    m.vertices.extend(tuple(float(v) for v in p) for p in points)
    m.faces.append(Face(tuple(range(i, i + len(points))), color))


def _wall(variant):
    m = Mesh()
    # Two repeatable bays per side. The end strips stay identical in all
    # variants, including around corners. This is a stepped surface, not a
    # hidden base box with coincident decorative faces.
    xs = [-.5,-.4375,-.375,-.3125,-.25,-.1875,-.125,-.0625,0,
          .0625,.125,.1875,.25,.3125,.375,.4375,.5]
    zs = [0,.07,.14,.235,.47,.685,.90,1.10,1.21,1.30,1.368]
    rows = len(zs)-1; cols = len(xs)-1
    # (inset from the outer tile plane, color): edge bands and caps are shared.
    def cell(c, r):
        band = c % 8
        z = (zs[r]+zs[r+1])/2
        if r == 0: return (0, RIB_DARK)
        if r == 1: return (0, RIB)
        if r == rows-1: return (0, PANEL_LIGHT)
        if r == rows-2:
            return (0, RIB if band in (0,1,6,7) else RECESS)
        if band in (0,7): return (0, RIB)
        if band in (1,6): return (.012, RECESS)
        if band in (2,5): return (.024, PANEL)
        # The two halves of the recessed panel form meaningful tonal or depth
        # changes rather than simply subdividing a coplanar wall to reach 50.
        if variant == 1:
            return (.024, PANEL_LIGHT if r in (3,4,5,6) else PANEL)
        if variant == 2:
            return (.029 if r in (3,4,5,6) else .024,
                    PANEL_LIGHT if band == 3 and r in (3,4,5,6) else PANEL)
        return (.035 if r in (4,5) else .024,
                RECESS if r in (4,5) else PANEL_LIGHT)
    grid = [[cell(c,r) for c in range(cols)] for r in range(rows)]
    # Map local u,z,inset to each exposed cardinal side. All four are facing
    # outward with +u cross +z = outward normal.
    for nx,ny,tx,ty in ((0,-1,1,0),(1,0,0,1),(0,1,-1,0),(-1,0,0,-1)):
        def p(u,z,d): return (nx*(.5-d)+tx*u, ny*(.5-d)+ty*u, z)
        # Merge adjacent equal cells into maximal rectangles: native faces are
        # visible panel / color regions, not uniform arbitrary tessellation.
        used = set()
        for r in range(rows):
            for c in range(cols):
                if (r,c) in used: continue
                val = grid[r][c]; cc = c+1
                while cc < cols and (r,cc) not in used and grid[r][cc] == val: cc += 1
                rr = r+1
                while rr < rows and all((rr,k) not in used and grid[rr][k] == val for k in range(c,cc)): rr += 1
                for y in range(r,rr):
                    for x in range(c,cc): used.add((y,x))
                d,color=val
                face(m,[p(xs[c],zs[r],d),p(xs[cc],zs[r],d),p(xs[cc],zs[rr],d),p(xs[c],zs[rr],d)],color)
        # Visible sidewalls where two adjacent recess depths differ.
        for r in range(rows):
            for c in range(cols-1):
                d1,d2=grid[r][c][0],grid[r][c+1][0]
                if d1 == d2: continue
                pts=[p(xs[c+1],zs[r],d1),p(xs[c+1],zs[r],d2),p(xs[c+1],zs[r+1],d2),p(xs[c+1],zs[r+1],d1)]
                if d2 < d1: pts.reverse()
                face(m,pts,RIB_DARK if min(d1,d2)==0 else RECESS)
        for r in range(rows-1):
            for c in range(cols):
                d1,d2=grid[r][c][0],grid[r+1][c][0]
                if d1 == d2: continue
                pts=[p(xs[c],zs[r+1],d1),p(xs[c+1],zs[r+1],d1),p(xs[c+1],zs[r+1],d2),p(xs[c],zs[r+1],d2)]
                if d2 < d1: pts.reverse()
                face(m,pts,RECESS)
    face(m,[(-.5,-.5,WALL_HEIGHT),(.5,-.5,WALL_HEIGHT),(.5,.5,WALL_HEIGHT),(-.5,.5,WALL_HEIGHT)],RECESS)
    return m


def _floor(variant):
    m=Mesh()
    # 2x2 octagonal slabs. Every cell uses the SAME outer octagon, grout and
    # heights, so even unlike variants can meet at any edge without steps.
    # Only inner bevel width and internal stone tones vary.
    for row in range(2):
        for col in range(2):
            x0=-.5+col*.5; y0=-.5+row*.5; x1=x0+.5; y1=y0+.5
            pad=.012; cut=.108
            outer=[(x0+cut,y0+pad),(x1-cut,y0+pad),(x1-pad,y0+cut),(x1-pad,y1-cut),
                   (x1-cut,y1-pad),(x0+cut,y1-pad),(x0+pad,y1-cut),(x0+pad,y0+cut)]
            boundary=[(x0+cut,y0),(x1-cut,y0),(x1,y0+cut),(x1,y1-cut),
                      (x1-cut,y1),(x0+cut,y1),(x0,y1-cut),(x0,y0+cut)]
            corners={1:(x1,y0),3:(x1,y1),5:(x0,y1),7:(x0,y0)}
            # A non-overlapping grout apron between octagon and cell edges.
            # Corners are pentagons; all these polygons are convex.
            for i in range(8):
                j=(i+1)%8
                # Raise only the shared tile boundary to z=0, making a
                # seamless junction to a neighbouring floor OR wall. The
                # inner grout stays recessed. Split corner aprons into planar
                # triangles because their raised outer corner is not coplanar.
                pts=[(*outer[i],-.025),(*boundary[i],0)]
                if i in corners: pts.append((*corners[i],0))
                pts += [(*boundary[j],0),(*outer[j],-.025)]
                if i in corners:
                    for k in range(1,len(pts)-1): face(m,[pts[0],pts[k],pts[k+1]],FLOOR_DARK)
                else:
                    face(m,pts,FLOOR_DARK)
            cx=(x0+x1)/2; cy=(y0+y1)/2
            factor=(.91,.86,.93)[variant-1]
            inner=[(cx+(x-cx)*factor,cy+(y-cy)*factor) for x,y in outer]
            for i in range(8):
                j=(i+1)%8
                p,q=outer[i],outer[j]; a,b=inner[i],inner[j]
                face(m,[(p[0],p[1],-.025),(q[0],q[1],-.025),(q[0],q[1],-.012),(p[0],p[1],-.012)],FLOOR_RED if i in (0,1,2) else FLOOR_DARK)
                face(m,[(p[0],p[1],-.012),(q[0],q[1],-.012),(b[0],b[1],0),(a[0],a[1],0)],FLOOR_LIGHT if i in (0,1,2) else FLOOR_RED)
            tone=[FLOOR_BASE,FLOOR_RED,FLOOR_LIGHT][(row*2+col+variant-1)%3]
            if variant == 1:
                face(m,[(x,y,0) for x,y in inner],tone)
            elif variant == 2:
                # One integrated narrow band in the top surface, not a decal.
                # Center fan gives subtly alternating angular facet colors.
                for i in range(8):
                    j=(i+1)%8
                    face(m,[(cx,cy,0),(inner[i][0],inner[i][1],0),(inner[j][0],inner[j][1],0)], tone if i in (0,1,2,3,4,5) else FLOOR_BASE)
            else:
                for i in range(8):
                    j=(i+1)%8
                    face(m,[(cx,cy,0),(inner[i][0],inner[i][1],0),(inner[j][0],inner[j][1],0)], FLOOR_BASE if i in (2,3,4,5) else tone)
    return m


def build_tile(kind: str, variant: int) -> Mesh:
    if kind not in ('wall','floor') or variant not in (1,2,3):
        raise ValueError('kind must be wall/floor; variant must be 1, 2, or 3')
    return _wall(variant) if kind == 'wall' else _floor(variant)
