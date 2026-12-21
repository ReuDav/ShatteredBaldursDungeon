"""Prison tile candidates for Shattered Baldur's Dungeon; NOT registered.

build_tile(kind, variant) returns the game's native Mesh of coloured polygon
Faces, without importing any optional exporter dependencies. Native coordinates:
X/Y horizontal, +Z up, centre X/Y=0; one tile is one game unit.
Floor: z=-.016..0. Wall: z=0..1.368. Every variant has the identical
recessed grout profile and colour at all four outer edges.

Preview export, run with GAME_ROOT on PYTHONPATH and Python with trimesh/numpy:
  python prison_tiles.py
GLB maps (x,y,z) -> (x,z,-y), uses 1 GLB metre per game unit as an EXPLICIT
numeric interchange convention (not a real-world size), and triangulates.
Copy/import this source into a future integration only after renderer validation.
"""
from __future__ import annotations
import json
import math
import random
import struct
from pathlib import Path
from game.render3d.geometry import Face, Mesh

HERE = Path(__file__).resolve().parent
WALL_H = 1.368
FLOOR_GROUT = (53, 52, 46)
WALL_GROUT = (110, 107, 90)
FLOOR_STONES = ((82,78,69),(86,82,73),(76,73,65),(89,84,74),(80,77,68),(84,80,71))
WALL_STONES = ((179,167,143),(173,162,138),(184,172,147),(168,158,136),(176,164,140),(181,169,145))

def _face(m, points, color):
    first = len(m.vertices)
    m.vertices.extend(tuple(p) for p in points)
    m.faces.append(Face(tuple(range(first, first + len(points))), color))

def _shade(color, k):
    return tuple(max(0,min(255,round(c*k))) for c in color)

def _surface(m, map_pt, grout, stones, rows, splits, seed, depth, border, gap):
    """A continuous non-overlapping mosaic with true inset bevel geometry.

    map_pt(u,v,inset) maps a local rectangle to a horizontal or vertical face.
    Its u/v winding is chosen so the cross product points outwards.
    All borders are flat grout, same coordinates independent of variant.
    """
    rng = random.Random(seed)
    def poly(points, color):
        _face(m, [map_pt(u,v,d) for u,v,d in points], color)
    def rect(u0,u1,v0,v1,d,color):
        poly([(u0,v0,d),(u1,v0,d),(u1,v1,d),(u0,v1,d)],color)
    lo,hi=-.5,.5
    vmin,vmax=rows[0],rows[-1]
    # Non-overlapping four outer grout strips, full width on north/south.
    rect(lo,hi,vmin,vmin+border,depth,grout)
    rect(lo,hi,vmax-border,vmax,depth,grout)
    rect(lo,lo+border,vmin+border,vmax-border,depth,grout)
    rect(hi-border,hi,vmin+border,vmax-border,depth,grout)
    # Horizontal mortar and per-row vertical mortar, constrained inside border.
    for cut in rows[1:-1]:
        rect(lo+border,hi-border,cut-gap,cut+gap,depth,grout)
    for r,cuts in enumerate(splits):
        v0=rows[r]+(border if r==0 else gap)
        v1=rows[r+1]-(border if r==len(splits)-1 else gap)
        for cut in cuts[1:-1]:
            rect(cut-gap,cut+gap,v0,v1,depth,grout)
        for c in range(len(cuts)-1):
            u0=cuts[c]+(border if c==0 else gap)
            u1=cuts[c+1]-(border if c==len(cuts)-2 else gap)
            base=stones[(seed+3*r+5*c)%len(stones)]
            b=min(.012,(u1-u0)*.12,(v1-v0)*.12)
            outer=[(u0,v0,depth),(u1,v0,depth),(u1,v1,depth),(u0,v1,depth)]
            inner=[(u0+b,v0+b,0),(u1-b,v0+b,0),(u1-b,v1-b,0),(u0+b,v1-b,0)]
            for i in range(4):
                j=(i+1)%4
                poly([outer[i],outer[j],inner[j],inner[i]],_shade(base,(.75,.83,.94,.84)[i]))
            # One inset-colour fleck partitions the stone cap, rather than
            # overlapping another face: five meaningful flat-shaded patches.
            x0,x1=u0+b,u1-b
            y0,y1=v0+b,v1-b
            w,h=x1-x0,y1-y0
            px=x0+w*(.24+.28*rng.random()); py=y0+h*(.22+.30*rng.random())
            sx=w*(.08+.05*rng.random()); sy=h*(.06+.04*rng.random())
            ax,bx=px,px+sx; ay,by=py,py+sy
            rect(x0,x1,y0,ay,0,base)
            rect(x0,ax,ay,by,0,base)
            rect(ax,bx,ay,by,0,_shade(base,.90 if (r+c+seed)%2 else 1.07))
            rect(bx,x1,ay,by,0,base)
            rect(x0,x1,by,y1,0,base)

