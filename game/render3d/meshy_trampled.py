"""Isolated trampled-grass draft. Requires the stage10 game's game.render3d.geometry.
Native coordinates: x/y horizontal, z up, one cell = 1. No game files modified.
"""
from __future__ import annotations
import math
import random
from game.render3d.geometry import Mesh, box

REGIONS = ('sewers', 'prison', 'caves', 'city', 'halls')
# Derived from visible tufts in the original Pixel Dungeon atlas; Halls is red-orange.
PALETTES = {
    'sewers': ((72,118,60),(89,153,74),(58,93,48)),
    'prison': ((106,114,61),(128,139,74),(80,92,48)),
    'caves': ((79,78,39),(125,140,67),(90,100,48)),
    'city': ((86,114,61),(120,146,76),(104,146,76)),
    'halls': ((140,47,0),(153,76,0),(103,1,18)),
}

# Blade placement is deliberately sparse rather than a tall grass model. Three
# variants change cluster positions, lengths and orientations but keep their IDs.
def build_trampled(region: str, variant: int) -> Mesh:
    if region not in REGIONS or variant not in (1, 2, 3):
        raise ValueError('region or variant not supported')
    ri = REGIONS.index(region)
    rng = random.Random(24510 + variant * 113 + ri * 31)
    mesh = Mesh()
    centers = [(-.28,-.22),(.10,-.26),(-.17,.15),(.24,.20)]
    # Small asymmetries emulate isolated broken bits, not tall erect blades.
    for cluster,(cx,cy) in enumerate(centers):
        cx += rng.uniform(-.035,.035); cy += rng.uniform(-.035,.035)
        base_angle = rng.uniform(-math.pi, math.pi)
        for blade in range(3):
            angle = base_angle + (blade-1)*rng.uniform(.35,.75)
            if region == 'halls': angle = (blade-1)*.12 + rng.uniform(-.10,.10)
            length = rng.uniform(.105,.17)
            width = rng.uniform(.036,.054)
            z0 = .007 + blade*.003
            height = rng.uniform(.014,.029)
            offx = cx + (blade-1)*.037*math.sin(base_angle)
            offy = cy - (blade-1)*.037*math.cos(base_angle)
            color = PALETTES[region][(blade+cluster+variant) % 3]
            piece = box(length,width,height,color,z0=z0,top=color).rotated_z(angle)
            mesh.add(piece,offset=(offx,offy,0))
            pid = f'patch_{cluster+1}_blade_{blade+1}'
            mesh.parts[-1].id = pid
            mesh.face_parts[-len(piece.faces):] = [pid]*len(piece.faces)
    return mesh
