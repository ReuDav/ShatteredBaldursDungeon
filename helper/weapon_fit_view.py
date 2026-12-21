"""Interactive visual debug view for the weapon-fit harness.

Draws the dummy hero arm (real ``build_player_parts`` meshes), the real held
weapon mesh (including the articulated whip chain) and overlays:

* green/cyan cylinder: annotated hilt / grip zone (``grip_bounds``),
* cyan rings: arm / wrist / hand colliders,
* red marker + arrow: non-hilt contact point and contact normal (self-harm),
* red flash + draining HP bar: the dummy takes damage.

Controls: Space pause, N/P next/previous weapon, R restart, 1-4 jump to
idle / windup / snap / follow-through, V cycle whip variant, F5 write reports,
mouse drag rotate, wheel zoom, Esc quit.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from helper import weapon_fit_harness as harness  # noqa: E402
from game import whip_settings  # noqa: E402
from game.data.items import WEAPONS, split_upgrade  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d.models import build_player_parts  # noqa: E402
from game.render3d.renderer3d import _mat_mul, _rot_x, _rot_z  # noqa: E402

WINDOW_W, WINDOW_H = 1280, 800
SIDEBAR_W = 252
BG = (18, 16, 14)
PANEL = (26, 23, 20)
TEXT = (232, 222, 200)
MUTED = (160, 148, 128)
ACCENT = (232, 190, 96)
GREEN = (82, 238, 140)
CYAN = (84, 196, 246)
RED = (244, 66, 58)
BLUE = (96, 150, 224)

PHASE_JUMPS = {
    pygame.K_1: ("idle", None),
    pygame.K_2: ("windup", 0.25),
    pygame.K_3: ("snap", 0.97),
    pygame.K_4: ("follow", None),  # resolved with hit_fraction
}

_HELPER_PARTS = None


def _dummy_parts():
    global _HELPER_PARTS
    if _HELPER_PARTS is None:
        try:
            _HELPER_PARTS = build_player_parts(
                "player_harcos", (142, 146, 162), (66, 72, 100))
        except Exception:
            _HELPER_PARTS = {}
    return _HELPER_PARTS


def _arm_basis(pitch: float, roll: float):
    return _mat_mul(_rot_z(roll), _rot_x(pitch))


def _transform_mesh(mesh, basis, offset, extra=(0.0, 0.0, 0.0),
                    stretch: float = 1.0):
    ox = offset[0] + extra[0]
    oy = offset[1] + extra[1]
    oz = offset[2] + extra[2]
    out = []
    for vx, vy, vz in mesh.vertices:
        sz = vz * stretch
        out.append((ox + basis[0] * vx + basis[1] * vy + basis[2] * sz,
                    oy + basis[3] * vx + basis[4] * vy + basis[5] * sz,
                    oz + basis[6] * vx + basis[7] * vy + basis[8] * sz))
    return out


class Camera:
    def __init__(self) -> None:
        self.yaw = math.radians(-48.0)
        self.pitch = math.radians(20.0)
        self.dist = 1.72
        self.target = (0.14, -0.10, 0.60)
        self.focal = 820.0

    def basis(self):
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        pos = (self.target[0] + self.dist * cp * cy,
               self.target[1] + self.dist * cp * sy,
               self.target[2] + self.dist * sp)
        look = harness._norm((self.target[0] - pos[0],
                              self.target[1] - pos[1],
                              self.target[2] - pos[2]))
        right = harness._norm((look[1], -look[0], 0.0))
        if abs(right[0]) + abs(right[1]) < 1e-6:
            right = (1.0, 0.0, 0.0)
        up = (look[1] * right[2] - look[2] * right[1],
              look[2] * right[0] - look[0] * right[2],
              look[0] * right[1] - look[1] * right[0])
        return pos, look, right, up

    def project(self, point, view):
        pos, look, right, up = view
        dx, dy, dz = (point[0] - pos[0], point[1] - pos[1],
                      point[2] - pos[2])
        depth = dx * look[0] + dy * look[1] + dz * look[2]
        if depth <= 0.05:
            return None
        vx = dx * right[0] + dy * right[1] + dz * right[2]
        vy = dx * up[0] + dy * up[1] + dz * up[2]
        cx = SIDEBAR_W + (WINDOW_W - SIDEBAR_W) * 0.5
        cy = WINDOW_H * 0.52
        return (cx + vx / depth * self.focal,
                cy - vy / depth * self.focal, depth)


def _shade_face(points, base, light_dir):
    if len(points) < 3:
        return base
    ax, ay, az = points[0]
    bx, by, bz = points[1]
    cx, cy, cz = points[2]
    u = (bx - ax, by - ay, bz - az)
    v = (cx - ax, cy - ay, cz - az)
    nx = u[1] * v[2] - u[2] * v[1]
    ny = u[2] * v[0] - u[0] * v[2]
    nz = u[0] * v[1] - u[1] * v[0]
    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    dot = abs((nx * light_dir[0] + ny * light_dir[1]
               + nz * light_dir[2]) / length)
    tone = 0.50 + 0.50 * dot
    return (max(0, min(255, int(base[0] * tone + 12))),
            max(0, min(255, int(base[1] * tone + 10))),
            max(0, min(255, int(base[2] * tone + 8))))


def _tint(color, tint, amount):
    if amount <= 0.0:
        return color
    return (int(color[0] * (1 - amount) + tint[0] * amount),
            int(color[1] * (1 - amount) + tint[1] * amount),
            int(color[2] * (1 - amount) + tint[2] * amount))


def _draw_mesh_polygons(polygons, mesh, world_verts, color, flash=0.0,
                        flash_tint=RED):
    projected = []
    for face in mesh.faces:
        pts3 = [world_verts[i] for i in face.indices]
        projected.append((pts3, face.color))
    for pts3, base in projected:
        c = _tint(base, flash_tint, flash)
        polygons.append((pts3, c))


def _draw_collider(surface, camera, view, col, color):
    a = col["a"]
    b = col["b"]
    radius = col["r"]
    axis = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    length = math.sqrt(sum(v * v for v in axis))
    if length < 1e-6:
        # sphere: three circles
        for plane in ("xy", "xz", "yz"):
            ring = []
            for i in range(25):
                ang = math.tau * i / 24
                ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
                if plane == "xy":
                    p = (a[0] + ca, a[1] + sa, a[2])
                elif plane == "xz":
                    p = (a[0] + ca, a[1], a[2] + sa)
                else:
                    p = (a[0], a[1] + ca, a[2] + sa)
                q = camera.project(p, view)
                if q is not None:
                    ring.append((q[0], q[1]))
            if len(ring) >= 2:
                pygame.draw.lines(surface, color, False, ring, 1)
        return
    ax, ay, az = axis[0] / length, axis[1] / length, axis[2] / length
    # two perpendicular vectors
    ref = (1.0, 0.0, 0.0) if abs(ax) < 0.8 else (0.0, 1.0, 0.0)
    u = (ay * ref[2] - az * ref[1], az * ref[0] - ax * ref[2],
         ax * ref[1] - ay * ref[0])
    ul = math.sqrt(sum(v * v for v in u)) or 1.0
    u = (u[0] / ul, u[1] / ul, u[2] / ul)
    v = (ay * u[2] - az * u[1], az * u[0] - ax * u[2],
         ax * u[1] - ay * u[0])
    for end in (a, b):
        ring = []
        for i in range(25):
            ang = math.tau * i / 24
            ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
            p = (end[0] + u[0] * ca + v[0] * sa,
                 end[1] + u[1] * ca + v[1] * sa,
                 end[2] + u[2] * ca + v[2] * sa)
            q = camera.project(p, view)
            if q is not None:
                ring.append((q[0], q[1]))
        if len(ring) >= 2:
            pygame.draw.lines(surface, color, False, ring, 1)
    for i in range(0, 24, 6):
        ang = math.tau * i / 24
        ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
        p0 = (a[0] + u[0] * ca + v[0] * sa, a[1] + u[1] * ca + v[1] * sa,
              a[2] + u[2] * ca + v[2] * sa)
        p1 = (b[0] + u[0] * ca + v[0] * sa, b[1] + u[1] * ca + v[1] * sa,
              b[2] + u[2] * ca + v[2] * sa)
        q0, q1 = camera.project(p0, view), camera.project(p1, view)
        if q0 is not None and q1 is not None:
            pygame.draw.line(surface, color, (q0[0], q0[1]),
                             (q1[0], q1[1]), 1)


def _draw_hilt_zone(surface, camera, view, scene, mesh_samples):
    spec = scene["spec"]
    bounds = spec["grip_bounds"]
    lo, hi = bounds["z_min"], bounds["z_max"]
    if spec["family"] == "whip":
        part = next((p for p in scene["parts"] if p["role"] == "handle"), None)
        if part is None:
            return
        samples = harness._local_samples(scene["weapon_key"], "whip_handle")
        radius = 0.055
    else:
        part = next((p for p in scene["parts"] if p["role"] == "weapon"), None)
        if part is None:
            return
        samples = mesh_samples
        sel = samples[(samples[:, 2] >= lo) & (samples[:, 2] <= hi)]
        if len(sel):
            radius = max(0.05, float(max(
                (sel[:, 0] ** 2 + sel[:, 1] ** 2) ** 0.5)) + 0.012)
        else:
            radius = 0.05
    basis = part["basis"]
    offset = part["offset"]
    extra = part["extra"]

    def world(local):
        p = harness._apply(basis, local, offset, extra)
        return camera.project(p, view)

    rings = []
    for z in (lo, hi):
        ring = []
        for i in range(33):
            ang = math.tau * i / 32
            q = world((math.cos(ang) * radius, math.sin(ang) * radius, z))
            if q is not None:
                ring.append((q[0], q[1]))
        if len(ring) >= 2:
            rings.append(ring)
    for ring in rings:
        pygame.draw.lines(surface, GREEN, True, ring, 2)
    for i in range(0, 32, 4):
        ang = math.tau * i / 32
        ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
        q0, q1 = world((ca, sa, lo)), world((ca, sa, hi))
        if q0 is not None and q1 is not None:
            pygame.draw.line(surface, GREEN, (q0[0], q0[1]),
                             (q1[0], q1[1]), 2)
    # Grip anchor marker (palm point) in blue.
    q = world((0.0, 0.0, 0.0))
    if q is not None:
        pygame.draw.circle(surface, BLUE, (int(q[0]), int(q[1])), 6, 2)
        pygame.draw.circle(surface, CYAN, (int(q[0]), int(q[1])), 2)


def _render_scene_to_surface(surface, camera, scene, hit, hp, flash, info,
                             font, small) -> None:
    surface.fill(BG)
    view = camera.basis()
    light = harness._norm((0.35, -0.55, 0.78))
    polygons = []
    flash_amount = 0.55 * flash if hit is not None else 0.0
    parts = _dummy_parts()
    for side, shoulder in (("r", harness.SHOULDER_R),
                           ("l", harness.SHOULDER_L)):
        arm_info = scene["arm_r"] if side == "r" else scene["arm_l"]
        if not arm_info:
            continue
        key = "arm_r" if side == "r" else "arm_l"
        if key not in parts:
            continue
        mesh, _offset = parts[key]
        basis = _arm_basis(arm_info["pitch"], arm_info.get("roll", 0.0))
        verts = _transform_mesh(mesh, basis, shoulder,
                                stretch=arm_info.get("stretch", 1.0))
        _draw_mesh_polygons(polygons, mesh, verts,
                            (190, 150, 120), flash_amount)
    for part in scene["parts"]:
        mesh = part["mesh"]
        verts = _transform_mesh(mesh, part["basis"], part["offset"],
                                part["extra"], part.get("stretch", 1.0))
        _draw_mesh_polygons(polygons, mesh, verts, (206, 200, 186),
                            0.35 * flash_amount)

    # Project and painter-sort all faces.
    draw_list = []
    for pts3, base in polygons:
        proj = []
        total_depth = 0.0
        ok = True
        for p in pts3:
            q = camera.project(p, view)
            if q is None:
                ok = False
                break
            proj.append((q[0], q[1]))
            total_depth += q[2]
        if not ok or len(proj) < 3:
            continue
        color = _shade_face(pts3, base, light)
        draw_list.append((total_depth / len(proj), proj, color))
    draw_list.sort(key=lambda item: -item[0])
    for _depth, proj, color in draw_list:
        pygame.draw.polygon(surface, color, proj)
        pygame.draw.polygon(surface, tuple(max(0, c - 38) for c in color),
                            proj, 1)

    # Collider rings and hilt zone.
    for col in scene["colliders"]:
        _draw_collider(surface, camera, view, col, (72, 146, 214))
    mesh_samples = (harness._local_samples(scene["weapon_key"], "body")
                    if scene["spec"]["family"] != "whip" else None)
    _draw_hilt_zone(surface, camera, view, scene, mesh_samples)

    # Contact point + normal (red), flash border.
    if hit is not None:
        depth, point, normal, bone = hit
        q = camera.project(point, view)
        if q is not None:
            end = harness._apply((1, 0, 0, 0, 1, 0, 0, 0, 1),
                                 tuple(normal[k] * 0.14 for k in range(3)),
                                 point)
            q2 = camera.project(end, view)
            if q2 is not None:
                pygame.draw.line(surface, RED, (q[0], q[1]),
                                 (q2[0], q2[1]), 3)
            radius = 5 + int(depth * 220)
            pygame.draw.circle(surface, (255, 208, 80),
                               (int(q[0]), int(q[1])), radius + 3, 2)
            pygame.draw.circle(surface, RED, (int(q[0]), int(q[1])),
                               max(4, radius))
        if flash > 0.0:
            overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            alpha = int(110 * min(1.0, flash))
            overlay.fill((220, 30, 24, alpha))
            surface.blit(overlay, (0, 0))

    # Sidebar and HUD.
    _draw_sidebar(surface, info, font, small)
    _draw_hud(surface, scene, hit, hp, info, font, small)


def _draw_sidebar(surface, info, font, small):
    pygame.draw.rect(surface, PANEL, (0, 0, SIDEBAR_W, WINDOW_H))
    pygame.draw.line(surface, (96, 82, 56), (SIDEBAR_W, 0),
                     (SIDEBAR_W, WINDOW_H), 2)
    surface.blit(font.render("Fegyverek (63)", True, ACCENT), (10, 8))
    keys = info["keys"]
    status = info["statuses"]
    current = info["index"]
    row_h = 11
    top = 30
    start = max(0, min(len(keys) - 63, current - 27))
    for row, idx in enumerate(range(start, min(len(keys), start + 63))):
        key = keys[idx]
        y = top + row * row_h
        ok = status.get(key) == "PASS"
        color = (94, 214, 132) if ok else (245, 92, 80)
        if idx == current:
            pygame.draw.rect(surface, (72, 58, 36), (0, y - 1, SIDEBAR_W, 12))
            color = ACCENT
        pygame.draw.circle(surface, (94, 214, 132) if ok else (245, 92, 80),
                           (12, y + 4), 3)
        surface.blit(small.render(key, True, color), (20, y))
    legend_y = WINDOW_H - 58
    pygame.draw.line(surface, (80, 68, 48), (8, legend_y - 6),
                     (SIDEBAR_W - 8, legend_y - 6), 1)
    surface.blit(small.render("zöld = nyél-zóna (hilt)", True, GREEN),
                 (10, legend_y))
    surface.blit(small.render("piros = nem-nyél metszés + normál", True, RED),
                 (10, legend_y + 14))
    surface.blit(small.render("kék = kar/kéz kollider", True, CYAN),
                 (10, legend_y + 28))


def _draw_hud(surface, scene, hit, hp, info, font, small):
    x = SIDEBAR_W + 18
    key = scene["weapon_key"]
    spec = scene["spec"]
    swing = scene.get("swing")
    phase = swing["phase"] if swing is not None else "idle"
    progress = info["progress"]
    t_text = "idle" if progress is None else f"t={progress:.3f}"
    variant = (whip_settings.whip_variant()
               if spec["family"] == "whip" else "base")
    title = f"{key}  ({spec['family']}, {spec['label']})  variant={variant}"
    surface.blit(font.render(title, True, ACCENT), (x, 12))
    surface.blit(small.render(
        f"phase={phase}  {t_text}  hit_fraction={info['hit_fraction']:.3f}"
        + ("  [SZÜNET]" if info["paused"] else "  [LEJÁTSZÁS]"),
        True, TEXT), (x, 34))
    bounds = spec["grip_bounds"]
    surface.blit(small.render(
        f"grip_bounds z=[{bounds['z_min']:+.3f}, {bounds['z_max']:+.3f}] m  "
        f"tolerance={bounds['tolerance']*1000:.1f} mm  "
        f"two_hand={int(spec['two_handed'])}  worn={int(spec['worn'])}",
        True, MUTED), (x, 52))
    # HP bar.
    bar_x, bar_y, bar_w, bar_h = x, 78, 330, 18
    pygame.draw.rect(surface, (48, 44, 40), (bar_x, bar_y, bar_w, bar_h))
    frac = max(0.0, min(1.0, hp / harness.DUMMY_HP))
    color = (88, 210, 120) if frac > 0.6 else (
        (236, 196, 76) if frac > 0.25 else (238, 74, 62))
    if frac > 0:
        pygame.draw.rect(surface, color, (bar_x, bar_y,
                                          int(bar_w * frac), bar_h))
    pygame.draw.rect(surface, (150, 132, 98), (bar_x, bar_y, bar_w, bar_h), 2)
    surface.blit(small.render(f"teszt-HP {hp:5.1f} / {harness.DUMMY_HP:.0f}",
                              True, TEXT), (bar_x + 8, bar_y + 3))
    if hit is not None:
        depth, point, normal, bone = hit
        surface.blit(small.render(
            f"ÖNSEBZÉS: {bone}  penetráció={depth*1000:.1f} mm  "
            f"pont=({point[0]:+.3f},{point[1]:+.3f},{point[2]:+.3f})",
            True, RED), (bar_x + 350, bar_y + 3))
    else:
        surface.blit(small.render("nincs metszés ebben a pózban", True, GREEN),
                     (bar_x + 350, bar_y + 3))
    # Variant status line.
    state = info["statuses"].get(split_upgrade(key)[0], "?")
    before = info.get("before", {}).get(split_upgrade(key)[0], {})
    surface.blit(small.render(
        f"státusz: {state}   előtte: {before.get('status', '?')} "
        f"({before.get('self_hit_hp', 0.0):.1f} HP, "
        f"{before.get('max_penetration_mm', 0.0):.1f} mm)",
        True, GREEN if state == "PASS" else RED), (x, 102))

    # Bottom control strip.
    controls = [
        "Space: pause/play   N/P: következő/előző fegyver   R: újrafuttatás",
        "1: idle   2: windup   3: snap/release   4: follow-through   "
        "V: ostor variáns (A/B/C)",
        "F5: riport írása   egérhúzás: forgatás   görgő: nagyítás   "
        "Esc: kilépés",
    ]
    y0 = WINDOW_H - 62
    strip = pygame.Surface((WINDOW_W - SIDEBAR_W, 62), pygame.SRCALPHA)
    strip.fill((12, 10, 9, 195))
    surface.blit(strip, (SIDEBAR_W, y0))
    for i, line in enumerate(controls):
        surface.blit(small.render(line, True, TEXT if i == 0 else MUTED),
                     (x, y0 + 6 + i * 17))


def _status_maps(report):
    statuses = {row["weapon_id"]: row["status"]
                for row in report["weapons"]}
    before = {k: {"status": v.get("before_status", v.get("status")),
                  "self_hit_hp": v.get("before_self_hit_hp", 0.0),
                  "max_penetration_mm": v.get("before_max_penetration_mm", 0.0)}
              for k, v in harness.BASELINE_BEFORE.items()}
    return statuses, before


def _phase_progress(name: str, hit_frac: float):
    if name == "idle":
        return None
    if name == "windup":
        return hit_frac * 0.50
    if name == "snap":
        return max(0.0, hit_frac - 0.01)
    if name == "follow":
        return hit_frac + (1.0 - hit_frac) * 0.12 + (1.0 - hit_frac) * 0.15
    if name == "recovery":
        return 0.92
    return 0.0


def render_still(path: str, weapon_key: str, phase: str = "snap",
                 variant: str | None = None) -> int:
    """Headless capture of one debug frame (for tests and documentation)."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    surface = pygame.Surface((WINDOW_W, WINDOW_H))
    font = pygame.font.SysFont("segoeui", 18, bold=True)
    small = pygame.font.SysFont("consolas", 13)
    result = harness.run_weapon(weapon_key, variant=variant)
    key = weapon_key
    duration, total, hit_frac = harness._timeline(key)
    progress = _phase_progress(phase, hit_frac)
    scene = harness.scene_pose(key, progress,
                               hit_frac if progress is not None else None,
                               time_s=(progress or 0.0) * total)
    hit = harness.evaluate_scene(scene)
    statuses = {row_id: harness.run_weapon(row_id)["status"]
                for row_id in WEAPONS}
    before = {k: {"status": v["status"], "self_hit_hp": v["self_hit_hp"],
                  "max_penetration_mm": v["max_penetration_mm"]}
              for k, v in harness.BASELINE_BEFORE.items()}
    keys = list(WEAPONS)
    info = {"keys": keys, "index": keys.index(split_upgrade(key)[0]),
            "statuses": statuses, "before": before, "progress": progress,
            "hit_fraction": hit_frac, "paused": True}
    camera = Camera()
    _render_scene_to_surface(surface, camera, scene, hit,
                             harness.DUMMY_HP - result["self_hit_hp"],
                             1.0 if hit is not None else 0.0, info,
                             font, small)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))
    return 0


