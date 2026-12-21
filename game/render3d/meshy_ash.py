"""Five-region ash marks, three visual variants; not integrated into gameplay.

One dimensionless game tile is one unit, X/Y horizontal, Z up. Ash lies below
0.03 units high and does not change movement, lighting, fire or damage. Built
from explicit low flat polygons and tiny physical cinders, not a texture edit.
GLB previews map (x,y,z) to (x,z,-y); 1 GLB metre represents 1 game tile only.
"""
from __future__ import annotations
import math
import random
from game.render3d.geometry import Mesh, Face, box

REGIONS={
 'sewers':((31,32,29),(39,39,35),(49,47,41),(71,39,31)),
 'prison':((33,31,29),(43,40,37),(53,47,42),(83,37,28)),
 'caves':((23,22,21),(32,30,28),(45,42,39),(72,33,28)),
 'city':((30,32,35),(40,41,43),(51,52,50),(73,37,32)),
 'halls':((29,21,21),(40,28,27),(51,34,31),(100,30,22)),
}

def build_ash(region,variant):
 if region not in REGIONS or variant not in (1,2,3):raise ValueError('unknown region or variant')
 tones=REGIONS[region];m=Mesh();rng=random.Random(8127+variant*941)
 # A loose, asymmetric scatter rather than a radial or solid ash patch.
 # Each fragment is an independent low piece with no gameplay collision.
 for j in range(24):
  x=rng.uniform(-.35,.35);y=rng.uniform(-.25,.25)
  width=rng.uniform(.045,.13);depth=rng.uniform(.026,.075)
  height=rng.uniform(.004,.012);col=tones[3] if j in (4,15,20) else tones[(j+variant)%3]
  m.add(box(width,depth,height,col,z0=.0025),offset=(x,y,0.))
 return m

def export_all():
 import numpy as np
 import trimesh
 from pathlib import Path
 out=Path(__file__).resolve().parent
 names=[f'{r}_ash_v{v}.glb' for r in REGIONS for v in (1,2,3)]+['regional_ash_overview.glb']
 if any((out/n).exists() for n in names):raise FileExistsError('Refusing to replace existing ash previews')
 scene=trimesh.Scene()
 for row,r in enumerate(REGIONS):
  for v in (1,2,3):
   m=build_ash(r,v);vertices=[];faces=[];colors=[]
   for f in m.faces:
    first=len(vertices)
    for i in f.indices:
     x,y,z=m.vertices[i];vertices.append((x,z,-y));colors.append((*f.color,255))
    for k in range(1,len(f.indices)-1):faces.append((first,first+k,first+k+1))
   shape=trimesh.Trimesh(vertices=np.asarray(vertices),faces=np.asarray(faces),vertex_colors=np.asarray(colors,dtype=np.uint8),process=False)
   name=f'{r}_ash_v{v}';trimesh.Scene(shape).export(out/(name+'.glb'))
   scene.add_geometry(shape,node_name=name,geom_name=name,transform=trimesh.transformations.translation_matrix(((v-2)*1.0,0,-row*.85)))
   print(name,'native',len(m.faces),'triangles',len(shape.faces),'z_max',max(z for x,y,z in m.vertices))
 scene.export(out/'regional_ash_overview.glb')
if __name__=='__main__':export_all()
