"""Weapon models derived from the item sprites themselves.

The software renderer has no texture support: every face carries one flat
colour.  So instead of painting a sprite onto a plane, each sprite is turned
into a small voxel relief:

* the alpha mask (or colour key, for the GIFs) is reduced to a pixel grid
  whose longest side is ``GRID`` cells,
* every opaque cell keeps the dominant colour of the source pixels it covers,
* a distance transform gives each cell a thickness: a cell in the middle of a
  rock or a hammer head is as deep as it is wide, while a blade edge, a chain
  link or a cord stays thin, so the model is the solid the picture shows and
  not a flat plate,
* a weapon with a haft is drawn diagonally on the wiki, so its relief is
  rotated onto the principal axis and stood upright, pommel down,
* a hurled object without a haft (a shuriken, a stone, a force cube, a bolas
  or a boomerang) is laid flat instead: its picture becomes the top face, the
  way such a thing rests on the floor or in the palm.

The front view is therefore exactly the sprite, just held the way a weapon is
held.  Weapon sprites are what the wiki pages show, so the 3D model and the
picture cannot drift apart.

Not every weapon is a relief: the melee weapons the player carries most of the
run and the compact icons keep hand-built geometry.  Which key uses which kind
of model is decided in one place, `game.render3d.models._CRAFTED_WEAPONS`.
"""

from __future__ import annotations

import math
import os
import sys
from collections import deque

import pygame

from game.render3d.geometry import Mesh, box, shade

# Cells along the longest side of the sprite.  24 keeps a hilt, a blade tip and
# a chain link recognisable; runs of equal cells are merged back into single
# boxes, so a weapon stays around a few hundred faces.
GRID = 24
# Model length when a weapon has no entry in SPRITE_LENGTHS.
MODEL_HEIGHT = 0.72
# Depth is taken from the silhouette itself, in cells: a cell's half depth is
# its distance to the outline times DEPTH_RATIO, capped so a big round sprite
# becomes a pebble rather than a ball.  A blade edge, a cord and a chain link
# come out thin; a rock, a club head and a hammer head come out solid.
DEPTH_RATIO = 0.90
MIN_HALF_DEPTH = 0.35
MAX_HALF_DEPTH = 8.0

# Hurled objects with no haft: there is no pommel to stand them on and no grip
# to close around, so they keep the pose they are drawn in and lie flat.
FLAT_WEAPONS = frozenset({
    "shuriken", "throwing_stone", "force_cube",
    "bolas", "boomerang", "heavy_boomerang",
})
# The wiki renders sit on a soft dark drop shadow at alpha 102; only the solid
# 255 pixels are the weapon itself.
ALPHA_CUTOFF = 160
# Some images carry no alpha at all and use a flat coloured backdrop instead;
# anything within this distance of that colour is cut away.
BACKGROUND_TOLERANCE = 46

# A sprite only carries a silhouette, not a size: a dagger and a greatsword
# both fill their frame.  These are the real lengths in model units, so the
# sprite relief keeps the relative sizes the weapons have in the dungeon.
SPRITE_LENGTHS: dict[str, float] = {
    # tiny thrown things
    "dart": 0.34, "tipped_dart": 0.34, "incendiary_dart": 0.34,
    "curare_dart": 0.34, "shuriken": 0.36, "throwing_stone": 0.32,
    "throwing_knife": 0.36, "kunai": 0.38, "poisoned_throwing_knife": 0.36,
    # short blades and fists
    "dagger": 0.46, "dirk": 0.46, "poisoned_dagger": 0.46,
    "knuckleduster": 0.42, "sai": 0.48, "sickle": 0.50,
    # hurled mid-size
    "throwing_club": 0.52, "tomahawk": 0.50, "bolas": 0.52,
    "boomerang": 0.54, "heavy_boomerang": 0.58, "throwing_hammer": 0.56,
    "force_cube": 0.42, "throwing_spear": 0.86, "javelin": 0.88,
    "fishing_spear": 0.84, "trident": 0.92,
    # one-handed melee
    "worn_shortsword": 0.52, "shortsword": 0.55, "hand_axe": 0.58,
    "mace": 0.60, "scimitar": 0.68, "rapier": 0.74, "katana": 0.86,
    "wakizashi": 0.58, "ninjato": 0.72, "light_hammer": 0.58,
    "crossbow": 0.72, "whip": 0.80, "pickaxe": 0.78,
    # long and two-handed
    "sword": 0.80, "longsword": 0.88, "broadsword": 0.88,
    "battle_axe": 0.86, "war_hammer": 0.84, "runic_blade": 0.84,
    "war_scythe": 0.96, "glaive": 1.00, "spear": 1.00,
    "quarterstaff": 0.98, "mage_staff": 0.98, "cudgel": 0.70,
    "greatsword": 1.00, "greataxe": 1.02, "stone_gauntlet": 0.44,
    "assassins_blade": 0.56,
}

