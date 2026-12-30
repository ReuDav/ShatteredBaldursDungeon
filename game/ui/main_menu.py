"""Shattered Baldurs' Dungeon start menu.

Screens: main, class choice, three save slots, and rebindable settings.
The root screen fills the whole viewport at any aspect ratio: a living
pixel-art scene of the current hour, season, weather and holiday
(:mod:`game.ui.menu_backdrop`) with responsive buttons whose hitboxes always
match the rendered bounds.  The other screens are laid out on a 1280x720 page
and scaled to fit the viewport, so nothing is ever clipped or letterboxed.

``MainMenu.scene = "classic"`` brings back the layered Baldur's Gate 1 style
scene with its music-driven day cycle; its assets are only built when used.
"""

from __future__ import annotations

import math
from enum import Enum

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core.dice_and_rules import BASE_AC, ability_mod, dex_ac_bonus
from game.core.keybinds import (ACTION_LABELS, KEY_SECTIONS, SETTINGS_ACTIONS,
                               SPRINT_ACTION, is_modifier, key_name)
from game.core.save_txt import SaveMeta, list_slots, take_save_notices
from game.data.classes import CLASS_ORDER, HERO_CLASSES
from game.data.items import ARMORS, SHIELDS, WEAPONS, item_name, upgrade_labels
from game.ui import theme as T
from game.ui.mainmenu_weather import (  # noqa: F401
    MainMenuWeatherRenderer, MainMenuWeatherService, WeatherAssets,
)
from game import __version__
from game.ui.menu_backdrop import MenuBackdrop
from game.ui.portraits import class_portrait, portrait_or_badge

class MainMenuExitMode(Enum):
    """How the main menu closes the application."""

    #: Main menu default: leave at once, without dialogs or disk writes.
    QUIT_WITHOUT_SAVE = "quit_without_save"
    #: Confirmation dialog (used inside the game, never by the main menu).
    CONFIRM = "confirm"


ROOT_ENTRIES = (
    ("new", "Új játék", True),
    ("load", "Mentés betöltése", False),
    ("settings", "Beállítások / Billentyűkiosztás", False),
    ("quit", "Kilépés", False),
)

# ---------------------------------------------------------------------------
# Mandatory main-menu draw-order lock (Z-index)
# ---------------------------------------------------------------------------
# Lower z is further back.  Every render pass and every resize must draw in
# exactly this order: variable background (sky/horizon + weather colour) <
# building silhouettes < columns/arch/floor/torches/light < title and menu UI.
MAIN_MENU_LAYER_BACKGROUND = 0
MAIN_MENU_LAYER_BUILDINGS = 1
MAIN_MENU_LAYER_STRUCTURE = 2
MAIN_MENU_LAYER_TITLE_UI = 3
MAIN_MENU_LAYER_ORDER = ("background", "buildings", "structure", "title_menu")
MAIN_MENU_LAYER_Z = {
    "background": MAIN_MENU_LAYER_BACKGROUND,
    "buildings": MAIN_MENU_LAYER_BUILDINGS,
    "structure": MAIN_MENU_LAYER_STRUCTURE,
    "title_menu": MAIN_MENU_LAYER_TITLE_UI,
}


def validate_main_menu_layer_z(layer_z: dict | None = None) -> bool:
    """Strict z lock: z(background) < z(buildings) < z(structure) < z(UI)."""
    table = MAIN_MENU_LAYER_Z if layer_z is None else layer_z
    values = [int(table[name]) for name in MAIN_MENU_LAYER_ORDER]
    if not all(a < b for a, b in zip(values, values[1:])):
        raise AssertionError(
            f"main-menu z lock violated: {dict(zip(MAIN_MENU_LAYER_ORDER, values))}")
    return True

# Cached soft radial glows used by the title scene (torch halos, moon haze,
# crest and title shimmer).  Built once per radius/colour, never per frame.
_MENU_GLOW_CACHE: dict[tuple[int, int, int, int], pygame.Surface] = {}


