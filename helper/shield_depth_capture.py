"""Capture reproducible round-shield screenshots for the depth-sorting study.

The painter's renderer sorts whole faces by one average depth, so a shield
that overlaps the hero or a wall can draw in the wrong order.  This tool does
not change the renderer: it only drives the real game into a fixed state and
saves the logical canvas plus a settings file, so a later fix can be measured
against the same images.

Output (default ``docs/shield_depth_baseline/``)
------------------------------------------------
``world_held_front.png``      equipped round shield, default camera
``world_held_side.png``       equipped round shield, camera orbited +55 deg
``world_ground_round.png``    round shield lying on the floor
``inventory_tooltip.png``     live inventory with the round-shield tooltip
``preview_angles.png``        inventory preview renderer at 0/45/90 degrees
``settings.json``             version, seed, camera and file hashes
``README.md``                 how to reproduce and what to compare

Usage
-----
    python helper/shield_depth_capture.py
    python helper/shield_depth_capture.py --out docs/my_baseline

The script never writes a save file: it starts a fresh run in memory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game import __version__  # noqa: E402
from game.config import TILE, VIEW_H, VIEW_W  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d.preview import draw_item_preview, preview_sprite_for  # noqa: E402
from game.data.items import find_item  # noqa: E402

DEFAULT_SEED = 4242
DEFAULT_FLOOR = 1
SHIELD_KEYS = ("round_shield", "epic_shield")

# The camera is set after the game's own follow/zoom sync, so these values
# win.  Chosen to show the shield rim against the hero's torso.
WORLD_DISTANCE = 2.6
WORLD_PITCH_DEG = 35.0
WORLD_YAW_DEG = -16.0
SIDE_YAW_OFFSET_DEG = 55.0
# Preview sheet angles, in degrees.
PREVIEW_ANGLES = (0, 45, 90)
PREVIEW_CELL = 160


def _new_game(seed: int, floor: int) -> Game:
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.log.clear()
    game.load_floor(floor, intro=True)
    game.toast_text = ""
    game.toast_timer = 0.0
    game.fps = float(60)
    game.mouse_pos = (0.0, 0.0)
    return game


def _refresh_view(game: Game) -> None:
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.reset_level()
    game.renderer.focus(game.player)
    game._sync_camera(0.0)


def _place_camera(game: Game, yaw_deg: float) -> None:
    cam = game.renderer.camera
    cam.distance = WORLD_DISTANCE
    cam.target_distance = WORLD_DISTANCE
    cam.set_pitch(WORLD_PITCH_DEG)
    cam.yaw = math.radians(yaw_deg)
    game._sync_camera(0.0)


def _label(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _capture(game: Game, path: Path) -> None:
    game.draw()
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(game.canvas, str(path))
    print(f"{_label(path)}: {path.stat().st_size} byte")


def _equip_shield(game: Game, key: str) -> None:
    game.player.add_item(key)
    game.player.equip(key)
    if game.player.shield_key != key:
        raise RuntimeError(f"Nem sikerült felvenni a pajzsot: {key}")
    game.log.clear()


def world_held(output: Path, seed: int, floor: int) -> dict:
    game = _new_game(seed, floor)
    _equip_shield(game, "round_shield")
    _refresh_view(game)

    _place_camera(game, WORLD_YAW_DEG)
    _capture(game, output / "world_held_front.png")

    _place_camera(game, WORLD_YAW_DEG + SIDE_YAW_OFFSET_DEG)
    _capture(game, output / "world_held_side.png")

    cam = game.renderer.camera
    return {
        "world_held": {
            "shield_key": "round_shield",
            "distance": round(cam.distance, 4),
            "pitch_deg": round(cam.pitch_deg, 3),
            "yaw_deg_front": round(math.degrees(cam.yaw) - SIDE_YAW_OFFSET_DEG, 3),
            "yaw_deg_side": round(WORLD_YAW_DEG + SIDE_YAW_OFFSET_DEG, 3),
            "fov_deg": 55.0,
            "render_scale": cam.render_scale,
            "canvas": [game.canvas.get_width(), game.canvas.get_height()],
            "hero_weapon": game.player.weapon_key,
            "hero_armor": game.player.armor_key,
            "hero_shield": game.player.shield_key,
        }
    }


def world_ground(output: Path, seed: int, floor: int) -> dict:
    game = _new_game(seed, floor)
    _refresh_view(game)
    player = game.player
    # Toward the camera side of the hero, on open floor: the shield lies in
    # front of the hero's feet instead of behind the stairs.
    item = game.level.drop_item("round_shield", "armor",
                                player.x + TILE * 0.2, player.y + TILE * 1.5)
    _place_camera(game, WORLD_YAW_DEG)
    _capture(game, output / "world_ground_round.png")
    return {
        "world_ground": {
            "shield_key": "round_shield",
            "drop_offset_tiles": [0.2, 1.5],
            "distance": round(game.renderer.camera.distance, 4),
            "pitch_deg": round(game.renderer.camera.pitch_deg, 3),
            "yaw_deg": round(math.degrees(game.renderer.camera.yaw), 3),
            "item_position": [round(item.x, 3), round(item.y, 3)],
            "near_lod": True,
        }
    }


def inventory_tooltip(output: Path, seed: int, floor: int) -> dict:
    from unittest.mock import patch

    game = _new_game(seed, floor)
    game.player.add_item("round_shield")
    _refresh_view(game)
    game.show_inventory = True
    game.paused = False
    # The tooltip preview rotates with pygame.time.get_ticks().  Freeze the
    # clock so two runs produce the same image; 540 ticks is about 34 deg,
    # which shows the shield face instead of its thin edge.
    frozen_ticks = 540
    with patch("pygame.time.get_ticks", return_value=frozen_ticks):
        game.draw()  # first pass builds the inventory hit boxes
        row = next((entry for entry in game.hud.inventory_rows
                    if str(entry[2]).startswith("round_shield")), None)
        if row is None:
            raise RuntimeError("A kerek pajzs nem jelent meg a hátizsákban.")
        game.mouse_pos = (float(row[0].centerx), float(row[0].centery))
        _capture(game, output / "inventory_tooltip.png")
    return {
        "inventory_tooltip": {
            "shield_key": "round_shield",
            "hover_cell": [row[0].x, row[0].y, row[0].w, row[0].h],
            "slot_kind": row[1],
            "frozen_ticks": frozen_ticks,
            "tooltip_angle_deg": round(frozen_ticks / 900.0 * 57.2958, 2),
            "tooltip_source": "game/render3d/preview.py",
        }
    }


def preview_angles(output: Path) -> dict:
    """Render the inventory preview alone at fixed angles for comparison."""
    cells = len(SHIELD_KEYS) * len(PREVIEW_ANGLES)
    width = cells * PREVIEW_CELL
    surface = pygame.Surface((width, PREVIEW_CELL))
    surface.fill((18, 18, 22))
    used: list[dict] = []
    x = 0
    for key in SHIELD_KEYS:
        item = find_item(key)
        sprite = preview_sprite_for(key)
        color = tuple(item.color)
        for angle in PREVIEW_ANGLES:
            rect = pygame.Rect(x + 8, 8, PREVIEW_CELL - 16, PREVIEW_CELL - 16)
            draw_item_preview(surface, rect, sprite, color,
                              angle=math.radians(angle))
            used.append({"key": key, "sprite": sprite, "angle_deg": angle,
                         "cell_x": x})
            x += PREVIEW_CELL
    path = output / "preview_angles.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))
    print(f"{_label(path)}: {path.stat().st_size} byte")
    return {"preview_angles": {"cells": used, "cell_size": PREVIEW_CELL}}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return ""


def settings(seed: int, floor: int, parts: list[dict]) -> dict:
    files = ("game/render3d/models.py", "game/render3d/renderer3d.py",
             "game/render3d/preview.py", "game/render3d/camera.py",
             "game/render3d/geometry.py", "game/render3d/trap_models.py")
    data = {
        "purpose": "Round-shield depth-sorting baseline (painter's algorithm)",
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "game_version": __version__,
        "git_head": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "python": platform.python_version(),
        "pygame": pygame.version.ver,
        "platform": platform.platform(),
        "seed": seed,
        "floor": floor,
        "hero_class": "harcos",
        "logical_resolution": [VIEW_W, VIEW_H],
        "world_camera": {
            "model": "Camera3D perspective",
            "distance": WORLD_DISTANCE,
            "pitch_deg": WORLD_PITCH_DEG,
            "yaw_deg_default": WORLD_YAW_DEG,
            "fov_deg": 55.0,
            "render_scale": 1.0,
        },
        "renderer": {
            "sort": "painter's algorithm, one average depth per face",
            "shading": "flat per-face color with fixed light rig",
            "note": "The depth prototype is NOT used by the game.",
        },
        "shield_keys": list(SHIELD_KEYS),
        "preview_angles_deg": list(PREVIEW_ANGLES),
        "file_sha256": {name: _sha256(ROOT / name) for name in files},
        "captures": parts,
    }
    return data


README = """# Round-shield depth baseline

