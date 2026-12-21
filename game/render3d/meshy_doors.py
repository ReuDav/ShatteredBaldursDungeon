"""Isolated visual prototypes for regional doors, NOT installed.

build_door(region, state, variant) -> native game.render3d.geometry.Mesh.
Each starts from the actual _build_door or _build_door_open, keeping their
original parts, IDs, offsets and primitive vertices. Subsequent details are
new parts. Existing saved part overrides can address the original IDs, but new
surface details are separate parts and do not follow an overridden leaf.
No collision, level logic, open/closed state or locked-key logic is provided.
GLB convention: (x,y,z) -> (x,z,-y); 1 game unit is shown as 1 metre.
"""
from __future__ import annotations
from pathlib import Path
from game.render3d.geometry import Mesh, Face, box
from game.render3d.models import _build_door, _build_door_open

# Hand-sampled approximations of the 2D artwork, deliberately not texture edits.
PALETTES = {
 'sewers': {'stone':(107,109,107),'wood':(111,68,28),'metal':(61,57,52),'stud':(130,125,114),'bright':(167,122,54)},
 'prison': {'stone':(157,148,117),'wood':(129,83,48),'metal':(60,52,46),'stud':(136,119,98),'bright':(163,115,72)},
 'caves':  {'stone':(86,76,72),'wood':(91,65,48),'metal':(45,43,43),'stud':(112,103,96),'bright':(126,94,69)},
 'city':   {'stone':(148,124,113),'wood':(72,61,58),'metal':(48,43,44),'stud':(146,125,93),'bright':(225,166,18)},
 'halls':  {'stone':(117,91,83),'wood':(56,57,54),'metal':(43,39,39),'stud':(114,104,96),'bright':(21,188,43)},
}
STATES=('closed','open','locked')

def shade(c,f):return tuple(max(0,min(255,round(x*f))) for x in c)

def recolor(primitive, color):
    # Preserve every vertex and winding; retain characteristic side shading.
    factors=(1.18,.92,1.02,.82,.74)
    faces=[Face(f.indices,shade(color,factors[i%5]),f.glow) for i,f in enumerate(primitive.faces)]
    return Mesh(list(primitive.vertices),faces)

