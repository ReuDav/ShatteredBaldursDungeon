"""Isolated opaque-triangle depth-buffer experiment, not used by the game.

The input is camera-space (right, up, forward) with positive forward depth.
Only triangles are accepted. Clipping can produce a convex quad, triangulated
as a fan. Opaque RGB only: no lighting, fog, arbitrary n-gons, game scene,
transparency or integration. No dependencies beyond the game's existing pygame.
"""
from __future__ import annotations

from array import array
import math
import pygame


def clip_near(vertices, near=0.16):
    """Clip a convex camera-space polygon to forward depth >= near."""
    if near <= 0 or not math.isfinite(near):
        raise ValueError('near must be finite and positive')
    if not vertices:
        return []
    points = [tuple(map(float, p)) for p in vertices]
    if any(len(p) != 3 or not all(map(math.isfinite, p)) for p in points):
        raise ValueError('camera vertices must contain three finite values')
    out = []
    previous = points[-1]
    prev_inside = previous[2] >= near
    for current in points:
        inside = current[2] >= near
        if inside != prev_inside:
            t = (near - previous[2]) / (current[2] - previous[2])
            out.append((previous[0] + t * (current[0] - previous[0]),
                        previous[1] + t * (current[1] - previous[1]), near))
        if inside:
            out.append(current)
        previous, prev_inside = current, inside
    return out


def _edge(a, b, x, y):
    return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])


def _top_left(a, b):
    dy, dx = b[1] - a[1], b[0] - a[0]
    return dy < 0 or (dy == 0 and dx > 0)


class DepthPrototype:
    """Tiny reference rasterizer; per-pixel Python loops are intentionally slow.

    Screen triangles contain (x, y, visibility), where greater visibility is
    closer. Use reciprocal z for perspective and -z for orthographic projection;
    do not mix projection conventions in one buffer. Exact-depth ties keep the
    first drawn fragment. The framebuffer owns opaque colors only.
    """
    def __init__(self, width, height, background=(20, 20, 20)):
        if width <= 0 or height <= 0:
            raise ValueError('invalid framebuffer size')
        self.width, self.height = int(width), int(height)
        self.surface = pygame.Surface((self.width, self.height), depth=32)
        self.clear(background)

    def clear(self, background=(20, 20, 20)):
        self.surface.fill(background)
        self.depth = array('d', [-math.inf]) * (self.width * self.height)

    def draw_screen_triangle(self, vertices, color):
        """Draw one screen-space triangle; returns the number of depth writes."""
        if len(vertices) != 3 or len(color) != 3:
            raise ValueError('three vertices and an opaque RGB color required')
        p = [tuple(map(float, v)) for v in vertices]
        if any(len(v) != 3 or not all(map(math.isfinite, v)) for v in p):
            raise ValueError('screen vertices must contain three finite values')
        a,b,c = p
        area = _edge(a,b,c[0],c[1])
        if abs(area) < 1e-12:
            return 0
        if area < 0:
            b,c = c,b
            area = -area
        x0 = max(0, math.ceil(min(a[0],b[0],c[0]) - 0.5))
        x1 = min(self.width-1, math.floor(max(a[0],b[0],c[0]) - 0.5))
        y0 = max(0, math.ceil(min(a[1],b[1],c[1]) - 0.5))
        y1 = min(self.height-1, math.floor(max(a[1],b[1],c[1]) - 0.5))
        if x1 < x0 or y1 < y0:
            return 0
        tl0,tl1,tl2 = _top_left(b,c),_top_left(c,a),_top_left(a,b)
        inv_area = 1.0 / area
        pixels = pygame.PixelArray(self.surface)
        value = self.surface.map_rgb(color)
        buf, width, writes = self.depth, self.width, 0
        try:
            for y in range(y0,y1+1):
                py = y + 0.5
                for x in range(x0,x1+1):
                    px = x + 0.5
                    e0,e1,e2 = _edge(b,c,px,py),_edge(c,a,px,py),_edge(a,b,px,py)
                    if ((e0 > 0 or (e0 == 0 and tl0)) and
                        (e1 > 0 or (e1 == 0 and tl1)) and
                        (e2 > 0 or (e2 == 0 and tl2))):
                        score = (e0*a[2] + e1*b[2] + e2*c[2]) * inv_area
                        idx = y*width+x
                        if score > buf[idx]:
                            buf[idx] = score
                            pixels[x,y] = value
                            writes += 1
        finally:
            pixels.close()
        return writes

    def draw_view_triangle(self, vertices, color, focal, near=0.16):
        """Clip and project one perspective camera-space opaque triangle."""
        if len(vertices) != 3 or focal <= 0 or not math.isfinite(focal):
            raise ValueError('triangle and positive finite focal length required')
        polygon = clip_near(vertices, near)
        if len(polygon) < 3:
            return 0
        screen = [(self.width/2 + focal*x/z, self.height/2 - focal*y/z, 1.0/z)
                  for x,y,z in polygon]
        return sum(self.draw_screen_triangle((screen[0],screen[i],screen[i+1]),color)
                   for i in range(1,len(screen)-1))
