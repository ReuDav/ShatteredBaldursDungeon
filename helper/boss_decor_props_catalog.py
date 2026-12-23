"""Katalógust és előnézeti lapot készít a boss-termi díszítőelem-modellekhez.

Futtatás a projekt gyökeréből:

    python helper/boss_decor_props_catalog.py

A szkript:
  * ellenőrzi, hogy minden generált variáns eléri-e a face-korlátot (200, hordó: 250),
  * kirajzol egy 7 sor x 3 oszlopos előnézeti lapot (docs/boss_decor_props_preview.png),
  * elemenként külön képet készít (docs/boss_decor_props_preview/<elem>.png),
  * kiírja a markdown katalógust (docs/SPD_BOSS_DECOR_PROPS_KATALOGUS.md).

Csak olvas a meglévő modellfájlokból; semmit sem módosít.
"""

from __future__ import annotations

import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game.render3d.boss_decor_props import (  # noqa: E402
    BOSS_DECOR_PROP_GROUPS, MIN_FACES, build_boss_decor_prop, catalog, min_faces_for,
)
from game.render3d.geometry import shade  # noqa: E402

YAW = math.radians(38.0)
PITCH = math.radians(24.0)
LIGHT = (0.38, -0.52, 0.76)
OUTLINE = (12, 10, 9)