def run_view(weapon_key: str | None = None, variant: str | None = None) -> int:
    report = harness.analyze_all()
    harness.attach_before(report)
    out = harness.default_report_dir()
    paths = harness.write_reports(report, out)
    harness.print_summary(report)
    print("reports:", ", ".join(str(p) for p in paths))
    statuses, before = _status_maps(report)

    old_variant = whip_settings.whip_variant()
    if variant is not None:
        whip_settings.set_whip_variant(variant)
    keys = list(WEAPONS)
    index = keys.index(split_upgrade(weapon_key)[0]) if (
        weapon_key and split_upgrade(weapon_key)[0] in keys) else 0
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("Weapon-fit harness - nyél-annotáció és önsebző teszt")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("segoeui", 18, bold=True)
    small = pygame.font.SysFont("consolas", 13)
    camera = Camera()

    state = {"progress": None, "paused": False, "auto": 0.0, "hp": 100.0,
             "last_hit": -1e9, "flash": 0.0}

    def reset(playing=None):
        key = keys[index]
        _duration, total, hit_frac = harness._timeline(key)
        state["auto"] = 0.0
        state["progress"] = None
        state["hp"] = harness.DUMMY_HP
        state["last_hit"] = -1e9
        state["flash"] = 0.0
        if playing is not None:
            state["paused"] = not playing

    reset(False)
    state["paused"] = False
    dragging = False
    running = True
    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        key = keys[index]
        spec = wp.grip_spec(key)
        duration, total, hit_frac = harness._timeline(key)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    state["paused"] = not state["paused"]
                elif event.key == pygame.K_n:
                    index = (index + 1) % len(keys)
                    reset()
                elif event.key == pygame.K_p:
                    index = (index - 1) % len(keys)
                    reset()
                elif event.key == pygame.K_r:
                    play = state["paused"]
                    reset()
                    state["paused"] = play
                elif event.key in PHASE_JUMPS:
                    name, fixed = PHASE_JUMPS[event.key]
                    state["paused"] = True
                    if name == "follow":
                        state["progress"] = _phase_progress("follow", hit_frac)
                    elif fixed is None:
                        state["progress"] = None
                    elif name == "snap":
                        state["progress"] = max(0.0, hit_frac - 0.01)
                    elif name == "windup":
                        state["progress"] = hit_frac * 0.50
                    elif fixed is not None:
                        state["progress"] = fixed
                    state["auto"] = (state["progress"] or 0.0) * total
                elif event.key == pygame.K_v and spec["family"] == "whip":
                    letters = list(whip_settings.VARIANTS)
                    cur = whip_settings.whip_variant()
                    nxt = letters[(letters.index(cur) + 1) % len(letters)] \
                        if cur in letters else "A"
                    whip_settings.set_whip_variant(nxt)
                elif event.key == pygame.K_F5:
                    fresh = harness.analyze_all()
                    harness.attach_before(fresh)
                    harness.write_reports(fresh, harness.default_report_dir())
                    statuses, before = _status_maps(fresh)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    dragging = True
                elif event.button == 4:
                    camera.dist = max(0.75, camera.dist - 0.08)
                elif event.button == 5:
                    camera.dist = min(3.6, camera.dist + 0.08)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = False
            elif event.type == pygame.MOUSEMOTION and dragging:
                camera.yaw -= event.rel[0] * 0.008
                camera.pitch = max(-0.2, min(1.25,
                                             camera.pitch + event.rel[1] * 0.006))

        if not state["paused"]:
            state["auto"] += dt
            idle_span = 0.65
            if state["auto"] < idle_span:
                state["progress"] = None
                time_s = state["auto"]
            else:
                t = (state["auto"] - idle_span) / max(0.05, total)
                if t > 1.0:
                    state["auto"] = 0.0
                    state["hp"] = harness.DUMMY_HP
                    state["last_hit"] = -1e9
                    t = 0.0
                state["progress"] = t
                time_s = (state["auto"] - idle_span)
        else:
            time_s = (state["progress"] or 0.0) * total
        progress = state["progress"]
        scene = harness.scene_pose(key, progress,
                                   hit_frac if progress is not None else None,
                                   time_s=time_s)
        hit = harness.evaluate_scene(scene)
        if hit is not None:
            now = pygame.time.get_ticks() / 1000.0
            if now - state["last_hit"] >= 0.08:
                state["hp"] = max(0.0, state["hp"]
                                  - (8.0 + 140.0 * hit[0]))
                state["last_hit"] = now
                state["flash"] = 1.0
        state["flash"] = max(0.0, state["flash"] - dt * 4.0)
        info = {"keys": keys, "index": index, "statuses": statuses,
                "before": before, "progress": progress,
                "hit_fraction": hit_frac, "paused": state["paused"]}
        _render_scene_to_surface(screen, camera, scene, hit, state["hp"],
                                 state["flash"], info, font, small)
        pygame.display.flip()
    if variant is not None:
        whip_settings.set_whip_variant(old_variant)
    pygame.quit()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Weapon-fit visual debug view")
    parser.add_argument("--weapon", default=None)
    parser.add_argument("--variant", default=None)
    parser.add_argument("--capture", default=None,
                        help="headless PNG capture of one frame")
    parser.add_argument("--phase", default="snap",
                        choices=("idle", "windup", "snap", "follow", "recovery"))
    args = parser.parse_args(argv)
    if args.capture:
        return render_still(args.capture, args.weapon or "whip", args.phase,
                            args.variant)
    return run_view(args.weapon, args.variant)


if __name__ == "__main__":
    raise SystemExit(main())
