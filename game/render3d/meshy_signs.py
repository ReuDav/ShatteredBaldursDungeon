"""Five regional sign families; isolated visual prototypes, not installed.

Native Mesh coordinates X/Y horizontal, Z up; front faces -Y.  A tile is 1 unit.
No signage interaction or collision behavior is included or altered.  Three
variants of each region retain the reference's overall board-and-post silhouette.
Preview GLBs map (x,y,z) to (x,z,-y) and use 1 metre per game unit only as a
numeric display convention, not a physical size.
"""
from __future__ import annotations
from game.render3d.geometry import Mesh, box

PALETTES={
 'sewers':{'panel':(106,75,42),'frame':(64,47,31),'post':(75,54,36),'mark':(58,40,28),'stud':(160,134,87)},
 'prison':{'panel':(137,120,83),'frame':(77,70,58),'post':(93,81,61),'mark':(74,66,54),'stud':(172,159,125)},
 'caves':{'panel':(113,108,96),'frame':(70,67,60),'post':(78,75,67),'mark':(63,59,53),'stud':(150,143,128)},
 'city':{'panel':(153,125,83),'frame':(88,72,51),'post':(103,80,54),'mark':(88,70,50),'stud':(189,160,105)},
 'halls':{'panel':(69,62,64),'frame':(42,37,40),'post':(48,42,44),'mark':(40,197,50),'stud':(105,96,92)},
}

def build_sign(region,variant):
 if region not in PALETTES or variant not in (1,2,3):raise ValueError('unknown region or variant')
 p=PALETTES[region];m=Mesh();w=(.62,.66,.60)[variant-1];h=(.36,.34,.38)[variant-1];bottom=.31;z=bottom+h/2
 # Three non-overlapping planks form the backing, with real 3D separation.
 def add(wi,di,he,col,x=0,y=0,z0=0):m.add(box(wi,di,he,col),offset=(x,y,z0))
 for i in range(3):
  sh=(1.0,.95,1.05)[(i+variant)%3];col=tuple(min(255,int(c*sh)) for c in p['panel'])
  add(w-.052,.078,(h-.052)/3-.003,col,0,0,bottom+.026+i*((h-.052)/3))
 # Border is physically segmented, rather than a panel floating over a slab.
 add(.04,.096,h,p['frame'],-w/2+.02,-.002,bottom)
 add(.04,.096,h,p['frame'],w/2-.02,-.002,bottom)
 add(w-.08,.096,.035,p['frame'],0,-.002,bottom)
 add(w-.08,.096,.035,p['frame'],0,-.002,bottom+h-.035)
 add(.085,.09,bottom+.035,p['post'],0,.006,0)
 # Subtle structural fasteners sit on the front frame.
 for x in (-w/2+.02,w/2-.02):
  for zz in (bottom+.055,bottom+h-.075):add(.022,.013,.022,p['stud'],x,-.057,zz)
 # Abstract reference-inspired grooves / luminous inlay: no invented text.
 if region=='halls':
  for i in range(3):add(.024,.010,.12 if i==1 else .09,p['mark'],(i-1)*.105,-.046,z-.055)
 else:
  for i in range(2):add(w*(.46 if i==0 else .32),.010,.013,p['mark'],0,-.046,z+.035-i*.07)
 return m

def export_all():
 import numpy as np
 import trimesh
 from pathlib import Path
 out=Path(__file__).resolve().parent
 names=[f'{r}_sign_v{v}.glb' for r in PALETTES for v in (1,2,3)]+['regional_signs_overview.glb']
 if any((out/n).exists() for n in names):raise FileExistsError('Refusing to overwrite existing exports')
 sc=trimesh.Scene()
 for row,r in enumerate(PALETTES):
  for v in (1,2,3):
   m=build_sign(r,v);vv=[];ff=[];cc=[]
   for f in m.faces:
    start=len(vv)
    for i in f.indices:
     x,y,z=m.vertices[i];vv.append((x,z,-y));cc.append((*f.color,255))
    for j in range(1,len(f.indices)-1):ff.append((start,start+j,start+j+1))
   shape=trimesh.Trimesh(vertices=np.array(vv),faces=np.array(ff),vertex_colors=np.array(cc,dtype=np.uint8),process=False)
   n=f'{r}_sign_v{v}';trimesh.Scene(shape).export(out/(n+'.glb'))
   trans=trimesh.transformations.translation_matrix(((v-2)*.95,0,row*.55))
   sc.add_geometry(shape,node_name=n,geom_name=n,transform=trans)
   print(n,'native faces',len(m.faces),'parts',len(m.parts),'triangles',len(shape.faces))
 sc.export(out/'regional_signs_overview.glb')
if __name__=='__main__':export_all()