# game weapon key -> sprite file below assets/weapons/
SPRITE_WEAPONS: dict[str, str] = {
    # melee
    "worn_shortsword": "melee/worn_shortsword.png",
    "dagger": "melee/dagger.png",
    "knuckleduster": "melee/studded_gloves.png",
    "rapier": "melee/rapier.png",
    "mage_staff": "melee/mage_staff.png",
    "shortsword": "melee/shortsword.png",
    "hand_axe": "melee/hand_axe.png",
    "spear": "melee/spear.png",
    "dirk": "melee/dirk.png",
    "quarterstaff": "melee/quarterstaff.png",
    "sickle": "melee/sickle.png",
    "pickaxe": "melee/pickaxe.png",
    "sword": "melee/sword.png",
    "mace": "melee/mace.png",
    "scimitar": "melee/scimitar.png",
    "sai": "melee/sai.png",
    "whip": "melee/whip.png",
    "longsword": "melee/longsword.png",
    "battle_axe": "melee/battle_axe.png",
    "flail": "melee/flail.png",
    "assassins_blade": "melee/assassins_blade.png",
    "runic_blade": "melee/runic_blade.png",
    "crossbow": "melee/crossbow.png",
    "katana": "melee/katana.png",
    "greatsword": "melee/greatsword.png",
    "war_hammer": "melee/war_hammer.png",
    "glaive": "melee/glaive.png",
    "greataxe": "melee/greataxe.png",
    "stone_gauntlet": "melee/stone_gauntlet.png",
    "war_scythe": "melee/war_scythe.png",
    # thrown
    "dart": "thrown/dart.png",
    "throwing_knife": "thrown/throwing_knife.png",
    "throwing_stone": "thrown/throwing_stone.png",
    "fishing_spear": "thrown/fishing_spear.png",
    "throwing_club": "thrown/throwing_club.png",
    "shuriken": "thrown/shuriken.png",
    "tipped_dart": "thrown/tipped_dart.gif",
    "throwing_spear": "thrown/throwing_spear.png",
    "kunai": "thrown/kunai.png",
    "bolas": "thrown/bolas.png",
    "javelin": "thrown/javelin.png",
    "tomahawk": "thrown/tomahawk.png",
    "heavy_boomerang": "thrown/heavy_boomerang.png",
    "trident": "thrown/trident.png",
    "throwing_hammer": "thrown/throwing_hammer.png",
    "force_cube": "thrown/force_cube.png",
    # Variants the wiki draws with a shared picture: they reuse the sprite of
    # the weapon they are a version of, so the silhouette stays canonical.
    "poisoned_dagger": "melee/dagger.png",
    "broadsword": "melee/longsword.png",
    "incendiary_dart": "thrown/dart.png",
    "curare_dart": "thrown/dart.png",
    "poisoned_throwing_knife": "thrown/throwing_knife.png",
    "boomerang": "thrown/heavy_boomerang.png",
}