def build_tile(kind: str, variant: int) -> Mesh:
    if kind not in ('floor','wall') or variant not in (1,2,3):
        raise ValueError('kind must be floor or wall; variant must be 1, 2 or 3')
    m=Mesh()
    if kind == 'floor':
        rows=(-.5,-.167,.167,.5)
        arrangements={
            1: ((-.5,-.17,.16,.5),(-.5,-.31,.03,.34,.5),(-.5,-.16,.17,.5)),
            2: ((-.5,-.29,.04,.35,.5),(-.5,-.15,.18,.5),(-.5,-.31,.02,.34,.5)),
            3: ((-.5,-.15,.19,.5),(-.5,-.32,.00,.32,.5),(-.5,-.14,.20,.5)),
        }[variant]
        _surface(m,lambda u,v,d:(u,v,-d),FLOOR_GROUT,FLOOR_STONES,rows,arrangements,variant*17,.016,.012,.009)
    else:
        rows=tuple(WALL_H*i/4 for i in range(5))
        arrangements={
            1: ((-.5,-.16,.17,.5),(-.5,-.32,.0,.32,.5),(-.5,-.17,.16,.5),(-.5,-.31,.02,.34,.5)),
            2: ((-.5,-.30,.02,.34,.5),(-.5,-.15,.18,.5),(-.5,-.32,.00,.32,.5),(-.5,-.16,.17,.5)),
            3: ((-.5,-.14,.20,.5),(-.5,-.33,-.01,.31,.5),(-.5,-.15,.18,.5),(-.5,-.30,.03,.35,.5)),
        }[variant]
        maps=(lambda u,v,d:(u,-.5+d,v),lambda u,v,d:(.5-d,u,v),
              lambda u,v,d:(-u,.5-d,v),lambda u,v,d:(-.5+d,-u,v))
        for side,mp in enumerate(maps):
            _surface(m,mp,WALL_GROUT,WALL_STONES,rows,arrangements,variant*19+side*7,.016,.012,.009)
        # Top and bottom close the extent. The side bevels are inside the cell;
        # neighboring blocks never project beyond its horizontal footprint.
        _face(m,[(-.5,-.5,WALL_H),(.5,-.5,WALL_H),(.5,.5,WALL_H),(-.5,.5,WALL_H)],(155,146,126))
        _face(m,[(-.5,.5,0),(.5,.5,0),(.5,-.5,0),(-.5,-.5,0)],WALL_GROUT)
    return m

def _trimesh(native):
    import numpy as np
    import trimesh
    vertices=[]; faces=[]; colors=[]
    for face in native.faces:
        # Independent vertices per triangle preserve discrete polygon colors
        # and flat shading. Faces here are convex quads.
        for i in range(1,len(face.indices)-1):
            tri=(face.indices[0],face.indices[i],face.indices[i+1])
            start=len(vertices)
            for index in tri:
                x,y,z=native.vertices[index]
                vertices.append((x,z,-y))
                colors.append((*face.color,255))
            faces.append((start,start+1,start+2))
    out=trimesh.Trimesh(vertices=np.asarray(vertices),faces=np.asarray(faces),
                        vertex_colors=np.asarray(colors,dtype=np.uint8),process=False)
    return out

def _annotate_glb(blob):
    # glTF 2.0 asset extras preserve the game-to-GLB unit contract in-file.
    magic,version,length=struct.unpack_from('<4sII',blob,0)
    assert (magic,version,length)==(b'glTF',2,len(blob))
    size,kind=struct.unpack_from('<I4s',blob,12)
    assert kind==b'JSON'
    doc=json.loads(blob[20:20+size].decode('utf-8').rstrip(' \x00'))
    doc['asset']['extras']={'units':'1 GLB metre = 1 game tile unit; numeric interchange only',
                            'axis_conversion':'native (X,Y,Z) to glTF (X,Z,-Y); Y up',
                            'source':'prison_tiles.py; polygon faces triangulated'}
    js=json.dumps(doc,separators=(',',':')).encode('utf-8')
    js+=b' '*((-len(js))%4)
    rest=blob[20+size:]
    return struct.pack('<4sII',b'glTF',2,20+len(js)+len(rest))+struct.pack('<I4s',len(js),b'JSON')+js+rest

def export_all():
    import trimesh
    overview=trimesh.Scene()
    counts={}
    for kind in ('wall','floor'):
        for variant in (1,2,3):
            native=build_tile(kind,variant)
            name=f'prison_{kind}_v{variant}'
            shape=_trimesh(native)
            (HERE/(name+'.glb')).write_bytes(_annotate_glb(trimesh.Scene(shape).export(file_type='glb')))
            counts[name]={'native_Face':len(native.faces),'glb_triangles':len(shape.faces)}
            # Native y +1.6 places walls behind the floor row in 3D review.
            matrix=trimesh.transformations.translation_matrix(((variant-2)*1.35,0,-(1.6 if kind=='wall' else 0)))
            overview.add_geometry(shape,node_name=name,geom_name=name,transform=matrix)
    (HERE/'prison_overview.glb').write_bytes(_annotate_glb(overview.export(file_type='glb')))
    for name,value in counts.items(): print(name,value)

if __name__=='__main__':
    export_all()
