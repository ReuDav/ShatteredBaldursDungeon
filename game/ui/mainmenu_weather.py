"""Main-menu weather service + pooled BG1-palette renderer.

The main-menu music clock remains the only driver of the background day-cycle
LUT.  Local system date / season / hour only weight the separate weather
layers: effect choice, density, wind vector, alpha and torch contrast.

Asset pipeline
--------------
``helper/build_weather_assets.py`` writes two separate sheets per effect into
``extracted_bg1_ee_gfx/mainmenu_weather/`` plus
``extracted_bg1_ee_gfx/mainmenu_weather_manifest.json``:

* ``*_color.png`` -- transparent dithered BG1-palette pixels, normal alpha blit;
* ``*_light.png`` -- additive glow/glint channel (never mixed into colour).

Every layer uses a preallocated particle pool and pre-sliced frame surfaces,
so an active frame does no Python heap allocation.  Missing/broken assets are
logged explicitly and the menu falls back to the music-driven day-cycle scene.
"""

from __future__ import annotations

import json
import logging
import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pygame

LOGGER = logging.getLogger("sbd.weather")


def resource_root() -> Path:
    """Folder that holds the bundled data (PyInstaller _MEIPASS when frozen)."""
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            return Path(bundle)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resolve_resource(*parts: str) -> Path:
    """Resolve a weather data file in frozen and source-tree modes.

    Order: PyInstaller ``sys._MEIPASS`` bundle, folder next to the frozen
    executable, then the source checkout.  Returns the first existing path,
    or the primary candidate so error logs show the expected location.
    """
    rel = Path(*parts)
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            candidates.append(Path(bundle) / rel)
        candidates.append(Path(sys.executable).resolve().parent / rel)
    candidates.append(Path(__file__).resolve().parents[2] / rel)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


ROOT = resource_root()
DEFAULT_CONFIG_PATH = resolve_resource("game", "data", "mainmenu_weather.json")
DEFAULT_MANIFEST_PATH = resolve_resource(
    "extracted_bg1_ee_gfx", "mainmenu_weather_manifest.json")
MAX_POOL_PARTICLES = 192


