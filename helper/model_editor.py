"""Standalone model / geometry editor for Shattered Baldurs' Dungeon.

Run with ``python helper/model_editor_main.py`` (or build with PyInstaller via
``helper/build_exe.py``).  Edits are saved to ``model_overrides.json`` and
applied automatically by the game on next start.
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import dataclass, field

import pygame

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from game.render3d.geometry import Mesh, Part, shade
from game.render3d.models import _BUILDERS, build_model
from game.render3d.overrides import (
    load_overrides, save_overrides, apply_overrides, overrides_path,
)

# ---------------------------------------------------------------------------
# Constants / theme
# ---------------------------------------------------------------------------

WHITE = (230, 226, 210)
GREY = (120, 118, 110)
DARK = (22, 20, 26)
PANEL = (34, 30, 40)
ACCENT = (196, 150, 60)
GREEN = (80, 190, 100)
YELLOW = (220, 200, 80)

FONT = None
FONT_SMALL = None
FONT_BOLD = None
FONT_TINY = None


def init_fonts():
    global FONT, FONT_SMALL, FONT_BOLD, FONT_TINY
    FONT = pygame.font.SysFont("consolas,monospace", 14)
    FONT_SMALL = pygame.font.SysFont("consolas,monospace", 12)
    FONT_BOLD = pygame.font.SysFont("consolas,monospace", 14, bold=True)
    FONT_TINY = pygame.font.SysFont("consolas,monospace", 10)


def text(surf, txt, x, y, font=None, color=WHITE, anchor="topleft"):
    f = font or FONT
    r = f.render(str(txt), True, color)
    rect = r.get_rect()
    setattr(rect, anchor, (x, y))
    surf.blit(r, rect)
    return rect


# ---------------------------------------------------------------------------
# Projection math
# ---------------------------------------------------------------------------

LIGHT = (0.38, -0.52, 0.76)


def raw_project(x, y, z, yaw, pitch, zoom):
    rx = x * math.cos(yaw) - y * math.sin(yaw)
    ry = x * math.sin(yaw) + y * math.cos(yaw)
    rz = z
    ry2 = ry * math.cos(pitch) - rz * math.sin(pitch)
    rz2 = ry * math.sin(pitch) + rz * math.cos(pitch)
    return (rx * zoom, ry2 * zoom, rz2 * zoom)


def mesh_center_offset(mesh, yaw, pitch, zoom):
    if not mesh or not mesh.vertices:
        return (0.0, 0.0)
    xs, ys = [], []
    for x, y, z in mesh.vertices:
        px, py, _ = raw_project(x, y, z, yaw, pitch, zoom)
        xs.append(px)
        ys.append(py)
    return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)


def world_to_screen(pt, center_rect, mesh_off, yaw, pitch, zoom):
    px, py, _ = raw_project(pt[0], pt[1], pt[2], yaw, pitch, zoom)
    return (center_rect.centerx + px - mesh_off[0],
            center_rect.centery + py - mesh_off[1])


def solve_3x3(A, b):
    """Solve A*x = b for a 3x3 matrix A. Returns list or None if singular."""
    M = [list(A[i]) + [b[i]] for i in range(3)]
    n = 3
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[pivot][col]) < 1e-12:
            return None
        M[col], M[pivot] = M[pivot], M[col]
        for r in range(n):
            if r == col:
                continue
            factor = M[r][col] / M[col][col]
            for c in range(col, n + 1):
                M[r][c] -= factor * M[col][c]
    x = [0.0, 0.0, 0.0]
    for i in range(n):
        x[i] = M[i][n] / M[i][i]
    return x


def unproject_to_plane(sx, sy, center_rect, mesh_off, yaw, pitch, zoom,
                       plane_axis, plane_value):
    """Unproject a screen point onto the plane perpendicular to the given axis.

    plane_axis: 0=X, 1=Y, 2=Z.  plane_value is the fixed coordinate on that axis.
    Returns (x, y, z) on the plane, or None if the projection is singular.
    """
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    rx_t = (sx - center_rect.centerx + mesh_off[0]) / zoom
    ry_t = (sy - center_rect.centery + mesh_off[1]) / zoom

    n = [0.0, 0.0, 0.0]
    n[plane_axis] = 1.0
    d = plane_value  # n . p = plane_value since n is unit axis

    A = [
        [cy_, -sy_, 0.0],
        [sy_ * cp, cy_ * cp, -sp],
        [n[0], n[1], n[2]],
    ]
    b = [rx_t, ry_t, d]
    return solve_3x3(A, b)


def plane_angle(pt, center_pt, axis):
    """Compute the angle (radians) of pt around center_pt in the plane perpendicular to axis."""
    dx = pt[0] - center_pt[0]
    dy = pt[1] - center_pt[1]
    dz = pt[2] - center_pt[2]
    if axis == 0:  # X rotation -> YZ plane
        return math.atan2(dz, dy)
    elif axis == 1:  # Y rotation -> XZ plane
        return math.atan2(dz, dx)
    else:  # Z rotation -> XY plane
        return math.atan2(dy, dx)


def project_mesh(mesh, cam_yaw, cam_pitch, cam_zoom, rect):
    if not mesh or not mesh.vertices or not mesh.faces:
        return []
    projected = []
    for x, y, z in mesh.vertices:
        px, py, pz = raw_project(x, y, z, cam_yaw, cam_pitch, cam_zoom)
        projected.append((px, py, pz))
    xs = [p[0] for p in projected]
    ys = [p[1] for p in projected]
    cx = (min(xs) + max(xs)) / 2.0
    cy_ = (min(ys) + max(ys)) / 2.0

    def to_screen(px, py):
        return (int(rect.centerx + (px - cx)), int(rect.centery + (py - cy_)))

    faces = []
    for fi, face in enumerate(mesh.faces):
        if len(face.indices) < 3:
            continue
        verts = [projected[i] for i in face.indices]
        ax, ay, az = verts[0]
        bx, by, bz = verts[1]
        cxv, cyv, czv = verts[2]
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cxv - ax, cyv - ay, czv - az
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / ln, ny / ln, nz / ln
        facing = abs(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
        factor = 0.55 + 0.55 * facing
        if face.glow:
            factor += face.glow * 0.5
        depth = sum(v[2] for v in verts) / len(verts)
        points = [to_screen(v[0], v[1]) for v in verts]
        part_id = mesh.face_parts[fi] if fi < len(mesh.face_parts) else ""
        faces.append((depth, face.color, min(1.65, factor), points, fi, part_id))
    faces.sort(key=lambda f: f[0], reverse=True)
    return faces


def point_in_poly(px, py, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def seg_dist(px, py, x1, y1, x2, y2):
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx = x1 + t * dx
    cy = y1 + t * dy
    return math.hypot(px - cx, py - cy)


# ---------------------------------------------------------------------------
# Gizmo
# ---------------------------------------------------------------------------

GIZMO_LEN = 0.6
HIT_THRESHOLD = 14  # px - generous hit box


AXIS_COLORS = [(220, 70, 70), (70, 200, 80), (70, 120, 230)]  # X=red Y=green Z=blue


def _part_attr(state, part_id, key, default):
    """Look up a per-part attribute (offset/rotation/scale) with override fallback."""
    entry = state.overrides.get(state.selected_sprite, {})
    parts = entry.get("parts", {})
    if part_id in parts and parts[part_id].get(key):
        v = parts[part_id][key]
        return [float(x) for x in v]
    for np_ in entry.get("new_parts", []):
        if np_.get("id") == part_id:
            v = np_.get(key, default)
            return [float(x) for x in v]
    for p in state.parts:
        if p.id == part_id:
            v = getattr(p, key, default)
            return [float(x) for x in v]
    return [float(x) for x in default]


def get_part_offset(state, part_id):
    v = _part_attr(state, part_id, "offset", (0.0, 0.0, 0.0))
    return (v[0], v[1], v[2])


def get_part_rotation(state, part_id):
    return _part_attr(state, part_id, "rotation", (0.0, 0.0, 0.0))


def get_part_scale(state, part_id):
    return _part_attr(state, part_id, "scale", (1.0, 1.0, 1.0))


def get_gizmo_center(state):
    """Center point for the gizmo (primary selected part offset, or pivot)."""
    if not state.selected_parts:
        return (0.0, 0.0, 0.0)
    pid = state.primary_selected
    if state.pivot_mode == "custom":
        return tuple(state.custom_pivot)
    if state.pivot_mode == "model":
        return (0.0, 0.0, 0.0)
    # own center: use the primary part's offset
    return get_part_offset(state, pid)


def gizmo_hit(state, mesh, click_pos, center_rect, cam_yaw, cam_pitch, cam_zoom):
    if not state.selected_parts:
        return None
    moff = mesh_center_offset(mesh, cam_yaw, cam_pitch, cam_zoom)
    center_pt = get_gizmo_center(state)
    cscreen = world_to_screen(center_pt, center_rect, moff, cam_yaw, cam_pitch, cam_zoom)
    threshold = HIT_THRESHOLD

    if state.gizmo_mode == "translate":
        for idx in range(3):
            end = list(center_pt)
            end[idx] += GIZMO_LEN
            escreen = world_to_screen(tuple(end), center_rect, moff, cam_yaw, cam_pitch, cam_zoom)
            d = seg_dist(click_pos[0], click_pos[1], cscreen[0], cscreen[1], escreen[0], escreen[1])
            if d <= threshold:
                return (idx, "translate")
        # also check arrowhead circle
        for idx in range(3):
            end = list(center_pt)
            end[idx] += GIZMO_LEN
            escreen = world_to_screen(tuple(end), center_rect, moff, cam_yaw, cam_pitch, cam_zoom)
            if math.hypot(click_pos[0] - escreen[0], click_pos[1] - escreen[1]) <= threshold:
                return (idx, "translate")
    elif state.gizmo_mode == "rotate":
        r = GIZMO_LEN
        for idx in range(3):
            best = 1e9
            for i in range(60):
                ang = 2 * math.pi * i / 60
                p = list(center_pt)
                if idx == 0:
                    p[1] += r * math.cos(ang)
                    p[2] += r * math.sin(ang)
                elif idx == 1:
                    p[0] += r * math.cos(ang)
                    p[2] += r * math.sin(ang)
                else:
                    p[0] += r * math.cos(ang)
                    p[1] += r * math.sin(ang)
                ps = world_to_screen(tuple(p), center_rect, moff, cam_yaw, cam_pitch, cam_zoom)
                d = math.hypot(click_pos[0] - ps[0], click_pos[1] - ps[1])
                if d < best:
                    best = d
            if best <= threshold:
                return (idx, "rotate")
    elif state.gizmo_mode == "scale":
        for idx in range(3):
            end = list(center_pt)
            end[idx] += GIZMO_LEN
            escreen = world_to_screen(tuple(end), center_rect, moff, cam_yaw, cam_pitch, cam_zoom)
            if math.hypot(click_pos[0] - escreen[0], click_pos[1] - escreen[1]) <= threshold + 4:
                return (idx, "scale")
    return None


def pick_part(mesh, click_pos, center_rect, cam_yaw, cam_pitch, cam_zoom):
    faces = project_mesh(mesh, cam_yaw, cam_pitch, cam_zoom, center_rect)
    ordered = sorted(faces, key=lambda f: f[0])
    for depth, color, factor, points, fi, part_id in ordered:
        if part_id and point_in_poly(click_pos[0], click_pos[1], points):
            return part_id
    return None


# ---------------------------------------------------------------------------
# Editor state
# ---------------------------------------------------------------------------

@dataclass
class EditorState:
    sprites: list[str]
    filter_text: str = ""
    category: str = "mind"
    selected_sprite: str = ""
    mesh: Mesh = None  # type: ignore
    parts: list[Part] = field(default_factory=list)
    # multi-select
    selected_parts: set = field(default_factory=set)
    primary_selected: str = ""
    overrides: dict = None  # type: ignore
    undo_stack: list = field(default_factory=list)
    redo_stack: list = field(default_factory=list)
    dirty: bool = False
    status: str = "Kész"
    auto_save_pending: bool = False
    last_save_time: float = 0.0
    ghost_mode: bool = False
    show_before: bool = False
    cam_preset: str = "iso"
    # camera
    cam_yaw: float = 0.6
    cam_pitch: float = 0.35
    cam_zoom: float = 80.0
    gizmo_mode: str = "translate"
    gizmo_drag: dict = None  # type: ignore
    # input focus
    focus_field: str = ""
    field_values: dict = field(default_factory=dict)
    # pivot / snap
    pivot_mode: str = "own"  # own, model, custom
    custom_pivot: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    grid_snap: float = 0.0  # 0 = free
    angle_snap: float = 0.0  # 0 = free
    # scroll offsets
    scroll_models: int = 0
    scroll_right: int = 0

    def __post_init__(self):
        if self.overrides is None:
            self.overrides = load_overrides()


def categories():
    return ["mind", "ellenfelek", "NPC-k", "tárgyak", "világ"]


def sprite_category(s):
    low = s.lower()
    if low.startswith("item"):
        return "tárgyak"
    if low in ("shopkeeper",):
        return "NPC-k"
    if low in ("wall", "door", "door_open", "pillar", "chest", "chest_open",
               "chest_locked", "mimic_chest", "well", "throne", "pedestal",
               "torch", "torch_small", "stairs", "stairs_up", "stairs_down",
               "bookshelf", "bookshelf_burning", "barricade", "stone_column",
               "skull_pillar", "hanging_skeleton", "crystal", "pylon",
               "green_backpack", "corpse", "bone_pile"):
        return "világ"
    return "ellenfelek"


def get_center_rect(screen):
    w, h = screen.get_size()
    left = 300
    right = w - 340
    return pygame.Rect(left, 60, right - left, h - 120)


def build_mesh(sprite):
    """Build a mesh for sprite with overrides applied."""
    builder = _BUILDERS.get(sprite)
    if builder:
        base = builder((200, 180, 120), None)
        return apply_overrides(sprite, base)
    return build_model(sprite, (200, 180, 120))


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def load_selected(state):
    try:
        builder = _BUILDERS.get(state.selected_sprite)
        mesh = builder((200, 180, 120), None) if builder else Mesh()
    except Exception as e:
        mesh = Mesh()
        state.status = f"Hiba: {e}"
    state.mesh = mesh
    state.parts = list(mesh.parts) if mesh.parts else [Part(id="whole", mesh=mesh)]
    state.selected_parts = {state.parts[0].id} if state.parts else set()
    state.primary_selected = state.parts[0].id if state.parts else ""
    state.field_values = {}
    state.undo_stack = []
    state.redo_stack = []
    state.dirty = False
    state.status = f"Betöltve: {state.selected_sprite} ({len(state.parts)} elem)"


def filtered_sprites(state):
    ft = state.filter_text.lower()
    out = []
    for s in state.sprites:
        if state.category != "mind" and sprite_category(s) != state.category:
            continue
        if ft and ft not in s.lower():
            continue
        out.append(s)
    return out


def push_undo(state):
    snap = json.dumps(state.overrides.get(state.selected_sprite, {}), sort_keys=True)
    state.undo_stack.append(snap)
    if len(state.undo_stack) > 50:
        state.undo_stack.pop(0)
    state.redo_stack.clear()


def sync_fields_from_selection(state):
    if state.focus_field:
        return
    if not state.primary_selected:
        return
    pid = state.primary_selected
    entry = state.overrides.get(state.selected_sprite, {})
    po = None
    if pid in [p.id for p in state.parts]:
        po = entry.get("parts", {}).get(pid, {})
    else:
        for np_ in entry.get("new_parts", []):
            if np_.get("id") == pid:
                po = np_
                break
    if po is None:
        po = {}
    # defaults from base part
    base_off = get_part_offset(state, pid) if not po.get("offset") else None
    if pid in [p.id for p in state.parts]:
        for p in state.parts:
            if p.id == pid:
                base_off = p.offset
                base_rot = p.rotation
                base_scl = p.scale
                base_col = p.color
                break
    else:
        base_off = (0.0, 0.0, 0.0)
        base_rot = (0.0, 0.0, 0.0)
        base_scl = (1.0, 1.0, 1.0)
        base_col = (200, 180, 120)

    off = po.get("offset", list(base_off))
    rot = po.get("rotation", list(base_rot))
    scl = po.get("scale", list(base_scl))
    col = po.get("color", base_col)
    if col is None:
        col = (200, 180, 120)

    state.field_values.setdefault("off_x", str(round(float(off[0]), 4)))
    state.field_values.setdefault("off_y", str(round(float(off[1]), 4)))
    state.field_values.setdefault("off_z", str(round(float(off[2]), 4)))
    state.field_values.setdefault("rot_x", str(round(float(rot[0]), 2)))
    state.field_values.setdefault("rot_y", str(round(float(rot[1]), 2)))
    state.field_values.setdefault("rot_z", str(round(float(rot[2]), 2)))
    state.field_values.setdefault("scl_x", str(round(float(scl[0]), 4)))
    state.field_values.setdefault("scl_y", str(round(float(scl[1]), 4)))
    state.field_values.setdefault("scl_z", str(round(float(scl[2]), 4)))
    state.field_values.setdefault("color", ",".join(str(c) for c in col))
    if state.pivot_mode == "custom":
        state.field_values.setdefault("pivot_x", str(state.custom_pivot[0]))
        state.field_values.setdefault("pivot_y", str(state.custom_pivot[1]))
        state.field_values.setdefault("pivot_z", str(state.custom_pivot[2]))


def commit_field(state, field):
    # Pivot fields don't need a selected part
    if field in ("pivot_x", "pivot_y", "pivot_z"):
        fv = state.field_values
        try:
            idx = {"pivot_x": 0, "pivot_y": 1, "pivot_z": 2}[field]
            state.custom_pivot[idx] = float(fv.get(field, 0))
            state.status = "Pivot frissítve"
        except ValueError:
            state.status = "Hibás szám"
        return
    if not state.primary_selected:
        return
    entry = state.overrides.setdefault(state.selected_sprite, {})
    parts = entry.setdefault("parts", {})
    pids = state.selected_parts if state.selected_parts else {state.primary_selected}
    for pid in pids:
        is_new = any(np_.get("id") == pid for np_ in entry.get("new_parts", []))
        if is_new:
            for np_ in entry["new_parts"]:
                if np_.get("id") == pid:
                    po = np_
                    break
            else:
                continue
        else:
            po = parts.setdefault(pid, {})
        fv = state.field_values
        try:
            if field.startswith("off_"):
                po.setdefault("offset", [0.0, 0.0, 0.0])
                idx = {"off_x": 0, "off_y": 1, "off_z": 2}[field]
                po["offset"][idx] = float(fv.get(field, 0))
            elif field.startswith("rot_"):
                po.setdefault("rotation", [0.0, 0.0, 0.0])
                idx = {"rot_x": 0, "rot_y": 1, "rot_z": 2}[field]
                po["rotation"][idx] = float(fv.get(field, 0))
            elif field.startswith("scl_"):
                po.setdefault("scale", [1.0, 1.0, 1.0])
                idx = {"scl_x": 0, "scl_y": 1, "scl_z": 2}[field]
                po["scale"][idx] = float(fv.get(field, 1))
            elif field == "color":
                vals = [int(x.strip()) for x in fv.get("color", "").split(",") if x.strip()]
                if len(vals) == 3:
                    po["color"] = vals
            state.dirty = True
            state.status = "Módosítás alkalmazva"
            auto_save_if_needed(state, force=True)
        except ValueError:
            state.status = "Hibás szám"


import time as _time


def do_save(state):
    push_undo(state)
    save_overrides(state.overrides)
    state.dirty = False
    state.auto_save_pending = False
    state.last_save_time = _time.time()
    state.status = "Auto-mentve: real-time"


def auto_save_if_needed(state, force=False):
    """Save overrides if dirty and enough time has passed (debounce)."""
    if not state.dirty:
        return
    now = _time.time()
    if force or (now - state.last_save_time) > 0.5:
        save_overrides(state.overrides)
        state.auto_save_pending = False
        state.last_save_time = now
        state.status = "Auto-mentve: real-time"


def do_undo(state):
    if not state.undo_stack:
        state.status = "Nincs visszavonható művelet"
        return
    cur = json.dumps(state.overrides.get(state.selected_sprite, {}), sort_keys=True)
    state.redo_stack.append(cur)
    prev = state.undo_stack.pop()
    state.overrides[state.selected_sprite] = json.loads(prev) if prev else {}
    state.dirty = True
    state.field_values = {}
    state.status = "Visszavonva"


def do_redo(state):
    if not state.redo_stack:
        state.status = "Nincs újra művelet"
        return
    cur = json.dumps(state.overrides.get(state.selected_sprite, {}), sort_keys=True)
    state.undo_stack.append(cur)
    nxt = state.redo_stack.pop()
    state.overrides[state.selected_sprite] = json.loads(nxt) if nxt else {}
    state.dirty = True
    state.field_values = {}
    state.status = "Újra alkalmazva"


def do_reset_part(state):
    pids = state.selected_parts if state.selected_parts else {state.primary_selected}
    push_undo(state)
    entry = state.overrides.get(state.selected_sprite, {})
    parts = entry.get("parts", {})
    for pid in pids:
        if pid in parts:
            del parts[pid]
    state.dirty = True
    state.field_values = {}
    state.status = "Elem(ek) visszaállítva"


def do_reset_model(state):
    push_undo(state)
    if state.selected_sprite in state.overrides:
        del state.overrides[state.selected_sprite]
    state.dirty = True
    state.field_values = {}
    state.status = f"Modell visszaállítva: {state.selected_sprite}"


def do_hide_part(state):
    pids = state.selected_parts if state.selected_parts else {state.primary_selected}
    push_undo(state)
    entry = state.overrides.setdefault(state.selected_sprite, {})
    parts = entry.setdefault("parts", {})
    for pid in pids:
        is_new = any(np_.get("id") == pid for np_ in entry.get("new_parts", []))
        if is_new:
            for np_ in entry["new_parts"]:
                if np_.get("id") == pid:
                    np_["hidden"] = not np_.get("hidden", False)
        else:
            po = parts.setdefault(pid, {})
            po["hidden"] = not po.get("hidden", False)
    state.dirty = True
    state.status = "Elem(ek) elrejtve/visszaállítva"


def do_add_part(state, prim="box"):
    push_undo(state)
    entry = state.overrides.setdefault(state.selected_sprite, {})
    new_parts = entry.setdefault("new_parts", [])
    new_id = f"new_{len(new_parts)}"
    new_parts.append({
        "id": new_id,
        "primitive": prim,
        "params": {"w": 0.1, "d": 0.1, "h": 0.1, "color": [200, 180, 120]},
        "offset": [0.0, 0.0, 0.0],
        "rotation": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0],
        "color": [200, 180, 120],
        "hidden": False,
    })
    state.dirty = True
    state.selected_parts = {new_id}
    state.primary_selected = new_id
    state.field_values = {}
    state.status = f"Új elem hozzáadva: {new_id}"


def do_duplicate(state):
    if not state.primary_selected:
        return
    push_undo(state)
    entry = state.overrides.setdefault(state.selected_sprite, {})
    new_parts = entry.setdefault("new_parts", [])
    # find source spec
    src = None
    for np_ in entry.get("new_parts", []):
        if np_.get("id") == state.primary_selected:
            src = np_
            break
    if src is None:
        # original part: create new part copying offset/rotation/scale/color
        off = get_part_offset(state, state.primary_selected)
        rot = get_part_rotation(state, state.primary_selected)
        scl = get_part_scale(state, state.primary_selected)
        src = {
            "id": state.primary_selected,
            "primitive": "box",
            "params": {"w": 0.1, "d": 0.1, "h": 0.1, "color": [200, 180, 120]},
            "offset": [float(off[0]), float(off[1]), float(off[2])],
            "rotation": [float(rot[0]), float(rot[1]), float(rot[2])],
            "scale": [float(scl[0]), float(scl[1]), float(scl[2])],
            "color": [200, 180, 120],
            "hidden": False,
        }
    new_id = f"dup_{len(new_parts)}"
    new_spec = json.loads(json.dumps(src))
    new_spec["id"] = new_id
    # offset slightly so it's visible
    new_spec["offset"][0] += 0.15
    new_parts.append(new_spec)
    state.selected_parts = {new_id}
    state.primary_selected = new_id
    state.field_values = {}
    state.dirty = True
    state.status = f"Duplikálva: {new_id}"
    auto_save_if_needed(state, force=True)


def do_mirror(state, axis):
    pids = state.selected_parts if state.selected_parts else {state.primary_selected}
    if not pids:
        return
    push_undo(state)
    for pid in pids:
        off = get_part_offset(state, pid)
        new_off = list(off)
        new_off[axis] = -new_off[axis]
        write_override_part(state, pid, "offset", [float(x) for x in new_off])
        rot = get_part_rotation(state, pid)
        new_rot = list(rot)
        new_rot[axis] = -new_rot[axis]
        write_override_part(state, pid, "rotation", [float(x) for x in new_rot])
    state.dirty = True
    state.field_values = {}
    state.status = f"Tükrözve: tengely {axis}"
    auto_save_if_needed(state, force=True)


def do_delete(state):
    pids = state.selected_parts if state.selected_parts else {state.primary_selected}
    if not pids:
        return
    push_undo(state)
    entry = state.overrides.setdefault(state.selected_sprite, {})
    # remove from parts overrides
    parts = entry.get("parts", {})
    for pid in pids:
        if pid in parts:
            del parts[pid]
    # remove from new_parts
    entry["new_parts"] = [np_ for np_ in entry.get("new_parts", [])
                         if np_.get("id") not in pids]
    state.selected_parts = set()
    state.primary_selected = ""
    if state.parts:
        state.selected_parts = {state.parts[0].id}
        state.primary_selected = state.parts[0].id
    state.field_values = {}
    state.dirty = True
    state.status = "Elem(ek) törölve"
    auto_save_if_needed(state, force=True)


CAM_PRESETS = {
    "front": (0.0, 0.0),
    "back": (math.pi, 0.0),
    "left": (math.pi / 2, 0.0),
    "right": (-math.pi / 2, 0.0),
    "top": (0.0, 1.2),
    "iso": (0.6, 0.35),
}


def set_cam_preset(state, name):
    if name in CAM_PRESETS:
        state.cam_yaw, state.cam_pitch = CAM_PRESETS[name]
        state.cam_preset = name


def focus_selected(state, mesh):
    if not state.primary_selected:
        return
    off = get_part_offset(state, state.primary_selected)
    # adjust camera yaw/pitch to look at the part (keep current, just zoom)
    state.cam_zoom = max(40, min(400, state.cam_zoom))


def do_color_all(state):
    """Apply current color field to all selected parts."""
    if not state.field_values.get("color"):
        return
    push_undo(state)
    entry = state.overrides.setdefault(state.selected_sprite, {})
    parts = entry.setdefault("parts", {})
    for pid in (state.selected_parts or {state.primary_selected}):
        is_new = any(np_.get("id") == pid for np_ in entry.get("new_parts", []))
        if is_new:
            for np_ in entry["new_parts"]:
                if np_.get("id") == pid:
                    np_["color"] = [int(x.strip()) for x in state.field_values["color"].split(",") if x.strip()]
        else:
            po = parts.setdefault(pid, {})
            po["color"] = [int(x.strip()) for x in state.field_values["color"].split(",") if x.strip()]
    state.dirty = True
    state.status = "Szín alkalmazva"


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def draw_gizmo(screen, state, center_rect, mesh, moff):
    if not state.selected_parts:
        return
    center_pt = get_gizmo_center(state)
    s0 = world_to_screen(center_pt, center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)

    if state.gizmo_mode == "translate":
        for idx in range(3):
            end = list(center_pt)
            end[idx] += GIZMO_LEN
            s1 = world_to_screen(tuple(end), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
            color = AXIS_COLORS[idx]
            # thick line
            pygame.draw.line(screen, color, s0, s1, 5)
            # arrowhead (triangle)
            dx = s1[0] - s0[0]
            dy = s1[1] - s0[1]
            ln = math.hypot(dx, dy) or 1.0
            ux, uy = dx / ln, dy / ln
            # perpendicular
            px_, py_ = -uy, ux
            size = 8
            tip = s1
            left = (s1[0] - ux * size + px_ * size * 0.5, s1[1] - uy * size + py_ * size * 0.5)
            right = (s1[0] - ux * size - px_ * size * 0.5, s1[1] - uy * size - py_ * size * 0.5)
            pygame.draw.polygon(screen, color, [tip, left, right])
            # axis label
            lx = s1[0] + ux * 4
            ly = s1[1] + uy * 4
            lbl = ["X", "Y", "Z"][idx]
            text(screen, lbl, int(lx), int(ly), FONT_TINY, color)
    elif state.gizmo_mode == "rotate":
        r = GIZMO_LEN
        for idx in range(3):
            color = AXIS_COLORS[idx]
            pts = []
            for i in range(72):
                ang = 2 * math.pi * i / 72
                p = list(center_pt)
                if idx == 0:
                    p[1] += r * math.cos(ang)
                    p[2] += r * math.sin(ang)
                elif idx == 1:
                    p[0] += r * math.cos(ang)
                    p[2] += r * math.sin(ang)
                else:
                    p[0] += r * math.cos(ang)
                    p[1] += r * math.sin(ang)
                pts.append(world_to_screen(tuple(p), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom))
            if len(pts) > 2:
                pygame.draw.lines(screen, color, True, pts, 3)
            # label at top of ring
            top_p = list(center_pt)
            if idx == 0:
                top_p[1] += r
            elif idx == 1:
                top_p[0] += r
            else:
                top_p[0] += r
            ts = world_to_screen(tuple(top_p), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
            text(screen, ["X", "Y", "Z"][idx], ts[0] + 4, ts[1] - 4, FONT_TINY, color)
    elif state.gizmo_mode == "scale":
        for idx in range(3):
            end = list(center_pt)
            end[idx] += GIZMO_LEN
            s1 = world_to_screen(tuple(end), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
            color = AXIS_COLORS[idx]
            pygame.draw.line(screen, color, s0, s1, 4)
            # cube handle
            hs = 6
            pygame.draw.rect(screen, color, (s1[0] - hs // 2, s1[1] - hs // 2, hs, hs))
            pygame.draw.rect(screen, WHITE, (s1[0] - hs // 2, s1[1] - hs // 2, hs, hs), 1)
            text(screen, ["X", "Y", "Z"][idx], s1[0] + 6, s1[1] - 6, FONT_TINY, color)


def draw(screen, state, fields):
    w, h = screen.get_size()
    screen.fill(DARK)
    fields.clear()

    # Left panel
    left_w = 300
    pygame.draw.rect(screen, PANEL, (0, 0, left_w, h))
    text(screen, "Modellek", 10, 10, FONT_BOLD, ACCENT)

    # search box
    sr = pygame.Rect(10, 35, left_w - 20, 24)
    pygame.draw.rect(screen, (50, 46, 58), sr)
    pygame.draw.rect(screen, GREY, sr, 1)
    text(screen, state.filter_text or "keresés...", 14, 39, FONT_SMALL,
         WHITE if state.filter_text else GREY)
    fields["__search__"] = sr

    # category buttons
    cy = 65
    for cat in categories():
        col = ACCENT if cat == state.category else GREY
        r = pygame.Rect(10 + categories().index(cat) * 58, cy, 56, 20)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, col, r, 1)
        text(screen, cat, r.centerx, r.centery - 6, FONT_SMALL, col, "center")
        fields[f"__cat_{cat}__"] = r

    # model list (scrollable)
    ly = 95
    item_h = 16
    visible = filtered_sprites(state)
    list_rect = pygame.Rect(0, ly, left_w, h - ly - 24)
    clip = list_rect.copy()
    screen.set_clip(clip)
    start = state.scroll_models
    n_visible = (h - ly - 24) // item_h
    for i in range(n_visible):
        idx = start + i
        if idx >= len(visible):
            break
        s = visible[idx]
        r = pygame.Rect(10, ly + i * item_h, left_w - 20, item_h)
        if s == state.selected_sprite:
            pygame.draw.rect(screen, (60, 54, 74), r)
        color = ACCENT if s == state.selected_sprite else WHITE
        text(screen, s, 14, ly + i * item_h + 2, FONT_SMALL, color)
        fields[f"__sprite_{s}__"] = r
    screen.set_clip(None)
    # scroll indicator
    if len(visible) > n_visible:
        text(screen, f"{start + 1}-{min(start + n_visible, len(visible))}/{len(visible)}",
             10, h - 22, FONT_TINY, GREY)

    # Center 3D view
    center = get_center_rect(screen)
    pygame.draw.rect(screen, (10, 9, 14), center)
    pygame.draw.rect(screen, GREY, center, 1)

    # build mesh with overrides
    try:
        mesh = build_mesh(state.selected_sprite)
    except Exception:
        mesh = state.mesh or Mesh()

    # before/after: draw original (unmodified) mesh as ghost
    if state.show_before:
        try:
            builder = _BUILDERS.get(state.selected_sprite)
            if builder:
                orig = builder((200, 180, 120), None)
                ofaces = project_mesh(orig, state.cam_yaw, state.cam_pitch, state.cam_zoom, center)
                for depth, color, factor, points, fi, part_id in ofaces:
                    ghost_color = tuple(min(255, c // 2 + 30) for c in color)
                    pygame.draw.polygon(screen, ghost_color, points, 1)
        except Exception:
            pass

    faces = project_mesh(mesh, state.cam_yaw, state.cam_pitch, state.cam_zoom, center)
    selected_set = state.selected_parts
    for depth, color, factor, points, fi, part_id in faces:
        is_sel = part_id in selected_set
        if state.ghost_mode and not is_sel:
            factor = factor * 0.3
        if is_sel:
            factor = min(1.65, factor * 1.25)
            color = tuple(min(255, c + 40) for c in color)
        rendered = shade(color, factor)
        pygame.draw.polygon(screen, (8, 7, 9), points)
        pygame.draw.polygon(screen, rendered, points)
        if is_sel:
            pygame.draw.polygon(screen, YELLOW, points, 2)

    # gizmo
    if state.selected_parts:
        moff = mesh_center_offset(mesh, state.cam_yaw, state.cam_pitch, state.cam_zoom)
        draw_gizmo(screen, state, center, mesh, moff)

    text(screen, f"Yaw {math.degrees(state.cam_yaw):.0f}  Pitch {math.degrees(state.cam_pitch):.0f}  Zoom {state.cam_zoom:.0f}",
         center.x + 6, center.bottom - 16, FONT_SMALL, GREY)
    text(screen, "W=Mozgatás  E=Forgatás  R=Méretezés  Bal húzás=forgatás kamera  Görgő=zoom",
         center.x + 6, center.y + 4, FONT_TINY, GREY)

    # Right panel
    rx = w - 340
    panel_w = 340
    pygame.draw.rect(screen, PANEL, (rx, 0, panel_w, h))

    # Scrollable right panel content
    content_h = h - 24
    clip_r = pygame.Rect(rx, 0, panel_w, content_h)
    screen.set_clip(clip_r)

    y0 = -state.scroll_right
    text(screen, "Elem szerkesztő", rx + 10, 10 + y0, FONT_BOLD, ACCENT)

    # part list
    py = 35 + y0
    text(screen, "Elemek (kattintás = kijelölés, Shift/Ctrl = több):", rx + 10, py, FONT_SMALL, GREY)
    py += 16
    part_h = 16
    all_parts = list(state.parts)
    nparts = state.overrides.get(state.selected_sprite, {}).get("new_parts", [])
    for p in all_parts:
        r = pygame.Rect(rx + 10, py, panel_w - 20, part_h)
        if p.id in state.selected_parts:
            pygame.draw.rect(screen, (60, 54, 74), r)
        col = ACCENT if p.id in state.selected_parts else WHITE
        label = p.id
        po = state.overrides.get(state.selected_sprite, {}).get("parts", {}).get(p.id, {})
        if po.get("hidden"):
            label += " (rejtett)"
        text(screen, label, rx + 14, py + 2, FONT_SMALL, col)
        fields[f"__part_{p.id}__"] = r
        py += part_h
    for np_ in nparts:
        r = pygame.Rect(rx + 10, py, panel_w - 20, part_h)
        if np_["id"] in state.selected_parts:
            pygame.draw.rect(screen, (60, 54, 74), r)
        col = ACCENT if np_["id"] in state.selected_parts else WHITE
        label = np_["id"] + " (új)"
        if np_.get("hidden"):
            label += " (rejtett)"
        text(screen, label, rx + 14, py + 2, FONT_SMALL, col)
        fields[f"__part_{np_['id']}__"] = r
        py += part_h

    py += 8

    def field_row(label, key, y, width=120):
        text(screen, label, rx + 10, y + 3, FONT_SMALL, GREY)
        r = pygame.Rect(rx + 90, y, width, 20)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.focus_field == key else GREY, r, 1)
        val = state.field_values.get(key, "")
        rendered = FONT_SMALL.render(val, True, WHITE)
        if rendered.get_width() > width - 8:
            for i in range(len(val)):
                sub = val[i:]
                rr = FONT_SMALL.render(sub, True, WHITE)
                if rr.get_width() <= width - 8:
                    text(screen, sub, r.x + 4, r.y + 3, FONT_SMALL, WHITE)
                    break
        else:
            text(screen, val, r.x + 4, r.y + 3, FONT_SMALL, WHITE)
        fields[key] = r
        # stepper buttons
        minus_r = pygame.Rect(rx + 90 + width + 2, y, 18, 20)
        plus_r = pygame.Rect(rx + 90 + width + 22, y, 18, 20)
        pygame.draw.rect(screen, (50, 46, 58), minus_r)
        pygame.draw.rect(screen, GREY, minus_r, 1)
        text(screen, "-", minus_r.centerx, minus_r.centery - 7, FONT_SMALL, WHITE, "center")
        pygame.draw.rect(screen, (50, 46, 58), plus_r)
        pygame.draw.rect(screen, GREY, plus_r, 1)
        text(screen, "+", plus_r.centerx, plus_r.centery - 7, FONT_SMALL, WHITE, "center")
        fields[f"__minus_{key}__"] = minus_r
        fields[f"__plus_{key}__"] = plus_r
        return y + 24

    text(screen, "Pozíció (X,Y,Z):", rx + 10, py, FONT_SMALL, WHITE)
    py += 16
    py = field_row("X", "off_x", py)
    py = field_row("Y", "off_y", py)
    py = field_row("Z", "off_z", py)
    text(screen, "Forgatás (°):", rx + 10, py, FONT_SMALL, WHITE)
    py += 16
    py = field_row("X", "rot_x", py)
    py = field_row("Y", "rot_y", py)
    py = field_row("Z", "rot_z", py)
    text(screen, "Méret (X,Y,Z):", rx + 10, py, FONT_SMALL, WHITE)
    py += 16
    py = field_row("X", "scl_x", py)
    py = field_row("Y", "scl_y", py)
    py = field_row("Z", "scl_z", py)
    text(screen, "Szín (R,G,B):", rx + 10, py, FONT_SMALL, WHITE)
    py += 16
    py = field_row("RGB", "color", py, width=160)
    # color preview
    try:
        vals = [int(x.strip()) for x in state.field_values.get("color", "200,180,120").split(",") if x.strip()]
        if len(vals) == 3:
            pygame.draw.rect(screen, tuple(vals), (rx + 260, py - 24, 30, 20))
            pygame.draw.rect(screen, GREY, (rx + 260, py - 24, 30, 20), 1)
    except Exception:
        pass

    # buttons
    by = py + 6
    # mode toggles
    for label, mode, key in (("Mozgatás (W)", "translate", "w"),
                             ("Forgatás (E)", "rotate", "e"),
                             ("Méretezés (R)", "scale", "r")):
        r = pygame.Rect(rx + 10, by, 150, 22)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.gizmo_mode == mode else GREY, r, 1)
        text(screen, label, r.centerx, r.centery - 7, FONT_SMALL, WHITE, "center")
        fields[f"__mode_{mode}__"] = r
        by += 24
    by += 4

    # camera presets
    text(screen, "Nézet:", rx + 10, by, FONT_SMALL, GREY)
    by += 16
    for name in ("front", "back", "left", "right", "top", "iso"):
        r = pygame.Rect(rx + 10, by, 70, 18)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.cam_preset == name else GREY, r, 1)
        text(screen, name, r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__cam_{name}__"] = r
        by += 20
    by += 4

    # ghost + before/after toggles
    for label, attr in (("Ghost (G)", "ghost_mode"), ("Before/After (B)", "show_before")):
        r = pygame.Rect(rx + 10, by, 150, 20)
        pygame.draw.rect(screen, (50, 46, 58), r)
        val = getattr(state, attr)
        pygame.draw.rect(screen, ACCENT if val else GREY, r, 1)
        text(screen, label, r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__toggle_{attr}__"] = r
        by += 22
    by += 4

    btns = [
        ("Mentés (Ctrl+S)", do_save),
        ("Visszavonás (Ctrl+Z)", do_undo),
        ("Újra (Ctrl+Y)", do_redo),
        ("Duplikál (Ctrl+D)", do_duplicate),
        ("Tükröz X", lambda s: do_mirror(s, 0)),
        ("Tükröz Y", lambda s: do_mirror(s, 1)),
        ("Tükröz Z", lambda s: do_mirror(s, 2)),
        ("Elem törlés (Del)", do_delete),
        ("Elem reset", do_reset_part),
        ("Elem elrejt", do_hide_part),
        ("Modell reset", do_reset_model),
        ("Szín alkalmaz", do_color_all),
    ]
    for label, fn in btns:
        r = pygame.Rect(rx + 10, by, 150, 22)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, GREY, r, 1)
        text(screen, label, r.centerx, r.centery - 7, FONT_SMALL, WHITE, "center")
        fields[f"__btn_{label}__"] = r
        state.field_values[f"__cb_{label}__"] = fn
        by += 24
    by += 4

    # pivot selector
    text(screen, "Pivot:", rx + 10, by, FONT_SMALL, GREY)
    by += 16
    for pm in ("own", "model", "custom"):
        lbl = {"own": "Saját közép", "model": "Modell közép", "custom": "Egyedi"}[pm]
        r = pygame.Rect(rx + 10, by, 150, 18)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.pivot_mode == pm else GREY, r, 1)
        text(screen, lbl, r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__pivot_{pm}__"] = r
        by += 20
    if state.pivot_mode == "custom":
        by = field_row("PX", "pivot_x", by)
        by = field_row("PY", "pivot_y", by)
        by = field_row("PZ", "pivot_z", by)
        # sync custom_pivot from fields
        try:
            state.custom_pivot = [float(state.field_values.get("pivot_x", 0)),
                                  float(state.field_values.get("pivot_y", 0)),
                                  float(state.field_values.get("pivot_z", 0))]
        except ValueError:
            pass
    by += 4

    # snap settings
    text(screen, "Grid snap:", rx + 10, by, FONT_SMALL, GREY)
    by += 16
    for val, lbl in ((0.0, "Szabad"), (0.25, "0.25"), (0.5, "0.5"), (1.0, "1.0")):
        r = pygame.Rect(rx + 10, by, 70, 18)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.grid_snap == val else GREY, r, 1)
        text(screen, lbl, r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__snap_{val}__"] = r
        by += 20
    by += 4
    text(screen, "Szög snap:", rx + 10, by, FONT_SMALL, GREY)
    by += 16
    for val, lbl in ((0.0, "Szabad"), (15.0, "15°"), (45.0, "45°"), (90.0, "90°")):
        r = pygame.Rect(rx + 10, by, 70, 18)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, ACCENT if state.angle_snap == val else GREY, r, 1)
        text(screen, lbl, r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__angle_{val}__"] = r
        by += 20
    by += 4

    # primitive add buttons
    text(screen, "Új elem:", rx + 10, by, FONT_SMALL, GREY)
    by += 16
    for prim in ("box", "sphere", "cone", "cylinder", "wedge", "octahedron", "ring"):
        r = pygame.Rect(rx + 10, by, 150, 20)
        pygame.draw.rect(screen, (50, 46, 58), r)
        pygame.draw.rect(screen, GREY, r, 1)
        text(screen, f"+ {prim}", r.centerx, r.centery - 6, FONT_SMALL, WHITE, "center")
        fields[f"__add_{prim}__"] = r
        state.field_values[f"__addcb_{prim}__"] = (lambda p: (lambda s: do_add_part(s, p)))(prim)
        by += 22

    screen.set_clip(None)

    # status bar
    status_r = pygame.Rect(0, h - 24, w, 24)
    pygame.draw.rect(screen, (16, 14, 20), status_r)
    text(screen, state.status, 10, h - 20, FONT_SMALL, GREEN if not state.dirty else ACCENT)
    text(screen, "Ctrl+S mentés  Ctrl+Z vissza  Ctrl+Y újra  Esc kilépés  Görgő=lista görgetés",
         w - 340, h - 20, FONT_SMALL, GREY)


def handle_click(state, pos, fields, screen):
    # search box
    r = fields.get("__search__")
    if r and r.collidepoint(pos):
        state.focus_field = "__search__"
        state.field_values.setdefault("__search__", state.filter_text)
        return "search"
    # category
    for cat in categories():
        r = fields.get(f"__cat_{cat}__")
        if r and r.collidepoint(pos):
            state.category = cat
            state.scroll_models = 0
            return "cat"
    # sprite selection
    visible = filtered_sprites(state)
    for s in visible:
        r = fields.get(f"__sprite_{s}__")
        if r and r.collidepoint(pos):
            if s != state.selected_sprite:
                state.selected_sprite = s
                load_selected(state)
            return "sprite"
    # part selection (multi-select with shift/ctrl)
    mods = pygame.key.get_mods()
    multi = bool(mods & (pygame.KMOD_SHIFT | pygame.KMOD_CTRL))
    all_ids = [p.id for p in state.parts] + [np_["id"] for np_ in
              state.overrides.get(state.selected_sprite, {}).get("new_parts", [])]
    for pid in all_ids:
        r = fields.get(f"__part_{pid}__")
        if r and r.collidepoint(pos):
            if multi:
                if pid in state.selected_parts:
                    state.selected_parts.discard(pid)
                else:
                    state.selected_parts.add(pid)
                if state.selected_parts:
                    state.primary_selected = sorted(state.selected_parts)[0]
            else:
                state.selected_parts = {pid}
                state.primary_selected = pid
            state.field_values = {}
            return "part"
    # mode toggles
    for mode in ("translate", "rotate", "scale"):
        r = fields.get(f"__mode_{mode}__")
        if r and r.collidepoint(pos):
            state.gizmo_mode = mode
            return "mode"
    # camera presets
    for name in ("front", "back", "left", "right", "top", "iso"):
        r = fields.get(f"__cam_{name}__")
        if r and r.collidepoint(pos):
            set_cam_preset(state, name)
            return "cam"
    # ghost/before-after toggles
    for attr in ("ghost_mode", "show_before"):
        r = fields.get(f"__toggle_{attr}__")
        if r and r.collidepoint(pos):
            setattr(state, attr, not getattr(state, attr))
            return "toggle"
    # pivot
    for pm in ("own", "model", "custom"):
        r = fields.get(f"__pivot_{pm}__")
        if r and r.collidepoint(pos):
            state.pivot_mode = pm
            if pm == "custom":
                state.field_values.setdefault("pivot_x", str(state.custom_pivot[0]))
                state.field_values.setdefault("pivot_y", str(state.custom_pivot[1]))
                state.field_values.setdefault("pivot_z", str(state.custom_pivot[2]))
            return "pivot"
    # snap grid
    for val in (0.0, 0.25, 0.5, 1.0):
        r = fields.get(f"__snap_{val}__")
        if r and r.collidepoint(pos):
            state.grid_snap = val
            return "snap"
    # angle snap
    for val in (0.0, 15.0, 45.0, 90.0):
        r = fields.get(f"__angle_{val}__")
        if r and r.collidepoint(pos):
            state.angle_snap = val
            return "angle"
    # primitive add
    for prim in ("box", "sphere", "cone", "cylinder", "wedge", "octahedron", "ring"):
        r = fields.get(f"__add_{prim}__")
        if r and r.collidepoint(pos):
            cb = state.field_values.get(f"__addcb_{prim}__")
            if cb:
                cb(state)
            return "add"
    # buttons
    for label in ("Mentés (Ctrl+S)", "Visszavonás (Ctrl+Z)", "Újra (Ctrl+Y)",
                  "Elem reset", "Elem elrejt", "Modell reset", "Szín alkalmaz"):
        r = fields.get(f"__btn_{label}__")
        if r and r.collidepoint(pos):
            cb = state.field_values.get(f"__cb_{label}__")
            if cb:
                cb(state)
            return "btn"
    # stepper buttons
    for key in ("off_x", "off_y", "off_z", "rot_x", "rot_y", "rot_z",
                "scl_x", "scl_y", "scl_z"):
        for btn, delta in (("__minus_", -1), ("__plus_", 1)):
            r = fields.get(f"{btn}{key}")
            if r and r.collidepoint(pos):
                step = 0.1 if key.startswith("off_") or key.startswith("scl_") else 5.0
                try:
                    cur = float(state.field_values.get(key, "0"))
                except ValueError:
                    cur = 0.0
                new_val = cur + delta * step
                state.field_values[key] = str(round(new_val, 4))
                commit_field(state, key)
                auto_save_if_needed(state, force=True)
                return "step"
    # field focus
    for name, r in list(fields.items()):
        if isinstance(r, pygame.Rect) and not name.startswith("__") and r.collidepoint(pos):
            state.focus_field = name
            return "field"
    return None


def start_gizmo_drag(state, hit, mesh, mx, my, center_rect):
    """Populate state.gizmo_drag from a gizmo hit."""
    axis, mode = hit
    center_pt = get_gizmo_center(state)
    start_offsets = {}
    start_rotations = {}
    start_scales = {}
    for pid in state.selected_parts:
        start_offsets[pid] = get_part_offset(state, pid)
        start_rotations[pid] = get_part_rotation(state, pid)
        start_scales[pid] = get_part_scale(state, pid)
    moff = mesh_center_offset(mesh, state.cam_yaw, state.cam_pitch, state.cam_zoom)
    if mode == "rotate":
        plane_val = center_pt[axis]
        pt3d = unproject_to_plane(mx, my, center_rect, moff,
                                  state.cam_yaw, state.cam_pitch, state.cam_zoom,
                                  axis, plane_val)
        if pt3d is not None:
            ang = plane_angle(pt3d, center_pt, axis)
        else:
            cscreen = world_to_screen(center_pt, center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
            ang = math.atan2(my - cscreen[1], mx - cscreen[0])
    else:
        ang = 0.0
    state.gizmo_drag = {
        "axis": axis,
        "mode": mode,
        "start_mouse": (mx, my),
        "start_offsets": start_offsets,
        "start_rotations": start_rotations,
        "start_scales": start_scales,
        "center_pt": center_pt,
        "mesh": mesh,
        "initial_angle": ang,
        "prev_angle": ang,
        "accumulated": 0.0,
        "pivot": center_pt if state.pivot_mode != "own" else None,
    }


def write_override_part(state, pid, key, value):
    entry = state.overrides.setdefault(state.selected_sprite, {})
    parts = entry.setdefault("parts", {})
    is_new = any(np_.get("id") == pid for np_ in entry.get("new_parts", []))
    if is_new:
        for np_ in entry["new_parts"]:
            if np_.get("id") == pid:
                np_[key] = value
    else:
        po = parts.setdefault(pid, {})
        po[key] = value


def rot_vec(v, axis, deg):
    """Rotate vector v around given axis (0=X,1=Y,2=Z) by deg degrees."""
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    x, y, z = v
    if axis == 0:
        return (x, y * c - z * s, y * s + z * c)
    elif axis == 1:
        return (x * c + z * s, y, -x * s + z * c)
    else:
        return (x * c - y * s, x * s + y * c, z)


def main():
    pygame.init()
    init_fonts()
    pygame.display.set_caption("Shattered Baldurs' Dungeon - Modellszerkesztő")
    screen = pygame.display.set_mode((1280, 760), pygame.RESIZABLE)
    clock = pygame.time.Clock()

    sprites = sorted(_BUILDERS.keys())
    state = EditorState(sprites=sprites)
    state.selected_sprite = sprites[0] if sprites else ""
    if state.selected_sprite:
        load_selected(state)

    dragging_cam = False
    last_mouse = None
    fields = {}

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEWHEEL:
                # scroll lists if mouse over them
                mx, my = pygame.mouse.get_pos()
                left_w = 300
                if mx < left_w:
                    state.scroll_models = max(0, state.scroll_models - event.y * 3)
                elif mx > screen.get_width() - 340:
                    state.scroll_right = max(0, state.scroll_right - event.y * 20)
                else:
                    state.cam_zoom = max(20, min(400, state.cam_zoom + event.y * 10))
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if event.button == 1:
                    # field click?
                    clicked_field = None
                    for name, r in list(fields.items()):
                        if isinstance(r, pygame.Rect) and r.collidepoint(mx, my) and not name.startswith("__"):
                            clicked_field = name
                            break
                    if clicked_field:
                        state.focus_field = clicked_field
                    else:
                        # check if clicking in 3D view for gizmo/part picking
                        center_rect = get_center_rect(screen)
                        if center_rect.collidepoint(mx, my):
                            # try gizmo hit first
                            try:
                                mesh = build_mesh(state.selected_sprite)
                            except Exception:
                                mesh = state.mesh
                            hit = gizmo_hit(state, mesh, (mx, my), center_rect,
                                            state.cam_yaw, state.cam_pitch, state.cam_zoom)
                            if hit and state.selected_parts:
                                push_undo(state)
                                start_gizmo_drag(state, hit, mesh, mx, my, center_rect)
                            else:
                                pid = pick_part(mesh, (mx, my), center_rect,
                                                state.cam_yaw, state.cam_pitch, state.cam_zoom)
                                if pid:
                                    mods = pygame.key.get_mods()
                                    multi = bool(mods & (pygame.KMOD_SHIFT | pygame.KMOD_CTRL))
                                    if multi:
                                        if pid in state.selected_parts:
                                            state.selected_parts.discard(pid)
                                        else:
                                            state.selected_parts.add(pid)
                                        if state.selected_parts:
                                            state.primary_selected = sorted(state.selected_parts)[0]
                                    else:
                                        state.selected_parts = {pid}
                                        state.primary_selected = pid
                                    state.field_values = {}
                                else:
                                    dragging_cam = True
                                    last_mouse = (mx, my)
                        else:
                            handle_click(state, (mx, my), fields, screen)
                elif event.button == 4:
                    state.cam_zoom = min(400, state.cam_zoom + 10)
                elif event.button == 5:
                    state.cam_zoom = max(20, state.cam_zoom - 10)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    if state.gizmo_drag:
                        state.gizmo_drag = None
                        state.field_values = {}
                        auto_save_if_needed(state, force=True)
                    dragging_cam = False
                    last_mouse = None
            elif event.type == pygame.MOUSEMOTION:
                if state.gizmo_drag:
                    d = state.gizmo_drag
                    center_rect = get_center_rect(screen)
                    mesh = d["mesh"]
                    moff = mesh_center_offset(mesh, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                    center_pt = d["center_pt"]
                    axis = d["axis"]
                    mode = d["mode"]
                    entry = state.overrides.setdefault(state.selected_sprite, {})

                    if mode == "translate":
                        # screen-space axis direction
                        end = list(center_pt)
                        end[axis] += GIZMO_LEN
                        cscreen = world_to_screen(center_pt, center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                        escreen = world_to_screen(tuple(end), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                        ax = escreen[0] - cscreen[0]
                        ay = escreen[1] - cscreen[1]
                        alen = math.hypot(ax, ay) or 1.0
                        ux, uy = ax / alen, ay / alen
                        dx = event.pos[0] - d["start_mouse"][0]
                        dy = event.pos[1] - d["start_mouse"][1]
                        proj = dx * ux + dy * uy
                        world_delta = proj / (alen / GIZMO_LEN) if alen > 0 else 0.0
                        # snap
                        if state.grid_snap > 0:
                            world_delta = round(world_delta / state.grid_snap) * state.grid_snap
                        for pid in d["start_offsets"]:
                            new_off = list(d["start_offsets"][pid])
                            new_off[axis] = d["start_offsets"][pid][axis] + world_delta
                            write_override_part(state, pid, "offset", [float(x) for x in new_off])
                        state.dirty = True
                        state.field_values = {}
                    elif mode == "rotate":
                        plane_val = center_pt[axis]
                        pt3d = unproject_to_plane(event.pos[0], event.pos[1], center_rect, moff,
                                                  state.cam_yaw, state.cam_pitch, state.cam_zoom,
                                                  axis, plane_val)
                        if pt3d is not None:
                            current_angle = plane_angle(pt3d, center_pt, axis)
                        else:
                            cscreen = world_to_screen(center_pt, center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                            current_angle = math.atan2(event.pos[1] - cscreen[1],
                                                       event.pos[0] - cscreen[0])
                        # cumulative delta with wraparound
                        prev = d["prev_angle"]
                        delta = current_angle - prev
                        if delta > math.pi:
                            delta -= 2 * math.pi
                        elif delta < -math.pi:
                            delta += 2 * math.pi
                        d["accumulated"] += delta
                        d["prev_angle"] = current_angle
                        total_deg = math.degrees(d["accumulated"])
                        # snap total
                        if state.angle_snap > 0:
                            total_deg = round(total_deg / state.angle_snap) * state.angle_snap

                        pivot = d["pivot"]
                        for pid in d["start_offsets"]:
                            # rotation
                            new_rot = list(d["start_rotations"][pid])
                            new_rot[axis] = d["start_rotations"][pid][axis] + total_deg
                            if state.pivot_mode == "own" or pivot is None:
                                write_override_part(state, pid, "rotation", [float(x) for x in new_rot])
                            else:
                                # rotate offset around pivot
                                so = d["start_offsets"][pid]
                                vec = (so[0] - pivot[0], so[1] - pivot[1], so[2] - pivot[2])
                                rot = rot_vec(vec, axis, total_deg)
                                new_off = (pivot[0] + rot[0], pivot[1] + rot[1], pivot[2] + rot[2])
                                write_override_part(state, pid, "offset", [float(x) for x in new_off])
                                write_override_part(state, pid, "rotation", [float(x) for x in new_rot])
                        state.dirty = True
                        state.field_values = {}
                    elif mode == "scale":
                        end = list(center_pt)
                        end[axis] += GIZMO_LEN
                        cscreen = world_to_screen(center_pt, center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                        escreen = world_to_screen(tuple(end), center_rect, moff, state.cam_yaw, state.cam_pitch, state.cam_zoom)
                        ax = escreen[0] - cscreen[0]
                        ay = escreen[1] - cscreen[1]
                        alen = math.hypot(ax, ay) or 1.0
                        ux, uy = ax / alen, ay / alen
                        dx = event.pos[0] - d["start_mouse"][0]
                        dy = event.pos[1] - d["start_mouse"][1]
                        proj = dx * ux + dy * uy
                        scale_factor = 1.0 + proj / 80.0
                        scale_factor = max(0.05, scale_factor)
                        for pid in d["start_offsets"]:
                            ss = d["start_scales"].get(pid, [1.0, 1.0, 1.0])
                            new_scl = list(ss)
                            new_scl[axis] = max(0.01, ss[axis] * scale_factor)
                            write_override_part(state, pid, "scale", [float(x) for x in new_scl])
                        state.dirty = True
                        state.field_values = {}
                elif dragging_cam and last_mouse:
                    dx = event.pos[0] - last_mouse[0]
                    dy = event.pos[1] - last_mouse[1]
                    state.cam_yaw += dx * 0.01
                    state.cam_pitch = max(-1.2, min(1.2, state.cam_pitch + dy * 0.01))
                    last_mouse = event.pos
            elif event.type == pygame.KEYDOWN:
                if state.focus_field:
                    if event.key == pygame.K_RETURN:
                        if state.focus_field == "__search__":
                            pass
                        else:
                            commit_field(state, state.focus_field)
                        state.focus_field = ""
                    elif event.key == pygame.K_BACKSPACE:
                        state.field_values[state.focus_field] = state.field_values.get(state.focus_field, "")[:-1]
                        if state.focus_field == "__search__":
                            state.filter_text = state.field_values.get("__search__", "")
                    elif event.key == pygame.K_TAB:
                        state.focus_field = ""
                    else:
                        ch = event.unicode
                        if ch and ch.isprintable():
                            state.field_values[state.focus_field] = state.field_values.get(state.focus_field, "") + ch
                            if state.focus_field == "__search__":
                                state.filter_text = state.field_values["__search__"]
                else:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_w:
                        state.gizmo_mode = "translate"
                    elif event.key == pygame.K_e:
                        state.gizmo_mode = "rotate"
                    elif event.key == pygame.K_r:
                        state.gizmo_mode = "scale"
                    elif event.key == pygame.K_d and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                        do_duplicate(state)
                    elif event.key == pygame.K_DELETE:
                        do_delete(state)
                    elif event.key == pygame.K_g:
                        state.ghost_mode = not state.ghost_mode
                    elif event.key == pygame.K_b:
                        state.show_before = not state.show_before
                    elif event.key == pygame.K_f:
                        focus_selected(state, None)
                    elif event.key == pygame.K_s and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                        do_save(state)
                    elif event.key == pygame.K_z and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                        do_undo(state)
                    elif event.key == pygame.K_y and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                        do_redo(state)

        sync_fields_from_selection(state)
        auto_save_if_needed(state)
        draw(screen, state, fields)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
