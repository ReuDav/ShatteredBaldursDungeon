"""Tests for the BG1-palette main-menu weather layer (feature branch)."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

import main as main_module  # noqa: E402
from game.config import TILE  # noqa: E402
from game.game import Game  # noqa: E402
from game.ui.main_menu import (  # noqa: E402
    DAY_CYCLE_LUT, DAY_PHASE_TABLE, MAIN_MENU_LAYER_ORDER, MAIN_MENU_LAYER_Z,
    MainMenu, day_cycle_lut_index, music_phase,
    validate_main_menu_layer_z,
)
import game.ui.mainmenu_weather as weather_module  # noqa: E402
from game.ui.mainmenu_weather import (  # noqa: E402
    DEFAULT_MANIFEST_PATH, MainMenuWeatherRenderer, MainMenuWeatherService,
    WeatherAssets, WeatherState,
)
import helper.build_exe as build_exe  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "extracted_bg1_ee_gfx" / "mainmenu_weather_manifest.json"


class FakeAudio:
    volume = 0.55
    muted = False
    sfx_volume = 0.80
    sfx_muted = False

    def __init__(self, duration=180.0):
        self.track_duration = duration
        self.playback_position = 0.0
        self.track_playing = True


class FakeGame:
    def __init__(self, audio, weather_auto=True, precipitation=70,
                 simulated_datetime=None, allow_simulation=False):
        self.audio = audio
        self.weather_auto = weather_auto
        self.weather_precipitation = precipitation
        self.simulated_datetime = simulated_datetime
        self.allow_weather_simulation = allow_simulation


class TestWeatherAssets(unittest.TestCase):
    def setUp(self):
        pygame.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((640, 480))

    def test_manifest_fields_and_palette_locked_sheets(self):
        self.assertTrue(MANIFEST.exists())
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        palette = {tuple(color) for color in manifest["palette"]}
        expected_hash = hashlib.sha256(json.dumps(
            manifest["palette"], separators=(",", ":")).encode("ascii")).hexdigest()
        self.assertEqual(manifest["palette_hash"], expected_hash)
        effects = {entry["effect_id"]: entry
                   for entry in manifest["effects"]}
        for effect_id in ("rain", "snow", "fog", "blizzard", "aurora",
                          "lightning"):
            self.assertIn(effect_id, effects)
            entry = effects[effect_id]
            for key in ("effect_id", "frame_count", "grid", "palette_hash",
                        "blend_mode", "seed", "channels"):
                self.assertIn(key, entry)
            self.assertEqual(entry["palette_hash"], manifest["palette_hash"])
            self.assertEqual(entry["blend_mode"], "normal")
            self.assertEqual(entry["channels"]["light"]["blend_mode"],
                             "additive")
            cols, rows = entry["grid"]
            self.assertGreaterEqual(cols * rows, entry["frame_count"])
            for channel in ("color", "light"):
                path = (ROOT / "extracted_bg1_ee_gfx"
                        / entry["channels"][channel]["file"])
                self.assertTrue(path.exists(), path)
                sheet = pygame.image.load(str(path))
                cw, ch = entry["cell"]
                self.assertEqual(sheet.get_size(), (cols * cw, rows * ch))
                # Palette lock: every visible pixel is in the muted BG1 set.
                for y in range(0, sheet.get_height(), 2):
                    for x in range(0, sheet.get_width(), 2):
                        r, g, b, a = sheet.get_at((x, y))
                        if a:
                            self.assertIn((r, g, b), palette)

    def test_frozen_resource_lookup_and_build_bundling(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen_root = Path(tmp)
            (frozen_root / "game" / "data").mkdir(parents=True)
            shutil.copyfile(
                ROOT / "game" / "data" / "mainmenu_weather.json",
                frozen_root / "game" / "data" / "mainmenu_weather.json")
            gfx = frozen_root / "extracted_bg1_ee_gfx"
            gfx.mkdir()
            shutil.copyfile(
                MANIFEST, gfx / "mainmenu_weather_manifest.json")
            shutil.copytree(ROOT / "extracted_bg1_ee_gfx" / "mainmenu_weather",
                            gfx / "mainmenu_weather")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "_MEIPASS", str(frozen_root),
                                 create=True):
                self.assertEqual(weather_module.resource_root(), frozen_root)
                self.assertEqual(
                    weather_module.resolve_resource(
                        "game", "data", "mainmenu_weather.json"),
                    frozen_root / "game" / "data" / "mainmenu_weather.json")
                self.assertEqual(
                    weather_module.resolve_resource(
                        "extracted_bg1_ee_gfx",
                        "mainmenu_weather_manifest.json"),
                    gfx / "mainmenu_weather_manifest.json")
                service = MainMenuWeatherService()
                self.assertEqual(service.config_path,
                                 frozen_root / "game" / "data" /
                                 "mainmenu_weather.json")
                assets = WeatherAssets()
                self.assertEqual(assets.manifest_path,
                                 gfx / "mainmenu_weather_manifest.json")
                self.assertEqual(
                    sorted(assets.frames_color),
                    ["aurora", "blizzard", "fog", "lightning", "rain",
                     "snow"])
                self.assertFalse(assets.fallback_log)
        # Build arguments carry the config, manifest and sheet folder.
        args = build_exe.weather_data_args(ROOT)
        sep = os.pathsep
        self.assertIn(
            f"{ROOT / 'game' / 'data' / 'mainmenu_weather.json'}{sep}game/data",
            args)
        self.assertIn(
            f"{MANIFEST}{sep}extracted_bg1_ee_gfx", args)
        self.assertIn(
            f"{ROOT / 'extracted_bg1_ee_gfx' / 'mainmenu_weather'}"
            f"{sep}extracted_bg1_ee_gfx/mainmenu_weather", args)

    def test_missing_effect_asset_logs_and_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
            # Copy the manifest and only the rain colour sheet; break snow.
            for entry in manifest["effects"]:
                if entry["effect_id"] == "snow":
                    entry["channels"]["color"]["file"] = (
                        "mainmenu_weather/missing_snow_color.png")
                    entry["channels"]["light"]["file"] = (
                        "mainmenu_weather/missing_snow_light.png")
            broken_manifest = root / "mainmenu_weather_manifest.json"
            broken_manifest.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertLogs("sbd.weather", level="WARNING") as logs:
                assets = WeatherAssets(broken_manifest)
                renderer = MainMenuWeatherRenderer(assets, {})
                renderer.resize(320, 180)
                state = WeatherState(enabled=True, effect_id="snow",
                                     alpha=0.5, density=0.8,
                                     torch_contrast=1.2)
                surface = pygame.Surface((320, 180), pygame.SRCALPHA)
                self.assertEqual(renderer.draw_color(surface, state, 0.016, 1.0), 0)
                self.assertEqual(renderer.draw_light(
                    surface, state, 0.016, 1.0, [(30, 30), (280, 30)], 0, 0), 0)
            self.assertTrue(state.fallback)
            self.assertIn("snow", state.fallback_reason)
            self.assertTrue(any("effect 'snow' has no renderable" in line
                                for line in logs.output))
            self.assertTrue(renderer.status()["fallback_log"])
        # Unreadable manifest also logs and yields no renderable effect.
        with self.assertLogs("sbd.weather", level="WARNING"):
            assets = WeatherAssets(Path("/nonexistent/weather_manifest.json"))
        self.assertFalse(assets.has_effect("rain"))
        self.assertTrue(assets.fallback_log)

    def test_colour_channel_keeps_transparent_background_and_light_is_additive(self):
        assets = WeatherAssets()
        renderer = MainMenuWeatherRenderer(assets, MainMenuWeatherService().config)
        renderer.resize(256, 144)
        state = WeatherState(enabled=True, effect_id="snow", alpha=0.6,
                             density=0.8, torch_contrast=1.2)
        color_only = pygame.Surface((256, 144))
        color_only.fill((40, 50, 60))
        base = color_only.copy()
        renderer.draw_color(color_only, state, 0.016, 0.0)
        # Transparent pixels of the colour sheet never darken the backdrop.
        changed = 0
        for y in range(144):
            for x in range(256):
                before = base.get_at((x, y))[:3]
                after = color_only.get_at((x, y))[:3]
                if after != before:
                    changed += 1
                    # normal alpha blit only mixes toward palette grey, no
                    # premultiplied black halo.
                    self.assertGreaterEqual(min(after), 8)
        self.assertGreater(changed, 0)
        light_only = pygame.Surface((256, 144))
        light_only.fill((40, 50, 60))
        base_light = light_only.copy()
        renderer.draw_light(light_only, state, 0.016, 0.0,
                            [(40, 40), (216, 40)], 0, 0)
        for y in range(144):
            for x in range(256):
                b = base_light.get_at((x, y))[:3]
                a = light_only.get_at((x, y))[:3]
                self.assertGreaterEqual(a[0], b[0])
                self.assertGreaterEqual(a[1], b[1])
                self.assertGreaterEqual(a[2], b[2])
        self.assertGreater(sum(light_only.get_at((x, y))[0]
                               for y in range(144) for x in range(256)), 0)


class TestWeatherService(unittest.TestCase):
    def setUp(self):
        self.service = MainMenuWeatherService()

    def _state(self, dt, **kwargs):
        return self.service.update(
            music_t=kwargs.pop("music_t", 0.0),
            music_daylight=kwargs.pop("music_daylight", 0.0),
            weather_auto=kwargs.pop("weather_auto", True),
            precipitation=kwargs.pop("precipitation", 70),
            allow_simulation=True, simulated_datetime=dt, **kwargs)

    def test_season_and_hour_mapping_for_all_seasons_periods(self):
        cases = (
            ("2026-01-15 02:00", "winter", "Tél", "night", "Éjszaka"),
            ("2026-04-07 07:00", "spring", "Tavasz", "dawn", "Hajnal"),
            ("2026-07-12 12:00", "summer", "Nyár", "noon", "Dél"),
            ("2026-07-23 23:00", "summer", "Nyár", "night", "Éjszaka"),
            ("2026-10-19 19:00", "autumn", "Ősz", "evening", "Este"),
            ("2026-11-05 15:00", "autumn", "Ősz", "day", "Nappal"),
        )
        for dt, season, season_label, period, period_label in cases:
            state = self._state(dt)
            self.assertEqual(state.season, season, dt)
            self.assertEqual(state.season_label, season_label, dt)
            self.assertEqual(state.period, period, dt)
            self.assertEqual(state.period_label, period_label, dt)
            self.assertEqual(state.local_date, dt[:10])
            self.assertTrue(state.simulated)
            weights = self.service.seasons[season]["effects"][period]
            allowed = {entry["effect"] for entry in weights}
            self.assertIn(state.effect_id, allowed, dt)
        # Every local hour maps to a valid configured period.
        self.assertEqual(len(self.service.hour_periods), 24)
        for hour in range(24):
            self.assertIn(self.service.period_for_hour(hour),
                          self.service.periods)

    def test_hour_period_matrix_and_minute_fine_transition(self):
        # Winter: snow/fog preferred; summer noon mostly clear.
        self.assertIn("snow", self.service.seasons["winter"]["effects"]["night"][0]["effect"]
                      + self.service.seasons["winter"]["effects"]["night"][1]["effect"])
        # Minute blends the current and next hour's multipliers smoothly.
        a = copy.copy(self._state("2026-04-03 08:00", precipitation=80))
        b = copy.copy(self._state("2026-04-03 08:45", precipitation=80))
        self.assertEqual(a.effect_id, b.effect_id)
        self.assertEqual(a.period, "dawn")
        self.assertEqual(a.local_hour, 8)
        self.assertEqual(a.local_minute, 0)
        self.assertEqual(b.local_minute, 45)
        self.assertNotEqual(a.effect_id, "clear")
        self.assertAlmostEqual(a.intensity, b.intensity, delta=0.35)
        self.assertNotAlmostEqual(b.alpha, a.alpha, delta=0.005)
        self.assertNotAlmostEqual(b.intensity, a.intensity, delta=0.005)
        # Seasonal wind and torch contrast weights differ as configured.
        autumn = copy.copy(self._state("2026-10-19 19:00"))
        spring = copy.copy(self._state("2026-04-07 07:00"))
        self.assertLess(autumn.wind_x, spring.wind_x)
        self.assertGreater(autumn.torch_contrast, spring.torch_contrast)
        # Night / day alpha and torch contrast follow the music daylight too.
        night = copy.copy(self._state("2026-01-02 02:00", music_daylight=0.0))
        noon = copy.copy(self._state("2026-01-02 02:00", music_daylight=1.0))
        self.assertGreater(night.alpha, noon.alpha)
        self.assertGreater(night.torch_contrast, noon.torch_contrast)

    def test_weather_disabled_and_zero_intensity_has_zero_activity(self):
        pygame.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((640, 480))
        surface = pygame.Surface((640, 360))
        menu = MainMenu()
        menu.scene = "classic"
        audio = FakeAudio()
        game = FakeGame(audio, weather_auto=False)
        for _ in range(3):
            menu.draw(surface, game, (-10, -10))
        status = menu.weather_status()
        self.assertFalse(menu.weather_state.enabled)
        self.assertEqual(status["active_particles"], 0)
        self.assertEqual(status["light_particles"], 0)
        self.assertEqual(status["pool_updates"], 0)
        self.assertEqual(menu.weather_state.effect_id, "clear")
        # Weather off does not touch the music-driven day-cycle LUT.
        self.assertEqual(menu._day_wash,
                         DAY_CYCLE_LUT[day_cycle_lut_index(menu.day_phase_t)])
        # Auto on + 0% precipitation also produces no pooled work.
        game.weather_auto = True
        game.weather_precipitation = 0
        menu.draw(surface, game, (-10, -10))
        status = menu.weather_status()
        self.assertEqual(status["active_particles"], 0)
        self.assertEqual(status["light_particles"], 0)
        self.assertEqual(status["pool_updates"], 0)

    def test_simulation_only_with_audit_flag(self):
        args = main_module.parse_args(["--sim-datetime", "2026-01-15 02:00"])
        self.assertEqual(args.sim_datetime, "2026-01-15 02:00")
        self.assertIsNone(main_module.parse_args([]).sim_datetime)
        state = self.service.update(
            weather_auto=True, precipitation=70, allow_simulation=False,
            simulated_datetime="2026-01-15 02:00")
        self.assertFalse(state.simulated)
        self.assertFalse(self.service.configure_audit_clock(
            "2026-01-15 02:00", allow=False))
        self.assertFalse(self.service.configure_audit_clock(
            "not-a-date", allow=True))
        self.assertTrue(self.service.configure_audit_clock(
            "2026-01-15 02:00", allow=True))
        # Game ignores a simulated datetime unless the audit flag is passed.
        game = Game(seed=2024, simulated_datetime="2026-01-15 02:00")
        self.assertFalse(game.allow_weather_simulation)
        self.assertIsNone(game.simulated_datetime)
        audit_game = Game(seed=2024, simulated_datetime="2026-01-15 02:00",
                          allow_weather_simulation=True)
        self.assertTrue(audit_game.allow_weather_simulation)
        self.assertEqual(audit_game.simulated_datetime, "2026-01-15 02:00")


class TestWeatherMenuIntegration(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.settings_dir = root / "settings"
        self.save_dir = root / "saves"
        self.settings_dir.mkdir()
        self.save_dir.mkdir()
        self._old_env = {key: os.environ.get(key) for key in (
            "DOTEYE_SAVE_DIR", "DOTEYE_SETTINGS_DIR")}
        os.environ["DOTEYE_SAVE_DIR"] = str(self.save_dir)
        os.environ["DOTEYE_SETTINGS_DIR"] = str(self.settings_dir)
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((1280, 720))

    def tearDown(self):
        for key, value in self._old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()

    def test_music_day_cycle_stays_continuous_with_weather(self):
        surface = pygame.Surface((1280, 720))
        menu = MainMenu()
        menu.scene = "classic"
        audio = FakeAudio(180.0)
        game = FakeGame(audio, weather_auto=True,
                        simulated_datetime="2026-01-02 02:00",
                        allow_simulation=True)
        for duration, position, expected_phase in (
                (180.0, 180.0 * 0.11, "Pirkadat"),
                (90.0, 45.0, "Délután"),
                (240.0, 60.0, "Reggel"),
                (180.0, 180.0 * 0.9, "Este"),
                (180.0, 0.0, "Éjféli sötétség")):
            audio.track_duration = duration
            audio.playback_position = position
            menu.draw(surface, game, (-100, -100))
            t = music_phase(position, duration)
            self.assertAlmostEqual(menu.day_phase_t, t, places=6)
            self.assertEqual(menu.day_phase_name, expected_phase)
            self.assertEqual(menu._day_wash,
                             DAY_CYCLE_LUT[day_cycle_lut_index(t)])
            self.assertAlmostEqual(menu.weather_state.music_phase_t, t,
                                   places=6)
            self.assertEqual(menu.weather_state.season, "winter")
            self.assertTrue(menu.weather_state.enabled)
        # Weather never rewrites the day-cycle wash or phase table.
        self.assertEqual(len(DAY_CYCLE_LUT), 256)
        self.assertEqual(DAY_PHASE_TABLE[-1][2], 1.0)

    def test_weather_never_covers_root_buttons_or_swallows_clicks(self):
        surface = pygame.Surface((1280, 720))
        menu = MainMenu()
        menu.scene = "classic"
        audio = FakeAudio(180.0)
        audio.playback_position = 60.0
        game = FakeGame(audio, weather_auto=True, precipitation=100,
                        simulated_datetime="2026-01-02 02:00",
                        allow_simulation=True)
        menu.draw(surface, game, (-100, -100))
        menu.draw(surface, game, (-100, -100))
        # Force a heavy visible effect (snow) for the comparison.
        self.assertGreater(menu.weather_active_particles, 0)
        # Layer order is strict: scene layers (background, buildings,
        # structure) first, title/menu UI on top.  The weather callbacks are
        # checked against the active layer below.
        order = []
        renderer = menu.weather_renderer
        orig_color = renderer.draw_color
        orig_light = renderer.draw_light
        orig_scene = menu._draw_scene
        orig_root = menu._draw_root
        renderer.draw_color = lambda *a, **k: (order.append("color"),
                                               orig_color(*a, **k))[1]
        renderer.draw_light = lambda *a, **k: (order.append("light"),
                                               orig_light(*a, **k))[1]
        menu._draw_scene = lambda *a, **k: (orig_scene(*a, **k),
                                            order.append("scene"))[1]
        menu._draw_root = lambda *a, **k: (order.append("root"),
                                           orig_root(*a, **k))[1]
        try:
            menu.draw(surface, game, (-100, -100))
        finally:
            renderer.draw_color = orig_color
            renderer.draw_light = orig_light
            menu._draw_scene = orig_scene
            menu._draw_root = orig_root
        self.assertEqual(order, ["color", "light", "scene", "root"])
        self.assertEqual(menu.last_layer_order,
                         list(MAIN_MENU_LAYER_ORDER))
        # Hitboxes remain clickable and identical with weather active.
        self.assertEqual(len(menu.hits), 4)
        for rect, action, _payload in menu.hits:
            resolved = menu.click(rect.center)
            self.assertIsNotNone(resolved)
            self.assertEqual(resolved[0], action)

    def test_draw_order_lock_is_strict_on_draw_and_resize(self):
        audio = FakeAudio(180.0)
        audio.playback_position = 60.0
        game = FakeGame(audio, weather_auto=True, precipitation=100,
                        simulated_datetime="2026-01-02 02:00",
                        allow_simulation=True)
        menu = MainMenu()
        menu.scene = "classic"
        self.assertTrue(validate_main_menu_layer_z())
        self.assertTrue(validate_main_menu_layer_z(MAIN_MENU_LAYER_Z))
        with self.assertRaises(AssertionError):
            validate_main_menu_layer_z({"background": 0, "buildings": 2,
                                        "structure": 1, "title_menu": 3})
        z_values = [MAIN_MENU_LAYER_Z[name]
                    for name in MAIN_MENU_LAYER_ORDER]
        self.assertEqual(z_values, [0, 1, 2, 3])
        for size in ((1280, 720), (960, 720), (2560, 1080)):
            surface = pygame.Surface(size)
            menu.draw(surface, game, (-100, -100))
            self.assertEqual(menu.last_layer_order,
                             list(MAIN_MENU_LAYER_ORDER))
            self.assertEqual(menu.weather_status()["layer_order"],
                             list(MAIN_MENU_LAYER_ORDER))
            self.assertGreater(menu._building_windows, 0)
        # Weather colour runs in layer 0, light in layer 2, menu UI in layer 3.
        renderer = menu.weather_renderer
        orig_color = renderer.draw_color
        orig_light = renderer.draw_light
        orig_root = menu._draw_root
        seen: dict[str, str] = {}

        def color_hook(*args, **kwargs):
            seen["color"] = menu._frame_layers[-1]
            return orig_color(*args, **kwargs)

        def light_hook(*args, **kwargs):
            seen["light"] = menu._frame_layers[-1]
            return orig_light(*args, **kwargs)

        def root_hook(*args, **kwargs):
            seen["root"] = menu._frame_layers[-1]
            return orig_root(*args, **kwargs)

        renderer.draw_color = color_hook
        renderer.draw_light = light_hook
        menu._draw_root = root_hook
        try:
            menu.draw(pygame.Surface((1280, 720)), game, (-100, -100))
        finally:
            renderer.draw_color = orig_color
            renderer.draw_light = orig_light
            menu._draw_root = orig_root
        self.assertEqual(seen, {"color": "background",
                                "light": "structure",
                                "root": "title_menu"})
        self.assertEqual(menu.last_layer_order,
                         list(MAIN_MENU_LAYER_ORDER))

    def test_settings_toggle_slider_persist_and_quit_writes_nothing(self):
        game = Game(seed=2024)
        game.draw()
        settings_file = self.settings_dir / "settings.json"
        # Open settings via the real root hitbox.
        hit = next(rect for rect, action, _payload in game.menu.hits
                   if action == "settings")
        game._on_click(game._ui_mouse(hit.center), 1)
        game.draw()
        self.assertEqual(game.menu.state, "settings")
        actions = {action for _rect, action, _payload in game.menu.hits}
        self.assertTrue({"toggle_weather_auto", "weather_slider",
                         "weather_intensity_down",
                         "weather_intensity_up"}.issubset(actions))
        # Toggle auto off -> persisted.
        toggle = next(rect for rect, action, _payload in game.menu.hits
                      if action == "toggle_weather_auto")
        game._on_click(game._ui_mouse(toggle.center), 1)
        self.assertFalse(game.weather_auto)
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
        self.assertIs(saved["weather_auto"], False)
        game.draw()
        # Slider click at 35% -> persisted; +/- step by 5%.
        slider = next(rect for rect, action, _payload in game.menu.hits
                      if action == "weather_slider")
        target_x = slider.x + int(slider.width * 0.35)
        game._on_click(game._ui_mouse((target_x, slider.centery)), 1)
        self.assertAlmostEqual(game.weather_precipitation, 35, delta=1)
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
        self.assertAlmostEqual(saved["weather_precipitation"], 35, delta=1)
        before = game.weather_precipitation
        plus = next(rect for rect, action, _payload in game.menu.hits
                    if action == "weather_intensity_up")
        game._on_click(game._ui_mouse(plus.center), 1)
        self.assertEqual(game.weather_precipitation, min(100, before + 5))
        # Drag updates live without requiring a click on each position.
        game.menu.weather_slider_drag = True
        track = game.menu._weather_track_canvas
        game.menu.drag_weather_slider(
            (track.x + int(track.width * 0.80), track.centery), game)
        self.assertAlmostEqual(game.weather_precipitation, 80, delta=2)
        game.menu.end_weather_drag()
        # Return to root and click Kilépés: nothing is written on exit.
        game.menu.state = "root"
        game.draw()
        quit_rect = next(rect for rect, action, _payload in game.menu.hits
                         if action == "quit")
        snapshot = {p.name: (p.stat().st_size, p.stat().st_mtime_ns,
                             hashlib.sha256(p.read_bytes()).hexdigest())
                    for p in self.settings_dir.rglob("*") if p.is_file()}
        game.running = True
        game._on_click(game._ui_mouse(quit_rect.center), 1)
        game._teardown_after_run()
        after = {p.name: (p.stat().st_size, p.stat().st_mtime_ns,
                          hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in self.settings_dir.rglob("*") if p.is_file()}
        self.assertEqual(snapshot, after)
        self.assertTrue(game._exited_from_main_menu)


if __name__ == "__main__":
    unittest.main()
