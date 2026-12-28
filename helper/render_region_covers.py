"""Paint the five region covers shown while the hero changes floors.

The pictures are staged from the game's own models and lit offline: a z-buffer
finds the visible surface, then every pixel gets point lights with shadows,
haze around the flames, ambient occlusion and bloom.  Far too slow for play,
which is why the results are stored as JPEGs in ``assets/ui/region_covers``.

Run:  python helper/render_region_covers.py [region ...] [--draft]
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from game.render3d import scenery_props as props  # noqa: E402
from game.render3d.geometry import Mesh, cone, cylinder, shade  # noqa: E402
from game.render3d.models import build_model  # noqa: E402

OUT = ROOT / "assets" / "ui" / "region_covers"
SIZE = (1280, 720)
PLAIN, BRICK, SLAB, ROCK, WATER, LAVA, RUG = range(7)


class Scene:
    def __init__(self) -> None:
        self.tris: list = []
        self.colors: list = []
        self.mats: list = []
        self.glows: list = []
        self.lights: list = []          # (pos, colour, power, halo)
        self.eye, self.look, self.fov = (0.0, -6.0, 1.5), (0.0, 4.0, 1.3), 62.0
        self.ambient, self.fog = (0.05, 0.05, 0.06), (0.02, 0.03, 0.03)
        self.density, self.haze = 0.05, 0.05
        self.exposure = 0.75

    def poly(self, points, color, mat=PLAIN, glow=0.0) -> None:
        for k in range(1, len(points) - 1):
            self.tris.append((points[0], points[k], points[k + 1]))
            self.colors.append(color[:3])
            self.mats.append(mat)
            self.glows.append(glow)

    def mesh(self, mesh: Mesh, at=(0, 0, 0), yaw=0.0, scale=1.0, tint=1.0,
             mat=PLAIN, glow=1.0) -> None:
        c, s = math.cos(yaw), math.sin(yaw)
        spots = [(at[0] + (x * c - y * s) * scale, at[1] + (x * s + y * c) * scale,
                  at[2] + z * scale) for x, y, z in mesh.vertices]
        for face in mesh.faces:
            self.poly([spots[i] for i in face.indices],
                      tuple(min(255, v * tint) for v in face.color), mat,
                      face.glow * glow)

    def model(self, key, at, yaw=0.0, scale=1.0, color=(150, 140, 130), tint=1.0,
              glow=1.0) -> None:
        self.mesh(build_model(key, color), at, yaw, scale, tint, glow=glow)

    def light(self, pos, color, power, halo=0.25) -> None:
        """``halo``: how much of it the air scatters (1 for open flames)."""
        self.lights.append((pos, color, power, halo))

    def sheet(self, corner, u, v, nu, nv, color, mat, bump=0.0, seed=1, glow=0.0):
        """A subdivided parallelogram, optionally roughened along its normal."""
        rng = random.Random(seed)
        n = np.cross(u, v)
        n = n / (np.linalg.norm(n) or 1.0)
        grid = [[tuple(np.array(corner) + np.array(u) * i / nu + np.array(v) * j / nv
                       + n * rng.uniform(-bump, bump)) for j in range(nv + 1)]
                for i in range(nu + 1)]
        for i in range(nu):
            for j in range(nv):
                self.poly([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]],
                          color, mat, glow)

    def box(self, x0, y0, z0, x1, y1, z1, color, mat=PLAIN) -> None:
        a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        for p, q in ((a, b), (b, c), (c, d), (d, a)):
            self.poly([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], color, mat)
        self.poly([(*p, z1) for p in (a, b, c, d)], color, mat)
        self.poly([(*p, z0) for p in (d, c, b, a)], color, mat)

    def vault(self, radius, spring, y0, y1, step, color, ribs=0, segments=18) -> None:
        """A round ceiling along y, with thicker ribs every few steps."""
        def ring(r):
            return [(math.cos(math.pi * k / segments) * r,
                     spring + math.sin(math.pi * k / segments) * r)
                    for k in range(segments + 1)]
        outer = ring(radius)
        y = y0
        while y < y1:
            for (xa, za), (xb, zb) in zip(outer, outer[1:]):
                self.poly([(xa, y, za), (xb, y, zb), (xb, y + step, zb),
                           (xa, y + step, za)], color, BRICK)
            y += step
        if ribs:
            inner, y = ring(radius - 0.22), y0 + ribs
            while y < y1:
                for (oa, ob), (ia, ib) in zip(zip(outer, outer[1:]), zip(inner, inner[1:])):
                    for yy in (y, y + 0.4):
                        self.poly([(oa[0], yy, oa[1]), (ob[0], yy, ob[1]),
                                   (ib[0], yy, ib[1]), (ia[0], yy, ia[1])],
                                  shade(color, 1.25), BRICK)
                    self.poly([(ia[0], y, ia[1]), (ib[0], y, ib[1]),
                               (ib[0], y + 0.4, ib[1]), (ia[0], y + 0.4, ia[1])],
                              shade(color, 1.25), BRICK)
                y += ribs

    def torch(self, x, y, z, power=5.0, color=(1.0, 0.56, 0.22)) -> None:
        side = 0.16 if x < 0 else -0.16
        self.mesh(cylinder(0.035, 0.34, (92, 62, 38), 8), (x + side, y, z - 0.34))
        for k, (r, h, tone) in enumerate(((0.09, 0.30, (255, 120, 30)),
                                          (0.05, 0.22, (255, 226, 130)))):
            flame = cone(r, h, tone, 8)
            self.mesh(flame, (x + side, y - 0.02 * k, z))
            self.glows[-len(flame.faces):] = [1.5] * len(flame.faces)
        self.light((x + side * 1.6, y, z + 0.16), color, power, 1.0)


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------
def _raster(tris, eye, right, up, forward, focal, w, h, shift=(0.0, 0.0)):
    """Nearest triangle per pixel, as a depth map and an index map."""
    rel = tris - np.asarray(eye)
    cam = np.stack([rel @ right, rel @ up, rel @ forward], axis=-1)
    depth = np.full((h, w), 1e9, np.float32)
    index = np.full((h, w), -1, np.int32)
    ok = (cam[..., 2] > 0.06).all(axis=1)
    z = np.where(cam[..., 2] > 0.06, cam[..., 2], 1.0)
    sx = w / 2 + cam[..., 0] / z * focal
    sy = h / 2 - cam[..., 1] / z * focal
    ok &= (sx.max(1) >= 0) & (sx.min(1) < w) & (sy.max(1) >= 0) & (sy.min(1) < h)
    inv = 1.0 / z
    for t in np.nonzero(ok)[0]:
        x, y, iz = sx[t], sy[t], inv[t]
        area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if abs(area) < 1e-6:
            continue
        x0, x1 = max(0, int(x.min())), min(w - 1, int(x.max()) + 1)
        y0, y1 = max(0, int(y.min())), min(h - 1, int(y.max()) + 1)
        if x1 < x0 or y1 < y0:
            continue
        px = np.arange(x0, x1 + 1) + 0.5
        py = (np.arange(y0, y1 + 1) + 0.5)[:, None]
        b1 = ((px - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (py - y[0])) / area
        b2 = ((x[1] - x[0]) * (py - y[0]) - (px - x[0]) * (y[1] - y[0])) / area
        b0 = 1.0 - b1 - b2
        d = b0 * iz[0] + b1 * iz[1] + b2 * iz[2]
        inside = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4) & (d > 1e-6)
        dist = np.where(inside, 1.0 / np.where(d > 1e-6, d, 1.0), 1e9)
        part = depth[y0:y1 + 1, x0:x1 + 1]
        near = dist < part
        part[near] = dist[near]
        index[y0:y1 + 1, x0:x1 + 1][near] = t
    return depth, index


_AXES = [np.array(a, float) for a in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0),
                                      (0, 0, 1), (0, 0, -1))]


def _shadow_cube(tris, pos, res):
    faces = []
    for f in _AXES:
        up = np.array((0, 0, 1.0)) if abs(f[2]) < 0.5 else np.array((0, 1.0, 0))
        right = np.cross(f, up)
        faces.append((f, right, up, _raster(tris, pos, right, up, f, res / 2, res, res)[0]))
    return faces


def _lit(faces, pos, points, res):
    """Share of light reaching each point (soft 9-tap lookup)."""
    out = np.ones(len(points), np.float32)
    rel = points - np.asarray(pos)
    axis = np.abs(rel).argmax(1)
    sign = rel[np.arange(len(rel)), axis] < 0
    which = axis * 2 + sign
    for k, (f, right, up, depth) in enumerate(faces):
        pick = np.nonzero(which == k)[0]
        if not len(pick):
            continue
        r = rel[pick]
        z = np.maximum(r @ f, 1e-3)
        u = res / 2 + (r @ right) / z * res / 2
        v = res / 2 - (r @ up) / z * res / 2
        total = np.zeros(len(pick), np.float32)
        for du in (-1.6, 0.0, 1.6):
            for dv in (-1.6, 0.0, 1.6):
                a = np.clip((u + du).astype(int), 0, res - 1)
                b = np.clip((v + dv).astype(int), 0, res - 1)
                total += z < depth[b, a] * 1.012 + 0.05
        out[pick] = total / 9.0
    return out


def _noise(p, seed=0):
    """Smooth value noise in three dimensions."""
    cell = np.floor(p).astype(np.int64)
    f = p - cell
    f = f * f * (3 - 2 * f)
    total = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                q = cell + (dx, dy, dz)
                n = (q[:, 0] * 374761393 + q[:, 1] * 668265263
                     + q[:, 2] * 1274126177 + seed * 9176) & 0x7FFFFFFF
                n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
                value = ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
                weight = (np.where(dx, f[:, 0], 1 - f[:, 0])
                          * np.where(dy, f[:, 1], 1 - f[:, 1])
                          * np.where(dz, f[:, 2], 1 - f[:, 2]))
                total = total + value * weight
    return total


def _surface(mat, p, n, color):
    """Masonry joints, slabs, rock grain and cloth stripes in world space."""
    grain = _noise(p * 3.0) * 0.5 + _noise(p * 9.0, 3) * 0.3 + _noise(p * 23.0, 7) * 0.2
    tone = 0.78 + 0.44 * grain
    side = np.abs(n)
    u = np.where(side[:, 0] > side[:, 1], p[:, 1], p[:, 0])
    v = np.where(side[:, 2] > 0.75, p[:, 1], p[:, 2])
    u = np.where(side[:, 2] > 0.75, p[:, 0], u)
    for kind, wide, tall, joint in ((BRICK, 0.62, 0.27, 0.030), (SLAB, 0.95, 0.80, 0.030)):
        pick = mat == kind
        if not pick.any():
            continue
        row = np.floor(v[pick] / tall)
        uu = u[pick] / wide + 0.5 * (row % 2) + 0.17 * np.sin(row * 2.4)
        fu, fv = uu % 1.0, (v[pick] / tall) % 1.0
        edge = np.minimum(np.minimum(fu, 1 - fu) * wide, np.minimum(fv, 1 - fv) * tall)
        stone = np.sin(np.floor(uu) * 12.99 + row * 78.23) * 43758.5
        wear = 0.80 + 0.36 * (stone - np.floor(stone))
        tone[pick] *= wear * np.clip(0.30 + edge / joint * 0.7, 0.30, 1.0)
    pick = mat == ROCK
    if pick.any():
        q = p[pick]
        ridge = np.abs(_noise(q * 1.6, 5) - 0.5) * 2
        tone[pick] *= 0.62 + 0.62 * ridge
    pick = mat == RUG
    if pick.any():
        x = np.abs(p[pick, 0])
        stripe = (np.abs(x - x.max() * 0.80) < 0.07)
        color[pick] = np.where(stripe[:, None], (0.62, 0.42, 0.12), color[pick])
    return color * tone[:, None]


def _blur(image, radius):
    """Three box passes per axis: close to a Gaussian at any radius."""
    size = max(1, int(round(radius)))
    out = image.astype(np.float32)
    for axis in (0, 1, 0, 1, 0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (size + 1, size)
        run = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis, dtype=np.float64)
        n = run.shape[axis]
        out = ((np.take(run, range(2 * size + 1, n), axis)
                - np.take(run, range(0, n - 2 * size - 1), axis))
               / (2 * size + 1)).astype(np.float32)
    return out


def render(scene: Scene, size=SIZE, over=2, cube=640) -> Image.Image:
    w, h = size[0] * over, size[1] * over
    tris = np.array(scene.tris, np.float64)
    colors = (np.array(scene.colors, np.float32) / 255.0) ** 2.2
    mats, glows = np.array(scene.mats), np.array(scene.glows, np.float32)
    eye = np.array(scene.eye, float)
    forward = np.array(scene.look, float) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0, 0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    focal = w / 2 / math.tan(math.radians(scene.fov) / 2)
    depth, index = _raster(tris, eye, right, up, forward, focal, w, h)

    gx = (np.arange(w) + 0.5 - w / 2) / focal
    gy = (h / 2 - np.arange(h) - 0.5) / focal
    rays = (forward + gx[None, :, None] * right + gy[:, None, None] * up)
    size_ = np.linalg.norm(rays, axis=-1)
    hit = index >= 0
    ids = index[hit]
    points = eye + rays[hit] * depth[hit][:, None]
    normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    n = normal[ids]
    view = rays[hit] / size_[hit][:, None]
    n = np.where((n * view).sum(1, keepdims=True) > 0, -n, n)
    mat = mats[ids]
    albedo = _surface(mat, points, n, colors[ids].copy())
    wet = np.where(mat == WATER, 1.0, np.where(mat == SLAB, 0.25, 0.06))
    ripple = np.stack([_noise(points * 5.0, 11) - 0.5, _noise(points * 5.0, 12) - 0.5,
                       np.zeros(len(points))], 1)
    n = n + ripple * np.where(mat == WATER, 0.30, np.where(mat == ROCK, 0.5, 0.10))[:, None]
    n /= np.linalg.norm(n, axis=1, keepdims=True)

    # Crevices: a pixel deeper than its surroundings gets less ambient light.
    flat = np.minimum(depth, 60.0)[..., None]
    crease = np.zeros((h, w), np.float32)
    for radius in (6 * over, 20 * over):
        crease += np.clip((flat - _blur(flat, radius))[..., 0] / (0.05 * flat[..., 0] + 0.15),
                          0, 1)
    ao = 1.0 - 0.42 * np.clip(crease[hit], 0, 1.6)

    out = albedo * np.array(scene.ambient) * (0.55 + 0.45 * n[:, 2:3]) * 3.0 * ao[:, None]
    haze = np.zeros((h, w, 3), np.float32)
    unit = rays / size_[..., None]
    reach = np.where(hit, depth, 60.0) * size_
    for pos, tint, power, halo in scene.lights:
        tint = np.array(tint, np.float32)
        to = np.array(pos) - points
        gap2 = (to * to).sum(1)
        d = to / np.sqrt(gap2)[:, None]
        lit = _lit(_shadow_cube(tris, pos, cube), pos, points, cube)
        fall = power / (0.35 + gap2) * lit
        diffuse = np.clip((n * d).sum(1), 0, None)
        half = d - view
        half /= np.linalg.norm(half, axis=1, keepdims=True)
        shine = np.clip((n * half).sum(1), 0, None) ** 40 * wet * 1.6
        out += ((albedo * (diffuse * ao)[:, None] + shine[:, None]) * fall[:, None] * tint)
        # Light scattered by the air along the view ray (closed form).
        rel = np.array(pos) - eye
        b = unit @ rel
        side = np.sqrt(np.maximum((rel @ rel) - b * b, 0.0) + 0.03)
        beam = (np.arctan((reach - b) / side) + np.arctan(b / side)) / side
        haze += (beam * power * halo * scene.haze * 0.10)[..., None] * tint
    glow = glows[ids][:, None]
    out = out + colors[ids] * glow * 2.2
    pick = mat == LAVA
    if pick.any():
        q = points[pick]
        crust = _noise(q * 1.3, 21) * 0.6 + _noise(q * 4.0, 22) * 0.4
        heat = np.clip((0.62 - crust) * 4.0, 0.02, 1.4)[:, None]
        out[pick] = heat * np.array((3.4, 0.95, 0.14)) + (1 - np.minimum(heat, 1)) * 0.03
    image = np.zeros((h, w, 3), np.float32) + np.array(scene.fog, np.float32)
    mist = np.exp(-scene.density * reach[hit])[:, None]
    image[hit] = out * mist + np.array(scene.fog) * (1 - mist)
    image = (image + haze) * scene.exposure
    image += _blur(np.clip(image - 0.75, 0, 4), 9 * over) * 0.55 \
        + _blur(np.clip(image - 0.75, 0, 4), 32 * over) * 0.35
    image = image * (2.51 * image + 0.03) / (image * (2.43 * image + 0.59) + 0.14)
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    image *= np.clip(1.10 - 0.42 * (xx ** 2 * 0.75 + yy ** 2), 0, 1)[..., None]
    image = np.clip(image, 0, 1) ** (1 / 2.2)
    picture = Image.fromarray((image * 255).astype(np.uint8))
    return picture.resize(size, Image.LANCZOS)


# ---------------------------------------------------------------------------
# The five scenes
# ---------------------------------------------------------------------------
def sewers() -> Scene:
    s = Scene()
    s.eye, s.look, s.fov = (0.55, -3.6, 1.75), (-0.15, 6.0, 1.25), 68
    s.ambient, s.fog = (0.035, 0.055, 0.045), (0.015, 0.05, 0.035)
    s.density, s.haze, s.exposure = 0.045, 0.045, 0.62
    stone = (118, 116, 92)
    s.vault(3.3, 1.35, -5, 19, 0.8, stone, ribs=4.0)
    for side in (-1, 1):
        s.sheet((3.3 * side, -5, -0.7), (0, 24, 0), (0, 0, 2.05), 30, 3, stone, BRICK)
        s.sheet((1.35 * side, -5, 0.0), (1.95 * side, 0, 0), (0, 24, 0), 3, 30,
                (112, 106, 84), SLAB)
        s.sheet((1.35 * side, -5, -0.7), (0, 24, 0), (0, 0, 0.7), 30, 1, (92, 88, 70), BRICK)
        s.box(1.27 * side - 0.10, -5, 0.0, 1.27 * side + 0.10, 19, 0.09, (128, 122, 98), SLAB)
    s.sheet((-1.35, -5, -0.30), (2.7, 0, 0), (0, 24, 0), 6, 50, (28, 82, 58), WATER, 0.012)
    # The far mouth: a round grate against a pale green light.
    s.sheet((-3.4, 19, -0.8), (6.8, 0, 0), (0, 0, 5.6), 8, 8, (96, 180, 128), PLAIN, glow=0.35)
    for x in np.arange(-3, 3.1, 0.55):
        s.box(x - 0.06, 18.4, -0.7, x + 0.06, 18.5, 4.8, (26, 30, 26))
    for z in (0.6, 1.9, 3.2):
        s.box(-3.3, 18.38, z, 3.3, 18.5, z + 0.12, (26, 30, 26))
    s.light((0, 17.2, 1.8), (0.42, 1.0, 0.62), 26)
    # Side pipes pouring into the channel.
    for x, y in ((-3.25, 3.2), (3.25, 7.0)):
        d = 1 if x < 0 else -1
        for k in range(14):
            a, b = math.tau * k / 14, math.tau * (k + 1) / 14
            for r0, x0, x1 in ((0.62, x - 0.1 * d, x + 0.55 * d), (0.46, x, x + 0.55 * d)):
                s.poly([(x0, y + math.cos(a) * r0, 1.25 + math.sin(a) * r0),
                        (x0, y + math.cos(b) * r0, 1.25 + math.sin(b) * r0),
                        (x1, y + math.cos(b) * r0, 1.25 + math.sin(b) * r0),
                        (x1, y + math.cos(a) * r0, 1.25 + math.sin(a) * r0)],
                       (120, 84, 54), ROCK)
        rng = random.Random(int(y))
        for k in range(11):
            yy = y - 0.40 + 0.072 * k
            drop = [(x + (0.5 + 0.95 * t) * d, yy,
                     1.02 - 0.18 * t - 1.15 * t * t) for t in np.linspace(0, 1, 9)]
            for p, q in zip(drop, drop[1:]):
                s.poly([p, (p[0], p[1] + 0.073, p[2]), (q[0], q[1] + 0.073, q[2]), q],
                       (92, 170, 120), WATER, 0.10)
    s.torch(-3.2, 0.6, 1.85, 5.5)
    s.torch(3.2, 3.0, 1.85, 5.0)
    s.torch(-3.2, 8.5, 1.85, 5.0)
    s.torch(3.2, 12.0, 1.85, 5.0)
    s.model("goo", (0.05, 4.6, -0.55), 0.2, 1.35, (74, 104, 84), 1.6)
    s.light((0.2, 3.0, 1.9), (0.62, 1.0, 0.62), 2.2)
    s.model("rat", (-2.05, 0.5, 0.0), 2.6, 1.05, (112, 92, 74))
    s.model("rat", (-2.55, 1.7, 0.0), 2.2, 0.95, (96, 84, 76))
    s.model("rat", (1.95, 1.2, 0.0), -2.5, 1.0, (120, 98, 80))
    s.model("gnoll", (2.45, 5.6, 0.0), 0.5, 1.05, (126, 104, 66))
    s.model("crab", (-2.3, 4.6, 0.0), 0.5, 0.9, (150, 78, 58))
    for x, y in ((2.75, 0.2), (2.35, -0.35), (-2.75, 6.4)):
        s.mesh(props.barrel(), (x, y, 0), 0.4 * x, 1.0)
    for k in range(26):                         # weeds along the kerb
        rng = random.Random(k)
        x, y = rng.choice((-1, 1)) * rng.uniform(1.4, 3.2), rng.uniform(-2.5, 14)
        s.mesh(props.tall_grass("sewers", k % 3, 0.28), (x, y, 0), rng.random() * 6, 0.8)
    return s


def prison() -> Scene:
    s = Scene()
    s.eye, s.look, s.fov = (-0.75, -4.2, 1.55), (0.35, 6.0, 1.45), 66
    s.ambient, s.fog = (0.035, 0.042, 0.065), (0.018, 0.026, 0.05)
    s.density, s.haze = 0.05, 0.05
    stone, iron = (112, 106, 108), (44, 44, 52)
    s.sheet((-2.6, -6, 0), (5.2, 0, 0), (0, 24, 0), 8, 30, (104, 98, 96), SLAB)
    s.vault(2.6, 2.35, -6, 18, 1.0, stone, ribs=3.0)
    s.sheet((-2.7, 18, 0), (5.4, 0, 0), (0, 0, 5.2), 8, 8, stone, BRICK)
    for side in (-1, 1):
        x = 2.6 * side
        for y in np.arange(-6, 18, 3.0):
            s.box(min(x, x + 0.6 * side), y - 0.45, 0, max(x, x + 0.6 * side), y + 0.45, 2.4,
                  stone, BRICK)
            s.box(min(x - 0.16 * side, x), y - 0.32, 0, max(x - 0.16 * side, x), y + 0.32, 2.4,
                  shade(stone, 1.15), BRICK)
            s.box(min(x, x + 0.6 * side), y + 0.45, 2.02, max(x, x + 0.6 * side), y + 2.55, 2.45,
                  stone, BRICK)
            for k in range(8):                  # the cell's bars
                yy = y + 0.62 + k * 0.25
                s.mesh(cylinder(0.030, 2.05, iron, 6), (x + 0.1 * side, yy, 0))
            for z in (0.62, 1.42):
                s.box(x + 0.1 * side - 0.03, y + 0.45, z, x + 0.1 * side + 0.03, y + 2.55,
                      z + 0.06, iron)
            # The cell behind them.
            s.sheet((x, y + 0.4, 0), (2.4 * side, 0, 0), (0, 2.2, 0), 3, 3, (84, 80, 80), SLAB)
            s.sheet((x + 2.4 * side, y + 0.4, 0), (0, 2.2, 0), (0, 0, 2.4), 3, 3,
                    (84, 80, 84), BRICK)
            for yy in (y + 0.4, y + 2.6):
                s.sheet((x, yy, 0), (2.4 * side, 0, 0), (0, 0, 2.4), 3, 3, (84, 80, 84), BRICK)
            s.sheet((x, y + 0.4, 2.4), (2.4 * side, 0, 0), (0, 2.2, 0), 2, 2, (60, 58, 60), BRICK)
    for side, y in ((1, 1.5), (-1, 4.5), (1, 7.5), (-1, 10.5)):   # moonlight in cells
        s.light((4.4 * side, y, 1.9), (0.36, 0.58, 1.0), 5.5)
    s.light((0.0, 15.6, 2.4), (0.45, 0.85, 0.55), 9)
    s.torch(-2.44, 0.0, 1.75, 4.6)
    s.torch(2.44, 3.0, 1.75, 4.6)
    s.torch(-2.44, 9.0, 1.75, 4.6)
    s.torch(2.44, 12.0, 1.75, 4.0)
    s.model("bone_skeleton", (-1.35, 0.9, 0), 0.35, 1.12, (214, 206, 182))
    s.model("bone_skeleton", (1.55, 2.4, 0), -0.45, 1.12, (206, 198, 176))
    s.model("skeleton", (0.95, 4.3, 0), -0.2, 1.1, (200, 194, 172))
    s.model("necromancer", (-0.1, 7.2, 0), 0.0, 1.35, (74, 48, 92), 1.2)
    s.model("dm100", (-1.4, 5.6, 0), 0.4, 1.0, (122, 116, 104))
    s.mesh(props.hanging_skeleton(), (3.35, 1.4, 0), -1.3, 1.1)
    s.mesh(props.hanging_skeleton(), (-3.3, 4.7, 0), 1.3, 1.1)
    for x, y, z in ((1.25, 1.0, 2.0), (-1.2, 6.8, 2.2), (0.9, 10.2, 2.3)):
        s.mesh(props.hanging_cage(), (x, y, z), 0.5, 1.0)
        s.mesh(cylinder(0.02, 2.6, iron, 6), (x, y, z + 1.0))
    for k, (x, y) in enumerate(((-2.1, 2.6), (1.9, 0.0), (2.1, 6.0), (-0.4, 2.6))):
        s.mesh(props.bone_pile(), (x, y, 0), k * 1.7, 0.85)
    return s


def caves() -> Scene:
    s = Scene()
    s.eye, s.look, s.fov = (-0.4, -5.0, 1.9), (0.2, 6.0, 1.75), 70
    s.ambient, s.fog = (0.035, 0.042, 0.055), (0.022, 0.032, 0.045)
    s.density, s.haze = 0.040, 0.050
    rng = random.Random(4)
    rock = (112, 96, 78)
    seed = np.random.RandomState(3)
    bumps = seed.rand(64, 64)

    def lumps(x, y):
        a, b = x * 0.9 + 30, y * 0.9 + 20
        i, j = int(a), int(b)
        u, v = a - i, b - j
        grid = ((bumps[i % 64, j % 64] * (1 - u) + bumps[(i + 1) % 64, j % 64] * u) * (1 - v)
                + (bumps[i % 64, (j + 1) % 64] * (1 - u)
                   + bumps[(i + 1) % 64, (j + 1) % 64] * u) * v)
        return grid

    def height(x, y):
        return lumps(x, y) * 0.42 + max(0.0, abs(x) - 2.4) ** 1.7 * 0.42 - 0.2

    def roof(x, y):
        return 6.6 - abs(x) ** 1.7 * 0.15 - lumps(y + 9, x) * 0.9

    step = 0.45
    for y in np.arange(-6, 17, step):
        for x in np.arange(-7.2, 7.2, step):
            quad = [(x, y), (x + step, y), (x + step, y + step), (x, y + step)]
            s.poly([(a, b, height(a, b)) for a, b in quad], rock, ROCK)
            s.poly([(a, b, roof(a, b))
                    for a, b in quad], (92, 80, 68), ROCK)
    s.sheet((-9, 17, -1), (18, 0, 0), (0, 0, 9), 20, 12, (90, 78, 66), ROCK, 0.35, 8)

    def spike(x, y, z, tall, wide, down=False):
        sides, rows = 7, 4
        spin = rng.random() * 6
        rings = []
        for r in range(rows + 1):
            t = r / rows
            rings.append([(x + math.cos(spin + math.tau * k / sides) * wide * (1 - t) ** 1.25
                           + 0.03, y + math.sin(spin + math.tau * k / sides) * wide
                           * (1 - t) ** 1.25, z + (-tall if down else tall) * t)
                          for k in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for k in range(sides):
                m = (k + 1) % sides
                s.poly([a[k], a[m], b[m], b[k]], shade(rock, rng.uniform(0.85, 1.15)), ROCK)

    for _ in range(26):
        x = rng.choice((-1, 1)) * rng.uniform(2.6, 5.4)
        y = rng.uniform(-1.5, 15)
        spike(x, y, height(x, y) - 0.2, rng.uniform(0.7, 2.4), rng.uniform(0.18, 0.46))
    for _ in range(54):
        x, y = rng.uniform(-5, 5), rng.uniform(-2, 15)
        spike(x, y, roof(x, y) + 0.1, rng.uniform(0.8, 2.9), rng.uniform(0.14, 0.40),
              True)

    def crystals(x, y, color, power):
        base = height(x, y)
        for k in range(6):
            a, r = rng.random() * 6.3, rng.uniform(0.05, 0.42)
            cx, cy, tall = x + math.cos(a) * r, y + math.sin(a) * r, rng.uniform(0.4, 1.15)
            lean = rng.uniform(-0.25, 0.25)
            ring = [(cx + math.cos(math.tau * j / 6) * 0.10, cy + math.sin(math.tau * j / 6) * 0.10)
                    for j in range(6)]
            for j in range(6):
                p, q = ring[j], ring[(j + 1) % 6]
                s.poly([(*p, base - 0.1), (*q, base - 0.1), (q[0] + lean, q[1], base + tall),
                        (p[0] + lean, p[1], base + tall)], shade(color, 0.8 + 0.08 * j), PLAIN, 0.30)
                s.poly([(p[0] + lean, p[1], base + tall), (q[0] + lean, q[1], base + tall),
                        (cx + lean * 1.2, cy, base + tall + 0.22)], color, PLAIN, 0.5)
        s.light((x * 0.93, y - 0.35, base + 0.85), tuple(c / 255 for c in color), power)

    crystals(-3.1, 1.6, (70, 190, 255), 6.0)
    crystals(3.4, 4.6, (90, 170, 255), 6.0)
    crystals(-3.4, 8.2, (170, 110, 255), 6.5)
    s.model("dm300", (0.35, 8.6, height(0.35, 8.6)), 0.0, 1.9, (126, 118, 108), 1.15)
    s.light((0.2, 6.2, 2.6), (1.0, 0.42, 0.16), 8.0)
    s.light((0.4, 13.8, 2.8), (1.0, 0.50, 0.20), 22.0)
    s.model("gnoll_brute", (-1.55, 1.3, height(-1.55, 1.3)), 0.4, 1.05, (134, 98, 58))
    s.model("gnoll_brute", (1.75, 2.3, height(1.75, 2.3)), -0.5, 1.05, (120, 92, 62))
    s.model("gnoll", (2.35, 0.6, height(2.35, 0.6)), -0.7, 0.95, (140, 112, 70))
    s.model("spider", (-2.3, 3.8, height(-2.3, 3.8)), 0.7, 1.1, (70, 62, 78))
    for x, y, z in ((-1.7, 4.0, 3.3), (0.7, 3.2, 3.7), (1.9, 5.6, 3.5)):
        s.model("bat", (x, y, z), 0.3 * x, 1.15, (92, 74, 88))
    s.light((-0.4, -2.6, 2.3), (1.0, 0.70, 0.42), 6.5, 0.0)
    return s


def dwarven() -> Scene:
    s = Scene()
    s.eye, s.look, s.fov = (-1.05, -5.2, 1.65), (0.25, 7.0, 1.95), 64
    s.ambient, s.fog = (0.055, 0.044, 0.034), (0.05, 0.034, 0.02)
    s.density, s.haze, s.exposure = 0.026, 0.028, 0.50
    stone, gold = (140, 118, 92), (206, 158, 64)
    s.sheet((-7, -7, 0), (14, 0, 0), (0, 25, 0), 18, 32, (126, 104, 80), SLAB)
    s.sheet((-0.95, -7, 0.015), (1.9, 0, 0), (0, 19.2, 0), 4, 30, (128, 22, 26), RUG)
    s.sheet((-7, 18, 0), (14, 0, 0), (0, 0, 8.5), 16, 10, stone, BRICK)
    for side in (-1, 1):
        s.sheet((7 * side, -7, 0), (0, 25, 0), (0, 0, 8.5), 30, 10, (118, 98, 78), BRICK)
        for y in np.arange(-4.5, 17, 3.2):
            x = 3.0 * side
            s.box(x - 0.52, y - 0.52, 0, x + 0.52, y + 0.52, 0.42, shade(stone, 0.9), SLAB)
            s.box(x - 0.44, y - 0.44, 0.42, x + 0.44, y + 0.44, 0.52, gold)
            ring = [(math.cos(math.tau * k / 8 + 0.39) * 0.36,
                     math.sin(math.tau * k / 8 + 0.39) * 0.36) for k in range(8)]
            for z in np.arange(0.52, 4.6, 0.58):
                for k in range(8):
                    a, b = ring[k], ring[(k + 1) % 8]
                    s.poly([(x + a[0], y + a[1], z), (x + b[0], y + b[1], z),
                            (x + b[0], y + b[1], z + 0.58), (x + a[0], y + a[1], z + 0.58)],
                           stone, BRICK)
            s.box(x - 0.44, y - 0.44, 4.55, x + 0.44, y + 0.44, 4.67, gold)
            s.box(x - 0.56, y - 0.56, 4.67, x + 0.56, y + 0.56, 5.1, shade(stone, 0.95), SLAB)
            for k in range(10):                 # arches between the columns
                a, b = math.pi * k / 10, math.pi * (k + 1) / 10
                pa = (y + 1.6 - math.cos(a) * 1.35, 5.1 + math.sin(a) * 1.0)
                pb = (y + 1.6 - math.cos(b) * 1.35, 5.1 + math.sin(b) * 1.0)
                s.poly([(x - 0.4, *pa), (x - 0.4, *pb), (x + 0.4, *pb), (x + 0.4, *pa)], stone,
                       BRICK)
                for xx in (x - 0.4, x + 0.4):
                    s.poly([(xx, *pa), (xx, *pb), (xx, pb[0], 7.0), (xx, pa[0], 7.0)], stone,
                           BRICK)
    s.sheet((-7, -7, 8.0), (14, 0, 0), (0, 25, 0), 8, 14, (84, 70, 56), BRICK)
    for z, y0 in ((0.22, 11.6), (0.44, 12.2), (0.66, 12.8)):
        s.box(-2.3 + z, y0, 0, 2.3 - z, 18, z, shade(stone, 1.05), SLAB)
    s.mesh(props.throne(), (0, 14.6, 0.66), 0.0, 1.9)
    s.model("dwarf_king", (0, 12.9, 0.66), 0.0, 1.75, (188, 146, 74), 1.2)
    s.light((0, 11.0, 4.2), (1.0, 0.78, 0.42), 15, 0.08)
    for side in (-1, 1):
        for y in (0.3, 6.7):
            s.mesh(props.flaming_brazier(), (1.95 * side, y, 0), 0.0, 1.0)
            s.light((1.95 * side, y - 0.1, 1.25), (1.0, 0.56, 0.22), 5.2, 1.0)
        s.mesh(props.ritual_banner(), (1.75 * side, 11.0, 0), 0.0, 1.5)
        s.mesh(props.statue((150, 130, 104)), (4.7 * side, 3.5, 0), 0.6 * -side, 1.7)
        s.light((5.4 * side, 8.0, 3.0), (0.40, 0.62, 1.0), 7)
        for k, y in enumerate((-1.2, 1.3, 9.8, 12.2)):
            s.mesh(props.bookshelf(k % 3 + 1, "normal", 0),
                   (6.7 * side, y, 0), math.pi / 2 * side, 1.6)
    s.model("dwarf_guard", (-1.55, 2.6, 0), 0.35, 1.1, (150, 118, 80))
    s.model("dwarf_guard", (1.6, 4.0, 0), -0.4, 1.1, (150, 118, 80))
    s.model("ghoul_dwarf", (2.35, 1.7, 0), -0.7, 1.1, (124, 134, 104))
    s.model("golem", (-3.9, 8.6, 0), 0.5, 1.5, (128, 116, 100))
    s.light((-0.6, -3.2, 3.0), (1.0, 0.76, 0.50), 5.0, 0.0)
    return s


def hell() -> Scene:
    s = Scene()
    s.eye, s.look, s.fov = (0.35, -5.2, 2.05), (0.0, 7.0, 1.75), 68
    s.ambient, s.fog = (0.075, 0.026, 0.026), (0.075, 0.018, 0.016)
    s.density, s.haze, s.exposure = 0.020, 0.030, 0.50
    rng = random.Random(9)
    black = (86, 58, 56)
    s.sheet((-16, -7, -0.75), (32, 0, 0), (0, 34, 0), 20, 24, (240, 90, 20), LAVA)
    # A causeway of broken slabs over the lava.
    y = -6.0
    while y < 9.0:
        deep = rng.uniform(0.9, 1.5)
        left, right = -1.75 - rng.uniform(0, 0.5), 1.75 + rng.uniform(0, 0.5)
        s.box(left, y, -0.75, right, y + deep - 0.05, rng.uniform(-0.05, 0.03), black, SLAB)
        y += deep
    for k in range(20):
        a = math.tau * k / 20
        b = math.tau * (k + 1) / 20
        for r0, r1, z in ((0.0, 3.4, 0.10), (3.4, 4.4, -0.05)):
            s.poly([(math.cos(a) * r0, 12 + math.sin(a) * r0, z),
                    (math.cos(a) * r1, 12 + math.sin(a) * r1, z),
                    (math.cos(b) * r1, 12 + math.sin(b) * r1, z),
                    (math.cos(b) * r0, 12 + math.sin(b) * r0, z)], black, SLAB)
            s.poly([(math.cos(a) * r1, 12 + math.sin(a) * r1, -0.8),
                    (math.cos(b) * r1, 12 + math.sin(b) * r1, -0.8),
                    (math.cos(b) * r1, 12 + math.sin(b) * r1, z),
                    (math.cos(a) * r1, 12 + math.sin(a) * r1, z)], black, BRICK)

    def fang(x, y, z, tall, wide, bend, down=False):
        rings = []
        for r in range(7):
            t = r / 6
            rings.append([(x + bend * t * t + math.cos(math.tau * k / 6) * wide * (1 - t),
                           y + math.sin(math.tau * k / 6) * wide * (1 - t),
                           z + (-1 if down else 1) * tall * t) for k in range(6)])
        for a, b in zip(rings, rings[1:]):
            for k in range(6):
                m = (k + 1) % 6
                s.poly([a[k], a[m], b[m], b[k]], shade(black, rng.uniform(0.7, 1.1)), ROCK)

    for side in (-1, 1):
        for y in (-1.0, 2.2, 5.6, 9.0):
            fang((3.6 + 0.35 * (y % 2)) * side, y, -0.9, rng.uniform(3.4, 5.2), 0.62,
                 -1.9 * side)
        for y in (0.6, 7.4):
            s.mesh(props.skull_pillar(), (2.05 * side, y, 0.0), -0.4 * side, 1.15)
        for y in (3.9,):
            s.mesh(props.flaming_brazier(), (1.75 * side, y, 0.0), 0.0, 1.0)
            s.light((1.75 * side, y - 0.1, 1.3), (1.0, 0.42, 0.14), 5.5, 1.0)
    for _ in range(40):
        x, y = rng.uniform(-11, 11), rng.uniform(4, 24)
        if abs(x) > 4.6 or y > 17:
            fang(x, y, -0.9, rng.uniform(1.5, 6.5), rng.uniform(0.4, 1.0), rng.uniform(-1, 1))
    for _ in range(40):
        fang(rng.uniform(-11, 11), rng.uniform(1, 22), 8.6, rng.uniform(1.0, 3.4),
             rng.uniform(0.3, 0.8), 0.0, True)
    s.sheet((-16, -7, 8.6), (32, 0, 0), (0, 34, 0), 26, 26, (60, 38, 40), ROCK, 0.3, 3)
    s.sheet((-16, 27, -2), (32, 0, 0), (0, 0, 12), 26, 10, (92, 40, 36), ROCK, 0.6, 5)
    s.model("yog", (0, 12.4, 0.3), 0.0, 2.35, (150, 46, 48), 1.15, 1.2)
    s.light((0, 8.0, 3.4), (1.0, 0.42, 0.34), 16, 0.05)
    s.light((0, 20, 3.0), (1.0, 0.34, 0.12), 60)
    for x, y in ((-3.0, 1.0), (3.0, 3.0), (-3.2, 7.0), (3.4, 9.0), (-7, 13), (7, 13)):
        s.light((x, y, 0.1), (1.0, 0.40, 0.10), 4.5, 0.12)
    s.model("ripper", (-1.05, 1.4, 0.0), 0.35, 1.15, (140, 60, 54))
    s.model("succubus", (1.15, 2.7, 0.0), -0.35, 1.15, (170, 66, 84))
    s.model("evil_eye", (-1.25, 5.0, 0.5), 0.3, 1.2, (170, 70, 70))
    s.model("scorpio", (1.2, 6.4, 0.0), -0.4, 1.1, (120, 60, 46))
    s.light((0.2, -3.2, 2.8), (1.0, 0.56, 0.40), 5.0, 0.0)
    return s


SCENES = {"sewers": sewers, "prison": prison, "caves": caves, "dwarven": dwarven,
          "hell": hell}


def main() -> int:
    names = [a for a in sys.argv[1:] if a in SCENES] or list(SCENES)
    draft = "--draft" in sys.argv
    out = Path(next((a[6:] for a in sys.argv if a.startswith("--out=")), OUT))
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        scene = SCENES[name]()
        picture = render(scene, (640, 360), 1, 256) if draft else render(scene)
        picture.save(out / f"{name}.jpg", quality=90)
        print(name, len(scene.tris), "triangles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
