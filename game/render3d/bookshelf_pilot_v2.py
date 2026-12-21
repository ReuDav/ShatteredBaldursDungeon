"""Isolated dwarven bookshelf candidate: three variants and fire frames.

No registry or gameplay state is modified. Coordinates, 37 base part IDs and
15 fire part IDs match the current bookshelf construction order. A renderer
must select the current state each frame; merely caching a build forever will
not animate flames or show ignition/extinguishing. Existing user overrides,
all four wall orientations and save behavior still require integration tests.
"""
from __future__ import annotations

import math
from game.render3d.geometry import Color, Face, Mesh, box, cone, shade

PERIOD = 2.4
SPINES=((126,46,42),(54,78,104),(92,106,58),(124,96,54),
        (78,58,94),(146,126,92))


def _flame(radius, height, col, lean):
    """A four-sided flame whose tip leans; preserve cone part topology."""
    # Two tapered facets create a flickering, leaning shoulder instead of a
    # perfectly straight spike. Four lower quads + four upper triangles keep
    # the old cone's eight native faces and the editor's existing part ID.
    angles=(0.,math.pi/2,math.pi,3*math.pi/2)
    v=[(radius*math.cos(a),radius*.03*math.sin(a),0.) for a in angles]
    v += [(lean*.45+radius*.67*math.cos(a),radius*.03*.67*math.sin(a),height*(.34 if i%2 else .43))
          for i,a in enumerate(angles)]
    v.append((lean,0.,height))
    faces=[]
    for i in range(4):
        j=(i+1)%4
        faces.append(Face((i,j,4+j,4+i),shade(col,.83+0.05*(i%2)),.32))
        faces.append(Face((4+i,4+j,8),shade(col,1.02+0.05*(i%2)),.32))
    return Mesh(v,faces)


def build_bookshelf(variant:int=1,state:str='normal',time_s:float=0.0)->Mesh:
    if variant not in (1,2,3):raise ValueError('variant must be 1, 2, or 3')
    if state=='ash':return build_ash(variant)
    if state not in ('normal','burning','charred'):raise ValueError('invalid state')
    # Original silhouette and sizes; all color assignments correspond to
    # explicit pieces, never to inferred texture/face-color regions.
    if state=='charred':
        wood=(44,39,35);dark=(29,28,27);gold=(69,60,50)
        spines=((58,42,37),(52,49,46),(55,52,42),(61,50,40),(51,43,48),(65,59,50))
    else:
        wood=((82,58,38),(88,61,40),(74,53,37))[variant-1]
        dark=shade(wood,.72);gold=((156,128,78),(164,132,78),(150,119,70))[variant-1]
        spines=SPINES
    m=Mesh()
    m.add(box(.92,.08,1.42,dark,z0=.08).translated((0.,.04,0.)))
    m.add(box(.98,.24,.10,wood,z0=0.))
    m.add(box(.98,.26,.08,wood,z0=1.48))
    m.add(box(.86,.06,.04,gold,z0=1.40),offset=(0.,-.11,0.))
    heights=(.18,.56,.94,1.30)
    for row,z in enumerate(heights):
        m.add(box(.92,.24,.045,wood,z0=z))
        x=-.38
        for book in range(5):
            width=.090+.026*((book*5+row+variant-1)%3)
            upper=heights[row+1] if row<3 else 1.48
            height=min(.23+.040*((book*7+row+variant-1)%4),upper-z-.045)
            m.add(box(width,.15,height,spines[(book+row*2+variant-1)%len(spines)],z0=z+.045),
                  offset=(x+width*.5,-.065,0.))
            x+=width+.035
        ribbon_z=z+min(.20,(1.48-z)*.50)
        m.add(box(.74,.020,.022,gold,z0=ribbon_z).translated((0.,-.018,0.)),
              offset=(0.,-.122,0.))
    for sign in (-1,1):
        m.add(box(.06,.26,1.34,wood,z0=.12),offset=(sign*.46,0.,0.))
        m.add(box(.08,.28,.10,shade(wood,1.08),z0=1.42),offset=(sign*.46,0.,0.))
    m.add(box(.46,.06,.08,gold,z0=.02),offset=(0.,-.10,0.))
    if state=='burning':
        m.add(box(.70,.16,.34,(72,46,34),z0=.62),offset=(0.,-.04,0.))
        phase=math.tau*time_s/PERIOD
        for index in range(7):
            x=-.34+index*.11;z=.72+.16*(index%3)
            height=min(1.535-z,.39+.065*((index*2)%3)+.065*math.sin(phase+index*1.37))
            lean=.030*math.sin(phase+index*.93)
            m.add(_flame(.085,height,(228,118,44),lean),offset=(x,-.152,z))
            m.add(_flame(.043,height*.67,(250,198,96),lean*.6),offset=(x,-.153,z+.04))
    return m


def build_ash(variant:int=1)->Mesh:
    """Flat walk-over visual only; collision must be handled by the game."""
    if variant not in (1,2,3):raise ValueError('variant must be 1, 2, or 3')
    m=Mesh();n=20; pts=[]
    for i in range(n):
        a=math.tau*i/n;r=.76+.20*((i*7+variant*3)%5)/4
        pts.append((.40*r*math.cos(a),.25*r*math.sin(a)))
    center=len(m.vertices);m.vertices.append((0.,0.,.003))
    m.vertices.extend((x,y,.003) for x,y in pts)
    tones=((53,49,45),(61,56,49),(72,64,53),(47,44,41))
    for i in range(n):
        m.faces.append(Face((center,1+i,1+(i+1)%n),tones[(i+variant)%4]))
        m.face_parts.append('')
    # Fragmented low cinders and chips give real thickness without a box.
    # Distinct from the old bookcase: no vertical blocking silhouette remains.
    for j in range(12):
        x=.29*math.sin(j*2.17+variant);y=.16*math.cos(j*2.03+variant*.7)
        width=.035+.014*((j+variant)%3);depth=.025+.012*((j*2+variant)%3)
        z=.002+0.001*(j%2);height=.008+.006*(j%3)
        m.add(box(width,depth,height,tones[(j+variant)%4],z0=z),offset=(x,y,0.))
    return m


def fire_visual_at(variant:int,elapsed_s:float)->Mesh:
    """Prototype visual rule; world collision and saved time are separate."""
    if elapsed_s < 0:raise ValueError('elapsed_s must be nonnegative')
    return build_bookshelf(variant,'burning',elapsed_s) if elapsed_s<5.0 else build_ash(variant)
