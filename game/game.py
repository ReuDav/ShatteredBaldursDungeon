"""Shattered Baldurs' Dungeon - orchestration and native input loop."""

from __future__ import annotations

import gc
from concurrent.futures import ThreadPoolExecutor
import math
import os
import random
import time

import pygame

from game import hang_log
from game.audio import AudioManager, track_paths
from game.config import (
    FPS, GAME_TITLE, HUD_H, LOGICAL_H, LOGICAL_W, TILE, VIEW_H, VIEW_W, WINDOW_H, WINDOW_W,
)
from game.core.combat_engine import STONE_BREAK_SFX_NAMES, CombatEngine
from game.core.combat_log import CombatLog
from game.core.dev_console import DevConsole
from game.core.dew import (
    BLESSED_ANKH_FX_LIFE, BLESSED_ANKH_INVULNERABLE_SECONDS,
    BLESSED_ANKH_REVIVE_MAX_FRACTION, BLESSED_ANKH_REVIVE_MIN_FRACTION,
    DEWDROP_DROP_CHANCE, DEW_FULL_HP_MESSAGE, DEW_VIAL_MAX,
    STANDARD_ANKH_SAFE_TILES,
    clamp_dew, dew_vial_stage, dewdrop_drink_heal, drop_chance_hit,
    min_distance_to_hostiles_tiles, dewdrop_variant_for_roll,
)
from game.core.dice_and_rules import Dice
from game.core.dungeon_generator import DungeonGenerator
from game.core import alchemy, amulet, bolts, class_talents, crown_powers, gore, demon_spawner, jewels, plants, skull_key, stairwell, talents, wands, wealth
from game.data.plants import GRASS_SEED_CHANCE, is_seed, random_seed
from game.data.wands import WANDS, is_wand, recharge_time
from game.data.classes import SUBCLASSES, base_class_key, subclass_choices
from game.data.talents import TALENTS
from game.core.gladiator import COMBO_DEFS, combo_ready, perform_combo
from game.data import crown
from game.core.keybinds import CTRL_KEYS, LAYOUT as KEYS_LAYOUT, Keybinds
from game.core.pathfinding import find_path
from game.core.player import Player
from game.core.save_txt import (SaveError, list_slots, load_game_file, save_block_reason,
                                save_game, take_save_notices)
from game.core.status import make_effect
from game.core.world import CHASM, DOOR, FLOOR, Backpack
from game.ui.floor_transition import FloorTransition
from game.core.almanac import CHECK_SECONDS, COMPLETE, TITLES, Almanac
from game.data.classes import DEFAULT_CLASS, hero_class
from game.data.items import (
    ARMORS, CONSUMABLES, MAX_UPGRADE, POTION_KEYS, PROFICIENCY_NAMES,
    PROFICIENCY_RANKS, SCROLL_KEYS, proficiency_rank,
    SHIELDS, WEAPONS, curse_level, is_cursed, is_helm, is_throwable_potion,
    is_potion, is_thrown_weapon,
    dice_range, gear_curse_visible, gear_row_blue, visible_key, with_curse,
    item_base_name, item_buy_price, item_category, item_display_name,
    item_is_equipment, item_name, item_sell_price, split_upgrade, upgrade_limit, upgraded_key,
    weapon_is_two_handed,
)
from game.data import weights
from game.data.jewelry import FIELDS, is_jewel, is_ring
from game.data.zones import boss_for, zone_for
from game.paths import load_settings, save_settings
from game.render3d.hero_death import HeroDeath
from game.render3d.camera import FOLLOW_DISTANCE, LOOKAHEAD_MAX, MIN_DISTANCE, WALL_HEIGHT
from game.render3d.gpu_painter import GpuPainter
from game.render3d.renderer3d import Renderer3D
from game.ui.hud import HUD, boss_bar_engaged
from game.ui.inventory_panel import (GROUND_AREA, RESERVED_SLOTS, SLOT_DISPLAY_NAMES,
                                     equipment_slot_kind, equipped_key_for_slot, fits_slot,
                                     quick_weapons, quiver, slot_allows_item)
from game.ui.item_examiner import ItemExaminer, examine_kind
from game.ui.main_menu import MainMenu, MainMenuExitMode
from game.ui.minimap import Minimap
from game.ui.new_floor_viewer import NewFloorViewer
from game.ui.sign_popup import SignPopup


BOSS_INTROS = {
    "goo": "Goo: vízből regenerálódik. Kerüld a robbanó csapást!",
    "tengu": "Tengu a börtön végében vár. A mérgező csapdák között mindig van egy szabad út.",
    "dm300": "DM-300: ébreszd fel kék kristállyal. Törd a kristályokat, kerüld a gázt (4 HP/1,5 mp).",
    "dwarf_king": "Törp Király: ghoulokat idéz. Semmisítsd meg a tetemeket (Ctrl).",
    "yog_dzewa": "Yog-Dzewa: a lézer elől oszlop véd. Három ököl őrzi - csald őket távol a szemtől!",
}

GC_FROZEN = False


def _freeze_gc_once() -> None:
    """Move the loaded startup heap to the permanent GC generation, once."""
    global GC_FROZEN
    if GC_FROZEN:
        return
    GC_FROZEN = True
    gc.collect()
    gc.freeze()


class FramePacer:
    """Fixed-FPS pacer with sleep plus a short spin for stable frame times."""

    def __init__(self, fps: float = FPS) -> None:
        self.period = 1.0 / max(1.0, float(fps))
        now = time.perf_counter()
        self.deadline = now
        self.last = now - self.period

    def wait(self) -> float:
        """Wait for the next frame slot; return elapsed milliseconds."""
        now = time.perf_counter()
        if self.deadline > now:
            remaining = self.deadline - now
            if remaining > 0.002:
                time.sleep(remaining - 0.002)
            while time.perf_counter() < self.deadline:
                pass
        now = time.perf_counter()
        elapsed_ms = max(0.0, (now - self.last) * 1000.0)
        self.last = now
        self.deadline += self.period
        if self.deadline < now:
            self.deadline = now
        return elapsed_ms


#: The run is over: only the end screen's buttons listen.
RINGS = ("ring_1", "ring_2")
ENDED = ("dead", "victory", "escaped", "crowned")


