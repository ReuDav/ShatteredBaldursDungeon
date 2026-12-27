"""Building blocks of the dungeon scenery.

Every model made with this kit is a hollow shell:

* only surfaces that can be seen exist: no undersides, no faces between two
  touching parts and no interior;
* ornaments are cut into a surface as a pixel pattern (``plate``) instead of
  being laid over it, so nothing overlaps and nothing flickers;
* where something stands on a top surface, ``deck`` leaves a hole under it;
* neighbouring faces of a part share their vertices.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Face, Mesh, shade

PX = 1.0 / 16.0

# Baked light: the top is brightest, the front (-Y) neutral.
_TONE = {"t": 1.14, "n": 1.0, "w": 0.92, "e": 0.84, "s": 0.78, "b": 0.58}


def rects(cells) -> list[tuple[int, int, int, int, object]]:
    """Cut a pixel grid into few rectangles: (column, row, width, height, value).

    Both scan directions are tried and the smaller result is kept.  ``None``
    cells stay empty.
    """
    def scan(grid):
        height, width = len(grid), len(grid[0])
        done = [[value is None for value in row] for row in grid]
        out = []
        for y in range(height):
            for x in range(width):
                if done[y][x]:
                    continue
                value = grid[y][x]
                w = 1
                while x + w < width and not done[y][x + w] and grid[y][x + w] == value:
                    w += 1
                h = 1
                while y + h < height and all(
                        not done[y + h][i] and grid[y + h][i] == value
                        for i in range(x, x + w)):
                    h += 1
                for j in range(y, y + h):
                    for i in range(x, x + w):
                        done[j][i] = True
                out.append((x, y, w, h, value))
        return out

    rows = scan(cells)
    turned = scan([list(column) for column in zip(*cells)])
    if len(turned) < len(rows):
        return [(y, x, h, w, value) for x, y, w, h, value in turned]
    return rows


class Kit:
    """Collects faces into a Mesh, one recorded part per ``part()`` call."""

    def __init__(self) -> None:
        self.mesh = Mesh()
        self._turn = (1.0, 0.0, 0.0, 0.0)
        self._open()

    def _open(self) -> None:
        self._verts, self._index, self._faces = [], {}, []

    def part(self) -> "Kit":
        if self._faces:
            self.mesh.add(Mesh(self._verts, self._faces))
        self._open()
        return self

    def done(self) -> Mesh:
        return self.part().mesh

    def at(self, x: float = 0.0, y: float = 0.0, angle: float = 0.0) -> "Kit":
        """Move and turn everything that follows."""
        self._turn = (math.cos(angle), math.sin(angle), x, y)
        return self

    def face(self, points, color, glow: float = 0.0) -> None:
        ca, sa, ox, oy = self._turn
        indices = []
        for x, y, z in points:
            key = (round(x * ca - y * sa + ox, 5), round(x * sa + y * ca + oy, 5),
                   round(z, 5))
            index = self._index.get(key)
            if index is None:
                index = self._index[key] = len(self._verts)
                self._verts.append(key)
            if index not in indices:
                indices.append(index)
        if len(indices) >= 3:
            self._faces.append(Face(tuple(indices), tuple(color), glow))

    def box(self, x0, x1, y0, y1, z0, z1, color, sides="tnwes", top=None,
            glow=0.0) -> "Kit":
        """Block; ``sides`` lists the faces that can be seen (t n s w e b)."""
        quads = {
            "t": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
            "b": ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)),
            "n": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
            "s": ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
            "w": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            "e": ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
        }
        for side in sides:
            tint = top if side == "t" and top is not None else shade(color, _TONE[side])
            self.face(quads[side], tint, glow)
        return self

    def loft(self, levels, colors, sides: int = 8, top=None, bottom=None,
             glow: float = 0.0, spin: float = 0.5, skip=()) -> "Kit":
        """Hollow tube through ``levels`` (z, radius x[, radius y[, x, y]]).

        ``colors`` holds one colour per ring of faces, or a callable
        ``(ring, side) -> colour``.  ``top`` / ``bottom`` close the ends.
        """
        rings = []
        for level in levels:
            z, rx = level[0], level[1]
            ry = level[2] if len(level) > 2 else rx
            cx, cy = (level[3], level[4]) if len(level) > 4 else (0.0, 0.0)
            rings.append([(cx + rx * math.cos(math.tau * (i + spin) / sides),
                           cy + ry * math.sin(math.tau * (i + spin) / sides), z)
                          for i in range(sides)])
        for ring in range(len(rings) - 1):
            for i in range(sides):
                if i in skip:
                    continue
                j = (i + 1) % sides
                color = (colors(ring, i) if callable(colors)
                         else colors[ring % len(colors)])
                if color is None:
                    continue
                middle = math.tau * (i + spin + 0.5) / sides
                tone = 0.90 - 0.10 * math.sin(middle) - 0.05 * math.cos(middle)
                self.face((rings[ring][i], rings[ring][j],
                           rings[ring + 1][j], rings[ring + 1][i]),
                          shade(color, tone), glow)
        if top is not None:
            self.face(rings[-1], top, glow)
        if bottom is not None:
            self.face(rings[0][::-1], bottom, glow)
        return self

    def plate(self, rows, colors, origin, u, v, glow=()) -> "Kit":
        """Pixel picture as one flat, seamless surface.

        ``rows`` run top to bottom, one character per pixel; ``colors`` maps
        them (a missing character leaves a hole).  ``origin`` is the lower
        left corner, ``u`` and ``v`` span the whole picture and the surface
        faces u x v.  Characters in ``glow`` shine.
        """
        cells = [[char if char in colors else None for char in row] for row in rows]
        height, width = len(cells), len(cells[0])

        def point(x, y):
            a, b = x / width, 1.0 - y / height
            return tuple(origin[i] + u[i] * a + v[i] * b for i in range(3))

        for x, y, w, h, char in rects(cells):
            self.face((point(x, y + h), point(x + w, y + h),
                       point(x + w, y), point(x, y)), colors[char],
                      0.7 if char in glow else 0.0)
        return self

    def front(self, rows, colors, x0, x1, y, z0, z1, glow=()) -> "Kit":
        return self.plate(rows, colors, (x0, y, z0), (x1 - x0, 0, 0),
                          (0, 0, z1 - z0), glow)

    def deck(self, x0, x1, y0, y1, z, color, holes=(), glow: float = 0.0) -> "Kit":
        """Top surface with a hole wherever another part stands on it."""
        xs = sorted({x0, x1, *(min(max(h[i], x0), x1) for h in holes for i in (0, 1))})
        ys = sorted({y0, y1, *(min(max(h[i], y0), y1) for h in holes for i in (2, 3))})
        cells = [[None if any(h[0] < (xs[i] + xs[i + 1]) / 2 < h[1]
                              and h[2] < (ys[j] + ys[j + 1]) / 2 < h[3]
                              for h in holes) else 1
                  for i in range(len(xs) - 1)] for j in range(len(ys) - 1)]
        for x, y, w, h, _value in rects(cells):
            self.face(((xs[x], ys[y], z), (xs[x + w], ys[y], z),
                       (xs[x + w], ys[y + h], z), (xs[x], ys[y + h], z)),
                      color, glow)
        return self

    # --- small recurring shapes ------------------------------------------
    def flame(self, x, y, z, radius, height, sides: int = 4, skip=()) -> "Kit":
        """Burning tongue: orange foot, yellow tip."""
        return self.loft([(z, radius * 0.55, radius * 0.55, x, y),
                          (z + height * 0.36, radius, radius, x, y),
                          (z + height, 0.0, 0.0, x + radius * 0.25, y)],
                         [(232, 108, 34), (255, 196, 82)], sides, glow=0.8,
                         skip=skip)

    def gem(self, x, y, z, radius, height, color, sides: int = 4,
            glow: float = 0.6) -> "Kit":
        """Cut crystal standing on its point."""
        return self.loft([(z, radius * 0.45, radius * 0.45, x, y),
                          (z + height * 0.45, radius, radius, x, y),
                          (z + height, 0.0, 0.0, x, y)],
                         [shade(color, 0.72), color], sides, glow=glow)

    def skull(self, x, y, z, size, bone=(214, 204, 176), eyes=(34, 26, 26),
              back: bool = True, glow=()) -> "Kit":
        """Pixel skull looking at -Y; ``size`` is its width."""
        half = size / 2
        x0, x1, y0, y1, z1 = x - half, x + half, y - half * 0.9, y + half * 0.9, z + size
        self.front(("#####", "#o#o#", "#####", "x#x#x"),
                   {"#": bone, "o": eyes, "x": shade(bone, 0.62)},
                   x0, x1, y0, z, z1 - size * 0.12, glow)
        # Chamfered crown, cheeks and nape behind the painted face.
        brow, cut = z1 - size * 0.12, size * 0.14
        self.face(((x0, y0, brow), (x1, y0, brow), (x1 - cut, y0 + cut, z1),
                   (x0 + cut, y0 + cut, z1)), shade(bone, 1.08))
        self.face(((x0 + cut, y0 + cut, z1), (x1 - cut, y0 + cut, z1),
                   (x1 - cut, y1, z1), (x0 + cut, y1, z1)), shade(bone, 1.14))
        for outer, inner, tone in ((x0, x0 + cut, 0.92), (x1, x1 - cut, 0.84)):
            slope = ((outer, y1, brow), (outer, y0, brow), (inner, y0 + cut, z1),
                     (inner, y1, z1))
            cheek = ((outer, y1, z), (outer, y0, z), (outer, y0, brow), (outer, y1, brow))
            self.face(slope if outer == x0 else slope[::-1], shade(bone, tone * 1.08))
            self.face(cheek if outer == x0 else cheek[::-1], shade(bone, tone))
        if back:
            self.face(((x1, y1, z), (x0, y1, z), (x0, y1, brow), (x0 + cut, y1, z1),
                       (x1 - cut, y1, z1), (x1, y1, brow)), shade(bone, 0.74))
        return self