@dataclass(slots=True)
class WeatherState:
    """Reusable state snapshot; fields are updated in place (0 alloc/frame)."""

    enabled: bool = False
    effect_id: str = "clear"
    effect_label: str = "Tiszta / visszafogott"
    season: str = "winter"
    season_label: str = "Tél"
    period: str = "night"
    period_label: str = "Éjszaka"
    year: int = 0
    month: int = 1
    day: int = 1
    local_hour: int = 0
    local_minute: int = 0
    local_date: str = ""
    precipitation_intensity: int = 70
    intensity: float = 0.0
    alpha: float = 0.0
    density: float = 0.0
    wind_x: float = 0.0
    wind_y: float = 0.0
    torch_contrast: float = 1.0
    music_phase_t: float = 0.0
    music_daylight: float = 0.0
    fallback: bool = False
    fallback_reason: str = ""
    simulated: bool = False


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def parse_local_datetime(value) -> datetime | None:
    """Parse an audit override such as ``2026-01-15 02:30`` or ISO ``T``."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


class MainMenuWeatherService:
    """Data-driven season/hour/date weather selector (no hardcoded branches)."""

    def __init__(self, config_path: Path | str | None = None) -> None:
        self.config_path = (Path(config_path) if config_path
                            else resolve_resource("game", "data",
                                                  "mainmenu_weather.json"))
        self.config = _load_json(self.config_path)
        self.defaults = self.config.get("defaults", {})
        self.hour_periods = tuple(self.config.get("hour_periods", ())) or (
            "night",) * 24
        self.periods = self.config.get("periods", {})
        self.months = self.config.get("months", {})
        self.seasons = self.config.get("seasons", {})
        self.effects = self.config.get("effects", {})
        self.state = WeatherState()
        self._base_key: tuple | None = None
        self._simulated_allowed = False
        self._simulated_value = None
        self._rejected_simulation_logged = False
        self._base_effect_id = "clear"
        self._base_effect_label = ""
        self._base_season = "winter"
        self._base_season_label = ""
        self._base_period = "night"
        self._base_period_label = ""
        self._base_intensity = 0.0
        self._base_alpha = 0.0
        self._base_density = 0.0
        self._base_wind_x = 0.0
        self._base_wind_y = 0.0
        self._base_torch = 1.0
        self._base_effect_spec: dict = {}

    # ------------------------------------------------------------------
    # Audit clock (CLI `--sim-datetime` only; disabled otherwise)
    # ------------------------------------------------------------------
    def configure_audit_clock(self, value, allow: bool = False) -> bool:
        """Accept a simulated datetime only when the audit flag is enabled."""
        self._simulated_allowed = bool(allow)
        if not allow:
            self._simulated_value = None
            if value is not None and not self._rejected_simulation_logged:
                self._rejected_simulation_logged = True
                LOGGER.warning(
                    "mainmenu-weather: simulated datetime ignored without "
                    "--sim-datetime audit flag")
            return False
        parsed = parse_local_datetime(value)
        self._simulated_value = parsed
        return parsed is not None

    def _now(self, allow_simulation: bool, simulated_datetime) -> tuple[datetime, bool]:
        if allow_simulation and simulated_datetime is not None:
            parsed = parse_local_datetime(simulated_datetime)
            if parsed is not None:
                return parsed, True
            if not self._rejected_simulation_logged:
                self._rejected_simulation_logged = True
                LOGGER.warning("mainmenu-weather: invalid --sim-datetime value %r",
                               simulated_datetime)
        elif simulated_datetime is not None and not self._rejected_simulation_logged:
            self._rejected_simulation_logged = True
            LOGGER.warning(
                "mainmenu-weather: simulated datetime ignored without "
                "--sim-datetime audit flag")
        if self._simulated_allowed and self._simulated_value is not None:
            return self._simulated_value, True
        return datetime.now(), False

    # ------------------------------------------------------------------
    # Pure mapping helpers (also used by tests/evidence)
    # ------------------------------------------------------------------
    def season_for_month(self, month: int) -> str:
        season = str(self.months.get(str(int(month)), "winter"))
        if season not in self.seasons:
            season = next(iter(self.seasons), "winter")
        return season

    def period_for_hour(self, hour: int) -> str:
        hour = max(0, min(23, int(hour)))
        period = str(self.hour_periods[hour])
        if period not in self.periods:
            period = next(iter(self.periods), "day")
        return period

    def _period_multipliers(self, hour: int, minute: int,
                            field: str) -> float:
        """Blend this hour and the next hour's multiplier by minute/60."""
        a_period = self.period_for_hour(hour)
        b_period = self.period_for_hour((hour + 1) % 24)
        a = float(self.periods.get(a_period, {}).get(field, 1.0))
        b = float(self.periods.get(b_period, {}).get(field, 1.0))
        frac = max(0.0, min(1.0, float(minute) / 60.0))
        return a + (b - a) * frac

    def _select_effect(self, season: str, period: str,
                       year: int, month: int, day: int, hour: int) -> str:
        season_cfg = self.seasons.get(season, {})
        table = season_cfg.get("effects", {}).get(period, ())
        if not table:
            return "clear"
        seed_base = int(self.defaults.get("effect_seed", 20261226))
        seed = (seed_base * 1000003 + year * 10007 + month * 101
                + day * 31 + hour * 17) & 0x7FFFFFFF
        rng = random.Random(seed)
        total = sum(max(0, int(entry.get("weight", 0))) for entry in table)
        if total <= 0:
            return "clear"
        roll = rng.randrange(total)
        running = 0
        for entry in table:
            running += max(0, int(entry.get("weight", 0)))
            if roll < running:
                return str(entry.get("effect", "clear"))
        return str(table[-1].get("effect", "clear"))

    def _recompute_base(self, now: datetime, enabled: bool,
                        precipitation: int) -> None:
        season = self.season_for_month(now.month)
        period = self.period_for_hour(now.hour)
        effect_id = self._select_effect(
            season, period, now.year, now.month, now.day, now.hour)
        effect_spec = self.effects.get(effect_id, {})
        season_cfg = self.seasons.get(season, {})
        period_cfg = self.periods.get(period, {})
        self._base_effect_id = effect_id
        self._base_effect_label = str(effect_spec.get(
            "label", effect_id))
        self._base_season = season
        self._base_season_label = str(season_cfg.get("label", season))
        self._base_period = period
        self._base_period_label = str(period_cfg.get("label", period))
        self._base_effect_spec = effect_spec
        precip_scale = max(0.0, min(1.0, float(precipitation) / 100.0))
        p_intensity = self._period_multipliers(now.hour, now.minute,
                                               "intensity_mult")
        p_alpha = self._period_multipliers(now.hour, now.minute, "alpha_mult")
        p_wind = self._period_multipliers(now.hour, now.minute, "wind_mult")
        p_torch = self._period_multipliers(now.hour, now.minute,
                                           "torch_contrast")
        s_intensity = float(season_cfg.get("intensity_mult", 1.0))
        intensity = 0.0 if effect_id == "clear" else max(
            0.0, min(1.0, precip_scale * p_intensity * s_intensity))
        base_alpha = float(effect_spec.get("default_alpha", 0.0))
        alpha = 0.0 if not enabled or effect_id == "clear" else max(
            0.0, min(1.0, base_alpha * p_alpha * precip_scale))
        density = 0.0 if not enabled or effect_id == "clear" else max(
            0.0, min(1.0, intensity * float(effect_spec.get("density", 1.0))))
        wind_vec = season_cfg.get("wind_vector", (0.0, 0.0))
        wind_scale = float(self.defaults.get("wind_scale", 0.35))
        wind_response = float(effect_spec.get("wind_response", 0.0))
        self._base_intensity = intensity
        self._base_alpha = alpha
        self._base_density = density
        self._base_wind_x = float(wind_vec[0]) * p_wind * wind_scale * wind_response
        self._base_wind_y = float(wind_vec[1]) * p_wind * wind_scale * wind_response
        self._base_torch = float(season_cfg.get("torch_contrast", 1.0)) * p_torch

    def update(self, *, music_t: float = 0.0, music_daylight: float = 0.0,
               weather_auto: bool = True, precipitation: int = 70,
               allow_simulation: bool = False,
               simulated_datetime=None) -> WeatherState:
        """Update the reusable state in place from date/time + music phase."""
        now, simulated = self._now(allow_simulation, simulated_datetime)
        enabled = bool(weather_auto)
        precipitation = max(0, min(100, int(precipitation)))
        key = (now.year, now.month, now.day, now.hour, now.minute,
               enabled, precipitation)
        if key != self._base_key:
            self._recompute_base(now, enabled, precipitation)
            self._base_key = key
        state = self.state
        daylight = max(0.0, min(1.0, float(music_daylight)))
        day_min = float(self.defaults.get("day_alpha_min", 0.58))
        day_max = float(self.defaults.get("day_alpha_max", 1.0))
        day_scale = day_min + (day_max - day_min) * (1.0 - daylight)
        torch_music = float(self.defaults.get("torch_contrast_music", 0.32))
        state.enabled = enabled
        state.effect_id = self._base_effect_id if enabled else "clear"
        state.effect_label = (self._base_effect_label if enabled
                              else "Kikapcsolva")
        state.season = self._base_season
        state.season_label = self._base_season_label
        state.period = self._base_period
        state.period_label = self._base_period_label
        state.year = now.year
        state.month = now.month
        state.day = now.day
        state.local_hour = now.hour
        state.local_minute = now.minute
        state.local_date = now.strftime("%Y-%m-%d")
        state.precipitation_intensity = precipitation
        state.intensity = self._base_intensity if enabled else 0.0
        state.alpha = max(0.0, min(1.0,
                                   self._base_alpha * day_scale)) if enabled else 0.0
        state.density = self._base_density if enabled else 0.0
        state.wind_x = self._base_wind_x if enabled else 0.0
        state.wind_y = self._base_wind_y if enabled else 0.0
        state.torch_contrast = max(
            0.65, min(1.9,
                      self._base_torch * (0.85 + torch_music * (1.0 - daylight))))
        state.music_phase_t = max(0.0, min(1.0, float(music_t)))
        state.music_daylight = daylight
        state.simulated = simulated
        state.fallback = False
        state.fallback_reason = ""
        return state


