"""Reference-based regional stair VISUAL PROTOTYPES; not installed in the game.
Native game units: XY tile plane, Z up, tile [-.5,.5]^2.
Calls build_tile(region, direction, variant) -> native Mesh; does not alter
collision, navigation, level generation or transition behaviour.
Export requires the actual geometry module path in STAIRS_GEOMETRY_FILE.
The part IDs follow the original ordered part_0..part_10 (up) / part_18
(down); geometry and transforms within those slots intentionally differ.
GLB preview: native (x,y,z) -> glTF (x,z,-y), 1 game unit = 1 metre.
"""
from __future__ import annotations
import os
from pathlib import Path
if os.environ.get('STAIRS_GEOMETRY_FILE'):
    import importlib.util,sys
    spec=importlib.util.spec_from_file_location('_stairs_native_geometry',os.environ['STAIRS_GEOMETRY_FILE'])
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    Mesh,Face=mod.Mesh,mod.Face
else:
    from game.render3d.geometry import Mesh,Face

# Swatches read from the supplied reference pixels; these aren't texture edits.
PALETTE={
 'sewers':((108,108,110),(60,60,61),(29,29,30),(83,83,84)),
 'prison':((161,151,124),(73,70,59),(34,34,29),(107,99,80)),
 'caves': ((117,94,79),(52,43,39),(28,24,23),(89,72,62)),
 'city':  ((174,150,139),(74,66,70),(38,36,42),(120,101,97)),
 'halls': ((122,99,91),(63,46,45),(31,23,24),(90,70,66)),
}
def shade(c,f): return tuple(max(0,min(255,round(v*f))) for v in c)
def face(m,pts,c):
    n=len(m.vertices);m.vertices.extend(pts);m.faces.append(Face(tuple(range(n,n+len(pts))),c))
def rect(m,x0,x1,y0,y1,z,c):
    face(m,[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],c)
def block(x0,x1,y0,y1,z0,z1,c):
    m=Mesh()
    rect(m,x0,x1,y0,y1,z1,c)
    face(m,[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],shade(c,.78))
    face(m,[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)],shade(c,.88))
    face(m,[(x1,y1,z0),(x0,y1,z0),(x0,y1,z1),(x1,y1,z1)],shade(c,.68))
    face(m,[(x0,y1,z0),(x0,y0,z0),(x0,y0,z1),(x0,y1,z1)],shade(c,.74))
    return m

def step(x0,x1,y0,y1,z0,z1,color,variant,index):
    # Three chamfered stone blocks per tread: actual bevel and top faces, not
    # subdivisions of a coplanar placeholder; the front is a visible riser.
    m=Mesh(); cuts=[x0, x0+(x1-x0)*(0.31+.018*(variant-2)), x0+(x1-x0)*(.66-.014*(variant-2)),x1]
    for i in range(3):
        a,b=cuts[i]+.004,cuts[i+1]-.004; e=min(.012,(b-a)*.12,(y1-y0)*.14)
        col=shade(color,1+(.035*((i+index+variant)%3-1)))
        p=[(a,y0),(b,y0),(b,y1),(a,y1)];q=[(a+e,y0+e),(b-e,y0+e),(b-e,y1-e),(a+e,y1-e)]
        for j in range(4):
            k=(j+1)%4
            face(m,[(p[j][0],p[j][1],z1-.009),(p[k][0],p[k][1],z1-.009),(q[k][0],q[k][1],z1),(q[j][0],q[j][1],z1)],shade(col,(.82,.9,1,.88)[j]))
        face(m,[(x,y,z1) for x,y in q],col)
        face(m,[(a,y0,z0),(b,y0,z0),(b,y0,z1-.009),(a,y0,z1-.009)],shade(col,.72))
    # End and back faces give the tread real visible depth in a side view.
    face(m,[(x0,y0,z0),(x0,y1,z0),(x0,y1,z1-.009),(x0,y0,z1-.009)],shade(color,.70))
    face(m,[(x1,y1,z0),(x1,y0,z0),(x1,y0,z1-.009),(x1,y1,z1-.009)],shade(color,.78))
    face(m,[(x1,y1,z0),(x0,y1,z0),(x0,y1,z1-.009),(x1,y1,z1-.009)],shade(color,.65))
    return m