These images are a fixed reference for the round-shield sorting artifact.
The game still uses a painter's algorithm: each face gets one average depth,
so a shield that overlaps the hero, a wall or the floor can draw in the wrong
order. The renderer was not changed to make these images.

## Files

| File | What it shows |
|---|---|
| `world_held_front.png` | Round shield equipped, default camera angle |
| `world_held_side.png` | Same scene, camera orbited 55 degrees |
| `world_ground_round.png` | Round shield on the floor beside the hero |
| `inventory_tooltip.png` | Live inventory with the round-shield tooltip |
| `preview_angles.png` | Inventory preview at 0, 45 and 90 degrees (round and epic shield) |
| `settings.json` | Game version, seed, camera values and source hashes |

## Reproduce

```text
python helper/shield_depth_capture.py
```

Fixed values: seed 4242, floor 1, hero class `harcos`, camera distance 4.0,
pitch 35 degrees, default yaw -16 degrees, logical view 1280x552, SDL dummy
drivers. The dungeon layout, item colors and camera are deterministic, so two
runs on the same commit should produce the same images.

The game uses the installed pygame and its own flat-shading palette. A
different pygame version or a changed model/renderer file (see the hashes in
`settings.json`) can change the pixels. Compare only images with matching
hashes.

## What to measure later

1. Look for shield faces drawn in front of the torso or behind the floor that
   should be occluded. Mark the rim, boss and studs.
2. Record the artifact positions in the two world images and in the preview
   sheet.
3. After a depth-aware renderer candidate exists, capture the same images and
   compare pixel by pixel plus by eye. A correct result removes the incorrect
   face order; it must not change colors, lighting or outlines.
4. Keep the painter fallback and check the inventory preview separately.
"""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Reproducible round-shield depth baseline capture")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--floor", type=int, default=DEFAULT_FLOOR)
    parser.add_argument("--out",
                        default=str(ROOT / "docs" / "shield_depth_baseline"))
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    captures: list[dict] = []
    captures.append(world_held(out, args.seed, args.floor))
    captures.append(world_ground(out, args.seed, args.floor))
    captures.append(inventory_tooltip(out, args.seed, args.floor))
    captures.append(preview_angles(out))

    data = settings(args.seed, args.floor, captures)
    (out / "settings.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "README.md").write_text(README, encoding="utf-8")
    print(f"Kész: {len(captures)} felvétel a {out} mappában.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
