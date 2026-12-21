"""City optimized native tile concepts; isolated milestone v2, NOT installed.

build_tile('wall'|'floor', 1|2|3) -> game's Mesh/Face. Each face is a real
stone surface or sloping bevel; no face is inserted merely to satisfy a count.
Each wall has four 50-Face facades, four corner returns and one cap (205 total).
Each floor has ten stones, each with four bevels and one crown (50 total).
No distance-dependent simplification is used. Full wall/floor geometry is kept.

Native coords: X/Y horizontal, +Z up; origin center at floor level; 1 unit per
cell. Wall z=0..1.368, floor z=-.024..0. Border joints share a constant height,
color, and endpoints across variants; wall course heights are likewise shared.
This is a surface mesh, intentionally open, not a watertight print object.

Native usage: import this module in the game environment. Standalone export:
set CITY_GEOMETRY_FILE to the game/render3d/geometry.py absolute path, then run
this script. This reads the actual native classes without importing pygame.
Requires numpy and trimesh only for GLB export. Outputs are beside this source;
existing files are not overwritten by default. GLB uses (x,z,-y), Y up, and
maps 1 game unit to 1 meter for preview only, not real-world scale. Per-face
colors become flat vertex colors and polygons are triangulated in the GLB.
"""
from __future__ import annotations
import math
import os
from pathlib import Path

if os.environ.get('CITY_GEOMETRY_FILE'):
    import importlib.util
    import sys
    spec=importlib.util.spec_from_file_location('_city_v2_native_geometry',os.environ['CITY_GEOMETRY_FILE'])
    if spec is None or spec.loader is None:
        raise RuntimeError('Cannot load CITY_GEOMETRY_FILE')
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    Mesh,Face=module.Mesh,module.Face
else:
    from game.render3d.geometry import Mesh,Face

HEIGHT=1.368
FLOOR_GROUT=(49,52,64)
FLOOR_STONES=((61,68,84),(58,65,81),(57,62,77),(61,68,84),
              (55,60,75),(58,65,81),(61,68,84),(57,62,77))
WALL_GROUT=(155,131,121)
WALL_STONES=((187,161,146),(178,152,138),(187,161,146),
             (178,152,138),(200,178,156),(187,161,146))


def _face(mesh,points,color):
    base=len(mesh.vertices)
    mesh.vertices.extend(tuple(float(c) for c in p) for p in points)
    mesh.faces.append(Face(tuple(range(base,base+len(points))),color))


def _mix(a,b,t):
    return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))


def _inset(poly,factor):
    cx=sum(p[0] for p in poly)/len(poly)
    cy=sum(p[1] for p in poly)/len(poly)
    return [(cx+(x-cx)*factor,cy+(y-cy)*factor) for x,y in poly]


def _floor(variant):
    m=Mesh()
    ys=(-.5,-1/6,1/6,.5)
    # Three, four, three independent stone cells. Boundary cuts are fixed;
    # the free interior points change silhouette, not the footprint or edge.
    fixed=(-.5,-1/6,1/6,.5)
    for row in range(3):
        count=(3,4,3)[row]
        def cuts(at_border,salt):
            if at_border:
                return fixed
            vals=[-.5]
            for i in range(1,count):
                base=-.5+i/count
                vals.append(base+.032*math.sin((variant*29+row*17+i*13+salt)*.71))
            vals.append(.5)
            return tuple(vals)
        lo=cuts(row==0,1); hi=cuts(row==2,7)
        for col in range(count):
            poly=[(lo[col],ys[row]),(lo[col+1],ys[row]),
                  (hi[col+1],ys[row+1]),(hi[col],ys[row+1])]
            crown=_inset(poly,.87)
            color=FLOOR_STONES[(row*5+col*3+variant*2)%len(FLOOR_STONES)]
            for i in range(4):
                j=(i+1)%4
                # Sloped stone edge descends to the common dark grout line.
                rim=_mix(color,FLOOR_GROUT,(.47,.60,.39,.52)[i])
                # A common tone along every outer edge avoids variant seams.
                if ((row==0 and i==0) or (row==2 and i==2) or
                    (col==0 and i==3) or (col==count-1 and i==1)):
                    rim=FLOOR_GROUT
                _face(m,[(poly[i][0],poly[i][1],-.024),(poly[j][0],poly[j][1],-.024),
                         (crown[j][0],crown[j][1],0),(crown[i][0],crown[i][1],0)],rim)
            _face(m,[(x,y,0) for x,y in crown],color)
    return m


