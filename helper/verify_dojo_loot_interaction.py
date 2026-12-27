"""Step 6.6 / Step 8 verification: Dojo loot hover, click loot, evidence.

Headless checks + screenshots:
  * blocked next-floor attempt with the exact `Dojo mód: nincs további szint.`
    message and depth_1/campaign not started;
  * thin light-blue hover outline on the shopkeeper NPC and on a chest, absent
    without hover and gone at once after the counter opens or the container
    becomes empty;
  * unified click interaction (shopkeeper NPC, chest, barrel, crate, urn,
    ground loot) with one-copy transfer, empty state, HUD/log sync and
    auto-approach for out-of-reach clicks;
  * console / inventory / camera-drag / right-click never trigger loot.

Writes screenshots and DOJO_LOOT_HOVER_VERIFICATION.md to
verification_screenshots/.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.loot_interaction import (  # noqa: E402
    ILootable, LOOT_OUTLINE_COLOR, LootInteractionController,
)
from game.data.items import item_display_name  # noqa: E402
from tools.dojo.runner import DojoGame, LootInteractable  # noqa: E402

OUT = ROOT / "verification_screenshots"


def save(game: DojoGame, name: str) -> None:
    pygame.image.save(game.canvas, str(OUT / name))


def draw(game: DojoGame, frames: int = 2) -> None:
    for _ in range(frames):
        game.draw()


def place(game: DojoGame, x: float, y: float,
          cam: tuple[float, float] | None = None) -> None:
    game.player.x, game.player.y = x, y
    game._clear_path()
    game.level.update_fov(x, y, force=True)
    game.renderer.focus(game.player)
    for _ in range(2):
        game.update(0.05)
    if cam is not None:
        game.renderer.camera.snap_to(cam[0], cam[1])
    game.draw()


def hover_at(game: DojoGame, canvas_pos, frames: int = 2):
    game.set_dojo_pointer(canvas_pos)
    draw(game, frames)
    return game.hovered_loot


def outline_pixels(surface, rect: pygame.Rect, margin: int = 4) -> int:
    count = 0
    top = max(0, rect.top - margin)
    left = max(0, rect.left - margin)
    bottom = min(surface.get_height(), rect.bottom + margin)
    right = min(surface.get_width(), rect.right + margin)
    for y in range(top, bottom):
        for x in range(left, right):
            if surface.get_at((x, y))[:3] == LOOT_OUTLINE_COLOR:
                count += 1
    return count


def log_tail(game: DojoGame, count: int = 5) -> list[str]:
    entries = getattr(game.log, "entries", [])
    return [str(getattr(entry, "text", entry)) for entry in entries[-count:]]


def main() -> int:
    pygame.init()
    rows: list[tuple[str, bool, str]] = []
    shots: list[tuple[str, str]] = []
    ok = True

    def check(label: str, passed: bool, observed: str) -> None:
        nonlocal ok
        ok = ok and bool(passed)
        rows.append((label, bool(passed), observed))

    # --------------------------------------------------------------
    # 1. Blocked next-floor attempt (depth_1 campaign must not start)
    # --------------------------------------------------------------
    game = DojoGame(seed=2026)
    game.start_dojo("harcos")
    game.open_console()
    game.console.buffer = "goto 2"
    game.console.submit(game)
    goto_answer = game.console.output[-1]
    draw(game, 3)
    save(game, "dojo_blocked_next_floor.png")
    shots.append(("dojo_blocked_next_floor.png",
                  "0-console `goto 2` rejected with `Dojo mód: nincs további "
                  "szint.`; floor stays 1 (Dojo), no depth_1 campaign."))
    texts = log_tail(game, 8)
    check("blocked next-floor message + depth_1 not started",
          game.floor == 1 and game.level.floor == 1
          and game.level.zone.key == "dojo" and game.generator is None
          and set(game.levels) == {1}
          and "Dojo mód: nincs további szint." in goto_answer
          and any("Dojo mód: nincs további szint." in text for text in texts),
          f"answer={goto_answer!r}, floor={game.floor}, levels={sorted(game.levels)}")
    game.console.buffer = ""
    game.close_console()

    # --------------------------------------------------------------
    # 2. Shopkeeper NPC hover outline -> click opens free shop
    # --------------------------------------------------------------
    game = DojoGame(seed=2030)
    game.start_dojo("harcos")
    keeper = game.level.dojo_shopkeeper
    keeper_placed = (keeper is not None
                     and not hasattr(game.level, "weapon_racks")
                     and not hasattr(game, "dojo_racks"))
    place(game, keeper.x, keeper.y + TILE, cam=(keeper.x / TILE, keeper.y / TILE))
    targets = game.refresh_loot_targets()
    target_kinds = {t.kind for t in targets}
    check("unified controller covers shopkeeper + containers, 0 rack targets",
          keeper_placed
          and isinstance(game.loot_controller, LootInteractionController)
          and all(isinstance(t, LootInteractable) for t in targets)
          and all(isinstance(t, ILootable) for t in targets)
          and target_kinds == {"shopkeeper", "chest", "barrel", "crate", "urn"},
          "targets=" + str({kind: sum(1 for t in targets if t.kind == kind)
                            for kind in sorted(target_kinds)}))
    keeper_target = next(t for t in targets if t.kind == "shopkeeper")
    keeper_rect = keeper_target.screen_rect(game.renderer.camera)
    keeper_rect_ok = keeper_rect is not None
    # No hover far away: no outline pixels.
    hover_at(game, (10, 300))
    far_pixels = outline_pixels(game.canvas, keeper_rect)
    # Hover shopkeeper: thin light-blue outline appears.
    hovered = hover_at(game, keeper_rect.center)
    hover_pixels = outline_pixels(game.canvas, keeper_rect)
    save(game, "dojo_hover_shopkeeper.png")
    shots.append(("dojo_hover_shopkeeper.png",
                  "Thin light-blue hover outline on the Dojo-boltos shopkeeper "
                  "NPC under the cursor; no other highlight."))
    check("thin light-blue hover outline on shopkeeper only under cursor",
          keeper_rect_ok and hovered is not None
          and hovered.kind == "shopkeeper" and far_pixels == 0
          and hover_pixels > 20,
          f"hovered={hovered.kind if hovered else None}, "
          f"far_pixels={far_pixels}, hover_pixels={hover_pixels}")
    # Left click opens the free 0-gold shop; the hover outline disappears.
    game._on_click(keeper_rect.center, 1)
    shop_logs = log_tail(game, 4)
    shop_open = bool(game.dojo_shop_open)
    game.set_dojo_pointer(keeper_rect.center)
    draw(game, 2)
    post_pixels = outline_pixels(game.canvas, keeper_rect)
    # Clean screenshot: move the pointer off the panel, so no cell tooltip.
    game.set_dojo_pointer((-100, -100))
    draw(game, 2)
    save(game, "dojo_shop_opened_by_click.png")
    shots.append(("dojo_shop_opened_by_click.png",
                  "After left click on the shopkeeper NPC: the BG1 free shop "
                  "opens with all 63 wares at 0 arany, identified; clean view "
                  "without a tooltip, hover outline removed behind the modal."))
    check("shopkeeper click opens free shop, modal blocks loot hover",
          shop_open and game.paused and game.modal_active()
          and game.hovered_loot is None and post_pixels == 0
          and len(game.dojo_shop_cells) == 63
          and any("ingyenes" in text and "0 arany" in text
                  for text in shop_logs),
          f"open={shop_open}, paused={game.paused}, "
          f"outline_px={post_pixels}, cells={len(game.dojo_shop_cells)}, "
          f"log={shop_logs[-1] if shop_logs else ''}")
    # Esc closes the shop; the NPC is lootable/hoverable again.
    game._on_key(pygame.K_ESCAPE)
    game.set_dojo_pointer(keeper_rect.center)
    draw(game, 2)
    reset_hover = game.hovered_loot
    check("Esc closes shop and restores shopkeeper hover highlight",
          not game.dojo_shop_open and not game.paused
          and reset_hover is not None and reset_hover.kind == "shopkeeper",
          f"open={game.dojo_shop_open}, "
          f"hover_after_close={reset_hover.kind if reset_hover else None}")
    # Far click auto-approaches through the shared pending interaction.
    game.player.x = keeper.x - 6 * TILE
    game._clear_path()
    game._on_click(keeper_rect.center, 1)
    pending_far = game.pending_interaction
    far_pending_ok = (pending_far is not None
                      and pending_far[0] == "dojo_loot"
                      and getattr(pending_far[1], "kind", "") == "shopkeeper")
    still_closed = not game.dojo_shop_open
    if pending_far is not None:
        game._execute_interaction(*pending_far)
        game._clear_path()
    check("far click on shopkeeper auto-approaches then opens the shop",
          far_pending_ok and still_closed and game.dojo_shop_open,
          f"pending={pending_far[0] if pending_far else None}, "
          f"still_closed_before_arrival={still_closed}, "
          f"opened_after_arrival={game.dojo_shop_open}")
    game.close_dojo_shop()

    # --------------------------------------------------------------
    # 3. Chest hover outline -> click loot (then barrel/crate/urn)
    # --------------------------------------------------------------
    game = DojoGame(seed=2031)
    game.start_dojo("harcos")
    chest = next(c for c in game.level.dojo_containers
                 if c.kind == "chest")
    place(game, chest.x, chest.y - TILE * 0.9,
          cam=(chest.x / TILE, chest.y / TILE))
    chest_target = next(t for t in game.refresh_loot_targets()
                        if t.target is chest)
    chest_rect = chest_target.screen_rect(game.renderer.camera)
    hover_at(game, (10, 300))
    chest_far_pixels = outline_pixels(game.canvas, chest_rect)
    chest_hover = hover_at(game, chest_rect.center)
    chest_pixels = outline_pixels(game.canvas, chest_rect)
    save(game, "dojo_hover_chest.png")
    shots.append(("dojo_hover_chest.png",
                  "Thin light-blue hover outline on the supply chest (Láda) "
                  "under the cursor."))
    check("thin light-blue hover outline on chest only under cursor",
          chest_hover is not None and chest_hover.kind == "chest"
          and chest_far_pixels == 0 and chest_pixels > 20,
          f"hovered={chest_hover.kind if chest_hover else None}, "
          f"far_pixels={chest_far_pixels}, hover_pixels={chest_pixels}")
    chest_key = chest.preset[0]
    chest_label = item_display_name(chest_key, game.player)
    chest_before = game.player.item_count(chest_key)
    game._on_click(chest_rect.center, 1)
    chest_after = game.player.item_count(chest_key)
    chest_logs = log_tail(game, 3)
    game.set_dojo_pointer(chest_rect.center)
    draw(game, 2)
    chest_post_pixels = outline_pixels(game.canvas, chest_rect)
    save(game, "dojo_hover_chest_looted.png")
    shots.append(("dojo_hover_chest_looted.png",
                  f"After left click: Láda opened and empty, one {chest_label} "
                  "looted, hover outline gone, compact Hungarian log entry."))
    check("chest click loots one copy, empties container, outline vanishes",
          chest.opened and not chest.has_item and chest.loot == []
          and chest_after == chest_before + 1 and chest_post_pixels == 0
          and game.hovered_loot is None
          and any(text == f"Láda: {chest_label}." for text in chest_logs),
          f"count {chest_before}->{chest_after}, has_item={chest.has_item}, "
          f"outline_px={chest_post_pixels}, log={chest_logs[-1] if chest_logs else ''}")
    # Guard checks on the barrel before looting it normally.
    barrel = next(c for c in game.level.dojo_containers
                  if c.kind == "barrel")
    place(game, barrel.x, barrel.y - TILE * 0.9,
          cam=(barrel.x / TILE, barrel.y / TILE))
    barrel_target = next(t for t in game.refresh_loot_targets()
                         if t.target is barrel)
    barrel_rect = barrel_target.screen_rect(game.renderer.camera)
    game.open_console()
    game._on_click(barrel_rect.center, 1)
    blocked_console = not barrel.opened
    game.close_console()
    game.show_inventory = True
    game._on_click(barrel_rect.center, 1)
    blocked_inventory = not barrel.opened
    game.show_inventory = False
    game._drag = {"button": 2, "pos": (0, 0), "origin": (0, 0),
                  "distance": 0.0, "pan": False}
    game._on_click(barrel_rect.center, 1)
    blocked_drag = not barrel.opened
    game._drag = None
    game._on_click(barrel_rect.center, 3)
    blocked_right = not barrel.opened
    check("click loot never conflicts with console/inventory/camera/right-click",
          blocked_console and blocked_inventory and blocked_drag and blocked_right,
          f"console={blocked_console}, inventory={blocked_inventory}, "
          f"camera_drag={blocked_drag}, right_click={blocked_right}")
    guard_clear = True
    for container in (barrel, next(c for c in game.level.dojo_containers
                                   if c.kind == "crate"),
                      next(c for c in game.level.dojo_containers
                           if c.kind == "urn")):
        place(game, container.x, container.y - TILE * 0.9,
              cam=(container.x / TILE, container.y / TILE))
        target = next(t for t in game.refresh_loot_targets()
                      if t.target is container)
        rect = target.screen_rect(game.renderer.camera)
        hover = hover_at(game, rect.center)
        if hover is None or hover.kind != container.kind:
            guard_clear = False
            continue
        key_c = container.preset[0]
        before_c = game.player.item_count(key_c)
        game._on_click(rect.center, 1)
        if (not container.opened or container.has_item or container.loot
                or game.player.item_count(key_c) != before_c + 1):
            guard_clear = False
    check("barrel, crate and urn use the same hover/click one-of-one flow",
          guard_clear,
          "barrel/crate/urn hovered, clicked, emptied with exactly +1 copy each")
    # Far click auto-approach via shared pending interaction.
    game.reset_containers()
    place(game, barrel.x, barrel.y - TILE * 0.9,
          cam=(barrel.x / TILE, barrel.y / TILE))
    barrel_target = next(t for t in game.refresh_loot_targets()
                         if t.target is barrel)
    barrel_rect = barrel_target.screen_rect(game.renderer.camera)
    game.player.x = barrel.x - 6 * TILE
    game._clear_path()
    game._on_click(barrel_rect.center, 1)
    pending = game.pending_interaction
    path_set = pending is not None and pending[0] == "dojo_loot"
    still_full = barrel.has_item and not barrel.opened
    if pending is not None:
        game._execute_interaction(*pending)
        game._clear_path()
    check("far left click auto-approaches then loots on arrival",
          path_set and still_full and barrel.opened and not barrel.has_item,
          f"pending={pending[0] if pending else None}, "
          f"looted={barrel.opened and not barrel.has_item}")

    # --------------------------------------------------------------
    # 4. Ground loot uses the same hover/click layer
    # --------------------------------------------------------------
    game = DojoGame(seed=2032)
    game.start_dojo("harcos")
    gx, gy = (5.5 * TILE, 9.0 * TILE)
    item = game.level.drop_item("bread", "consumable", gx, gy)
    place(game, 5.5 * TILE, 9.0 * TILE - 0.7 * TILE, cam=(gx / TILE, gy / TILE))
    ground_target = next(t for t in game.refresh_loot_targets()
                         if t.target is item)
    ground_rect = ground_target.screen_rect(game.renderer.camera)
    ground_hover = hover_at(game, ground_rect.center)
    save(game, "dojo_hover_ground_loot.png")
    shots.append(("dojo_hover_ground_loot.png",
                  "Ground loot (Kenyér) with the same thin light-blue hover "
                  "outline; left click picks it up once."))
    bread_before = game.player.item_count("bread")
    game._on_click(ground_rect.center, 1)
    bread_after = game.player.item_count("bread")
    check("ground loot hover + click pickup",
          ground_hover is not None and ground_hover.kind == "ground"
          and item not in game.level.items
          and bread_after == bread_before + 1
          and any(text == "Felvéve: Kenyér." for text in log_tail(game, 4)),
          f"hover={ground_hover.kind if ground_hover else None}, "
          f"count {bread_before}->{bread_after}, log={log_tail(game, 1)}")

    # --------------------------------------------------------------
    # Report
    # --------------------------------------------------------------
    md = ["# Dojo loot hover + click interaction verification (6. lépés)", ""]
    md.append("- Script: `python helper/verify_dojo_loot_interaction.py` "
              "(headless SDL).")
    md.append("- Shared layer: `game/core/loot_interaction.py` "
              "(`ILootable`, `LootInteractable`, `LootInteractionController`) "
              "with `LOOT_OUTLINE_COLOR = (146, 222, 255)` and 2 px outline.")
    md.append("- Every Dojo interaction uses the same projected hitbox, reach "
              "check, callback and hover outline: the shopkeeper NPC, chests, "
              "barrels, crates, urns and ground loot. No rack targets remain.")
    md.append("- Real exe FPS (1920x1080, `SBD_Dojo.exe --benchmark`): 59.96 FPS capped "
              "closed shop, 59.97 FPS shop open, 59.99 FPS moving hover; active mean "
              "12.73 / 12.54 / 12.95 ms. The fixed helper (`helper/benchmark_fps.py`, "
              "real 1920x1080 window) measures 59.95 / 59.94 / 60.00 FPS script; sources: "
              "`audit_reports/fps_benchmark/exe_1920x1080_dojo*.json` and "
              "`real_1920x1080_dojo_shop*.json`. The earlier helper 59.72 FPS result was "
              "not a real window measurement; the real exe measured 39-43 FPS before the "
              "presentation optimization (see `DOJO_ISOLATION_VERIFICATION.md` and "
              "`SCREENSHOT_INDEX.md`).")
    md.append("")
    md.append("| Check | Result | Observed |")
    md.append("|---|---|---|")
    for label, passed, observed in rows:
        md.append(f"| {label} | {'PASS' if passed else 'FAIL'} | {observed} |")
    md.append("")
    md.append("## Log check excerpt (last entries of the shop/chest runs)")
    md.append("")
    md.append("```")
    for line in shop_logs[-2:]:
        md.append(line)
    for line in chest_logs[-2:]:
        md.append(line)
    md.append("```")
    md.append("")
    md.append("## Screenshots")
    md.append("")
    md.append("| Screenshot | What it shows |")
    md.append("|---|---|")
    for name, description in shots:
        md.append(f"| `{name}` | {description} |")
    md.append("")
    md.append(f"Overall result: **{'PASS' if ok else 'FAIL'}**")
    md.append("")
    (OUT / "DOJO_LOOT_HOVER_VERIFICATION.md").write_text(
        "\n".join(md), encoding="utf-8")
    for label, passed, observed in rows:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}: {observed}")
    print(f"Overall: {'PASS' if ok else 'FAIL'}")
    pygame.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