def build_tile(region:str,direction:str,variant:int)->Mesh:
    if region not in PALETTE or direction not in ('up','down') or variant not in (1,2,3):
        raise ValueError('region / direction / variant invalid')
    stone,dark,void,trim=PALETTE[region]; m=Mesh(); ladder=region=='caves'
    # slight, deterministic changes in tread cuts, shades and proportions
    half=(.34,.355,.37)[variant-1]
    if direction=='up':
        for i in range(5):
            y0=.385-(i+1)*.155; y1=y0+.151; z0=0;z1=(i+1)*.11
            if ladder:
                # Five wooden rungs climbing over the existing floor.
                m.add(step(-half,half,y0+.035,y0+.085,z1-.045,z1,shade(stone,.95+i*.025),variant,i))
            else:
                m.add(step(-half,half,y0,y1,z0,z1,shade(stone,.96+i*.025),variant,i))
        # Four half-length skirts; two slim edge strips complete eleven slots.
        for s in (-1,1):
            for a,b in ((-.42,0),(0,.42)):
                if ladder:
                    # Inclined rails have an actual sloping upper surface.
                    mm=Mesh();x0=s*(half+.018)-.035;x1=x0+.07
                    za=.31580645-.70967742*a;zb=.31580645-.70967742*b
                    face(mm,[(x0,a,za),(x1,a,za),(x1,b,zb),(x0,b,zb)],stone)
                    face(mm,[(x0,a,za-.07),(x0,b,zb-.07),(x0,b,zb),(x0,a,za)],shade(stone,.7))
                    face(mm,[(x1,b,zb-.07),(x1,a,za-.07),(x1,a,za),(x1,b,zb)],shade(stone,.83))
                    m.add(mm)
                else:
                    m.add(block((-.49 if s<0 else half+.015),(-half-.015 if s<0 else .49),a,b,.002,.018,dark))
        for s in (-1,1):
            m.add(block(s*(half+.015)-.018,s*(half+.015)+.018,-.46,.46,.018,.04,trim))
    else:
        # Four walls and a dark shaft floor retain the first five editor slots.
        m.add(block(-.49,-.42,-.49,.49,-.40,.015,dark))
        m.add(block(.42,.49,-.49,.49,-.40,.015,dark))
        m.add(block(-.42,.42,-.49,-.42,-.40,.015,dark))
        m.add(block(-.42,.42,.42,.49,-.40,.015,dark))
        m.add(block(-.42,.42,-.42,.42,-.42,-.40,void))
        # Each native pair (tread, front lip) matches an original ID pair.
        for i in range(5):
            y0=.385-(i+1)*.155; y1=y0+.15; z1=-.025-i*.065;z0=z1-.06
            if ladder:
                m.add(step(-half,half,y0+.045,y0+.095,z1-.035,z1,shade(stone,1-i*.06),variant,i))
            else:
                m.add(step(-half,half,y0,y1,z0,z1,shade(stone,1-i*.09),variant,i))
            m.add(block(-half,half,y0+.003,y0+.015,z1-.016,z1+.002,shade(stone,.82-i*.04)))
        if ladder:
            # Long vertical rails descend into the shaft.
            for s in (-1,1):
                mm=Mesh();x0=s*(half+.015)-.03;x1=x0+.06; ya,yb=-.39,.39;za,zb=(-.15080645+.41935484*ya),(-.15080645+.41935484*yb)
                face(mm,[(x0,ya,za),(x1,ya,za),(x1,yb,zb),(x0,yb,zb)],stone)
                face(mm,[(x0,ya,za-.05),(x0,yb,zb-.05),(x0,yb,zb),(x0,ya,za)],shade(stone,.7))
                face(mm,[(x1,yb,zb-.05),(x1,ya,za-.05),(x1,ya,za),(x1,yb,zb)],shade(stone,.8))
                m.add(mm)
            m.add(block(-.49,.49,-.49,-.42,0,.025,dark));m.add(block(-.49,.49,.42,.49,0,.025,dark))
        else:
            m.add(block(-.49,-.42,-.49,.49,0,.027,trim));m.add(block(.42,.49,-.49,.49,0,.027,trim))
            m.add(block(-.42,.42,-.49,-.42,0,.027,trim));m.add(block(-.42,.42,.42,.49,0,.027,trim))
    assert len(m.parts)==(11 if direction=='up' else 19)
    assert len(m.faces)>=50
    return m

def glb_mesh(native):
    import numpy as np,trimesh
    verts,triangles,colors=[],[],[]
    for f in native.faces:
        base=len(verts)
        for idx in f.indices:
            x,y,z=native.vertices[idx];verts.append((x,z,-y));colors.append((*f.color,255))
        for i in range(1,len(f.indices)-1):triangles.append((base,base+i,base+i+1))
    return trimesh.Trimesh(vertices=np.array(verts),faces=np.array(triangles),vertex_colors=np.array(colors,dtype=np.uint8),process=False)

def export_all():
    import trimesh
    root=Path(__file__).resolve().parent
    names=[f'{r}_{d}_v{v}.glb' for r in PALETTE for d in ('up','down') for v in (1,2,3)]+['regional_stairs_overview.glb']
    exists=[n for n in names if (root/n).exists()]
    if exists:raise FileExistsError('Refusing to overwrite: '+str(exists))
    scene=trimesh.Scene()
    for ri,r in enumerate(PALETTE):
        for di,d in enumerate(('up','down')):
            for v in (1,2,3):
                n=build_tile(r,d,v);g=glb_mesh(n);name=f'{r}_{d}_v{v}';g.export(root/(name+'.glb'))
                t=trimesh.transformations.translation_matrix(((v-1)*1.2+di*4.0,0,ri*1.3))
                scene.add_geometry(g,node_name=name,geom_name=name,transform=t)
                print(name,len(n.faces),'native faces',len(g.faces),'triangles',len(n.parts),'parts')
    scene.export(root/'regional_stairs_overview.glb')
if __name__=='__main__':export_all()