class WeatherAssets:
    """Loads the manifest and pre-slices colour/light sheets once."""

    def __init__(self, manifest_path: Path | str | None = None) -> None:
        self.manifest_path = (Path(manifest_path) if manifest_path
                              else resolve_resource(
                                  "extracted_bg1_ee_gfx",
                                  "mainmenu_weather_manifest.json"))
        self.manifest: dict = {}
        self.frames_color: dict[str, list[pygame.Surface]] = {}
        self.frames_light: dict[str, list[pygame.Surface]] = {}
        self.palette_hash = ""
        self.errors: list[str] = []
        self.fallback_log: list[str] = []
        self._load()

    def _log_problem(self, message: str) -> None:
        self.errors.append(message)
        self.fallback_log.append(message)
        LOGGER.warning("mainmenu-weather: %s Falling back to the music-driven "
                       "day-cycle background.", message)

    def _load(self) -> None:
        try:
            self.manifest = json.loads(self.manifest_path.read_text(
                encoding="utf-8"))
            if not isinstance(self.manifest, dict):
                raise ValueError("manifest is not an object")
        except (OSError, ValueError) as exc:
            self._log_problem(f"manifest unreadable ({self.manifest_path}): {exc}.")
            return
        self.palette_hash = str(self.manifest.get("palette_hash", ""))
        base = self.manifest_path.parent
        effects = self.manifest.get("effects", ())
        if isinstance(effects, dict):
            effects = list(effects.values())
        for entry in effects:
            if not isinstance(entry, dict):
                continue
            effect_id = str(entry.get("effect_id", ""))
            if not effect_id:
                continue
            grid = entry.get("grid") or [1, 1]
            cell = entry.get("cell") or [0, 0]
            channels = entry.get("channels", {})
            loaded = {}
            ok = True
            for channel in ("color", "light"):
                channel_cfg = channels.get(channel, {})
                rel = channel_cfg.get("file")
                if not rel:
                    self._log_problem(f"effect {effect_id}: missing {channel} "
                                      "channel file entry.")
                    ok = False
                    break
                path = base / rel
                try:
                    sheet = pygame.image.load(str(path))
                    if pygame.display.get_surface() is not None:
                        sheet = sheet.convert_alpha()
                except (pygame.error, OSError) as exc:
                    self._log_problem(f"effect {effect_id}: {channel} sheet "
                                      f"unreadable ({path.name}): {exc}.")
                    ok = False
                    break
                cw, ch = int(cell[0]), int(cell[1])
                if cw <= 0 or ch <= 0:
                    cw = max(1, sheet.get_width() // max(1, int(grid[0])))
                    ch = max(1, sheet.get_height() // max(1, int(grid[1])))
                count = int(entry.get("frame_count", 0))
                if count <= 0:
                    count = int(grid[0]) * int(grid[1])
                frames = []
                for index in range(count):
                    col = index % int(grid[0])
                    row = index // int(grid[0])
                    frames.append(sheet.subsurface(
                        pygame.Rect(col * cw, row * ch, cw, ch)).copy())
                if channel == "light":
                    # pygame's additive blit adds source RGB directly and
                    # ignores per-pixel alpha, so premultiply light RGB once
                    # here (the alpha sheet itself stays untouched on disk).
                    frames = [self._premultiply_light(frame) for frame in frames]
                loaded[channel] = frames
            if ok and "color" in loaded and "light" in loaded:
                self.frames_color[effect_id] = loaded["color"]
                self.frames_light[effect_id] = loaded["light"]
        if not self.frames_color:
            self._log_problem("no weather effect sheets loaded.")

    @staticmethod
    def _premultiply_light(frame: pygame.Surface) -> pygame.Surface:
        """Scale RGB by the per-pixel alpha for additive BLEND_RGBA_ADD."""
        out = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
        out.fill((0, 0, 0, 0))
        width, height = frame.get_size()
        for y in range(height):
            for x in range(width):
                r, g, b, a = frame.get_at((x, y))
                if a:
                    out.set_at((x, y), (r * a // 255, g * a // 255,
                                        b * a // 255, 255))
        return out

    def has_effect(self, effect_id: str) -> bool:
        return (effect_id in self.frames_color
                and effect_id in self.frames_light)


@dataclass(slots=True)
class _WeatherParticle:
    rect: pygame.Rect
    x: float
    y: float
    nx: float
    ny: float
    phase: float
    size_bias: int
    speed_bias: float
    drift_bias: float


class MainMenuWeatherRenderer:
    """Pooled colour + additive light weather layers (0 alloc/frame)."""

    def __init__(self, assets: WeatherAssets, config: dict) -> None:
        self.assets = assets
        self.effects_cfg = config.get("effects", {})
        self.pool: list[_WeatherParticle] = []
        # Preallocate the whole pool once.  Every particle owns one Rect so a
        # frame never constructs a destination tuple/Rect.
        for index in range(MAX_POOL_PARTICLES):
            self.pool.append(_WeatherParticle(
                rect=pygame.Rect(0, 0, 48, 48),
                x=0.0, y=0.0,
                nx=((index * 0.61803398875) % 1.0),
                ny=((index * 0.38196601125 + 0.137) % 1.0),
                phase=index * 0.731,
                size_bias=index % 3,
                speed_bias=0.72 + 0.55 * ((index * 7) % 11) / 10.0,
                drift_bias=0.55 + 0.9 * ((index * 5) % 9) / 8.0,
            ))
        self.width = 0
        self.height = 0
        self._flash_surface: pygame.Surface | None = None
        self._flash_size = (0, 0)
        self._torch_light_sprite = self._build_torch_light_sprite()
        self._anchor_rects = [pygame.Rect(0, 0, 64, 64),
                              pygame.Rect(0, 0, 64, 64)]
        self.torch_anchors = [[0, 0], [0, 0]]
        self.torch_anchor_error_px = 0.0
        self.active_particles = 0
        self.light_particles = 0
        self.pool_updates = 0
        self._current_effect = ""
        self._warned_missing: set[str] = set()
        self._fallback_log: list[str] = []
        self._modulated: dict[tuple, list[pygame.Surface]] = {}
        self._cycle = 0.0

    @staticmethod
    def _build_torch_light_sprite() -> pygame.Surface:
        """Precomputed additive amber glow for the anchored light layer."""
        size = 64
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        centre = size // 2
        for radius in range(centre, 0, -2):
            t = 1.0 - radius / centre
            alpha = int(22 + 38 * t * t)
            # Muted BG1 candle gold, never neon.
            color = (int(118 + 44 * t), int(102 + 38 * t),
                     int(72 + 24 * t), alpha)
            pygame.draw.circle(surf, color, (centre, centre), radius)
        return surf

    def resize(self, width: int, height: int) -> None:
        width, height = max(1, int(width)), max(1, int(height))
        if (width, height) == (self.width, self.height):
            return
        self.width, self.height = width, height
        if self._flash_surface is None or self._flash_size != (width, height):
            self._flash_surface = pygame.Surface((width, height),
                                                 pygame.SRCALPHA)
            self._flash_size = (width, height)
        self._reset_pool(self._current_effect)

    def _reset_pool(self, effect_id: str) -> None:
        width = max(1, self.width)
        height = max(1, self.height)
        for index, p in enumerate(self.pool):
            p.x = p.nx * width
            p.y = p.ny * height

    def _ensure_effect(self, state: WeatherState) -> bool:
        """Guard missing effect sheets: explicit log + day-cycle fallback."""
        effect_id = state.effect_id
        if effect_id in ("", "clear"):
            self._current_effect = "clear"
            return False
        if not self.assets.has_effect(effect_id):
            state.fallback = True
            state.fallback_reason = (
                f"missing weather asset for effect '{effect_id}'")
            if effect_id not in self._warned_missing:
                self._warned_missing.add(effect_id)
                message = (
                    f"mainmenu-weather: effect '{effect_id}' has no renderable "
                    "colour/light sheet; using the music-driven day-cycle "
                    "background only.")
                self._fallback_log.append(message)
                LOGGER.warning(message)
            self._current_effect = ""
            return False
        if effect_id != self._current_effect:
            self._current_effect = effect_id
            self._reset_pool(effect_id)
            self._prepare_modulated(effect_id)
        return True

    def _prepare_modulated(self, effect_id: str) -> None:
        """Precompute all fixed alpha buckets once per effect (0 alloc/frame)."""
        for channel, frames in (
                ("color", self.assets.frames_color.get(effect_id, ())),
                ("light", self.assets.frames_light.get(effect_id, ()))):
            for bucket in range(16):
                key = (effect_id, channel, bucket)
                if key in self._modulated:
                    continue
                level = int(round(255 * bucket / 15.0))
                made = []
                for frame in frames:
                    copy = frame.copy()
                    if channel == "color":
                        copy.fill((255, 255, 255, level),
                                  special_flags=pygame.BLEND_RGBA_MULT)
                    else:
                        # Premultiplied light frame: scale RGB by the alpha
                        # bucket and keep alpha opaque for additive blits.
                        copy.fill((level, level, level, 255),
                                  special_flags=pygame.BLEND_RGBA_MULT)
                    made.append(copy)
                self._modulated[key] = made

    def _effect_particle_count(self, state: WeatherState) -> int:
        spec = self.effects_cfg.get(state.effect_id, {})
        base = int(spec.get("particle_count", 0))
        return max(0, min(MAX_POOL_PARTICLES,
                          int(round(base * max(0.0, state.density)))))

    def _update_pool(self, state: WeatherState, dt: float, time: float) -> int:
        """Advance the pooled particles in place; returns active count."""
        count = self._effect_particle_count(state)
        if count <= 0 or state.alpha <= 0.0:
            return 0
        spec = self.effects_cfg.get(state.effect_id, {})
        speed = float(spec.get("speed", 0.3))
        width = max(1, self.width)
        height = max(1, self.height)
        step = max(0.0, min(0.1, float(dt)))
        # Pixels per second for a full-height screen; BG1 keeps motion slow.
        rain_speed = speed * height * 0.42
        wind_px = state.wind_x * width * 0.35
        wind_py = state.wind_y * height * 0.35
        for index in range(count):
            p = self.pool[index]
            phase_sway = math.sin(time * 0.7 + p.phase) * 6.0
            if state.effect_id in ("fog", "aurora"):
                p.x += (wind_px * 0.25 + p.speed_bias * 3.0) * step
                p.y += math.sin(time * 0.35 + p.phase) * 2.0 * step
            elif state.effect_id == "lightning":
                p.x += wind_px * 0.15 * step
                p.y += p.speed_bias * 5.0 * step
            else:
                p.x += (wind_px * p.drift_bias + phase_sway * 0.15) * step
                p.y += (rain_speed * p.speed_bias) * step + wind_py * step
            if state.effect_id in ("fog", "aurora", "lightning"):
                if p.x > width + 64:
                    p.x -= width + 128
                elif p.x < -64:
                    p.x += width + 128
                if p.y > height + 64:
                    p.y -= height + 128
                elif p.y < -64:
                    p.y += height + 128
            else:
                if p.y > height + 16:
                    p.y -= height + 32
                    p.x = ((p.x + width * 0.37) % width)
                elif p.y < -16:
                    p.y += height + 32
                if p.x > width + 16:
                    p.x -= width + 32
                elif p.x < -16:
                    p.x += width + 32
        self.pool_updates += count
        return count

    def draw_color(self, surface: pygame.Surface, state: WeatherState,
                   dt: float, time: float) -> int:
        """Layer 1: transparent dithered colour weather (normal blit)."""
        self.active_particles = 0
        self.pool_updates = 0
        if not state.enabled or state.effect_id in ("", "clear"):
            return 0
        if not self._ensure_effect(state):
            return 0
        self._cycle += dt
        count = self._update_pool(state, dt, time)
        if count <= 0:
            return 0
        bucket = int(round(max(0.0, min(1.0, state.alpha)) * 15.0))
        frames = self._modulated.get((state.effect_id, "color", bucket))
        if frames is None:
            self._prepare_modulated(state.effect_id)
            frames = self._modulated[(state.effect_id, "color", bucket)]
        frame_count = len(frames)
        for index in range(count):
            p = self.pool[index]
            frame = frames[(index + int(p.phase)) % frame_count]
            p.rect.width = frame.get_width()
            p.rect.height = frame.get_height()
            p.rect.x = int(p.x) - p.rect.width // 2
            p.rect.y = int(p.y) - p.rect.height // 2
            surface.blit(frame, p.rect)
        self.active_particles = count
        return count

    def draw_light(self, surface: pygame.Surface, state: WeatherState,
                   dt: float, time: float, torches, dx_mid: int,
                   dy_mid: int) -> int:
        """Layer 2: additive light channel + torch-anchored glows (~0 px)."""
        self.light_particles = 0
        # Always update torch anchor coordinates for the light layer; the
        # weather never shifts them: same anchor + same parallax as the flame.
        anchor_count = min(2, len(torches))
        glow_w = self._torch_light_sprite.get_width()
        glow_h = self._torch_light_sprite.get_height()
        for index in range(anchor_count):
            ax, ay = torches[index]
            expected_x = int(ax + dx_mid)
            expected_y = int(ay + dy_mid)
            self.torch_anchors[index][0] = expected_x
            self.torch_anchors[index][1] = expected_y
            rect = self._anchor_rects[index]
            rect.width = glow_w
            rect.height = glow_h
            rect.x = expected_x - glow_w // 2
            rect.y = expected_y - glow_h // 2
        self.torch_anchor_error_px = 0.0
        if not state.enabled or state.effect_id in ("", "clear"):
            return 0
        if not self._ensure_effect(state):
            return 0
        count = self.active_particles
        if count <= 0:
            # ensure color pass ran; if called standalone use current density
            count = self._effect_particle_count(state)
        bucket = int(round(max(0.0, min(1.0,
                                       0.35 + state.alpha * 0.65)) * 15.0))
        light_frames = self._modulated.get((state.effect_id, "light", bucket))
        if light_frames is None:
            self._prepare_modulated(state.effect_id)
            light_frames = self._modulated[(state.effect_id, "light", bucket)]
        frame_count = len(light_frames)
        spec = self.effects_cfg.get(state.effect_id, {})
        every = max(1, int(spec.get("light_every", 4)))
        for index in range(0, count, every):
            p = self.pool[index]
            p.rect.width = light_frames[0].get_width()
            p.rect.height = light_frames[0].get_height()
            p.rect.x = int(p.x) - p.rect.width // 2
            p.rect.y = int(p.y) - p.rect.height // 2
            frame = light_frames[(index + int(p.phase)) % frame_count]
            surface.blit(frame, p.rect, special_flags=pygame.BLEND_RGBA_ADD)
            self.light_particles += 1

        # Lightning: rare distant flash on a fixed cycle; colour bolt + additive
        # flash light, never a full-screen white neon wash.
        if state.effect_id == "lightning":
            cycle = 6.5
            pos = time % cycle
            frame_index = -1
            flash_alpha = 0
            if pos < 0.10:
                frame_index, flash_alpha = 0, 46
            elif pos < 0.24:
                frame_index, flash_alpha = 1, 72
            elif pos < 0.48:
                frame_index, flash_alpha = 2, 28
            if frame_index >= 0:
                bolt_frames = self._modulated.get(
                    (state.effect_id, "light", 15))
                if bolt_frames is None:
                    self._prepare_modulated(state.effect_id)
                    bolt_frames = self._modulated.get(
                        (state.effect_id, "light", 15),
                        self.assets.frames_light.get(state.effect_id, ()))
            if frame_index >= 0 and frame_index < len(bolt_frames):
                frame = bolt_frames[frame_index]
                rect = self.pool[0].rect
                rect.width = frame.get_width()
                rect.height = frame.get_height()
                rect.x = (self.width * 3) // 4 - rect.width // 2
                rect.y = max(8, int(self.height * 0.10))
                surface.blit(frame, rect, special_flags=pygame.BLEND_RGBA_ADD)
                if self._flash_surface is not None:
                    # Premultiply the distant flash colour for additive blit.
                    self._flash_surface.fill((
                        int(112 * flash_alpha / 255),
                        int(122 * flash_alpha / 255),
                        int(128 * flash_alpha / 255), 255))
                    surface.blit(self._flash_surface, (0, 0),
                                 special_flags=pygame.BLEND_RGBA_ADD)

        # Torch-anchored additive glow (same exact coordinate as the flame).
        contrast = max(0.65, min(1.9, float(state.torch_contrast)))
        glow_alpha = int(max(28, min(110, 58 * contrast)))
        sprite = self._torch_light_sprite
        sprite.set_alpha(glow_alpha)
        for index in range(anchor_count):
            surface.blit(sprite, self._anchor_rects[index],
                         special_flags=pygame.BLEND_RGBA_ADD)
        return self.light_particles

    def status(self) -> dict:
        return {
            "color_effects": sorted(self.assets.frames_color),
            "light_effects": sorted(self.assets.frames_light),
            "palette_hash": self.assets.palette_hash,
            "errors": list(self.assets.errors),
            "fallback_log": list(self._fallback_log),
            "active_particles": self.active_particles,
            "light_particles": self.light_particles,
            "pool_updates": self.pool_updates,
            "torch_anchor_error_px": self.torch_anchor_error_px,
        }