def build_door(region:str,state:str,variant:int)->Mesh:
    if region not in PALETTES or state not in STATES or variant not in (1,2,3):
        raise ValueError('invalid region/state/variant')
    p=PALETTES[region]
    source=(_build_door_open if state=='open' else _build_door)((180,160,130),None)
    out=Mesh()
    # Recreate each original part without changing its coordinate system or ID.
    for i,part in enumerate(source.parts):
        if i<6: col=p['stone']
        elif state=='open':
            if 10<=i<=12: col=shade(p['wood'],(.96,1,1.04)[i-10])
            elif i in (6,8,13,14): col=p['metal']
            else: col=p['stud']
        else:
            if 6<=i<=8: col=shade(p['wood'],(.96,1,1.04)[i-6])
            elif i in (9,10,15,18): col=p['metal']
            elif i in (16,): col=shade(p['metal'],.75)
            elif i in (17,): col=p['stone']
            else: col=p['stud']
        out.add(recolor(part.mesh,col),offset=part.offset,scale=part.scale)
        assert out.parts[-1].id==part.id
    # Detail appears on both leaf orientations; avoid changing the original
    # 90-degree opening. Coordinates at the visible leaf face, not in the gap.
    opened=state=='open'
    def leaf(w,h,u,z,col,depth=.014):
        # Closed: u is x. Open: u runs along +y, fixed x on visible side.
        if opened: out.add(box(depth,w,h,col,z0=z),offset=(.365,.17+(u+.405),0))
        else: out.add(box(w,depth,h,col,z0=z),offset=(u,-.083,0))
    v=variant-1
    if region=='sewers':
        # Dark viewing slot set above the two warm wood bandings.
        leaf(.32,.19,0,.98,(26,22,19));leaf(.35,.028,0,1.18,p['bright'])
        for u in (-.30,.30): leaf(.028,.17,u,.68,p['bright'])
    elif region=='prison':
        # Narrow vertical plank battens and dark hinge accents. Original square
        # lintel retained even though the 2D prison sprite suggests an arch.
        for u in (-.27,0,.27):leaf(.018,.96,u,.13,shade(p['bright'],.8))
        for z in (.23,.78):leaf(.13,.07,-.32,z,p['metal'])
    elif region=='caves':
        for u in (-.18,.12):leaf(.018,1.06,u,.09,shade(p['bright'],.75))
        for z in (.22,.69):leaf(.14,.07,.30,z,p['metal'])
    elif region=='city':
        for u in (-.25,.25):
            for j in range(3):leaf(.042,.14,u,.31+j*.23,p['bright'])
        leaf(.07,.07,0,.60,p['metal'])
    elif region=='halls':
        # A segmented luminous green motif, as in the pixel reference.
        for u,z,w,h in [(-.19,.22,.11,.10),(-.12,.33,.045,.27),(-.04,.58,.20,.045),(.06,.63,.045,.28),(.14,.88,.14,.09)]:
            leaf(w,h,u,z,p['bright'])
    # Variants alter intentionally few material detail placements, not the frame.
    for u in ((-.30,.30) if v==0 else ((-.20,.20) if v==1 else (-.30,0,.30))):
        for z in ((.16,1.10) if v!=1 else (.18,1.06)):
            leaf(.026,.026,u,z,p['stud'])
    if state=='locked':
        # Raised padlock silhouette and dark key slot; semantic state only.
        # Pieces are attached as new editor IDs, no key behaviour implied.
        def add(w,d,h,c,x,y,z):out.add(box(w,d,h,c,z0=z),offset=(x,y,0))
        silver=(153,150,139);side=(105,105,102);black=(24,22,22)
        add(.34,.042,.28,silver,0,-.123,.45)
        add(.28,.025,.045,side,0,-.15,.70)
        add(.045,.025,.15,side,-.12,-.15,.70)
        add(.045,.025,.15,side,.12,-.15,.70)
        add(.20,.025,.035,side,0,-.15,.82)
        add(.075,.012,.08,black,0,-.155,.54)
    return out

def glb_mesh(native):
    import numpy as np, trimesh
    verts,tri,colors=[],[],[]
    for f in native.faces:
        n=len(verts)
        for idx in f.indices:
            x,y,z=native.vertices[idx];verts.append((x,z,-y));colors.append((*f.color,255))
        for i in range(1,len(f.indices)-1):tri.append((n,n+i,n+i+1))
    return trimesh.Trimesh(vertices=np.array(verts),faces=np.array(tri),vertex_colors=np.array(colors,dtype=np.uint8),process=False)

def export_all():
    import trimesh
    out=Path(__file__).resolve().parent
    names=[f'{r}_{s}_v{v}.glb' for r in PALETTES for s in STATES for v in (1,2,3)]+['regional_doors_overview.glb']
    existing=[x for x in names if (out/x).exists()]
    if existing:raise FileExistsError(f'Refusing overwrite: {existing}')
    scene=trimesh.Scene()
    for ri,r in enumerate(PALETTES):
        for si,s in enumerate(STATES):
            for v in (1,2,3):
                mesh=build_door(r,s,v);g=glb_mesh(mesh);name=f'{r}_{s}_v{v}'
                assert len(mesh.faces)>=50
                g.export(out/(name+'.glb'))
                scene.add_geometry(g,node_name=name,geom_name=name,transform=trimesh.transformations.translation_matrix(((si*3+v-1)*1.35,0,ri*2.0)))
                print(name,'native_faces',len(mesh.faces),'parts',len(mesh.parts),'triangles',len(g.faces))
    scene.export(out/'regional_doors_overview.glb')
if __name__=='__main__':export_all()
