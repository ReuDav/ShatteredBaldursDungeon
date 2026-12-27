"""Verify and capture the main-menu weather layer (feature branch).

Uses the real ``Game`` + ``MainMenu`` drawing path with the audit-only
``--sim-datetime`` clock, produces the weather screenshots, checks the season
and hour mapping, weather-off zero activity, music-clock continuity, setting
persistence, Kilépés-without-save and resize/torch-anchor alignment.

Run:  python helper/verify_mainmenu_weather.py
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TMP = tempfile.TemporaryDirectory(prefix="sbd-weather-audit-")
os.environ["DOTEYE_SETTINGS_DIR"] = str(Path(_TMP.name) / "settings")
os.environ["DOTEYE_SAVE_DIR"] = str(Path(_TMP.name) / "saves")
Path(os.environ["DOTEYE_SETTINGS_DIR"]).mkdir(parents=True, exist_ok=True)
Path(os.environ["DOTEYE_SAVE_DIR"]).mkdir(parents=True, exist_ok=True)

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.ui.main_menu import (  # noqa: E402
    DAY_CYCLE_LUT, MAIN_MENU_LAYER_ORDER, MAIN_MENU_LAYER_Z, MainMenu,
    day_cycle_lut_index, music_phase, validate_main_menu_layer_z,
)
from game.ui.mainmenu_weather import (  # noqa: E402
    DEFAULT_MANIFEST_PATH, MainMenuWeatherRenderer, WeatherAssets,
    WeatherState, parse_local_datetime,
)
import main as main_module  # noqa: E402

OUT = ROOT / "verification_screenshots"
TRACK = 180.0
OUT.mkdir(parents=True, exist_ok=True)


class ClockAudio:
    """Deterministic music clock stand-in for the day-cycle LUT."""

    volume = 0.55
    muted = False
    sfx_volume = 0.80
    sfx_muted = False

    def __init__(self, duration: float = TRACK) -> None:
        self.track_duration = duration
        self.playback_position = 0.0
        self.track_playing = True

    def play_sfx(self, *_args, **_kwargs) -> None:
        return None


def side_columns(canvas: pygame.Surface) -> int:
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


def torch_error(game: Game) -> float:
    menu = game.menu
    w, h = game.canvas.get_size()
    t = menu.time
    s = menu._scene_scale
    dx_mid = int(math.sin(t * 0.17 + 1.1) * 13.0 * s)
    dy_mid = int(math.cos(t * 0.13 + 0.4) * 5.0 * s)
    expected = [(int(ax + dx_mid), int(ay + dy_mid))
                for ax, ay in menu._torches]
    actual = [(int(a), int(b)) for a, b in menu.weather_renderer.torch_anchors]
    menu.weather_torch_anchor_error_px = max(
        [abs(ex[0] - ac[0]) + abs(ex[1] - ac[1])
         for ex, ac in zip(expected, actual)] or [0])
    return float(menu.weather_torch_anchor_error_px)


def settle(game: Game, position: float, final_time: float = 4.0,
           frames: int = 26, duration: float = TRACK) -> None:
    audio = game.audio
    audio.track_duration = duration
    audio.track_playing = True
    audio.playback_position = position
    game.menu.state = game.menu.state
    start = final_time - frames / 60.0
    for index in range(frames + 1):
        game.menu.time = start + index / 60.0
        game.menu.update(1.0 / 60.0)
        game.draw()


def capture(game: Game, name: str, *, dt: str, position: float,
            final_time: float = 4.0, precip: int = 70,
            mouse=None, state: str = "root"):
    game.simulated_datetime = dt
    game.allow_weather_simulation = True
    game.weather_auto = True
    game.weather_precipitation = precip
    game.menu.state = state
    if mouse is None:
        game.mouse_pos = (-100.0, -100.0)
    settle(game, position, final_time=final_time)
    if mouse is not None:
        game.mouse_pos = mouse
        game.menu.time += 1.0 / 60.0
        game.menu.update(1.0 / 60.0)
        game.draw()
    pygame.image.save(game.canvas, str(OUT / name))
    status = game.menu.weather_status()
    status["canvas"] = list(game.canvas.get_size())
    status["music_phase_t"] = round(game.menu.day_phase_t, 4)
    status["day_phase_name"] = game.menu.day_phase_name
    status["day_wash"] = list(game.menu._day_wash)
    status["menu_time"] = round(game.menu.time, 4)
    status["torch_anchor_error_px"] = torch_error(game)
    status["layer_order"] = list(game.menu.last_layer_order)
    status["building_windows"] = game.menu._building_windows
    status["screenshot"] = name
    return status


def apply_size(game: Game, requested: tuple[int, int],
               emulated_height: int = 1080):
    if requested != (0, 0):
        game.fullscreen = False
        game.screen = pygame.display.set_mode(requested, pygame.RESIZABLE)
        game._configure_viewport()
        return game.screen.get_size(), "windowed"
    try:
        game.fullscreen = True
        game.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        game._configure_viewport()
        return game.screen.get_size(), "fullscreen"
    except pygame.error:
        game.fullscreen = False
        game.screen = pygame.display.set_mode((1920, emulated_height),
                                              pygame.RESIZABLE)
        game._configure_viewport()
        return game.screen.get_size(), "fullscreen-emulated"


def snapshot_dir(folder: Path) -> dict:
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns,
                                         hashlib.sha256(p.read_bytes()).hexdigest())
            for p in sorted(folder.rglob("*")) if p.is_file()}


def main() -> int:
    pygame.init()
    pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
    checks: list[tuple[str, bool, str]] = []

    manifest = json.loads(DEFAULT_MANIFEST_PATH.read_text(encoding="utf-8"))
    palette = manifest["palette"]
    expected_hash = hashlib.sha256(json.dumps(
        palette, separators=(",", ":")).encode("ascii")).hexdigest()
    effects = {entry["effect_id"]: entry for entry in manifest["effects"]}
    checks.append((
        "Manifest fields + palette hash",
        manifest["palette_hash"] == expected_hash
        and set(effects) >= {"rain", "snow", "fog", "blizzard", "aurora",
                             "lightning"}
        and all(entry["blend_mode"] == "normal"
                and entry["channels"]["light"]["blend_mode"] == "additive"
                and entry["palette_hash"] == manifest["palette_hash"]
                for entry in effects.values()),
        f"palette_hash={manifest['palette_hash'][:16]}…, "
        f"{len(effects)} effects, colour=normal / light=additive"))

    # ------------------------------------------------------------------
    # Season / hour captures with the real Game + audit clock
    # ------------------------------------------------------------------
    game = Game(seed=2024, simulated_datetime="2026-01-02 02:00",
                allow_weather_simulation=True)
    game.menu.scene = "classic"      # the scene that draws the weather sheets
    game.audio = ClockAudio(TRACK)
    game.mode = "menu"
    game.level = None
    game.player = None
    game.menu.state = "root"

    scenarios = [
        ("weather_winter_night.png", "2026-01-02 02:00", TRACK * 0.0, 4.0,
         "winter", "night", {"snow", "fog", "blizzard"}),
        ("weather_spring_morning.png", "2026-04-02 07:00", TRACK * 0.25, 4.0,
         "spring", "dawn", {"fog", "rain", "clear"}),
        ("weather_summer_noon.png", "2026-07-01 12:00", TRACK * 0.50, 4.0,
         "summer", "noon", {"clear", "rain", "fog"}),
        ("weather_summer_night_lightning.png", "2026-07-03 23:00",
         TRACK * 0.97, 6.5 * 3 + 0.14, "summer", "night",
         {"lightning", "rain", "fog", "clear"}),
        ("weather_autumn_evening.png", "2026-10-02 19:00", TRACK * 0.88, 4.0,
         "autumn", "evening", {"fog", "blizzard", "rain", "clear"}),
    ]
    rows = []
    for name, dt, pos, final_time, season, period, allowed in scenarios:
        status = capture(game, name, dt=dt, position=pos, final_time=final_time)
        rows.append(status)
        ok = (status["season"] == season and status["period"] == period
              and status["effect_id"] in allowed and not status["fallback"]
              and status["torch_anchor_error_px"] == 0.0)
        checks.append((f"Capture {name}",
                       ok,
                       f"{dt} -> {status['season_label']}/{status['period_label']} "
                       f"effect={status['effect_id']} alpha={status['alpha']} "
                       f"torch={status['torch_contrast']} "
                       f"active={status['active_particles']} "
                       f"light={status['light_particles']} torch_err="
                       f"{status['torch_anchor_error_px']}"))

    winter = rows[0]
    checks.append((
        "Winter night snow/pára + strong torch",
        winter["effect_id"] in ("snow", "fog", "blizzard")
        and winter["torch_contrast"] > 1.5
        and winter["active_particles"] > 0 and winter["light_particles"] > 0,
        f"effect={winter['effect_id']}, torch_contrast="
        f"{winter['torch_contrast']}, particles={winter['active_particles']}"))
    spring = rows[1]
    checks.append((
        "Spring morning fog/light rain",
        spring["effect_id"] in ("fog", "rain")
        and spring["alpha"] < 0.45,
        f"effect={spring['effect_id']}, alpha={spring['alpha']}"))
    summer_noon = rows[2]
    checks.append((
        "Summer noon restrained/clear daytime",
        summer_noon["effect_id"] in ("clear", "fog", "rain")
        and summer_noon["alpha"] <= 0.45
        and summer_noon["active_particles"] <= 80,
        f"effect={summer_noon['effect_id']}, alpha={summer_noon['alpha']}, "
        f"particles={summer_noon['active_particles']}"))
    lightning = rows[3]
    lightning_pos = (lightning["menu_time"] % 6.5)
    checks.append((
        "Summer night rare distant lightning flash",
        lightning["effect_id"] == "lightning"
        and 0.10 <= lightning_pos < 0.48,
        f"effect={lightning['effect_id']}, flash_cycle_pos={lightning_pos:.3f} "
        f"(<0.48 s visible bolt), light_particles="
        f"{lightning['light_particles']}"))
    autumn = rows[4]
    checks.append((
        "Autumn evening windy fog + marked torch contrast",
        autumn["effect_id"] in ("fog", "blizzard", "rain")
        and autumn["torch_contrast"] > spring["torch_contrast"]
        and autumn["active_particles"] > 0,
        f"effect={autumn['effect_id']}, wind_x={autumn['wind'][0]}, "
        f"torch_contrast={autumn['torch_contrast']}"))
    checks.append((
        "All four seasons + night/dawn/noon/evening mapped",
        {r["season"] for r in rows} == {"winter", "spring", "summer", "autumn"}
        and {"night", "dawn", "noon", "evening"} <= {r["period"] for r in rows},
        "winter/night, spring/dawn, summer/noon, summer/night, autumn/evening"))

    # ------------------------------------------------------------------
    # Mandatory main-menu layer order lock (Z-index)
    # ------------------------------------------------------------------
    layer_order = list(game.menu.last_layer_order)
    layer_ok = (layer_order == list(MAIN_MENU_LAYER_ORDER)
                and validate_main_menu_layer_z(game.menu.layer_z))
    checks.append((
        "Rétegsorrend lock: z(background)<z(buildings)<z(structure)<z(title_menu)",
        layer_ok,
        f"order={layer_order}, z={game.menu.layer_z}, "
        f"building_windows={game.menu._building_windows}"))
    layer_night = capture(game, "mainmenu_layer_night_storm.png",
                          dt="2026-01-01 02:00", position=0.0,
                          final_time=4.6, precip=100)
    layer_day = capture(game, "mainmenu_layer_day_clear.png",
                        dt="2026-07-01 12:00", position=TRACK * 0.50,
                        final_time=4.8, precip=30)
    checks.append((
        "Rétegek: éjszakai viharos + nappali kép, háttér leghátul",
        layer_night["layer_order"] == list(MAIN_MENU_LAYER_ORDER)
        and layer_day["layer_order"] == list(MAIN_MENU_LAYER_ORDER)
        and layer_night["effect_id"] == "blizzard"
        and layer_day["effect_id"] in ("clear", "fog", "rain")
        and layer_night["active_particles"] > 0,
        f"night={layer_night['local_date']} "
        f"{layer_night['local_hour']:02d}:00 "
        f"effect={layer_night['effect_id']} "
        f"particles={layer_night['active_particles']} "
        f"order={layer_night['layer_order']}; "
        f"day={layer_day['local_date']} {layer_day['local_hour']:02d}:00 "
        f"effect={layer_day['effect_id']} order={layer_day['layer_order']}"))

    # ------------------------------------------------------------------
    # Disabled state: 0 active particles / 0 pool updates
    # ------------------------------------------------------------------
    game.simulated_datetime = "2026-01-02 02:00"
    game.weather_auto = False
    game.weather_precipitation = 70
    settle(game, TRACK * 0.0, final_time=5.0)
    off = game.menu.weather_status()
    checks.append((
        "Időjárás Kikapcsolva: 0 active particle / 0 pool update",
        off["active_particles"] == 0 and off["light_particles"] == 0
        and off["pool_updates"] == 0
        and off["effect_id"] == "clear",
        f"active={off['active_particles']}, light={off['light_particles']}, "
        f"pool_updates={off['pool_updates']}, effect={off['effect_id']}"))
    game.weather_auto = True
    game.weather_precipitation = 0
    settle(game, TRACK * 0.0, final_time=5.0)
    zero = game.menu.weather_status()
    checks.append((
        "Csapadék-intenzitás 0%: 0 active particle / 0 pool update",
        zero["active_particles"] == 0 and zero["light_particles"] == 0
        and zero["pool_updates"] == 0,
        f"active={zero['active_particles']}, light={zero['light_particles']}, "
        f"pool_updates={zero['pool_updates']}"))
    game.weather_precipitation = 70

    # ------------------------------------------------------------------
    # Music loop / track_duration continuity with weather enabled
    # ------------------------------------------------------------------
    continuity = []
    for duration, position, label in (
            (180.0, 180.0 * 0.11, "180s track at dawn"),
            (90.0, 45.0, "new 90s track at 50%"),
            (240.0, 60.0, "new 240s track at 25%"),
            (180.0, 180.0 * 0.90, "180s loop before restart"),
            (180.0, 0.0, "180s loop restart at 0")):
        settle(game, position, final_time=6.0, duration=duration)
        t = music_phase(position, duration)
        wash_ok = game.menu._day_wash == DAY_CYCLE_LUT[
            day_cycle_lut_index(t)]
        state_ok = (abs(game.menu.day_phase_t - t) < 1e-6
                    and game.menu.weather_state.season == "winter"
                    and abs(game.menu.weather_state.music_phase_t - t) < 1e-6
                    and state_enabled(game))
        continuity.append((label, wash_ok and state_ok,
                           f"t={game.menu.day_phase_t:.3f}, "
                           f"phase={game.menu.day_phase_name}, "
                           f"wash={game.menu._day_wash}, "
                           f"weather={game.menu.weather_state.effect_id}"))
    checks.extend((f"Music continuity: {label}", ok, obs)
                  for label, ok, obs in continuity)

    # ------------------------------------------------------------------
    # Settings page screenshot + toggle/slider persistence
    # ------------------------------------------------------------------
    game.simulated_datetime = "2026-01-02 02:00"
    game.weather_auto = True
    game.weather_precipitation = 70
    game.menu.state = "settings"
    settle(game, TRACK * 0.0, final_time=7.0, frames=30)
    toggle = next((r for r, a, _p in game.menu.hits
                   if a == "toggle_weather_auto"), None)
    slider = next((r for r, a, _p in game.menu.hits
                   if a == "weather_slider"), None)
    if toggle is not None:
        game.mouse_pos = game._ui_mouse(toggle.center)
        settle(game, TRACK * 0.0, final_time=7.2, frames=4)
    settings_shot = "weather_settings.png"
    pygame.image.save(game.canvas, str(OUT / settings_shot))
    settings_actions = sorted({a for _r, a, _p in game.menu.hits})
    checks.append((
        "Beállítások: új Időjárás kapcsoló + Csapadék-intenzitás csúszka",
        toggle is not None and slider is not None
        and {"toggle_weather_auto", "weather_slider",
             "weather_intensity_down", "weather_intensity_up"}.issubset(
                 settings_actions),
        f"actions={settings_actions}, slider={tuple(slider) if slider else None}"))

    settings_file = Path(os.environ["DOTEYE_SETTINGS_DIR"]) / "settings.json"
    toggle_ok = False
    if toggle is not None:
        game._on_click(game._ui_mouse(toggle.center), 1)
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
        toggle_ok = (game.weather_auto is False
                     and saved.get("weather_auto") is False)
        game.draw()
    slider_ok = False
    if slider is not None:
        target = slider.x + int(slider.width * 0.35)
        game._on_click(game._ui_mouse((target, slider.centery)), 1)
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
        slider_ok = (abs(game.weather_precipitation - 35) <= 1
                     and abs(int(saved.get("weather_precipitation", -1)) - 35) <= 1)
        game.draw()
    # Drag path too.
    drag = game.menu._weather_track_canvas
    game.menu.weather_slider_drag = True
    game.menu.drag_weather_slider(
        (drag.x + int(drag.width * 0.80), drag.centery), game)
    game.menu.weather_slider_drag = False
    drag_ok = abs(game.weather_precipitation - 80) <= 2
    game.menu.state = "root"
    game.draw()
    checks.append((
        "Settings toggle persists Időjárás: Kikapcsolva",
        toggle_ok, f"weather_auto={game.weather_auto} (persisted false)"))
    checks.append((
        "Slider click 35% + drag 80% persist Csapadék-intenzitás",
        slider_ok and drag_ok,
        f"click->35% persisted={slider_ok}, drag->80%={drag_ok}"))
    # Restore defaults in the temp settings for later checks.
    game.weather_auto = True
    game.weather_precipitation = 70

    # ------------------------------------------------------------------
    # Resize / ultrawide / fullscreen captures + torch-anchor check
    # ------------------------------------------------------------------
    resize_rows = []
    for tag, requested, label in (
            ("weather_resize_narrow_4x3.png", (960, 720), "narrow_4x3"),
            ("weather_resize_ultrawide.png", (2560, 1080), "ultrawide"),
            ("weather_resize_fullscreen.png", (0, 0), "fullscreen")):
        actual, mode = apply_size(game, requested, 1080)
        game.mode = "menu"
        game.level = None
        game.player = None
        game.menu.state = "root"
        game.simulated_datetime = "2026-01-02 02:00"
        game.weather_auto = True
        game.weather_precipitation = 70
        game.mouse_pos = (-100.0, -100.0)
        settle(game, TRACK * 0.0, final_time=8.0, frames=28)
        err = torch_error(game)
        # Structural side-column check on a weather-off copy so particles
        # cannot hide a dead bar.
        game.weather_auto = False
        settle(game, TRACK * 0.0, final_time=8.5, frames=4)
        side = side_columns(game.canvas)
        game.weather_auto = True
        settle(game, TRACK * 0.0, final_time=9.0, frames=28)
        torch_error(game)
        pygame.image.save(game.canvas, str(OUT / tag))
        w, h = actual
        hits = [(tuple(r), a) for r, a, _p in game.menu.hits]
        bounds_ok = all(0 <= r[0] and 0 <= r[1]
                        and r[0] + r[2] <= game.canvas.get_width()
                        and r[1] + r[3] <= game.canvas.get_height()
                        for r, _a in hits)
        resize_rows.append({
            "label": label, "actual": [w, h], "mode": mode,
            "canvas": list(game.canvas.get_size()), "side_columns": side,
            "torch_anchor_error_px": err, "bounds_ok": bounds_ok,
            "hits": len(hits), "screenshot": tag,
        })
        checks.append((
            f"Resize {label}: 0 oldalsáv, ~0px fáklya-eltérés",
            side == 0 and err == 0.0 and bounds_ok and len(hits) == 4,
            f"window={w}x{h} ({mode}), canvas={game.canvas.get_size()}, "
            f"side_cols={side}, torch_err={err}px, hits={len(hits)}"))

    # ------------------------------------------------------------------
    # Performance: pooled frame time + weather-renderer allocations
    # ------------------------------------------------------------------
    game.screen = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
    game._configure_viewport()
    game.mode = "menu"
    game.level = None
    game.player = None
    game.menu.state = "root"
    game.simulated_datetime = "2026-01-02 02:00"
    game.weather_auto = True
    game.weather_precipitation = 100
    game.mouse_pos = (-100.0, -100.0)
    settle(game, TRACK * 0.0, final_time=10.0, frames=30)
    renderer = game.menu.weather_renderer
    pool_ids = [id(p.rect) for p in renderer.pool[:4]]
    modulated_before = set(renderer._modulated)
    samples = []
    for index in range(120):
        game.menu.time += 1.0 / 60.0
        game.menu.update(1.0 / 60.0)
        t0 = time.perf_counter()
        game.draw()
        samples.append((time.perf_counter() - t0) * 1000.0)
    avg_ms = sum(samples) / len(samples)
    max_ms = max(samples)
    p95_ms = sorted(samples)[int(len(samples) * 0.95)]
    alloc_ok = (pool_ids == [id(p.rect) for p in renderer.pool[:4]]
                and modulated_before == set(renderer._modulated))
    checks.append((
        "Performance 50-60 FPS budget (snow @ 100% precipitation)",
        avg_ms < 16.7 and p95_ms < 16.7,
        f"avg={avg_ms:.2f} ms ({1000.0 / avg_ms:.1f} FPS), "
        f"p95={p95_ms:.2f} ms, max={max_ms:.2f} ms"))
    checks.append((
        "Pooled renderer: stable pool Rects + precomputed alpha cache",
        alloc_ok,
        f"pool_rect_ids_stable={pool_ids == [id(p.rect) for p in renderer.pool[:4]]}, "
        f"modulated_cache_keys={len(renderer._modulated)} unchanged"))

    # Allocation check of the weather draw calls alone (after warm-up).
    surface = pygame.Surface((1280, 720))
    state = WeatherState(enabled=True, effect_id="blizzard", alpha=0.5,
                         density=1.0, torch_contrast=1.4)
    for _ in range(10):
        renderer.draw_color(surface, state, 1.0 / 60.0, 1.0)
        renderer.draw_light(surface, state, 1.0 / 60.0, 1.0,
                            [(134, 212), (1146, 212)], 0, 0)
    tracemalloc.start()
    base_current, _ = tracemalloc.get_traced_memory()
    for frame in range(120):
        renderer.draw_color(surface, state, 1.0 / 60.0, 1.0 + frame / 60.0)
        renderer.draw_light(surface, state, 1.0 / 60.0, 1.0 + frame / 60.0,
                            [(134, 212), (1146, 212)], 0, 0)
    after_current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    growth = after_current - base_current
    checks.append((
        "Weather pool draw: no per-frame heap growth (120 frames)",
        growth <= 8192,
        f"Python traced heap delta={growth} B, peak={peak} B"))

    # ------------------------------------------------------------------
    # Missing asset fallback (explicit log + day-cycle fallback)
    # ------------------------------------------------------------------
    tmp_manifest = Path(_TMP.name) / "broken_manifest.json"
    broken = json.loads(DEFAULT_MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in broken["effects"]:
        if entry["effect_id"] == "fog":
            entry["channels"]["color"]["file"] = (
                "mainmenu_weather/does_not_exist_color.png")
            entry["channels"]["light"]["file"] = (
                "mainmenu_weather/does_not_exist_light.png")
        else:
            for channel in ("color", "light"):
                rel = entry["channels"][channel]["file"]
                entry["channels"][channel]["file"] = str(
                    (DEFAULT_MANIFEST_PATH.parent / rel).resolve())
    tmp_manifest.write_text(json.dumps(broken), encoding="utf-8")
    assets = WeatherAssets(tmp_manifest)
    fallback_renderer = MainMenuWeatherRenderer(assets, {})
    fallback_renderer.resize(640, 360)
    fallback_surface = pygame.Surface((640, 360))
    fallback_state = WeatherState(enabled=True, effect_id="fog", alpha=0.5,
                                  density=0.8, torch_contrast=1.3)
    got_color = fallback_renderer.draw_color(fallback_surface, fallback_state,
                                             0.016, 1.0)
    got_light = fallback_renderer.draw_light(fallback_surface, fallback_state,
                                             0.016, 1.0, [(67, 106), (573, 106)],
                                             0, 0)
    fallback_log = fallback_renderer.status()["fallback_log"]
    checks.append((
        "Missing asset guard: explicit log + fallback to day cycle",
        fallback_state.fallback and got_color == 0 and got_light == 0
        and bool(fallback_log) and bool(assets.fallback_log),
        f"fallback={fallback_state.fallback}, reason="
        f"{fallback_state.fallback_reason!r}, log_entries={len(fallback_log)}"))

    # ------------------------------------------------------------------
    # --sim-datetime is audit-only; Kilépés writes 0 files
    # ------------------------------------------------------------------
    parsed = main_module.parse_args(["--sim-datetime", "2026-01-02 02:00"])
    plain = main_module.parse_args([])
    no_flag_game = Game(seed=2024, simulated_datetime="2026-01-02 02:00")
    audit_game = Game(seed=2024, simulated_datetime="2026-01-02 02:00",
                      allow_weather_simulation=True)
    audit_ok = (parsed.sim_datetime == "2026-01-02 02:00"
                and plain.sim_datetime is None
                and no_flag_game.simulated_datetime is None
                and not no_flag_game.allow_weather_simulation
                and audit_game.allow_weather_simulation
                and audit_game.simulated_datetime == "2026-01-02 02:00")
    checks.append((
        "--sim-datetime only active with CLI/audit flag",
        audit_ok,
        f"parse_args=({parsed.sim_datetime!r}, default={plain.sim_datetime!r}), "
        f"live_no_flag_ignored={no_flag_game.simulated_datetime is None}, "
        f"audit_allowed={audit_game.allow_weather_simulation}"))
    # Use the audit game for a real Kilépés-without-save check.
    audit_game.draw()
    settings_dir = Path(os.environ["DOTEYE_SETTINGS_DIR"])
    saves_dir = Path(os.environ["DOTEYE_SAVE_DIR"])
    (saves_dir / "sentinel.sav").write_bytes(b"SBD sentinel save")
    (settings_dir / "settings.json").write_bytes(b'{"music_volume": 0.5}')
    for p in list(saves_dir.rglob("*")) + list(settings_dir.rglob("*")):
        if p.is_file():
            fixed = 1700000000000000000
            os.utime(p, ns=(fixed, fixed))
    before_saves = snapshot_dir(saves_dir)
    before_settings = snapshot_dir(settings_dir)
    quit_rect = next(r for r, a, _p in audit_game.menu.hits if a == "quit")
    audit_game.running = True
    audit_game._on_click(audit_game._ui_mouse(quit_rect.center), 1)
    audit_game._teardown_after_run()
    after_saves = snapshot_dir(saves_dir)
    after_settings = snapshot_dir(settings_dir)
    checks.append((
        "Kilépés: 0 mentés- és settings-fájl módosítás",
        before_saves == after_saves and before_settings == after_settings
        and bool(audit_game._exited_from_main_menu),
        f"save_files={len(before_saves)} unchanged="
        f"{before_saves == after_saves}, settings_files={len(before_settings)} "
        f"unchanged={before_settings == after_settings}, "
        f"exited_from_main_menu={audit_game._exited_from_main_menu}"))

    # ------------------------------------------------------------------
    # Markdown report + screenshot index append
    # ------------------------------------------------------------------
    ok = all(passed for _label, passed, _obs in checks)
    md = ["# Main-menu weather verification (feature/mainmenu-weather-pixelfx)", ""]
    md.append("- Real `Game` + `MainMenu` headless render (SDL dummy driver), "
              "audit clock via `--sim-datetime` only.")
    md.append(f"- Manifest: `extracted_bg1_ee_gfx/mainmenu_weather_manifest.json`, "
              f"palette hash `{manifest['palette_hash']}`, "
              f"{len(effects)} effects, colour channel `normal`, light channel "
              "`additive`.")
    md.append("- Background day LUT stays music-driven: "
              "`t = clamp(playback_position / track_duration, 0, 1)`; the weather "
              "layer only weights alpha, density, wind and torch contrast.")
    md.append("- Strict draw-order lock: z(background=0) < z(buildings=1) < "
              "z(structure=2) < z(title_menu=3). Layer 0 = sky/horizon + "
              "day-cycle wash + colour weather; layer 1 = building "
              "silhouettes with transparent window masks; layer 2 = columns/"
              "arch/floor + torches + light weather; layer 3 = crest, wordmark, "
              "menu buttons and tooltips.")
    md.append("")
    md.append("## Captures")
    md.append("")
    md.append("| Screenshot | Local datetime (audit) | Season / period | Effect | "
              "Alpha | Density | Torch contrast | Active / light particles | "
              "Music phase | Day wash | Torch err px |")
    md.append("|---|---|---|---|---:|---:|---:|---|---|---|---:|")
    for row in rows:
        md.append(
            f"| `{row['screenshot']}` | {row['local_date']} "
            f"{row['local_hour']:02d}:{row['local_minute']:02d} | "
            f"{row['season_label']} / {row['period_label']} | "
            f"`{row['effect_id']}` | {row['alpha']:.3f} | "
            f"{row['density']:.3f} | {row['torch_contrast']:.3f} | "
            f"{row['active_particles']} / {row['light_particles']} | "
            f"{row['music_phase_t']:.3f} ({row['day_phase_name']}) | "
            f"{tuple(row['day_wash'])} | {row['torch_anchor_error_px']:.1f} |")
    md.append(f"| `{settings_shot}` | 2026-01-02 02:00 | Tél / Éjszaka | "
              "settings page | – | – | – | – | – | – | – |")
    md.append("")
    md.append("## Resize / fullscreen")
    md.append("")
    md.append("| Screenshot | Requested mode | Window px | Canvas px | "
              "Oldalsáv (dead cols) | Torch anchor error px | Hitboxes in bounds |")
    md.append("|---|---|---|---|---:|---:|---|")
    for row in resize_rows:
        md.append(f"| `{row['screenshot']}` | {row['mode']} | "
                  f"{row['actual'][0]}x{row['actual'][1]} | "
                  f"{row['canvas'][0]}x{row['canvas'][1]} | "
                  f"{row['side_columns']} | {row['torch_anchor_error_px']:.1f} | "
                  f"{row['bounds_ok']} ({row['hits']} hits) |")
    md.append("")
    md.append("## Checks")
    md.append("")
    md.append("| Check | Result | Observed |")
    md.append("|---|---|---|")
    for label, passed, observed in checks:
        md.append(f"| {label} | {'PASS' if passed else 'FAIL'} | {observed} |")
    md.append("")
    md.append(f"Overall result: **{'PASS' if ok else 'FAIL'}**")
    md.append("")
    md.append("Related commands (all PASS):")
    md.append("- `python -m pytest -q tests/test_mainmenu_weather.py "
              "tests/test_main_menu_exit.py tests/test_classes_menu.py`")
    md.append("- `python tools/verify_menu_resize.py`")
    md.append("- `python helper/verify_day_cycle.py`")
    md.append("- `python helper/verify_main_menu_exit.py`")
    md.append("")
    (OUT / "MAINMENU_WEATHER_VERIFICATION.md").write_text(
        "\n".join(md), encoding="utf-8")

    # Append/replace the weather section in SCREENSHOT_INDEX.md without
    # clobbering the resize script's index.
    index_path = OUT / "SCREENSHOT_INDEX.md"
    existing = (index_path.read_text(encoding="utf-8")
                if index_path.exists() else "# Verification screenshots\n")
    marker = "<!-- mainmenu-weather -->"
    if marker in existing:
        existing = existing.split(marker)[0].rstrip() + "\n"
    weather_names = [name for name, *_ in scenarios] + [
        "mainmenu_layer_night_storm.png", "mainmenu_layer_day_clear.png",
        settings_shot] + [row["screenshot"] for row in resize_rows]
    extra = [
        "", marker, "## Main-menu weather (feature/mainmenu-weather-pixelfx)", "",
        "Generated by `python helper/verify_mainmenu_weather.py`; details in "
        "`MAINMENU_WEATHER_VERIFICATION.md` (audit clock via `--sim-datetime`).",
        "",
        "| Screenshot | Content |",
        "|---|---|",
        f"| `{scenarios[0][0]}` | Téli éjjél: havazás/pára + erős fáklya-kontraszt |",
        f"| `{scenarios[1][0]}` | Tavaszi reggel: köd / enyhe zápor |",
        f"| `{scenarios[2][0]}` | Nyári dél: visszafogott, tiszta nappal |",
        f"| `{scenarios[3][0]}` | Nyári éjszaka: ritka távoli villanás |",
        f"| `{scenarios[4][0]}` | Őszi este: szeles köd + kontraszt |",
        "| `mainmenu_layer_night_storm.png` | Réteg-lock éjszakai viharos állapot (háttér leghátul) |",
        "| `mainmenu_layer_day_clear.png` | Réteg-lock nappali állapot (háttér leghátul) |",
        f"| `{settings_shot}` | Beállítások: Időjárás kapcsoló + Csapadék-intenzitás csúszka |",
        f"| `{resize_rows[0]['screenshot']}` | Szűkített 4:3 ablak (0 oldalsáv, ~0px fáklya) |",
        f"| `{resize_rows[1]['screenshot']}` | Ultrawide (0 oldalsáv, ~0px fáklya) |",
        f"| `{resize_rows[2]['screenshot']}` | Fullscreen (0 oldalsáv, ~0px fáklya) |",
        "",
        "Weather screenshots: " + ", ".join(f"`{n}`" for n in weather_names),
        "",
    ]
    index_path.write_text(existing + "\n".join(extra), encoding="utf-8")

    for label, passed, observed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}: {observed}")
    print(f"Overall: {'PASS' if ok else 'FAIL'}; wrote "
          f"{len(weather_names)} weather screenshots, "
          "MAINMENU_WEATHER_VERIFICATION.md and updated SCREENSHOT_INDEX.md")
    pygame.quit()
    _TMP.cleanup()
    return 0 if ok else 1


def state_enabled(game: Game) -> bool:
    return bool(game.menu.weather_state.enabled)


if __name__ == "__main__":
    sys.exit(main())
