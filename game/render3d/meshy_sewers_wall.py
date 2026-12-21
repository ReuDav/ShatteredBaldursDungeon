"""Isolated sewer wall and river-surface candidates; not installed.

Game coordinates: X/Y horizontal, Z up, one cell is 1x1. The wall spans
z=0..1.368; the river is a continuous level surface at z=0. Each full
variant has at least 50 native Face records. All geometry is untextured,
colored per face, as required by the game's renderer.
"""
from __future__ import annotations

import math
from game.render3d.geometry import Mesh, Face

WALL_HEIGHT=1.368
GROUT=(39,43,39)
STONE=((88,94,88),(95,101,94),(82,89,82),(101,106,99),
       (91,98,90),(85,92,84),(98,104,95),(89,96,89))
WATER=(41,99,80)
WATER_PERIOD=3.0


def water_shade_factor(x:float, y:float, seconds:float)->float:
    """Continuous world-space current. Adjacent tiles share one wave phase.

    Multiply the renderer's already-lit water face color by this per frame.
    The fixed mesh alone is not an animated GLB; a runtime hook is required.
    """
    phase=math.tau*seconds/WATER_PERIOD
    return (1.0 + .12*math.sin(math.tau*(.65*x+.22*y)-phase)
            + .045*math.sin(math.tau*(.18*x-.78*y)-2*phase))


def _face(m, points, color):
    n=len(m.vertices);m.vertices.extend(points)
    m.faces.append(Face(tuple(range(n,n+len(points))),color))


def _rect(m, side, a,b,z0,z1,color):
    # Increasing u is oriented so each face points away from the solid wall.
    def p(u,z):
        return ((u,-.5,z) if side==0 else (-u,.5,z) if side==1 else
                (.5,u,z) if side==2 else (-.5,-u,z))
    _face(m,[p(a,z0),p(b,z0),p(b,z1),p(a,z1)],color)


def build_wall(variant:int)->Mesh:
    if variant not in (1,2,3): raise ValueError('variant must be 1..3')
    m=Mesh(); levels=tuple(WALL_HEIGHT*i/5 for i in range(6)); gap=.007
    for side in range(4):
        for zi in levels[1:-1]:
            _rect(m,side,-.5,.5,zi-gap,zi+gap,GROUT)
        for row in range(5):
            # The extra-short bricks in one course provide natural masonry
            # variation; even a single exposed side contains 51 native faces.
            cutsets=((-0.5,-0.32,-0.10,0.10,0.31,0.5),
                     (-0.5,-0.27,-0.08,0.14,0.32,0.5),
                     (-0.5,-0.29,-0.13,0.08,0.29,0.5),
                     (-0.5,-0.34,-0.19,-0.02,0.15,0.32,0.5))
            cuts=cutsets[3] if row==(variant+side)%5 else cutsets[(row+variant+side)%3]
            count=len(cuts)-1
            bottom=levels[row]+(gap if row else 0.)
            top=levels[row+1]-(gap if row<4 else 0.)
            for c in cuts[1:-1]:
                _rect(m,side,c-gap,c+gap,bottom,top,GROUT)
            for c in range(count):
                lo=cuts[c]+(gap if c else 0.)
                hi=cuts[c+1]-(gap if c<count-1 else 0.)
                color=STONE[(row*5+c*3+variant*2+side)%len(STONE)]
                _rect(m,side,lo,hi,bottom,top,color)
    # Closed upper plane subdivided into differently toned stones. Faces are
    # non-overlapping, unlike a paint layer over an underlying whole quad.
    for j in range(2):
        for i in range(2):
            x0=-.5+i*.5; y0=-.5+j*.5
            _face(m,[(x0,y0,WALL_HEIGHT),(x0+.5,y0,WALL_HEIGHT),
                     (x0+.5,y0+.5,WALL_HEIGHT),(x0,y0+.5,WALL_HEIGHT)],
                  STONE[(i+j+variant)%len(STONE)])
    return m


def build_water(variant:int)->Mesh:
    if variant not in (1,2,3): raise ValueError('variant must be 1..3')
    m=Mesh();n=10
    # Border colors are deliberately shared by all variants, making mixed
    # variants meet without hard tile-boundary hue discontinuities.
    for j in range(n):
        for i in range(n):
            x0=-.5+i/n;y0=-.5+j/n
            if i in (0,n-1) or j in (0,n-1):
                fac=.94
            else:
                # Three different broad facets suggest current lines in the
                # low-poly water, without coplanar overlay geometry.
                pattern=(i*3+j*2+variant*5) % 13
                band=(j+variant*2) % 5
                fac=(1.22 if pattern in (1,2) and band in (1,2)
                     else 1.10 if pattern in (3,4,5,6) else .94 if pattern in (7,8,9) else .84)
            color=tuple(min(255,round(c*fac)) for c in WATER)
            _face(m,[(x0,y0,0.),(x0+1/n,y0,0.),(x0+1/n,y0+1/n,0.),(x0,y0+1/n,0.)],color)
    return m