def _menu_glow(radius: int, color, strength: float = 1.0) -> pygame.Surface:
    radius = max(2, int(radius))
    key = (radius, int(color[0]), int(color[1]), int(color[2]))
    surf = _MENU_GLOW_CACHE.get(key)
    if surf is not None:
        return surf
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    steps = max(6, min(18, radius // 5))
    for index in range(steps, 0, -1):
        frac = index / steps
        alpha = int(150 * strength * (1.0 - frac) ** 1.7)
        if alpha <= 0:
            continue
        pygame.draw.circle(surf, (int(color[0]), int(color[1]), int(color[2]), alpha),
                           (radius, radius), max(1, int(radius * frac)))
    if len(_MENU_GLOW_CACHE) > 96:
        _MENU_GLOW_CACHE.clear()
    _MENU_GLOW_CACHE[key] = surf
    return surf


def _menu_flame(radius: int) -> pygame.Surface:
    """Flame core sprite: white-hot centre, amber body, transparent edge."""
    radius = max(4, int(radius))
    key = (-radius, 255, 214, 150)
    surf = _MENU_GLOW_CACHE.get(key)
    if surf is not None:
        return surf
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for index in range(8, 0, -1):
        frac = index / 8.0
        r = max(1, int(radius * frac))
        if frac > 0.55:
            color = (255, 150, 60, int(120 * (1.0 - frac) + 40))
        elif frac > 0.28:
            color = (255, 206, 116, 200)
        else:
            color = (255, 248, 220, 255)
        pygame.draw.circle(surf, color, (radius, radius), r)
    _MENU_GLOW_CACHE[key] = surf
    return surf


def _lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


# ---------------------------------------------------------------------------
# Music-driven day cycle (single central phase table + precomputed LUT)
# ---------------------------------------------------------------------------
# The background day cycle is a pure function of the current main-menu track:
# t = clamp(playback_position / track_duration, 0.0, 1.0).  No fixed seconds
# or timer multipliers are used.  One table defines the nine phases and their
# anchor positions in [0.0, 1.0]; the colour LUT below is built once at import
# with smoothstep transitions, so a frame only indexes the LUT (0 allocations)
# and the loop boundary (t=1 -> t=0) is the same midnight colour.
DAY_PHASE_TABLE: tuple[tuple[str, str, float, tuple[int, int, int]], ...] = (
    ("midnight", "Éjféli sötétség", 0.00, (0, 0, 0)),
    ("dawn", "Pirkadat", 0.11, (96, 44, 38)),
    ("morning", "Reggel", 0.22, (146, 110, 72)),
    ("forenoon", "Délelőtt", 0.35, (152, 150, 122)),
    ("afternoon", "Délután", 0.50, (140, 154, 136)),
    ("late_afternoon", "Késő délután", 0.66, (174, 138, 86)),
    ("sunset", "Naplemente", 0.78, (188, 96, 42)),
    ("evening", "Este", 0.90, (72, 50, 74)),
    ("midnight_return", "Éjfél (visszatérés)", 1.00, (0, 0, 0)),
)

DAY_CYCLE_LUT_SIZE = 256


def _build_day_cycle_lut() -> tuple[tuple[int, int, int], ...]:
    lut: list[tuple[int, int, int]] = []
    last = DAY_CYCLE_LUT_SIZE - 1
    segment = 0
    for index in range(DAY_CYCLE_LUT_SIZE):
        t = index / last
        while (segment < len(DAY_PHASE_TABLE) - 2
               and t > DAY_PHASE_TABLE[segment + 1][2]):
            segment += 1
        _ka, _na, a_t, a_col = DAY_PHASE_TABLE[segment]
        _kb, _nb, b_t, b_col = DAY_PHASE_TABLE[segment + 1]
        span = max(1e-9, b_t - a_t)
        k = max(0.0, min(1.0, (t - a_t) / span))
        k = k * k * (3.0 - 2.0 * k)  # smoothstep: no hard phase cut
        lut.append((
            int(round(a_col[0] + (b_col[0] - a_col[0]) * k)),
            int(round(a_col[1] + (b_col[1] - a_col[1]) * k)),
            int(round(a_col[2] + (b_col[2] - a_col[2]) * k)),
        ))
    return tuple(lut)


DAY_CYCLE_LUT = _build_day_cycle_lut()


def day_cycle_phase_index(t: float) -> int:
    """Nearest phase-table index for a normalised music phase t."""
    t = max(0.0, min(1.0, float(t)))
    best = 0
    best_dist = 1e9
    for index, entry in enumerate(DAY_PHASE_TABLE):
        dist = abs(t - entry[2])
        if dist < best_dist:
            best, best_dist = index, dist
    return best


def day_cycle_phase_name(t: float) -> str:
    return DAY_PHASE_TABLE[day_cycle_phase_index(t)][1]


def day_cycle_lut_index(t: float) -> int:
    t = max(0.0, min(1.0, float(t)))
    return int(round(t * (DAY_CYCLE_LUT_SIZE - 1)))


def day_cycle_wash(t: float) -> tuple[int, int, int]:
    return DAY_CYCLE_LUT[day_cycle_lut_index(t)]


def music_phase(position: float, duration: float) -> float:
    """Normalised music phase t in [0, 1]; 0.0 when there is no track."""
    try:
        duration = float(duration)
        position = float(position)
    except (TypeError, ValueError):
        return 0.0
    if duration <= 0.0:
        return 0.0
    return max(0.0, min(1.0, position / duration))


def _mix(a, b, t: float):
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


class MainMenu:
    def __init__(self) -> None:
        self.state = "root"            # root | classes | load | settings
        # Main-menu exit guard: no confirmation and no save may run here.
        self.exit_mode = MainMenuExitMode.QUIT_WITHOUT_SAVE
        self.allowSaveOnExit = False
        self.selected = "harcos"
        self.hits: list[tuple[pygame.Rect, str, object]] = []
        self.slots: list[SaveMeta | None] | None = None
        self.capture: str | None = None
        self.message = ""
        self.time = 0.0
        # Menu state: scroll/collapse state and keybind feedback.
        self.settings_scroll = 0.0
        self.settings_scroll_max = 0.0
        self.collapsed: set[str] = set()
        self.feedback = ""
        self.feedback_ok = True
        self.feedback_until = 0.0
        self.last_layout_info = {"ok": True, "clipped": [], "overlaps": [],
                                 "count": 0, "bounds": (0, 0, LOGICAL_W, LOGICAL_H),
                                 "viewport": (LOGICAL_W, LOGICAL_H),
                                 "side_columns": 0}
        # Root keyboard focus (Up/Down + Enter); mouse hover is separate.
        self.focus_index = 0
        self._focus_mode = False
        # Smooth hover/focus animation per button; never allocates per frame
        # beyond the small numeric updates.
        self._hover_anim: dict[object, float] = {}
        self._frame_dt = 1.0 / 60.0
        self._last_draw_time = 0.0
        self._state_fade = 0.0
        self._drawn_state = "root"
        self._fade_surface: pygame.Surface | None = None
        self._fade_size = (0, 0)
        # Full-viewport title scene, rebuilt only when the window size changes.
        self._scene_key: tuple[int, int] | None = None
        self._scene_scale = 1.0
        self._back: pygame.Surface | None = None
        self._buildings: pygame.Surface | None = None
        self._mid: pygame.Surface | None = None
        self._front: pygame.Surface | None = None
        self._building_windows = 0
        # Layer-order lock state: reset every frame, validated after drawing
        # and checked again whenever the scene is rebuilt on resize.
        self.layer_z = dict(MAIN_MENU_LAYER_Z)
        self.last_layer_order: list[str] = []
        self._frame_layers: list[str] = []
        validate_main_menu_layer_z()
        self._crest: pygame.Surface | None = None
        self._crest_glow: pygame.Surface | None = None
        self._torch_halo: pygame.Surface | None = None
        self._flame_sprite: pygame.Surface | None = None
        self._title_glow: pygame.Surface | None = None
        self._torches: list[tuple[int, int]] = []
        self._crest_center = (0, 0)
        # Music-driven day cycle state.  Only the active menu track's length
        # and playback position advance it; a pause keeps the last phase.
        self._day_overlay: pygame.Surface | None = None
        self._day_wash: tuple[int, int, int] = DAY_CYCLE_LUT[0]
        self._day_lut_index = 0
        self.day_phase_t = 0.0
        self.day_phase_index = 0
        self.day_phase_name = DAY_PHASE_TABLE[0][1]
        self.music_track_duration = 0.0
        self.music_playback_position = 0.0
        self.music_playing = False
        # Main-menu weather service + pooled renderer.  The renderer assets are
        # loaded lazily on the first draw; the service is data-driven from
        # game/data/mainmenu_weather.json (no season/hour branches in code).
        self.weather_service = MainMenuWeatherService()
        self.weather_state = self.weather_service.state
        self.weather_assets: WeatherAssets | None = None
        self.weather_renderer: MainMenuWeatherRenderer | None = None
        self.weather_slider_drag = False
        self.weather_active_particles = 0
        self.weather_light_particles = 0
        self.weather_pool_updates = 0
        self.weather_torch_anchor_error_px = 0.0
        self._weather_track = pygame.Rect(0, 0, 0, 0)
        self._weather_track_canvas = pygame.Rect(0, 0, 0, 0)
        # Pooled drifting embers: (nx, ny, rise, amp, freq, phase, drift,
        # half_size, sprite).  Position is a pure function of time, so a
        # resize reuses the same pool without any allocation.
        self._embers: list[tuple] = []
        ember_colors = ((255, 178, 92), (255, 204, 128), (226, 144, 72),
                        (255, 226, 170))
        for index in range(44):
            size = 3 + (index % 3)
            sprite = _menu_glow(size + 2, ember_colors[index % 4],
                                0.9).copy()
            self._embers.append((
                ((index * 0.237) % 1.0),
                ((index * 0.619 + 0.13) % 1.0),
                0.25 + 0.10 * (index % 5),
                0.25 + 0.14 * ((index * 7) % 4),
                0.5 + 0.17 * (index % 6),
                index * 0.83,
                0.12 * ((index % 5) - 2),
                size + 2,
                sprite,
            ))
        # Scratch page for the 1280x720 sub-screens and its scaled copy.
        self._page: pygame.Surface | None = None
        self._page_scaled: pygame.Surface | None = None
        self._backdrop: pygame.Surface | None = None
        self._strips: dict[tuple[int, int], pygame.Surface] = {}
        self._in_page = False
        self._page_hits: list[tuple[pygame.Rect, str, object]] = []
        self.scene = "living"           # or "classic", see the module docstring
        self.backdrop = MenuBackdrop()
        self._veil: pygame.Surface | None = None

    # ------------------------------------------------------------------
    def refresh_saves(self) -> None:
        self.slots = list_slots()
        # A corrupt or hand-edited slot was deleted by the loader: say so on
        # the save list instead of silently dropping the entry.
        notices = take_save_notices()
        if notices:
            self.message = notices[0]

    def update(self, dt: float) -> None:
        self.time += dt

    def update_day_cycle(self, game) -> None:
        """Advance the day cycle from the menu track's duration/position.

        t = clamp(playback_position / track_duration, 0, 1).  A paused or
        stopped track does not change the phase.  The colour comes from the
        precomputed LUT and the pooled overlay surface, so the frame loop does
        no per-frame allocation.
        """
        audio = getattr(game, "audio", None) if game is not None else None
        if audio is None:
            self.music_playing = False
            return
        try:
            duration = max(0.0, float(getattr(audio, "track_duration", 0.0)))
        except (TypeError, ValueError):
            duration = 0.0
        playing_attr = getattr(audio, "track_playing", None)
        if playing_attr is None:
            playing = duration > 0.0 and not bool(getattr(audio, "paused", False))
        else:
            playing = bool(playing_attr)
        if not playing or duration <= 0.0:
            self.music_playing = False
            return
        try:
            position = max(0.0, float(getattr(audio, "playback_position", 0.0)))
        except (TypeError, ValueError):
            position = 0.0
        self.music_track_duration = duration
        self.music_playback_position = position
        self.music_playing = True
        t = music_phase(position, duration)
        self.day_phase_t = t
        index = day_cycle_lut_index(t)
        self._day_lut_index = index
        self._day_wash = DAY_CYCLE_LUT[index]
        phase_index = day_cycle_phase_index(t)
        if phase_index != self.day_phase_index:
            self.day_phase_index = phase_index
            self.day_phase_name = DAY_PHASE_TABLE[phase_index][1]

    def _music_daylight(self) -> float:
        """Normalised brightness of the music-driven day-cycle LUT wash."""
        r, g, b = self._day_wash
        luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
        return max(0.0, min(1.0, luminance / 0.62))

    def update_weather(self, game) -> None:
        """Compose local date/season/hour weather without overriding the day LUT."""
        state = self.weather_service.update(
            music_t=self.day_phase_t,
            music_daylight=self._music_daylight(),
            weather_auto=bool(getattr(game, "weather_auto", True)),
            precipitation=int(getattr(game, "weather_precipitation", 70)),
            allow_simulation=bool(getattr(game, "allow_weather_simulation", False)),
            simulated_datetime=getattr(game, "simulated_datetime", None),
        )
        self.weather_state = state
        if game is not None and hasattr(game, "mainmenu_weather_state"):
            game.mainmenu_weather_state = state

    def _ensure_weather(self) -> None:
        if self.weather_renderer is not None:
            return
        self.weather_assets = WeatherAssets()
        self.weather_renderer = MainMenuWeatherRenderer(
            self.weather_assets, self.weather_service.config)

    def weather_status(self) -> dict:
        """Audit snapshot (never called in the frame loop)."""
        status = {
            "effect_id": self.weather_state.effect_id,
            "effect_label": self.weather_state.effect_label,
            "season": self.weather_state.season,
            "season_label": self.weather_state.season_label,
            "period": self.weather_state.period,
            "period_label": self.weather_state.period_label,
            "local_date": self.weather_state.local_date,
            "local_hour": self.weather_state.local_hour,
            "local_minute": self.weather_state.local_minute,
            "precipitation_intensity": self.weather_state.precipitation_intensity,
            "alpha": round(self.weather_state.alpha, 4),
            "density": round(self.weather_state.density, 4),
            "wind": [round(self.weather_state.wind_x, 4),
                     round(self.weather_state.wind_y, 4)],
            "torch_contrast": round(self.weather_state.torch_contrast, 4),
            "music_phase_t": round(self.weather_state.music_phase_t, 4),
            "fallback": self.weather_state.fallback,
            "fallback_reason": self.weather_state.fallback_reason,
            "simulated": self.weather_state.simulated,
            "active_particles": self.weather_active_particles,
            "light_particles": self.weather_light_particles,
            "pool_updates": self.weather_pool_updates,
            "torch_anchor_error_px": self.weather_torch_anchor_error_px,
            "layer_order": list(self.last_layer_order),
            "layer_z": dict(MAIN_MENU_LAYER_Z),
            "building_windows": self._building_windows,
        }
        if self.weather_renderer is not None:
            status.update(self.weather_renderer.status())
        return status

    def drag_weather_slider(self, pos, game) -> bool:
        """Update the precipitation slider while the pointer is held down."""
        track = self._weather_track_canvas
        if not self.weather_slider_drag or track.width <= 0:
            return False
        frac = max(0.0, min(1.0, (float(pos[0]) - track.x)
                            / max(1, track.width)))
        setter = getattr(game, "set_weather_intensity", None)
        if callable(setter):
            setter(int(round(frac * 100.0)), persist=False)
        return True

    def end_weather_drag(self) -> None:
        self.weather_slider_drag = False

    def _go(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.settings_scroll = 0.0
            self._state_fade = 1.0
            self.weather_slider_drag = False

    def _set_feedback(self, message: str, ok: bool = True) -> None:
        self.feedback = message
        self.feedback_ok = bool(ok)
        self.feedback_until = self.time + 4.5

    def scroll_by(self, delta: float) -> None:
        if self.state == "settings" and self.capture is None:
            self.settings_scroll = max(0.0, min(self.settings_scroll_max,
                                                self.settings_scroll + delta))

    # ------------------------------------------------------------------
    def click(self, pos) -> tuple[str, object] | None:
        for rect, action, payload in self.hits:
            if rect.collidepoint(pos):
                self._focus_mode = False
                if action == "toggle_section":
                    section = str(payload)
                    if section in self.collapsed:
                        self.collapsed.discard(section)
                    else:
                        self.collapsed.add(section)
                    return None
                if action == "weather_slider":
                    track = (self._weather_track_canvas
                             if self._weather_track_canvas.width > 0
                             else self._weather_track)
                    frac = 0.0 if track.width <= 0 else max(
                        0.0, min(1.0, (float(pos[0]) - track.x)
                            / max(1, track.width)))
                    self.weather_slider_drag = True
                    return "weather_intensity", frac
                return action, payload
        return None

    def key(self, key: int, game=None):
        if self.capture is not None:
            if key == pygame.K_ESCAPE:
                self._set_feedback("Átállítás megszakítva.", False)
                self.capture = None
                return None
            if is_modifier(key) and self.capture != SPRINT_ACTION:
                self._set_feedback("A módosítóbillentyű önmagában nem használható.",
                                   False)
                return None
            if game is not None:
                action = self.capture
                swapped, old_key = game.keybinds.swap_preview(action, key)
                if game.keybinds.assign(action, key):
                    game.persist_settings()
                    label = ACTION_LABELS.get(action, action)
                    message = f"{label} → {key_name(key)}"
                    if swapped:
                        message += (f" · csere: {ACTION_LABELS.get(swapped, swapped)}"
                                   f" → {key_name(old_key)}")
                    self._set_feedback(message, True)
                else:
                    self._set_feedback("Ez a gomb nem rendelhető ehhez a művelethez.",
                                       False)
                # Ignore the key's auto-repeat until it is released, so a held
                # key cannot scroll the settings list after the rebind.
                game._capture_release_key = key
            self.capture = None
            return None
        if key == pygame.K_ESCAPE:
            if self.state != "root":
                self._go("root")
                self.message = ""
                return None
            return ("quit", None)
        if self.state == "root":
            count = len(ROOT_ENTRIES)
            if key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                self.focus_index = (self.focus_index + 1) % count
                self._focus_mode = True
                return None
            if key in (pygame.K_UP, pygame.K_w):
                self.focus_index = (self.focus_index - 1) % count
                self._focus_mode = True
                return None
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self._focus_mode = True
                return (ROOT_ENTRIES[self.focus_index][0], None)
            return None
        if self.state == "settings":
            if key in (pygame.K_DOWN, pygame.K_s):
                self.scroll_by(34.0)
                return None
            if key in (pygame.K_UP, pygame.K_w):
                self.scroll_by(-34.0)
                return None
            if key == pygame.K_PAGEDOWN:
                self.scroll_by(240.0)
                return None
            if key == pygame.K_PAGEUP:
                self.scroll_by(-240.0)
                return None
            if key == pygame.K_HOME:
                self.scroll_by(-9999.0)
                return None
            if key == pygame.K_END:
                self.scroll_by(9999.0)
                return None
        if self.state == "classes":
            if pygame.K_1 <= key <= pygame.K_4:
                self.selected = CLASS_ORDER[key - pygame.K_1]
                return None
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return ("start", self.selected)
        return None

    # ------------------------------------------------------------------
    def draw(self, surface, game, mouse_pos) -> None:
        self.hits = []
        w, h = surface.get_size()
        w, h = max(1, w), max(1, h)
        dt = self.time - self._last_draw_time
        if dt <= 0.0 or dt > 0.1:
            dt = 1.0 / 60.0
        self._last_draw_time = self.time
        self._frame_dt = dt
        if self.state != self._drawn_state:
            # Also covers direct ``menu.state = ...`` assignments made by the
            # game's menu actions, so every screen change fades smoothly.
            self._drawn_state = self.state
            self._state_fade = 1.0
            self.focus_index = 0
            self._focus_mode = False
        self.update_day_cycle(game)
        self.update_weather(game)
        classic = self.scene == "classic"
        self._frame_layers = []
        if classic:
            self._ensure_weather()
            self._ensure_scene(w, h)
            self._draw_scene(surface, w, h)
            # Layer 3 (topmost): title art, title text, menu buttons, tooltips.
            self._begin_layer("title_menu")
            self._draw_title_art(surface, w, h)
        else:
            self._draw_living_scene(surface, game)
        if self.state == "root":
            self._draw_root(surface, mouse_pos)
        else:
            self._draw_paged(surface, game, mouse_pos, w, h)
        if classic:
            self._end_layer_frame()
        if self._state_fade > 0.0:
            self._state_fade = max(0.0, self._state_fade - dt * 5.5)
            fade = self._fade_surface
            if fade is None or self._fade_size != (w, h):
                fade = self._fade_surface = pygame.Surface((w, h))
                self._fade_size = (w, h)
            fade.fill((6, 5, 4))
            fade.set_alpha(int(150 * self._state_fade ** 1.6))
            surface.blit(fade, (0, 0))
        if len(self._hover_anim) > 600:
            self._hover_anim.clear()
        self.last_layout_info = T.validate_layout(
            [rect for rect, _action, _payload in self.hits],
            pygame.Rect(0, 0, w, h))
        self.last_layout_info["viewport"] = (w, h)
        # The root screen draws directly on the full canvas and the sub-pages
        # are fitted inside it: there are no non-interactive side columns.
        self.last_layout_info["side_columns"] = 0

    # ------------------------------------------------------------------
    # Layered, animated BG1-inspired title scene
    # ------------------------------------------------------------------
    def _begin_layer(self, layer: str) -> None:
        """Record one draw layer and reject any out-of-order render pass."""
        z = int(MAIN_MENU_LAYER_Z[layer])
        if self._frame_layers:
            previous = self._frame_layers[-1]
            if z <= int(MAIN_MENU_LAYER_Z[previous]):
                raise AssertionError(
                    f"main-menu draw order violation: layer '{layer}' (z={z}) "
                    f"after '{previous}' (z={MAIN_MENU_LAYER_Z[previous]})")
        self._frame_layers.append(layer)

    def _end_layer_frame(self) -> None:
        self.last_layer_order = list(self._frame_layers)
        if __debug__ and tuple(self._frame_layers) != MAIN_MENU_LAYER_ORDER:
            raise AssertionError(
                "main-menu draw order incomplete: "
                f"{self._frame_layers} != {list(MAIN_MENU_LAYER_ORDER)}")

    def _ensure_scene(self, w: int, h: int) -> None:
        if self._scene_key == (w, h):
            return
        self._scene_key = (w, h)
        self._build_scene(w, h)

    def _build_scene(self, w: int, h: int) -> None:
        if __debug__:
            validate_main_menu_layer_z()
        self.layer_z = dict(MAIN_MENU_LAYER_Z)
        s = max(0.55, min(1.6, min(w / 1280.0, h / 720.0)))
        self._scene_scale = s
        margin = 20
        W, H = w + margin * 2, h + margin * 2
        horizon = int(H * 0.64)
        rng = _SceneNoise(7 + w * 131 + h * 17)

        # --- Layer 0: sky and horizon (day cycle + weather colour) --------
        back = pygame.Surface((W, H))
        bands = 26
        for index in range(bands):
            t = index / (bands - 1)
            if t < 0.64:
                k = t / 0.64
                color = (int(10 + 22 * k), int(9 + 10 * k), int(12 + 2 * k))
            else:
                k = (t - 0.64) / 0.36
                color = (int(32 - 18 * k), int(20 - 11 * k), int(14 - 7 * k))
            y0 = index * H // bands
            pygame.draw.rect(back, color, (0, y0, W, H // bands + 1))
        haze = _menu_glow(max(40, int(w * 0.30)), (196, 120, 58))
        haze.set_alpha(70)
        hx = W // 2 - haze.get_width() // 2
        hy = horizon - haze.get_height() // 2 - int(24 * s)
        back.blit(haze, (hx, hy))
        moon = _menu_glow(max(18, int(52 * s)), (236, 214, 176))
        moon.set_alpha(120)
        mx = int(W * 0.74) - moon.get_width() // 2
        my = int(H * 0.13) - moon.get_height() // 2
        back.blit(moon, (mx, my))
        pygame.draw.circle(back, (228, 214, 190), (int(W * 0.74), int(H * 0.13)),
                           max(4, int(13 * s)))
        # Distant mountain ridge sits on the horizon line (layer 0).
        ridge = [(0, horizon)]
        x = 0
        while x <= W:
            ridge.append((x, horizon - int((26 + 46 * rng.next()) * s)))
            x += max(18, int(96 * s))
        ridge += [(W, horizon), (W, horizon + 8), (0, horizon + 8)]
        pygame.draw.polygon(back, (14, 12, 13), ridge)

        # --- Layer 1: distant + mid BG1-style building silhouettes --------
        # Alpha surface: windows are cut out of the silhouette and re-filled
        # with a translucent warm mask, so the background day tone (layer 0)
        # shows through the openings while the building mass stays opaque.
        buildings = pygame.Surface((W, H), pygame.SRCALPHA)
        windows: list[tuple[pygame.Rect, bool]] = []
        wall_top = horizon - int(22 * s)
        pygame.draw.rect(buildings, (18, 15, 14), (0, wall_top, W, int(30 * s)))
        count = max(7, int(W / max(60, int(120 * s))))
        for index in range(count):
            tx = int((index + 0.35 + 0.3 * rng.next()) * W / count)
            tw = max(10, int((22 + 26 * rng.next()) * s))
            th = int((34 + 92 * rng.next()) * s)
            top = wall_top - th
            pygame.draw.rect(buildings, (17, 14, 14),
                             (tx - tw // 2, top, tw, th + 8))
            # battlements
            step = max(5, tw // 4)
            for bx in range(tx - tw // 2, tx + tw // 2, step * 2):
                pygame.draw.rect(buildings, (17, 14, 14),
                                 (bx, top - max(3, step // 2),
                                  step, max(3, step // 2)))
            if rng.next() > 0.35:
                pygame.draw.polygon(buildings, (16, 13, 13),
                                    [(tx - tw // 2, top), (tx, top - int(26 * s)),
                                     (tx + tw // 2, top)])
            # window openings (transparent mask + optional warm light)
            for _ in range(int(2 + 3 * rng.next())):
                wx = tx - tw // 2 + int(4 + rng.next() * max(1, tw - 8))
                wy = top + int(8 + rng.next() * max(1, th - 16))
                windows.append((pygame.Rect(
                    wx, wy, max(2, int(3 * s)), max(2, int(4 * s))),
                    rng.next() > 0.25))
        # Mid-distance BG1-style townhouse row in front of the far wall.
        house_count = max(6, int(W / max(70, int(140 * s))))
        base_y = horizon + max(2, int(4 * s))
        for index in range(house_count):
            width = int((58 + 46 * rng.next()) * s)
            height = int((26 + 40 * rng.next()) * s)
            hx = int((index + 0.15 + 0.7 * rng.next()) * W / house_count)
            left = hx - width // 2
            top = base_y - height
            pygame.draw.rect(buildings, (24, 20, 17),
                             (left, top, width, height))
            pygame.draw.polygon(buildings, (20, 17, 15),
                                [(left - int(4 * s), top),
                                 (left + width // 2,
                                  top - int((16 + 12 * rng.next()) * s)),
                                 (left + width + int(4 * s), top)])
            for row in range(2):
                wy = top + int(8 + row * height * 0.42)
                if wy < base_y - 3:
                    pygame.draw.line(buildings, (17, 14, 12),
                                     (left + int(4 * s), wy),
                                     (left + width - int(4 * s), wy),
                                     max(1, int(2 * s)))
            for _ in range(int(1 + 3 * rng.next())):
                wx = left + int(8 + rng.next() * max(1, width - 16))
                wy = top + int(7 + rng.next() * max(1, height - 14))
                windows.append((pygame.Rect(
                    wx, wy, max(2, int(4 * s)), max(2, int(5 * s))),
                    rng.next() > 0.35))
        for rect, lit in windows:
            buildings.fill((0, 0, 0, 255), rect,
                           special_flags=pygame.BLEND_RGBA_SUB)
            if lit:
                buildings.fill((186, 118, 54, 118), rect)
        self._building_windows = len(windows)

        # --- Layer 2: floor, gothic arches, torch pillars -----------------
        mid = pygame.Surface((W, H), pygame.SRCALPHA)
        for row in range(12):
            t = row / 11.0
            y = int((H - horizon) * (t ** 1.55))
            pygame.draw.line(mid, (24 + int(10 * t), 19 + int(8 * t),
                                   14 + int(6 * t), 255),
                             (0, horizon + y), (W, horizon + y), 1)
        for column in range(-10, 11):
            xb = W // 2 + column * int(150 * s)
            xt = W // 2 + column * int(46 * s)
            pygame.draw.line(mid, (52, 43, 31, 190), (xt, horizon), (xb, H), 1)
        # Gothic arcade framing the title: slender columns and pointed arches.
        arch_top = int(H * 0.05)
        span = max(120, int(w * 0.22))
        col_w = max(10, int(22 * s))
        left_x = max(int(w * 0.02), W // 2 - span * 2 - int(150 * s))
        for step in range(5):
            cx = left_x + step * span
            if cx > W - 20:
                break
            for mirror in (cx, W - cx):
                pygame.draw.rect(mid, (22, 18, 15), (mirror - col_w // 2, arch_top,
                                                    col_w, horizon - arch_top + 4))
                pygame.draw.rect(mid, (40, 34, 27), (mirror - col_w // 2, arch_top,
                                                    max(2, col_w // 4),
                                                    horizon - arch_top + 4))
                pygame.draw.rect(mid, (46, 39, 30),
                                 (mirror - col_w, arch_top - int(8 * s),
                                  col_w * 2, max(4, int(10 * s))))
            if step < 4:
                arc = pygame.Rect(cx, arch_top, span, int(230 * s))
                pygame.draw.arc(mid, (40, 34, 27), arc, 0.0, math.pi, max(2, int(5 * s)))
                inner = pygame.Rect(cx + int(8 * s), arch_top + int(8 * s),
                                    span - int(16 * s), int(214 * s))
                pygame.draw.arc(mid, (24, 20, 16), inner, 0.0, math.pi,
                                max(1, int(2 * s)))

        # Two torch pillars anchored in screen space; their screen position
        # includes the mid-layer parallax drift so the flame, halo and bracket
        # always share one coordinate space.
        self._torches = [(int(w * 0.105), int(h * 0.295)),
                         (int(w * 0.895), int(h * 0.295))]
        for index, (tx, ty) in enumerate(self._torches):
            lx, ly = tx + margin, ty + margin
            pw = max(14, int(30 * s))
            pygame.draw.rect(mid, (34, 29, 23), (lx - pw, 0, pw * 2, H))
            pygame.draw.rect(mid, (54, 45, 34), (lx - pw, 0, max(3, pw // 3), H))
            pygame.draw.rect(mid, (22, 18, 15), (lx + pw - max(3, pw // 3), 0,
                                                 max(3, pw // 3), H))
            seam = max(20, int(44 * s))
            for y in range(0, H, seam):
                pygame.draw.line(mid, (20, 16, 13), (lx - pw, y), (lx + pw, y),
                                 max(1, int(2 * s)))
            # capital and base blocks
            pygame.draw.rect(mid, (46, 38, 29), (lx - pw - int(8 * s), 0,
                                                 (pw + int(8 * s)) * 2,
                                                 max(6, int(24 * s))))
            pygame.draw.rect(mid, (48, 40, 30), (lx - pw - int(10 * s),
                                                 horizon - int(14 * s),
                                                 (pw + int(10 * s)) * 2,
                                                 int(18 * s)))
            # Wall sconce bracket and wooden torch handle under the flame.
            bracket = max(2, int(6 * s))
            pygame.draw.rect(mid, (70, 66, 64),
                             (lx - int(12 * s), ly + int(6 * s),
                              int(24 * s), bracket))
            pygame.draw.rect(mid, (56, 40, 25),
                             (lx - max(2, int(4 * s)), ly + int(4 * s),
                              max(4, int(8 * s)), int(42 * s)))
            pygame.draw.rect(mid, (88, 70, 42),
                             (lx - max(2, int(5 * s)), ly + int(30 * s),
                              max(5, int(10 * s)), max(3, int(6 * s))))

        # --- foreground layer: vignette and corner shadow -----------------
        front = pygame.Surface((W, H), pygame.SRCALPHA)
        for index in range(14):
            alpha = 8 + index * 4
            pygame.draw.rect(front, (0, 0, 0, alpha), (0, 0, W, H),
                             max(2, int((26 - index * 2) * s)))
        top_grad = pygame.Surface((W, max(8, int(H * 0.16))), pygame.SRCALPHA)
        for row in range(top_grad.get_height()):
            a = int(110 * (1.0 - row / max(1, top_grad.get_height())) ** 1.5)
            pygame.draw.line(top_grad, (4, 3, 3, a), (0, row), (W, row))
        front.blit(top_grad, (0, 0))
        bottom_grad = pygame.Surface((W, max(8, int(H * 0.20))), pygame.SRCALPHA)
        bh = bottom_grad.get_height()
        for row in range(bh):
            a = int(150 * (row / max(1, bh)) ** 1.7)
            pygame.draw.line(bottom_grad, (4, 3, 3, a), (0, row), (W, row))
        front.blit(bottom_grad, (0, H - bh))

        self._back = back
        self._buildings = buildings
        self._mid = mid
        self._front = front

        # Shared light sprites: one halo and one flame core for both torches.
        self._torch_halo = _menu_glow(max(60, int(155 * s)), (255, 170, 84))
        self._flame_sprite = _menu_flame(max(6, int(13 * s)))
        self._title_glow = _menu_glow(max(70, int(260 * s)), (214, 150, 70), 0.55)
        # One reusable full-viewport wash surface for the day-cycle LUT.
        self._day_overlay = pygame.Surface((w, h))
        if self.weather_renderer is not None:
            self.weather_renderer.resize(w, h)
        # Crest: a gilded shield with sword and rune above the title.
        self._crest_center = (w // 2, int(h * 0.062))
        self._crest = self._build_crest(s)
        self._crest_glow = _menu_glow(max(40, int(96 * s)), (255, 200, 110))

    def _build_crest(self, s: float) -> pygame.Surface:
        cw, ch = max(40, int(74 * s)), max(50, int(86 * s))
        surf = pygame.Surface((cw, ch), pygame.SRCALPHA)
        cx = cw // 2
        shield = [(cx, 2), (cw - 6, int(ch * 0.16)), (cw - 10, int(ch * 0.62)),
                  (cx, ch - 2), (10, int(ch * 0.62)), (6, int(ch * 0.16))]
        pygame.draw.polygon(surf, (34, 27, 20), shield)
        pygame.draw.polygon(surf, T.GOLD_DIM, shield, max(1, int(2 * s)))
        inner = [(cx, int(ch * 0.12)), (cw - int(12 * s), int(ch * 0.22)),
                 (cw - int(15 * s), int(ch * 0.58)), (cx, ch - int(12 * s)),
                 (int(15 * s), int(ch * 0.58)), (int(12 * s), int(ch * 0.22))]
        pygame.draw.polygon(surf, (48, 36, 24), inner)
        # Sword: blade, crossguard, pommel.
        pygame.draw.polygon(surf, (208, 190, 150),
                            [(cx, int(ch * 0.18)), (cx + max(2, int(4 * s)),
                                                    int(ch * 0.30)),
                             (cx + max(1, int(2 * s)), int(ch * 0.66)),
                             (cx - max(1, int(2 * s)), int(ch * 0.66)),
                             (cx - max(2, int(4 * s)), int(ch * 0.30))])
        pygame.draw.line(surf, T.GOLD, (cx - int(13 * s), int(ch * 0.62)),
                         (cx + int(13 * s), int(ch * 0.62)), max(2, int(4 * s)))
        pygame.draw.line(surf, (110, 76, 40), (cx, int(ch * 0.66)),
                         (cx, int(ch * 0.80)), max(2, int(4 * s)))
        pygame.draw.circle(surf, T.GOLD, (cx, int(ch * 0.82)),
                           max(2, int(3 * s)))
        return surf

    def _draw_scene(self, surface, w: int, h: int) -> None:
        margin = 20
        s = self._scene_scale
        t = self.time
        # --- Layer 0: variable background (backmost) ----------------------
        # Sky/horizon first, then the music-driven day-cycle wash, then the
        # pixelfx colour weather.  Both stay behind every building/column.
        self._begin_layer("background")
        surface.fill((8, 7, 7))
        dx_back = int(math.sin(t * 0.11) * 7.0 * s)
        dy_back = int(math.cos(t * 0.085) * 4.0 * s)
        surface.blit(self._back, (dx_back - margin, dy_back - margin))
        if self._day_overlay is not None and self._day_wash != (0, 0, 0):
            self._day_overlay.fill(self._day_wash)
            surface.blit(self._day_overlay, (0, 0),
                         special_flags=pygame.BLEND_RGBA_ADD)
        weather_renderer = self.weather_renderer
        weather_state = self.weather_state
        if weather_renderer is not None:
            weather_renderer.draw_color(surface, weather_state,
                                        self._frame_dt, t)

        # --- Layer 1: building silhouettes (subtle parallax) --------------
        self._begin_layer("buildings")
        dx_build = int(math.sin(t * 0.14 + 0.5) * 10.0 * s)
        dy_build = int(math.cos(t * 0.105 + 0.2) * 4.0 * s)
        surface.blit(self._buildings, (dx_build - margin, dy_build - margin))

        # --- Layer 2: columns, arch, floor, torches and light/glow --------
        self._begin_layer("structure")
        dx_mid = int(math.sin(t * 0.17 + 1.1) * 13.0 * s)
        dy_mid = int(math.cos(t * 0.13 + 0.4) * 5.0 * s)
        surface.blit(self._mid, (dx_mid - margin, dy_mid - margin))
        # Torches: halo, flame core and handle all follow the same anchored
        # point and the same mid-layer parallax transform.  The weather only
        # weights the halo contrast; the pivot never moves.
        halo = self._torch_halo
        flame = self._flame_sprite
        hr = halo.get_width() // 2
        fr = flame.get_width() // 2
        torch_contrast = max(0.65, min(1.5, float(
            getattr(weather_state, "torch_contrast", 1.0))))
        for index, (ax, ay) in enumerate(self._torches):
            x = ax + dx_mid
            y = ay + dy_mid
            phase = index * 1.9
            flicker = (0.62 + 0.24 * math.sin(t * 7.3 + phase)
                       + 0.14 * math.sin(t * 12.7 + phase * 2.1))
            flicker = max(0.18, min(1.0, flicker))
            halo.set_alpha(min(255, int((105 + 125 * flicker) * torch_contrast)))
            surface.blit(halo, (x - hr, y - hr))
            flame.set_alpha(255)
            surface.blit(flame, (x - fr, y - fr))
            pygame.draw.circle(surface, (255, 240, 200), (x, y),
                               max(1, int((2.0 + 2.0 * flicker) * s)))
        # Additive light weather + torch-anchored glow stay in layer 2.
        if weather_renderer is not None:
            weather_renderer.draw_light(surface, weather_state,
                                        self._frame_dt, t, self._torches,
                                        dx_mid, dy_mid)
            self.weather_active_particles = weather_renderer.active_particles
            self.weather_light_particles = weather_renderer.light_particles
            self.weather_pool_updates = weather_renderer.pool_updates
            self.weather_torch_anchor_error_px = (
                weather_renderer.torch_anchor_error_px)
        dx_front = int(math.sin(t * 0.27 + 2.0) * 4.0 * s)
        surface.blit(self._front, (dx_front - margin, -margin))
        # Pooled drifting embers and dust motes.
        for (nx, ny, rise, amp, freq, phase, drift, half, sprite) in self._embers:
            px = int((nx * w + math.sin(t * freq + phase) * amp * 18.0 * s
                      + t * drift * 8.0) % w)
            py = int((ny * h - (t * rise * 26.0 * s)) % h)
            alpha = int(46 + 112 * (0.5 + 0.5 * math.sin(t * 1.7 + phase)))
            sprite.set_alpha(alpha)
            surface.blit(sprite, (px - half, py - half))

    def _draw_title_art(self, surface, w: int, h: int) -> None:
        """Layer 3 header art: pulsing crest and warm title shimmer."""
        t = self.time
        crest_cx, crest_cy = self._crest_center
        pulse = 0.5 + 0.5 * math.sin(t * 1.25)
        crest_glow = self._crest_glow
        crest_glow.set_alpha(int(50 + 100 * pulse))
        cr = crest_glow.get_width() // 2
        surface.blit(crest_glow, (crest_cx - cr, crest_cy - cr))
        crest = self._crest
        surface.blit(crest, (crest_cx - crest.get_width() // 2,
                             crest_cy - crest.get_height() // 2))
        title_glow = self._title_glow
        title_glow.set_alpha(int(36 + 44 * (0.5 + 0.5 * math.sin(t * 1.8))))
        tr = title_glow.get_width() // 2
        surface.blit(title_glow, (w // 2 - tr,
                                  int(h * 0.215) - title_glow.get_height() // 2))

    def _draw_living_scene(self, surface, game) -> None:
        """Living scene of the hour, season and holiday (``menu_backdrop``)."""
        auto = bool(getattr(game, "weather_auto", True))
        share = int(getattr(game, "weather_precipitation", 70)) / 70.0
        self.backdrop.set_weather(auto, share)
        self.backdrop.draw(surface, self.time)
        if self.state != "root":
            # Cards and tables need a quiet ground behind their small print.
            if self._veil is None or self._veil.get_size() != surface.get_size():
                self._veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
                self._veil.fill((10, 9, 12, 120))
            surface.blit(self._veil, (0, 0))

    # ------------------------------------------------------------------
    # Responsive root layout and animated buttons
    # ------------------------------------------------------------------
    def _root_scale(self, w: int, h: int) -> float:
        return max(0.55, min(1.6, min(w / 1280.0, h / 720.0)))

    def _button(self, surface, rect, label, mouse_pos, primary=False,
                enabled=True, action=None, focus=False, size=None) -> None:
        rect = pygame.Rect(rect)
        hover = enabled and rect.collidepoint(mouse_pos)
        key = action if action is not None else (label, rect.x, rect.y)
        cur = self._hover_anim.get(key, 0.0)
        target = 1.0 if (enabled and (hover or focus)) else 0.0
        cur += (target - cur) * min(1.0, self._frame_dt * 14.0)
        if abs(target - cur) < 0.01:
            cur = target
        self._hover_anim[key] = cur
        if not enabled:
            fill, border = (26, 22, 18), (96, 82, 56)
        elif primary:
            fill = _mix((52, 40, 24), (84, 62, 32), cur)
            border = _mix(T.GOLD_DIM, T.GOLD_BRIGHT, cur)
        else:
            fill = _mix((32, 27, 22), (58, 46, 31), cur)
            border = _mix(T.GOLD_DIM, T.GOLD_BRIGHT, cur)
        T.panel(surface, rect, fill, border, 2)
        if cur > 0.04:
            # Warm inner halo and a rising gold underline follow the hover
            # progress; both stay inside the hit rectangle.
            inset = rect.inflate(-6, -6)
            glow = pygame.Rect(inset.x, inset.y, inset.width,
                               max(1, int(inset.height * 0.45)))
            strip = self._strips.get(glow.size)
            if strip is None:
                strip = self._strips[glow.size] = pygame.Surface(glow.size,
                                                                 pygame.SRCALPHA)
            strip.fill((int(232 * cur), int(170 * cur), int(86 * cur),
                        int(40 * cur)))
            surface.blit(strip, glow.topleft)
            line_w = int((rect.width - 16) * cur)
            if line_w > 1:
                pygame.draw.rect(surface, _mix((120, 92, 50), T.GOLD_BRIGHT, cur),
                                 (rect.centerx - line_w // 2, rect.bottom - 4,
                                  line_w, max(1, 2)))
        color = T.GOLD_BRIGHT if (enabled and cur > 0.3) else (
            T.PARCHMENT if enabled else (100, 92, 78))
        if primary and enabled:
            color = T.GOLD_BRIGHT
        font_size = size if size is not None else (18 if primary else 16)
        T.text(surface, label, (rect.centerx, rect.y + rect.height // 2 -
                                int(font_size * 0.62)),
               font_size, color, bold=True, align="center",
               title=rect.height >= 34)     # the ornate letters need room

    def _hit(self, rect, action, payload=None) -> None:
        if self._in_page:
            self._page_hits.append((pygame.Rect(rect), action, payload))
        else:
            self.hits.append((pygame.Rect(rect), action, payload))

    # ------------------------------------------------------------------
    def _draw_root(self, surface, mouse_pos) -> None:
        w, h = surface.get_size()
        s = self._root_scale(w, h)
        cx = w // 2
        title1_size = max(20, int(38 * s))
        title2_size = max(28, int(56 * s))
        title1_y = int(h * 0.115)
        T.text(surface, "SHATTERED BALDURS'", (cx, title1_y), title1_size,
               T.GOLD_BRIGHT, bold=True, align="center", title=True)
        title2_y = title1_y + int(title1_size * 1.08)
        T.text(surface, "DUNGEON", (cx, title2_y), title2_size, T.GOLD,
               bold=True, align="center", title=True)
        sub_y = title2_y + int(title2_size * 1.28)
        T.text(surface, "A MÉLYSÉG SZEMÉNEK ÁTKA", (cx, sub_y),
               max(11, int(17 * s)), T.PARCHMENT_DIM, align="center")
        line_y = sub_y + max(22, int(34 * s))
        half = max(120, int(min(w * 0.36, 300 * s)))
        pygame.draw.line(surface, T.GOLD_DIM, (cx - half, line_y),
                         (cx + half, line_y), 2)
        pygame.draw.circle(surface, T.GOLD, (cx, line_y), max(3, int(4 * s)))

        bh = max(38, int(52 * s))
        gap = max(8, int(15 * s))
        bw = int(min(w * 0.48, max(290.0, 430.0 * s)))
        total = len(ROOT_ENTRIES) * bh + (len(ROOT_ENTRIES) - 1) * gap
        y0 = max(line_y + max(26, int(44 * s)), int(h * 0.40))
        if y0 + total > h - max(34, int(46 * s)):
            y0 = max(line_y + 8, h - max(34, int(46 * s)) - total)
        focus_action = (ROOT_ENTRIES[self.focus_index][0]
                        if self._focus_mode else None)
        for index, (action, label, primary) in enumerate(ROOT_ENTRIES):
            y = y0 + index * (bh + gap)
            rect = pygame.Rect(cx - bw // 2, y, bw, bh)
            self._button(surface, rect, label, mouse_pos, primary=primary,
                         action=action, focus=(action == focus_action),
                         size=max(13, int((18 if primary else 16) * s)))
            self._hit(rect, action)
        T.text(surface, f"v{__version__}", (w - max(10, int(20 * s)), h - max(14, int(28 * s))),
               max(9, int(11 * s)), (92, 84, 68), align="right", shadow=False)

    # ------------------------------------------------------------------
    # Sub-screens: rendered on a 1280x720 page and fitted to the viewport
    # ------------------------------------------------------------------
    def _draw_paged(self, surface, game, mouse_pos, w: int, h: int) -> None:
        if self._page is None:
            self._page = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        page = self._page
        page.fill((0, 0, 0, 0))
        # Fit the page inside the viewport with a small margin; the animated
        # scene stays visible behind it and fills every edge.
        pad = max(8, int(min(w, h) * 0.025))
        aw = max(1, w - pad * 2)
        ah = max(1, h - pad * 2)
        scale = min(aw / float(LOGICAL_W), ah / float(LOGICAL_H))
        dw = max(1, int(round(LOGICAL_W * scale)))
        dh = max(1, int(round(LOGICAL_H * scale)))
        ox = (w - dw) // 2
        oy = (h - dh) // 2
        pm = ((mouse_pos[0] - ox) / scale, (mouse_pos[1] - oy) / scale)
        self._page_hits = []
        self._in_page = True
        try:
            if self.state == "classes":
                self._draw_classes(page, pm)
            elif self.state == "load":
                self._draw_load(page, pm)
            else:
                self._draw_settings(page, game, pm)
        finally:
            self._in_page = False
        if scale == 1.0 and ox == 0 and oy == 0:
            surface.blit(page, (0, 0))
        else:
            scaled = self._page_scaled
            if scaled is None or scaled.get_size() != (dw, dh):
                scaled = self._page_scaled = pygame.Surface((dw, dh), pygame.SRCALPHA)
            pygame.transform.smoothscale(page, (dw, dh), scaled)
            surface.blit(scaled, (ox, oy))
        for rect, action, payload in self._page_hits:
            r = pygame.Rect(ox + int(round(rect.x * scale)),
                            oy + int(round(rect.y * scale)),
                            max(1, int(round(rect.width * scale))),
                            max(1, int(round(rect.height * scale))))
            if action == "weather_slider":
                tr = self._weather_track
                self._weather_track_canvas = pygame.Rect(
                    ox + int(round(tr.x * scale)),
                    oy + int(round(tr.y * scale)),
                    max(1, int(round(tr.width * scale))),
                    max(1, int(round(tr.height * scale))))
            self.hits.append((r, action, payload))

    # ------------------------------------------------------------------
    def _page_backdrop(self, surface) -> None:
        """Cached translucent backdrop: the animated scene stays visible."""
        backdrop = self._backdrop
        if backdrop is None:
            backdrop = self._backdrop = pygame.Surface((LOGICAL_W, LOGICAL_H),
                                                       pygame.SRCALPHA)
            backdrop.fill((10, 9, 8, 130))
        surface.blit(backdrop, (0, 0))

    def _draw_classes(self, surface, mouse_pos) -> None:
        # Soft backdrop so the page reads as a framed window on any screen.
        self._page_backdrop(surface)
        T.text(surface, "VÁLASSZ KASZTOT", (LOGICAL_W // 2, 26), 32, T.GOLD_BRIGHT,
               bold=True, align="center")

        card_w, card_h, gap = 282, 492, 18
        total = len(CLASS_ORDER) * card_w + (len(CLASS_ORDER) - 1) * gap
        x0 = (LOGICAL_W - total) // 2
        for index, key in enumerate(CLASS_ORDER):
            cls = HERO_CLASSES[key]
            rect = pygame.Rect(x0 + index * (card_w + gap), 84, card_w, card_h)
            selected = key == self.selected
            hover = rect.collidepoint(mouse_pos)
            border = T.GOLD_BRIGHT if selected else (T.GOLD_DIM if hover else (70, 60, 46))
            T.panel(surface, rect, (30, 25, 20) if not hover else (38, 32, 25),
                    border, 3 if selected else 2)

            portrait = pygame.Rect(rect.x + 16, rect.y + 14, rect.width - 32, 182)
            self._draw_portrait(surface, portrait, cls)

            T.text(surface, cls.name, (rect.centerx, rect.y + 204), 23, T.GOLD_BRIGHT,
                   bold=True, align="center")
            T.text(surface, cls.title, (rect.centerx, rect.y + 232), 12,
                   T.PARCHMENT_DIM, align="center")

            stat_y = rect.y + 258
            for stat_index, stat in enumerate(("STR", "DEX", "CON", "INT", "WIS", "CHA")):
                col, row = stat_index % 3, stat_index // 3
                value = cls.stats[stat]
                T.text(surface, f"{stat} {value}", (rect.x + 26 + col * 84,
                                                   stat_y + row * 21),
                       12, T.PARCHMENT)
                T.text(surface, f"{ability_mod(value):+d}",
                       (rect.x + 22 + col * 84, stat_y + row * 21), 11,
                       (122, 140, 116), align="right")

            armor = ARMORS[cls.armor]
            shield = SHIELDS.get(cls.shield) if cls.shield else None
            helm = ARMORS.get(cls.helm) if cls.helm else None
            ac = (BASE_AC + armor.ac_mod + (helm.ac_mod if helm else 0)
                  + (shield.ac_mod if shield else 0)
                  - dex_ac_bonus(cls.stats["DEX"]))
            T.text(surface, f"HP {cls.max_hp}   ·   THAC0 {cls.thac0}   ·   AC {ac}",
                   (rect.centerx, stat_y + 50), 13, T.GOLD, bold=True, align="center")
            T.text(surface, f"{WEAPONS[cls.weapon].name} · {armor.name}",
                   (rect.centerx, stat_y + 72), 11, T.PARCHMENT_DIM, align="center")

            font = T.get_font(11)
            lines = T.wrap_text(cls.description, font, rect.width - 40)
            y = stat_y + 94
            for line in lines[:5]:
                T.text(surface, line, (rect.x + 20, y), 11, T.PARCHMENT, shadow=False)
                y += 14

            if selected:
                tag = pygame.Rect(rect.centerx - 52, rect.bottom - 26, 104, 18)
                pygame.draw.rect(surface, (60, 47, 28), tag)
                T.text(surface, "KIVÁLASZTVA", (tag.centerx, tag.y + 2), 10,
                       T.GOLD_BRIGHT, bold=True, align="center")
            self._hit(rect, "class", key)

        start = pygame.Rect(LOGICAL_W // 2 - 150, 612, 300, 50)
        self._button(surface, start, "Indulás", mouse_pos, primary=True,
                     action="start")
        self._hit(start, "start", self.selected)
        back = pygame.Rect(48, 618, 160, 42)
        self._button(surface, back, "Vissza", mouse_pos, action="back")
        self._hit(back, "back")
        T.text(surface, "1–4: kaszt · Enter: indulás · Esc: vissza",
               (LOGICAL_W - 48, 630), 12, T.PARCHMENT_DIM, align="right")

    def _draw_portrait(self, surface, rect, cls) -> None:
        T.panel(surface, rect, (18, 16, 14), T.GOLD_DIM, 1, inner=False)
        image = class_portrait(cls.key, rect.size, mode="contain")
        if image is not None:
            surface.blit(image, rect.topleft)
            shade = pygame.Surface(rect.size, pygame.SRCALPHA)
            shade.fill((0, 0, 0, 0))
            for index in range(40):
                pygame.draw.line(shade, (0, 0, 0, int(2 + index * 1.2)),
                                 (0, rect.height - index), (rect.width, rect.height - index))
            surface.blit(shade, rect.topleft)
        else:
            self._procedural_portrait(surface, rect, cls)
        pygame.draw.rect(surface, T.GOLD_DIM, rect, 1)

    def _procedural_portrait(self, surface, rect, cls) -> None:
        cx, cy = rect.centerx, rect.centery + 12
        pygame.draw.rect(surface, cls.portrait, rect.inflate(-4, -4))
        for radius in range(84, 10, -16):
            glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            alpha = max(4, 22 - radius // 6)
            pygame.draw.circle(glow, (*cls.color, alpha), (radius, radius), radius)
            surface.blit(glow, (cx - radius, cy - radius - 6))
        pygame.draw.ellipse(surface, cls.accent, (cx - 64, cy + 18, 128, 88))
        pygame.draw.ellipse(surface, tuple(max(0, c - 24) for c in cls.accent),
                            (cx - 48, cy + 30, 96, 70))
        if cls.key == "harcos":
            pygame.draw.arc(surface, (176, 178, 184), (cx - 30, cy - 58, 60, 62),
                            math.pi, math.tau, 9)
            pygame.draw.rect(surface, (150, 152, 158), (cx - 32, cy - 32, 64, 12))
            pygame.draw.rect(surface, (116, 118, 124), (cx - 5, cy - 34, 10, 34))
        elif cls.key == "koborlo":
            pygame.draw.ellipse(surface, (46, 62, 40), (cx - 40, cy - 62, 80, 92))
            pygame.draw.ellipse(surface, (32, 44, 30), (cx - 28, cy - 48, 56, 60))
        elif cls.key == "varazslo":
            pygame.draw.polygon(surface, (58, 46, 84),
                                [(cx, cy - 94), (cx - 48, cy - 26), (cx + 48, cy - 26)])
            pygame.draw.ellipse(surface, (36, 30, 50), (cx - 40, cy - 34, 80, 90))
        else:
            pygame.draw.ellipse(surface, (40, 36, 30), (cx - 40, cy - 56, 80, 90))
            pygame.draw.rect(surface, (26, 24, 21), (cx - 30, cy - 20, 60, 16))
        pygame.draw.circle(surface, (196, 164, 126), (cx, cy - 12), 24)
        pygame.draw.circle(surface, (110, 88, 62), (cx, cy - 12), 24, 1)
        pygame.draw.line(surface, (40, 32, 24), (cx - 11, cy - 16), (cx - 4, cy - 16), 2)
        pygame.draw.line(surface, (40, 32, 24), (cx + 4, cy - 16), (cx + 11, cy - 16), 2)
        pygame.draw.line(surface, (104, 74, 56), (cx - 7, cy + 4), (cx + 7, cy + 4), 2)

    # ------------------------------------------------------------------
    def _draw_load(self, surface, mouse_pos) -> None:
        self._page_backdrop(surface)
        if self.slots is None:
            self.refresh_saves()
        T.text(surface, "MENTÉS BETÖLTÉSE", (LOGICAL_W // 2, 54), 30, T.GOLD_BRIGHT,
               bold=True, align="center")
        slots = self.slots or [None, None, None]
        y = 140
        for index, meta in enumerate(slots[:3]):
            rect = pygame.Rect(300, y, 680, 100)
            filled = meta is not None and meta.valid
            hover = filled and rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (42, 35, 26) if hover else (26, 23, 19),
                    T.GOLD_BRIGHT if hover else (T.GOLD_DIM if filled else (62, 56, 46)), 2)
            T.text(surface, f"{index + 1}. slot", (rect.x + 18, rect.y + 10), 15,
                   T.GOLD, bold=True)
            if meta is None:
                T.text(surface, "Üres", (rect.x + 18, rect.y + 38), 20,
                       (124, 116, 100))
                T.text(surface, "Nincs mentés ebben a slotban.", (rect.x + 120, rect.y + 44),
                       12, T.PARCHMENT_DIM)
            elif not meta.valid:
                T.text(surface, "Sérült mentés", (rect.x + 18, rect.y + 38), 18,
                       (216, 126, 108), bold=True)
                T.text(surface, meta.error[:90], (rect.x + 18, rect.y + 66), 11,
                       (180, 140, 122))
            else:
                T.text(surface, f"{meta.class_name} · {meta.level}. szint", (rect.x + 18, rect.y + 36),
                       20, T.PARCHMENT, bold=True)
                T.text(surface, f"HP {meta.hp}/{meta.max_hp}  ·  {meta.floor}. szint — "
                                f"{meta.zone_name}", (rect.x + 18, rect.y + 64), 12,
                       T.PARCHMENT_DIM)
                hunger_minutes = int(max(0.0, meta.hunger) // 60)
                hunger_secs = int(max(0.0, meta.hunger) % 60)
                hunger_state = ("Jóllakott" if meta.hunger < 300 else
                                "Éhes" if meta.hunger < 600 else "ÉHEZŐ")
                T.text(surface, f"Éhség: {hunger_state} {hunger_minutes}:{hunger_secs:02d}",
                       (rect.x + 330, rect.y + 64), 11,
                       (148, 196, 112) if meta.hunger < 300 else
                       ((226, 190, 96) if meta.hunger < 600 else (224, 84, 64)))
                items = [f"{item_name(key)} x{qty}"
                         for key, qty in sorted(meta.items.items()) if qty][:4]
                upgrades = upgrade_labels(meta.upgrades)
                summary = " · ".join(items)
                if upgrades:
                    summary += ("   |   " if summary else "") + " · ".join(upgrades)
                if summary:
                    T.text(surface, summary[:96], (rect.x + 18, rect.y + 82), 10,
                           (168, 156, 128), shadow=False)
                T.text(surface, meta.saved_at.replace("T", " "),
                       (rect.right - 112, rect.y + 66), 11, (128, 118, 98), align="right")
                portrait = pygame.Rect(rect.right - 94, rect.y + 9, 80, 82)
                T.panel(surface, portrait, (16, 14, 12), T.GOLD_DIM, 1, inner=False)
                surface.blit(portrait_or_badge(meta.hero_class, portrait.size,
                                               mode="contain"), portrait.topleft)
                pygame.draw.rect(surface, T.GOLD_DIM, portrait, 1)
                self._hit(rect, "load_path", str(meta.path))
            y += 118
        if self.message:
            T.text(surface, self.message[:110], (LOGICAL_W // 2, 500), 12,
                   (218, 126, 108), align="center")

        back = pygame.Rect(LOGICAL_W // 2 - 90, 628, 180, 44)
        self._button(surface, back, "Vissza", mouse_pos, action="back")
        self._hit(back, "back")

    # ------------------------------------------------------------------
    def _compact_row(self, surface, label, mouse_pos, value: str,
                     action, value_rect: pygame.Rect, label_rect: pygame.Rect,
                     active: bool = False) -> None:
        """One responsive settings row: label left, value button right."""
        size = 12
        while size > 9 and T.text_width(label, size) > label_rect.width:
            size -= 1
        T.text(surface, label, (label_rect.x, label_rect.y + 4), size,
               T.PARCHMENT)
        hover = value_rect.collidepoint(mouse_pos)
        key = (label, value_rect.x, value_rect.y)
        cur = self._hover_anim.get(key, 0.0)
        target = 1.0 if (hover or active) else 0.0
        cur += (target - cur) * min(1.0, self._frame_dt * 14.0)
        if abs(target - cur) < 0.01:
            cur = target
        self._hover_anim[key] = cur
        fill = _mix((24, 21, 17), (48, 40, 29), cur)
        if active:
            fill = (62, 50, 30)
        border = _mix(T.GOLD_DIM, T.GOLD_BRIGHT, cur)
        T.panel(surface, value_rect, fill, border, 1, inner=False)
        T.text(surface, value, (value_rect.centerx, value_rect.y + 4), 11,
               T.GOLD_BRIGHT if active or cur > 0.5 else T.PARCHMENT, align="center")
        if action is not None:
            self._hit(value_rect, action)

    def _draw_settings(self, surface, game, mouse_pos) -> None:
        self._page_backdrop(surface)
        T.text(surface, "BEÁLLÍTÁSOK", (LOGICAL_W // 2, 18), 30, T.GOLD_BRIGHT,
               bold=True, align="center")
        panel = pygame.Rect(110, 58, 1060, 600)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "Változtatás azonnal érvényes · gombra kattintva nyomd le az újat",
               (panel.centerx, panel.y + 8), 11, T.PARCHMENT_DIM, align="center")

        audio = getattr(game, "audio", None)
        volume = int(round(getattr(audio, "volume", 0.55) * 100))
        muted = bool(getattr(audio, "muted", False))
        sfx_volume = int(round(getattr(audio, "sfx_volume", 0.80) * 100))
        sfx_muted = bool(getattr(audio, "sfx_muted", False))
        camera = game.renderer.camera

        # Fixed top-left: audio and mute with immediate visual readout.
        left_box = pygame.Rect(panel.x + 20, panel.y + 32, 500, 144)
        T.panel(surface, left_box, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "HANG ÉS NÉMÍTÁS", (left_box.x + 12, left_box.y + 7),
               12, T.GOLD, bold=True)
        for row_index, (prefix, vol, is_muted, down, up, toggle) in enumerate((
                ("Zene", volume, muted, "volume_down", "volume_up", "toggle_mute"),
                ("Effektek", sfx_volume, sfx_muted, "sfx_down", "sfx_up",
                 "toggle_sfx_mute"))):
            row_y = left_box.y + 32 + row_index * 34
            T.text(surface, prefix, (left_box.x + 12, row_y + 4), 12, T.PARCHMENT)
            minus = pygame.Rect(left_box.x + 98, row_y, 30, 24)
            self._button(surface, minus, "−", mouse_pos, action=down)
            self._hit(minus, down)
            readout = pygame.Rect(minus.right + 5, row_y, 68, 24)
            T.panel(surface, readout, (20, 18, 15), T.GOLD_DIM, 1, inner=False)
            T.text(surface, "Némítva" if is_muted else f"{vol}%",
                   (readout.centerx, readout.y + 4), 11,
                   (214, 126, 108) if is_muted else T.PARCHMENT,
                   align="center")
            plus = pygame.Rect(readout.right + 5, row_y, 30, 24)
            self._button(surface, plus, "+", mouse_pos, action=up)
            self._hit(plus, up)
            mute_btn = pygame.Rect(plus.right + 10, row_y, 154, 24)
            self._button(surface, mute_btn,
                         "Vissza a hangra" if is_muted else "Némítás", mouse_pos,
                         action=toggle)
            self._hit(mute_btn, toggle)
            bar_rect = pygame.Rect(left_box.x + 12, row_y + 27,
                                   left_box.width - 24, 3)
            T.hp_bar(surface, bar_rect, vol / 100.0,
                     (168, 70, 62) if is_muted else T.GOLD_DIM,
                     back=(28, 24, 20))
        T.text(surface, "A zene végtelen loop; az effektek külön csatornapoolon.",
               (left_box.x + 12, left_box.bottom - 18), 10,
               (132, 122, 102), shadow=False)

        # Fixed top-right: camera and mouse controls.
        right_box = pygame.Rect(panel.x + 540, panel.y + 32, 500, 144)
        T.panel(surface, right_box, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "KAMERA ÉS EGÉR", (right_box.x + 12, right_box.y + 7),
               12, T.GOLD, bold=True)
        row1 = right_box.y + 32
        T.text(surface, "Kameramód", (right_box.x + 12, row1 + 4), 12, T.PARCHMENT)
        mode_rect = pygame.Rect(right_box.x + 100, row1, 150, 24)
        self._button(surface, mode_rect,
                     "Követő" if getattr(game, "camera_mode", "follow") == "follow"
                     else "Szabad / drag", mouse_pos, action="camera_toggle")
        self._hit(mode_rect, "camera_toggle")
        T.text(surface, "Dőlés", (right_box.x + 270, row1 + 4), 12, T.PARCHMENT)
        p_minus = pygame.Rect(right_box.x + 322, row1, 28, 24)
        self._button(surface, p_minus, "−", mouse_pos, action="pitch_down")
        self._hit(p_minus, "pitch_down")
        T.text(surface, f"{camera.pitch_deg:.0f}°",
               (right_box.x + 386, row1 + 4), 12, T.GOLD, align="center")
        p_plus = pygame.Rect(right_box.x + 424, row1, 28, 24)
        self._button(surface, p_plus, "+", mouse_pos, action="pitch_up")
        self._hit(p_plus, "pitch_up")

        row2 = right_box.y + 66
        T.text(surface, "Mozgás egérrel", (right_box.x + 12, row2 + 4), 12, T.PARCHMENT)
        mouse_rect = pygame.Rect(right_box.x + 112, row2, 140, 24)
        options = ("Bal", "Jobb", "Mindkettő")
        self._button(surface, mouse_rect, options[max(0, min(2, game.mouse_move))],
                     mouse_pos, action="cycle_mouse")
        self._hit(mouse_rect, "cycle_mouse")
        T.text(surface, "Érzékenység", (right_box.x + 270, row2 + 4), 12, T.PARCHMENT)
        s_minus = pygame.Rect(right_box.x + 352, row2, 28, 24)
        self._button(surface, s_minus, "−", mouse_pos, action="sens_down")
        self._hit(s_minus, "sens_down")
        T.text(surface, f"{getattr(game, 'mouse_sensitivity', 1.0):.1f}×",
               (right_box.x + 404, row2 + 4), 11, T.GOLD, align="center")
        s_plus = pygame.Rect(right_box.x + 438, row2, 28, 24)
        self._button(surface, s_plus, "+", mouse_pos, action="sens_up")
        self._hit(s_plus, "sens_up")
        T.text(surface, "Jobb/középső húzás: forgatás · Shift + húzás: eltolás",
               (right_box.x + 12, right_box.y + 102), 10,
               (132, 122, 102), shadow=False)
        T.text(surface, "F11 vagy Alt+Enter: teljes képernyő (oldalsáv nélkül).",
               (right_box.x + 12, right_box.y + 118), 10,
               (132, 122, 102), shadow=False)

        # Weather settings: automatic (date/hour) switch + precipitation slider.
        weather_box = pygame.Rect(panel.x + 20, panel.y + 184,
                                  panel.width - 40, 62)
        T.panel(surface, weather_box, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "IDŐJÁRÁS", (weather_box.x + 12, weather_box.y + 7),
               12, T.GOLD, bold=True)
        weather_auto = bool(getattr(game, "weather_auto", True))
        precip = max(0, min(100, int(getattr(game, "weather_precipitation", 70))))
        weather_toggle = pygame.Rect(weather_box.x + 112, weather_box.y + 5,
                                     300, 24)
        self._button(surface, weather_toggle,
                     "Időjárás: Automatikus (Dátum/Óra)" if weather_auto
                     else "Időjárás: Kikapcsolva", mouse_pos,
                     action="toggle_weather_auto")
        self._hit(weather_toggle, "toggle_weather_auto")
        weather_state = self.weather_state
        T.text(surface,
               (f"{weather_state.season_label} · {weather_state.period_label} · "
                f"{weather_state.effect_label}") if self.scene == "classic"
               else self.backdrop.label(),
               (weather_box.right - 12, weather_box.y + 10), 11,
               T.PARCHMENT_DIM, align="right")
        row_y = weather_box.y + 38
        T.text(surface, "Csapadék-intenzitás",
               (weather_box.x + 12, row_y - 3), 12, T.PARCHMENT)
        w_minus = pygame.Rect(weather_box.x + 168, row_y - 8, 26, 22)
        self._button(surface, w_minus, "−", mouse_pos,
                     action="weather_intensity_down")
        self._hit(w_minus, "weather_intensity_down")
        track = pygame.Rect(w_minus.right + 10, row_y - 1, 360, 10)
        self._weather_track = track
        pygame.draw.rect(surface, (16, 14, 12), track.inflate(2, 2))
        fill_w = int(track.width * precip / 100.0)
        if fill_w > 0:
            pygame.draw.rect(surface, T.GOLD_DIM,
                             (track.x, track.y, fill_w, track.height))
        pygame.draw.rect(surface, T.GOLD_DIM, track.inflate(2, 2), 1)
        knob_x = track.x + int(track.width * precip / 100.0)
        pygame.draw.rect(surface, T.GOLD_BRIGHT,
                         (knob_x - 4, track.y - 4, 8, track.height + 8),
                         border_radius=2)
        self._hit(track.inflate(0, 16), "weather_slider")
        w_plus = pygame.Rect(track.right + 10, row_y - 8, 26, 22)
        self._button(surface, w_plus, "+", mouse_pos,
                     action="weather_intensity_up")
        self._hit(w_plus, "weather_intensity_up")
        T.text(surface, f"{precip}%", (w_plus.right + 10, row_y - 3), 12,
               T.GOLD_BRIGHT if precip > 0 else T.PARCHMENT_DIM, bold=True)
        if not weather_auto:
            T.text(surface, "0 aktív részecske · napszak-ciklus alap",
                   (weather_box.right - 12, row_y - 1), 10,
                   (132, 122, 102), align="right", shadow=False)

        # Feedback line above the keybind scroll container.
        fb_y = panel.y + 254
        if self.feedback and self.time <= self.feedback_until:
            T.text(surface, self.feedback[:104], (panel.centerx, fb_y), 11,
                   (150, 212, 140) if self.feedback_ok else (226, 130, 112),
                   align="center")
        elif self.capture is not None:
            T.text(surface, f"Új gomb: {ACTION_LABELS.get(self.capture, self.capture)}",
                   (panel.centerx, fb_y), 11, T.GOLD_BRIGHT, align="center")
        else:
            T.text(surface, "Billentyűkiosztás · kattints a szekcióra a nyitáshoz/záráshoz",
                   (panel.centerx, fb_y), 11, T.PARCHMENT_DIM, align="center")

        viewport = pygame.Rect(panel.x + 20, panel.y + 270,
                               panel.width - 60, 226)
        T.panel(surface, viewport, (20, 18, 15), T.GOLD_DIM, 1, inner=False)
        content_w = viewport.width - 16
        col_w = (content_w - 14) // 2
        total_h = 0
        for section_id, _title, actions in KEY_SECTIONS:
            total_h += 32
            if section_id not in self.collapsed:
                total_h += ((len(actions) + 1) // 2) * 26 + 8
        self.settings_scroll_max = max(0.0, float(total_h - viewport.height + 8))
        self.settings_scroll = max(0.0, min(self.settings_scroll_max,
                                            self.settings_scroll))
        old_clip = surface.get_clip()
        surface.set_clip(viewport)
        y = viewport.y + 4 - int(self.settings_scroll)
        for section_id, title, actions in KEY_SECTIONS:
            header = pygame.Rect(viewport.x + 2, y, content_w, 27)
            collapsed = section_id in self.collapsed
            h_hover = header.collidepoint(mouse_pos)
            if header.bottom >= viewport.y and header.y <= viewport.bottom:
                T.panel(surface, header, (42, 35, 27) if h_hover else (30, 26, 21),
                        T.GOLD_BRIGHT if h_hover else T.GOLD_DIM, 1, inner=False)
                arrow = "+" if collapsed else "−"
                T.text(surface, arrow, (header.x + 8, header.y + 4), 13,
                       T.GOLD_BRIGHT, bold=True, shadow=False)
                T.text(surface, f"{title}  ({len(actions)})",
                       (header.x + 26, header.y + 6), 12, T.GOLD, bold=True,
                       shadow=False)
                if viewport.contains(header):
                    self._hit(header, "toggle_section", section_id)
            y += 32
            if collapsed:
                continue
            for index, action in enumerate(actions):
                col = index % 2
                row = index // 2
                rect = pygame.Rect(viewport.x + 4 + col * (col_w + 14),
                                   y + row * 26, col_w, 23)
                if rect.bottom < viewport.y or rect.y > viewport.bottom:
                    continue
                key_rect = pygame.Rect(rect.right - 148, rect.y, 144, 22)
                label_rect = pygame.Rect(rect.x + 4, rect.y, rect.width - 160, 23)
                active = self.capture == action
                label = ACTION_LABELS.get(action, action)
                current = game.keybinds.key(action)
                value = "Nyomj gombot…" if active else key_name(current)
                self._compact_row(surface, label, mouse_pos, value,
                                  None, key_rect, label_rect, active=active)
                if viewport.contains(key_rect):
                    self._hit(key_rect, "bind", action)
            y += ((len(actions) + 1) // 2) * 26 + 8
        surface.set_clip(old_clip)
        track = pygame.Rect(viewport.right + 6, viewport.y, 12, viewport.height)
        T.draw_scrollbar(surface, track, int(self.settings_scroll),
                         int(total_h + 8), viewport.height)
        if self.settings_scroll_max > 0:
            T.text(surface, "Görgő / nyilak: lista",
                   (viewport.right, viewport.bottom + 6), 10,
                   (126, 116, 98), align="right", shadow=False)

        buttons = (
            ("back", "Vissza", False),
            ("reset_keys", "Alapértelmezés", False),
            ("save_settings", "Mentés", True),
        )
        width, gap = 190, 30
        total = len(buttons) * width + (len(buttons) - 1) * gap
        x = panel.centerx - total // 2
        y = panel.bottom - 52
        for action, label, primary in buttons:
            rect = pygame.Rect(x, y, width, 38)
            self._button(surface, rect, label, mouse_pos, primary=primary,
                         action=action)
            self._hit(rect, action)
            x += width + gap


class _SceneNoise:
    """Tiny deterministic hash noise for the skyline; no random state."""

    def __init__(self, seed: int) -> None:
        self._state = (int(seed) & 0x7FFFFFFF) or 1

    def next(self) -> float:
        state = (self._state * 1103515245 + 12345) & 0x7FFFFFFF
        self._state = state
        return (state % 10000) / 10000.0
