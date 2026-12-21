"""Isolated visual-only regional barricades, using the game's native Mesh.

Tile coordinates: X,Y horizontal, Z up; centre of cell is (0,0).
These candidates deliberately do NOT preserve the original barricade editor
part semantics or transforms. Never silently apply saved part overrides to them.
No game registry, collision or dungeon generation code is modified here.
"""
from game.render3d.geometry import Mesh, box, shade

REGIONS = ('sewers', 'prison', 'caves', 'city', 'halls')
# Muted wooden palette sampled/visually matched to the supplied five sprites.
PALETTES = {
    'sewers': ((112,92,43), (79,68,38), (139,116,59)),
    'prison': ((113,83,59), (78,59,46), (144,107,74)),
    'caves':  ((105,91,83), (72,62,58), (132,116,104)),
    'city':   ((123,91,63), (83,65,52), (151,113,79)),
    'halls':  ((121,80,67), (78,54,51), (153,100,82)),
}

def build_barricade(region: str, variant: int = 1) -> Mesh:
    if region not in PALETTES: raise ValueError('unknown region')
    if variant not in (1,2,3): raise ValueError('variant must be 1, 2 or 3')
    wood, dark, light = PALETTES[region]
    m = Mesh()
    # Five staggered upright scrap boards. Their mild offsets / cuts are the
    # only variant differences; all variants remain a pile of wooden planks.
    shift = (0.0, 0.012, -0.012)[variant-1]
    heights = ((.71,.80,.76,.69,.79),(.76,.72,.80,.73,.77),(.70,.78,.72,.80,.74))[variant-1]
    for i, (x, h) in enumerate(zip((-.36,-.18,0.,.18,.36), heights)):
        col = (wood,light,wood,dark,wood)[i]
        plank = box(.145,.10,h,col,z0=0.)
        m.add(plank, offset=(x + shift*((i%2)*2-1), .025, .025 + .012*(i%2)))
    # Two thick, separated front rails like the lower horizontal sprite bands.
    m.add(box(.94,.12,.135,light,z0=.105),offset=(0.,-.065,0.))
    m.add(box(.89,.11,.115,wood,z0=.285),offset=(shift,-.064,0.))
    # Shorter, upper offset boards and small irregular ends.
    m.add(box(.53,.10,.105,wood,z0=.625),offset=(.12-shift,-.048,0.))
    m.add(box(.33,.095,.100,light,z0=.725),offset=(-.25+shift,-.04,0.))
    m.add(box(.15,.11,.18,dark,z0=0.),offset=(-.39,-.015,0.))
    m.add(box(.15,.11,.15,wood,z0=0.),offset=(.39,-.015,0.))
    # Subtle thin timber strips are actual geometry, not UV or color masks.
    for i, (x,y,z,w) in enumerate(((-.22,-.127,.148,.28),(.24,-.127,.150,.23),(-.22,-.121,.325,.21),(.20,-.100,.666,.18))):
        m.add(box(w,.012,.013,shade(dark,1.12),z0=z+shift*(i%2)),offset=(x,y,0.))
    return m