def _asset_path(relative: str) -> str:
    """Resolve ``melee/sword.png`` against the assets folder, wherever it is.

    A frozen build always sets ``sys._MEIPASS``; the bundled game keeps its
    ``assets`` tree there.  A build that does *not* bundle the sprites (the
    packed item viewer) still has ``_MEIPASS`` set, so trusting it blindly made
    every sprite lookup fail and every weapon fall back to the generic model.
    Look for the packaged copy first, then the one beside the executable, in
    the working directory and in the source tree.
    """
    relative = relative.replace("\\", "/")
    bases: list[str] = []
    packaged = getattr(sys, "_MEIPASS", None)
    if packaged:
        bases.append(packaged)
    executable = getattr(sys, "executable", "")
    if executable:
        bases.append(os.path.dirname(os.path.abspath(executable)))
    bases.append(os.getcwd())
    bases.append(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
    for base in bases:
        candidate = os.path.join(base, "assets", "weapons", relative)
        if os.path.isfile(candidate):
            return candidate
    return os.path.join(bases[0], "assets", "weapons", relative)


def _backdrops(surface: pygame.Surface) -> tuple[tuple[int, int, int], ...]:
    """Colour keys of the sprite, for the few images that replace alpha with one.

    Every downloaded sprite has either an alpha channel or a colour key (the
    tipped dart GIF is the latter), so no further guessing is needed.  A keyed
    image also gets black cut away: GIFs keep the wiki's soft drop shadow as
    solid black, where the PNG renders leave it at alpha 102 and the alpha
    cutoff drops it.  Without this a keyed sprite gains a black halo.
    """
    key = surface.get_colorkey()
    if key is None or len(key) < 3:
        return ()
    return ((key[0], key[1], key[2]), (0, 0, 0))


def _is_weapon_pixel(colour: pygame.Color, backdrops) -> bool:
    if colour.a < ALPHA_CUTOFF:
        return False
    for backdrop in backdrops:
        distance = sum((c - b) ** 2 for c, b in zip(colour[:3], backdrop))
        if distance <= BACKGROUND_TOLERANCE ** 2:
            return False
    return True


def _grid(surface: pygame.Surface) -> list[list[tuple[int, int, int] | None]]:
    """Reduce the sprite to a GRID-sized colour grid, ignoring the backdrop."""
    backdrops = _backdrops(surface)
    pixels: list[tuple[int, int, pygame.Color]] = []
    for y in range(surface.get_height()):
        for x in range(surface.get_width()):
            colour = surface.get_at((x, y))
            if _is_weapon_pixel(colour, backdrops):
                pixels.append((x, y, colour))
    if not pixels:
        return []

    # The weapon's own bounding box, so a padded sprite does not shrink the
    # model into the middle of the frame.
    min_x = min(x for x, _y, _colour in pixels)
    max_x = max(x for x, _y, _colour in pixels)
    min_y = min(y for _x, y, _colour in pixels)
    max_y = max(y for _x, y, _colour in pixels)
    crop_w = max_x - min_x + 1
    crop_h = max_y - min_y + 1
    scale = GRID / float(max(crop_w, crop_h))
    cols = max(1, round(crop_w * scale))
    rows = max(1, round(crop_h * scale))

    counts: list[list[dict[tuple[int, int, int], int]]] = \
        [[{} for _ in range(cols)] for _ in range(rows)]
    opaque: list[list[int]] = [[0] * cols for _ in range(rows)]
    for x, y, colour in pixels:
        row = min(rows - 1, int((y - min_y) * rows / crop_h))
        col = min(cols - 1, int((x - min_x) * cols / crop_w))
        key = (colour.r, colour.g, colour.b)
        bucket = counts[row][col]
        bucket[key] = bucket.get(key, 0) + 1
        opaque[row][col] += 1

    # A cell is part of the silhouette once a real share of it is covered;
    # averaging away a one-pixel outline would drop thin blades and string.
    area = (crop_w / cols) * (crop_h / rows)
    grid: list[list[tuple[int, int, int] | None]] = [[None] * cols for _ in range(rows)]
    for row in range(rows):
        for col in range(cols):
            if opaque[row][col] < area * 0.28:
                continue
            grid[row][col] = max(counts[row][col].items(),
                                 key=lambda item: item[1])[0]
    return grid


def _bridge_gaps(grid: list[list[tuple[int, int, int] | None]]):
    """Fill the one-cell holes a thin diagonal haft leaves in the grid.

    A spear shaft is a two-pixel line in the sprite; reduced to ``GRID`` cells
    it can lose a cell and turn the haft into a dotted chain of beads.  A
    missing cell whose two *diagonal* neighbours are part of the weapon sits on
    that line, so it is filled from them.  Only diagonal pairs count: the open
    middle of a shuriken is bounded by orthogonal neighbours and stays open.
    """
    rows, cols = len(grid), len(grid[0])
    filled = [row[:] for row in grid]
    for row in range(1, rows - 1):
        for col in range(1, cols - 1):
            if grid[row][col] is not None:
                continue
            for (dr1, dc1), (dr2, dc2) in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
                first = grid[row + dr1][col + dc1]
                second = grid[row + dr2][col + dc2]
                if first is None or second is None:
                    continue
                filled[row][col] = tuple((a + b) // 2 for a, b in zip(first, second))
                break
    return filled


def _depths(grid: list[list[tuple[int, int, int] | None]]) -> list[list[int]]:
    """Distance (in cells) from every opaque cell to the nearest empty cell."""
    rows, cols = len(grid), len(grid[0])
    dist = [[0] * cols for _ in range(rows)]
    queue: deque[tuple[int, int]] = deque()
    for row in range(rows):
        for col in range(cols):
            if grid[row][col] is None:
                queue.append((row, col))
    while queue:
        row, col = queue.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = row + dr, col + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if grid[nr][nc] is None or dist[nr][nc]:
                continue
            dist[nr][nc] = dist[row][col] + 1
            queue.append((nr, nc))
    return dist


def _principal_angle(grid) -> float:
    """Angle of the sprite's long axis from the horizontal, in radians.

    Round, symmetric sprites (shuriken, stone, cube, gauntlets) have no long
    axis; rotating them would only scramble the pixel grid, so they keep the
    orientation they were drawn in (0 radians).
    """
    rows, cols = len(grid), len(grid[0])
    xs: list[float] = []
    zs: list[float] = []
    for row in range(rows):
        for col in range(cols):
            if grid[row][col] is not None:
                xs.append(col + 0.5)
                zs.append(rows - row - 0.5)
    count = len(xs)
    mean_x = sum(xs) / count
    mean_z = sum(zs) / count
    var_x = sum((x - mean_x) ** 2 for x in xs) / count
    var_z = sum((z - mean_z) ** 2 for z in zs) / count
    cov = sum((x - mean_x) * (z - mean_z) for x, z in zip(xs, zs)) / count
    # Eigenvalues of the 2x2 covariance matrix: the spread along the long and
    # the short axis.  Their ratio says whether "long axis" means anything.
    middle = (var_x + var_z) / 2.0
    spread = math.hypot((var_x - var_z) / 2.0, cov)
    big, small = middle + spread, max(middle - spread, 1e-6)
    if big / small < 1.7:
        return 0.0
    return 0.5 * math.atan2(2.0 * cov, var_x - var_z)


def _half_depth(dist_cell: int) -> float:
    """Half the depth, in cells, of a cell ``dist_cell`` cells inside the edge.

    The sprite only gives a silhouette, so the cross-section has to come from
    the outline: a cell in the middle of a rock is as deep as it is wide, a
    cell on a blade edge or a chain link stays thin.  One fixed slab for every
    cell is what used to turn a shuriken, a stone and a hammer into the same
    flat blade.
    """
    return max(MIN_HALF_DEPTH, min(MAX_HALF_DEPTH, DEPTH_RATIO * dist_cell))


def _depth_band(dist_cell: int) -> float:
    """Depth in a handful of steps, so runs of cells still merge into a box.

    Every cell keeps its own silhouette colour, but the depth only changes
    every other cell: a hurled model stays a few hundred faces instead of a
    thousand, and the body still rounds off towards the outline.
    """
    return _half_depth(min(1 + 2 * ((max(1, dist_cell) - 1) // 2), 9))


def _relief(grid, dist) -> Mesh:
    """Voxel relief in cell units: x and z in cells, thickness in cells."""
    rows, cols = len(grid), len(grid[0])
    mesh = Mesh()
    for row in range(rows):
        z_bottom = rows - row - 1
        col = 0
        while col < cols:
            colour = grid[row][col]
            if colour is None:
                col += 1
                continue
            band = _depth_band(dist[row][col])
            # Merge a run of cells that share colour and depth into one box:
            # the flat face of a blade and the round body of a rock both stay
            # a few hundred boxes.
            run = 1
            while (col + run < cols and grid[row][col + run] == colour
                   and _depth_band(dist[row][col + run]) == band):
                run += 1
            mesh.add(box(run * 1.04, band * 2.0, 1.04,
                         shade(colour, 0.90), z0=0.0, top=colour),
                     offset=(col + run / 2.0, 0.0, z_bottom))
            col += run
    return mesh


def _flatten(mesh: Mesh) -> Mesh:
    """Lay a compact sprite flat: its picture becomes the object's top face."""
    mesh = mesh.rotated_x(-math.pi / 2.0)
    xs = [v[0] for v in mesh.vertices]
    ys = [v[1] for v in mesh.vertices]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    mesh = mesh.scaled(1.0 / span)
    xs = [v[0] for v in mesh.vertices]
    ys = [v[1] for v in mesh.vertices]
    zs = [v[2] for v in mesh.vertices]
    return mesh.translated((-(min(xs) + max(xs)) / 2.0,
                            -(min(ys) + max(ys)) / 2.0,
                            -min(zs)))


def _upright(mesh: Mesh, grid, angle: float) -> Mesh:
    """Rotate the relief onto its long axis, stand it up, normalise its height."""
    if angle:
        mesh = mesh.rotated_y(angle)
    # Which end is the pommel?  The grip cells come from the bottom of the
    # sprite; if the rotation put them on top, flip the model over.
    rows = len(grid)
    grip_rows = range(rows - max(1, rows // 7), rows)
    grip_xs, grip_zs = [], []
    for row in grip_rows:
        for col, colour in enumerate(grid[row]):
            if colour is not None:
                grip_xs.append(col + 0.5)
                grip_zs.append(rows - row - 0.5)
    if grip_xs:
        gx = sum(grip_xs) / len(grip_xs)
        gz = sum(grip_zs) / len(grip_zs)
        ca, sa = math.cos(angle), math.sin(angle)
        rotated_z = -gx * sa + gz * ca
        zs = [v[2] for v in mesh.vertices]
        if rotated_z > (min(zs) + max(zs)) / 2.0:
            mesh = mesh.rotated_y(math.pi)

    # A long, flat sprite can end up wider than tall; turn it a quarter turn.
    xs = [v[0] for v in mesh.vertices]
    zs = [v[2] for v in mesh.vertices]
    if max(zs) - min(zs) < max(xs) - min(xs):
        mesh = mesh.rotated_y(-math.pi / 2)

    zs = [v[2] for v in mesh.vertices]
    span = max(zs) - min(zs)
    mesh = mesh.scaled(1.0 / span)

    # Stand it on the floor, with the pommel directly over the origin so a hand
    # can close around it.
    zs = [v[2] for v in mesh.vertices]
    low = min(zs)
    band = [v for v in mesh.vertices if v[2] <= low + 0.18]
    grip_x = sum(v[0] for v in band) / len(band)
    return mesh.translated((-grip_x, 0.0, -low))


def mesh_from_sprite(relative: str, height: float = MODEL_HEIGHT,
                     flat: bool = False) -> Mesh | None:
    """Build the voxel relief for one sprite file, or ``None`` if unreadable.

    ``flat`` lays a haftless hurled object on the floor plane instead of
    standing it on a grip it does not have.
    """
    path = _asset_path(relative)
    if not os.path.isfile(path):
        return None
    try:
        surface = pygame.image.load(path)
    except pygame.error:
        return None
    grid = _grid(surface)
    if not grid:
        return None
    grid = _bridge_gaps(grid)
    mesh = _relief(grid, _depths(grid))
    if not mesh.faces:
        return None
    if flat:
        return _flatten(mesh).scaled(height)
    return _upright(mesh, grid, _principal_angle(grid)).scaled(height)


def sprite_height(key: str) -> float:
    """Model length of the weapon behind ``key``, in model units."""
    return SPRITE_LENGTHS.get(key, MODEL_HEIGHT)


def grip_height(height: float) -> float:
    """Where the palm closes on a sprite model of ``height`` model units.

    The mesh stands on z = 0 with the pommel over the origin, so the hand takes
    it just above the butt cap.
    """
    return max(0.02, min(0.09, height * 0.06))


__all__ = ["FLAT_WEAPONS", "SPRITE_WEAPONS", "SPRITE_LENGTHS", "grip_height",
           "mesh_from_sprite", "sprite_height"]
