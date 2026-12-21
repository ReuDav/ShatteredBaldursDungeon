"""Cave wall/floor trials for native Mesh/Face. Not integrated in the game.
Tile coordinates X,Y horizontal, Z up; wall z 0..1.368, floor z -0.018..0.
Integer variant 1..3. Each boundary is at depth zero to mate to all variants.
GLB export is preview only: 1 glTF metre = one dimensionless game tile unit.
Set GAME_ROOT to an isolated game source copy before running export.
"""
from __future__ import annotations
import math
from game.render3d.geometry import Mesh, Face

H=1.368

def facet(mesh, pts, color):
    i=len(mesh.vertices)
    mesh.vertices.extend(tuple(float(c) for c in p) for p in pts)
    mesh.faces.append(Face((i,i+1,i+2),color))

def seed_noise(i,j,v,side):
    return math.sin(i*12.9898+j*78.233+v*37.719+side*17.213)*.5+.5

def color(i,j,v,side,second,wall):
    n=seed_noise(i+3*second,j,v,side)
    # The pale diagonal streaks echo the supplied mottled cave reference.
    streak=(i+2*j+v+side)%7 in (0,1) if wall else False
    if wall:
        base=(116,110,106) if streak else (83,78,75)
        delta=round((n-.5)*15)
    else:
        base=(42,38,38)
        delta=round((n-.5)*10)
    return tuple(max(0,min(255,c+delta)) for c in base)

def side_surface(mesh, variant, side, floor=False):
    nx=6;ny=6
    def point(i,j):
        u=-.5+i/nx
        v=-.5+j/ny if floor else H*j/ny
        # Identical zero-depth outside edges across variants ensures seams meet.
        edge=i in (0,nx) or j in (0,ny)
        noise=seed_noise(i,j,variant,side)
        d=0.0 if edge else (.004+.014*noise if floor else .008+.038*noise)
        if floor:return (u,v,-d)
        if side==0:return (u,-.5+d,v)
        if side==1:return (.5-d,u,v)
        if side==2:return (-u,.5-d,v)
        return (-.5+d,-u,v)
    for j in range(ny):
        for i in range(nx):
            a=point(i,j);b=point(i+1,j);c=point(i+1,j+1);d=point(i,j+1)
            if (i+j+variant)%2:
                ts=((a,b,d),(b,c,d))
            else:
                ts=((a,b,c),(a,c,d))
            for k,t in enumerate(ts):facet(mesh,t,color(i,j,variant,side,k,not floor))

def build_tile(kind, variant):
    if kind not in ('floor','wall') or variant not in (1,2,3):
        raise ValueError('kind=floor|wall; variant=1|2|3')
    m=Mesh()
    if kind=='floor':side_surface(m,variant,0,True)
    else:
        for s in range(4):side_surface(m,variant,s)
        facet(m, [(-.5,-.5,H),(.5,-.5,H),(.5,.5,H)],(78,73,70))
        facet(m, [(-.5,-.5,H),(.5,.5,H),(-.5,.5,H)],(78,73,70))
    return m

def export():
    import numpy as np
    import trimesh
    from pathlib import Path
    out=Path(__file__).resolve().parent
    paths=[out/f'cave_{kind}_v{v}.glb' for kind in ('wall','floor') for v in (1,2,3)]+[out/'cave_overview.glb']
    if any(p.exists() for p in paths):raise FileExistsError('Refusing to overwrite an existing cave export')
    scene=trimesh.Scene()
    for kind in ('wall','floor'):
        for v in (1,2,3):
            m=build_tile(kind,v);pts=[];tri=[];colors=[]
            for f in m.faces:
                start=len(pts)
                for n in f.indices:
                    x,y,z=m.vertices[n];pts.append((x,z,-y));colors.append((*f.color,255))
                tri.append((start,start+1,start+2))
            mesh=trimesh.Trimesh(vertices=np.array(pts),faces=np.array(tri),vertex_colors=np.array(colors,dtype=np.uint8),process=False)
            mesh.metadata['units']='1 GLB meter represents 1 game tile unit; preview convention only'
            name=f'cave_{kind}_v{v}';trimesh.Scene(mesh).export(out/(name+'.glb'))
            mat=trimesh.transformations.translation_matrix(((v-2)*1.35,0,-1.5 if kind=='wall' else 0))
            scene.add_geometry(mesh,node_name=name,geom_name=name,transform=mat)
            print(name,'native faces',len(m.faces),'GLB triangles',len(mesh.faces))
    scene.export(paths[-1])

if __name__=='__main__':export()
