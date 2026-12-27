"""Headless verification for the responsive menu, resize handling and torch
light alignment.

Checks, for narrowed (4:3), 16:9, ultrawide and fullscreen sizes:
  * zero non-interactive side columns / dead bars on the main menu,
  * every menu hitbox is inside the viewport and matches an action,
  * the torch light, halo and flame core project onto the exact flame pivot
    of the torch mesh (0 px drift) before and after resizing, pan and zoom,
  * smooth menu frame times (60 FPS budget).

It also writes before/after screenshots to ``verification_screenshots/``.
The "before" images render the old menu module from git HEAD with the old
centred 1280x720 UI-layer compositing, so the side columns are visible.

Run:  python tools/verify_menu_resize.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.config import LOGICAL_H, LOGICAL_W, VIEW_H, VIEW_W  # noqa: E402
from game.render3d.models import (TORCH_FLAME_Z, TORCH_SMALL_FLAME_Z,  # noqa: E402
                                  build_model)

SIZES = (
    ("narrow_4x3", (960, 720), 720),
    ("widescreen_16x9", (1280, 720), 720),
    ("ultrawide", (2560, 1080), 1080),
    ("fullscreen", (0, 0), 1080),
)
OUT_DIR = ROOT / "verification_screenshots"


class _DummyAudio:
    volume = 0.55
    muted = False
    sfx_volume = 0.8
    sfx_muted = False


class _DummyCamera:
    pitch_deg = 35.0


class _DummyRenderer:
    camera = _DummyCamera()


class _DummyKeys:
    def key(self, _action):
        return pygame.K_a


class DummyGame:
    """Minimal game object for the old menu module from git HEAD."""

    audio = _DummyAudio()
    renderer = _DummyRenderer()
    keybinds = _DummyKeys()
    camera_mode = "follow"
    mouse_move = 2
    mouse_sensitivity = 1.0


def _load_old_menu():
    """Write the HEAD version of main_menu.py to temp and import it."""
    try:
        source = subprocess.run(
            ["git", "show", "HEAD:game/ui/main_menu.py"], cwd=str(ROOT),
            capture_output=True, text=True, check=True).stdout
    except Exception as exc:  # pragma: no cover - git missing
        return None, f"git show failed: {exc}"
    tmp = Path(tempfile.gettempdir()) / "sbd_before_main_menu.py"
    tmp.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("sbd_before_main_menu", tmp)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    tmp.unlink(missing_ok=True)
    return module.MainMenu, ""


def _flame_mesh_center(small: bool) -> float:
    """Flame cone centre z read from the real torch mesh geometry."""
    mesh = build_model("torch_small" if small else "torch")
    wanted = (255, 172, 78) if small else (255, 168, 70)
    zs = []
    for face in mesh.faces:
        if tuple(face.color) == wanted:
            for index in face.indices:
                zs.append(mesh.vertices[index][2])
    return (min(zs) + max(zs)) * 0.5


def _side_columns(canvas: pygame.Surface) -> int:
    """Number of outer columns that are a flat dead bar (menu background
    fill, HUD strip tone or pure black) over the whole viewport height."""
    w, h = canvas.get_size()
    dead = {(7, 7, 8), (9, 8, 7), (26, 22, 18), (31, 27, 22), (0, 0, 0),
            (8, 7, 7), (10, 9, 8)}
    count = 0
    band = max(8, int(w * 0.015))
    for x in list(range(band)) + list(range(w - band, w)):
        column = [tuple(canvas.get_at((x, y)))[:3] for y in range(0, h, 3)]
        if all(pixel in dead for pixel in column):
            count += 1
    return count


def _before_frame(old_cls, game, w: int, h: int, mouse) -> pygame.Surface:
    page = pygame.Surface((LOGICAL_W, LOGICAL_H))
    old = old_cls()
    old.time = 1.0
    old.draw(page, game, mouse)
    canvas = pygame.Surface((w, h))
    canvas.fill((7, 7, 8))
    aspect = w / float(h)
    if abs(aspect - LOGICAL_W / LOGICAL_H) <= 0.012:
        canvas.blit(page, (0, 0))
    elif aspect > LOGICAL_W / LOGICAL_H:
        ux = (w - LOGICAL_W) // 2
        canvas.fill((26, 22, 18), (0, VIEW_H, w, h - VIEW_H))
        canvas.blit(page, (ux, 0))
    else:
        scaled = pygame.Surface((LOGICAL_W, h))
        pygame.transform.smoothscale(page, (LOGICAL_W, h), scaled)
        canvas.blit(scaled, (0, 0))
    return canvas


def _apply_size(game, size, fullscreen_target: int) -> tuple[int, int, str]:
    if size != (0, 0):
        game.fullscreen = False
        game.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        game._configure_viewport()
        return game.screen.get_size()[0], game.screen.get_size()[1], "windowed"
    try:
        game.fullscreen = True
        game.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        game._configure_viewport()
        return game.screen.get_width(), game.screen.get_height(), "fullscreen"
    except pygame.error:
        # Dummy driver without a desktop size: emulate fullscreen at 1080p.
        game.fullscreen = False
        game.screen = pygame.display.set_mode((1920, fullscreen_target),
                                              pygame.RESIZABLE)
        game._configure_viewport()
        return 1920, fullscreen_target, "fullscreen-emulated"


def _torch_check(game, label: str) -> dict:
    level = game.level
    renderer = game.renderer
    camera = renderer.camera
    small = bool(getattr(level, "small_torches", False))
    mesh_z = _flame_mesh_center(small)
    const_z = TORCH_SMALL_FLAME_Z if small else TORCH_FLAME_Z
    anchor_error = abs(mesh_z - const_z)
    camera.zoom_to(max(4.0, camera.target_distance - 2.0), immediate=True)
    camera.update_context(level, game.player.x / 32.0, game.player.y / 32.0)
    camera._ensure()
    lights = renderer._lights(level, game.engine, game.player, flicker=False)
    torch_lights = [light for light in lights
                    if tuple(light.color) == (255, 176, 96)]
    max_drift = 0.0
    checked = 0
    for torch_x, torch_y in level.torches:
        if (int(torch_x // 32), int(torch_y // 32)) not in level.explored:
            continue
        tx, ty = torch_x / 32.0, torch_y / 32.0
        match = None
        for light in torch_lights:
            if abs(light.x - tx) < 1e-6 and abs(light.y - ty) < 1e-6:
                match = light
                break
        if match is None:
            continue
        # Light/halo anchor projected by the camera.
        light_proj = camera.project((match.x, match.y, match.z))
        # Torch mesh flame pivot in world space, projected by the camera.
        mesh_proj = camera.project((tx, ty, mesh_z))
        if light_proj is None or mesh_proj is None:
            continue
        drift = ((light_proj[0] - mesh_proj[0]) ** 2 +
                 (light_proj[1] - mesh_proj[1]) ** 2) ** 0.5
        max_drift = max(max_drift, drift)
        checked += 1
    # Resize, pan and zoom again: the anchor must stay locked.
    camera.set_viewport(camera.viewport_w + 160, camera.viewport_h)
    camera.set_yaw(camera.yaw + 0.35, immediate=True)
    camera.zoom_to(camera.target_distance + 0.8, immediate=True)
    camera._ensure()
    lights = renderer._lights(level, game.engine, game.player, flicker=False)
    torch_lights = [light for light in lights
                    if tuple(light.color) == (255, 176, 96)]
    for torch_x, torch_y in level.torches:
        if (int(torch_x // 32), int(torch_y // 32)) not in level.explored:
            continue
        tx, ty = torch_x / 32.0, torch_y / 32.0
        for light in torch_lights:
            if abs(light.x - tx) < 1e-6 and abs(light.y - ty) < 1e-6:
                light_proj = camera.project((light.x, light.y, light.z))
                mesh_proj = camera.project((tx, ty, mesh_z))
                if light_proj is not None and mesh_proj is not None:
                    drift = ((light_proj[0] - mesh_proj[0]) ** 2 +
                             (light_proj[1] - mesh_proj[1]) ** 2) ** 0.5
                    max_drift = max(max_drift, drift)
                    checked += 1
                break
    return {"label": label, "torches_checked": checked,
            "mesh_flame_z": round(mesh_z, 4), "anchor_error": anchor_error,
            "max_drift_px": round(max_drift, 6),
            "ok": anchor_error < 1e-6 and max_drift <= 0.01 and checked > 0}


def main() -> int:
    from game.game import Game

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    old_cls, old_error = _load_old_menu()
    report: dict = {"sizes": {}, "torch": {}, "before_render": "" if old_cls else old_error}
    failures: list[str] = []

    game = Game(seed=4242)
    game.mode = "menu"
    game.level = None
    game.player = None
    game.mouse_pos = (0.0, 0.0)

    for tag, requested, _fs_h in SIZES:
        w, h, mode = _apply_size(game, requested, _fs_h)
        mouse = (w * 0.5, h * 0.55)
        # Warm up so caches and hover animation settle.
        for _ in range(28):
            game.menu.time += 1.0 / 60.0
            game.menu.update(1.0 / 60.0)
            game.menu.draw(game.canvas, game, mouse)
        samples = []
        for _ in range(90):
            started = time.perf_counter()
            game.menu.update(1.0 / 60.0)
            game.menu.draw(game.canvas, game, mouse)
            samples.append((time.perf_counter() - started) * 1000.0)
        avg_ms = sum(samples) / len(samples)
        max_ms = max(samples)
        info = game.menu.last_layout_info
        side = _side_columns(game.canvas)
        hits = [(tuple(r), a) for r, a, _p in game.menu.hits]
        bounds_ok = bool(info.get("ok")) and all(
            0 <= r[0] and 0 <= r[1] and r[0] + r[2] <= w and r[1] + r[3] <= h
            for r, _a in hits)
        actions = sorted(a for _r, a in hits)
        entry = {
            "requested": list(requested), "actual": [w, h], "mode": mode,
            "canvas": list(game.canvas.get_size()),
            "side_columns": side, "hits": len(hits), "actions": actions,
            "bounds_ok": bounds_ok, "layout_ok": bool(info.get("ok")),
            "avg_frame_ms": round(avg_ms, 3), "max_frame_ms": round(max_ms, 3),
        }
        if side != 0:
            failures.append(f"{tag}: {side} dead side columns")
        if not bounds_ok:
            failures.append(f"{tag}: menu hitboxes outside viewport/clipped")
        if actions != ["load", "new", "quit", "settings"]:
            failures.append(f"{tag}: root menu actions {actions}")
        if avg_ms > 16.7:
            failures.append(f"{tag}: menu avg frame {avg_ms:.2f} ms > 16.7 ms")
        # Hover + click alignment: every button centre must resolve to itself.
        ok_clicks = True
        for rect, action, _payload in game.menu.hits:
            resolved = game.menu.click(rect.center)
            if not resolved or resolved[0] != action:
                ok_clicks = False
        entry["click_alignment_ok"] = ok_clicks
        if not ok_clicks:
            failures.append(f"{tag}: menu click hitboxes misaligned")
        # Save after screenshot.
        pygame.image.save(game.canvas, str(OUT_DIR / f"after_{tag}.png"))
        # Save before screenshot (old HEAD menu + old centred UI layer).
        if old_cls is not None:
            dummy = DummyGame()
            before = _before_frame(old_cls, dummy, w, h, mouse)
            pygame.image.save(before, str(OUT_DIR / f"before_{tag}.png"))
            entry["before_side_columns"] = _side_columns(before)
        else:
            entry["before_side_columns"] = None
        report["sizes"][tag] = entry

        # In-game torch alignment at this viewport size.
        game.start_new_game("harcos", seed=4242)
        for _ in range(3):
            game.update(1.0 / 60.0)
        game.draw()
        torch_info = _torch_check(game, tag)
        report["torch"][tag] = torch_info
        if not torch_info["ok"]:
            failures.append(f"{tag}: torch check failed {torch_info}")
        # In-game screenshot: 3D world + full-width HUD bar.
        pygame.image.save(game.canvas, str(OUT_DIR / f"ingame_{tag}.png"))
        # Back to the menu for the next size.
        game.mode = "menu"
        game.level = None
        game.player = None
        game.menu.state = "root"

    # Fullscreen toggle path via F11 must also keep the menu full-width.
    try:
        game.screen = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
        game._configure_viewport()
        game._set_fullscreen(True)
        game._configure_viewport()
        report["fullscreen_toggle"] = {
            "size": list(game.screen.get_size()),
            "fullscreen": game.fullscreen,
        }
        game._set_fullscreen(False)
    except pygame.error as exc:
        report["fullscreen_toggle"] = {"error": str(exc)}

    report["ok"] = not failures
    report["failures"] = failures
    (OUT_DIR / "resize_verification.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    _write_index(report)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def _write_index(report: dict) -> None:
    lines = [
        "# Verification screenshots - responsive menu, resize and torch alignment",
        "",
        "Generated by `python tools/verify_menu_resize.py` (headless SDL dummy driver).",
        "`before_*` renders the old menu module from git HEAD with the old centred",
        "1280x720 UI-layer compositing (side columns visible on wide screens).",
        "`after_*` renders the new full-viewport animated menu.",
        "`ingame_*` shows the 3D world with the full-width stone HUD bar.",
        "",
        "| Size | Actual px | Before side cols | After side cols | Avg frame ms | Max frame ms | Torch drift px |",
        "|---|---|---|---|---|---|---|",
    ]
    for tag, _req, _h in SIZES:
        entry = report["sizes"].get(tag, {})
        torch = report["torch"].get(tag, {})
        lines.append(
            f"| {tag} | {entry.get('actual')} | {entry.get('before_side_columns')} | "
            f"{entry.get('side_columns')} | {entry.get('avg_frame_ms')} | "
            f"{entry.get('max_frame_ms')} | {torch.get('max_drift_px')} |")
    lines += [
        "",
        f"Overall result: **{'PASS' if report.get('ok') else 'FAIL'}**",
        "",
        "Screenshots: " + ", ".join(
            f"`{p.name}`" for p in sorted(OUT_DIR.glob("*.png"))),
        "",
    ]
    (OUT_DIR / "SCREENSHOT_INDEX.md").write_text("\n".join(lines),
                                                 encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