def _wall_point(side,u,z,depth):
    # CCW in u,z gives a normal pointing away from the solid for all sides.
    return ((u,-.5+depth,z) if side==0 else (-u,.5-depth,z) if side==1
            else (.5-depth,u,z) if side==2 else (-.5+depth,-u,z))


def _wall(variant):
    m=Mesh()
    for side in range(4):
        for row in range(4):
            # Alternating courses of three and two blocks = ten actual stones.
            count=3 if (row+variant+side)%2==0 else 2
            if count==2:
                shift=(-.045,0,.045)[(row+variant+side)%3]
                cuts=(-.5,shift,.5)
            else:
                shift=(-.025,0,.025)[(row+variant+side)%3]
                cuts=(-.5,-1/6+shift,1/6+shift,.5)
            z0,z1=HEIGHT*row/4,HEIGHT*(row+1)/4
            for col in range(count):
                a,b=cuts[col],cuts[col+1]
                poly=[(a,z0),(b,z0),(b,z1),(a,z1)]
                crown=_inset(poly,.86)
                stone=WALL_STONES[(row*3+col*2+variant+side)%len(WALL_STONES)]
                def p(q,depth): return _wall_point(side,q[0],q[1],depth)
                for i in range(4):
                    j=(i+1)%4
                    rim=_mix(stone,(208,188,163) if i in (2,3) else WALL_GROUT,.50)
                    if (col==0 and i==3) or (col==count-1 and i==1):
                        rim=WALL_GROUT
                    _face(m,[p(poly[i],.018),p(poly[j],.018),p(crown[j],0),p(crown[i],0)],rim)
                _face(m,[p(q,0) for q in crown],stone)
    # Small, real corner-return surfaces connecting the four sides.
    for sx in (-1,1):
        for sy in (-1,1):
            a=(sx*.5,sy*(.5-.018)); b=(sx*(.5-.018),sy*.5)
            if sx*sy<0:
                a,b=b,a
            _face(m,[(a[0],a[1],0),(b[0],b[1],0),
                     (b[0],b[1],HEIGHT),(a[0],a[1],HEIGHT)],WALL_GROUT)
    _face(m,[(-.5,-.5,HEIGHT),(.5,-.5,HEIGHT),(.5,.5,HEIGHT),(-.5,.5,HEIGHT)],WALL_STONES[0])
    return m


def build_tile(kind: str,variant: int) -> Mesh:
    if kind not in ('wall','floor') or variant not in (1,2,3):
        raise ValueError("kind must be 'wall' or 'floor'; variant must be 1, 2 or 3")
    return _wall(variant) if kind=='wall' else _floor(variant)


def _export_mesh(native):
    import numpy as np
    import trimesh
    verts,triangles,colors=[],[],[]
    for f in native.faces:
        base=len(verts)
        for idx in f.indices:
            x,y,z=native.vertices[idx]
            verts.append((x,z,-y)); colors.append((*f.color,255))
        for i in range(1,len(f.indices)-1):
            triangles.append((base,base+i,base+i+1))
    return trimesh.Trimesh(vertices=np.array(verts),faces=np.array(triangles),
                           vertex_colors=np.array(colors,dtype=np.uint8),process=False)


def export_all(*,replace_existing=False):
    import trimesh
    root=Path(__file__).resolve().parent
    names=[f'city_{k}_v{v}.glb' for k in ('wall','floor') for v in (1,2,3)]+['city_overview.glb']
    exists=[str(root/n) for n in names if (root/n).exists()]
    if exists and not replace_existing:
        raise FileExistsError('Refusing to overwrite: '+', '.join(exists))
    overview=trimesh.Scene()
    for kind in ('wall','floor'):
        for v in (1,2,3):
            native=build_tile(kind,v); model=_export_mesh(native)
            filename=f'city_{kind}_v{v}.glb'
            model.export(root/filename)
            trans=trimesh.transformations.translation_matrix(((v-2)*1.36,0,0 if kind=='wall' else 1.55))
            overview.add_geometry(model,node_name=f'{kind}_v{v}',geom_name=f'{kind}_v{v}',transform=trans)
            print(f'{filename}: {len(native.faces)} native Face; {len(model.faces)} GLB triangles')
    overview.export(root/'city_overview.glb')


if __name__=='__main__':
    export_all()
