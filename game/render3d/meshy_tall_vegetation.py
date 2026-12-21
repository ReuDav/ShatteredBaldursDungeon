"""Isolated tall grass prototypes. X/Y tile plane, Z up; one tile = 1.

Not integrated with the game; source image fidelity is unverified. The palette
is an interpretation, not a sampled reproduction of the missing wiki sprites.
Each blade is a small faceted solid with two bends, not a billboard.
"""
import math
import random
from game.render3d.geometry import Mesh, Face, shade

REGIONS=('sewers','prison','caves','city','halls')
PALETTES={
 'sewers':((70,104,51),(96,133,65),(50,79,39)),
 'prison':((82,101,55),(108,124,71),(57,73,43)),
 'caves': ((72,99,58),(100,125,73),(50,73,44)),
 'city':  ((77,106,66),(105,133,81),(52,77,48)),
 'halls': ((104,93,58),(137,123,72),(75,67,43)),
}

def blade(x,y,angle,width,depth,height,lean,color):
    # Three oblique rings; 4 side facets per segment + flat tiny top.
    # Ring ordering is CCW from above; side winding faces out.
    ca,sa=math.cos(angle),math.sin(angle)
    verts=[]
    for z,wide,thick,drift in ((0.,1.,1.,0.),(.56*height,.77,.82,.42*lean),(height,.12,.35,lean)):
        for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
            lx=u*width*.5*wide+drift;ly=v*depth*.5*thick
            verts.append((x+lx*ca-ly*sa,y+lx*sa+ly*ca,z))
    faces=[]
    for k in (0,4):
        for i in range(4):
            j=(i+1)%4
            faces.append(Face((k+i,k+j,k+4+j,k+4+i),shade(color,(.83,1.04,.92,.73)[i])))
    faces.append(Face((8,9,10,11),shade(color,1.10)))
    return Mesh(verts,faces)

def build_tall_vegetation(region,variant,height=1.0):
    if region not in REGIONS or variant not in (1,2,3): raise ValueError('bad region or variant')
    if not 0.4 <= height <= 1.3: raise ValueError('height outside demo range')
    rng=random.Random(3481+variant*991)
    tones=PALETTES[region];m=Mesh()
    # Regularly scattered in depth, distinct silhouettes per seed, moderately
    # broad blades: outstretched tips remain safely inside ±0.5 tile.
    for i in range(14):
        row=i//5;col=i%5
        x=(col-2)*.135+rng.uniform(-.035,.035)
        y=(row-1)*.19+rng.uniform(-.035,.035)
        angle=rng.uniform(0,math.tau)
        w=rng.uniform(.075,.125);d=rng.uniform(.026,.043)
        h=rng.uniform(.55,1.00)*height
        lean=rng.uniform(-.11,.11)
        m.add(blade(x,y,angle,w,d,h,lean,tones[i%3]))
    return m
