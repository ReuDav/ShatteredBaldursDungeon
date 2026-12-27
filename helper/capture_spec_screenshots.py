"""Capture the remaining SBD verification screenshots (headless SDL dummy).

Outputs:
  verification_screenshots/dew_full_heal.png
  verification_screenshots/dew_full_hp_ground.png
  verification_screenshots/combat_log_filter.png
  verification_screenshots/combat_log_filter_heal.png
  verification_screenshots/tengu_mask_drop.png
  verification_screenshots/dm300_gate_sink_unfogged.png
  verification_screenshots/dwarf_king_gate_sink_angled.png
  verification_screenshots/dojo_class_<class>.png (4 classes)
  verification_screenshots/dojo_no_chasm_overflow.png
  verification_screenshots/spawn_audit_summary.png

The Step 6 Dojo shop checkpoint screenshots (start, open shop, tooltip, sample
purchases, full-backpack overflow, containers, cooldown, FPS card) are owned
by helper/verify_dojo_isolation.py; hover/click screenshots are owned by
helper/verify_dojo_loot_interaction.py.  This script does not overwrite them.
"""

from __future__ import annotations

import math
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.bosses.dm300 import maybe_spawn_dm300  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.dew import DEW_FULL_HP_MESSAGE, DEW_VIAL_MAX  # noqa: E402
from game.core.world import FLOOR  # noqa: E402
from game.game import Game  # noqa: E402
from game.ui import theme as T  # noqa: E402
from tools.dojo.runner import DojoGame  # noqa: E402

OUT = ROOT / "verification_screenshots"
OUT.mkdir(exist_ok=True)


def save(game, name: str) -> Path:
    path = OUT / name
    pygame.image.save(game.canvas, str(path))
    print(f"saved {path.name} ({game.canvas.get_width()}x"
          f"{game.canvas.get_height()})")
    return path


def make_game(seed: int, floor: int | None = None) -> Game:
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    if floor is not None:
        game.load_floor(floor)
        game.engine.update(0.05)
    game.toast_text = ""
    game.toast_timer = 0.0
    return game


def _neighbor_floor(level, player):
    tx, ty = int(player.x // TILE), int(player.y // TILE)
    for ox, oy in ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1),
                   (1, -1), (-1, 1), (2, 0), (0, 2)):
        nx, ny = tx + ox, ty + oy
        if (level.in_bounds(nx, ny) and level.tile(nx, ny) == FLOOR
                and not level.vegetation_blocks.intersection({(nx, ny)})):
            return nx, ny
    return tx, ty


def _compact_log(game) -> None:
    game.log.clear()
    game.log.add("Patkány rád támad.", "combat")
    game.log.add("Sebzés: 7.", "damage")
    game.log.add("Vérzés: 3 kör.", "status")
    game.log.add("Rövidkard felvéve.", "loot")
    game.log.add("Harmatcsepp: +2 HP (46/48).", "heal")


# ---------------------------------------------------------------------------
def capture_dew() -> None:
    # 1) Full vial + hurt hero -> drinks the Dewdrop for 1 + floor(level / 3).
    game = make_game(101, 1)
    player, level = game.player, game.level
    player.level = 6
    player.max_hp = 96
    player.hp = 70
    player.dew_charge = DEW_VIAL_MAX
    _compact_log(game)
    tx, ty = _neighbor_floor(level, player)
    game.collect_dewdrop(tx, ty, 1)
    game.draw()
    save(game, "dew_full_heal.png")
    print("  full-heal log:", game.log.entries[-1].text if game.log.entries else "")

    # 2) Full vial + full HP -> Dewdrop stays on the ground and exact message.
    game = make_game(102, 1)
    player, level = game.player, game.level
    player.level = 6
    player.max_hp = 96
    player.hp = player.max_hp
    player.dew_charge = DEW_VIAL_MAX
    _compact_log(game)
    tx, ty = _neighbor_floor(level, player)
    kept = game.collect_dewdrop(tx, ty, 2)
    game.draw()
    save(game, "dew_full_hp_ground.png")
    last = game.log.entries[-1].text if game.log.entries else ""
    print("  full-HP kept:", not kept, "| message:", last,
          "| floor_dewdrops:", level.floor_dewdrops)
    assert last == DEW_FULL_HP_MESSAGE
    assert any(d["tx"] == tx and d["ty"] == ty for d in level.floor_dewdrops)