def _project(mesh, cx: float, cy: float, cell: int, pad: int = 18, yaw: float = YAW):
    """Isometric projection of one mesh into a square cell (pixel coords)."""
    cyaw, syaw = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(PITCH), math.sin(PITCH)
    pts = []
    for x, y, z in mesh.vertices:
        sx = x * cyaw - y * syaw
        depth = x * syaw + y * cyaw
        sy = depth * sp - z * cp
        pts.append((sx, sy, depth * cp + z * sp))
    min_x, max_x = min(p[0] for p in pts), max(p[0] for p in pts)
    min_y, max_y = min(p[1] for p in pts), max(p[1] for p in pts)
    span = max(1e-4, max_x - min_x, max_y - min_y)
    scale = (cell - pad * 2) / span
    mid_x, mid_y = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5

    def to_px(p):
        return (int(cx + (p[0] - mid_x) * scale), int(cy + (p[1] - mid_y) * scale))

    faces = []
    for face in mesh.faces:
        verts = [pts[i] for i in face.indices]
        if len(verts) < 3:
            continue
        ax, ay, az = verts[0]
        bx, by, bz = verts[1]
        cx2, cy2, cz2 = verts[2]
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx2 - ax, cy2 - ay, cz2 - az
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / length, ny / length, nz / length
        facing = abs(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
        factor = 0.55 + 0.55 * facing + face.glow * 0.5
        depth = sum(v[2] for v in verts) / len(verts)
        if nz > 0.0:
            depth += 1e-4
        faces.append((depth, shade(face.color, min(1.65, factor)),
                      [to_px(v) for v in verts]))
    faces.sort(key=lambda item: item[0], reverse=True)
    return faces


def render_element_sheets(out_dir: str, cell: int = 420) -> None:
    """One preview image per decoration element: the three variants side by side."""
    recs = catalog()
    os.makedirs(out_dir, exist_ok=True)
    pygame.init()
    title_font = pygame.font.SysFont("arial", 22, bold=True)
    sub_font = pygame.font.SysFont("arial", 14)
    label_font = pygame.font.SysFont("arial", 17, bold=True)
    small = pygame.font.SysFont("arial", 13)
    for element, keys in BOSS_DECOR_PROP_GROUPS.items():
        rows = [r for r in recs if r["element"] == element]
        wrapped = []
        for rec in rows:
            words = rec["description"].split()
            lines, line = [], ""
            for word in words:
                test = (line + " " + word).strip()
                if small.size(test)[0] <= cell - 36 or not line:
                    line = test
                else:
                    lines.append(line)
                    line = word
            if line:
                lines.append(line)
            wrapped.append(lines)
        text_lines = max(len(lines) for lines in wrapped)
        top = 70
        width = 3 * cell
        height = top + cell + 36 + text_lines * 17 + 10
        surface = pygame.Surface((width, height))
        surface.fill((24, 22, 22))
        surface.blit(title_font.render(
            f'{rows[0]["element_hu"]}  -  {element}  (SPD 3.3.8)',
            True, (238, 226, 196)), (16, 12))
        surface.blit(sub_font.render(
            f'{rows[0]["room"]}   |   forras: {rows[0]["source"]}', True,
            (168, 160, 140)), (16, 42))
        for col, rec in enumerate(rows):
            x0 = col * cell
            y0 = top
            pygame.draw.rect(surface, (36, 33, 32),
                             (x0 + 6, y0 + 4, cell - 12, cell - 12), border_radius=10)
            mesh = build_boss_decor_prop(rec["key"])
            cx, cy = x0 + cell // 2, y0 + cell // 2
            for _depth, color, points in _project(mesh, cx, cy, cell, pad=26):
                pygame.draw.polygon(surface, OUTLINE, points)
                pygame.draw.polygon(surface, color, points)
            label = f'v{rec["variant"]}  -  {rec["key"]}'
            surface.blit(label_font.render(label, True, (238, 226, 196)),
                         (x0 + 18, y0 + cell + 4))
            surface.blit(small.render(
                f'{rec["faces"]} face, {rec["vertices"]} vertex',
                True, (160, 184, 150)), (x0 + 18, y0 + cell + 28))
            for index, line in enumerate(wrapped[col]):
                surface.blit(small.render(line, True, (156, 146, 128)),
                             (x0 + 18, y0 + cell + 46 + index * 17))
        path = os.path.join(out_dir, f"{element}.png")
        pygame.image.save(surface, path)
        print(f"ELEMENT {path} ({width}x{height})")
    pygame.quit()


def render_sheet(out_path: str, cell: int = 228, cols: int = 3) -> None:
    recs = catalog()
    rows = (len(recs) + cols - 1) // cols
    label_h = 44
    width, height = cols * cell, rows * (cell + label_h) + 54
    pygame.init()
    surface = pygame.Surface((width, height))
    surface.fill((24, 22, 22))
    font = pygame.font.SysFont("arial", 13, bold=True)
    small = pygame.font.SysFont("arial", 11)
    title = pygame.font.SysFont("arial", 18, bold=True)
    surface.blit(title.render(
        "Shattered Baldurs' Dungeon - boss-termi es csatorna-diszitoelemek (SPD 3.3.8, 3 varians / elem, >= 200 face; hordo >= 250)",
        True, (236, 226, 200)), (14, 14))
    for index, rec in enumerate(recs):
        r, c = divmod(index, cols)
        x0 = c * cell
        y0 = 54 + r * (cell + label_h)
        pygame.draw.rect(surface, (36, 33, 32), (x0 + 4, y0 + 4, cell - 8, cell - 8),
                         border_radius=8)
        mesh = build_boss_decor_prop(rec["key"])
        cx, cy = x0 + cell // 2, y0 + cell // 2
        for _depth, color, points in _project(mesh, cx, cy, cell):
            pygame.draw.polygon(surface, OUTLINE, points)
            pygame.draw.polygon(surface, color, points)
        label = f'{rec["element"]} v{rec["variant"]}'
        surface.blit(font.render(label, True, (232, 222, 196)), (x0 + 12, y0 + cell + 2))
        info = f'{rec["key"]}  |  {rec["faces"]} face'
        surface.blit(small.render(info, True, (156, 180, 146)), (x0 + 12, y0 + cell + 20))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pygame.image.save(surface, out_path)
    pygame.quit()
    print(f"PREVIEW {out_path} ({width}x{height})")


def write_catalog(out_path: str) -> None:
    recs = catalog()
    under = [r["key"] for r in recs if r["faces"] < min_faces_for(r["element"])]
    if under:
        raise SystemExit(f"Face limit violation (< 200, hordo < 250): {under}")
    lines = [
        "# Shattered Pixel Dungeon 3.3.8 — boss-termi és csatorna-díszítőelemek voxel 3D modelljei",
        "",
        "**Generátor:** `game/render3d/boss_decor_props.py`  ",
        "**Előnézet:** `docs/boss_decor_props_preview.png`  ",
        f"**Elemek:** {len(BOSS_DECOR_PROP_GROUPS)} díszítőelem × 3 variáns = {len(recs)} modell  ",
        f"**Face-korlát:** minden boss-termi példány >= {MIN_FACES} face, a csatorna-hordó >= 250 face "
        f"(legkisebb: {min(r['faces'] for r in recs)}, legnagyobb: {max(r['faces'] for r in recs)})",
        "",
        "## Összesítő táblázat",
        "",
        "| Elem | Variáns | Kulcs | Face | Vertex | SPD-forrás | Leírás |",
        "| --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for r in recs:
        lines.append(
            f'| {r["element_hu"]} | v{r["variant"]} | `{r["key"]}` | {r["faces"]} | '
            f'{r["vertices"]} | {r["source"]} | {r["description"]} |')
    lines += ["", "## Elemek részletesen", ""]
    seen = set()
    for r in recs:
        if r["element"] in seen:
            continue
        seen.add(r["element"])
        keys = BOSS_DECOR_PROP_GROUPS[r["element"]]
        faces = ", ".join(f"`{k}` = {next(x['faces'] for x in recs if x['key'] == k)} face"
                          for k in keys)
        lines += [
            f'### {r["element_hu"]} (`{r["element"]}`)',
            "",
            f'- **Hol van az SPD 3.3.8-ban:** {r["room"]}',
            f'- **SPD-forrás:** {r["source"]}',
            f'- **Variánsok:** {faces}',
            f'- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; '
            f'mesh = build_boss_decor_prop("{keys[0]}")` (a renderer `_append_mesh` hívásához '
            f'ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)',
            "",
        ]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"CATALOG {out_path}")


def main() -> int:
    recs = catalog()
    print(f"{'kulcs':36s} {'face':>5s} {'vertex':>6s}")
    for r in recs:
        print(f'{r["key"]:36s} {r["faces"]:5d} {r["vertices"]:6d}')
    under = [r["key"] for r in recs if r["faces"] < min_faces_for(r["element"])]
    print(f"models={len(recs)} min_faces={min(r['faces'] for r in recs)} "
          f"min_barrel={min(r['faces'] for r in recs if r['element'] == 'sewer_barrel')} "
          f"under_limit={under}")
    if under:
        return 1
    write_catalog(os.path.join(ROOT, "docs", "SPD_BOSS_DECOR_PROPS_KATALOGUS.md"))
    render_sheet(os.path.join(ROOT, "docs", "boss_decor_props_preview.png"))
    render_element_sheets(os.path.join(ROOT, "docs", "boss_decor_props_preview"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