class Game:
    def __init__(self, seed: int | None = None, fullscreen: bool = False,
                 simulated_datetime: str | None = None,
                 allow_weather_simulation: bool = False) -> None:
        # The software renderer allocates many short-lived tuples per frame.
        # With the default (700, 10, 10) thresholds the cyclic GC ran several
        # times per frame and added 50-100 ms pauses.  Raise the thresholds so
        # gen0 runs only after 100 000 container allocations, gen1/gen2 rarely.
        gc.set_threshold(100_000, 30, 30)
        pygame.init()
        self._present_pool = None
        self._scaling, self._spare_canvas = None, None
        self._crushed_told = -9.0
        # The run does not exist yet, but property setters used while the
        # settings load (camera_mode in "free") already look at the hero.
        self.player = None
        self.level = None
        self.engine = None
        self._free_anchor: tuple[float, float] | None = None
        pygame.display.set_caption(GAME_TITLE)
        self.fullscreen = False
        self._windowed_size = (WINDOW_W, WINDOW_H)
        headless = os.environ.get("SDL_VIDEODRIVER", "").lower() == "dummy"
        if fullscreen and not headless:
            try:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                self.fullscreen = True
            except pygame.error:
                self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H),
                                                      pygame.RESIZABLE)
        else:
            self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H),
                                                  pygame.RESIZABLE)
        self.canvas = pygame.Surface((LOGICAL_W, LOGICAL_H))
        self.ui_layer: pygame.Surface | None = None
        self.ui_layer_mode = False
        self.ui_offset = (0, 0)
        self.ui_scale = (1.0, 1.0)
        self.canvas_size = (LOGICAL_W, LOGICAL_H)
        self.view_w = VIEW_W
        self.view_h = VIEW_H
        self._cursor_kind = "arrow"
        self.clock = pygame.time.Clock()

        self.renderer = Renderer3D()
        self.minimap = Minimap()
        self.hud = HUD()
        self.sign_popup = SignPopup()
        self.examiner = ItemExaminer()
        self.menu = MainMenu()
        # Main menu controller exit policy: Kilépés leaves at once, without
        # any save prompt, save-slot write or settings flush.
        self.main_menu_exit_mode = MainMenuExitMode.QUIT_WITHOUT_SAVE
        self.allowSaveOnExit = False
        self._exited_from_main_menu = False
        self.log = CombatLog()

        self._settings = load_settings()
        self.attack_mode = self._settings.get("attack_mode", "thac0")
        self.last_seed = self._settings.get("seed")
        self.keybinds = Keybinds.from_settings(self._settings)
        # Saved minimap width/height/zoom/pan/follow; clamped to the viewport.
        self.minimap.apply_settings(self._settings.get("minimap"),
                                    VIEW_W, VIEW_H)
        try:
            music_volume = max(0.0, min(1.0, float(
                self._settings.get("music_volume", 0.55))))
        except (TypeError, ValueError):
            music_volume = 0.55
        self.audio = AudioManager(music_volume)
        if self._settings.get("music_muted"):
            self.audio.toggle_mute()
        try:
            sfx_volume = max(0.0, min(1.0, float(
                self._settings.get("sfx_volume", 0.80))))
        except (TypeError, ValueError):
            sfx_volume = 0.80
        self.audio.set_sfx_volume(sfx_volume)
        if self._settings.get("sfx_muted"):
            self.audio.toggle_sfx_mute()
        try:
            self.mouse_move = max(0, min(2, int(self._settings.get("mouse_move", 2))))
        except (TypeError, ValueError):
            self.mouse_move = 2
        # Camera mode, tilt and mouse sensitivity are part of the settings and
        # are shared by the main-menu screen and the in-game menu.
        mode = str(self._settings.get("camera_mode", "follow"))
        camera = self.renderer.camera
        camera.behind = True            # the running game stays with the hero
        self.camera_mode = mode if mode in ("follow", "first", "free") else "follow"
        try:
            pitch = float(self._settings.get("camera_pitch", 35.0))
        except (TypeError, ValueError):
            pitch = 35.0
        self.renderer.camera.set_pitch(pitch)
        try:
            # Zoom of the old view from above means nothing behind his back.
            known = "camera_tilt" in self._settings
            camera_distance = float(self._settings.get("camera_distance", FOLLOW_DISTANCE)) \
                if known else FOLLOW_DISTANCE
            camera.tip(float(self._settings.get("camera_tilt", camera.tilt)) - camera.tilt
                       if camera.view == "behind" else 0.0)
        except (TypeError, ValueError):
            camera_distance = FOLLOW_DISTANCE
        self.renderer.camera.zoom_to(camera_distance, immediate=True)
        try:
            self.mouse_sensitivity = max(0.4, min(2.5, float(
                self._settings.get("mouse_sensitivity", 1.0))))
        except (TypeError, ValueError):
            self.mouse_sensitivity = 1.0
        # Main-menu weather settings: auto (local date/hour) or off, plus the
        # 0-100% precipitation intensity slider.  Audit clock overrides are
        # accepted only with the explicit CLI/audit flag, never from settings.
        self.weather_auto = bool(self._settings.get("weather_auto", True))
        try:
            self.weather_precipitation = max(0, min(100, int(
                self._settings.get("weather_precipitation", 70))))
        except (TypeError, ValueError):
            self.weather_precipitation = 70
        self.allow_weather_simulation = bool(allow_weather_simulation
                                             and simulated_datetime is not None)
        self.simulated_datetime = (simulated_datetime
                                   if self.allow_weather_simulation else None)
        self.mainmenu_weather_state = self.menu.weather_state

        self.cli_seed = seed
        try:
            saved_seed = int(self.last_seed or 0)
        except (TypeError, ValueError):   # a damaged settings file must not stop the game
            saved_seed = 0
        self.seed = seed if seed is not None else (
            saved_seed or random.randint(1000, 999999))
        self.fps = float(FPS)
        # Rolling 120-frame timings for Floor 15 / performance diagnostics.
        self._frame_samples = [0.0] * 120
        self._frame_cursor = 0
        self._frame_sample_count = 0
        self._frame_budget_warnings = 0
        self.running = False
        self.elapsed = 0.0
        self.mouse_pos = (0.0, 0.0)
        self.scale = 1.0
        self.offset = (0.0, 0.0)
        self.hover_target = None
        self.queued_orders: list[tuple] = []
        self._stairs_note_cooldown = 0.0
        self._transition_cooldown = 0.0
        self.toast_text = ""
        self.toast_timer = 0.0
        # Exit cutscene state (DM-300 darkness descent toward Dwarf City).
        self.cutscene: dict | None = None
        # Tengu's bomb: zoom before the scene, and the last seen floor map.
        self._scene_zoom: float | None = None
        self._layout_seen: dict[int, int] = {}
        # The region cover shown while the hero changes floors.
        self.transition: FloorTransition | None = None
        # Only a running game shows it; scripted steps change floors at once.
        self.show_covers = False
        self._fade_surface = None
        self._present_surface = None
        self._ui_scaled = None
        self._menu_overlay = None

        # Visited floors stay alive for the session and are serialized into the
        # save, so stairs never respawn monsters or loot.
        self.levels: dict[int, object] = {}
        self.floor_states: dict[int, dict] = {}
        #: Detours planned because something stood in the way, and the last one.
        self._replans, self._replanned_at = 0, -9.0
        self.floor = 1
        self.mode = "menu"          # menu | playing
        self.state = "menu"         # playing | dead | victory | escaped | ending | crowned | menu
        self.ending = None          # the closing scenes (game.ui.ending)
        self.death_show: HeroDeath | None = None
        self._death_zoom = 0.0
        self._music_timer = 0.0
        self._music_mood = ""
        self.paused = False
        self.show_inventory = False
        self.show_help = False
        self.show_menu = False
        self.shop_open = False
        # Set when the player leaves the counter: the shop must not pop open
        # again in the same spot, otherwise ESC would trap the hero in a loop.
        self.shop_dismissed = False
        # Typed "godmode" cheat: invulnerable, endless stamina, 999 damage.
        self.godmode = False
        # Command tab: no cooldowns, and a click on the minimap teleports.
        self.no_ability_cooldown = False
        self.teleport_mode = False
        self._console_opening = False
        # NewFloorViewer: interactive all-floor inspector (see --new-floor-viewer).
        self.floor_viewer = False
        self.viewer: NewFloorViewer | None = None
        self._god_buffer = ""
        self.debug = False
        self.popup: dict | None = None
        self._popup_handler = None
        self.final_boss_defeated = False
        self.quit_confirm = False
        self.upgrade_menu = False
        self.curse_menu = False
        self.proficiency_menu = False
        self._proficiency_previous_pause = False
        self.almanac = Almanac()
        self.almanac_page = "weapons"
        self.almanac_open = False
        self.almanac_scroll = 0
        self._almanac_timer = 0.0
        self._almanac_news: list[str] = []
        self._search_ready = 0.0
        self.talent_menu = False
        self._reset_alchemy()
        self.talent_selected: str | None = None
        # Right-click details: (talent key, where it was clicked).
        self.talent_tip: tuple[str, tuple[int, int]] | None = None
        self._talent_previous_pause = False
        self.identify_menu = False
        self.throw_menu = False
        self.throw_aim: str | None = None
        self._identify_previous_pause = False
        self._throw_previous_pause = False
        self._cursed_announced: set[str] = set()
        self.save_slot_menu: dict | None = None
        self._save_previous_pause = False
        self._drag: dict | None = None
        # Inventory pointer: drag-to-equip, slot-to-grid unequip or model spin.
        self._inv_ptr: dict | None = None
        self._mid_click_time = 0.0
        self._camera_last_hero = [0.0, 0.0]
        # 1-6 hold-to-swap: index -> (press_time, already_opened).
        self._quick_hold: dict[int, tuple[float, bool]] = {}
        # Gladiator combo key presses that must not fall through to the bar.
        self._combo_key_used: set[int] = set()
        self.quick_swap_slot: int | None = None
        self._quick_swap_previous_pause = False
        self.super_slot_selected: int | None = None

        self.path: list[tuple[float, float]] = []
        self.path_target: tuple[float, float] | None = None
        self.pending_interaction: tuple[str, object] | None = None
        self.move_marker: tuple[float, float] | None = None
        # Seconds of "manual camera" grace after a drag/edge pan, so the
        # follow camera only reclaims the hero once the player lets go.
        self._camera_manual = 0.0
        self._hunger_state = "satiated"
        # Focus loss (alt-tab, screenshots, clicking the title bar) must never
        # leave a key or a drag stuck down.
        self._window_focused = True
        # In-game key remapping overlay.
        self.show_keys = False
        self._capture_action: str | None = None
        self._capture_release_key: int | None = None
        #: A held Ctrl key; letting go of it opens or closes the door.
        self._ctrl_tap: int | None = None
        self.keybind_feedback: dict | None = None
        # Developer command tab, opened with the 0 key.
        self.show_console = False
        self.console = DevConsole()
        self._console_previous_pause = False
        if (self._settings.get("fullscreen") and not self.fullscreen
                and not headless):
            self._set_fullscreen(True)
        self._configure_viewport()
        try:
            pygame.mouse.set_visible(False)
        except pygame.error:  # pragma: no cover - headless driver
            pass
        self.audio.play_menu()

    # ------------------------------------------------------------------
    # Display: fullscreen, aspect-aware viewport and UI layer
    # ------------------------------------------------------------------
    def _set_fullscreen(self, value: bool) -> None:
        value = bool(value)
        if value == self.fullscreen:
            return
        self._finish_scaling()
        if value:
            try:
                w, h = self.screen.get_size()
                if not self.fullscreen:
                    self._windowed_size = (max(WINDOW_W, w), max(WINDOW_H, h))
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except pygame.error:
                self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H),
                                                      pygame.FULLSCREEN)
            self.fullscreen = True
        else:
            self.screen = pygame.display.set_mode(self._windowed_size,
                                                  pygame.RESIZABLE)
            self.fullscreen = False
        self._configure_viewport()
        if hasattr(self, "audio"):
            self.audio.play_sfx("ui_click", 0.5)

    def _toggle_fullscreen(self) -> None:
        self._set_fullscreen(not self.fullscreen)
        self.persist_settings()

    def _configure_viewport(self) -> None:
        """Fit the world to the window aspect without black letterbox bars.

        The camera frustum and UI anchors follow the new size: wide screens
        get extra world width with a centred 1280-wide HUD on a full-width
        stone bar, tall screens get extra world height with the HUD stretched
        to the full screen height.  The main menu draws on the full canvas at
        every aspect ratio, so no side column is ever left behind.
        Exact 16:9 keeps the original 1280x720 fast path untouched.
        """
        ww, wh = self.screen.get_size()
        ww, wh = max(1, ww), max(1, wh)
        aspect = ww / wh
        base = LOGICAL_W / LOGICAL_H
        if abs(aspect - base) <= 0.012:
            self.ui_layer_mode = False
            self.ui_offset = (0, 0)
            self.ui_scale = (1.0, 1.0)
            canvas_w, canvas_h = LOGICAL_W, LOGICAL_H
            self.view_w, self.view_h = VIEW_W, VIEW_H
        elif aspect > base:
            self.ui_layer_mode = True
            self.view_w = max(LOGICAL_W, int(round(LOGICAL_H * aspect)))
            self.view_h = VIEW_H
            canvas_w, canvas_h = self.view_w, LOGICAL_H
            self.ui_offset = ((self.view_w - LOGICAL_W) // 2, 0)
            self.ui_scale = (1.0, 1.0)
        else:
            self.ui_layer_mode = True
            canvas_w = LOGICAL_W
            canvas_h = max(LOGICAL_H, int(round(LOGICAL_W / aspect)))
            self.view_w = LOGICAL_W
            self.view_h = max(VIEW_H, canvas_h - HUD_H)
            self.ui_offset = (0, 0)
            self.ui_scale = (1.0, LOGICAL_H / float(canvas_h))
        self.view_w = max(320, int(self.view_w))
        self.view_h = max(200, int(self.view_h))
        if self.canvas_size != (canvas_w, canvas_h):
            self.canvas = pygame.Surface((canvas_w, canvas_h))
            self.canvas_size = (canvas_w, canvas_h)
        if self.ui_layer_mode:
            if self.ui_layer is None or self.ui_layer.get_size() != (LOGICAL_W, LOGICAL_H):
                self.ui_layer = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        self.renderer.camera.set_viewport(self.view_w, self.view_h)
        self.hud.shop_panel = pygame.Rect(196, 40, 888, 650)
        if hasattr(self, "minimap"):
            self.minimap.clamp_to_viewport(VIEW_W, VIEW_H)
        if hasattr(self, "renderer"):
            # Resize/DPI: re-apply the camera projection and drop stale caches
            # so the 3D torches and their lights land on the new viewport.
            self.renderer.camera.set_viewport(self.view_w, self.view_h)
            self.renderer._static_proj_key = None
            self.renderer._bg_cache = None
            self.renderer._scene_cache = None

    def _handle_window_resize(self, width: int, height: int) -> None:
        """One resize path for VIDEORESIZE and DPI/size-changed events."""
        if self.fullscreen:
            self._configure_viewport()
            return
        width = max(640, int(width or 0))
        height = max(400, int(height or 0))
        if self.screen.get_size() != (width, height):
            self._finish_scaling()
            self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        self._configure_viewport()

    def _ui_mouse(self, canvas_pos):
        """Canvas point -> 1280x720 UI coordinate."""
        cx, cy = canvas_pos
        if self.ui_layer_mode:
            if self.ui_scale[1] != 1.0:
                return cx, cy * self.ui_scale[1]
            return cx - self.ui_offset[0], cy - self.ui_offset[1]
        return cx, cy

    def _canvas_from_ui(self, ui_pos):
        """1280x720 UI coordinate -> canvas point."""
        ux, uy = ui_pos
        if self.ui_layer_mode:
            if self.ui_scale[1] != 1.0:
                return ux, uy / self.ui_scale[1]
            return ux + self.ui_offset[0], uy + self.ui_offset[1]
        return ux, uy

    def _mouse_canvas(self):
        mx, my = pygame.mouse.get_pos()
        ww, wh = self.screen.get_size()
        cw, ch = self.canvas_size
        return (mx * cw / max(1, ww), my * ch / max(1, wh))

    def _sfx(self, name: str, volume: float = 1.0) -> None:
        # UI / game-level sounds never play the DM-300 stone-break SFX.
        if str(name) in STONE_BREAK_SFX_NAMES:
            return
        audio = getattr(self, "audio", None)
        if audio is not None:
            audio.play_sfx(name, volume)

    # ------------------------------------------------------------------
    # New game / floors
    # ------------------------------------------------------------------
    def start_new_game(self, hero_class_key: str | None = None,
                       seed: int | None = None) -> None:
        if seed is None:
            if self.cli_seed is not None:
                seed = int(self.cli_seed)
                self.cli_seed = None
            else:
                seed = random.randint(1000, 999999)
        self.seed = seed
        self.mode = "playing"
        self.state = "playing"
        self.ending = None
        self.levels = {}
        self.floor_states = {}
        self.floor_effects = {}
        self.generator = DungeonGenerator(self.seed)
        self.log.clear()
        self.player = Player(0, 0, hero_class_key or DEFAULT_CLASS)
        self.player.init_run_appearances(self.seed)
        self._cursed_announced.clear()
        self.examiner.close()
        self.sign_popup.reset_run()
        chosen = hero_class(self.player.hero_class)
        self.player.name = "A Mélység Vándora"
        self.player.class_title = chosen.title
        self.elapsed = 0.0
        self.final_boss_defeated = False
        self.paused = False
        self.show_inventory = False
        self.show_help = False
        self.show_menu = False
        self.shop_open = False
        self.shop_dismissed = False
        self.godmode = False
        self.no_ability_cooldown = self.teleport_mode = False
        self.floor_viewer = False
        self.viewer = None
        self._god_buffer = ""
        self.debug = False
        self.queued_orders = []
        self.hover_target = None
        self.toast_timer = 0.0
        self.identify_menu = False
        self.proficiency_menu = False
        self.almanac_open = False
        self.almanac_scroll = 0
        self._almanac_timer = 0.0
        self._almanac_news = []
        self._search_ready = 0.0
        self.talent_menu = False
        self._reset_alchemy()
        self.throw_menu = False
        self.throw_aim = None
        self._clear_path()
        self.popup = None
        self.quit_confirm = False
        self.save_slot_menu = None
        self.load_floor(1, intro=True)
        self._start_transition("start", True)
        self.audio.stop_menu()
        self.log.add(f"Kaszt: {chosen.name} — {chosen.title}.", "system")
        self.notify(f"Új játék: {chosen.name}")

    def new_game(self, seed: int | None = None) -> None:
        self.cli_seed = seed
        self.start_new_game(None, seed)

    @property
    def viewer_active(self) -> bool:
        """True while the interactive NewFloorViewer owns the simulation."""
        return self.floor_viewer and self.viewer is not None

    def start_floor_viewer(self, depth: int | None = None,
                           seed: int | None = None) -> None:
        """Start the interactive NewFloorViewer on any floor (1..26)."""
        if self.player is None or self.level is None:
            self.start_new_game("harcos", seed=seed if seed is not None else self.seed)
        if self.viewer is None:
            self.viewer = NewFloorViewer(self)
        self.viewer.activate(depth if depth is not None else self.floor)

    def mark_shop_wares_known(self) -> None:
        """Every weapon and armour on the merchant's pedestals is identified.

        Called whenever a floor is entered, the shop opens and a save is
        restored, so both plain (+0) and upgraded (+1/+2/+3) wares always show
        their true name, enchantment and upgrade level.
        """
        player = getattr(self, "player", None)
        level = getattr(self, "level", None)
        shop = getattr(level, "shop", None) if level is not None else None
        if player is None or not shop:
            return
        for entry in shop.get("stock", ()):
            # A player's second-hand ware keeps the hero's own knowledge
            # state; only freshly generated shop wares are identified.
            if entry.get("sold_by_player"):
                continue
            player.mark_gear_known(entry.get("key", ""))
            if self.shop_open:
                # Every bottle and scroll on the counter carries a label.
                player.reveal_item_metadata(entry.get("key", ""))

    def _floor_known(self, floor: int) -> bool:
        return floor in self.levels or bool(self.floor_states.get(floor))

    def _start_transition(self, mode: str, first: bool = False) -> None:
        """Lay the region cover over the floor that has just been loaded.

        ``first``: the hero has never been here.  The first floor of a region
        then also tells its story, as in SPD.
        """
        if not self.show_covers or self.level is None or self.viewer_active \
                or self.floor_viewer:
            return
        zone = self.level.zone
        opening = first and self.floor == zone.start_floor \
            and mode in ("start", "descend", "fall")
        pace = ("region" if opening else
                "normal" if first or mode in ("fall", "load") else "fast")
        self.transition = FloorTransition(
            mode, zone.key, zone.name, self.floor,
            before=self.canvas.copy(), pace=pace, story=opening)
        self._drag = None

    def load_floor(self, floor: int, intro: bool = True) -> None:
        from dataclasses import replace as _copy_effect
        previous = self.level
        origin_floor = getattr(self, "floor", None)
        effect_store = getattr(self, "floor_effects", None)
        if effect_store is None:
            effect_store = self.floor_effects = {}
        if previous is not None and self.player is not None \
                and self.levels.get(origin_floor) is previous:
            # Leaving a floor pauses its buffs/debuffs: each depth keeps its
            # own countdowns and resumes them only when the hero returns.
            effect_store[origin_floor] = {
                key: _copy_effect(effect)
                for key, effect in self.player.statuses.effects.items()}
        if previous is not None and self.player is not None \
                and self.player in previous.entities:
            # Detach the hero from the old floor so it never leaks into the
            # entity lists, lights, zones or hover indicators of another level.
            previous.entities.remove(self.player)
        # Only this hero's own skeletons take the stairs: in a new or loaded
        # game the engine still belongs to the hero of the game before.
        engine = getattr(self, "engine", None)
        party = class_talents.leave_floor(engine) \
            if engine is not None and engine.player is self.player else []
        # A floor transition ends any running cutscene; the descent ticker
        # re-attaches its own dict for the fade-in phase.
        self.cutscene = None
        self.floor = max(1, min(amulet.HALL, floor))
        level = self.levels.get(self.floor)
        if level is None:
            level = self.generator.generate(self.floor)
            state = self.floor_states.get(self.floor)
            if state:
                level.apply_state(state)
            self.levels[self.floor] = level
        self.level = level
        skull_key.leave_behind(level, self.player, origin_floor)
        # Strict zero-trap/zero-loot rule on every boss floor, also for
        # levels restored from a save or a persistent floor state.
        self.level.sanitize_boss_floor()
        crown_powers.leave_for_old_heroes(self.level, self.player)
        self.level.cutscene_full_visibility = False
        if self.floor == 15 and not self.level.exit_locked \
                and not getattr(self.level, "descent_darkness", None):
            self.level._build_descent_darkness()
        self.examiner.close()
        # Shop wares are known from the start (they are exempt from the violet
        # unidentified state and show their real upgrade level).
        self.mark_shop_wares_known()
        # The region track loops forever; a new floor of the same region keeps
        # playing, a new region cross-fades to its own track.
        self._update_music(force=True)
        # Prepare the next region's track while this floor is still played,
        # so the boundary cross-fade does not have to wait for the decode.
        next_zone = zone_for(min(26, self.floor + 1))
        if next_zone.key != self.level.zone.key:
            self.audio.preload_zone(next_zone.key)
        self.player.x, self.player.y = self.level.start
        self.player.z = 0.0
        self._last_player_pos = (self.player.x, self.player.y)
        self.player.pending = None
        self.player.statuses.clear_all()
        stashed = effect_store.pop(self.floor, None)
        if stashed:
            self.player.statuses.effects = {
                key: _copy_effect(effect) for key, effect in stashed.items()}
        self.player.moving = False
        self.player.sprinting = False
        if self.player not in self.level.entities:
            self.level.entities.append(self.player)
        self.engine = CombatEngine(self.level, self.player, self.log,
                                   seed=self.seed * 100 + self.floor)
        self.engine.audio = self.audio
        self.engine.rules["attack_mode"] = self.attack_mode
        self._apply_no_cooldown()
        demon_spawner.thin_guards(self.level, self.player)
        class_talents.arrive(self.engine, party)
        from game.core import boss_diag
        self.last_floor_diag = boss_diag.run_floor_diagnostics(
            self.level, self.engine, getattr(self, "chasm_landing_info", None))
        self.queued_orders = []
        self.paused = False
        self.player.attack_cooldown = 0.2
        self.sign_popup.reset()
        from game.render3d.decor_placement import plan_regional_signs
        plan_regional_signs(self.level)
        self.renderer.reset_level()
        self.renderer.static_light_anchor = None
        self.renderer.camera.invalidate_context()
        self.renderer.camera.set_lookahead(0.0, 0.0)
        self.renderer.focus(self.player)
        self.renderer.camera.update_context(
            self.level, self.player.x / TILE, self.player.y / TILE)
        self.renderer.camera.snap_profile()
        self._snap_behind()
        self._free_anchor = None
        self._camera_last_hero[0] = self.player.x
        self._camera_last_hero[1] = self.player.y
        self._mid_click_time = 0.0
        self.level.update_fov(self.player.x, self.player.y, force=True)
        # Pre-warm static geometry, tile proxies and boss VFX resources so
        # the first crystal sight / toxic cast on floor 15 never stalls.
        try:
            self.renderer.prewarm_level(self.level, self.player)
            gc.collect(1)       # the new floor's objects leave the young pool now
        except Exception:
            pass
        self._clear_path()
        self.hover_target = None
        self._drag = None
        self.pending_interaction = None
        self.popup = None
        self.identify_menu = False
        self.throw_menu = False
        self.throw_aim = None
        self.shop_open = False
        self.shop_dismissed = False
        amulet.arrive(self.engine)
        if intro:
            self.log.add(f"--- {self.floor}. szint: {self.level.zone.name} ---", "system")
            if self.floor == amulet.HALL and self.player.item_count(amulet.KEY) <= 0:
                self.log.add("A híd túlsó végén valami zölden ragyog.", "system")
            boss_key = boss_for(self.floor)
            if boss_key:
                self.log.add(BOSS_INTROS[boss_key], "boss")
                self.log.add("Lejárat zárva - főellenség él.", "system")
        entry_heal = 0
        if self.player.hp < self.player.max_hp * 0.25:
            entry_heal = self.player.heal(max(1, self.player.max_hp // 10))
            if entry_heal:
                self.log.add(f"Pihenő: +{entry_heal} HP.", "system")
        if self.viewer_active:
            self.viewer.enforce()
        # Once per process, move the loaded heap to the permanent generation:
        # later full collections no longer scan it.
        _freeze_gc_once()

    # ------------------------------------------------------------------
    def run(self, max_frames: int | None = None) -> None:
        self.running = True
        self.show_covers = True
        pacer = FramePacer(FPS)
        self.go_live()
        try:
            self._frames(pacer, max_frames)
        except Exception:
            # The start menu comes back after an error: leave no sound, thread
            # or graphics card behind that could hold up the window.
            try:
                self._release_live_resources()
            except Exception:
                pass
            raise
        self._teardown_after_run()

    def _frames(self, pacer, max_frames: int | None) -> None:
        frames = 0
        while self.running:
            dt_ms = pacer.wait()
            hang_log.beat()
            frame_started = time.perf_counter()
            dt = min(1.0 / 20.0, dt_ms / 1000.0)
            self.fps = (min(float(FPS), 1000.0 / dt_ms)
                        if dt_ms > 0.001 else float(FPS))
            self.mouse_pos = self._mouse_logical()
            self.handle_events()
            if not self.running:
                # Main-menu Kilépés (or any quit action) stops at once: do
                # not run another update, draw or save/settings pass.
                break
            self.update(dt)
            self.draw()
            self.show_frame()
            frame_ms = (time.perf_counter() - frame_started) * 1000.0
            self.renderer.load.note(frame_ms)
            self._frame_samples[self._frame_cursor] = frame_ms
            self._frame_cursor = (self._frame_cursor + 1) % len(self._frame_samples)
            self._frame_sample_count += 1
            if frame_ms > 25.0 and self.floor == 15:
                self._frame_budget_warnings += 1
            frames += 1
            if max_frames is not None and frames >= max_frames:
                break

    def go_live(self) -> None:
        """Savings that only a running game needs (tools and tests draw plainly)."""
        self.hud.keep_bar = True
        if self.renderer.gpu is None:
            self.renderer.gpu = GpuPainter.create()

    def _teardown_after_run(self) -> None:
        """Stop pooled audio/render resources; skip disk flush on menu exit."""
        self._release_live_resources()
        if getattr(self, "_exited_from_main_menu", False):
            self._shutdown_main_menu_resources()
            return
        self.persist_settings()

    def _release_live_resources(self) -> None:
        self.running = False
        self._finish_scaling()
        if self.renderer.gpu is not None:
            self.renderer.gpu.close()
            self.renderer.gpu = None
        self.audio.shutdown()
        if self._present_pool is not None:
            self._present_pool.shutdown()
            self._present_pool = None

    def _shutdown_main_menu_resources(self) -> None:
        """Release pooled render surfaces on the save-free menu exit path."""
        self._present_surface = None
        self._ui_scaled = None
        self._menu_overlay = None
        self._fade_surface = None
        try:
            from game.render3d.asset_registry import clear_cache
            clear_cache()
        except Exception:
            pass

    def performance_info(self) -> dict:
        """Rolling frame-time/FPS telemetry used by Floor 15 diagnostics."""
        count = min(self._frame_sample_count, len(self._frame_samples))
        if count <= 0:
            return {"samples": 0, "avg_ms": 0.0, "max_ms": 0.0,
                    "fps": float(self.fps), "budget_warnings": 0}
        values = self._frame_samples[:count]
        avg_ms = sum(values) / count
        return {
            "samples": count,
            "avg_ms": round(avg_ms, 3),
            "max_ms": round(max(values), 3),
            "fps": round(1000.0 / avg_ms, 1) if avg_ms > 0.0 else float(self.fps),
            "clock_fps": round(float(self.fps), 1),
            "budget_warnings": int(self._frame_budget_warnings),
        }

    @property
    def camera_mode(self) -> str:
        """The camera itself owns the mode; this avoids a second source of truth."""
        return self.renderer.camera.mode

    @camera_mode.setter
    def camera_mode(self, mode: str) -> None:
        self.renderer.camera.set_mode(str(mode))
        if self.camera_mode == "free" and self.player is not None:
            self._free_anchor = (self.player.x, self.player.y)
        else:
            self._free_anchor = None

    def persist_settings(self) -> None:
        data = dict(self._settings)
        data.update({
            "attack_mode": self.attack_mode,
            "seed": self.seed,
            "keybinds": self.keybinds.to_dict(),
            "keys_layout": KEYS_LAYOUT,
            "mouse_move": self.mouse_move,
            "camera_mode": self.camera_mode,
            "camera_pitch": round(float(self.renderer.camera.base_pitch_deg), 1),
            "camera_tilt": round(float(self.renderer.camera.tilt), 1),
            "camera_distance": round(float(self.renderer.camera.base_distance), 2),
            "mouse_sensitivity": round(float(self.mouse_sensitivity), 2),
            "music_volume": round(float(self.audio.volume), 3),
            "music_muted": bool(self.audio.muted),
            "sfx_volume": round(float(self.audio.sfx_volume), 3),
            "sfx_muted": bool(self.audio.sfx_muted),
            "fullscreen": bool(self.fullscreen),
            "minimap": self.minimap.settings(),
            "weather_auto": bool(self.weather_auto),
            "weather_precipitation": int(self.weather_precipitation),
        })
        save_settings(data)
        self._settings = data

    # ------------------------------------------------------------------
    def handle_events(self) -> None:
        for event in pygame.event.get():
            if self.transition is not None and event.type in (
                    pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
                # The cover owns the input: a key or click only moves it on.
                if event.type != pygame.MOUSEWHEEL:
                    self.transition.press()
                continue
            if self.state == "ending" and self.mode != "menu" \
                    and event.type == pygame.MOUSEBUTTONDOWN:
                self.ending.press()
                continue
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                # The painter keeps a hidden window of its own, so closing the
                # visible one may come as WINDOWCLOSE alone.
                # The OS close button never quits instantly: it opens the
                # Cancel / Save / Exit confirmation instead (menu or dungeon).
                self.request_quit()
            elif event.type == pygame.KEYDOWN:
                self._on_key(event.key, getattr(event, "unicode", ""))
            elif event.type == pygame.KEYUP:
                self._on_key_up(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if (event.button == 2 and self.mode == "playing"
                        and self._can_drag_camera()):
                    now = time.perf_counter()
                    if now - self._mid_click_time <= 0.35:
                        self._mid_click_time = 0.0
                        self._reset_camera_profile()
                        continue
                    self._mid_click_time = now
                if (event.button == 1 and self.show_inventory
                        and not self.examiner.is_open
                        and not (pygame.key.get_mods() & pygame.KMOD_SHIFT)):
                    if self._inventory_pointer_down(self._mouse_logical(), 1):
                        continue
                # The minimap owns every pointer gesture over its panel:
                # buttons, zoom wheel, pan drag, resize grip and click-travel.
                if (self.mode == "playing" and self.level is not None
                        and not self.show_inventory and event.button in (1, 2, 3)
                        and self.minimap.rect.collidepoint(self._mouse_logical())):
                    if self._minimap_mouse_down(self._mouse_logical(), event.button):
                        continue
                if event.button in (2, 3) and self._can_drag_camera():
                    pos = self._mouse_logical()
                    self._drag = {
                        "button": event.button,
                        "pos": pos,
                        "origin": pos,
                        "distance": 0.0,
                        "pan": bool(pygame.key.get_mods() & pygame.KMOD_SHIFT),
                    }
                elif event.button in (1, 2, 3):
                    self._on_click(self._mouse_logical(), event.button)
                # Buttons 4 and 5 are the same notch that also arrives as
                # MOUSEWHEEL; handling both moved every list two steps.
            elif event.type == pygame.MOUSEMOTION:
                self._on_motion()
                if (self.mode == "menu"
                        and getattr(self.menu, "weather_slider_drag", False)):
                    self.menu.drag_weather_slider(
                        self._canvas_from_ui(self._mouse_logical()), self)
            elif event.type == pygame.MOUSEBUTTONUP:
                if (self.mode == "menu"
                        and getattr(self.menu, "weather_slider_drag", False)):
                    self.menu.end_weather_drag()
                    self.persist_settings()
                self._on_release(self._mouse_logical(), event.button)
            elif event.type == pygame.MOUSEWHEEL and self.mode in ("playing", "menu"):
                self._wheel_zoom(event.y, pygame.key.get_mods())
            elif event.type == pygame.WINDOWFOCUSLOST:
                # No key, drag or hold may survive an alt-tab / screenshot.
                self._window_focused = False
                self._ctrl_tap = None
                self._drag = None
                self._inv_ptr = None
                self.hud.release_grids()
                self._quick_hold.clear()
                self._capture_action = None
                self._capture_release_key = None
                self.menu.capture = None
                if self.player is not None:
                    self.player.moving = False
                    self.player.sprinting = False
            elif event.type == pygame.WINDOWFOCUSGAINED:
                self._window_focused = True
            elif event.type == pygame.VIDEORESIZE:
                self._handle_window_resize(event.w, event.h)
            elif event.type in (getattr(pygame, "WINDOWSIZECHANGED", -1),
                                getattr(pygame, "WINDOWRESIZED", -1)):
                # DPI changes and borderless/OS resizes send these instead
                # of VIDEORESIZE on some platforms.
                self._handle_window_resize(getattr(event, "x", 0),
                                           getattr(event, "y", 0))

    # ------------------------------------------------------------------
    # Camera dragging: middle button always, right button while it is not a
    # movement button.  A drag never triggers a move/attack order, so the
    # green click marker and the loot clicks stay clean.
    # ------------------------------------------------------------------
    def modal_active(self) -> bool:
        """True while an overlay owns the input.

        Everything drawn underneath a modal (the HUD save/menu buttons, the
        quick bar, the world) must ignore clicks and keys until the overlay is
        closed, and an ended run is modal as well.
        """
        return bool(
            self.state != "playing" or self.transition is not None
            or self.save_slot_menu is not None or self.quit_confirm
            or self.show_keys or self.upgrade_menu or self.curse_menu
            or self.identify_menu or self.throw_menu
            or self.throw_aim is not None or self.popup is not None
            or self.show_menu or self.show_inventory or self.show_help
            or self.shop_open or self.quick_swap_slot is not None
            or self.sign_popup.is_open or self.examiner.is_open
            or self.show_console or self.talent_menu or self.alchemy_open
            or self.almanac_open
        )

    def _can_drag_camera(self) -> bool:
        return self.mode == "playing" and not self.modal_active()

    def _wheel_zoom(self, direction: float, mods: int = 0) -> None:
        """Mouse wheel: camera zoom or the scrollable panel under the cursor."""
        if direction == 0:
            return
        if self.mode == "playing" and self.level is not None:
            pos = self._mouse_logical()
            if not self.show_inventory and self.minimap.rect.collidepoint(pos):
                if self.minimap.handle_wheel(pos, 1 if direction > 0 else -1,
                                             player=self.player):
                    self.persist_settings()
                return
        step = -1 if direction > 0 else 1
        if self.mode == "menu":
            self.menu.scroll_by(-direction * 48.0)
            return
        if self.quick_swap_slot is not None:
            self.hud.turn_swap_page(step)
            self._sfx("ui_page", 0.6)
            return
        if self.examiner.is_open:
            return
        if self.almanac_open:
            self.almanac_scroll += int(step * abs(direction) * 60)
            return
        if self.show_inventory:
            self.hud.bag_grid.scroll_rows(step * abs(direction))
            return
        if self.shop_open:
            right = self.mouse_pos[0] > self.hud.shop_panel.centerx
            self.hud.shop_grids[right].scroll_rows(step * abs(direction))
            return
        if self.upgrade_menu:
            self.hud.turn_upgrade_page(step)
            self._sfx("ui_page", 0.6)
            return
        if self.curse_menu:
            self.hud.scroll_curses(step)
            return
        if self.identify_menu:
            self.hud.scroll_identifies(step)
            return
        if self.show_keys:
            self.hud.scroll_keybinds(step)
            return
        if mods & pygame.KMOD_CTRL:
            self._ctrl_tap = None
            self.log.scroll_by(1 if direction > 0 else -1)
            return
        camera = self.renderer.camera
        if camera.mode == "first" and direction < 0:
            self._set_camera_mode("follow")     # step back out of his head
            camera.zoom_to(MIN_DISTANCE)
        elif camera.mode == "follow" and direction > 0 and camera.base_distance <= MIN_DISTANCE + 0.01:
            self._set_camera_mode("first")
        elif camera.mode != "first":
            camera.zoom(-direction * (0.9 if camera.view == "orbit" else 0.5))

    def _on_motion(self) -> None:
        if self.minimap.drag is not None:
            self.minimap.pointer_motion(self._mouse_logical())
            return
        if self.show_inventory and self._inv_ptr is not None:
            self._inventory_pointer_move(self._mouse_logical())
            return
        if self._drag is None:
            return
        if not self._can_drag_camera():
            self._drag = None
            return
        mx, my = self._mouse_logical()
        dx = mx - self._drag["pos"][0]
        dy = my - self._drag["pos"][1]
        self._drag["pos"] = (mx, my)
        ox, oy = self._drag["origin"]
        self._drag["distance"] = max(self._drag["distance"],
                                     math.hypot(mx - ox, my - oy))
        camera = self.renderer.camera
        if self._drag["pan"]:
            fx, fy = camera.forward[0], camera.forward[1]
            rx, ry = camera.right[0], camera.right[1]
            step = 0.02
            camera.pan(-rx * dx * step + fx * dy * step,
                       -ry * dx * step + fy * dy * step)
            self._camera_manual = 1.6
            self._clamp_camera()
        else:
            camera.rotate(dx * 0.006 * self.mouse_sensitivity)
            camera.tip(dy * 0.22 * self.mouse_sensitivity)
            self._camera_manual = 1.2       # his back can wait until he lets go

    def _on_release(self, pos, button: int) -> None:
        if button == 1:
            self.hud.release_grids()
        if self.minimap.drag is not None and button == self.minimap.drag.get("button"):
            result = self.minimap.end_pointer(pos, button)
            if result.get("changed"):
                self.persist_settings()
            if result.get("click"):
                self._minimap_travel(pos)
            return
        if self._inv_ptr is not None and button == self._inv_ptr.get("button"):
            self._inventory_pointer_up(pos, button)
            return
        drag = self._drag
        if drag is None:
            return
        if button != drag["button"]:
            return
        self._drag = None
        # A short right press is still a normal click (BG style move/attack).
        if drag["button"] == 3 and drag["distance"] <= 5.0 and self._can_drag_camera():
            self._on_click(pos, button)

    def _mouse_logical(self):
        cx, cy = self._mouse_canvas()
        return self._ui_mouse((cx, cy))

    # ------------------------------------------------------------------
    def _bound(self, action: str, key: int) -> bool:
        return self.keybinds.matches(action, key)

    def _on_key(self, key: int, char: str = "") -> None:
        if self.state == "ending" and self.mode != "menu":
            if key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                self.ending.press()
            return
        # The command tab owns every key while it is open.
        if self.show_console:
            self._console_key(key, char)
            return
        # A captured rebind key must not act again through auto-repeat until
        # the player releases it; a held key used to scroll the list at once.
        if self._capture_release_key is not None:
            if key == self._capture_release_key:
                return
            self._capture_release_key = None
        if (key == pygame.K_0 and self.mode == "playing"
                and not self.modal_active()
                and not (self.viewer_active and self.viewer.input_active)):
            self.open_console()
            return
        # NewFloorViewer owns its floor-switching keys; movement and the
        # normal game controls fall through to the regular handler below.
        if self.viewer_active and self.viewer.handle_key(key, char):
            return
        # Regional sign tip: Esc closes it and gives the input back.
        if self.examiner.is_open:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self.examiner.close()
            return
        if self.sign_popup.is_open:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self.close_sign_popup()
            return
        # Key remapping overlay: capture the next key for the chosen action.
        if self.show_keys:
            if self._capture_action is not None:
                action = self._capture_action
                now = pygame.time.get_ticks()
                if key == pygame.K_ESCAPE:
                    self.keybind_feedback = {"message": "Átállítás megszakítva.",
                                             "ok": False, "until": now + 4500}
                else:
                    from game.core.keybinds import MODIFIER_ACTIONS, is_modifier
                    if is_modifier(key) and action not in MODIFIER_ACTIONS:
                        self.keybind_feedback = {
                            "message": "A módosítóbillentyű önmagában nem használható.",
                            "ok": False, "until": now + 4500}
                    else:
                        swapped, old_key = self.keybinds.swap_preview(action, key)
                        if self.keybinds.assign(action, key):
                            self.persist_settings()
                            from game.core.keybinds import ACTION_LABELS, key_name
                            msg = (f"{ACTION_LABELS.get(action, action)} → "
                                   f"{key_name(key)}")
                            if swapped:
                                msg += (f" · csere: {ACTION_LABELS.get(swapped, swapped)}"
                                        f" → {key_name(old_key)}")
                            self.keybind_feedback = {
                                "message": msg, "ok": True, "until": now + 4500}
                        else:
                            self.keybind_feedback = {
                                "message": "Ez a gomb nem rendelhető ehhez a művelethez.",
                                "ok": False, "until": now + 4500}
                self._capture_action = None
                self._capture_release_key = key
                return
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self.show_keys = False
                self.show_menu = True
                self.paused = True
            return
        # Word cheat: typing GODMODE on the keyboard (never inside a text
        # field or a modal) toggles God Mode.
        if self.mode == "playing" and not self.modal_active() and not self.floor_viewer:
            self._track_godmode_typing(key)
        else:
            # A menu, the inventory or the counter is not a text field: never
            # carry half a typed cheat across those panels.
            self._god_buffer = ""

        if self.save_slot_menu is not None:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self.close_save_slots()
            elif pygame.K_1 <= key <= pygame.K_3:
                self._save_slot_choose(key - pygame.K_0)
            return

        if self.quit_confirm:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._quit_action("quit_cancel")
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._quit_action("quit_save")
            return

        if self.shop_open:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_shop()
            elif any(self._bound(action, key) for action in
                     ("move_up", "move_down", "move_left", "move_right")):
                # Walking away is the other natural way out of the counter:
                # close the window and let the held key move the hero.
                self._close_shop()
            return

        if self.mode == "menu":
            action = self.menu.key(key, self)
            if action:
                self._menu_action(action[0], action[1])
            return

        if self.upgrade_menu:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_upgrade_menu()
            return

        if self.curse_menu:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_curse_menu()
            return

        if self.identify_menu:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_identify_menu()
            return

        if self.alchemy_open:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._brew()
            elif key == pygame.K_ESCAPE or self._bound("menu", key) \
                    or self._bound("interact", key):
                self._close_alchemy()
            return

        if self.throw_menu:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_throw_menu()
            return

        if self.throw_aim is not None:
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._cancel_throw_aim()
            return

        if self.proficiency_menu:
            # The proficiency window stays up until every point is spent.
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self._close_proficiency_menu()
            return

        if self.almanac_open:
            if key == pygame.K_ESCAPE or self._bound("menu", key) \
                    or self._bound("almanac", key):
                self._close_almanac()
            return

        if self.talent_menu:
            if self.talent_tip is not None and key == pygame.K_ESCAPE:
                self.talent_tip = None
            elif key == pygame.K_ESCAPE or self._bound("menu", key) \
                    or self._bound("talents", key):
                self._close_talent_menu()
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._learn_selected_talent()
            return

        if self.popup is not None:
            buttons = self.popup.get("buttons") or []
            if buttons:
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_1,
                           pygame.K_y):
                    self._popup_choice(buttons[0][0])
                elif key == pygame.K_ESCAPE and self.popup.get("escape"):
                    self._popup_choice(self.popup["escape"])
                elif key in (pygame.K_ESCAPE, pygame.K_2, pygame.K_n,
                             pygame.K_m) or self._bound("menu", key):
                    self._popup_choice(buttons[-1][0])
                return
            if key == pygame.K_ESCAPE or self._bound("menu", key):
                self.close_popup()
            return

        if key == pygame.K_ESCAPE or self._bound("menu", key):
            if self.throw_aim is not None:
                self._cancel_throw_aim()
            elif self.quick_swap_slot is not None:
                self._close_quick_swap()
            elif self.throw_menu:
                self._close_throw_menu()
            elif self.identify_menu:
                self._close_identify_menu()
            elif self.show_inventory:
                self.show_inventory = False
                self._inv_ptr = None
            elif self.show_help:
                self.show_help = False
            elif self.show_menu:
                self.show_menu = False
                self.paused = False
            elif self.state != "playing":
                self.to_main_menu()
            else:
                self.show_menu = True
                self.paused = True
            return

        if key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE) \
                and self._skip_death_show():
            return
        if key == pygame.K_r and self.state in ENDED:
            if self._skip_death_show():
                return
            self.start_new_game(base_class_key(self.player.hero_class)
                                    if self.player else None)
            return

        if key == pygame.K_F2 and not self.show_menu:
            self.debug = not self.debug
            return
        if self._bound("help", key) and not self.show_menu and not self.show_keys:
            self.show_help = not self.show_help
            self.show_inventory = False
            return

        if self.state != "playing":
            return

        if self.show_inventory and not self.show_menu and self.hud.bag_key(key):
            return
        # Camera and minimap controls may be used while the tactical pause is
        # active, but never while an overlay owns the input.
        if not self.modal_active():
            if key == pygame.K_m:
                self._minimap_action("follow")
                return
            if key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self._minimap_action("zoom_out")
                return
            if key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                self._minimap_action("zoom_in")
                return
            if key == pygame.K_n:
                self._minimap_action("size")
                return
            if self._bound("camera_mode", key):
                self._toggle_camera_mode(persist=False)
                return
            if self._bound("camera_zoom_in", key):
                self.renderer.camera.zoom(-1.0)
                return
            if self._bound("camera_zoom_out", key):
                self.renderer.camera.zoom(1.0)
                return
            if key == pygame.K_HOME:
                self._focus_on_player(snap=False, reset_profile=True)
                return

        if self.show_menu:
            return

        # A stunned hero can do nothing at all - no movement, attack, item or
        # inventory - except pause the game with Space.
        if self.player.statuses.stunned:
            if self._bound("pause", key):
                self._toggle_pause()
            return

        # Gladiator combos: once a combo is open (3+ stacks) the 1-7 keys
        # fire the open combos instead of the quick bar.
        if (getattr(self.player, "is_gladiator", False)
                and pygame.K_1 <= key <= pygame.K_7):
            combo_index = key - pygame.K_1
            if combo_ready(self.player, combo_index):
                self._combo_key_used.add(combo_index)
                self._quick_hold.pop(combo_index, None)
                self._use_combo(combo_index)
                return

        # 1-6 are the quick bar: pressing starts a hold timer, releasing under
        # 2.5 seconds uses the slot.  Holding for 2.5 seconds opens the
        # slot-swap selector instead.
        if pygame.K_1 <= key <= pygame.K_6:
            index = key - pygame.K_1
            # A repeated key-down must not restart the clock, or a held key
            # would never reach the hold duration.
            self._quick_hold.setdefault(index, (time.perf_counter(), False))
            return

        if self._bound("inventory", key):
            self.show_inventory = not self.show_inventory
            self.show_help = False
            if not self.show_inventory:
                self._inv_ptr = None
            self.hud.bag_grid.reset()
            return
        if self._bound("almanac", key) and not self.show_inventory:
            self._open_almanac()
            return
        if self._bound("search", key) and not self.show_inventory and not self.paused:
            self._search()
            return
        if self._bound("talents", key) and not self.show_inventory:
            self._open_talent_menu()
            return
        if self.show_inventory and self._bound("drop_item", key):
            self._drop_hovered_item()
            return
        if self._bound("throw_item", key):
            self._open_throw_menu()
            return
        if self._bound("pickup_dropped", key):
            # Context sensitive F: attack a visible enemy first, and only pick
            # up a dropped item when there is no target.  This gives a
            # keyboard attack that can never click into a chasm by accident.
            if not self._attack_with_f():
                self._pickup_dropped_nearby()
            return
        if self.show_inventory or self.show_help:
            return

        if self._bound("pause", key):
            self._toggle_pause()
            return
        if self._bound("log_filter", key):
            self.log.cycle_filter()
            return
        if self._ctrl_tap is not None and self._bound("camera_left", key):
            self._ctrl_tap = None               # Ctrl+Q bolts the door instead of opening it
            self._bolt_nearby_door()
            return
        if key in CTRL_KEYS and self.keybinds.key("interact") in CTRL_KEYS \
                and not self._bound("sprint", key):
            # Ctrl also scrolls the log with the wheel: it acts when let go.
            self._ctrl_tap = key
            return
        if self._bound("interact", key):
            self._interact_nearby()
            return
        if self._bound("bolt_door", key):
            self._bolt_nearby_door()
            return
        if key == pygame.K_F11 or (key in (pygame.K_RETURN, pygame.K_KP_ENTER)
                                   and pygame.key.get_mods() & pygame.KMOD_ALT):
            self._toggle_fullscreen()
            return
        if self._bound("attack", key):
            self._use_slot("attack")
            return
        # Class abilities are bound generically (ability_1..3) and resolved to
        # this hero's own kit, so every class gets its three unique abilities
        # on keys 2, 3 and 5.
        for index, ability_key in enumerate(self.player.abilities):
            if self._bound(f"ability_{index + 1}", key):
                self._use_slot(ability_key)
                return
        if self._bound("item_heal", key):
            self._use_slot("heal_potion")
            return
        if self._bound("item_holy", key):
            self._use_slot("holy_water")
            return
        if self._bound("item_antidote", key):
            self._use_slot("antidote")
            return

        # Debug helpers keep fixed F-keys so they never collide with bindings.
        if key == pygame.K_F3 and self.debug:
            self.player.hp = self.player.max_hp
            self.log.add("DEBUG: teljes gyógyítás.", "system")
        elif key == pygame.K_F4 and self.debug:
            self.engine.grant_xp(500)
            self.log.add(f"DEBUG: +500 XP ({self.player.xp} XP).", "system")
        elif key in (pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8,
                     pygame.K_F9, pygame.K_F10) and self.debug:
            floor = {pygame.K_F5: 1, pygame.K_F6: 5, pygame.K_F7: 10,
                     pygame.K_F8: 15, pygame.K_F9: 20, pygame.K_F10: 26}[key]
            self.load_floor(floor)
            self.log.add(f"DEBUG: ugrás a(z) {floor}. szintre.", "system")
        elif key == pygame.K_F12 and self.debug:
            for item_key in ("wand", "plate", "kite"):
                self.player.equip(item_key)
            self.player.add_item("heal_potion", 5)
            self.player.add_item("holy_water", 3)
            self.player.add_item("ward_draught", 2)
            self.log.add("DEBUG: teszt-felszerelés (pálca, lemezvért, pajzs, italok).", "system")

    # ------------------------------------------------------------------
    # Quick bar: 1-6 tap uses, a 2.5 second hold opens the slot swapper
    # ------------------------------------------------------------------
    HOLD_DURATION_SEC = 2.5

    def _on_key_up(self, key: int) -> None:
        if key == self._capture_release_key:
            self._capture_release_key = None
        if key == pygame.K_0:
            self._console_opening = False
        if key == self._ctrl_tap:
            self._ctrl_tap = None
            if self.player is not None and self.state == "playing" \
                    and not self._modal_blocks_gameplay() and not self.player.statuses.stunned:
                self._interact_nearby()
            return
        if self.show_console:
            # The command tab owns every key while it is open: an opening
            # 0 key-up or a held quick-slot key must never close or fire.
            return
        if not (pygame.K_1 <= key <= pygame.K_6):
            return
        index = key - pygame.K_1
        if index in self._combo_key_used:
            self._combo_key_used.discard(index)
            self._quick_hold.pop(index, None)
            return
        press = self._quick_hold.pop(index, None)
        if press is None or self.quick_swap_slot is not None:
            return
        started, opened = press
        elapsed = time.perf_counter() - started
        if opened or elapsed >= self.HOLD_DURATION_SEC:
            if not self._modal_blocks_gameplay():
                self._begin_quick_swap(index)
            return
        if self._modal_blocks_gameplay():
            return
        self._use_quick_slot(index)

    def _tick_quick_hold(self) -> None:
        """Open the swapper even if the key-up event is lost (focus change)."""
        if (not self._window_focused or self.quick_swap_slot is not None
                or self._modal_blocks_gameplay()):
            return
        try:
            pressed = pygame.key.get_pressed()
        except pygame.error:  # pragma: no cover - headless driver
            return
        now = time.perf_counter()
        for index in range(6):
            keycode = pygame.K_1 + index
            if not pressed[keycode] or index in self._combo_key_used:
                continue
            entry = self._quick_hold.get(index)
            if entry is None:
                self._quick_hold[index] = (now, False)
                continue
            started, opened = entry
            if not opened and now - started >= self.HOLD_DURATION_SEC:
                self._quick_hold[index] = (started, True)
                self._begin_quick_swap(index)
                return

    def quick_hold_ratio(self, index: int) -> float:
        """How far a held 1-6 key is towards opening its slot (0.0-1.0)."""
        press = self._quick_hold.get(index)
        if press is None or press[1]:
            return 0.0
        return min(1.0, (time.perf_counter() - press[0]) / self.HOLD_DURATION_SEC)

    def _modal_blocks_gameplay(self) -> bool:
        return bool(self.show_inventory or self.show_help or self.show_menu
                    or self.popup is not None or self.quit_confirm
                    or self.upgrade_menu or self.curse_menu
                    or self.proficiency_menu
                    or self.save_slot_menu is not None
                    or self.shop_open or self.show_keys
                    or self.sign_popup.is_open or self.examiner.is_open
                    or self.state != "playing")

    def _use_quick_slot(self, index: int) -> None:
        if not (0 <= index < len(self.player.quick_slots)):
            return
        self._use_slot(self.player.quick_slots[index])

    def _begin_quick_swap(self, index: int) -> None:
        if self.player is None or self.state != "playing":
            return
        self._quick_swap_previous_pause = self.paused
        self.quick_swap_slot = max(0, min(5, int(index)))
        self.hud.swap_page = 0
        self.show_inventory = True
        self.paused = True
        self.log.add(f"{self.quick_swap_slot + 1}. gyorshely: válassz tárgyat.",
                     "system")

    def _close_quick_swap(self) -> None:
        self.quick_swap_slot = None
        self.paused = getattr(self, "_quick_swap_previous_pause", False)

    def _assign_quick_slot(self, index: int, key: str) -> bool:
        if self.player is None or not self.player.set_quick_slot(index, key):
            return False
        self.log.add(f"{index + 1}. gyorshely: "
                     f"{item_display_name(key, self.player) if key in self.player.inventory else key}.",
                     "system")
        self.notify(f"{index + 1}. gyorshely kicserélve")
        return True

    # ------------------------------------------------------------------
    def _toggle_pause(self) -> None:
        if self.state != "playing" or self.show_inventory or self.show_help or self.show_menu:
            return
        if self.paused:
            self.paused = False
            orders = self.queued_orders
            self.queued_orders = []
            if orders:
                self.log.add(f"{len(orders)} rögzített parancs végrehajtása.", "system")
            for order in orders:
                self._execute_order(order)
            self.log.add("A harc folytatódik.", "system")
        else:
            self.paused = True
            self.log.add("SZÜNET - parancsok, majd Space.", "system")

    # ------------------------------------------------------------------
    # Mouse: BG style click-to-move, loot and interactions
    # ------------------------------------------------------------------
    def _track_gear_steps(self) -> None:
        """Count walked blocks for the worn gear identification rule."""
        if self.player is None or self.level is None:
            return
        last = getattr(self, "_last_player_pos", None)
        if last is None:
            self._last_player_pos = (self.player.x, self.player.y)
            return
        distance = math.hypot(self.player.x - last[0], self.player.y - last[1])
        self._last_player_pos = (self.player.x, self.player.y)
        if distance <= 0.0:
            return
        # A teleport/knockback never counts as hundreds of walked blocks.
        blocks = min(2.0, distance / TILE)
        self.player.tick_gear_identification(blocks)
        for key in self.player.take_gear_id_events():
            label = item_display_name(key, self.player)
            self.log.add(f"Felszerelés azonosítva: {label}.", "system")
            self.notify(f"Azonosítva: {label}")

    def _is_move_button(self, button: int) -> bool:
        index = 0 if button == 1 else 1
        return self.mouse_move == 2 or self.mouse_move == index

    def _on_click(self, pos, button: int = 1) -> None:
        # The end screen owns the whole window: its own two buttons are the
        # only thing a click may reach while the hero is dead or victorious.
        if self.state in ENDED:
            if self._skip_death_show(click=True):
                return
            action = self.hud.end_screen_button_at(pos)
            if action == "new_game":
                self.start_new_game(base_class_key(self.player.hero_class)
                                    if self.player else None)
            elif action == "exit":
                self.to_main_menu()
            return
        if self.examiner.is_open:
            if self.examiner.hit_close(pos) or not self.examiner.PANEL.collidepoint(pos):
                self.examiner.close()
            return
        if self.sign_popup.is_open:
            if self.sign_popup.hit_close(pos):
                self.close_sign_popup()
            return
        if self.throw_aim is not None:
            world = None if self.minimap.rect.collidepoint(pos) \
                else self._aim_at(pos)
            if world is not None:
                self._throw_at(world)
            return
        if self.alchemy_open:
            self._click_alchemy(pos)
            return
        if self.throw_menu:
            key = self.hud.throw_row_at(pos)
            if key:
                self._begin_throw(key)
            elif self.hud.throw_cancel_at(pos):
                self._close_throw_menu()
            return
        if self.identify_menu:
            key = self.hud.identify_row_at(pos)
            if key:
                self._apply_identification(key)
            elif self.hud.identify_cancel_at(pos):
                self._close_identify_menu()
            return
        if self.quick_swap_slot is not None:
            action = self.hud.quick_swap_at(pos)
            if action:
                kind, payload = action
                if kind == "page":
                    self.hud.turn_swap_page(int(payload))
                elif kind == "slot":
                    self.quick_swap_slot = int(payload)
                elif kind == "item":
                    self._assign_quick_slot(self.quick_swap_slot, str(payload))
                    self._close_quick_swap()
                elif kind == "close":
                    self._close_quick_swap()
            return
        if self.save_slot_menu is not None:
            choice = self.hud.save_slot_at(pos)
            if choice:
                if choice[0] == "slot":
                    self._save_slot_choose(choice[1])
                else:
                    self._save_slot_action(choice[1])
            return
        if self.quit_confirm:
            action = self.hud.quit_button_at(pos)
            if action:
                self._quit_action(action)
            return
        if self.show_keys:
            header = self.hud.keybind_header_at(pos)
            if header:
                self.hud.toggle_keybind_section(header)
                return
            row = self.hud.keybind_row_at(pos)
            if row:
                self._capture_action = row
                self._sfx("ui_click", 0.5)
            elif self.hud.keybind_close_at(pos):
                self.show_keys = False
                self.show_menu = True
                self.paused = True
            return
        if self.mode == "menu":
            # Menu hitboxes live in full-canvas coordinates.
            action = self.menu.click(self._canvas_from_ui(pos))
            if action:
                self._menu_action(action[0], action[1])
            return
        if self.upgrade_menu:
            pager = self.hud.upgrade_nav_at(pos)
            if pager:
                self.hud.turn_upgrade_page(pager)
                return
            row = self.hud.upgrade_row_at(pos)
            if row:
                self._apply_upgrade(row)
            elif self.hud.upgrade_cancel_at(pos):
                self._close_upgrade_menu()
            return
        if self.curse_menu:
            row = self.hud.curse_row_at(pos)
            if row:
                self._apply_curse_removal(row)
            elif self.hud.curse_cancel_at(pos):
                self._close_curse_menu()
            return
        if self.proficiency_menu:
            category = self.hud.proficiency_row_at(pos)
            if category:
                self._allocate_proficiency(category)
            elif self.hud.proficiency_close_at(pos):
                self._close_proficiency_menu()
            return
        if self.talent_menu:
            self._click_talent_menu(pos, button)
            return
        if self.almanac_open:
            self._click_almanac(pos)
            return
        if self.popup is not None:
            action = self.hud.popup_button_at(pos)
            if action:
                self._popup_choice(action)
            elif not (self.popup.get("buttons")):
                self.close_popup()
            return
        if self.show_menu:
            action = self.hud.game_menu_at(pos)
            if action:
                self._menu_action(action)
            return
        if self.show_help:
            return
        if self.show_inventory:
            super_index = self.hud.super_slot_at(pos)
            if super_index is not None:
                if self.super_slot_selected is None:
                    self.super_slot_selected = super_index
                    self.notify(f"{super_index + 1}. szuperhely: válassz másikat.")
                elif self.super_slot_selected == super_index:
                    self.super_slot_selected = None
                else:
                    self.player.swap_super_slots(self.super_slot_selected, super_index)
                    self.super_slot_selected = None
                    self.notify("Szuperképesség-helyek kicserélve")
                return
            if self.hud.inventory_close_rect.collidepoint(pos):
                self.show_inventory = False
                self.super_slot_selected = None
                self._inv_ptr = None
                return
            if button == 1 and self.hud.bag_grid.press(pos):
                if not self.hud.bag_grid.dragging:
                    self._sfx("ui_page", 0.6)
                return
            kensai_slot = self.hud.kensai_slot_at(pos)
            if kensai_slot:
                self.show_popup("Kensai",
                                "A Kensai nem hordhat páncélt vagy sisakot.")
                return
            slot = self.hud.inventory_slot_at(pos)
            if slot:
                slot_key = equipped_key_for_slot(self.player, slot)
                if slot_key:
                    self.examine_item(examine_kind(slot_key), slot_key)
                else:
                    self.notify(f"{SLOT_DISPLAY_NAMES.get(slot, slot)}: üres hely.")
                return
            if self._click_inventory_place(pos, button):
                return
            row = self.hud.inventory_row_at(pos)
            if row:
                kind, key = row
                shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                if button == 2 or (button == 1 and shift):
                    # Shift+click or middle click opens the item examiner.
                    self.examine_item(kind, key)
                elif button == 3:
                    # Right click drops one copy with its own 3D model.
                    self._drop_item(kind, key)
                elif key == "ankh":
                    # 20/20 Dew Vial: click the Ankh to bless it.  Below 20/20
                    # it stays passive and explains the requirement.
                    self._use_item("ankh")
                elif kind == "consumable":
                    self._use_item(key)
                else:
                    self._equip_from_backpack(key)
            return
        if self.shop_open:
            if self.hud.shop_close_at(pos):
                self._close_shop()
                return
            if button == 1 and any(grid.press(pos) for grid in self.hud.shop_grids):
                return
            action = self.hud.shop_row_at(pos)
            if action:
                if button == 3:
                    if action[0] in ("buy", "resale"):
                        entry = self._shop_entry(action[1])
                        if entry is not None:
                            key = (entry["key"] if action[0] == "buy"
                                   else entry.get("display_key", entry["key"]))
                            self.examine_item(examine_kind(key), key)
                    else:
                        self.examine_item(examine_kind(action[1]), action[1])
                elif action[0] in ("buy", "resale"):
                    self._shop_buy(action[1])
                else:
                    self._shop_sell(action[1])
            elif not self.hud.shop_panel.collidepoint(pos):
                self._close_shop()
            return

        # Hard gate: no click may reach the HUD save/menu buttons or the world
        # while an overlay (or the death screen) is up.  Every overlay handled
        # its own clicks above, so anything left here is background input.
        if self.modal_active():
            self.hud.log_dropdown_open = False
            return
        if self.hud.log_filter_click(pos, self.log):
            self._sfx("ui_click", 0.45)
            return

        combo_slot = self.hud.combo_slot_at(pos)
        if combo_slot is not None:
            self._use_combo(combo_slot)
            return

        if self.hud.talent_badge_rect.collidepoint(pos):
            self._open_talent_menu()
            return
        top = self.hud.top_button_at(pos)
        if top == "camera":
            self._sfx("ui_click", 0.55)
            self._toggle_camera_mode(persist=False)
            return
        if top == "search":
            if not self.paused:
                self._search()
            return
        if top == "almanac":
            self._open_almanac()
            return
        if top == "save":
            self._sfx("ui_click", 0.55)
            self.open_save_slots()
            return
        if top == "menu":
            self._sfx("ui_click", 0.55)
            self.show_menu = True
            self.paused = True
            return

        slot = self.hud.slot_at(pos)
        if slot:
            self._use_slot(slot)
            return

        # The minimap sits over the viewport: its clicks must never fall
        # through to a world move order.
        if self.minimap.rect.collidepoint(pos):
            if self.minimap.tile_at(pos) is not None:
                self._minimap_travel(pos)
            return

        sign = self._sign_at(pos)
        if sign is not None:
            self.open_sign(sign)
            return

        # One click on the shopkeeper opens the counter from anywhere.
        if self._shop_keeper_at(pos):
            self._open_shop_counter()
            return

        world = self._world_at(pos)
        if world is None:
            return
        if self._is_move_button(button):
            self._click_move(world)
        else:
            target = self._assist_attack_target(pos, world)
            if self.paused:
                self.queued_orders.append(("attack", target))
                return
            if not self.engine.player_attack(target, aim=world) and target is None:
                self.log.add("Nincs célpont a kurzor alatt.", "combat")

    def _minimap_action(self, action: str) -> bool:
        """Run one minimap button/hotkey action and persist the settings."""
        minimap = self.minimap
        player = self.player
        if action == "zoom_in":
            changed = minimap.zoom_by(1, player=player)
        elif action == "zoom_out":
            changed = minimap.zoom_by(-1, player=player)
        elif action == "reset":
            minimap.reset_zoom(player)
            changed = True
        elif action == "follow":
            state = minimap.toggle_follow(player)
            self.notify("Minimap: hős követése " + ("be" if state else "ki"))
            changed = True
        elif action == "size":
            width, height = minimap.cycle_size(VIEW_W, VIEW_H)
            self.notify(f"Minimap méret: {width}×{height}")
            changed = True
        else:
            return False
        if changed:
            self._sfx("ui_click", 0.45)
            self.persist_settings()
        return True

    def _minimap_mouse_down(self, pos, button: int) -> bool:
        """Pointer down over the minimap; True when the minimap consumed it."""
        if self.mode != "playing" or self.level is None or self.talent_menu:
            return False        # the skill tree window covers the minimap
        minimap = self.minimap
        if button in (4, 5):
            if minimap.handle_wheel(pos, 1 if button == 4 else -1,
                                    player=self.player):
                self.persist_settings()
            return True
        if button not in (1, 2, 3) or not minimap.rect.collidepoint(pos):
            return False
        result = minimap.begin_pointer(pos, button)
        if result is None:
            return False
        kind, payload = result
        if kind == "button":
            self._minimap_action(payload)
        return True

    def _minimap_travel(self, pos) -> bool:
        """Click-to-walk from the minimap: explored, walkable tiles only.

        The minimap never teleports the hero: it marks the target with a green
        cross and the normal click-to-move path walks there, keeping the camera
        following and every door / obstacle in the way.
        """
        if self.level is None or self.player is None:
            return False
        tile = self.minimap.tile_at(pos)
        if tile is None:
            return False
        tx, ty = tile
        if self.teleport_mode:
            from game.core.dev_cheats import place
            if place(self, (tx + 0.5) * TILE, (ty + 0.5) * TILE):
                return True
            self.notify("Ott nem lehet megállni.")
            return False
        if (tx, ty) not in self.level.explored:
            self.notify("Felderítetlen terület.")
            return False
        px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        cross_chasm = self._ignores_chasm()
        if not self.level.can_stand(px, py, self.player.radius,
                                    allow_chasm=cross_chasm):
            self.notify("Nem járható pont.")
            self.log.add("Mozgás megszakadt: nem járható.", "system")
            return False
        if not find_path(self.level, self.player.x, self.player.y, px, py,
                         self.player.radius, allow_chasm=cross_chasm):
            self.notify("Nincs út a minimap pontjára.")
            return False
        self._set_path((px, py))
        self.notify(f"Séta a minimap pontjára: {tx}. oszlop, {ty}. sor.")
        return True

    def _click_move(self, world) -> None:
        # Clicking the void itself is an explicit jump request, but only from
        # a tile directly beside the chasm (no remote jumps).  Levitation
        # carries the hero straight across instead.
        if self.level.tile_at_px(world[0], world[1]) == CHASM \
                and not self._ignores_chasm():
            chasm_tx = int(world[0] // TILE)
            chasm_ty = int(world[1] // TILE)
            hero_tx = int(self.player.x // TILE)
            hero_ty = int(self.player.y // TILE)
            if abs(hero_tx - chasm_tx) + abs(hero_ty - chasm_ty) <= 1:
                self._request_chasm_jump()
            else:
                self.notify("Állj a szakadék szélére.")
            return
        target = self._assist_attack_target(self.mouse_pos, world, fallback=False)
        if target is None:
            target = self.engine.nearest_enemy(world[0], world[1], 34)
            if target is not None and not self._enemy_visible(target):
                target = None
        if target is not None:
            if self.paused:
                self.queued_orders.append(("attack", target))
                return
            if self._can_strike(target, self.player.attack_style()):
                self.engine.player_attack(target, aim=(target.x, target.y))
            else:
                self._set_path((target.x, target.y), ("enemy", target), (target.x, target.y))
            return

        pot = self._pot_at(world)
        if pot is not None:
            self._walk_to_pot(pot)
            return
        for backpack in getattr(self.level, "backpacks", ()):
            if not backpack.opened and math.hypot(backpack.x - world[0],
                                                  backpack.y - world[1]) < 34:
                self._set_path((backpack.x, backpack.y), ("backpack", backpack))
                return
        for chest in self.level.chests:
            if not chest.opened and math.hypot(chest.x - world[0], chest.y - world[1]) < 32:
                self._set_path((chest.x, chest.y), ("chest", chest))
                return
        for pile in self.level.bone_piles:
            if not pile.disturbed and math.hypot(pile.x - world[0], pile.y - world[1]) < 32:
                self._set_path((pile.x, pile.y), ("bones", pile))
                return
        for item in self.level.items:
            if math.hypot(item.x - world[0], item.y - world[1]) < 26:
                self._set_path((item.x, item.y), ("item", item))
                return
        up_x, up_y = self.level.stairs_up
        if math.hypot(up_x - world[0], up_y - world[1]) < 34:
            self._set_path((up_x, up_y), ("stairs_up", None))
            return
        down_x, down_y = self.level.stairs
        if math.hypot(down_x - world[0], down_y - world[1]) < 34:
            if (int(down_x // TILE), int(down_y // TILE)) in self.level.locked_doors:
                self._set_path(skull_key.before_gate(self.level))      # the key turns as he gets there
                return
            self._set_path((down_x, down_y), ("stairs_down", None))
            return

        self._set_path((world[0], world[1]))

    # ------------------------------------------------------------------
    # Shop interaction and melee auto-assist
    # ------------------------------------------------------------------
    def _shop_keeper_at(self, pos) -> bool:
        world = self._world_at(pos)
        if world is None:
            return False
        shop = getattr(self.level, "shop", None) if self.level else None
        if not shop:
            return False
        kx, ky = shop["keeper"]
        return (math.hypot(world[0] - kx, world[1] - ky) <= TILE * 1.15
                and self._shop_keeper_in_view())

    def _shop_keeper_in_view(self) -> bool:
        """True when no wall stands between the hero and the shopkeeper."""
        level, player = self.level, self.player
        shop = getattr(level, "shop", None) if level is not None else None
        if not shop or player is None:
            return False
        kx, ky = shop["keeper"]
        if not level.has_los((player.x, player.y), (kx, ky)):
            return False
        # A sight line may slip through the corner where two walls touch, so
        # an outside hero also has to see the keeper's own tile.
        room = getattr(level, "shop_room", None)
        inside = room is not None and room.contains(int(player.x // TILE),
                                                    int(player.y // TILE))
        return inside or level.is_visible_px(kx, ky)

    def _open_shop_counter(self) -> None:
        level = self.level
        shop = getattr(level, "shop", None) if level else None
        if shop is None or self.player is None or self.state != "playing":
            return
        self.mark_shop_wares_known()
        if self.shop_open:
            return
        self._clear_path()
        self.shop_dismissed = False
        self.shop_open = True
        self.mark_shop_wares_known()
        self.paused = True
        for grid in self.hud.shop_grids:
            grid.reset()
        self._sfx("ui_click", 0.55)
        kx, ky = shop["keeper"]
        self.log.add("Boltos: „Nézz körül, vándor!”",
                     "system")
        self.notify("Boltos - vásárlás és eladás (Esc: bezárás)")
        self.engine.add_floating(kx, ky - 34, "BOLT", (236, 206, 120))

    def _enemy_visible(self, enemy) -> bool:
        """True when the hero can make the enemy out right now.

        Living tall grass halves the hero's sight toward a creature standing
        in it (see ``Level.target_visible_px``).
        """
        if self.level is None or enemy is None:
            return False
        if self.player is None:
            return self.level.is_visible_px(enemy.x, enemy.y)
        return self.level.target_visible_px(self.player.x, self.player.y,
                                            enemy.x, enemy.y)

    def _assist_attack_target(self, ui_pos, world, fallback: bool = True):
        """Pick a comfortable melee target near the cursor or the hero.

        A visible enemy close enough to hit wins even when the cursor misses
        its tiny body; small creatures get a generous pickup radius.
        """
        if self.player is None or self.level is None or self.engine is None:
            return None
        hover = self.hover_target
        if (hover is not None and hover.alive
                and self._enemy_visible(hover)
                and self._can_strike(hover, self.player.attack_style())):
            return hover
        style = self.player.attack_style()
        visible = [e for e in self.engine.all_entities()
                   if e.team != self.player.team and e.alive
                   and self._enemy_visible(e)]
        if not visible:
            return None
        if getattr(style, "ranged", False):
            best = None
            best_d = 44.0
            for entity in visible:
                dist = math.hypot(entity.x - world[0], entity.y - world[1])
                reach = 44.0 + max(0, 16 - int(entity.radius))
                if dist <= reach and dist <= best_d + max(0, 16 - int(entity.radius)):
                    if best is None or dist < best_d:
                        best, best_d = entity, dist
            return best
        in_reach = [e for e in visible
                    if self._can_strike(e, style)]
        if not fallback:
            in_reach = [e for e in in_reach
                        if math.hypot(e.x - world[0], e.y - world[1]) <= max(
                            42.0, e.radius + 30.0 + max(0, 12 - e.radius) * 1.5)]
        # Cursor near a small enemy: a wide body allowance follows the click.
        for entity in sorted(in_reach,
                             key=lambda e: math.hypot(e.x - world[0], e.y - world[1])):
            hit_r = max(30.0, entity.radius + 22.0 + max(0, 12 - entity.radius) * 1.5)
            if math.hypot(entity.x - world[0], entity.y - world[1]) <= hit_r:
                return entity
        if ui_pos is not None:
            canvas_mouse = self._canvas_from_ui(ui_pos)
            if canvas_mouse[0] < 0 or canvas_mouse[0] > self.view_w or canvas_mouse[1] > self.view_h:
                # A click on the wide side strip still counts as a world click.
                pass
        if in_reach:
            # Keyboard attack (1 / attack key) or a click in the enemy's
            # direction: fall back to the nearest reachable visible enemy.
            return min(in_reach, key=lambda e: (e.x - self.player.x) ** 2
                       + (e.y - self.player.y) ** 2)
        return None

    def _free_from_masonry(self) -> None:
        """A door fell shut on him, or the map changed: step out of the stone.

        Without this not one step would be possible, in any direction.
        """
        player, level = self.player, self.level
        if level.can_stand(player.x, player.y, player.radius, allow_chasm=True):
            return
        spot = level.snap_to_floor(player.x, player.y, player.radius, max_ring=3)
        if spot is not None and math.hypot(spot[0] - player.x, spot[1] - player.y) < 4.0 * TILE:
            player.x, player.y = spot
            level.update_fov(player.x, player.y, force=True)

    def _set_path(self, destination, interaction=None, marker=None, quiet: bool = False) -> None:
        path = find_path(self.level, self.player.x, self.player.y,
                         destination[0], destination[1], self.player.radius,
                         allow_chasm=self._ignores_chasm(),
                         avoid=frozenset((int(trap.x // TILE), int(trap.y // TILE))
                                         for traps in (self.level.traps, self._tengu_traps())
                                         for trap in traps
                                         if trap.revealed and (trap.armed or trap.waiting)))
        if not path:
            self.log.add("Nincs járható út.", "system")
            return
        self.path = path
        self.path_target = destination
        self.pending_interaction = interaction
        self.move_marker = marker or destination
        if not quiet:
            self.log.add("Úticél kijelölve.", "system")

    def _clear_path(self) -> None:
        self.path = []
        self.path_target = None
        self.pending_interaction = None
        self.move_marker = None

    def _execute_interaction(self, kind: str, payload) -> None:
        if kind == "enemy":
            if getattr(payload, "alive", False):
                self.engine.player_attack(payload, aim=(payload.x, payload.y))
            return
        if kind == "pot":
            self._open_alchemy()
            return
        if kind == "chest":
            self._open_chest(payload)
            return
        if kind == "backpack":
            self._open_backpack(payload)
            return
        if kind == "bones":
            self._disturb_bones(payload)
            return
        if kind == "item":
            if getattr(payload, "dropped", False):
                self.notify("Eldobott tárgy: F = felvétel.")
                return
            self._pickup_item(payload)
            return
        if kind == "stairs_up":
            self._use_stairs("up")
            return
        if kind == "stairs_down":
            self._use_stairs("down")

    def _open_chest(self, chest) -> None:
        if chest.opened:
            return
        # SPD Golden Mimic: the creature replaces the locked chest, so it
        # wakes without a key and without consuming one.
        if getattr(chest, "mimic", False) and getattr(chest, "golden_mimic", False):
            chest.opened = True
            self._spawn_mimic(chest)
            return
        if getattr(chest, "diamond_locked", False):
            if self.player.item_count("diamond_key") <= 0:
                self.log.add("Gyémántzár: kulcs kell.", "system")
                self.notify("Gyémántzár.")
                self.engine.add_floating(chest.x, chest.y - 20, "GYÉMÁNTZÁR",
                                         (190, 232, 248))
                return
            self.player.consume("diamond_key")
            self.log.add("Gyémántkulcs: láda kinyílt.", "loot")
        key_floor = int(getattr(chest, "key_floor", 0) or 0)
        if getattr(chest, "locked", False) and key_floor not in self.player.keys:
            where = f"{key_floor}. szint" if key_floor else "a szint"
            self.log.add(f"Láda zárva: {where} kulcsa kell.",
                         "system")
            self.notify("Zárt láda.")
            self.engine.add_floating(chest.x, chest.y - 20, "ZÁRVA", (206, 168, 92))
            return
        chest.opened = True
        self._sfx("chest", 0.9)
        if getattr(chest, "locked", False):
            self.player.keys.discard(key_floor)
            self.player.consume("floor_key")
            self.log.add("Aranykulcs: láda kinyílt.", "loot")
        # SPD 3.3.8 parity: 1/20 (5%) of every chest is a mimic.  The
        # generator already flags those, so the faint reddish-brown lid is
        # visible before it is touched; the roll below keeps dynamically
        # created chests at the same 5% chance.
        from game.data import spd_parity as _parity
        if getattr(chest, "mimic", False) or (
                not getattr(chest, "generated", False)
                and self.engine.rng.random() < _parity.SPD_MIMIC_CHANCE):
            self._spawn_mimic(chest)
            return
        for key in chest.loot:
            self._give_item(key)
        bonus = wealth.bonus_find(self.engine, chest.x, chest.y, wealth.CHEST)
        if bonus:
            self._give_item(bonus)
        if chest.gold:
            gold = self.player.gain_gold(chest.gold)
            self._sfx("gold", 0.85)
        else:
            gold = 0
        if self.player.ration_stock > 0:
            # Eldugott elemózsia: something to eat beside the usual loot.
            self.player.ration_stock -= 1
            self._give_item("ration")
            self.log.add("Eldugott elemózsia: úti élelem a láda alján.", "loot")
        # The summary reports the real name of the loot; gear keeps its
        # identification state, consumables show their true name.
        def loot_label(item_key: str) -> str:
            if item_is_equipment(item_key):
                return item_display_name(item_key, self.player)
            return item_name(item_key)

        contents = ", ".join(loot_label(key) for key in chest.loot) or "nincs tárgy"
        self.log.add(f"Láda kinyitva: {contents}; +{gold} arany.", "loot")
        self.notify(f"Láda: {contents}; +{gold} arany")
        self.engine.add_floating(chest.x, chest.y - 20, "LÁDA", (232, 200, 128))

    def _auto_open_chests(self) -> None:
        """Open a chest when the hero steps onto the tile in front of it.

        Walking into the locked/diamond chest still only *warns* once: the
        chest waits for its key, but the hero never has to click it again after
        reaching it.
        """
        if self.player is None or self.level is None:
            return
        ptx, pty = int(self.player.x // TILE), int(self.player.y // TILE)
        for chest in list(self.level.chests):
            if chest.opened or getattr(chest, "consumed", False):
                continue
            ctx, cty = int(chest.x // TILE), int(chest.y // TILE)
            if abs(ctx - ptx) + abs(cty - pty) > 1:
                continue
            key_floor = int(getattr(chest, "key_floor", 0) or 0)
            golden = (getattr(chest, "mimic", False)
                      and getattr(chest, "golden_mimic", False))
            sealed = not golden and (
                (getattr(chest, "diamond_locked", False)
                 and self.player.item_count("diamond_key") <= 0) or (
                    getattr(chest, "locked", False)
                    and key_floor not in self.player.keys))
            if sealed:
                if not getattr(chest, "auto_warned", False):
                    chest.auto_warned = True
                    self._open_chest(chest)
                continue
            self._open_chest(chest)
            if chest.opened and not getattr(chest, "consumed", False):
                # The hero stops in front of the chest he just opened, but a
                # chest opened in passing must not cancel an order aimed at
                # another one further along the path.
                pending = self.pending_interaction
                if pending is None or pending[1] is chest:
                    self._clear_path()

    @staticmethod
    def _polished(key: str) -> str:
        """Gear out of a golden stomach: curse gone, one level higher."""
        if not item_is_equipment(key) or is_thrown_weapon(key):
            return key
        clean = with_curse(key, 0)
        return upgraded_key(clean, split_upgrade(clean)[1] + 1)

    def _spawn_mimic(self, chest) -> None:
        """The chest was a Mimic: it rises exactly where the chest stood.

        ``chest.global_position`` is used verbatim (no ground snapping), so the
        creature appears on the chest's own tile instead of beside it.  It is a
        floor-scaled bruiser and its stomach holds better loot than the chest
        would have handed over.  The ground-only rule stays intact: the Scroll
        of Upgrade and the Potion of Strength never spawn in a Mimic.
        """
        from game.data.bestiary import make_mimic
        from game.data.items import GEAR_POOLS, gear_drop, tag_found
        from game.data.wands import roll_wand
        x, y = chest.global_position
        rank = chest.rank
        mimic = make_mimic(x, y, self.floor, rank)
        mimic.uid = self.level.next_uid
        self.level.next_uid += 1
        mimic.home = (x, y)
        mimic.z = 0.0
        dx, dy = self.player.x - x, self.player.y - y
        length = math.hypot(dx, dy) or 1.0
        mimic.facing = (dx / length, dy / length)
        pool = GEAR_POOLS.get(self.level.zone.key, GEAR_POOLS["sewers"])
        rng = self.engine.rng
        if rank:
            # Sealed chests hide the better hoards: clean, upgraded gear.
            extra = tag_found(upgraded_key(split_upgrade(rng.choice(pool))[0],
                                           rng.randint(rank, rank + 1)), rng)
        else:
            extra = gear_drop(pool[self.floor % len(pool)], rng, self.floor)
        ground_only = ("upgrade_scroll", "strength_potion")
        mimic.mimic_loot = [key for key in list(chest.loot)
                            if key not in ground_only]
        if rank:
            # What it swallowed comes out polished: no curse, one level better.
            mimic.mimic_loot = [self._polished(key) for key in mimic.mimic_loot]
        mimic.mimic_loot += [extra, "greater_heal", "antidote"]
        if rank:
            mimic.mimic_loot.append(rng.choice(("enchantment", "psionic_blast",
                                                "teleportation", "recharging")))
        if rank == 2:
            mimic.mimic_loot += [roll_wand(rng), "experience"]
        mimic.gold = max(20, int(chest.gold) * (2 + rank) + self.floor * (4 + 4 * rank))
        # The chest is gone: the creature *is* the chest from now on, so no open
        # wooden box is left under the mimic's feet.
        chest.consumed = True
        chest.loot = []
        golden = bool(getattr(chest, "golden_mimic", False))
        mimic.golden_mimic = golden
        self.level.entities.append(mimic)
        if rank == 2:
            self.log.add("Gyémánt Mimic - a legerősebb, a legjobb zsákmánnyal!", "boss")
            self.notify("GYÉMÁNT MIMIC - öld meg!")
        elif golden or rank:
            self.log.add("Arany Mimic - erős, de egyedi zsákmányt rejt!", "boss")
            self.notify("ARANY MIMIC - öld meg!")
        else:
            self.log.add("Mimic - öld meg, jobb zsákmány!", "boss")
            self.notify("MIMIC - öld meg!")
        self.engine.add_floating(chest.x, chest.y - 26, "MIMIC!", (214, 96, 74))

    def _disturb_bones(self, pile) -> None:
        if pile.disturbed:
            return
        pile.disturbed = True
        self._sfx("bones", 0.9)
        if getattr(pile, "special_key", None):
            self._give_item(pile.special_key)
        if pile.gold:
            pile.gold = self.player.gain_gold(pile.gold)
            self._sfx("gold", 0.8)
        roll = self.engine.rng.random()
        if roll < 0.18:
            wraith = self.engine.spawn_near("wraith", pile.x, pile.y, 1.6,
                                            force_in_fov=True)
            self.log.add("Szellem a kupacból!", "boss")
            self.engine.add_floating(pile.x, pile.y - 20, "SZELLEM!", (200, 180, 240))
            if wraith is not None:
                wraith.aggro_range = 12.0
        else:
            self.log.add(f"A kupac átkutatva: {pile.gold} arany.", "loot")
            self.engine.add_floating(pile.x, pile.y - 20, "ÁTKUTATVA", (210, 200, 170))

    def _open_backpack(self, backpack) -> None:
        """Collect the Ankh's green rucksack: every lost item comes back."""
        if getattr(backpack, "opened", False):
            return
        backpack.opened = True
        self._sfx("item_pickup", 0.8)
        for key in list(backpack.items):
            self._give_item(key)
        if backpack.gold:
            self.player.gold += backpack.gold
            self._sfx("gold", 0.8)
        count = len(backpack.items)
        backpack.items = []
        self.log.add(f"Zöld hátizsák: {count} tárgy, {backpack.gold} arany.", "loot")
        self.notify(f"Zöld hátizsák: {count} tárgy")
        self.engine.add_floating(backpack.x, backpack.y - 24, "HÁTIZSÁK",
                                 (128, 206, 118))

    def _pickup_item(self, item, allow_dropped: bool = False) -> bool:
        if item not in self.level.items:
            return False
        if getattr(item, "dropped", False) and not allow_dropped:
            self.notify("Eldobott tárgy: F = felvétel.")
            return False
        if item.key == amulet.KEY:
            return self._take_amulet(item)
        label = item_display_name(item.key, self.player)
        self._give_item(item.key)
        self.level.items.remove(item)
        self.log.add(f"Felvéve: {label}.", "loot")
        return True

    def _inventory_hover_row(self):
        """Return the inventory row under the cursor from the last HUD draw."""
        for row in self.hud.inventory_rows:
            rect, kind, key, _name = row
            if rect.collidepoint(self.mouse_pos):
                return kind, key
        return None

    def _inventory_pointer_down(self, pos, button: int = 1) -> bool:
        """Start a drag, slot drag or model rotation; False lets a click run."""
        if not self.show_inventory or self.player is None:
            return False
        hud = self.hud
        if hud.inventory_model_rect.collidepoint(pos):
            self._inv_ptr = {"button": button, "origin": pos, "pos": pos,
                             "mode": "rotate"}
            return True
        slot = hud.inventory_slot_at(pos)
        if slot is not None:
            key = equipped_key_for_slot(self.player, slot)
            self._inv_ptr = {
                "button": button, "origin": pos, "pos": pos,
                "mode": "pending", "source": "slot", "slot": slot,
                "kind": equipment_slot_kind(key) if key else None,
                "key": key,
            }
            return True
        row = hud.inventory_row_at(pos)
        source, kind, key, item = "grid", *(row or (None, None)), None
        if row is None:
            place, item = hud.inventory_quick_at(pos), hud.inventory_ground_at(pos)
            if item is not None:
                source, key = "ground", item.key
            elif place is not None and place[2] and self.player.item_count(place[2]) > 0:
                source, key = place[0], place[2]
        if key is None:
            return False
        self._inv_ptr = {
            "button": button, "origin": pos, "pos": pos,
            "mode": "pending", "source": source, "slot": None,
            "kind": kind or examine_kind(key), "key": key, "item": item,
        }
        return True

    def _inventory_pointer_move(self, pos) -> None:
        ptr = self._inv_ptr
        if ptr is None:
            return
        dx = pos[0] - ptr["pos"][0]
        if ptr["mode"] == "rotate":
            self.hud.inventory_yaw = (self.hud.inventory_yaw
                                      + dx * 0.012) % math.tau
        elif ptr["mode"] == "pending":
            ox, oy = ptr["origin"]
            if math.hypot(pos[0] - ox, pos[1] - oy) >= 6.0:
                ptr["mode"] = "item"
        ptr["pos"] = pos

    def _inventory_pointer_up(self, pos, button: int) -> None:
        ptr = self._inv_ptr
        self._inv_ptr = None
        if ptr is None or button != ptr.get("button"):
            return
        mode = ptr.get("mode")
        if mode == "rotate":
            return
        if mode == "item":
            self._inventory_drop(ptr, pos)
            return
        # A press that never moved is a normal inventory click.
        self._on_click(pos, button)

    # -- one handler for every "from here to there" of the inventory ------
    GROUND_REACH = 2.0

    def items_at_feet(self) -> list:
        """Loose things within two tiles, the nearest first."""
        if self.level is None or self.player is None:
            return []
        reach, near = self.GROUND_REACH * TILE, []
        for item in self.level.items:
            gap = math.hypot(item.x - self.player.x, item.y - self.player.y)
            if gap <= reach and item.key != amulet.KEY \
                    and self.level.has_los((self.player.x, self.player.y), (item.x, item.y)):
                near.append((gap, len(near), item))
        return [item for _gap, _tie, item in sorted(near)[:8]]

    def inventory_figure_takes(self, key: str) -> bool:
        """Can this be put on, eaten or drunk by dropping it on the hero?"""
        if equipment_slot_kind(key):
            return not self.player.equip_block_reason(key)
        return is_potion(key) or getattr(CONSUMABLES.get(key), "kind", "") == "food"

    @staticmethod
    def quick_item_takes(key: str) -> bool:
        return split_upgrade(key)[0] in CONSUMABLES and not is_jewel(key) and key != amulet.KEY

    def _inventory_drop(self, ptr: dict, pos) -> None:
        """Let go of a dragged item: find out what lies under the cursor."""
        hud, key, source = self.hud, ptr["key"], ptr["source"]
        slot, place = hud.inventory_slot_at(pos), hud.inventory_quick_at(pos)
        reserved = next((name for rect, name in hud.inventory_reserved if rect.collidepoint(pos)), None)
        if source == "slot":
            if slot is not None and slot != ptr["slot"]:
                if slot in RINGS and ptr["slot"] in RINGS:
                    jewels.swap_rings(self.player)
                    self._sfx("item_pickup", 0.6)
                else:
                    self._inventory_refuse(slot, key)
            elif hud.inventory_grid_rect.collidepoint(pos):
                self._inventory_unequip_slot(ptr["slot"])
            elif GROUND_AREA.collidepoint(pos):
                self._drop_item(examine_kind(key), key)
            return
        to_ground = GROUND_AREA.collidepoint(pos)
        if source == "ground":
            if to_ground or ptr["item"] not in self.level.items:
                return
            if not self._pickup_item(ptr["item"], allow_dropped=True):
                return
        if slot is not None:
            self._inventory_drop_on_slot(slot, ptr.get("kind"), key)
        elif reserved is not None:
            self.notify(f"{RESERVED_SLOTS[reserved]}: ilyen felszerelés még nincs.")
        elif place is not None:
            self._inventory_drop_on_quick(place, key)
        elif hud.inventory_model_rect.collidepoint(pos):
            if equipment_slot_kind(key):
                self._equip_from_backpack(key)
            elif self.inventory_figure_takes(key):
                self._use_item(key)
            else:
                self.notify(f"{item_display_name(key, self.player)}: ezt nem lehet felvenni.")
        elif to_ground:
            self._drop_item(examine_kind(key), key)

    def _inventory_drop_on_quick(self, place, key: str) -> None:
        name, index, _there = place
        player, weapon = self.player, equipment_slot_kind(key) == "weapon"
        if name == "quick_item":
            if self.quick_item_takes(key) and player.set_quick_slot(index, key):
                self._sfx("item_pickup", 0.6)
                self.notify(f"{index + 1}. gyorshely: {item_display_name(key, player)}")
            else:
                self.notify(f"{item_display_name(key, player)} nem tehető gyorshelyre.")
        elif not weapon or is_thrown_weapon(key) != (name == "quiver"):
            self.notify("A tegezbe dobófegyver való." if name == "quiver"
                        else "Ide közelharci fegyver vagy íj való.")
        elif key in player.weapons:
            shown = quiver(player) if name == "quiver" else quick_weapons(player)
            player.weapons.remove(key)
            others = [other for other in shown if other != key]
            at = player.weapons.index(others[index]) if index < len(others) else len(player.weapons)
            player.weapons.insert(at, key)
            self._sfx("item_pickup", 0.6)

    def _click_inventory_place(self, pos, button: int) -> bool:
        """A plain click on the quiver, a quick place, the ground or a spare slot."""
        hud = self.hud
        item, place = hud.inventory_ground_at(pos), hud.inventory_quick_at(pos)
        reserved = next((name for rect, name in hud.inventory_reserved if rect.collidepoint(pos)), None)
        examine = button == 2 or (button == 1 and pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if item is not None:
            self._pickup_item(item, allow_dropped=True)
        elif reserved is not None:
            self.notify(f"{RESERVED_SLOTS[reserved]}: ilyen felszerelés még nincs.")
        elif place is None:
            return False
        elif place[2] and self.player.item_count(place[2]) > 0:
            if examine:
                self.examine_item(examine_kind(place[2]), place[2])
            elif place[0] == "quick_item":
                self._use_item(place[2])
            else:
                self._equip_from_backpack(place[2])
        return True

    def _inventory_refuse(self, slot: str, key: str) -> None:
        self.notify(f"{item_display_name(key, self.player)} nem tehető ide: {SLOT_DISPLAY_NAMES.get(slot, slot)}.")

    def _inventory_drop_on_slot(self, slot: str, kind, key) -> bool:
        """Drag-and-drop from the backpack grid onto one equip slot."""
        player = self.player
        if player is None or not key:
            return False
        if slot_allows_item(player, slot, kind, key):
            return bool(self._equip_from_backpack(key, slot))
        if fits_slot(slot, key):
            reason = player.equip_block_reason(key)
            if reason:
                self.notify(reason)
                self.log.add(reason, "system")
                return False
        self._inventory_refuse(slot, key)
        return False

    def _inventory_unequip_slot(self, slot) -> bool:
        """Drag an optional clean shield or helmet back to the backpack."""
        player = self.player
        if player is None or not slot:
            return False
        key = equipped_key_for_slot(player, slot)
        if not key:
            return False
        if slot == "shield":
            stowed = player.stow_shield()
            if stowed is None:
                self.notify(player.last_equip_error or "A pajzs nem vehető le.")
                return False
            self._sfx("shield_off", 0.75)
            self.log.add(f"Levett pajzs: {item_display_name(stowed, player)}.",
                         "system")
            return True
        if slot == "helm":
            if is_cursed(key):
                reason = (f"{item_display_name(key, player)}: az átok nem engedi "
                          "levenni - előbb törd meg az átkot.")
                self.notify(reason)
                self.log.add(reason, "system")
                return False
            player.helm_key = None
            self._sfx("helm_off", 0.75)
            self.log.add(f"Levett sisak: {item_display_name(key, player)}.",
                         "system")
            return True
        if slot in FIELDS:
            if jewels.take_off(player, slot) is None:
                self.notify(player.last_equip_error)
                self.log.add(player.last_equip_error, "system")
                return False
            self._sfx("item_pickup", 0.6)
            self.log.add(f"Levetted: {item_display_name(key, player)}.", "system")
            return True
        if slot == "weapon":
            return self._lay_down_weapon()
        self.notify("Csere csak másik darabbal.")
        return False

    def _lay_down_weapon(self) -> bool:
        """The weapon goes into the backpack; the fists take over."""
        player = self.player
        key = player.empty_hands()
        if key is None:
            self.notify(player.last_equip_error)
            self.log.add(player.last_equip_error, "system")
            return False
        self._sfx("item_pickup", 0.6)
        low, high = dice_range(player.weapon.dice)
        self.log.add(f"Elraktad: {item_display_name(key, player)}. Puszta kézzel harcolsz.", "system")
        self.notify(f"Puszta kéz · sebzés {max(1, low + player.damage_bonus())}–{max(1, high + player.damage_bonus())}")
        return True

    def _equip_from_backpack(self, key: str, slot: str | None = None) -> bool:
        """Equip a piece and report whatever the game did on its own.

        A clean shield steps aside for a two-handed weapon, so the hero's
        model, AC and synergies update at once.  A cursed shield holds the
        grip shut: that case gets a popup next to the log line, because the
        click would otherwise look ignored.
        """
        player = self.player
        if player is None:
            return False
        if is_jewel(key):
            player.last_equip_error = player.last_equip_note = ""
            changed = jewels.put_on(player, key, slot)
        else:
            worn = player.armor_key
            changed = player.equip(key)
            if changed and crown.is_hero_armor(worn) and player.armor_key != worn:
                self._offer_crown_transfer(worn)
        if changed:
            base = split_upgrade(key)[0]
            if base in SHIELDS:
                self._sfx("shield_on", 0.85)
            elif base in ARMORS:
                self._sfx("helm_on" if is_helm(base) else "armor_on", 0.85)
            else:
                self._sfx("item_pickup", 0.7)
        if not changed:
            reason = player.last_equip_error
            self.notify(reason)
            self.log.add(reason, "system")
            base = split_upgrade(key)[0]
            if player.is_kensai and base in ARMORS:
                self.show_popup("Kensai", reason)
            elif (base in WEAPONS
                    and weapon_is_two_handed(key) and player.shield_key
                    and is_cursed(player.shield_key)):
                self.show_popup("Átkozott pajzs", reason)
            return False
        self.log.add(f"Felszerelve: {item_display_name(key, player)}.", "system")
        if player.last_equip_note:
            self.log.add(player.last_equip_note, "system")
            self.notify(player.last_equip_note)
        if is_cursed(key) and key not in self._cursed_announced:
            self._on_cursed_acquired(key)
        return True

    def _drop_hovered_item(self) -> bool:
        row = self._inventory_hover_row()
        if row is None:
            self.notify("Kurzor tárgyra, majd dobás gomb.")
            return False
        return self._drop_item(row[0], row[1])

    def _drop_item(self, kind: str, key: str) -> bool:
        """Drop one backpack copy onto the floor in front of the hero.

        The dropped object keeps its own 3D item model and can only be picked
        back up with the dedicated pickup key, never by walking over it.
        """
        player = self.player
        if player is None or self.level is None:
            return False
        count = player.item_count(key)
        if count <= 0:
            return False
        if key == "dew_vial":
            self.notify("A Harmatfiola nem dobható el.")
            return False
        if key == amulet.KEY:
            self.notify("Az Amulett nem ereszt: nem tudod eldobni.")
            self.log.add("Az Amulett visszaugrik a kezedbe.", "magic")
            return False
        worn_shield = kind == "shield" and key == player.shield_key
        worn_helm = kind == "helm" and key == player.helm_key
        equipped = ((kind == "weapon" and key == player.weapon_key)
                    or (kind == "armor" and key == player.armor_key)
                    or worn_shield or worn_helm)
        if is_ring(key) and is_cursed(key) and count <= jewels.worn_count(player, key):
            reason = f"{item_display_name(key, player)}: az átok nem engedi levenni - előbb törd meg."
            self.notify(reason)
            self.log.add(reason, "system")
            return False
        if equipped and count <= 1:
            if is_cursed(key):
                reason = (f"{item_display_name(key, player)}: az átok nem engedi "
                          "levenni és eldobni - előbb törd meg az átkot.")
                self.notify(reason)
                self.log.add(reason, "system")
                return False
            if kind == "weapon":
                player.weapon_key = None        # bare fists from here on
            elif not worn_shield and not worn_helm:
                # Body armour needs a replacement; everything else may go.
                self.notify("Az egyetlen felszerelt példány nem dobható el.")
                return False
            # A clean shield or helmet is taken off first, then dropped, so the
            # model, the AC and the synergies all follow it to the floor.
            if worn_shield:
                player.stow_shield()
                self._sfx("shield_off", 0.7)
            elif worn_helm:
                player.helm_key = None
                self._sfx("helm_off", 0.7)
        fx, fy = player.facing
        if fx == 0.0 and fy == 0.0:
            fx = 1.0
        spot = self.level.snap_to_floor(player.x + fx * TILE * 0.85,
                                        player.y + fy * TILE * 0.85, 8)
        if spot is None:
            spot = (player.x, player.y)
        if not player.remove_item(key):
            return False
        if kind in ("armor", "helm", "shield"):
            self._sfx({"armor": "armor_off", "helm": "helm_off",
                       "shield": "shield_off"}[kind], 0.65)
        else:
            self._sfx("item_pickup", 0.6)
        self.level.drop_item(key, item_category(key), spot[0], spot[1],
                             dropped=True)
        self.log.add(f"Eldobva: {item_display_name(key, self.player)} (F).", "loot")
        self.notify(f"Eldobva: {item_display_name(key, self.player)} · F: visszavétel")
        return True

    def _pickup_dropped_nearby(self) -> bool:
        """Dedicated pickup key: only ever targets items the player dropped."""
        if self.player is None or self.level is None:
            return False
        nearest = None
        best = 46.0
        for item in self.level.items:
            if not getattr(item, "dropped", False):
                continue
            distance = math.hypot(item.x - self.player.x, item.y - self.player.y)
            if distance <= best:
                nearest, best = item, distance
        if nearest is None:
            self.notify("Nincs eldobott tárgy a közelben.")
            return False
        return self._pickup_item(nearest, allow_dropped=True)

    def _hint_at_abyss(self) -> None:
        """Say once how the chest across the broken floor can be reached."""
        level, player = self.level, self.player
        room = level.special_rooms.get("weak_floor")
        if room is not None and not getattr(level, "abyss_hint", False) \
                and room.contains(int(player.x // TILE), int(player.y // TILE)):
            level.abyss_hint = True
            self.log.add("A láda a szakadék túloldalán áll. Valahol ezen a szinten van egy "
                         "levitáció itala: azzal át tudsz lebegni.", "system")

    def _update_well(self) -> None:
        """Healing well: full HP and every debuff washed away, once per floor."""
        level = self.level
        if level is None or self.player is None:
            return
        well = getattr(level, "well", None)
        if well is None or getattr(level, "well_used", False):
            return
        if math.hypot(self.player.x - well[0], self.player.y - well[1]) > TILE * 0.85:
            return
        level.well_used = True
        if level.well_kind == "wisdom":
            self._drink_wisdom(well)
            return
        self.player.hp = self.player.max_hp
        removed = self.player.purge_debuffs()
        self.player.stamina = float(self.player.max_stamina)
        self.player.stamina_exhausted = False
        self.log.add("Gyógyító kút: teljes HP, minden rossz hatás elmúlt.", "magic")
        detail = f" ({len(removed)} hatás megszűnt)" if removed else ""
        self.notify(f"Gyógyító kút: teljes gyógyulás{detail}")
        self.engine.add_floating(well[0], well[1] - 26, "MAX HP", (236, 96, 96))
        self.engine.spawn_heal_effect(self.player, 30)

    def _drink_wisdom(self, well) -> None:
        """Everything the hero carries is identified, every secret nearby shows."""
        player, level = self.player, self.level
        carried = [key for key in player.inventory if player.item_count(key) > 0]
        carried += [key for key in (player.weapon_key, player.armor_key, player.helm_key,
                                    player.shield_key) if key and key not in carried]
        fresh = [key for key in carried if player.reveal_item_metadata(key)]
        for trap in level.traps:
            if trap.armed:
                trap.revealed = True
        doors = len(level.secret_doors)
        level.open_secrets(list(level.secret_doors), self.engine)
        self._sfx("scan", 0.9)
        self.engine.add_fx("wave", well[0], well[1], 0.9, (96, 160, 246), radius=4.0,
                           calm=True)
        # The answer hangs over the hero's head for a while, then fades.
        self.engine.add_fx("question", player.x, player.y, 3.6, (72, 148, 255),
                           target=player)
        names = ", ".join(item_display_name(key, player) for key in fresh[:6])
        self.log.add(f"Azonosító kút: {len(fresh)} tárgy felismerve"
                     f"{': ' + names if names else ''}"
                     f"{' …' if len(fresh) > 6 else '.'}", "magic")
        self.log.add("A víz tükrében a szint minden rejtett csapdája"
                     f"{' és titkos ajtaja' if doors else ''} megmutatkozik.", "magic")

    # ------------------------------------------------------------------
    # Shop (floors 6, 11, 16, 21)
    # ------------------------------------------------------------------
    SHOP_INTERACT_RANGE = 1.7

    def _close_shop(self, log: bool = True) -> None:
        """Close the counter for real and keep it shut until the hero leaves.

        Without the dismissal flag the very next tick would reopen the window
        because the hero is still standing next to the keeper, which trapped
        the player in the dialogue.  The flag clears as soon as the hero walks
        out of the interaction radius, so coming back re-opens the shop.
        """
        self.shop_open = False
        self.shop_dismissed = True
        self.paused = False
        self.player.sprinting = False if self.player is not None else False
        if log:
            self.log.add("Kiléptél a boltos pultjától.", "system")

    def _update_shop(self, allow_auto: bool = True) -> None:
        """Walk up to the keeper: the buy/sell window pops up by itself."""
        level = self.level
        if level is None or self.player is None or not self.player.alive:
            return
        shop = getattr(level, "shop", None)
        if not shop:
            return
        self.mark_shop_wares_known()
        kx, ky = shop["keeper"]
        near = (math.hypot(self.player.x - kx, self.player.y - ky)
                <= TILE * self.SHOP_INTERACT_RANGE
                and self._shop_keeper_in_view())
        if not near:
            # Left the counter: the shop may greet the hero again next time.
            self.shop_dismissed = False
            if self.shop_open:
                self._close_shop(log=False)
            return
        if not allow_auto:
            # One-click-only mode (tests / explicit interaction): proximity
            # alone never pops up the counter.
            return
        if self.shop_open or self.shop_dismissed:
            return
        self._open_shop_counter()

    # ------------------------------------------------------------------
    # Developer command tab (0 key)
    # ------------------------------------------------------------------
    def open_console(self) -> None:
        """Show the bottom command tab and pause the dungeon behind it."""
        self._console_previous_pause = self.paused
        self.show_console = True
        self._console_opening = True        # until the opening key is let go
        self.paused = True
        self.console.buffer = ""
        self.console.history_index = -1
        self.console.output.clear()
        self.console.say("Írd be a parancsot. Súgó: help")

    def close_console(self) -> None:
        self.show_console = False
        self.paused = self._console_previous_pause

    def debug_dm300(self, action: str = "help") -> str:
        """Floor 15 ending-automation hook: phase, crystal or kill."""
        action = (action or "help").lower()
        if action in ("help", "?"):
            return ("dm300 phase | dm300 crystal | dm300 kill "
                    "(csak a 15. szinten, élő DM-300 ellen)")
        level = self.level
        engine = self.engine
        if self.floor != 15 or level is None or engine is None:
            return "A dm300 parancs csak a 15. szinten használható."
        boss = level.boss
        if (boss is None
                and getattr(level, "deferred_boss_key", None) == "dm300"):
            from game.bosses.dm300 import maybe_spawn_dm300
            boss = maybe_spawn_dm300(engine, force=True)
        if boss is None or getattr(boss, "boss_key", "") != "dm300":
            return "A dm300 parancs csak a 15. szinten használható."
        if not getattr(boss, "alive", False):
            return "DM-300 már halott."
        if not self._debug_wake_dm300(boss, engine):
            return "DM-300 nem ébreszthető."
        if action == "phase":
            return self._debug_dm300_phase(boss, engine)
        if action == "crystal":
            return self._debug_dm300_crystal(boss, engine)
        if action in ("kill", "slay"):
            steps = 0
            while boss.alive and steps < 24:
                if getattr(boss, "active_crystal", None) is not None:
                    self._debug_dm300_crystal(boss, engine)
                else:
                    engine.apply_damage(boss, 99999, "physical", self.player,
                                        show=False)
                    engine.update(0.05)
                steps += 1
            if boss.alive:
                return "DM-300 nem halt meg (varázspajzs?)."
            self.log.add("[debug] dm300 kill: DM-300 legyőzve; a halál-sorrend "
                        "indul (robbanás -> Boss Slain -> kapu).", "boss")
            return "DM-300 legyőzve - a zárókapu 10 csempén belül nyílik."
        return f"Ismeretlen dm300 parancs: {action}"

    def _debug_wake_dm300(self, boss, engine) -> bool:
        try:
            if getattr(boss, "dormant", False) or not getattr(
                    boss, "encounter_started", False):
                boss._wake(engine, boss.crystal_order[0])
                boss.dormant = False
            return True
        except Exception:
            return False

    def _debug_dm300_phase(self, boss, engine) -> str:
        if getattr(boss, "supercharged", False):
            return ("DM-300 túltöltött: előbb dm300 crystal, hogy a mag "
                    "sebezhető legyen.")
        index = min(int(getattr(boss, "supercharge_index", 0)),
                    len(boss.thresholds) - 1)
        threshold = int(boss.thresholds[index])
        amount = max(1, boss.hp - threshold)
        engine.apply_damage(boss, amount, "physical", self.player, show=False)
        engine.update(0.05)
        self.log.add(f"[debug] dm300 phase: HP {boss.hp}/{boss.max_hp}, "
                     f"szakasz {getattr(boss, 'phase', '?')}, "
                     f"túltöltött={getattr(boss, 'supercharged', False)}.",
                     "boss")
        return (f"DM-300 a következő fázisban: {boss.hp}/{boss.max_hp} HP, "
                f"túltöltött={getattr(boss, 'supercharged', False)}")

    def _debug_dm300_crystal(self, boss, engine) -> str:
        crystal = getattr(boss, "active_crystal", None)
        if crystal is None or not getattr(crystal, "alive", False):
            return "Nincs élő aktív kristály."
        tile = getattr(crystal, "tile", None)
        guard = 0
        while crystal.alive and guard < 12:
            engine.apply_damage(crystal, 99999, "physical", self.player,
                                show=False)
            engine.update(0.05)
            guard += 1
        self.log.add(f"[debug] dm300 crystal: aktív kristály {tile} "
                     f"elpusztítva; DM-300 HP {boss.hp}/{boss.max_hp}.",
                     "boss")
        return (f"Aktív kristály ({tile}) elpusztítva; DM-300 "
                f"{boss.hp}/{boss.max_hp} HP")

    def _console_key(self, key: int, char: str = "") -> None:
        console = self.console
        if key == pygame.K_0 and self._console_opening:
            # The opening key and its auto-repeat must not type a stray "0";
            # once it was let go it is a digit like the others (goto 10).
            return
        self._console_opening = False
        if key == pygame.K_ESCAPE:
            self.close_console()
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if not console.submit(self):
                # Only an empty (whitespace-trimmed) submit closes the tab.
                if self.show_console:
                    self.close_console()
            elif self.show_console:
                # A floor jump rebuilds the level; the tab stays open and
                # focused on the cleared input line.
                self.paused = True
                console.buffer = ""
                console.history_index = -1
            return
        if key == pygame.K_TAB:
            back = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
            console.complete(self.player, -1 if back else 1)
        elif key == pygame.K_PAGEUP:
            console.page(1)
        elif key == pygame.K_PAGEDOWN:
            console.page(-1)
        elif key == pygame.K_BACKSPACE:
            console.backspace()
        elif key == pygame.K_UP:
            console.previous()
        elif key == pygame.K_DOWN:
            console.next_history()
        elif char:
            console.type_char(char)

    def refresh_inventory_ui(self) -> None:
        """Drop cached inventory, doll and tooltip surfaces after ID changes."""
        hud = getattr(self, "hud", None)
        refresh = getattr(hud, "refresh_inventory", None)
        if callable(refresh):
            refresh()
        try:
            from game.render3d.preview import clear_preview_caches
            clear_preview_caches()
        except Exception:
            pass
        examiner = getattr(self, "examiner", None)
        if examiner is not None and getattr(examiner, "is_open", False):
            examiner.last_details = None
        player = getattr(self, "player", None)
        mark_shop = getattr(self, "mark_shop_wares_known", None)
        if player is not None and callable(mark_shop):
            mark_shop()

    def reveal_experienced(self) -> str:
        """Debug 'experienced' command: reveal every item and refresh the UI."""
        from game.core.dev_console import run_experienced
        return run_experienced(self)

    # ------------------------------------------------------------------
    # No-cooldown setting (command tab; the Dojo adds F5 and a button)
    # ------------------------------------------------------------------
    def _apply_no_cooldown(self) -> None:
        player = getattr(self, "player", None)
        engine = getattr(self, "engine", None)
        if player is not None:
            player.no_ability_cooldown = bool(self.no_ability_cooldown)
            if self.no_ability_cooldown:
                player.cooldowns.clear()
                player.attack_cooldown = 0.0
                player.use_cooldown = 0.0
        if engine is not None:
            engine.no_ability_cooldown = bool(self.no_ability_cooldown)
            engine.player = player

    def set_no_ability_cooldown(self, enabled: bool) -> bool:
        """Turn the no-cooldown switch on/off with immediate effect."""
        self.no_ability_cooldown = bool(enabled)
        self._apply_no_cooldown()
        state = "BE" if self.no_ability_cooldown else "KI"
        message = f"Nincs cooldown (Képességek): {state}"
        self.log.add(message, "system")
        self.notify(message)
        return self.no_ability_cooldown

    def toggle_no_ability_cooldown(self) -> bool:
        return self.set_no_ability_cooldown(not self.no_ability_cooldown)

    # ------------------------------------------------------------------
    # God Mode (typed cheat)
    # ------------------------------------------------------------------
    def _track_godmode_typing(self, key: int) -> None:
        """Keep the last few letters and toggle God Mode on GODMODE."""
        if not (pygame.K_a <= key <= pygame.K_z):
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                       pygame.K_ESCAPE):
                self._god_buffer = ""
            return
        self._god_buffer = (self._god_buffer + chr(key))[-16:]
        if self._god_buffer.endswith("godmode"):
            self._god_buffer = ""
            self._toggle_godmode()

    def _toggle_godmode(self) -> None:
        if self.floor_viewer:
            return
        self.godmode = not self.godmode
        player = self.player
        if player is not None:
            player.godmode = self.godmode
            if self.godmode:
                player.hp = player.max_hp
                player.stamina = float(player.max_stamina)
                player.stamina_exhausted = False
                player.stamina_delay = 0.0
                # God Mode also stops the hunger clock and grants the Ankh's
                # endless resurrection grace (traps remain lethal by design).
                player.hunger = 0.0
                player.starving_timer = 0.0
                player.identify_potion("heal_potion")
                self.log.add("God Mode be: nincs éhség, örök Ankh (csapdák ölnek).", "system")
                self.notify("God Mode aktiválva")
                self.engine.add_floating(player.x, player.y - 34, "GOD MODE",
                                         (255, 226, 132))
            else:
                self.log.add("God Mode kikapcsolva.", "system")
                self.notify("God Mode kikapcsolva")
                self.engine.add_floating(player.x, player.y - 34, "GOD MODE OFF",
                                         (200, 190, 170))

    def _shop_entry(self, index: int):
        shop = getattr(self.level, "shop", None) if self.level else None
        if not shop or not (0 <= index < len(shop["stock"])):
            return None
        return shop["stock"][index]

    def _shop_buy(self, index: int) -> bool:
        entry = self._shop_entry(index)
        if entry is None:
            return False
        if entry.get("display_key") and entry.get("sold_by_player"):
            # Buy back a second-hand item the hero sold to the keeper.
            key = entry["display_key"]
            price = int(entry.get("display_price") or 0)
            if price <= 0:
                price = int(item_buy_price(visible_key(key, self.player), self.floor))
            if self.player.gold < price:
                self.notify(f"Kevés arany: {price} kell.")
                self.log.add(f"A boltos fejet ráz: {price} arany kell.", "system")
                return False
            self.player.gold -= price
            self._give_item(key)
            entry.pop("display_key", None)
            entry.pop("display_price", None)
            entry["sold_by_player"] = False
            entry["cursed"] = False
            self._sfx("gold", 0.95)
            self.log.add(f"Visszavásárolva: {item_display_name(key, self.player)} "
                         f"({f'{price} arany' if price > 0 else 'ingyen'}).", "loot")
            self.notify(f"Visszavásárolva: {item_display_name(key, self.player)}")
            return True
        if entry.get("sold"):
            return False
        key = entry["key"]
        # Defensive rule: the keeper never sells a cursed generated ware.
        if is_cursed(key):
            self.notify("A boltos nem árul átkozott tárgyat.")
            return False
        price = int(entry["price"])
        if self.player.gold < price:
            self.notify(f"Kevés arany: {price} kell.")
            self.log.add(f"A boltos fejet ráz: {price} arany kell.", "system")
            return False
        self.player.gold -= price
        entry["sold"] = True
        # Wares bought from the merchant are known from the start.
        self.player.mark_gear_known(key)
        self._give_item(key)
        self._sfx("gold", 0.95)
        self.log.add(f"Megvásárolva: {item_display_name(key, self.player)} "
                     f"({f'{price} arany' if price > 0 else 'ingyen'}).", "loot")
        self.notify(f"Megvásárolva: {item_display_name(key, self.player)}")
        return True

    def _shop_sell_price(self, key: str) -> int:
        # He pays for what the hero knows about it: a price must not betray a
        # hidden level or a curse.
        return item_sell_price(visible_key(key, self.player), self.floor)

    def _shop_sell(self, key: str) -> bool:
        player = self.player
        count = player.item_count(key)
        if count <= 0:
            return False
        equipped = ((key == player.weapon_key and player.item_count(key) <= 1)
                    or (key == player.armor_key and player.item_count(key) <= 1)
                    or (key == player.shield_key and player.item_count(key) <= 1))
        if equipped:
            self.notify("A viselt felszerelés egyetlen példánya nem adható el.")
            return False
        if key == skull_key.KEY:
            self.notify("Ezt a kulcsot a boltos nem veszi meg.")
            return False
        if key == crown.KEY or crown.is_hero_armor(key):
            self.notify("A boltos mélyen meghajol: ezt nem meri megvenni.")
            return False
        if key == amulet.KEY:
            self.notify("A boltos hátrahőköl: az Amulettet nem veszi meg.")
            return False
        price = self._shop_sell_price(key)
        if not player.remove_item(key):
            return False
        player.gold += price
        self._sfx("gold", 0.95)
        # Put the sold ware into the keeper's second-hand stock.  It keeps its
        # sold_by_player / cursed flags so it never mixes with generated loot.
        # Prefer a pedestal emptied by a purchase; if there is none, add a
        # virtual stock entry that only lives in the paged shop grid.
        shop = getattr(self.level, "shop", None)
        if shop:
            stock = shop.setdefault("stock", [])
            buyback_price = int(item_buy_price(visible_key(key, player), self.floor))
            target = None
            for entry in stock:
                if entry.get("sold") and not entry.get("display_key"):
                    target = entry
                    break
            if target is None:
                target = {
                    "key": key,
                    "price": buyback_price,
                    "sold": True,
                    "cursed": False,
                    "sold_by_player": False,
                    "x": None,
                    "y": None,
                }
                stock.append(target)
            target["display_key"] = key
            target["display_price"] = buyback_price
            target["sold_by_player"] = True
            target["cursed"] = bool(is_cursed(visible_key(key, player)))
        self.log.add(f"Eladva: {item_display_name(key, self.player)} "
                     f"(+{price} arany).", "loot")
        self.notify(f"Eladva: {item_display_name(key, self.player)} (+{price} arany)")
        return True

    def _update_hunger(self, dt: float) -> None:
        player = self.player
        if player is None:
            return
        previous = player.hunger_state
        damage = player.tick_hunger(dt)
        # Hunger regeneration draws the same red '+' motes as a potion.
        for healed in player.regen_heal_events:
            self.engine.spawn_heal_effect(player, healed)
        player.regen_heal_events.clear()
        if player.hunger_state != previous:
            if player.hunger_state == "hungry":
                self.log.add("Éhes vagy - egyél.",
                             "system")
                self.notify("Éhes vagy - egyél valamit.")
            elif player.hunger_state == "starving":
                self.log.add("ÉHEZÉS! 15-20 mp-enként -1 HP.", "damage")
                self.notify("ÉHEZŐ - egyél valamit!")
        if damage:
            self.engine.apply_damage(player, damage, "hunger", None,
                                     category="damage")
            self.log.add(f"Éhezés: {damage} sebzés ({player.hp}/{player.max_hp} HP).",
                         "damage")

    def examine_item(self, kind: str | None, key: str) -> None:
        """Open the fullscreen item sheet for a backpack/counter item."""
        if self.player is None or self.state != "playing":
            return
        if self.player.item_count(key) <= 0:
            # Shop wares (and player resales) are examinable without owning one.
            shop = getattr(self.level, "shop", None) if self.level else None
            offered = False
            if shop:
                for entry in shop.get("stock", ()):
                    if entry.get("display_key") == key:
                        offered = True
                        break
                    if not entry.get("sold") and entry.get("key") == key:
                        offered = True
                        break
            if not offered:
                return
        self.examiner.open(kind, key)

    def _give_item(self, key: str) -> None:
        """Pick up an item into the backpack.  Gear is never auto-equipped.

        A new weapon or armour piece keeps the current equipment untouched and
        waits in the backpack until the player selects it in the inventory, so
        a better (or worse) drop can never silently replace the hero's kit.
        """
        if key == "diamond_key":
            self._sfx("key", 0.85)
            self.player.add_item(key)
            self.log.add("Gyémántkulcs került a hátizsákba.", "loot")
            self.notify("Gyémántkulcs felvéve")
            self.engine.add_floating(self.player.x, self.player.y - 26,
                                     "GYÉM\u00c1NTKULCS", (186, 236, 250))
            return
        if key == skull_key.KEY:
            self._sfx("key", 0.85)
            self.player.add_item(key)
            self.log.add("Szintkulcs került a hátizsákba.", "loot")
            self.notify("Szintkulcs felvéve")
            self.engine.add_floating(self.player.x, self.player.y - 26,
                                     "SZINTKULCS", (214, 160, 98))
            return
        if key == "floor_key":
            # The key is remembered by floor, so it only opens this floor's
            # locked chest and nothing on the floors above or below.
            self._sfx("key", 0.85)
            self.player.add_item(key)
            self.player.keys.add(int(self.floor))
            self.log.add("Egy aranykulcs került a hátizsákba.", "loot")
            self.notify("Aranykulcs felvéve")
            self.engine.add_floating(self.player.x, self.player.y - 26,
                                     "KULCS", (226, 194, 98))
            return
        if key == "dew_vial":
            self._sfx("item_pickup", 0.75)
            self.player.add_item(key)
            self.log.add("Harmatfiola került a hátizsákba.", "loot")
            self.notify("Harmatfiola felvéve")
            return
        if key == "ankh":
            self.player.add_item(key)
            self.log.add("Ankh a hátizsákban: egyszer feltámaszt.", "loot")
            self.notify("Ankh felvéve.")
            self.engine.add_floating(self.player.x, self.player.y - 26,
                                     "ANKH", (255, 226, 132))
            return
        category = item_category(key)
        # Picking something up rings the pickup chime.  The read and drink
        # sounds stay for actually reading a scroll or drinking a potion.
        if category in ("weapon", "armor", "shield", "helm"):
            self._sfx("item_pickup", 0.75)
        else:
            self._sfx("item_pickup", 0.7)
        label = item_display_name(key, self.player)
        self.player.add_item(key)
        # Pickup is always neutral: it never reveals curse or cleanliness and
        # never marks the piece as seen.  Identification happens on equip or
        # through the normal identification rules.
        self.log.add(f"Hátizsákba került: {label} "
                     f"(x{self.player.item_count(key)}).", "loot")
        if category in ("weapon", "armor", "shield", "helm"):
            self.notify(f"Hátizsákba került: {label}")

    def _on_cursed_acquired(self, key: str) -> None:
        """A cursed piece clamps onto the hero: smoke, title, flavour line."""
        if self.player is None or self.engine is None:
            return
        base = split_upgrade(key)[0]
        if base in ARMORS:
            kind, flavour = "PÁNCÉL", "rád feszül"
        elif base in SHIELDS:
            kind, flavour = "PÁNCÉL", "karodra forr"
        else:
            kind, flavour = "FEGYVER", "kezedbe tapad"
        name = item_base_name(key)
        self._cursed_announced.add(key)
        self.log.add(f"ÁTKOZOTT {kind}: {name} {flavour}.", "damage")
        self.log.add("Fekete füst: átok a felszerelésen.", "magic")
        self.notify(f"ÁTKOZOTT {kind}: {name} - {flavour}")
        self.engine.spawn_curse_smoke(self.player, "in", life=1.8)
        self.engine.add_floating(self.player.x, self.player.y - 38,
                                 f"ÁTKOZOTT {kind}", (214, 62, 62))

    def _attack_with_f(self) -> bool:
        """F attacks the hovered/nearest visible enemy; chasms are irrelevant."""
        if self.player is None or self.level is None or self.engine is None:
            return False
        target = self.hover_target
        if target is not None and (not target.alive
                                   or not self._enemy_visible(target)):
            target = None
        if target is None:
            target = self.engine.nearest_enemy(self.player.x, self.player.y, 6 * TILE)
            if target is not None and not self._enemy_visible(target):
                target = None
        if target is None:
            return False
        world = (target.x, target.y)
        if self.paused:
            self.queued_orders.append(("attack", target, world))
        elif self._can_strike(target, self.player.attack_style()):
            self._order_or_attack(target, world)
        else:
            self._set_path((target.x, target.y), ("enemy", target), world)
        return True

    def _interact_nearby(self) -> None:
        player = self.player
        for chest in self.level.chests:
            if not chest.opened and math.hypot(chest.x - player.x, chest.y - player.y) < 52:
                self._open_chest(chest)
                return
        for pile in self.level.bone_piles:
            if not pile.disturbed and math.hypot(pile.x - player.x, pile.y - player.y) < 52:
                self._disturb_bones(pile)
                return
        for backpack in getattr(self.level, "backpacks", ()):
            if not backpack.opened and math.hypot(backpack.x - player.x,
                                                 backpack.y - player.y) < 52:
                self._open_backpack(backpack)
                return
        if self._pot_nearby() is not None:
            self._open_alchemy()
            return
        for item in list(self.level.items):
            if math.hypot(item.x - player.x, item.y - player.y) < 42:
                self._pickup_item(item)
                return
        if self._toggle_nearby_door():
            return
        if not self.engine.destroy_corpse():
            self._search()

    SEARCH_SECONDS = 2.0
    SEARCH_HUNGER = 6.0

    def _search(self) -> bool:
        """Look the surroundings over: two seconds, and it makes hungry."""
        player = self.player
        if player is None or self.level is None or self.state != "playing" \
                or player.statuses.stunned or player.pending is not None:
            return False
        if self.engine.time < self._search_ready:
            return False
        from game.core.traps import sight_range
        self._search_ready = self.engine.time + self.SEARCH_SECONDS
        self._clear_path()
        if not getattr(player, "godmode", False):
            player.hunger += self.SEARCH_HUNGER
        self.engine.add_fx("wave", player.x, player.y, 0.7, (232, 214, 150),
                           radius=sight_range(player) + 0.6, calm=True)
        self._sfx("scan", 0.7)
        if self.level.search(self.engine):
            return True
        self.engine.add_floating(player.x, player.y - 30, "SEMMI", (190, 180, 156))
        self.log.add("Körülnézel, de nincs itt semmi rejtett.", "system")
        return True

    def _open_almanac(self) -> None:
        if self.almanac_open or self.player is None or self.state != "playing":
            return
        self.almanac.note(self.player, self.floor)
        self._almanac_previous_pause = self.paused
        self.almanac_open = True
        self.almanac_scroll = 0
        self.paused = True
        self._sfx("ui_page", 0.6)

    def _close_almanac(self) -> None:
        self.almanac_open = False
        self.paused = self._almanac_previous_pause

    def _click_almanac(self, pos) -> None:
        for rect, (kind, value) in self.hud.almanac_rects:
            if rect.collidepoint(pos):
                self._sfx("ui_click", 0.5)
                if kind == "close":
                    self._close_almanac()
                elif value != self.almanac_page:
                    self.almanac_page, self.almanac_scroll = value, 0
                return

    def _update_almanac(self, dt: float) -> None:
        """Write new finds down; a finished page deserves a word."""
        self._almanac_timer += dt
        if self._almanac_timer < CHECK_SECONDS or self.player is None \
                or not self.player.alive:
            return
        self._almanac_timer = 0.0
        self._almanac_news += self.almanac.note(self.player, self.floor)
        if self._almanac_news and not self.modal_active():
            page = self._almanac_news.pop(0)
            title, text = COMPLETE[page]
            self._sfx("mastery", 0.9)
            self.log.add(f"Almanach: {TITLES[page].lower()} lapja betelt!", "loot")
            self.show_popup(title, text)

    def _bolt_nearby_door(self) -> None:
        """Bolt or unbolt the nearest door (B or Ctrl+Q)."""
        if self.paused or self.player is None or not self.player.alive or self._scene_running():
            return
        message = bolts.toggle(self.engine)
        if message is None:
            self.notify("Nincs ajtó a közeledben.")
        elif message:
            self.notify(message)
        else:
            self._clear_path()

    def _toggle_nearby_door(self) -> bool:
        """Open or close the wooden door within reach (Ctrl).

        Doors stay on the map in both states: closing one again blocks the
        line of sight behind it, exactly like a door that was never opened.
        You cannot shut a door on the tile you are standing on.
        """
        from game.core.world import DOOR
        level, player = self.level, self.player
        if level is None or player is None:
            return False
        ptx, pty = int(player.x // TILE), int(player.y // TILE)
        best = None
        best_distance = TILE * 1.9
        for ty in range(pty - 2, pty + 3):
            for tx in range(ptx - 2, ptx + 3):
                if level.tile(tx, ty) != DOOR:
                    continue
                distance = math.hypot((tx + 0.5) * TILE - player.x,
                                      (ty + 0.5) * TILE - player.y)
                if distance <= best_distance:
                    best, best_distance = (tx, ty), distance
        if best is None:
            return False
        if best in level.bolts:
            bolts.toggle(self.engine)           # E draws the bolt and opens
            return True
        if best in level.opened_doors:
            if best == (ptx, pty):
                self.notify("Nem csukhatod be magadra az ajtót - lépj ki előbb.")
                return True
            level.opened_doors.discard(best)
            self._sfx("door_close", 0.85)
            level.update_fov(player.x, player.y, force=True)
            self.log.add("Ajtó zárva.",
                         "system")
            self.engine.add_floating((best[0] + 0.5) * TILE,
                                     (best[1] + 0.5) * TILE - 20, "CSUKVA",
                                     (206, 178, 120))
        else:
            level.open_door(*best)
            self._sfx("door_open", 0.85)
            level.update_fov(player.x, player.y, force=True)
            self.log.add("Az ajtó kinyílik.", "system")
            self.engine.add_floating((best[0] + 0.5) * TILE,
                                     (best[1] + 0.5) * TILE - 20, "NYITVA",
                                     (206, 178, 120))
        return True

    # ------------------------------------------------------------------
    def _use_stairs(self, direction: str) -> None:
        if direction == "down":
            if self.level.boss_alive() and not self.floor_viewer:
                self.show_popup("A lejárat zárva",
                                "Amíg a főellenség él, a lejárat mágikusan lezárt.")
                return
            if skull_key.bars_exit(self.level, self.player) and not self.floor_viewer:
                self.show_popup("A lejárat zárva", "A rács nem enged. Kulcs kell hozzá.")
                return
            skull_key.open_exit(self.engine)
            if self.floor >= amulet.HALL:
                return
            self.log.add(f"Lejártál a {self.floor + 1}. szintre.", "system")
            first = not self._floor_known(self.floor + 1)
            self.load_floor(self.floor + 1)
            self._sfx("descend", 0.8)
            self._start_transition("descend", first)
            return

        if self.floor == 1:
            if self.floor_viewer:
                # The viewer never ends the run: the surface gate is a no-op.
                self.notify("NewFloorViewer: az 1. szint a legfelső szint.")
                return
            if not self.final_boss_defeated:
                self.show_popup(
                    "A felfelé vezető út zárva",
                    "Amíg a főellenség él, nem lehet felmenni. "
                    "Yog-Dzewa szeme tartja a kaput.")
                return
            self.log.add("A kapu kinyílt - feljutottál a felszínre!", "system")
            if self.player.item_count(amulet.KEY) > 0:
                self._begin_ending()
                return
            self.state = "escaped"
            self._play_finale()
            self.paused = False
            return
        amulet.leave_upwards(self.engine, self.floor)
        self.log.add(f"Felmentél a {self.floor - 1}. szintre.", "system")
        self.load_floor(self.floor - 1)
        self._start_transition("ascend")
        # Arrive beside the down-stairs, not on top of them.
        sx, sy = self.level.landing or self.level.stairs
        for ox, oy in ((0, 0),) if self.level.landing else ((TILE, 0), (-TILE, 0), (0, TILE), (0, -TILE)):
            if self.level.can_stand(sx + ox, sy + oy, self.player.radius):
                self.player.x, self.player.y = sx + ox, sy + oy
                break
        self.level.update_fov(self.player.x, self.player.y, force=True)
        self.renderer.focus(self.player)
        self._transition_cooldown = 1.2

    def show_popup(self, title: str, text: str) -> None:
        self._popup_previous_pause = self.paused
        self._popup_handler = None
        self.popup = {"title": title, "text": text}
        self.paused = True

    def show_choice_popup(self, title: str, text: str, options,
                          handler=None) -> None:
        """A modal question with clickable answers (Igen / Mégse)."""
        if self.popup is not None:
            return
        self._popup_previous_pause = self.paused
        self._popup_handler = handler
        self.popup = {"title": title, "text": text,
                      "buttons": list(options)}
        self.paused = True

    def _popup_choice(self, action: str) -> None:
        handler = self._popup_handler
        self.popup = None
        self._popup_handler = None
        self.paused = getattr(self, "_popup_previous_pause", False)
        if callable(handler):
            handler(action)

    def close_popup(self) -> None:
        self.popup = None
        self._popup_handler = None
        self.paused = getattr(self, "_popup_previous_pause", False)

    # ------------------------------------------------------------------
    # Interactive regional signs: a sign is read by clicking on it
    # ------------------------------------------------------------------
    def open_sign(self, sign: dict) -> None:
        """Open the tip panel of a sign and freeze the hero behind it.

        The click also switches the sign's star swarm off at once (see
        ``SignPopup.open``): no star stays around a sign that was read.
        """
        if self.state != "playing" or self.level is None:
            return
        if self.sign_popup.is_open:
            return
        self.sign_popup.open(sign, self.level.zone.key)
        if self.player is not None:
            self.player.moving = False
            self.player.sprinting = False
        self._clear_path()

    def close_sign_popup(self) -> None:
        """Close the tip panel; input returns at once."""
        self.sign_popup.close()

    def _sign_at(self, pos):
        """Visible sign under the cursor, or None.

        The hit zone covers the board itself and the eight tiles around the
        sign.  A sign hidden by the fog of war (not visible in the FOV) can
        never be clicked.
        """
        if self.level is None or self.mode != "playing":
            return None
        canvas_pos = self._canvas_from_ui(pos)
        if canvas_pos[1] >= self.view_h:
            return None
        signs = getattr(self.level, "signs", None) or ()
        if not signs:
            return None
        camera = self.renderer.camera
        scale = max(0.001, camera.render_scale)
        # World tile under the cursor (the board and its neighbour tiles).
        world = self._world_at(pos)
        tile = None
        if world is not None:
            tile = (int(world[0] // TILE), int(world[1] // TILE))
            if not self.level.is_visible_px(world[0], world[1]):
                tile = None
        for sign in signs:
            try:
                if not self.level.is_visible_px(sign["ax"] * TILE,
                                               sign["ay"] * TILE):
                    continue
            except Exception:
                pass
            if (tile is not None
                    and abs(tile[0] - sign["tx"]) <= 1
                    and abs(tile[1] - sign["ty"]) <= 1):
                return sign
            # Board centre first, then the base: the whole post is clickable.
            for z, radius in ((0.52, 44.0), (0.16, 34.0)):
                point = camera.project((sign["ax"], sign["ay"], z))
                if point is None:
                    continue
                sx, sy = point[0] / scale, point[1] / scale
                if (canvas_pos[0] - sx) ** 2 + (canvas_pos[1] - sy) ** 2 <= radius * radius:
                    return sign
        return None

    # ------------------------------------------------------------------
    # Chasms: jump confirmation and the fall itself
    # ------------------------------------------------------------------
    def _ignores_chasm(self) -> bool:
        return self.viewer_active or (
            self.player is not None and self.player.statuses.has("levitate"))

    def _request_chasm_jump(self) -> None:
        if self.floor_viewer:
            return
        if self.state != "playing" or self.popup is not None:
            return
        self.player.moving = False
        self.player.sprinting = False
        self.show_choice_popup(
            "Szakadék", "Biztos le akarsz ugrani?",
            (("igen", "Igen"), ("megse", "Mégse")),
            handler=self._on_chasm_choice,
        )

    def _on_chasm_choice(self, action: str) -> None:
        if action == "igen":
            self._jump_into_chasm()
            return
        self._clear_path()
        self.notify("A szakadék szélén megállsz.")

    def _jump_into_chasm(self) -> bool:
        """Resolve a deliberate (or accidental) fall.

        90%: land on a legal tile of the floor below.  10%: drop into the
        diamond vault of that floor, where a bone heap holds the diamond key
        and a diamond-locked chest waits - the key never locks the hero in.
        """
        player = self.player
        level = self.level
        if player is None or level is None:
            return False
        old_x, old_y = player.x, player.y
        self._sfx("chasm", 0.95)
        deepest = self.floor >= 26
        target_floor = min(26, self.floor + 1)
        diamond = (not deepest) and self.engine.rng.random() < 0.10

        if deepest:
            # No floor below the throne: the pit spits the hero back out.
            spot = level.nearest_walkable(old_x, old_y, rng=self.engine.rng)
            player.x, player.y = spot
            player.z = 0.0
            diamond = False
            self.log.add("A mélység feneketlen - visszadob a peremre.",
                         "system")
        else:
            first = not self._floor_known(target_floor)
            self.load_floor(target_floor)
            self._start_transition("fall", first)
            level = self.level
            if diamond and level.diamond_room is not None:
                room = level.diamond_room
                spot = self._vault_drop_spot(level, room, player.radius)
                if spot is None:
                    cx, cy = room.center
                    spot = level.nearest_walkable((cx + 0.5) * TILE,
                                                  (cy + 0.5) * TILE,
                                                  rng=self.engine.rng)
                player.x, player.y = spot
                self.log.add("Gyémántkamra: csonthalom és gyémántzárú láda.", "loot")
                self.notify("Gyémántkamra - a csonthalomban kulcs lapul.")
            elif target_floor == 20 or (
                    level.boss is not None
                    and getattr(level, "boss_floor", False)):
                # Chasm drop into a boss floor: land ONLY on a legal tile in
                # the 5x5 area around the entrance stairs. Never drop into a
                # boss's lap/aggro range and never near the exit stairs.
                spot = self._entrance_landing_spot(level, player.radius)
                player.x, player.y = spot
                entrance = getattr(level, "stairs_up", None) or level.start
                ex, ey = int(entrance[0] // TILE), int(entrance[1] // TILE)
                tx, ty = int(spot[0] // TILE), int(spot[1] // TILE)
                boss = getattr(level, "boss", None)
                boss_gap = (math.hypot(spot[0] - boss.x, spot[1] - boss.y) / TILE
                            if boss is not None else float("inf"))
                self.chasm_landing_info = {
                    "floor": target_floor, "entrance_tile": (ex, ey),
                    "spot_tile": (tx, ty), "radius": self.CHASM_ENTRANCE_RADIUS,
                    "distance_from_entrance": max(abs(tx - ex), abs(ty - ey)),
                    "boss_distance_tiles": boss_gap,
                }
                self.log.add(f"[chasm] {target_floor}. szint: a bejárati lépcső "
                             f"melletti mezőre érkezel ({tx}, {ty}); a főnök "
                             f"{boss_gap:.1f} csempére van.", "system")
                from game.core import boss_diag
                boss_diag.verify_chasm_landing(level, self.chasm_landing_info,
                                               self.engine)
                self.log.add(f"A szakadék a(z) {target_floor}. szintre vetett.",
                             "system")
            else:
                spot = level.nearest_walkable(old_x, old_y, rng=self.engine.rng)
                player.x, player.y = spot
                self.log.add(f"A szakadék a(z) {target_floor}. szintre vetett.",
                             "system")
        player.z = 0.0
        level.update_fov(player.x, player.y, force=True)
        self.renderer.focus(player)
        self._clear_path()
        self._transition_cooldown = 1.0

        # D&D fall damage, kept inside the 1/3 - 1/2 max HP band.
        max_hp = max(1, int(player.max_hp))
        count = max(1, int(round(max_hp * 0.40 / 3.5)))
        dice = Dice(min(24, count), 6)
        rolled = self.engine.roller.roll_dice(dice)
        low, high = max(1, max_hp // 3), max(1, max_hp // 2)
        damage = max(low, min(high, rolled.total))
        dealt = self.engine.apply_damage(player, damage, "fall", None)
        self.engine.add_floating(player.x, player.y - 30, f"-{dealt}", (226, 96, 92))
        self.engine.trigger_shake(0.9, 0.35)
        self.log.add(f"Zuhanás: {dealt} sebzés ({player.hp}/{player.max_hp}).", "damage")
        if player.alive and not player.godmode:
            bleed_time = self.engine.rng.uniform(5.0, 10.0)
            player.statuses.add(make_effect("bleed", duration=bleed_time))
            player.statuses.add(make_effect("cripple",
                                            duration=self.engine.rng.uniform(8.0, 14.0)))
            self.log.add(f"Zuhanás: vérzés {bleed_time:.0f} mp, sántulás.", "damage")
            self.notify("Vérzés és sántulás.")
        return True

    # Chasm drops onto a boss floor land inside this Chebyshev radius around
    # the entrance stairs tile (5x5 block: immediately surrounding the stairs).
    CHASM_ENTRANCE_RADIUS = 2

    def _entrance_landing_spot(self, level, radius: int) -> tuple[float, float]:
        """Chasm-drop landing restricted to the entrance-stairs surround."""
        entrance = getattr(level, "stairs_up", None) or level.start
        ex, ey = int(entrance[0] // TILE), int(entrance[1] // TILE)
        boss = getattr(level, "boss", None)
        boss_alive = boss is not None and getattr(boss, "alive", False)
        best = None
        for oy in range(-self.CHASM_ENTRANCE_RADIUS,
                        self.CHASM_ENTRANCE_RADIUS + 1):
            for ox in range(-self.CHASM_ENTRANCE_RADIUS,
                            self.CHASM_ENTRANCE_RADIUS + 1):
                tx, ty = ex + ox, ey + oy
                if not level.in_bounds(tx, ty):
                    continue
                on_entrance = (tx, ty) == (ex, ey)
                if level.tile(tx, ty) != FLOOR and not on_entrance:
                    continue  # FLOOR or the entrance stairs tile itself
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.is_on_floor(px, py, radius):
                    continue
                if boss_alive and math.hypot(px - boss.x, py - boss.y) < 6.0 * TILE:
                    continue
                score = abs(ox) + abs(oy)
                if best is None or score < best[0]:
                    best = (score, px, py)
        if best is None:
            return level.nearest_walkable(entrance[0], entrance[1],
                                          rng=self.engine.rng)
        return (best[1], best[2])

    def _vault_drop_spot(self, level, room, radius):
        """A free, legal tile inside the vault, closest to its centre.

        The centre can be occupied by the bone heap or the locked chest, so the
        hero is placed on the nearest free floor tile instead of being pushed
        through a wall by ``nearest_walkable``.
        """
        best = None
        cx, cy = room.center
        obstacles = list(level.chests) + list(level.bone_piles)
        for ty in range(room.y, room.y + room.h):
            for tx in range(room.x, room.x + room.w):
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.can_stand(px, py, radius):
                    continue
                if any(math.hypot(obj.x - px, obj.y - py) < 26
                       for obj in obstacles):
                    continue
                score = (tx - cx) ** 2 + (ty - cy) ** 2
                if best is None or score < best[0]:
                    best = (score, (px, py))
        return best[1] if best is not None else None

    # ------------------------------------------------------------------
    # Ankh: death is not the end while the golden cross is in the pack
    # ------------------------------------------------------------------
    def _ankh_hostile_positions(self) -> list[tuple[float, float]]:
        """Positions of every living hostile on the current floor."""
        level = self.level
        positions: list[tuple[float, float]] = []
        if level is None:
            return positions
        for entity in getattr(level, "entities", ()):
            if entity is self.player:
                continue
            if not getattr(entity, "alive", False):
                continue
            if getattr(entity, "team", "enemy") == "player":
                continue
            if getattr(entity, "is_mirror_image", False):
                continue
            positions.append((float(entity.x), float(entity.y)))
        boss = getattr(level, "boss", None)
        if boss is not None and getattr(boss, "alive", False):
            point = (float(boss.x), float(boss.y))
            if point not in positions:
                positions.append(point)
        return positions

    def _push_hostiles_for_ankh(self, spot: tuple[float, float],
                                min_tiles: float) -> bool:
        """On cramped floors push nearby monsters away from an Ankh landing.

        Only small standard rosters (<= 16 living hostiles) are pushed; boss
        arenas and densely packed floors keep the explicit fallback path.
        Returns True when every hostile is now at least ``min_tiles`` away.
        """
        player, level, engine = self.player, self.level, self.engine
        if player is None or level is None:
            return False
        living = [e for e in getattr(level, "entities", ())
                  if e is not player and getattr(e, "alive", False)
                  and getattr(e, "team", "enemy") == "enemy"
                  and not getattr(e, "is_mirror_image", False)]
        boss = getattr(level, "boss", None)
        if len(living) > 16:
            return False
        if boss is not None and getattr(boss, "alive", False):
            return False
        sx, sy = float(spot[0]), float(spot[1])
        limit = (min_tiles + 0.5) * TILE
        need_push = [e for e in living
                     if math.hypot(e.x - sx, e.y - sy) < limit]
        if not need_push:
            return True
        radius = 11
        placed: list[tuple[float, float]] = [(e.x, e.y) for e in living
                                             if e not in need_push]
        for entity in need_push:
            best = None
            best_score = (math.inf, 0, 0)
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                    dist = math.hypot(cx - sx, cy - sy)
                    if dist < (min_tiles + 1.0) * TILE:
                        continue
                    if not level.is_on_floor(cx, cy, radius):
                        continue
                    if any(math.hypot(cx - px, cy - py) < 1.4 * TILE
                           for px, py in placed):
                        continue
                    score = (math.hypot(cx - entity.x, cy - entity.y),
                             tx, ty)
                    if score < best_score:
                        best_score = score
                        best = (cx, cy)
            if best is None:
                return False
            entity.x, entity.y = best
            if hasattr(entity, "home"):
                entity.home = best
            if hasattr(entity, "spawn_x"):
                entity.spawn_x, entity.spawn_y = best
            placed.append(best)
        hostiles = self._ankh_hostile_positions()
        if not hostiles:
            return True
        return min_distance_to_hostiles_tiles(sx, sy, hostiles,
                                              TILE) >= float(min_tiles)

    def _safe_ankh_spot(self, min_tiles: float = STANDARD_ANKH_SAFE_TILES
                        ) -> tuple[float, float]:
        """Standard Ankh landing spot: >= ``min_tiles`` from any hostile.

        Scans every walkable tile centre of the floor, keeps the candidates
        whose nearest hostile is at least ``min_tiles`` tiles away and picks
        the one closest to the fallen hero.  If the floor is too small, falls
        back to the tile with the largest minimum hostile distance and logs
        an explicit diagnostic.
        """
        player, level, engine = self.player, self.level, self.engine
        if level is None or player is None or engine is None:
            return (player.x, player.y) if player is not None else (0.0, 0.0)
        hostiles = self._ankh_hostile_positions()
        radius = getattr(player, "radius", 11)
        origin = (float(player.x), float(player.y))
        best_safe = None
        best_safe_near = math.inf
        best_any = None
        best_any_dist = -1.0
        best_any_near = math.inf
        margin = 1
        for ty in range(margin, level.h - margin):
            for tx in range(margin, level.w - margin):
                cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                if not level.is_on_floor(cx, cy, radius):
                    continue
                if hostiles:
                    dist = min_distance_to_hostiles_tiles(
                        cx, cy, hostiles, TILE)
                else:
                    dist = float("inf")
                near = math.hypot(cx - origin[0], cy - origin[1])
                if dist >= float(min_tiles):
                    if near < best_safe_near:
                        best_safe, best_safe_near = (cx, cy), near
                elif best_safe is None:
                    if dist > best_any_dist or (dist == best_any_dist
                                                and near < best_any_near):
                        best_any, best_any_dist, best_any_near = (
                            (cx, cy), dist, near)
        fallback = False
        if best_safe is not None:
            spot = best_safe
            chosen_dist = min_distance_to_hostiles_tiles(
                spot[0], spot[1], hostiles, TILE) if hostiles else float("inf")
        else:
            fallback = True
            spot = best_any if best_any is not None else (
                level.start[0], level.start[1])
            chosen_dist = min_distance_to_hostiles_tiles(
                spot[0], spot[1], hostiles, TILE) if hostiles else float("inf")
            # Small rosters: push nearby monsters away so the 20-tile rule
            # still holds.  Dense/boss floors keep the documented fallback.
            if hostiles and self._push_hostiles_for_ankh(spot, min_tiles):
                hostiles = self._ankh_hostile_positions()
                chosen_dist = min_distance_to_hostiles_tiles(
                    spot[0], spot[1], hostiles, TILE) if hostiles else float("inf")
                fallback = False
            else:
                self.log.add(
                    f"[ankh] nincs {min_tiles:.0f} mezős biztonságos hely ({len(hostiles)} ellenfél); tartalék: {chosen_dist:.1f} mező.", "system")
        info = {
            "kind": "standard", "min_tiles": float(min_tiles),
            "hostiles": len(hostiles), "fallback": fallback,
            "safe_distance_tiles": (float(chosen_dist)
                                    if chosen_dist != float("inf") else 999.0),
            "spot": (float(spot[0]), float(spot[1])),
            "floor_preserved": False,
        }
        self.ankh_revival_info = info
        self.log.add(
            f"[ankh] biztonságos hely: {info['safe_distance_tiles']:.1f} mező a legközelebbi ellenféltől" + (" (tartalék)" if fallback else ""), "system")
        return (float(spot[0]), float(spot[1]))

    def _blessed_ankh_revival(self) -> bool:
        """Blessed Ankh: revive in place, keep the whole floor untouched."""
        player, level, engine = self.player, self.level, self.engine
        if player is None or level is None or engine is None:
            return False
        # The blessed Ankh leaves the inventory at once; the vial is already
        # empty from the blessing.
        player.blessed_ankhs -= 1
        player.consume("ankh")
        max_hp = max(1, int(player.max_hp))
        fraction = engine.rng.uniform(BLESSED_ANKH_REVIVE_MIN_FRACTION,
                                      BLESSED_ANKH_REVIVE_MAX_FRACTION)
        revived_hp = max(1, min(max_hp, int(round(max_hp * fraction))))
        player.alive = True
        player.death_handled = False
        player.hp = revived_hp
        player.statuses.clear_all()
        player.invulnerable_timer = float(BLESSED_ANKH_INVULNERABLE_SECONDS)
        player.pending = None
        player.moving = False
        player.sprinting = False
        player.z = 0.0
        engine.player_dead = False
        # Rising Blessed Ankh above the hero's head: floats up and fades out
        # over exactly 2 seconds (aged by the engine every tick).
        fx = engine.start_blessed_ankh_fx(player.x, player.y)
        # Golden light bursts, particles and sound.
        engine.start_ankh_rain(player.x, player.y, BLESSED_ANKH_FX_LIFE)
        engine.add_burst(player.x, player.y, (255, 224, 130), life=1.8,
                         radius=3.4)
        engine.add_burst(player.x, player.y, (252, 248, 220), life=1.3,
                         radius=2.1)
        engine.add_burst(player.x, player.y, (255, 198, 84), life=2.2,
                         radius=4.0)
        self._sfx("ankh", 0.95)
        engine.add_floating(player.x, player.y - 44, "MEGÁLDOTT ANKH",
                            (255, 248, 220))
        # Floor state is preserved: no explored wipe, no enemy/loot reset, no
        # backpack, no position change.
        self._clear_path()
        self.renderer.focus(player)
        self.log.add(f"Megáldott Ankh: {revived_hp}/{max_hp} HP, 5 mp halhatatlanság.", "magic")
        self.notify("Megáldott Ankh: újjáéledtél.")
        self.ankh_revival_info = {
            "kind": "blessed", "removed": True,
            "removed_from_inventory": player.item_count("ankh") <= 0,
            "hp_fraction": float(fraction), "hp": revived_hp,
            "max_hp": max_hp,
            "invulnerability": float(BLESSED_ANKH_INVULNERABLE_SECONDS),
            "floor_preserved": True,
            "position": (float(player.x), float(player.y)),
            "fx_life": float(fx.get("life", BLESSED_ANKH_FX_LIFE)),
            "fx_rise_tiles": float(fx.get("rise_tiles", 1.9)),
            "golden_bursts": 3,
        }
        self.state = "playing"
        self.paused = False
        return True

    def _try_ankh_revival(self) -> bool:
        """Burn the Ankh: revive with two items, a green bag holds the rest.

        35-50% HP, 3-5 seconds of invulnerability, a random legal tile on the
        same floor, the explored map wiped (everything must be found again)
        and the rest of the loot left in a green backpack somewhere on the
        level.  The Ankh itself is consumed.
        """
        player, level = self.player, self.level
        if player is None or level is None or self.engine is None:
            return False
        if player.item_count("ankh") <= 0:
            return False
        if getattr(player, "ankh_blessed", False):
            return self._blessed_ankh_revival()
        player.consume("ankh")

        # Exactly two item stacks survive: the worn weapon first, then the
        # worn armour, then the largest remaining stack as a fallback.
        keep: list[str] = []
        for key in (player.weapon_key, player.armor_key):
            if key and player.item_count(key) > 0 and key not in keep:
                keep.append(key)
        if len(keep) < 2:
            for key in sorted(player.inventory,
                              key=lambda name: -player.item_count(name)):
                if key not in keep and player.item_count(key) > 0:
                    keep.append(key)
                if len(keep) >= 2:
                    break

        lost: list[str] = []
        for key, count in list(player.inventory.items()):
            if key == amulet.KEY:
                continue                # nothing tears it from the hero
            if key in keep:
                lost.extend([key] * max(0, int(count) - 1))
            else:
                lost.extend([key] * max(0, int(count)))
        player.inventory = {key: 1 for key in (*keep, amulet.KEY)
                            if player.item_count(key) > 0}
        player.blessed_ankhs = 0
        jewels.settle(player)               # what stayed behind is no longer worn

        # Equipment that was lost is unequipped; the hero keeps a weapon so he
        # can never wake up unable to fight.
        if player.weapon_key and player.weapon_key not in player.inventory:
            player.weapon_key = None
        player.weapons = [key for key in player.weapons if key in player.inventory]
        if not player.weapons:
            player.weapons = ["dagger"]
            player.inventory["dagger"] = 1
        if not player.weapon_key or player.weapon_key not in player.weapons:
            player.weapon_key = player.weapons[0]
        player.weapon_upgrades = {key: player.weapon_upgrades.get(key, 0)
                                  for key in player.weapons}
        if player.armor_key and player.armor_key not in player.inventory:
            if player.is_kensai:
                player.armor_key = ""
            else:
                # Fallback body wear: the shared starting cloth tunic.
                player.armor_key = "cloth"
                player.inventory["cloth"] = 1
        if player.shield_key and player.shield_key not in player.inventory:
            player.shield_key = None
        if player.helm_key and player.helm_key not in player.inventory:
            player.helm_key = None

        max_hp = max(1, int(player.max_hp))
        player.alive = True
        player.death_handled = False
        player.hp = max(1, min(max_hp, int(round(max_hp * self.engine.rng.uniform(
            0.35, 0.50)))))
        player.statuses.clear_all()
        player.invulnerable_timer = self.engine.rng.uniform(3.0, 5.0)
        player.pending = None
        player.moving = False
        player.sprinting = False
        self.engine.player_dead = False

        # Safe landing spot: no enemy, miniboss or hostile entity within a
        # minimum radius of 20 tiles (explicitly logged fallback when the
        # floor is too cramped to satisfy that radius).
        spot = self._safe_ankh_spot(min_tiles=STANDARD_ANKH_SAFE_TILES)
        player.x, player.y = spot
        player.z = 0.0
        safe_info = getattr(self, "ankh_revival_info", {})
        safe_info.update({
            "kind": "standard", "spot": (player.x, player.y),
            "hp_fraction": 0.35, "invulnerability": float(
                player.invulnerable_timer),
        })
        self.ankh_revival_info = safe_info

        # The rest of the loot waits in a green backpack, far enough that it
        # has to be searched for.
        bp_spot = None
        if lost:
            for _try in range(80):
                bx = self.engine.rng.uniform(TILE, (level.w - 1) * TILE)
                by = self.engine.rng.uniform(TILE, (level.h - 1) * TILE)
                candidate = level.snap_to_floor(bx, by, 9)
                if candidate is None:
                    continue
                if math.hypot(candidate[0] - player.x,
                              candidate[1] - player.y) < 5.0 * TILE:
                    continue
                if level.tile_at_px(candidate[0], candidate[1]) == CHASM:
                    continue
                bp_spot = candidate
                break
            if bp_spot is None:
                bp_spot = level.nearest_walkable(player.x, player.y,
                                                 rng=self.engine.rng)
            level.backpacks.append(Backpack(x=bp_spot[0], y=bp_spot[1],
                                            items=lost))

        # The Ankh wipes the map: every corner must be explored again.
        level.explored = set()
        level._last_fov_pos = None
        level.update_fov(player.x, player.y, force=True)
        self._clear_path()
        self.renderer.focus(player)
        self.engine.start_ankh_rain(player.x, player.y, 3.0)
        self.engine.add_burst(player.x, player.y, (255, 214, 108), life=1.6,
                              radius=3.2)
        self.engine.add_floating(player.x, player.y - 40, "ANKH", (255, 226, 132))
        self.log.add("Ankh: visszatértél - 2 tárgy nálad, a többi a zöld hátizsákban.", "magic")
        self.notify("Ankh: 2 tárgy, 35-50% HP.")
        self.state = "playing"
        self.paused = False
        return True

    # ------------------------------------------------------------------
    def _world_at(self, pos):
        if self.level is None or self.mode != "playing":
            return None
        canvas_pos = self._canvas_from_ui(pos)
        if canvas_pos[1] >= self.view_h:
            return None
        if self.renderer.camera.view != "orbit":
            return self._thing_under(canvas_pos) or self._ground_under(canvas_pos)
        world = self.renderer.screen_to_world(canvas_pos)
        if not (-TILE <= world[0] <= (self.level.w + 1) * TILE and
                -TILE <= world[1] <= (self.level.h + 1) * TILE):
            return None
        return world

    def _aim_at(self, pos):
        """Where a blow or a throw goes: walls and the sky are a direction too.

        The foot of the wall one points at may lie beside or behind the hero,
        so without floor under the cursor only the way the cursor shows counts.
        """
        world = self._world_at(pos)
        if self.level is None or self.mode != "playing" or self.renderer.camera.view == "orbit":
            return world
        canvas_pos = self._canvas_from_ui(pos)
        if canvas_pos[1] >= self.view_h:
            return None
        if world is not None and world == self._thing_under(canvas_pos):
            return world
        eye, ray = self.renderer.camera.ray(*canvas_pos)
        if world is not None and ray[2] < -1e-9:
            down = -eye[2] / ray[2]
            if math.hypot((eye[0] + ray[0] * down) * TILE - world[0],
                          (eye[1] + ray[1] * down) * TILE - world[1]) < 2.0:
                return world
        flat = math.hypot(ray[0], ray[1]) or 1.0
        return (self.player.x + ray[0] / flat * 6 * TILE, self.player.y + ray[1] / flat * 6 * TILE)

    def _jolt_picture(self) -> None:
        """The whole picture jumps when an enemy is torn to pieces."""
        left, force = self.engine.jolt
        if left <= 0.0:
            return
        swing = force * min(1.0, left / gore.JOLT_SECONDS) ** 1.5 * self.view_h / 560.0
        t = self.engine.time * 1000.0
        self.canvas.scroll(int(math.sin(t * 0.083) * swing), int(math.cos(t * 0.107) * swing * 0.8))

    def _snap_behind(self) -> None:
        """A new floor or a cut: the lens stands right behind the hero at once."""
        camera = self.renderer.camera
        camera.staged = False
        self._camera_manual = 0.0
        if camera.view != "orbit" and self.player is not None:
            camera.turn_behind(self.player.facing)
            camera.snap_to(self.player.x / TILE, self.player.y / TILE)
            camera.sink(stairwell.height_at(self.level, self.player.x, self.player.y))
            camera.clear_walls(self._masonry)

    def _masonry(self, tx: int, ty: int) -> bool:
        level = self.level
        return level.is_solid_tile(tx, ty) or (level.tile(tx, ty) == DOOR and (tx, ty) not in level.opened_doors)

    def _thing_under(self, pos):
        """What the cursor touches on the screen, as a spot on the floor.

        From behind the hero the floor under the cursor lies far behind the
        body one points at, so bodies and chests are met by their picture.
        """
        level, camera = self.level, self.renderer.camera
        x, y = pos[0] / camera.render_scale, pos[1] / camera.render_scale
        shop = getattr(level, "shop", None) or {}
        things = [(foe.x, foe.y, 1.05 * max(0.5, float(getattr(foe, "scale", 1.0))), 0.34)
                  for foe in level.entities if foe is not self.player and foe.alive and self._enemy_visible(foe)]
        things += [(*spot[:2], high, wide) for spot, high, wide in (
            *(((c.x, c.y), 0.55, 0.36) for c in level.chests), *(((b.x, b.y), 0.30, 0.34) for b in level.bone_piles),
            *(((b.x, b.y), 0.40, 0.30) for b in level.backpacks), *(((i.x, i.y), 0.42, 0.24) for i in level.items),
            *(((entry["x"], entry["y"]), 0.95, 0.30) for entry in shop.get("stock", ())
              if entry.get("x") is not None),       # what the hero sold lies under the counter
            *(((shop["keeper"]), 1.05, 0.34) for _ in range(bool(shop.get("keeper")))))
            if level.is_visible_px(*spot[:2])]
        best = None
        for px, py, high, wide in things:
            tx, ty = px / TILE, py / TILE
            foot, top = camera.project((tx, ty, 0.0)), camera.project((tx, ty, high))
            if foot is None or top is None or (best is not None and foot[2] >= best[0]):
                continue
            half = max(7.0, wide * camera.focal / foot[2])
            upper, lower = min(foot[1], top[1]), max(foot[1], top[1])
            if abs(x - (foot[0] + top[0]) / 2) <= half and upper - 3 <= y <= lower + half * 0.45:
                best = (foot[2], px, py)
        return best[1:] if best is not None else None

    def _ground_under(self, pos):
        """The floor under the cursor; before a wall or the horizon, the last of it."""
        eye, ray = self.renderer.camera.ray(*pos)
        flat = math.hypot(ray[0], ray[1])
        if flat < 1e-6:
            return eye[0] * TILE, eye[1] * TILE
        last, t = None, 0.0
        down = -eye[2] / ray[2] if ray[2] < -1e-9 else math.inf     # where the ray meets the floor
        far = min(down, 25.6 / flat)
        while t < far:                          # from tile to tile along the ray
            x, y = eye[0] + ray[0] * (t + 1e-6), eye[1] + ray[1] * (t + 1e-6)
            tx, ty = math.floor(x), math.floor(y)
            leave = min((((tx + (ray[0] > 0)) - eye[0]) / ray[0]) if abs(ray[0]) > 1e-9 else math.inf,
                        (((ty + (ray[1] > 0)) - eye[1]) / ray[1]) if abs(ray[1]) > 1e-9 else math.inf)
            end = min(max(leave, t + 1e-6), far)
            if not self.level.in_bounds(tx, ty):
                break
            solid = self._masonry(tx, ty)
            if solid and eye[2] + ray[2] * end < WALL_HEIGHT - 0.09:
                if last is not None:
                    break                       # else the lens itself is over the masonry
            elif not solid and (tx, ty) in self.level.explored:     # only what is drawn can hide the rest
                near = max(t, end - 0.02 / flat)
                last = ((eye[0] + ray[0] * near) * TILE, (eye[1] + ray[1] * near) * TILE)
            if end >= down:
                last = ((eye[0] + ray[0] * down) * TILE, (eye[1] + ray[1] * down) * TILE)
                break
            t = end + 1e-6
        return last

    def _use_slot(self, slot: str) -> None:
        world = self._aim_at(self.mouse_pos)
        if world is None:
            world = (self.player.x, self.player.y)
        if slot == "attack":
            target = self._assist_attack_target(self.mouse_pos, world)
            if target is None:
                target = self.hover_target or self.engine.nearest_enemy(world[0], world[1], 44)
                if target is not None and not self._enemy_visible(target):
                    target = None
            if target is not None and not self.paused \
                    and not self._can_strike(target, self.player.attack_style()):
                self._set_path((target.x, target.y), ("enemy", target),
                               (target.x, target.y))
                return
            self._order_or_attack(target, world)
        elif slot in ("heal_potion", "holy_water", "antidote"):
            if self.paused:
                self.queued_orders.append(("item", slot))
                self.log.add(f"{item_display_name(slot, self.player)} használata "
                             "rögzítve.", "system")
            else:
                self._use_item(slot)
        elif slot in self.player.abilities:
            if self.paused:
                self.queued_orders.append(("ability", slot, world))
                self.log.add("Képesség rögzítve a szünet feloldására.", "system")
            else:
                self.engine.begin_ability(slot, aim=world, target=self.hover_target)
        elif slot in self.player.inventory or slot == "upgrade_scroll":
            # Quick slots may hold any backpack item: gear equips, everything
            # else goes through the ordinary item use path.  A throwing weapon
            # is never equipped from the quick bar: the slot hurls it instead.
            base = split_upgrade(slot)[0]
            if is_wand(slot):
                if self.paused:
                    self.queued_orders.append(("zap", slot, world))
                    self.log.add(f"{item_display_name(slot, self.player)} elsütése "
                                 "rögzítve.", "system")
                else:
                    wands.zap(self.engine, slot, world, self.hover_target)
            elif is_seed(slot):
                if self.paused:
                    self.queued_orders.append(("seed", slot, world))
                    self.log.add(f"{item_display_name(slot, self.player)} eldobása "
                                 "rögzítve.", "system")
                else:
                    plants.throw_seed(self.engine, slot, world)
            elif is_thrown_weapon(slot):
                if self.paused:
                    self.queued_orders.append(("throw_weapon", slot, world))
                    self.log.add(f"{item_display_name(slot, self.player)} dobása "
                                 "rögzítve.", "system")
                else:
                    self._throw_weapon(slot, world)
            elif base in WEAPONS or base in ARMORS or base in SHIELDS:
                if self.paused:
                    self.queued_orders.append(("equip", slot))
                elif base in SHIELDS and slot == self.player.shield_key:
                    # A second click on the worn shield puts it on the back, so
                    # a two-handed weapon can follow.  A cursed shield clings
                    # to the arm: the removal restriction applies here too.
                    stowed = self.player.stow_shield()
                    if stowed:
                        self._sfx("shield_off", 0.75)
                        self.log.add(f"Pajzs levenve: {item_display_name(stowed, self.player)}.",
                                     "system")
                        self.notify("Pajzs a hátadon - most már foghatsz kétkezes fegyvert")
                    elif self.player.last_equip_error:
                        reason = self.player.last_equip_error
                        self.notify(reason)
                        self.log.add(reason, "system")
                else:
                    self._equip_from_backpack(slot)
            elif self.paused:
                self.queued_orders.append(("item", slot))
            else:
                self._use_item(slot)

    def _order_or_attack(self, target, world) -> None:
        if self.paused:
            self.queued_orders.append(("attack", target))
            return
        if not self.engine.player_attack(target, aim=world) and target is None:
            self.log.add("Nincs célpont a kurzor alatt.", "combat")

    def _throw_weapon(self, key: str, world) -> bool:
        """Hurl a throwing weapon at the cursor's ground point."""
        if self.player is None or self.engine is None:
            return False
        if self.engine.throw_weapon(key, world):
            return True
        self.notify(f"{item_display_name(key, self.player)} nem dobható el most.")
        return False

    # ------------------------------------------------------------------
    # Dew Vial / Dewdrop / Ankh blessing
    # ------------------------------------------------------------------
    def _trample_dewdrop_roll(self, tx: int, ty: int, rng=None) -> int | None:
        """Roll one trampled tall-grass tile: variant 0..2 or None."""
        if rng is None:
            rng = self.engine.rng if self.engine is not None else None
        if rng is None:
            return None
        if not drop_chance_hit(rng.random()):
            return None
        return dewdrop_variant_for_roll(rng.random())

    def collect_dewdrop(self, tx: int, ty: int, variant: int | None = None
                        ) -> bool:
        """Collect one Dewdrop: fill the vial, or drink it at 20/20.

        A full vial (20/20) drinks the Dewdrop for 1 + floor(level / 3) HP.
        A full vial plus full HP never consumes it: the Dewdrop stays on the
        floor and the log shows the exact compact line.
        """
        player, engine = self.player, self.engine
        if player is None or engine is None:
            return False
        if variant is None:
            variant = dewdrop_variant_for_roll(engine.rng.random())
        variant = max(0, min(2, int(variant)))
        cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        before = clamp_dew(getattr(player, "dew_charge", 0))
        guard = class_talents.dew_at_full_health(player, dewdrop_drink_heal(player.level))
        if guard:
            engine.add_floating(cx, cy - 30, f"PAJZSPONT +{guard}", (150, 206, 240))
            if before >= DEW_VIAL_MAX:
                engine.spawn_dewdrop_fx(cx, cy - 10, variant)
                self._sfx("drink", 0.7)
                self._remove_floor_dewdrop(tx, ty)
                return True
        if before >= DEW_VIAL_MAX:
            if player.hp < player.max_hp:
                amount = dewdrop_drink_heal(player.level)
                healed = player.heal(amount)
                engine.spawn_dewdrop_fx(cx, cy - 10, variant)
                self._sfx("drink", 0.7)
                if healed > 0:
                    engine.spawn_heal_effect(player, healed)
                engine.add_floating(cx, cy - 18, f"+{healed}",
                                    (150, 236, 246))
                self._remove_floor_dewdrop(tx, ty)
                self.log.add(f"Harmatcsepp: +{healed} HP "
                             f"({player.hp}/{player.max_hp}).", "heal")
                return True
            # 20/20 vial and 100% HP: keep the Dewdrop for later.
            self._leave_floor_dewdrop(tx, ty, variant)
            engine.add_floating(cx, cy - 18, "TELI (20/20)",
                                (170, 226, 236))
            self.log.add(DEW_FULL_HP_MESSAGE, "system")
            return False
        after = before + 1
        player.dew_charge = after
        self._sfx("dewdrop", 0.7)
        engine.spawn_dewdrop_fx(cx, cy - 10, variant)
        stage_before = dew_vial_stage(before)
        stage_after = dew_vial_stage(after)
        engine.add_floating(cx, cy - 18, f"{after}/{DEW_VIAL_MAX}",
                            (150, 236, 246))
        self._remove_floor_dewdrop(tx, ty)
        if after >= DEW_VIAL_MAX:
            engine.add_burst(player.x, player.y, (120, 240, 238), life=1.0,
                             radius=1.5)
            self.log.add("Harmatfiola megtelt (20/20).",
                         "magic")
            self.notify("Harmatfiola megtelt (20/20).")
        elif stage_after != stage_before:
            self.log.add(f"Harmatcsepp: {after}/{DEW_VIAL_MAX} ({stage_after}).", "magic")
        else:
            self.log.add(f"Harmatcsepp felvéve ({after}/{DEW_VIAL_MAX}).",
                         "magic")
        return True

    def _leave_floor_dewdrop(self, tx: int, ty: int, variant: int) -> None:
        """Keep a Dewdrop on the floor until the hero can drink it."""
        level = self.level
        if level is None:
            return
        store = getattr(level, "floor_dewdrops", None)
        if store is None:
            store = level.floor_dewdrops = []
        for item in store:
            if item.get("tx") == tx and item.get("ty") == ty:
                return
        store.append({"tx": int(tx), "ty": int(ty),
                      "variant": int(variant)})
        if len(store) > 48:
            del store[:-48]

    def _remove_floor_dewdrop(self, tx: int, ty: int) -> None:
        level = self.level
        if level is None:
            return
        store = getattr(level, "floor_dewdrops", None)
        if not store:
            return
        for index, item in enumerate(store):
            if item.get("tx") == tx and item.get("ty") == ty:
                del store[index]
                return

    def _collect_floor_dewdrops(self) -> None:
        """Pick up dewdrops left on the floor once they can be consumed."""
        level, player = self.level, self.player
        if level is None or player is None:
            return
        store = getattr(level, "floor_dewdrops", None)
        if not store:
            return
        charge = clamp_dew(getattr(player, "dew_charge", 0))
        can_use = charge < DEW_VIAL_MAX or player.hp < player.max_hp
        if not can_use:
            return
        for item in list(store):
            tx, ty = int(item.get("tx", -1)), int(item.get("ty", -1))
            cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if abs(player.x - cx) <= TILE and abs(player.y - cy) <= TILE:
                self.collect_dewdrop(tx, ty, int(item.get("variant", 0)))

    def _collect_grass_tramples(self) -> None:
        """Drain newly trampled tall-grass tiles: 10% Dewdrop chance each."""
        level, engine = self.level, self.engine
        if level is None or engine is None or self.player is None:
            return
        events = getattr(level, "trample_events", None)
        if not events:
            return
        for tx, ty in events:
            class_talents.grass_trampled(engine, self.player, tx, ty)
            if engine.rng.random() < GRASS_SEED_CHANCE:
                seed = random_seed(engine.rng)
                level.drop_item(seed, "consumable", (tx + 0.5) * TILE, (ty + 0.5) * TILE)
                self.log.add(f"A fűben: {item_display_name(seed, self.player)}.", "loot")
            if not drop_chance_hit(engine.rng.random()):
                continue
            variant = dewdrop_variant_for_roll(engine.rng.random())
            self.collect_dewdrop(tx, ty, variant)
        events.clear()

    def bless_ankh(self) -> bool:
        """Spend a full 20/20 Dew Vial to bless the carried Ankh."""
        player, engine = self.player, self.engine
        if player is None:
            return False
        if player.item_count("ankh") <= 0:
            self.notify("Nincs Ankh a hátizsákban.")
            return False
        if player.blessed_ankhs >= player.item_count("ankh"):
            self.notify("Az Ankh már meg van áldva.")
            return False
        charge = clamp_dew(getattr(player, "dew_charge", 0))
        if charge < DEW_VIAL_MAX:
            message = f"Teli Harmatfiola kell ({charge}/{DEW_VIAL_MAX})."
            self.notify(message)
            self.log.add(message, "system")
            self._sfx("click", 0.4)
            return False
        # One full vial blesses exactly one Ankh of the stack.
        player.blessed_ankhs += 1
        player.dew_charge = 0
        self._sfx("ankh", 0.9)
        if engine is not None:
            engine.add_burst(player.x, player.y, (250, 252, 255),
                             life=1.3, radius=2.4)
            engine.add_burst(player.x, player.y, (255, 226, 130),
                             life=1.0, radius=1.6)
            engine.add_floating(player.x, player.y - 36, "MEGÁLDVA",
                                (255, 252, 236))
        self.log.add("Ankh megáldva: halálkor 70-100% HP, 5 mp halhatatlanság.", "magic")
        self.notify("Ankh megáldva.")
        return True

    def _use_item(self, key: str) -> None:
        if is_jewel(key):
            self._equip_from_backpack(key)
            return
        if key == amulet.KEY:
            self._ask_about_amulet()
            return
        if key == "tengu_mask":
            self._use_tengu_mask()
            return
        if key == crown.KEY:
            self._use_kings_crown()
            return
        if key == "ankh":
            self.bless_ankh()
            return
        if is_wand(key):
            # From the backpack the target is still to be chosen.
            left = self.player.wand_charge.get(key, 0.0)
            if left > 0.0:
                self.notify(f"Még {left:.1f} mp a feltöltődésig.")
                return
            self.show_inventory = False
            self.show_help = False
            self._throw_previous_pause = self.paused
            self._begin_throw(key)
            return
        if is_seed(key):
            self.show_inventory = False
            self.show_help = False
            self._throw_previous_pause = self.paused
            self._begin_throw(key)
            return
        if key in ("identify", "upgrade_scroll", "remove_curse"):
            # The three scrolls open their own menu, so the 2 second rule and
            # the no-repeat rule are checked here, before any menu opens.
            reason = self.player.consume_guard(key)
            if reason:
                self.notify(reason)
                self.log.add(reason, "system")
                return
            self._sfx("scroll", 0.75)
        if is_throwable_potion(key) and key in self.player.identified_potions:
            # A known harmful draught is only ever thrown.  Activating it from
            # a quick slot or the backpack starts the same floor-targeting
            # mode as the throw menu; the backpack closes so its clicks reach
            # the floor instead of being eaten by the panel.  An *unknown*
            # draught falls through to engine.use_item: the hero drinks it.
            self.show_inventory = False
            self.show_help = False
            self._throw_previous_pause = self.paused
            self._begin_throw(key)
            return
        if key == "identify":
            if self.player.identify_scroll(key):
                self.log.add("Felismerted: Azonosítás tekercse.", "magic")
            self._open_identify_menu()
            return
        if key == "upgrade_scroll":
            if self.player.identify_scroll(key):
                self.log.add("Felismerted: Fejlesztési tekercs.", "magic")
            self._open_upgrade_menu()
            return
        if key == "remove_curse":
            if self.player.identify_scroll(key):
                self.log.add("Felismerted: Átoktörés tekercse.", "magic")
            if not self._cursed_items():
                self.log.add("Nincs átkozott felszerelés - a tekercs megmarad.",
                             "system")
                self.notify("Nincs mit megtörni.")
                return
            self._open_curse_menu()
            return
        self.engine.use_item(key)

    # ------------------------------------------------------------------
    # Yendor's amulet: end the run here, or carry it to the surface
    # ------------------------------------------------------------------
    def _take_amulet(self, item) -> bool:
        if item not in self.level.items:
            return False
        self.level.items.remove(item)
        self.player.add_item(amulet.KEY)
        amulet.begin(self.player)
        self._clear_path()
        self._sfx("level_up", 0.9)
        self.engine.add_burst(self.player.x, self.player.y, (120, 240, 150), life=1.8, radius=3.0)
        self.log.add("Tiéd Yendor Amulettje!", "boss")
        self._ask_about_amulet()
        return True

    def _ask_about_amulet(self) -> None:
        player = self.player
        if player is None or self.state != "playing" or player.item_count(amulet.KEY) <= 0:
            return
        ascent = amulet.begin(player)
        self.show_inventory = False
        if self.floor < amulet.HALL:
            stage, left = amulet.STAGES[ascent.stage], amulet.left_to_kill(player, self.floor)
            need = f" Ezen a szinten még {left} ellenséget kell legyőznöd." if left else ""
            self.show_popup("Yendor Amulettje", f"Az átok színe: {stage.name}. {stage.effect}{need}")
            return
        self.show_choice_popup(
            "Yendor Amulettje",
            "Megszerezted, amiért lejöttél. Itt véget érhet a történeted, vagy felviheted az "
            "Amulettet a felszínre. Eldobni nem tudod, és átok ül rajta: minden szinten győzz le "
            "legalább 3 ellenséget, mielőtt továbbmész, különben az átok erősödik.",
            (("climb", "Felviszem"), ("end", "Vége a játéknak")),
            handler=self._on_amulet_choice)
        self.popup["escape"] = "climb"      # a hasty key never ends the run

    def _on_amulet_choice(self, action: str) -> None:
        if action == "end":
            self.state = "victory"
            self._play_finale()
            self.paused = False
        elif action == "climb":
            self.log.add("Elindulsz fölfelé az Amulettel.", "system")
            self.log.add("Az átok a 20., 15., 10. és 5. szinten pihen.", "system")
            self.notify("Vidd fel az Amulettet a felszínre!")

    def _begin_ending(self) -> None:
        """The hero steps out into the daylight with the amulet."""
        from game.ui.ending import Ending
        self.state = "ending"
        self.paused = False
        self.player.moving = self.player.sprinting = False
        self._clear_path()
        self.ending = Ending(self.player.hero_class)
        self._play_finale()

    def _draw_ending(self) -> None:
        self.ending.draw(self.canvas)
        self._cursor_kind = "arrow"
        if self.state == "crowned":
            ui = self._menu_overlay
            if ui is None:
                ui = self._menu_overlay = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
            ui.fill((0, 0, 0, 0))
            self.hud.draw_crowned(ui, self, self.mouse_pos, self.ending.over_for)
            self._composite_menu_overlay(ui)
            self._draw_cursor()

    def _finish_ending(self) -> None:
        self.state = "crowned"              # the feast goes on behind the words

    # ------------------------------------------------------------------
    # Tengu mask: final Warrior path (Gladiator / Kensai)
    # ------------------------------------------------------------------
    def _use_tengu_mask(self) -> None:
        player = self.player
        if player is None or self.state != "playing":
            return
        paths = subclass_choices(player.hero_class)
        if not paths:
            if player.hero_class in SUBCLASSES:
                self.notify("Az utadat már kiválasztottad.")
            else:
                self.notify(f"A(z) {player.class_name} útjai még készülnek - "
                            "a maszk megmarad.")
            return
        if player.item_count("tengu_mask") <= 0:
            return
        self.show_choice_popup(
            "Tengu maszkja",
            f"A maszk feloldja a(z) {player.class_name} rejtett útját. Válassz: "
            f"{paths[0].name} vagy {paths[1].name}. A döntés végleges, és a "
            "maszk füstként eltűnik.",
            (*((path.key, path.name) for path in paths), ("cancel", "Mégse")),
            handler=self._on_mask_choice,
        )

    def _use_kings_crown(self) -> None:
        """One of three powers for good; the worn armour turns into heroic armour."""
        player = self.player
        if player is None or self.state != "playing" or player.item_count(crown.KEY) <= 0:
            return
        reason = crown_powers.refusal_to_wear(player)
        if reason:
            self.notify(reason)
            self.log.add(reason, "system")
            return
        powers = crown.choices(player.hero_class)
        self.show_choice_popup(
            "A Törp Király koronája",
            "\n".join((*(f"{power.name}: {power.description}" for power in powers),
                       "A választás végleges, a korona elporlad." + (
                           "" if player.is_kensai else " A viselt páncélod minden tulajdonsága megmarad."))),
            (*((power.key, power.name) for power in powers), ("cancel", "Mégse")),
            handler=self._on_crown_choice)

    def _on_crown_choice(self, action: str) -> None:
        player = self.player
        if player is None or not crown_powers.accept(player, action):
            return
        name = crown.ALL[action].name
        self._sfx("armor_on", 0.95)
        if self.engine is not None:
            self.engine.add_burst(player.x, player.y, (250, 212, 104), life=1.6, radius=2.6)
            self.engine.add_floating(player.x, player.y - 36, "HŐSI PÁNCÉL", (250, 212, 104))
        self.log.add("A korona felizzik és elporlad, a páncélod átalakul.", "magic")
        self.log.add(f"Új képesség: {name}.", "boss")
        self.notify(f"Új képesség: {name}")

    def _offer_crown_transfer(self, old: str) -> None:
        """Another armour over the heroic one: the magic may move, the old one is lost."""
        self.show_choice_popup(
            "Hősi páncél",
            "A korona varázsa átköltözhet az új páncélodba. A régi ekkor elporlad. "
            "Nélküle a korona képessége nem működik.",
            (("move", "Átviszem"), ("cancel", "Mégse")),
            handler=lambda action: self._on_crown_transfer(action, old))

    def _on_crown_transfer(self, action: str, old: str) -> None:
        if action == "move" and crown_powers.transfer(self.player, old):
            self._sfx("armor_on", 0.95)
            self.engine.add_burst(self.player.x, self.player.y, (250, 212, 104), life=1.2, radius=2.2)
            self.log.add("A korona varázsa az új páncélodba költözött.", "magic")

    def _on_mask_choice(self, action: str) -> None:
        player = self.player
        if player is None or action not in {
                path.key for path in subclass_choices(player.hero_class)}:
            return
        if not player.consume("tengu_mask"):
            return
        if not player.become_subclass(action):
            return
        self.quick_swap_slot = None
        self.super_slot_selected = None
        # Smoke effect: the mask burns away into a puff of grey smoke.
        engine = self.engine
        if engine is not None:
            engine.add_burst(player.x, player.y, (146, 146, 160), life=1.4, radius=2.4)
            engine.add_burst(player.x, player.y, (206, 206, 216), life=1.8, radius=1.5)
            engine.add_floating(player.x, player.y - 34, "FÜST", (196, 196, 206))
            engine.log.add("A Tengu maszkja füstként eltűnik.", "magic")
        self.log.add(f"Végleges kaszt: {player.class_name}.", "boss")
        self.log.add(f"{player.class_name}: {player.class_title}.", "system")
        self.notify(f"Kaszt: {player.class_name} (végleges)")
        if player.proficiency_points > 0:
            player.proficiency_pending = True
            self._open_proficiency_menu()

    # ------------------------------------------------------------------
    # Skill tree window
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Alchemy pot: three seeds in, one potion out
    # ------------------------------------------------------------------
    POT_RANGE = 1.75

    def _reset_alchemy(self) -> None:
        self.alchemy_open = False
        self.alchemy_slots: list[str] = []
        self.alchemy_result: str | None = None

    def _pot_at(self, world):
        """The pot under a world point; only once the hero has seen it."""
        tile = (int(world[0] // TILE), int(world[1] // TILE))
        return tile if tile in self.level.explored \
            and tile in alchemy.pots(self.level) else None

    def _pot_nearby(self):
        return next((pot for pot in alchemy.pots(self.level) if self.player.distance_to(
            ((pot[0] + 0.5) * TILE, (pot[1] + 0.5) * TILE)) <= self.POT_RANGE * TILE), None)

    def _walk_to_pot(self, pot) -> None:
        if self._pot_nearby() == pot:
            self._open_alchemy()
            return
        # The pot itself is solid: go to the closest free tile beside it.
        beside = [((pot[0] + ox + 0.5) * TILE, (pot[1] + oy + 0.5) * TILE)
                  for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        beside = [spot for spot in beside
                  if self.level.can_stand(*spot, self.player.radius)]
        for spot in sorted(beside, key=self.player.distance_to):
            self._set_path(spot, ("pot", pot))
            if self.path:
                return

    def _open_alchemy(self) -> None:
        if self.alchemy_open or self.player is None or self.state != "playing":
            return
        self._clear_path()
        self._reset_alchemy()
        self.alchemy_open = True
        self._sfx("ui_click", 0.55)

    def _close_alchemy(self) -> None:
        # Seeds in the pot never left the backpack, so nothing is lost.
        self._reset_alchemy()
        self._sfx("ui_click", 0.45)

    def _click_alchemy(self, pos) -> None:
        action, value = next((what for rect, what in reversed(self.hud.alchemy_rects)
                              if rect.collidepoint(pos)), (None, None))
        slots = self.alchemy_slots
        if action == "add":
            if len(slots) < alchemy.SEEDS_NEEDED \
                    and slots.count(value) < self.player.item_count(value):
                slots.append(value)
                self.alchemy_result = None
                self._sfx("ui_click", 0.5)
        elif action == "remove":
            if value < len(slots):
                slots.pop(value)
                self._sfx("ui_click", 0.45)
        elif action == "clear":
            slots.clear()
        elif action == "brew":
            self._brew()
        elif action == "close":
            self._close_alchemy()

    def _brew(self) -> None:
        potion = alchemy.brew(self.engine, self.player, self.alchemy_slots)
        if potion is None:
            self.notify("Három mag kell a főzéshez.")
            return
        name = item_display_name(potion, self.player)
        self.alchemy_result = potion
        # The same mixture stays in the pot while there are seeds for it.
        if not alchemy.can_afford(self.player, self.alchemy_slots):
            self.alchemy_slots = []
        self._sfx("drink", 0.7)
        self.log.add(f"Főzés: {name}.", "loot")

    def _open_talent_menu(self) -> None:
        if self.talent_menu or self.player is None or self.state != "playing":
            return
        self._talent_previous_pause = self.paused
        self.talent_menu = True
        self.talent_selected = None
        self.talent_tip = None
        self.paused = True

    def _close_talent_menu(self) -> None:
        self.talent_menu = False
        self.talent_tip = None
        self.paused = self._talent_previous_pause

    def _click_talent_menu(self, pos, button: int = 1) -> None:
        """Left click selects or learns, right click shows the details."""
        if button == 3:
            key = next((name for rect, name in self.hud.talent_rects
                        if rect.collidepoint(pos)), None)
            shown = self.talent_tip[0] if self.talent_tip else None
            self.talent_tip = (key, tuple(pos)) if key and key != shown else None
            return
        self.talent_tip = None
        if button != 1:
            return
        if self.hud.talent_close_rect.collidepoint(pos):
            self._close_talent_menu()
        elif self.hud.talent_learn_rect.collidepoint(pos):
            self._learn_selected_talent()
        else:
            for rect, key in self.hud.talent_rects:
                if rect.collidepoint(pos):
                    self.talent_selected = key
                    break

    def _learn_selected_talent(self) -> int:
        """Spend a point on the selected talent (final)."""
        key = self.talent_selected or ""
        rank = self.player.learn_talent(key) if self.player is not None else 0
        if not rank:
            return 0
        talent = TALENTS[key]
        self.log.add(f"Képesség: {talent.name} +{rank} - {talent.ranks[rank - 1]}.",
                     "system")
        if talent.active and rank == 1 and key not in self.player.quick_slots:
            self.notify(f"{talent.name}: tartsd nyomva az 1-6 gombok egyikét, "
                        "és tedd gyorshelyre.")
        else:
            self.notify(f"{talent.name} +{rank}")
        return rank

    def _can_strike(self, target, style) -> bool:
        """In weapon reach, or within a prepared Bérgyilkos' shadow blink."""
        if self.engine.in_reach(self.player, target, style):
            return True
        blink = talents.blink_range(self.player)
        return bool(blink and not style.ranged
                    and self.player.distance_tiles(target) <= blink + style.reach
                    and self.level.has_los((self.player.x, self.player.y),
                                           (target.x, target.y)))

    def _use_combo(self, index: int) -> bool:
        if self.player is None or self.engine is None or self.state != "playing":
            return False
        if self.paused:
            self.engine.log.add("A kombó szünetben nem indítható.", "combat")
            return False
        return perform_combo(self.engine, index)

    # ------------------------------------------------------------------
    # Kensai weapon proficiency popup (small yellow dots)
    # ------------------------------------------------------------------
    def _open_proficiency_menu(self) -> None:
        if self.proficiency_menu or self.player is None:
            return
        self._proficiency_previous_pause = self.paused
        self.proficiency_menu = True
        self.paused = True
        self.hud.proficiency_page = 0
        self.log.add(
            f"Fegyver-járatosság: {self.player.proficiency_points} pont vár "
            "elosztásra.", "system")

    def _close_proficiency_menu(self) -> None:
        if self.player is not None and self.player.proficiency_points > 0:
            self.notify("Előbb oszd el az összes fegyver-járatosság pontot.")
            return
        self.proficiency_menu = False
        self.paused = self._proficiency_previous_pause

    def _allocate_proficiency(self, category: str) -> int:
        player = self.player
        if player is None or category not in PROFICIENCY_NAMES:
            return 0
        level = player.spend_proficiency_point(category)
        if level:
            name = PROFICIENCY_NAMES[category]
            rank = proficiency_rank(level)
            self.log.add(f"Fegyver-járatosság: {name} — {rank}.", "system")
            self.notify(f"{name}: {rank}")
            if player.proficiency_points <= 0:
                self._close_proficiency_menu()
        return level

    # ------------------------------------------------------------------
    # Scroll of Remove Curse: choose one cursed piece to free
    # ------------------------------------------------------------------
    def _cursed_items(self) -> list[tuple[str, str]]:
        """Cursed equipped/backpack pieces as ``(kind, key)`` pairs."""
        player = self.player
        if player is None:
            return []
        found: list[tuple[str, str]] = []
        seen: set[str] = set()
        for kind, key in (("weapon", player.weapon_key),
                          ("armor", player.armor_key),
                          ("helm", player.helm_key),
                          ("shield", player.shield_key),
                          ("ring", player.ring_key_1), ("ring", player.ring_key_2)):
            if key and is_cursed(key) and gear_curse_visible(key, player) \
                    and key not in seen:
                seen.add(key)
                found.append((kind, key))
        for key in sorted(player.inventory):
            base = player.gear_base(key)
            if is_cursed(key) and gear_curse_visible(key, player) \
                    and key not in seen and player.item_count(key) > 0:
                if base in WEAPONS:
                    kind = "weapon"
                elif base in ARMORS:
                    kind = "helm" if is_helm(base) else "armor"
                elif base in SHIELDS:
                    kind = "shield"
                elif is_ring(base):
                    kind = "ring"
                else:
                    continue
                seen.add(key)
                found.append((kind, key))
        return found

    def _open_curse_menu(self) -> None:
        if self.player.item_count("remove_curse") <= 0:
            self.log.add("Nincs nálad átoktörő tekercs.", "system")
            return
        self._curse_previous_pause = self.paused
        self.curse_menu = True
        self.paused = True
        self.hud.curse_scroll = 0

    def _close_curse_menu(self) -> None:
        self.curse_menu = False
        self.paused = getattr(self, "_curse_previous_pause", False)

    def _apply_curse_removal(self, target) -> None:
        """Free one cursed piece: the -N curse becomes a +N upgrade."""
        if isinstance(target, (tuple, list)) and len(target) == 2:
            kind, key = str(target[0]), str(target[1])
        else:
            kind, key = "weapon", str(target)
        if not is_cursed(key):
            self._close_curse_menu()
            return
        if not self.player.consume("remove_curse"):
            self._close_curse_menu()
            self.log.add("Nincs nálad átoktörő tekercs.", "system")
            return
        self.player.note_consumed()
        talents.scroll_read(self.engine, self.player, "remove_curse")
        result = self.player.break_curse(key)
        if result is None:
            self._close_curse_menu()
            return
        new_key, curse, level = result
        self._cursed_announced.discard(key)
        name = item_display_name(new_key, self.player)
        self.engine.spawn_curse_smoke(self.player, "out", life=1.8)
        self.log.add(f"Átoktörés: {name} -{curse} -> +{level}.", "magic")
        self.notify(f"Átok megtörve: {name} +{level}")
        self.engine.add_floating(self.player.x, self.player.y - 40,
                                 f"ÁTOK TÖRVE  +{level}", (245, 245, 245))
        self._close_curse_menu()

    # ------------------------------------------------------------------
    # Scroll of Identify: the hero picks one unknown item to unveil
    # ------------------------------------------------------------------
    def _unidentified_items(self) -> list[str]:
        """Unknown potions, scrolls and unread enchantments in the pack."""
        player = self.player
        if player is None:
            return []
        found: list[str] = []
        candidates: list[str] = list(player.inventory)
        for gear in (player.weapon_key, player.armor_key, player.helm_key,
                     player.shield_key):
            if gear and gear not in candidates:
                candidates.append(gear)
        for key in candidates:
            base = split_upgrade(key)[0]
            if base in WEAPONS or base in ARMORS or base in SHIELDS:
                if key != player.weapon_key and player.item_count(key) <= 0:
                    continue
            elif player.item_count(key) <= 0:
                continue
            if base in POTION_KEYS:
                known = base in player.identified_potions
            elif base in SCROLL_KEYS:
                known = base in player.identified_scrolls
            elif item_is_equipment(key):
                known = player.gear_fully_identified(key)
            else:
                continue
            if not known:
                found.append(key)
        found.sort(key=lambda key: item_display_name(key, player))
        return found

    def _open_identify_menu(self) -> None:
        if self.player is None:
            return
        if self.player.item_count("identify") <= 0:
            self.log.add("Nincs nálad azonosítás tekercs.", "system")
            return
        if not self._unidentified_items():
            self.log.add("Nincs ismeretlen tárgy - a tekercs megmarad a "
                         "hátizsákban.", "system")
            self.notify("Nincs mit azonosítani - a tekercs megmarad")
            return
        self._identify_previous_pause = self.paused
        self.identify_menu = True
        self.paused = True
        self.hud.identify_scroll = 0

    def _close_identify_menu(self) -> None:
        self.identify_menu = False
        self.paused = getattr(self, "_identify_previous_pause", False)

    def _apply_identification(self, key: str) -> None:
        """Unveil one picked item; a scroll type reveals every copy."""
        player = self.player
        if player is None or not key:
            self._close_identify_menu()
            return
        if not player.consume("identify"):
            self._close_identify_menu()
            self.log.add("Nincs nálad azonosítás tekercs.", "system")
            return
        player.note_consumed()
        talents.scroll_read(self.engine, player, "identify")
        base = split_upgrade(key)[0]
        if base in POTION_KEYS:
            player.identify_potion(base)
            name = CONSUMABLES[base].name
            detail = f"{name} - ennek minden példánya ismert lett"
        elif base in SCROLL_KEYS:
            player.identify_scroll(base)
            name = CONSUMABLES[base].name
            detail = (f"a(z) {name} rúnája - a tekercsfajta minden példánya "
                      "ismert lett")
        else:
            player.reveal_gear_metadata(key)
            detail = item_display_name(key, player)
        self.engine.add_floating(self.player.x, self.player.y - 34,
                                 "FELISMERVE", (236, 224, 150))
        self.log.add(f"Azonosítás tekercs: {detail}.", "magic")
        self.notify(f"Felismerve: {detail[:52]}")
        self._close_identify_menu()

    # ------------------------------------------------------------------
    # Thrown harmful draughts: a lingering area attack on the floor
    # ------------------------------------------------------------------
    THROW_RANGE_TILES = 8.0

    def _harmful_items(self) -> list[str]:
        player = self.player
        if player is None:
            return []
        keys = [key for key in player.inventory
                if is_throwable_potion(key) and player.item_count(key) > 0
                and key in player.identified_potions]
        keys.sort(key=lambda key: item_display_name(key, player))
        return keys

    def _open_throw_menu(self) -> None:
        if self.player is None:
            return
        if not self._harmful_items():
            self.log.add("Nincs ártalmas ital.", "system")
            return
        self._throw_previous_pause = self.paused
        self.throw_menu = True
        self.paused = True

    def _close_throw_menu(self) -> None:
        self.throw_menu = False
        self.paused = getattr(self, "_throw_previous_pause", False)

    def _begin_throw(self, key: str) -> None:
        """Pick the draught, then click the floor tile to shatter it on."""
        if self.player is None or not (is_throwable_potion(key) or is_wand(key)
                                          or is_seed(key)) \
                or self.player.item_count(key) <= 0:
            self._close_throw_menu()
            return
        self.throw_menu = False
        self.throw_aim = key
        self.log.add(f"{item_display_name(key, self.player)}: válassz célt "
                     "(Esc: mégse).", "system")

    def _cancel_throw_aim(self) -> None:
        self.throw_aim = None
        self.paused = getattr(self, "_throw_previous_pause", False)

    def _throw_at(self, world) -> bool:
        player = self.player
        key = self.throw_aim
        if player is None or key is None or world is None:
            return False
        if is_wand(key):
            self._cancel_throw_aim()
            return wands.zap(self.engine, key, world)
        if is_seed(key):
            thrown = plants.throw_seed(self.engine, key, world)
            if thrown:
                self._cancel_throw_aim()
            return thrown
        distance = math.hypot(world[0] - player.x, world[1] - player.y)
        if distance > self.THROW_RANGE_TILES * TILE:
            self.notify("Túl messze (max 8 csempe).")
            return False
        thrown = self.engine.throw_potion(key, world[0], world[1])
        self._cancel_throw_aim()
        return thrown

    # ------------------------------------------------------------------
    # Scroll of Upgrade: pick a weapon, raise its upgrade level
    # ------------------------------------------------------------------
    def _open_upgrade_menu(self) -> None:
        if self.player.item_count("upgrade_scroll") <= 0:
            self.log.add("Nincs nálad fejlesztési tekercs.", "system")
            return
        self._upgrade_previous_pause = self.paused
        self.upgrade_menu = True
        self.paused = True
        self.hud.upgrade_page = 0

    def _close_upgrade_menu(self) -> None:
        self.upgrade_menu = False
        self.paused = getattr(self, "_upgrade_previous_pause", False)

    def _apply_upgrade(self, target) -> None:
        """Upgrade a weapon or armour row chosen in the scroll menu."""
        if isinstance(target, (tuple, list)) and len(target) == 2:
            kind, key = str(target[0]), str(target[1])
        else:
            kind, key = "weapon", str(target)
        if kind == "weapon" and key not in self.player.weapons:
            self._close_upgrade_menu()
            return
        if kind != "weapon" and key not in self.player.inventory:
            self._close_upgrade_menu()
            return
        current = (split_upgrade(key)[1] if kind in ("wand", "ring") else
                   self.player.weapon_upgrade(key) if kind == "weapon"
                   else self.player.armor_upgrade(key))
        if is_cursed(key):
            # The Upgrade scroll has a 33% chance to shatter the curse; on a
            # success the penalty itself becomes the positive upgrade.
            if self.engine.rng.random() < 0.33:
                if not self.player.consume("upgrade_scroll"):
                    self._close_upgrade_menu()
                    self.log.add("Nincs nálad fejlesztési tekercs.", "system")
                    return
                self.player.note_consumed("upgrade_scroll")
                talents.scroll_read(self.engine, self.player, "upgrade_scroll")
                result = self.player.break_curse(key)
                if result is not None:
                    new_key, curse, level = result
                    self._cursed_announced.discard(key)
                    self.engine.spawn_curse_smoke(self.player, "out", life=1.8)
                    self.log.add(f"Fejlesztési tekercs: átok megtört - {item_name(new_key)} -{curse} -> +{level}.", "magic")
                    self.notify(f"Átok megtörve: {item_name(new_key)}")
                    self.engine.add_floating(self.player.x, self.player.y - 40,
                                             f"ÁTOK TÖRVE  +{level}",
                                             (245, 245, 245))
                self._close_upgrade_menu()
                return
            if gear_curse_visible(key, self.player):
                self.log.add("Fejlesztés: az átok megmaradt.", "system")
        top = upgrade_limit(split_upgrade(key)[0])
        if current >= top:
            self.notify(f"{item_name(key)}: +{top} a max.")
            self.log.add(f"{item_name(key)}: +{top} a max.", "system")
            self._close_upgrade_menu()
            return
        if not self.player.consume("upgrade_scroll"):
            self._close_upgrade_menu()
            self.log.add("Nincs nálad fejlesztési tekercs.", "system")
            return
        self.player.note_consumed("upgrade_scroll")
        talents.scroll_read(self.engine, self.player, "upgrade_scroll")
        if kind == "wand":
            level = self.player.upgrade_wand(key)
            name = WANDS[split_upgrade(key)[0]].name
            perfect = (f"erősebb hatás, töltés "
                       f"{recharge_time(self.player.last_upgraded_key):.2f} mp")
        elif kind == "ring":
            level = self.player.upgrade_ring(key)
            name, perfect = item_name(split_upgrade(key)[0]), "erősebb hatás"
        elif kind == "weapon":
            level = self.player.upgrade_weapon(key)
            name = WEAPONS[self.player.gear_base(key)].name
            perfect = "sebzés és találat javul"
        else:
            level = self.player.upgrade_armor(key)
            upgraded = self.player.last_upgraded_key
            base = self.player.gear_base(upgraded)
            if base in ARMORS and ARMORS[base].slot != "helm":
                # Choosing a body-armour row puts the improved piece on.
                self.player.armor_key = upgraded
            name = (ARMORS if self.player.gear_base(key) in ARMORS else SHIELDS)[
                self.player.gear_base(key)].name
            perfect = "AC javul, erőigény csökken, állapot helyreáll"
        # An unknown piece grows by one, but from where stays its secret.
        if kind == "wand" or self.player.gear_fully_identified(self.player.last_upgraded_key):
            reached = f"+{level}"
        else:
            reached = "erősebb lett"
        self.log.add(f"Fejlesztési tekercs: {name} {reached} ({perfect}).", "loot")
        self.notify(f"{name} {reached}")
        self.engine.add_floating(self.player.x, self.player.y - 24,
                                 reached if reached[0] == "+" else "+1", (120, 230, 130))
        self._close_upgrade_menu()

    def _execute_order(self, order: tuple) -> None:
        kind = order[0]
        if kind == "attack":
            target = order[1]
            if target is not None and not target.alive:
                return
            aim = (target.x, target.y) if target else None
            self.engine.player_attack(target, aim=aim)
        elif kind == "ability":
            key, aim = order[1], order[2]
            self.engine.begin_ability(key, aim=aim)
        elif kind == "item":
            # Queued uses take the same path as live ones, so a Scroll of
            # Upgrade or Remove Curse still opens its picker instead of
            # firing straight into the engine.
            self._use_item(order[1])
        elif kind == "throw_weapon":
            self._throw_weapon(order[1], order[2])
        elif kind == "seed":
            plants.throw_seed(self.engine, order[1], order[2])
        elif kind == "zap":
            wands.zap(self.engine, order[1], order[2])
        elif kind == "equip":
            # The queued equip keeps the automatic shield stow and the cursed
            # shield popup of the live path.
            self._equip_from_backpack(order[1])

    # ------------------------------------------------------------------
    # Menu actions, saving
    # ------------------------------------------------------------------
    def _menu_action(self, action: str, payload=None) -> None:
        self._sfx("ui_click", 0.5)
        if action == "new":
            self.menu.state = "classes"
            self.menu.message = ""
        elif action == "load":
            self.menu.refresh_saves()
            self._report_save_notices()
            self.menu.state = "load"
        elif action == "settings":
            self.menu.state = "settings"
        elif action == "class":
            self.menu.selected = str(payload)
        elif action == "start":
            self.start_new_game(str(payload or self.menu.selected))
        elif action == "back":
            self.menu.state = "root"
            self.menu.message = ""
        elif action == "quit":
            if self.mode == "menu":
                self.exit_from_main_menu()
            else:
                self.request_quit()
        elif action == "load_path":
            try:
                data = load_game_file(self, str(payload))
            except SaveError as exc:
                self.menu.refresh_saves()
                self.menu.message = str(exc)
                self.notify(f"Betöltés sikertelen: {exc}")
            else:
                self.mode = "playing"
                self.state = "playing"
                self.show_menu = False
                self.proficiency_menu = False
                self.paused = False
                self._clear_path()
                self.audio.stop_menu()
                self._start_transition("load")
                self.notify(f"Betöltve: {data.class_name}, {data.floor}. szint")
        elif action == "resume":
            self.show_menu = False
            self.paused = False
        elif action == "save_pick":
            self.open_save_slots()
        elif action == "volume_down":
            self.audio.nudge_volume(-0.1)
            self.persist_settings()
        elif action == "volume_up":
            self.audio.nudge_volume(0.1)
            self.persist_settings()
        elif action == "toggle_mute":
            self.audio.toggle_mute()
            self.persist_settings()
        elif action in ("sfx_down", "sfx_up"):
            delta = -0.1 if action == "sfx_down" else 0.1
            self.audio.nudge_sfx_volume(delta)
            self.persist_settings()
            self._sfx("ui_page", 0.6)
        elif action == "toggle_sfx_mute":
            self.audio.toggle_sfx_mute()
            self.persist_settings()
            self._sfx("ui_click", 0.6)
        elif action == "fullscreen_toggle":
            self._toggle_fullscreen()
        elif action == "main_menu":
            self.to_main_menu()
        elif action == "quit_game":
            self.request_quit()
        elif action == "bind":
            self.menu.capture = str(payload)
        elif action == "cycle_mouse":
            self.mouse_move = (self.mouse_move + 1) % 3
            self.persist_settings()
        elif action == "camera_toggle":
            self._toggle_camera_mode(persist=True)
        elif action == "camzoom_in":
            self.renderer.camera.zoom(-1.0)
            self.persist_settings()
        elif action == "camzoom_out":
            self.renderer.camera.zoom(1.0)
            self.persist_settings()
        elif action in ("sens_down", "sens_up"):
            delta = -0.1 if action == "sens_down" else 0.1
            self.mouse_sensitivity = max(0.4, min(2.5,
                                                self.mouse_sensitivity + delta))
            self.persist_settings()
        elif action == "keybinds":
            self.show_menu = False
            self.show_keys = True
            self._capture_action = None
            self._capture_release_key = None
            self.keybind_feedback = None
            self.hud.keybind_scroll = 0.0
            self.paused = True
        elif action == "toggle_weather_auto":
            self.weather_auto = not bool(self.weather_auto)
            self.persist_settings()
            label = ("Időjárás: Automatikus (Dátum/Óra)"
                     if self.weather_auto else "Időjárás: Kikapcsolva")
            if self.mode == "menu":
                self.menu._set_feedback(label, True)
        elif action == "weather_intensity":
            frac = 0.0 if payload is None else float(payload)
            self.set_weather_intensity(int(round(max(0.0, min(1.0, frac)) * 100)),
                                       persist=True)
        elif action in ("weather_intensity_down", "weather_intensity_up"):
            delta = -5 if action == "weather_intensity_down" else 5
            self.set_weather_intensity(self.weather_precipitation + delta,
                                       persist=True)
        elif action == "reset_keys":
            self.keybinds.reset()
            if self.mode == "menu":
                self.menu._set_feedback("Minden billentyű az alapértelmezésre állt.", True)
            else:
                self.keybind_feedback = {
                    "message": "Minden billentyű az alapértelmezésre állt.",
                    "ok": True, "until": pygame.time.get_ticks() + 2600}
        elif action == "save_settings":
            self.persist_settings()
            self.menu.state = "root"
            self.menu.message = ""

    def set_weather_intensity(self, percent: int, persist: bool = True) -> int:
        """Set the main-menu precipitation slider (0-100%) and sync it."""
        try:
            value = max(0, min(100, int(round(float(percent)))))
        except (TypeError, ValueError):
            value = 70
        self.weather_precipitation = value
        if persist:
            self.persist_settings()
        if self.mode == "menu":
            self.menu._set_feedback(f"Csapadék-intenzitás: {value}%", True)
        return value

    # ------------------------------------------------------------------
    # Quit confirmation (Save / Cancel / Quit) for an in-game exit
    # ------------------------------------------------------------------
    def _main_menu_exit_without_save(self) -> bool:
        """True only when the main-menu exit guard forbids every save."""
        mode = getattr(self, "main_menu_exit_mode",
                       MainMenuExitMode.QUIT_WITHOUT_SAVE)
        menu = getattr(self, "menu", None)
        menu_mode = getattr(menu, "exit_mode", mode)
        allow = bool(getattr(self, "allowSaveOnExit", False)
                     or getattr(menu, "allowSaveOnExit", False))
        return (mode is MainMenuExitMode.QUIT_WITHOUT_SAVE
                and menu_mode is MainMenuExitMode.QUIT_WITHOUT_SAVE
                and not allow)

    def exit_from_main_menu(self) -> None:
        """Main-menu Kilépés: exit at once with zero save or confirmation."""
        if self.mode != "menu":
            return
        if not self._main_menu_exit_without_save():
            self._open_quit_confirm()
            return
        self.quit_confirm = False
        self.save_slot_menu = None
        self.show_menu = False
        self.popup = None
        self._exited_from_main_menu = True
        self.running = False

    def _open_quit_confirm(self) -> None:
        if self.quit_confirm:
            return
        self._quit_previous_pause = self.paused
        self.quit_confirm = True
        self.save_slot_menu = None
        if self.mode == "playing":
            self.paused = True
            self.show_menu = False

    def request_quit(self) -> None:
        """Window X / Quit: instant and save-free on the main menu; in game
        the 3-way Save / Cancel / Quit dialog stays in charge."""
        if self.mode == "menu":
            if self._main_menu_exit_without_save():
                self.exit_from_main_menu()
            else:
                self._open_quit_confirm()
            return
        self._open_quit_confirm()

    def _quit_action(self, action: str) -> None:
        if action == "quit_cancel":
            self.quit_confirm = False
            if self.mode == "playing":
                self.paused = False
            return
        if action == "quit_save":
            # Never force slot_1: the picker refuses (and says why) when the
            # hero cannot be saved, and closes this dialog once it opens.
            self.open_save_slots(after="quit")
            return
        if action == "quit_exit":
            self.quit_confirm = False
            self.running = False

    # ------------------------------------------------------------------
    # Save-slot picker (HUD Save button, Escape menu, exit dialog)
    # ------------------------------------------------------------------
    def _log_notice(self, message: str) -> None:
        """Toast plus system log: the two always carry the same text."""
        self.notify(message)
        self.log.add(message, "system")

    def _report_save_notices(self) -> None:
        """Show (and log) corrupt/migrated save notices queued by the loader."""
        for notice in take_save_notices():
            self._log_notice(notice)

    def open_save_slots(self, after: str = "close") -> None:
        reason = save_block_reason(self)
        if reason is not None:
            self._log_notice(reason)
            return
        self._save_previous_pause = self.paused
        self.save_slot_menu = {"after": after, "confirm": 0}
        self.save_slot_menu["slots"] = list_slots()
        self._report_save_notices()
        self.quit_confirm = False
        self.show_menu = False
        self.show_inventory = False
        self.show_help = False
        self.upgrade_menu = False
        self.curse_menu = False
        self.paused = True

    def close_save_slots(self) -> None:
        after = (self.save_slot_menu or {}).get("after")
        self.save_slot_menu = None
        if after == "quit":
            self.quit_confirm = True
            self.paused = True
            return
        self.paused = getattr(self, "_save_previous_pause", False)

    def _save_slot_choose(self, slot: int) -> None:
        if self.save_slot_menu is None:
            return
        slot = max(1, min(3, int(slot)))
        slots = self.save_slot_menu.get("slots") or []
        meta = slots[slot - 1] if slot <= len(slots) else None
        confirm = int(self.save_slot_menu.get("confirm", 0) or 0)
        if meta is not None and meta.valid and confirm != slot:
            self.save_slot_menu["confirm"] = slot
            return
        self._finish_save(slot)

    def _finish_save(self, slot: int) -> None:
        after = (self.save_slot_menu or {}).get("after", "close")
        if not self.save_current_game(slot):
            return
        self.save_slot_menu = None
        if after == "quit":
            self.running = False
        else:
            self.paused = getattr(self, "_save_previous_pause", False)

    def _save_slot_action(self, action: str) -> None:
        if self.save_slot_menu is None:
            return
        if action == "cancel":
            self.close_save_slots()
        elif action == "confirm_no":
            self.save_slot_menu["confirm"] = 0
        elif action == "confirm_yes":
            slot = int(self.save_slot_menu.get("confirm", 0) or 0)
            if slot:
                self._finish_save(slot)

    def save_current_game(self, slot: int = 1) -> bool:
        if self.player is None or self.level is None:
            return False
        reason = save_block_reason(self)
        if reason is not None:
            self._log_notice(reason)
            return False
        try:
            path = save_game(self, slot)
        except SaveError as exc:
            self._log_notice(f"Mentés sikertelen: {exc}")
            return False
        self.log.add(f"Mentve: {path.name}", "system")
        self.notify(f"Mentve: {slot}. slot")
        return True

    def to_main_menu(self) -> None:
        self.transition = None
        self.ending = None
        self.mode = "menu"
        self.state = "menu"
        self.show_menu = False
        self.show_inventory = False
        self.show_help = False
        self.paused = False
        self.popup = None
        self.sign_popup.reset()
        self.sign_popup.reset_run()
        self.examiner.close()
        self.quit_confirm = False
        self.upgrade_menu = False
        self.curse_menu = False
        self.save_slot_menu = None
        self._clear_path()
        self.menu.state = "root"
        self.menu.refresh_saves()
        self._report_save_notices()
        self.audio.play_menu()

    def notify(self, text: str) -> None:
        self.toast_text = text
        self.toast_timer = 3.2

    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.toast_timer = max(0.0, self.toast_timer - dt)
        self._transition_cooldown = max(0.0, self._transition_cooldown - dt)
        self._update_death_show(dt)
        self.audio.update()
        if self.mode == "menu":
            self.menu.update(dt)
            return
        if self.transition is not None:
            self.mouse_pos = self._mouse_logical()
            self.transition.update(dt)
            if self.transition.done:
                self.transition = None
            return
        # The star swarms keep hovering around the unread signs.
        self.sign_popup.update(dt)
        if self.viewer_active:
            self.viewer.tick(dt)
        self._tick_quick_hold()
        modal = self.modal_active()
        self.renderer.camera.set_input_blocked(modal)
        if modal:
            # No drag or manual pan may survive an overlay opening.
            self._drag = None
        self.renderer.camera.update(dt)
        if self.ending is not None:
            self.ending.update(dt)
            if self.state == "ending" and self.ending.done:
                self._finish_ending()
        if self.state != "playing":
            if self.player is not None:
                self.player.moving = False
                self.player.sprinting = False
            return
        self.mouse_pos = self._mouse_logical()
        self._update_edge_pan(dt)
        self._update_hover()
        if self.popup is not None:
            # Dialogue freezes the hero: no walking in place behind the panel.
            if self.player is not None:
                self.player.moving = False
                self.player.sprinting = False
            return
        if self.sign_popup.is_open:
            # The sign panel freezes the hero until X or Esc closes it.
            if self.player is not None:
                self.player.moving = False
                self.player.sprinting = False
            return
        if self.cutscene is not None:
            if self.player is not None:
                self.player.moving = False
                self.player.sprinting = False
            if self.cutscene.get("kind") == "gate_sink":
                # Gate-sinking cutscene: half-side angled camera, the hero
                # walks to 3-5 tiles from the gate, all gates sink together,
                # then control returns cleanly.
                self._tick_gate_cutscene(dt)
                if self.cutscene is not None:
                    self._sync_gate_cutscene_camera(dt)
                return
            # Exit cutscene: the hero stands still while the screen sinks
            # into darkness and the next floor (Dwarf City gate) loads.
            self._tick_cutscene(dt)
            self._sync_camera(dt)
            return
        # A Kensai with unspent proficiency points gets the allocation popup
        # as soon as no other panel is in the way.
        if (self.player is not None and self.player.proficiency_points > 0
                and not self.proficiency_menu and not self.talent_menu
                and not self.alchemy_open
                and not self.paused
                and not (self.show_inventory or self.show_help or self.show_menu
                         or self.upgrade_menu or self.curse_menu
                         or self.identify_menu or self.throw_menu
                         or self.throw_aim is not None or self.quit_confirm
                         or self.shop_open or self.quick_swap_slot is not None
                         or self.save_slot_menu is not None)):
            self._open_proficiency_menu()
        if (self.paused or self.show_inventory or self.show_help or self.show_menu
                or self.upgrade_menu or self.curse_menu or self.proficiency_menu
                or self.talent_menu or self.alchemy_open or self.almanac_open
                or self.identify_menu
                or self.throw_menu or self.throw_aim is not None
                or self.quit_confirm or self.shop_open
                or self.quick_swap_slot is not None
                or self.save_slot_menu is not None):
            # A paused hero is standing still: freeze the legs, the sprint and
            # the stamina clock the same way a motionless hero is frozen.
            if self.player is not None:
                self.player.moving = False
                self.player.sprinting = False
                # The consumable wait is a UI rule, so it keeps ticking behind
                # a panel: two scrolls need no close-and-reopen of the bag.
                self.player.tick_use_cooldown(dt)
            return
        self.elapsed += dt
        self._warn_of_burden()
        if self._scene_running():
            self.player.moving = self.player.sprinting = False
            self._clear_path()
        else:
            self._move_player(dt)
        self._collect_grass_tramples()
        self._collect_floor_dewdrops()
        self._track_gear_steps()
        self._auto_open_chests()
        self._update_well()
        self._hint_at_abyss()
        self._update_shop()
        self.engine.update(dt)
        self._follow_changing_floor(dt)
        if self.engine.hero_fall:
            # Thrown over the rim by his own blast wave.
            self.engine.hero_fall = False
            if self.player.alive:
                self._jump_into_chasm()
                return
        self._maybe_start_boss_cutscene()
        if self.viewer_active:
            self.viewer.enforce()
        if not plants.bubble_active(self.engine):
            self._update_hunger(dt)
            self._update_almanac(dt)
        self._collect_loot()
        self._check_transition()
        self._camera_manual = max(0.0, self._camera_manual - dt)
        if not self._film_tengu(dt):
            self._sync_camera(dt)
        self._stairs_note_cooldown = max(0.0, self._stairs_note_cooldown - dt)
        self._music_timer -= dt
        if self._music_timer <= 0.0:
            self._music_timer = 0.5
            self._update_music()
        if self.engine.victory:
            # The eye is gone, but the run goes on: the amulet waits below.
            self.final_boss_defeated = True
        if self.engine.player_dead or not self.player.alive:
            # The Ankh gets the first word: it revives the hero, drops the rest
            # of the loot in a green rucksack and resets the explored map.
            if not self._try_ankh_revival():
                self._sfx("death", 1.0)
                self.state = "dead"
                self.paused = False
                self._begin_death_show()

    def _begin_death_show(self) -> None:
        """The hero turns to ash before the end screen appears."""
        camera = self.renderer.camera
        self.death_show = self.player.death_show = HeroDeath(self.player, self.level)
        self._death_zoom = camera.base_distance
        camera.staged = camera.view == "eyes"           # one cannot watch oneself from within
        camera.zoom_to(min(camera.base_distance, max(4.2, camera.base_distance * 0.62)))

    def _update_death_show(self, dt: float) -> None:
        show = self.death_show
        if show is None:
            return
        if self.state != "dead" or show.player is not self.player:
            # A new run or the menu: give the player's own zoom back.
            self.renderer.camera.zoom_to(self._death_zoom)
            self.renderer.camera.staged = False
            self.death_show = None
            return
        for sound in show.update(dt):
            self._sfx(sound, 0.8)

    def _update_music(self, force: bool = False) -> None:
        """Boss piece while a boss fights, a tense one on the way to a boss."""
        level = self.level
        if level is None:
            return
        boss = getattr(level, "boss", None)
        if boss_bar_engaged(level, boss, self.player):
            mood = "boss"
        elif (boss is not None and getattr(boss, "alive", False)) \
                or boss_for(min(26, self.floor + 1)) is not None:
            mood = "tense"
        else:
            mood = "ambient"
        if mood == self._music_mood and not force:
            return
        self._music_mood = mood
        self.audio.play_zone(level.zone.key, mood=mood,
                             pick=self.floor + int(getattr(level, "seed", 0) or 0) // 7)

    def _play_finale(self) -> None:
        """The closing piece once the run is won; silent when it is missing."""
        if track_paths("finale"):
            self.audio.play_zone("finale", fade_ms=2500)

    def _skip_death_show(self, click: bool = False) -> bool:
        """A deliberate key or a late click ends the scene.

        The last clicks of the fight are swallowed: they used to jump straight
        to the end screen, so hardly anybody ever saw the hero fall.
        """
        if self.state != "dead" or self.death_show is None or self.death_show.finished:
            return False
        if self.death_show.may_skip(click):
            self.death_show.skip()
        return True

    EDGE_PAN_MARGIN = 16.0
    FREE_RETURN_DISTANCE = 6.0
    CAMERA_LOOKAHEAD_MOVE = 0.85
    CAMERA_LOOKAHEAD_TARGET = 0.30
    CAMERA_LOOKAHEAD_TARGET_MAX = 1.1
    CAMERA_LOOKAHEAD_CURSOR = 0.10
    CAMERA_LOOKAHEAD_CURSOR_MAX = 0.45

    def _clamp_camera(self) -> None:
        camera = self.renderer.camera
        if self.level is None or self.player is None:
            return
        if camera.mode == "free":
            camera.clamp_free(self.level)
        else:
            camera.clamp_offset(self.level, self.player.x / TILE,
                                self.player.y / TILE)

    def _toggle_camera_mode(self, persist: bool = False) -> str:
        """One key: behind the hero, through his eyes, free."""
        following = {"follow": "first", "first": "free"}.get(self.renderer.camera.mode, "follow")
        return self._set_camera_mode(following, persist)

    def _set_camera_mode(self, mode: str, persist: bool = False) -> str:
        camera = self.renderer.camera
        self._drag = None
        mode = camera.set_mode(mode)
        if mode != "free" and self.player is not None and self.level is not None:
            self._free_anchor = None
            if mode == "first":
                camera.turn_behind(self.player.facing)
                camera.track(self.player.x / TILE, self.player.y / TILE, 0.05)
        else:
            if self.player is not None:
                self._free_anchor = (self.player.x, self.player.y)
            else:
                self._free_anchor = None
            if self.level is not None:
                camera.clamp_free(self.level)
        self.notify({"follow": "Kamera: követő, a hős háta mögül",
                     "first": "Kamera: belső nézet (jobb gombbal nézelődsz)",
                     "free": "Kamera: szabad (húzd az egérrel, V: vissza)"}[mode])
        if persist:
            self.persist_settings()
        return mode

    def _focus_on_player(self, snap: bool = False,
                         reset_profile: bool = False) -> None:
        """Return the camera to the hero, optionally resetting the profile."""
        camera = self.renderer.camera
        if reset_profile:
            camera.reset_profile(reset_yaw=True)
            camera.reset_offset()
            camera.set_lookahead(0.0, 0.0)
            camera.lookahead[0] = 0.0
            camera.lookahead[1] = 0.0
            self._camera_manual = 0.0
        if camera.mode == "free":
            camera.set_mode("follow")
        if reset_profile and self.player is not None and camera.view != "orbit":
            camera.turn_behind(self.player.facing, 1e6, 0.05)       # glides there by itself
        self._free_anchor = None
        if self.player is None or self.level is None:
            return
        if snap:
            self.renderer.focus(self.player)
            camera.reset_offset()
        else:
            camera.set_lookahead(0.0, 0.0)
            camera.lookahead[0] = 0.0
            camera.lookahead[1] = 0.0
            camera.follow(self.player.x / TILE, self.player.y / TILE,
                          self.level, smooth=True, snap_on_jump=False)

    def _reset_camera_profile(self) -> None:
        """Middle double-click: back to the default zoom, tilt and yaw."""
        camera = self.renderer.camera
        camera.reset_profile(reset_yaw=True)
        camera.reset_offset()
        camera.set_lookahead(0.0, 0.0)
        camera.lookahead[0] = 0.0
        camera.lookahead[1] = 0.0
        if camera.view != "orbit" and self.player is not None:
            camera.turn_behind(self.player.facing)
            self._camera_manual = 0.0
        self.notify("Kamera alaphelyzet")
        self.persist_settings()

    def _camera_active_target(self):
        """The visible opponent the camera should gently frame in combat."""
        player = self.player
        if player is None or self.level is None:
            return None
        pending = getattr(player, "pending", None)
        target = getattr(pending, "target", None) if pending is not None else None
        if target is not None and not (getattr(target, "alive", False)
                                       and self._enemy_visible(target)):
            target = None
        hover = self.hover_target
        if target is None and hover is not None and hover.alive \
                and self._enemy_visible(hover):
            target = hover
        if target is None and self.engine is not None:
            near = self.engine.nearest_enemy(player.x, player.y, 2.8 * TILE)
            if near is not None and near.alive and self._enemy_visible(near):
                target = near
        return target

    def _camera_lookahead_goal(self, target):
        """Small, damped focus offset towards motion, target or cursor."""
        player = self.player
        mx = my = 0.0
        if player.moving:
            facing = getattr(player, "facing", (0.0, 0.0))
            mx += facing[0] * self.CAMERA_LOOKAHEAD_MOVE
            my += facing[1] * self.CAMERA_LOOKAHEAD_MOVE
        if target is not None:
            dx = (target.x - player.x) / TILE
            dy = (target.y - player.y) / TILE
            dist = math.hypot(dx, dy)
            if dist > 1e-3:
                scale = min(self.CAMERA_LOOKAHEAD_TARGET,
                            self.CAMERA_LOOKAHEAD_TARGET_MAX / dist)
                mx += dx * scale
                my += dy * scale
        else:
            cx, cy = self._mouse_canvas()
            if (24.0 <= cx <= self.view_w - 24.0
                    and 24.0 <= cy <= self.view_h - 24.0):
                world = self._world_at(self.mouse_pos)
                if world is not None:
                    dx = (world[0] - player.x) / TILE
                    dy = (world[1] - player.y) / TILE
                    dist = math.hypot(dx, dy)
                    if 0.3 < dist <= 6.0:
                        scale = min(self.CAMERA_LOOKAHEAD_CURSOR,
                                    self.CAMERA_LOOKAHEAD_CURSOR_MAX / dist)
                        mx += dx * scale
                        my += dy * scale
        length = math.hypot(mx, my)
        if length > LOOKAHEAD_MAX:
            scale = LOOKAHEAD_MAX / length
            mx *= scale
            my *= scale
        return mx, my

    def _sync_camera(self, dt: float) -> None:
        """One place decides whether the camera follows or stays put."""
        camera = self.renderer.camera
        if self.level is None or self.player is None:
            return
        player = self.player
        hero_tx = player.x / TILE
        hero_ty = player.y / TILE
        last = self._camera_last_hero
        self._turn_by_keys(camera, dt)
        if camera.view != "orbit":
            self._stay_with_hero(camera, dt)
            last[0], last[1] = player.x, player.y
            self._free_anchor = None
            return
        target = self._camera_active_target()
        camera.update_context(self.level, hero_tx, hero_ty,
                              combat=target is not None)
        if camera.mode == "free":
            # A teleport scroll in free mode must not leave the camera on the
            # old side of the floor: cut to the hero and clamp to the map.
            if math.hypot(player.x - last[0], player.y - last[1]) > 2.75 * TILE:
                camera.snap_to_target(hero_tx, hero_ty)
                camera.clamp_free(self.level)
                camera.set_lookahead(0.0, 0.0)
                self._free_anchor = (player.x, player.y)
            last[0] = player.x
            last[1] = player.y
            camera.set_lookahead(0.0, 0.0)
            camera.clamp_free(self.level)
            if self._free_anchor is None:
                self._free_anchor = (player.x, player.y)
            elif math.hypot(player.x - self._free_anchor[0],
                            player.y - self._free_anchor[1]) > self.FREE_RETURN_DISTANCE * TILE:
                # The hero walked far away from the free camera: glide back.
                camera.set_mode("follow")
                self._free_anchor = None
                camera.follow(hero_tx, hero_ty, self.level, smooth=True,
                              snap_on_jump=False)
                self.notify("Kamera: követő (a hős elmozdult)")
            return
        last[0] = player.x
        last[1] = player.y
        self._free_anchor = None
        if player.moving and self._drag is None and self._camera_manual <= 0.0:
            # A drag/edge pan is temporary: while the hero walks, the follow
            # camera glides back onto the character instead of drifting away.
            decay = max(0.0, 1.0 - 2.5 * dt)
            camera.offset[0] *= decay
            camera.offset[1] *= decay
        look_x, look_y = self._camera_lookahead_goal(target)
        camera.set_lookahead(look_x, look_y)
        camera.follow(hero_tx, hero_ty, self.level, smooth=True)
        # Death-explosion screen shake: short deterministic camera jitter.
        engine = getattr(self, "engine", None)
        if engine is not None and getattr(engine, "shake_timer", 0.0) > 0.0:
            amp = float(engine.shake_strength) * min(
                1.0, float(engine.shake_timer) / 0.25)
            t = float(engine.shake_time)
            camera.offset[0] += math.sin(t * 71.0) * amp
            camera.offset[1] += math.cos(t * 57.0) * amp

    def _turn_by_keys(self, camera, dt: float) -> None:
        """Q and E turn the view for as long as they are held, in every view."""
        if not self._window_focused or not self._can_drag_camera():
            return
        keys = pygame.key.get_pressed()
        if self.keybinds.key("interact") in CTRL_KEYS and (keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]):
            return                              # Ctrl+Q bolts a door
        turn = (bool(keys[self.keybinds.key("camera_right") or 0])
                - bool(keys[self.keybinds.key("camera_left") or 0]))
        if turn:
            camera.rotate(turn * 2.2 * dt)
            self._camera_manual = 0.8

    def _stay_with_hero(self, camera, dt: float) -> None:
        """Behind his back or between his eyes: turn, follow, mind the walls."""
        player = self.player
        eyes = camera.view == "eyes"
        if self._drag is None and self._camera_manual <= 0.0 and player.moving:
            # Behind his back only the player turns the lens: steps are measured
            # from it, so following a side step would spin the world for ever.
            if eyes and self.path:
                camera.turn_behind(player.facing, 6.0, dt)
        if eyes and not self.path and player.pending is None and not player.statuses.stunned:
            player.facing = tuple(camera.forward)
        camera.set_lookahead(0.0, 0.0)
        camera.track(player.x / TILE, player.y / TILE, dt)
        camera.sink(stairwell.height_at(self.level, player.x, player.y), dt)
        camera.clear_walls(self._masonry, dt)

    def _edge_pan_dir(self, mx: float, my: float,
                      view_w: float, view_h: float):
        """Edge-pan strength: (side, forward) in screen space.

        ``side`` > 0 is the right edge, ``forward`` > 0 is the top edge.
        Both the pan motion and the arrow cursor read this one helper, so the
        arrow always points where the camera actually moves.
        """
        margin = float(self.EDGE_PAN_MARGIN)
        side = forward = 0.0
        if mx < margin:
            side = -(1.0 - max(0.0, mx) / margin)
        elif mx > view_w - margin:
            side = 1.0 - max(0.0, view_w - mx) / margin
        if my < margin:
            forward = 1.0 - max(0.0, my) / margin
        elif my > view_h - margin:
            forward = -(1.0 - max(0.0, view_h - my) / margin)
        return side, forward

    def _update_edge_pan(self, dt: float) -> None:
        """Baldur's Gate 1 style edge panning.

        The screen neighbours of the cursor map to the camera's own ground
        basis: left/right slide along the camera right vector, top/bottom
        along its forward vector, so the view never pans on a skewed axis.
        """
        if self.level is None or self.player is None:
            return
        if not self._can_drag_camera() or self._drag is not None \
                or self.renderer.camera.view != "orbit":
            return
        try:
            if not pygame.mouse.get_focused():
                return
        except pygame.error:  # pragma: no cover - headless video driver
            return
        mx, my = self._mouse_canvas()
        view_w, view_h = float(self.view_w), float(self.view_h)
        if not (-4.0 <= mx <= view_w + 4.0 and -4.0 <= my <= view_h + 4.0):
            return
        side, forward = self._edge_pan_dir(mx, my, view_w, view_h)
        if not side and not forward:
            return
        camera = self.renderer.camera
        fx, fy = camera.forward[0], camera.forward[1]
        rx, ry = camera.right[0], camera.right[1]
        speed = 9.0 * (0.75 + 0.5 * camera.zoom_ratio)
        camera.pan((rx * side + fx * forward) * speed * dt,
                   (ry * side + fy * forward) * speed * dt)
        self._camera_manual = 1.6
        self._clamp_camera()

    def _step_hits_chasm(self, dx: float, dy: float, dt: float) -> bool:
        """True when the next step would carry the hero over the void."""
        if self.level is None or self.player is None:
            return False
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return False
        step = self.player.speed * self.player.speed_multiplier * TILE * dt
        step = max(step, 6.0) + self.player.radius * 0.30
        nx = self.player.x + dx / length * step
        ny = self.player.y + dy / length * step
        return self.level.tile_at_px(nx, ny) == CHASM

    def _sprint_held(self, keys=None) -> bool:
        """True while the bound sprint key (Shift by default) is held down.

        The key comes from the bindings, so remapping it works exactly like
        every other action.  pygame 2.6.1 indexes ``get_pressed()`` with key
        constants (``ScancodeWrapper`` converts them to scancodes), so a
        modifier key such as Shift is a valid index and needs no fallback.
        """
        key = self.keybinds.key("sprint")
        if key is None:
            return False
        if keys is None:
            keys = pygame.key.get_pressed()
        return bool(keys[key])

    def _move_player(self, dt: float, keys=None) -> None:
        # No movement this tick unless the code below actually moves the hero:
        # an idle hero keeps the resting leg pose instead of walking in place.
        self.player.moving = False
        self.player.sprinting = False
        if not self._window_focused:
            # While another window has focus, no held key may keep the hero
            # walking.  Stamina still regenerates as if standing still.
            self.player.tick_stamina(dt)
            return
        if self.player.statuses.stunned:
            return
        self._free_from_masonry()
        if keys is None:
            keys = pygame.key.get_pressed()
        sprint_held = self._sprint_held(keys)
        forward = side = 0.0
        if keys[self.keybinds.key("move_up") or 0]:
            forward += 1
        if keys[self.keybinds.key("move_down") or 0]:
            forward -= 1
        if keys[self.keybinds.key("move_right") or 0]:
            side += 1
        if keys[self.keybinds.key("move_left") or 0]:
            side -= 1
        if (forward or side or self.path) and weights.burden(self.player) == len(weights.BURDENS) - 1:
            # Crushed by the load: not a step until something is put down.
            self._clear_path()
            self.player.tick_stamina(dt)
            if self.engine.time - self._crushed_told > 2.5:
                self._crushed_told = self.engine.time
                self.notify("Mozdulni sem bírsz! Tegyél le valamit (I: hátizsák).")
                self.engine.add_floating(self.player.x, self.player.y - 36, "TÚL NEHÉZ", (236, 120, 96))
            return
        if forward or side:
            # Camera-relative movement: W is always "away from the camera" on
            # screen, whatever the current yaw is.  Both basis vectors are
            # horizontal (y = 0) and normalised.
            camera = self.renderer.camera
            fx, fy = camera.forward[0], camera.forward[1]
            rx, ry = camera.right[0], camera.right[1]
            dx = fx * forward + rx * side
            dy = fy * forward + ry * side
            length = math.hypot(dx, dy)
            if length > 1e-6:
                dx, dy = dx / length, dy / length
            if not self._ignores_chasm() and self._step_hits_chasm(dx, dy, dt):
                self.player.sprinting = False
                self._request_chasm_jump()
                return
            self._clear_path()
            sprint = sprint_held and self.player.can_sprint()
            self.player.sprinting = sprint
            self.player.move(self.level, dx, dy, dt)
            if camera.view == "eyes":
                self.player.facing = tuple(camera.forward)      # he looks ahead, whichever way he steps
            self.player.tick_stamina(dt, sprinting=sprint)
            return
        if not self.path:
            self.player.tick_stamina(dt)
            return
        target_x, target_y = self.path[0]
        dx = target_x - self.player.x
        dy = target_y - self.player.y
        if math.hypot(dx, dy) < 6:
            self.path.pop(0)
            self.player.tick_stamina(dt)
            if not self.path:
                interaction = self.pending_interaction
                self._clear_path()
                if interaction is not None:
                    self._execute_interaction(interaction[0], interaction[1])
            return
        # Sprint + click-to-walk also runs: the held sprint key applies to the
        # path movement, not only to WASD.
        sprint = sprint_held and self.player.can_sprint()
        if not self._ignores_chasm() and self._step_hits_chasm(dx, dy, dt):
            self.player.sprinting = False
            self._request_chasm_jump()
            return
        self.player.sprinting = sprint
        moved = self.player.move(self.level, dx, dy, dt)
        self.player.tick_stamina(dt, sprinting=sprint)
        if not moved:
            # Re-plan once if a moving monster or a door blocks the way. Keep
            # the pending chest/loot interaction, otherwise a blocked step
            # silently turns a loot click into a plain move.
            destination = self.path_target
            interaction = self.pending_interaction
            marker = self.move_marker
            tries = self._replans + 1 if self.engine.time - self._replanned_at < 1.0 else 1
            self._clear_path()
            self._replanned_at = self.engine.time
            self._replans = tries
            if destination is not None and tries <= 4:
                self._set_path(destination, interaction, marker, quiet=True)

    def _warn_of_burden(self) -> None:
        """Say it once whenever the load gets too heavy (an old save included)."""
        now = weights.burden(self.player)
        if now > getattr(self.player, "burden_told", 0):
            step = weights.BURDENS[now]
            self.log.add(f"{step.name}: {step.text}", "warning")
            self.notify(f"{step.name}! {step.text}")
        self.player.burden_told = now

    def _collect_loot(self) -> None:
        for item in list(self.level.items):
            # Deliberately dropped items are never auto-collected by walking
            # over them; the dedicated pickup key (F) takes them back.
            if getattr(item, "dropped", False):
                continue
            if math.hypot(item.x - self.player.x, item.y - self.player.y) > 22:
                continue
            if item.key == amulet.KEY:
                self._take_amulet(item)
                continue
            label = item_display_name(item.key, self.player)
            self._give_item(item.key)
            self.level.items.remove(item)
            self.log.add(f"Felvéve: {label}.", "loot")

    def _check_transition(self) -> None:
        if self._transition_cooldown > 0:
            return
        if self.level.boss_alive() and not self.floor_viewer:
            return
        if self.floor >= amulet.HALL:
            return
        if math.hypot(self.player.x - self.level.stairs[0],
                      self.player.y - self.level.stairs[1]) < 20 \
                or stairwell.at_the_bottom(self.level, self.player.x, self.player.y):
            if skull_key.bars_exit(self.level, self.player):
                return
            skull_key.open_exit(self.engine)
            if self.floor == 15 and not self.level.exit_locked:
                # DM-300 exit: fade to black, then the dwarven city begins.
                self._transition_cooldown = 0.6
                self._begin_descent_cutscene(self.floor + 1)
                return
            self.log.add(f"Lejártál a {self.floor + 1}. szintre.", "system")
            first = not self._floor_known(self.floor + 1)
            self.load_floor(self.floor + 1)
            self._sfx("descend", 0.8)
            self._start_transition("descend", first)
        elif self.level.exit_locked and self._stairs_note_cooldown <= 0:
            self._stairs_note_cooldown = 3.0

    DESCENT_DURATION = 1.8
    DESCENT_LOAD_AT = 0.95

    def _begin_descent_cutscene(self, target_floor: int) -> None:
        """Start the DM-300 darkness-descent exit cutscene."""
        if self.cutscene is not None:
            return
        self.cutscene = {"kind": "descent", "timer": 0.0,
                         "duration": self.DESCENT_DURATION,
                         "load_at": self.DESCENT_LOAD_AT,
                         "target": int(target_floor), "loaded": False}
        if self.player is not None:
            self.player.moving = False
            self.player.sprinting = False
        self._clear_path()
        self._sfx("descend", 0.95)
        self.log.add("Alászállsz a sötét folyosón a Dwarf City kapujához...", "system")

    # ------------------------------------------------------------------
    # Gate-sinking cutscene (half-side / angled camera)
    # ------------------------------------------------------------------
    GATE_CUTSCENE_LOW_TILES = 3.0
    GATE_CUTSCENE_HIGH_TILES = 5.0
    GATE_CUTSCENE_PITCH = 28.0
    GATE_CUTSCENE_DISTANCE = 11.0

    def _gate_center(self, level=None):
        level = level or self.level
        tiles = list(getattr(level, "boss_gate_tiles", ()) or ())
        if not tiles:
            return None
        gx = sum(t[0] for t in tiles) / len(tiles) + 0.5
        gy = sum(t[1] for t in tiles) / len(tiles) + 0.5
        return (gx * TILE, gy * TILE)

    def _choose_gate_cutscene_spot(self, level, gate_x: float, gate_y: float,
                                   radius: int):
        """Walkable, gate-seeing tile 3-5 tiles away, nearest to the hero."""
        low = self.GATE_CUTSCENE_LOW_TILES
        high = self.GATE_CUTSCENE_HIGH_TILES
        best = None
        best_any = None
        for ty in range(level.h):
            for tx in range(level.w):
                px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                dist = math.hypot(px - gate_x, py - gate_y) / TILE
                if level.tile(tx, ty) != FLOOR:
                    continue
                if not level.is_on_floor(px, py, radius):
                    continue
                hero_gap = math.hypot(px - self.player.x, py - self.player.y)
                if low - 0.05 <= dist <= high + 0.05:
                    if level.has_los((px, py), (gate_x, gate_y)):
                        if best is None or hero_gap < best[0]:
                            best = (hero_gap, px, py, dist)
                off = abs(dist - 4.0)
                if best_any is None or off < best_any[0]:
                    best_any = (off, px, py, dist)
        if best is not None:
            return best[1], best[2], best[3]
        if best_any is not None:
            return best_any[1], best_any[2], best_any[3]
        return None

    def _maybe_start_boss_cutscene(self) -> None:
        engine = getattr(self, "engine", None)
        level = getattr(self, "level", None)
        if engine is None or level is None or self.cutscene is not None:
            return
        if self.player is None:
            return
        bc = getattr(engine, "boss_cutscene", None)
        if not bc or not bc.get("active") or bc.get("kind") != "gate_sink":
            return
        self._begin_gate_cutscene(level, bc)

    def _begin_gate_cutscene(self, level, bc) -> None:
        gate = self._gate_center(level)
        if gate is None:
            return
        picked = self._choose_gate_cutscene_spot(level, gate[0], gate[1],
                                                 self.player.radius)
        if picked is None:
            picked = (self.player.x, self.player.y,
                      math.hypot(self.player.x - gate[0],
                                 self.player.y - gate[1]) / TILE)
        spot = (picked[0], picked[1])
        dist_tiles = float(picked[2])
        cam = self.renderer.camera
        cam.staged = True
        saved = {"mode": cam.mode, "yaw": float(cam.desired_yaw),
                 "pitch": float(cam.base_pitch),
                 "distance": float(cam.target_distance)}
        dx, dy = gate[0] - spot[0], gate[1] - spot[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        perp_x, perp_y = -uy, ux
        off_x = ux * 0.35 + perp_x * 0.94
        off_y = uy * 0.35 + perp_y * 0.94
        yaw = math.atan2(off_x, off_y)
        self.renderer.static_light_anchor = (self.player.x / TILE,
                                             self.player.y / TILE)
        level.cutscene_full_visibility = True
        self.renderer._visibility_diag_key = None
        level.fov_locked = True
        cam.set_mode("follow")
        mid_x = (spot[0] + gate[0]) * 0.5 / TILE
        mid_y = (spot[1] + gate[1]) * 0.5 / TILE
        cam.snap_to(mid_x, mid_y)
        cam.set_yaw(yaw, immediate=True)
        cam.set_pitch(self.GATE_CUTSCENE_PITCH)
        cam.zoom_to(self.GATE_CUTSCENE_DISTANCE)
        cam.snap_profile()
        cam.base_pitch = self.GATE_CUTSCENE_PITCH
        cam.desired_pitch = self.GATE_CUTSCENE_PITCH
        cam.pitch_deg = self.GATE_CUTSCENE_PITCH
        self._clear_path()
        self.player.moving = False
        self.player.sprinting = False
        gates = list(getattr(level, "boss_gate_tiles", ()) or ())
        from game.core.pathfinding import find_path
        path = find_path(level, self.player.x, self.player.y,
                         spot[0], spot[1], self.player.radius,
                         allow_chasm=False)
        self.cutscene = {
            "kind": "gate_sink", "timer": 0.0,
            "spot": spot, "gate": gate, "gate_tiles": gates,
            "distance_tiles": dist_tiles, "walked": False,
            "path": path, "path_index": 0,
            "sink_last": 0.0, "sink_monotonic": True, "sink_samples": 0,
            "walk_start": (float(self.player.x), float(self.player.y)),
            "camera": saved, "camera_yaw": yaw,
            "camera_pitch": self.GATE_CUTSCENE_PITCH,
        }
        self.last_cutscene_info = {
            "kind": "gate_sink", "hero_target": spot, "gate": gate,
            "distance_tiles": dist_tiles, "camera_yaw": yaw,
            "camera_pitch": self.GATE_CUTSCENE_PITCH,
            "gate_count": len(gates), "all_sunk_together": True,
            "gates_sunk": 0, "gates_total": len(gates),
            "gate_sink_final": 0.0, "sink_monotonic": True,
            "finished": False,
        }
        self.log.add(f"[cutscene] Féloldalas, szögletes kamera: a hős a kapu "
                     f"elé sétál ({dist_tiles:.1f} csempe), mind a {len(gates)} "
                     f"zárókapu egyszerre süllyed.", "system")

    def _sync_gate_cutscene_camera(self, dt: float) -> None:
        cs = self.cutscene
        if cs is None or cs.get("kind") != "gate_sink":
            return
        cam = self.renderer.camera
        spot, gate = cs["spot"], cs["gate"]
        mid_x = (spot[0] + gate[0]) * 0.5 / TILE
        mid_y = (spot[1] + gate[1]) * 0.5 / TILE
        cam.set_lookahead(0.0, 0.0)
        # Snap the framing target: the shot stays still (and cached) while
        # the hero walks and the gates sink, instead of easing every frame.
        cam.follow(mid_x, mid_y, self.level, smooth=False)
        cam.desired_yaw = float(cs["camera_yaw"])
        cam.desired_pitch = float(cs["camera_pitch"])

    def _tick_gate_cutscene(self, dt: float) -> None:
        cs = self.cutscene
        if cs is None or cs.get("kind") != "gate_sink":
            return
        # Frame-time budget guard: a long stall can never skip the cutscene
        # state machine or push the hero through the gate in one giant step.
        dt = max(0.0, min(0.05, float(dt)))
        cs["timer"] = min(30.0, float(cs.get("timer", 0.0)) + dt)
        level = self.level
        player = self.player
        if level is not None:
            sink = float(getattr(level, "gate_sink", 0.0))
            if sink + 1e-9 < float(cs.get("sink_last", 0.0)):
                cs["sink_monotonic"] = False
            cs["sink_last"] = sink
            cs["sink_samples"] = int(cs.get("sink_samples", 0)) + 1
        if level is not None and player is not None:
            if not cs.get("walked"):
                path = cs.get("path") or []
                index = int(cs.get("path_index", 0))
                waypoint = path[index] if index < len(path) else cs["spot"]
                dx, dy = waypoint[0] - player.x, waypoint[1] - player.y
                dist = math.hypot(dx, dy)
                step = max(1.5, player.speed * player.speed_multiplier * TILE * dt)
                if dist <= step:
                    player.x, player.y = waypoint
                    if index < len(path):
                        index += 1
                        cs["path_index"] = index
                    if index >= len(path) or dist <= 1.0:
                        player.x, player.y = cs["spot"]
                        cs["walked"] = True
                        player.moving = False
                else:
                    ux, uy = dx / dist, dy / dist
                    nx, ny = player.x + ux * step, player.y + uy * step
                    if player.can_move_to(level, nx, ny):
                        player.x, player.y = nx, ny
                    elif player.can_move_to(level, nx, player.y):
                        player.x = nx
                    elif player.can_move_to(level, player.x, ny):
                        player.y = ny
                    else:
                        player.x, player.y = cs["spot"]
                        cs["walked"] = True
                        player.moving = False
                    player.facing = (ux, uy)
                if cs.get("walked"):
                    player.moving = False
                    player.facing = ((cs["gate"][0] - player.x,
                                      cs["gate"][1] - player.y))
            # Keep the initial FOV while the hero walks inside the active
            # room (all room tiles already render at full detail); refresh it
            # once on arrival so the cutscene camera stays still and cached.
            if not cs.get("fov_walk_init"):
                level.update_fov(player.x, player.y, force=True)
                cs["fov_walk_init"] = True
            if cs.get("walked") and not cs.get("fov_done"):
                level.fov_locked = False
                level.update_fov(player.x, player.y, force=True)
                self.renderer.static_light_anchor = (player.x / TILE,
                                                     player.y / TILE)
                cs["fov_done"] = True
        if self.engine is not None:
            self.engine.update(dt)
        gates_done = True
        lcs = getattr(level, "gate_cutscene", None) if level is not None else None
        if lcs is not None:
            gates_done = bool(lcs.get("done"))
        seq = (getattr(self.engine, "boss_death_sequence", None)
               if self.engine is not None else None)
        seq_done = True if seq is None else bool(seq.get("done"))
        if gates_done and seq_done and cs.get("walked"):
            self._finish_gate_cutscene()

    def _finish_gate_cutscene(self) -> None:
        cs = self.cutscene
        if cs is None:
            return
        self.cutscene = None
        self.renderer.static_light_anchor = None
        if self.level is not None:
            self.level.fov_locked = False
            self.level.cutscene_full_visibility = False
            self.renderer._visibility_diag_key = None
            self.renderer._gate_clip_log_bucket = None
        player = self.player
        if player is not None:
            player.moving = False
            player.sprinting = False
            player.pending = None
        cam = self.renderer.camera
        cam.staged = False
        saved = cs.get("camera") or {}
        if saved:
            cam.set_yaw(float(saved.get("yaw", cam.desired_yaw)), immediate=True)
            cam.set_pitch(float(saved.get("pitch", cam.base_pitch)))
            cam.zoom_to(float(saved.get("distance", cam.target_distance)))
            cam.snap_profile()
            cam.set_mode(saved.get("mode", "follow"))
        if player is not None and self.level is not None:
            cam.follow(player.x / TILE, player.y / TILE, self.level)
            cam.set_lookahead(0.0, 0.0)
            self._camera_last_hero[0] = player.x
            self._camera_last_hero[1] = player.y
        self._transition_cooldown = max(self._transition_cooldown, 0.8)
        info = getattr(self, "last_cutscene_info", None)
        if isinstance(info, dict):
            info["finished"] = True
            info["hero_final"] = (player.x, player.y) if player is not None else None
            info["elapsed"] = float(cs.get("timer", 0.0))
            lcs = (getattr(self.level, "gate_cutscene", None)
                   if self.level is not None else None) or {}
            info["gate_sink_final"] = float(getattr(self.level, "gate_sink", 0.0))
            info["gates_sunk"] = int(lcs.get("sunk", 0))
            info["gates_total"] = int(lcs.get("gates", 0))
            info["sink_monotonic"] = bool(cs.get("sink_monotonic", True))
            lvl = self.level
            info["gate_explosions"] = int(getattr(lvl, "gate_cutscene_explosions", 0))
            info["gate_remnants"] = int(getattr(lvl, "gate_remnants", 0))
            info["gate_blocks_left"] = len(getattr(lvl, "boss_gate_tiles", ()) or ())
            info["gates_removed"] = len(getattr(lvl, "removed_gate_tiles", ()) or ())
        from game.core import boss_diag
        clip_info = dict(getattr(self.renderer, "last_gate_clip_info", None) or {})
        lvl_after = self.level
        if lvl_after is not None:
            leftover = len(getattr(lvl_after, "boss_gate_tiles", ()) or ())
            clip_info["finished"] = True
            clip_info["leftover_blocks"] = leftover
            clip_info["gates_remaining"] = leftover
            clip_info["colliders_remaining"] = leftover
            if leftover == 0:
                clip_info["visible_faces"] = 0
                clip_info["min_visible_z"] = 0.0
            clip_info["ok"] = bool(
                clip_info.get("floor_clip_z", 0.0) == 0.0
                and float(clip_info.get("min_visible_z", 0.0)) >= -1e-6
                and int(clip_info.get("underground_geometry_visible", 0) or 0) == 0
                and leftover == 0)
        clip = boss_diag.verify_gate_floor_clipping(clip_info, self.engine)
        if isinstance(info, dict):
            info["gate_clip_ok"] = bool(clip.get("ok"))
            info["gate_clip_min_z"] = clip.get("min_visible_z", 0.0)
            info["gate_underground_visible"] = clip.get(
                "underground_geometry_visible", 0)
            info["gate_leftover_blocks"] = clip.get("leftover_blocks", 0)
        boss_diag.verify_gate_cutscene(info, self.engine)
        self.log.add("[cutscene] Minden zárókapu a mélyben van - irányítás "
                     "visszaadva.", "system")

    # ------------------------------------------------------------------
    # Tengu's changing prison (see game.core.tengu_fight)
    # ------------------------------------------------------------------
    def _tengu_traps(self) -> list:
        fight = getattr(self.level, "tengu_fight", None)
        return fight.shown_traps(self.player) if fight is not None else []

    def _scene_running(self) -> bool:
        fight = getattr(self.level, "tengu_fight", None)
        return fight is not None and fight.scene_running and self.player.alive

    def _follow_changing_floor(self, dt: float) -> None:
        """Another map: forget every picture and way of the old one."""
        fight = getattr(self.level, "tengu_fight", None)
        if fight is None:
            return
        if fight.layout_version != self._layout_seen.get(id(fight), 0):
            self._layout_seen = {id(fight): fight.layout_version}
            self._clear_path()
            self.hover_target = None
            self.queued_orders = []
            self.renderer.reset_level()
            self.renderer.camera.invalidate_context()
            self.renderer.prewarm_level(self.level, self.player)
        if self.engine.hero_moved:
            self.engine.hero_moved = False
            self._clear_path()
            self._camera_last_hero[0] = self.player.x
            self._camera_last_hero[1] = self.player.y
            self.renderer.camera.snap_to(self.player.x / TILE, self.player.y / TILE)

    def _film_tengu(self, dt: float) -> bool:
        """The camera leans in on the bomb and returns after the flash."""
        cam = self.renderer.camera
        running = self._scene_running()
        if running and self._scene_zoom is None:
            self._scene_zoom = float(cam.target_distance)
        if not running or self.level.tengu_fight.scene["phase"] == "white":
            if self._scene_zoom is not None:
                cam.zoom_to(self._scene_zoom, immediate=True)
                self._scene_zoom = None
                cam.staged = False
                if cam.view != "orbit":
                    cam.clear_walls(self._masonry)
            return False
        scene = self.level.tengu_fight.scene
        boss = self.level.tengu_fight.boss
        x, y = (scene["to"] if scene["phase"] in ("fly", "fuse")
                else (boss.x, boss.y))
        cam.zoom_to(max(3.6, self._scene_zoom * 0.62))
        cam.set_lookahead(0.0, 0.0)
        cam.staged = cam.staged or cam.view == "eyes"   # seen from outside
        cam.follow(x / TILE, y / TILE, self.level, smooth=True, snap_on_jump=False)
        cam.update(dt)
        if cam.view == "behind":
            cam.clear_walls(self._masonry, dt)
        return True

    def _draw_flash(self) -> None:
        """Letterbox of the scene and the white of the blinding bomb."""
        fight = getattr(self.level, "tengu_fight", None)
        width, height = self.canvas.get_size()
        if fight is not None and fight.scene_running and fight.scene["phase"] != "white":
            bar = int(height * 0.09 * min(1.0, fight.scene["t"] / 0.4))
            self.canvas.fill((0, 0, 0), (0, 0, width, bar))
            self.canvas.fill((0, 0, 0), (0, height - bar, width, bar))
        alpha = self.engine.flash_alpha if self.engine is not None else 0
        if alpha > 0:
            sheet = self._fade_surface
            if sheet is None or sheet.get_size() != (width, height):
                sheet = self._fade_surface = pygame.Surface((width, height), pygame.SRCALPHA)
            sheet.fill((*self.engine.flash[0], alpha))
            self.canvas.blit(sheet, (0, 0))

    def _tick_cutscene(self, dt: float) -> None:
        cs = self.cutscene
        if cs is None:
            return
        cs["timer"] = float(cs.get("timer", 0.0)) + dt
        if cs.get("kind") == "descent":
            if not cs.get("loaded") and cs["timer"] >= float(cs.get("load_at", 0.95)):
                cs["loaded"] = True
                target = int(cs.get("target", min(26, self.floor + 1)))
                first = not self._floor_known(target)
                self.load_floor(target)
                self._start_transition("descend", first)
                self.cutscene = cs
                self._transition_cooldown = 1.2
                self.log.add("Megérkeztél a Dwarf City kapujába.", "system")
            if cs["timer"] >= float(cs.get("duration", 1.8)):
                self.cutscene = None

    def _cutscene_alpha(self) -> int:
        """Black overlay opacity (0-255) of the descent cutscene."""
        cs = self.cutscene
        if cs is None or cs.get("kind") != "descent":
            return 0
        timer = float(cs.get("timer", 0.0))
        load_at = max(0.01, float(cs.get("load_at", 0.95)))
        duration = max(load_at + 0.01, float(cs.get("duration", 1.8)))
        if not cs.get("loaded"):
            ratio = min(1.0, timer / load_at)
        else:
            ratio = max(0.0, 1.0 - (timer - load_at) / (duration - load_at))
        return int(max(0, min(255, round(255 * ratio))))

    def _update_hover(self) -> None:
        world = self._world_at(self.mouse_pos)
        self.hover_target = None
        if world is None or self.level is None:
            return
        target = self.engine.nearest_enemy(world[0], world[1], 44)
        # Never reveal a creature through the fog of war with a hover ring.
        if target is not None and self._enemy_visible(target):
            self.hover_target = target

    def _begin_ui_surface(self):
        if not self.ui_layer_mode:
            return self.canvas
        layer = self.ui_layer
        layer.fill((0, 0, 0, 0))
        return layer

    def _finish_ui_surface(self, ui) -> None:
        if not self.ui_layer_mode or ui is self.canvas:
            return
        if self.ui_scale[1] != 1.0:
            size = (LOGICAL_W, self.canvas.get_height())
            scaled = self._ui_scaled
            if scaled is None or scaled.get_size() != size:
                # Needs its own alpha: an opaque copy hides the whole world.
                scaled = self._ui_scaled = pygame.Surface(
                    size, pygame.SRCALPHA)
            pygame.transform.smoothscale(ui, size, scaled)
            self.canvas.blit(scaled, (0, 0))
            return
        ux, uy = self.ui_offset
        if ux > 0:
            # Wide screens: the world and the stone HUD bar reach both edges;
            # the interactive HUD band stays centred over the full-width bar.
            hud_color = (31, 27, 22)
            cw, ch = self.canvas.get_size()
            self.canvas.fill(hud_color, (0, VIEW_H, ux, ch - VIEW_H))
            self.canvas.fill(hud_color,
                             (ux + LOGICAL_W, VIEW_H, cw - ux - LOGICAL_W,
                              ch - VIEW_H))
            gold = (196, 158, 82)
            dark = (21, 18, 15)
            pygame.draw.line(self.canvas, gold, (0, VIEW_H), (ux, VIEW_H), 2)
            pygame.draw.line(self.canvas, gold,
                             (ux + LOGICAL_W, VIEW_H), (cw, VIEW_H), 2)
            pygame.draw.line(self.canvas, dark, (0, VIEW_H + 3), (ux, VIEW_H + 3), 1)
            pygame.draw.line(self.canvas, dark,
                             (ux + LOGICAL_W, VIEW_H + 3), (cw, VIEW_H + 3), 1)
        self.canvas.blit(ui, (ux, uy))

    # ------------------------------------------------------------------
    # Dynamic custom cursor
    # ------------------------------------------------------------------
    def _cursor_state(self):
        if self.mode != "playing" or self.state != "playing":
            return "arrow"
        if self.modal_active():
            return "arrow"
        cx, cy = self._mouse_canvas()
        view_w, view_h = float(self.view_w), float(self.view_h)
        if not (0.0 <= cx <= view_w and 0.0 <= cy <= view_h):
            return "arrow"
        if self._can_drag_camera() and self._drag is None and self.renderer.camera.view == "orbit":
            side, forward = self._edge_pan_dir(cx, cy, view_w, view_h)
            dx = 1 if side > 0.0 else (-1 if side < 0.0 else 0)
            # Top edge pans forward, which is up on screen (negative y).
            dy = -1 if forward > 0.0 else (1 if forward < 0.0 else 0)
            if dx or dy:
                return ("pan", dx, dy)
        hover = self.hover_target
        if hover is not None and hover.alive and self.level is not None \
                and self._enemy_visible(hover):
            return "enemy"
        ui_pos = self._ui_mouse((cx, cy))
        world = self._world_at(ui_pos)
        if world is None:
            return "arrow"
        if self._shop_keeper_at(ui_pos):
            return "pointer"
        if self._sign_at(ui_pos) is not None or self._pot_at(world) is not None:
            return "pointer"
        if self.level.tile_at_px(world[0], world[1]) == CHASM:
            return "pointer"
        for chest in self.level.chests:
            if not chest.opened and math.hypot(chest.x - world[0],
                                               chest.y - world[1]) < 36:
                return "pointer"
        for pile in self.level.bone_piles:
            if not pile.disturbed and math.hypot(pile.x - world[0],
                                                 pile.y - world[1]) < 36:
                return "pointer"
        for backpack in getattr(self.level, "backpacks", ()):
            if not backpack.opened and math.hypot(backpack.x - world[0],
                                                  backpack.y - world[1]) < 36:
                return "pointer"
        for item in self.level.items:
            if math.hypot(item.x - world[0], item.y - world[1]) < 28:
                return "pointer"
        return "arrow"

    def _draw_cursor(self) -> None:
        state = self._cursor_kind
        cx, cy = self._mouse_canvas()
        x, y = int(cx), int(cy)
        dark = (16, 13, 11)
        if isinstance(state, tuple) and state and state[0] == "pan":
            dx, dy = state[1], state[2]
            length = math.hypot(dx, dy) or 1.0
            ux, uy = dx / length, dy / length
            px, py = -uy, ux
            tip = (x + ux * 16, y + uy * 16)
            back1 = (x - ux * 9 + px * 8, y - uy * 9 + py * 8)
            inner = (x - ux * 3, y - uy * 3)
            back2 = (x - ux * 9 - px * 8, y - uy * 9 - py * 8)
            poly = [tip, back1, inner, back2]
            pygame.draw.polygon(self.canvas, dark,
                                [(int(px_ + 1), int(py_ + 1)) for px_, py_ in poly])
            pygame.draw.polygon(self.canvas, (244, 226, 166), poly)
            pygame.draw.polygon(self.canvas, dark, poly, 1)
            return
        if state == "enemy":
            # Slightly red sword cursor pointing up-left.
            blade = [(x + 2, y + 2), (x + 15, y + 15), (x + 12, y + 19),
                     (x - 1, y + 6)]
            edge = [(x + 2, y + 2), (x + 15, y + 15), (x + 17, y + 17),
                    (x + 16, y + 20), (x + 12, y + 21), (x - 2, y + 7)]
            pygame.draw.polygon(self.canvas, dark,
                                [(px_ + 1, py_ + 1) for px_, py_ in edge])
            pygame.draw.polygon(self.canvas, (226, 64, 62), edge)
            pygame.draw.polygon(self.canvas, (255, 142, 128), blade)
            pygame.draw.line(self.canvas, (150, 32, 34),
                             (x + 3, y + 3), (x + 15, y + 15), 1)
            guard_a = (x + 10, y + 20)
            guard_b = (x + 20, y + 10)
            pygame.draw.line(self.canvas, dark, guard_a, guard_b, 4)
            pygame.draw.line(self.canvas, (206, 170, 112), guard_a, guard_b, 2)
            pygame.draw.line(self.canvas, dark, (x + 16, y + 16), (x + 22, y + 22), 4)
            pygame.draw.line(self.canvas, (126, 82, 48), (x + 16, y + 16),
                             (x + 22, y + 22), 2)
            return
        if state == "pointer":
            # Pointing hand / pointer over interactive objects.
            hand = [(x + 4, y + 1), (x + 7, y + 1), (x + 9, y + 8),
                    (x + 12, y + 7), (x + 15, y + 9), (x + 18, y + 13),
                    (x + 18, y + 20), (x + 14, y + 24), (x + 6, y + 24),
                    (x + 2, y + 19), (x + 2, y + 14), (x + 4, y + 11)]
            shadow = [(px_ + 1, py_ + 1) for px_, py_ in hand]
            pygame.draw.polygon(self.canvas, dark, shadow)
            pygame.draw.polygon(self.canvas, (240, 222, 176), hand)
            pygame.draw.polygon(self.canvas, dark, hand, 1)
            pygame.draw.line(self.canvas, (132, 102, 62),
                             (x + 4, y + 15), (x + 8, y + 20), 1)
            return
        # Default arrow (UI, overlays and plain world clicks).
        arrow = [(x, y), (x, y + 20), (x + 5, y + 15), (x + 9, y + 23),
                 (x + 12, y + 21), (x + 8, y + 14), (x + 15, y + 14)]
        pygame.draw.polygon(self.canvas, dark,
                            [(px_ + 1, py_ + 1) for px_, py_ in arrow])
        pygame.draw.polygon(self.canvas, (244, 230, 190), arrow)
        pygame.draw.polygon(self.canvas, dark, arrow, 1)

    def _composite_menu_overlay(self, overlay) -> None:
        """Blit a 1280x720 dialog layer centred/scaled onto the canvas."""
        if self.ui_scale[1] != 1.0:
            size = (LOGICAL_W, self.canvas.get_height())
            scaled = self._ui_scaled
            if scaled is None or scaled.get_size() != size:
                scaled = self._ui_scaled = pygame.Surface(size, pygame.SRCALPHA)
            pygame.transform.smoothscale(overlay, size, scaled)
            self.canvas.blit(scaled, (0, 0))
            return
        ux, uy = self.ui_offset if self.ui_layer_mode else (0, 0)
        self.canvas.blit(overlay, (ux, uy))

    def draw(self) -> None:
        self.canvas.fill((7, 7, 8))
        if self.ending is not None and self.mode != "menu":
            self._draw_ending()
            return
        if self.mode == "menu" or self.level is None or self.player is None:
            # The menu owns the full canvas at any aspect ratio: no UI layer,
            # no side columns.  Mouse positions are canvas pixels here.
            self.menu.draw(self.canvas, self, self._canvas_from_ui(self.mouse_pos))
            if self.quit_confirm:
                overlay = self._menu_overlay
                if overlay is None:
                    overlay = self._menu_overlay = pygame.Surface(
                        (LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 0))
                self.hud.draw_quit_confirm(overlay, self, self.mouse_pos)
                self._composite_menu_overlay(overlay)
            self._cursor_kind = "arrow"
            self._draw_cursor()
            return
        if self.transition is not None and self.transition.phase != "out":
            # The new floor stays hidden: no need to draw it underneath.
            self.transition.draw(self.canvas, self._mouse_canvas())
            self._cursor_kind = "arrow"
            self._draw_cursor()
            return
        ui = self._begin_ui_surface()
        hover = self.hover_target if self.state == "playing" else None
        if hover is not None and not self._enemy_visible(hover):
            hover = None
        marker = self.move_marker if self.state == "playing" else None
        # The level-up star is drawn by our own vertical-axis firework
        # renderer below, so the legacy orbit list is hidden for this pass.
        stars = list(getattr(self.engine, "level_up_fx", ()))
        self.engine.level_up_fx = []
        try:
            self.renderer.draw(self.canvas, self.level, self.engine, self.player,
                               hover=hover, marker=marker)
        finally:
            self.engine.level_up_fx = stars
        self._jolt_picture()
        # Sign stars live on the world layer, right after the 3D scene and
        # before every UI layer.  The world snapshot restores sign board
        # pixels over the stars, so the board always covers them.
        star_layer = None
        if self.state == "playing":
            star_layer = self.sign_popup.draw_stars(
                self.canvas, self.renderer.camera, self.level)
        if stars:
            from game.ui.level_up_star import draw_level_up_stars
            draw_level_up_stars(self.canvas, self.level, self.engine,
                                self.renderer.camera)
        self.minimap.draw(ui, self.level, self.player,
                          top_right=(VIEW_W - 16, 12), marker=marker)
        self.hud.draw(ui, self, self.mouse_pos)
        # The sign panel is modal UI, so only its panel is drawn here (the
        # world-layer stars were already drawn before the HUD).
        self.sign_popup.draw(ui, self.mouse_pos)
        self.examiner.draw(ui, self, self.mouse_pos)
        if star_layer is not None:
            order = list(star_layer.get("draw_order", ()))
            order.extend(("minimap", "hud", "menus", "inventory", "shop",
                          "console", "tooltips", "sign_panel", "examiner"))
            star_layer["draw_order"] = order
            stars_now = int(star_layer.get("stars_drawn", 0) or 0)
            log_key = (stars_now > 0,
                       int(star_layer.get("sign_mask_faces", 0) or 0) > 0)
            if stars_now > 0 and log_key != getattr(
                    self, "_sign_layer_log_key", None):
                from game.core import boss_diag as _bd
                _bd.verify_sign_star_layers(star_layer, self.engine)
                self._sign_layer_log_key = log_key
            elif stars_now <= 0:
                self._sign_layer_log_key = None
        if self.viewer_active:
            self.viewer.draw(ui, self)
        self._finish_ui_surface(ui)
        self._draw_flash()
        fade_alpha = self._cutscene_alpha()
        if fade_alpha > 0:
            size = self.canvas.get_size()
            fade = self._fade_surface
            if fade is None or fade.get_size() != size:
                fade = self._fade_surface = pygame.Surface(size, pygame.SRCALPHA)
            fade.fill((0, 0, 0, fade_alpha))
            self.canvas.blit(fade, (0, 0))
        if self.transition is not None:
            self.transition.draw(self.canvas, self._mouse_canvas())
        self._cursor_kind = self._cursor_state()
        self._draw_cursor()

    def _present_in_bands(self, cw: int, ch: int, ww: int, wh: int) -> bool:
        """Scale four bands of the picture at once on four threads.

        pygame lets other threads run while it scales.  Every band also reads
        the first row of the next one, so the bands meet without a seam.
        """
        jobs = self._scaling_jobs()
        if not jobs:
            return False
        list(self._present_pool.map(lambda job: pygame.transform.smoothscale(*job), jobs))
        return True

    def _scaling_jobs(self) -> list[tuple]:
        """The four bands of the picture, or nothing when they would not fit."""
        (cw, ch), (ww, wh) = self.canvas.get_size(), self.screen.get_size()
        bands = 4
        if ch % bands or wh % bands or wh <= ch or (os.cpu_count() or 1) < bands:
            return []
        pool = self._present_pool
        if pool is None:
            pool = self._present_pool = ThreadPoolExecutor(bands, "present")
        src, dst = ch // bands, wh // bands
        jobs = []
        for band in range(bands):
            rows = src + (band < bands - 1)
            jobs.append((self.canvas.subsurface((0, band * src, cw, rows)),
                         (ww, dst),
                         self.screen.subsurface((0, band * dst, ww, dst))))
        return jobs

    def show_frame(self) -> None:
        """Put the picture on the screen; a crowded scene may do it in the background.

        Scaling to the size of the window takes a few milliseconds.  Under load
        it runs on other threads while the next picture is being made on a
        second canvas, and the window then shows it one frame later.
        """
        self._finish_scaling()
        size = self.canvas.get_size()
        if self.renderer.load.level == 0 or self.mode == "menu" or not (jobs := self._scaling_jobs()):
            self.present()
            pygame.display.flip()
            return
        self._scaling = [self._present_pool.submit(pygame.transform.smoothscale, *job) for job in jobs]
        other = self._spare_canvas
        if other is None or other.get_size() != size:
            other = pygame.Surface(size)
        self.canvas, self._spare_canvas = other, self.canvas

    def _finish_scaling(self) -> None:
        """Wait for the picture that is still being scaled, and show it."""
        jobs, self._scaling = self._scaling, None
        if jobs:
            for job in jobs:
                job.result()
            pygame.display.flip()

    def present(self) -> None:
        ww, wh = self.screen.get_size()
        cw, ch = self.canvas.get_size()
        if cw <= 0 or ch <= 0 or ww <= 0 or wh <= 0:
            return
        # The canvas always has the window's aspect (configured on resize and
        # fullscreen), so the scaled canvas covers every pixel: no black bars.
        if cw == ww and ch == wh:
            self.screen.blit(self.canvas, (0, 0))
            return
        # Scaling straight into the display surface saves the extra copy and
        # about 1.9 ms per frame at 1280x720 -> 1920x1080.  Keep the buffered
        # path as a fallback for display surfaces without a matching format.
        try:
            if not self._present_in_bands(cw, ch, ww, wh):
                pygame.transform.smoothscale(self.canvas, (ww, wh), self.screen)
            return
        except (pygame.error, TypeError, ValueError):
            pass
        scaled = self._present_surface
        if scaled is None or scaled.get_size() != (ww, wh):
            scaled = self._present_surface = pygame.Surface((ww, wh))
        pygame.transform.smoothscale(self.canvas, (ww, wh), scaled)
        self.screen.blit(scaled, (0, 0))


def main() -> int:  # pragma: no cover - thin wrapper
    game = Game()
    game.run()
    return 0