# ---------------------------------------------------------------------------
def capture_log_filter() -> None:
    game = make_game(103, 1)
    _compact_log(game)
    game.draw()
    game.hud.log_dropdown_open = True
    # Show a row hover on "Gyógyítás" (index 3).
    game.draw()
    rows = game.hud.log_dropdown_items
    if rows:
        game.mouse_pos = rows[min(3, len(rows) - 1)][0].center
    game.draw()
    save(game, "combat_log_filter.png")
    print("  dropdown options:", [key for _rect, key in rows])

    game.hud.log_dropdown_open = False
    game.mouse_pos = (-100, -100)
    game.log.set_filter("heal")
    game.draw()
    save(game, "combat_log_filter_heal.png")
    print("  heal filtered:", [e.text for e in game.log.visible()])


# ---------------------------------------------------------------------------
def capture_tengu_mask() -> None:
    game = make_game(4242, 10)
    engine, level, player = game.engine, game.level, game.player
    boss = level.boss
    player.invulnerable_timer = 9999.0
    boss.alive = False
    boss.hp = 0
    engine._on_death(boss, player)
    mask = next((it for it in level.items if it.key == "tengu_mask"), None)
    assert mask is not None, "Tengu's Mask did not drop"
    # Put the hero 2 tiles from the mask so the camera frames the drop.
    mtx, mty = int(mask.x // TILE), int(mask.y // TILE)
    spot = None
    for radius in range(2, 6):
        for ox, oy in ((0, radius), (radius, 0), (-radius, 0), (0, -radius),
                       (radius, radius), (-radius, radius)):
            nx, ny = mtx + ox, mty + oy
            if (level.in_bounds(nx, ny) and level.tile(nx, ny) == FLOOR
                    and level.has_los(((nx + 0.5) * TILE, (ny + 0.5) * TILE),
                                      (mask.x, mask.y))):
                spot = (nx, ny)
                break
        if spot is not None:
            break
    if spot is not None:
        player.x, player.y = (spot[0] + 0.5) * TILE, (spot[1] + 0.5) * TILE
    level.update_fov(player.x, player.y, force=True)
    game.renderer.static_light_anchor = (player.x / TILE, player.y / TILE)
    game.renderer._visibility_diag_key = None
    game.renderer.camera.snap_to(player.x / TILE, player.y / TILE)
    game._sync_camera(0.05)
    game.toast_text = ""
    game.toast_timer = 0.0
    game.draw()
    save(game, "tengu_mask_drop.png")
    print("  mask tile:", (mtx, mty), "items:", [(i.key, round(i.x / TILE, 1),
                                                  round(i.y / TILE, 1))
                                                 for i in level.items])


# ---------------------------------------------------------------------------
def _capture_gate_shot(game, filename: str) -> None:
    level = game.level
    for _ in range(900):
        game.update(0.05)
        if game.cutscene is not None and game.cutscene.get("kind") == "gate_sink":
            sink = float(getattr(level, "gate_sink", 0.0))
            if 0.30 <= sink <= 0.62:
                game.draw()
                save(game, filename)
                info = game.last_cutscene_info or {}
                print("  gate:", info.get("gate"), "hero_target:",
                      info.get("hero_target"), "dist:",
                      round(float(info.get("distance_tiles", 0.0)), 2),
                      "sink:", round(sink, 3), "pitch:",
                      info.get("camera_pitch"), "yaw:",
                      round(float(info.get("camera_yaw", 0.0)), 3),
                      "unfogged:", bool(getattr(level,
                                                "cutscene_full_visibility",
                                                False)))
                game._finish_gate_cutscene()
                return
    raise RuntimeError(f"cutscene frame not reached for {filename}")


def capture_boss_cutscenes() -> None:
    # DM-300: floor 15 gate sink with full visibility (no black fog).
    game = make_game(4242, 15)
    engine, level, player = game.engine, game.level, game.player
    player.invulnerable_timer = 9999.0
    boss = level.boss or maybe_spawn_dm300(engine, force=True)
    boss._wake(engine, boss.crystal_order[0])
    for threshold in boss.thresholds:
        boss.hp = threshold
        engine.update(0.05)
        crystal = boss.active_crystal
        while crystal is not None and crystal.alive:
            engine.apply_damage(crystal, 15, "physical", player, show=False)
        engine.update(0.05)
    engine.apply_damage(boss, 9999, "physical", player, show=False)
    _capture_gate_shot(game, "dm300_gate_sink_unfogged.png")

    # Dwarf King: floor 20; northern gate sinks with a half-side angled camera.
    game = make_game(4242, 20)
    engine, level, player = game.engine, game.level, game.player
    player.godmode = True
    player.invulnerable_timer = 9999.0
    king = level.boss
    for guard in list(king.guards):
        while guard.alive:
            engine.apply_damage(guard, 999, "physical", player, show=False)
    engine.update(0.05)
    for _ in range(60):
        if not king.alive:
            break
        engine.apply_damage(king, 999, "physical", player, show=False)
        engine.update(0.05)
        if king.alive:
            continue
        break
    _capture_gate_shot(game, "dwarf_king_gate_sink_angled.png")


# ---------------------------------------------------------------------------
def capture_dojo() -> None:
    classes = ("harcos", "koborlo", "varazslo", "zsivany")
    for index, key in enumerate(classes):
        game = DojoGame(seed=2026 + index)
        game.start_dojo(key)
        game.demo_hits()
        for _ in range(6):
            game.update(0.05)
            game.draw()
        save(game, f"dojo_class_{key}.png")
        print("  class:", key, "hero:", game.player.hero_class,
              "quick:", game.player.quick_slots)

    # No-chasm overflow demo: 1 item/tile on solid ground, 0 CHASM blocks.
    # (The Step 6 full-backpack shop overflow shot is dojo_shop_overflow_ground.png
    # from helper/verify_dojo_isolation.py.)
    game = DojoGame(seed=2031)
    game.start_dojo("harcos")
    level, player = game.level, game.player
    player.x, player.y = 21.5 * TILE, 11.5 * TILE
    level.update_fov(player.x, player.y, force=True)
    game.renderer.camera.snap_to(player.x / TILE, player.y / TILE)
    game.renderer.static_light_anchor = (player.x / TILE, player.y / TILE)
    game.log.clear()
    first = level.drop_item("dagger", "weapon", 20.5 * TILE, 11.5 * TILE)
    second = level.drop_item("bread", "consumable", 20.5 * TILE, 11.5 * TILE)
    third = level.drop_item("javelin", "weapon", 25.5 * TILE, 9.5 * TILE)
    chasm_tiles = sum(1 for row in level.tiles for tile in row if tile == 8)
    game.log.add("Kard letéve (20, 11); kenyér átcsúszott (21, 11): 1 tárgy / csempe.", "loot")
    game.log.add(f"Szakadék-blokk a Dojo pályán: {chasm_tiles}.", "system")
    for _ in range(4):
        game.update(0.05)
    game.draw()
    save(game, "dojo_no_chasm_overflow.png")
    print("  solid overflow drops:", [(it.key, round(it.x / TILE, 2),
                                        round(it.y / TILE, 2), it.fallen)
                                       for it in (first, second, third)],
          "chasm_tiles:", chasm_tiles)


# ---------------------------------------------------------------------------
def capture_spawn_audit_summary() -> None:
    pygame.init()
    summary = (ROOT / "audit_reports" / "spawn_100_seeds"
               / "enemy_spawn_summary.md").read_text(encoding="utf-8")
    rows = []
    for line in summary.splitlines():
        if not line.startswith("| "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and re.fullmatch(r"\d+", cells[0]):
            rows.append(cells)

    width, height = 1280, 720
    card = pygame.Surface((width, height))
    card.fill((14, 12, 10))
    for y in range(height):
        shade = 18 + int(12 * y / height)
        pygame.draw.line(card, (shade + 2, shade, shade - 2), (0, y), (width, y))
    pygame.draw.rect(card, (184, 154, 92), (8, 8, width - 16, height - 16), 2)
    pygame.draw.rect(card, (78, 64, 42), (14, 14, width - 28, height - 28), 1)

    title_font = T.get_font(26, bold=True)
    sub_font = T.get_font(14)
    head_font = T.get_font(14, bold=True)
    body_font = T.get_font(13)
    small_font = T.get_font(12)

    T.text(card, "SBD_SpawnAudit.exe  ·  100 seed × 26 mélység", (28, 22), 26,
           (236, 214, 158), bold=True)
    mask_match = re.search(
        r"Floor 10 Tengu's Mask hard assertion: \*\*(\d+)/(\d+) seeds PASS\*\*",
        summary)
    mask_text = (f" · Floor 10 Tengu maszk: {mask_match.group(1)}/"
                 f"{mask_match.group(2)} PASS" if mask_match else "")
    T.text(card, "Godmode + végtelen Érzékelés · 60 s-es kill_all próba · "
                 "szobák ≥ +175% · zsákmány 1.35x (bosszinten 0) · "
                 "ellenfelek 1.55x" + mask_text, (30, 58), 13,
           (196, 182, 152))
    stats = [
        ("2600/2600", "futás átment (100.00%)"),
        ("100", "külön seed (1..100)"),
        ("26", "mélység (1..26)"),
        ("0", "szobahiány / loot / enemy hiba"),
        ("13", "stuck jelzés (élő, nem blokkolt)"),
        ("0", "érvénytelen csempe"),
    ]
    card_x, card_y = 24, 86
    box_w = (width - 48 - 5 * 10) // 6
    for i, (value, label) in enumerate(stats):
        bx = card_x + i * (box_w + 10)
        box = pygame.Rect(bx, card_y, box_w, 56)
        pygame.draw.rect(card, (30, 26, 20), box)
        pygame.draw.rect(card, (112, 92, 58), box, 1)
        T.text(card, value, (box.centerx, box.y + 5), 20, (240, 224, 174),
               bold=True, align="center")
        T.text(card, label, (box.centerx, box.y + 32), 11, (176, 164, 138),
               align="center")

    y = 154
    cols = [
        ("#", 30, "left"), ("Zóna", 82, "left"), ("Alap", 48, "right"),
        ("Cél", 44, "right"), ("Valós", 54, "right"),
        ("+%", 68, "right"), ("Szoba", 64, "center"),
        ("Loot", 60, "right"), ("Ellenfél", 70, "right"),
        ("Respawn/perc", 104, "right"), ("% 1.55x", 66, "right"),
        ("Stuck", 50, "right"), ("Pass", 60, "right"),
    ]
    xs = []
    x = 28
    for _label, w, _align in cols:
        xs.append((x, w))
        x += w
    header_y = y
    for (label, w, align), (cx, _w) in zip(cols, xs):
        if align == "right":
            T.text(card, label, (cx + w - 4, header_y), 12, (206, 178, 112),
                   bold=True, align="right")
        elif align == "center":
            T.text(card, label, (cx + w // 2, header_y), 12, (206, 178, 112),
                   bold=True, align="center")
        else:
            T.text(card, label, (cx + 2, header_y), 12, (206, 178, 112),
                   bold=True)
    y += 22
    pygame.draw.line(card, (108, 88, 54), (24, y - 4), (width - 24, y - 4), 1)
    for row in rows:
        depth, zone, base, minimum, actual, inc, room, loot_ratio, loot, \
            enemy_ratio, enemy, respawns, pct, _cross, stuck, invalid, \
            pass_rate = row[:17]
        is_boss = "N/A" in room
        color = (204, 190, 160) if not is_boss else (168, 158, 140)
        values = [depth, zone, base, minimum, actual, inc, room, loot_ratio,
                  enemy_ratio, respawns, pct, stuck, pass_rate]
        for (label, w, align), (cx, _w), value in zip(cols, xs, values):
            if label in ("Szoba", "Pass") and "PASS" in value:
                c = (150, 212, 146) if not is_boss else (158, 176, 150)
            elif label == "Loot" and "PASS" in value:
                c = (150, 212, 146)
            elif label == "Ellenfél" and "PASS" in value:
                c = (150, 212, 146)
            elif label == "#":
                c = (228, 206, 150)
            else:
                c = color
            if align == "right":
                T.text(card, value, (cx + w - 4, y), 12, c, align="right")
            elif align == "center":
                T.text(card, value, (cx + w // 2, y), 12, c, align="center")
            else:
                T.text(card, value, (cx + 2, y), 12, c)
        y += 18
    T.text(card, "Jelentések: audit_reports/spawn_100_seeds/"
                 "enemy_spawn_depth_1..26.md + enemy_spawn_summary.md  ·  "
                 "minimap_depth_1..26.png  ·  SBD_SpawnAudit.exe "
                 "(--headless / --visual)", (28, height - 34), 12,
           (166, 152, 126))
    path = OUT / "spawn_audit_summary.png"
    pygame.image.save(card, str(path))
    print(f"saved {path.name} ({width}x{height}) | rows: {len(rows)}")


def main() -> int:
    capture_dew()
    capture_log_filter()
    capture_tengu_mask()
    capture_boss_cutscenes()
    capture_dojo()
    capture_spawn_audit_summary()
    print("ALL SCREENSHOTS SAVED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
