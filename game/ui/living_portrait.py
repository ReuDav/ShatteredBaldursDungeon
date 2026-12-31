"""Living hero portraits: gaze, moods, wounds and every status effect.

The four painted portraits are 110x148 pixel pictures.  ``assets/portraits/
elo.npz`` holds them at that native size with three masks (figure, face,
background without the figure).  Everything here is painted on that small grid
with numpy and only then handed to pygame, so one new picture costs about a
millisecond; it is redrawn ``FPS`` times a second and cached in between.

Nothing in this module changes the game.  It only *reads* the hero:

* ``Mood`` watches health, effects, blows and movement and picks a face;
* ``paint`` turns (class, face, effects, time) into a picture.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

SHEET = Path(__file__).resolve().parents[2] / "assets" / "portraits" / "elo.npz"
W, H = 110, 148
VIEW = 102                      # the HUD shows a square of this many pixels
FPS = 12
WET_SECONDS = 5.0
GRIN_SECONDS = 1.5
HURT_SECONDS = 0.35
FIGHT_SECONDS = 4.0
HEAL_SECONDS = 1.4

#: Effects that never touch the face itself keep their own little sign.
DRAWN = frozenset({
    "herb_heal", "herb_armor", "time_bubble", "burn", "corrosion", "poison", "bleed",
    "stun", "slow", "chill", "root", "cripple", "blind", "freeze", "confusion", "shield", "bless",
    "weaken", "battle_cry", "kai", "marked", "death_mark", "poison_ward", "charm",
    "haste", "invisible", "terror", "levitate", "mind_vision", "enchant",
    "armor_break", "bark", "soul_mark", "hex", "sniper_mark",
})

JOY_SECONDS = 1.8
PROUD_SECONDS = 3.2
GOLD = (255, 214, 96)
#: Good news on the face: a smile and a wave of light in this colour.
GOOD = {
    "bless": (255, 232, 150), "haste": (255, 206, 110), "shield": (116, 196, 255),
    "levitate": (206, 190, 255), "mind_vision": (84, 224, 218), "enchant": (255, 184, 92),
    "herb_heal": (112, 236, 104), "herb_armor": (176, 204, 96), "poison_ward": (140, 236, 126),
    "invisible": (206, 226, 240), "time_bubble": (255, 238, 110),
    "bark": (186, 150, 92),
}


@dataclass(frozen=True)
class Look:
    """Where things are on a portrait, in its own pixels (inclusive)."""

    top: int                                # first row shown in the HUD
    eyes: tuple                             # (x0, x1, y0, y1) left, right
    pupils: tuple                           # first column of the 3 px iris
    iris: tuple
    white: tuple
    brows: tuple                            # (x0, x1, y0, y1) left, right
    mouth: tuple                            # (x0, x1, y)
    nose: int
    hairline: int                           # top of the forehead
    neck: int                               # rows above turn with the head
    hair: tuple
    masked: bool = False
    crown: tuple = (30, 80)                 # columns where hair or hood burns


LOOKS = {
    "harcos": Look(16, ((48, 57, 58, 61), (69, 76, 58, 61)), (51, 71), (92, 58, 28),
                   (228, 222, 212), ((51, 61, 48, 54), (68, 74, 50, 54)), (59, 69, 81), 64, 38,
                   92, (52, 46, 54), crown=(28, 78)),
    "koborlo": Look(14, ((33, 40, 58, 61), (51, 61, 58, 61)), (36, 56), (62, 122, 48),
                    (232, 226, 220), ((34, 41, 50, 54), (47, 58, 50, 54)), (41, 48, 82), 46, 44,
                    98, (70, 48, 32), crown=(28, 90)),
    "varazslo": Look(16, ((45, 54, 57, 61), (67, 74, 57, 62)), (48, 69), (190, 92, 252),
                     (228, 224, 214), ((47, 58, 50, 53), (65, 73, 50, 53)), (57, 65, 80), 62, 37,
                     96, (226, 230, 240), crown=(26, 84)),
    "zsivany": Look(14, ((34, 42, 58, 61), (54, 63, 58, 61)), (38, 58), (112, 68, 34),
                    (228, 222, 212), ((36, 43, 50, 54), (50, 60, 50, 54)), (39, 55, 80), 47, 43,
                    98, (52, 38, 32), masked=True, crown=(28, 88)),
}


@lru_cache(maxsize=1)
def _sheet() -> dict | None:
    try:
        with np.load(SHEET) as data:
            return {name: data[name] for name in data.files}
    except (OSError, ValueError, KeyError):
        return None


def available(kind: str) -> bool:
    sheet = _sheet()
    return kind in LOOKS and sheet is not None and f"{kind}_image" in sheet


# ----------------------------------------------------------------------
# What the hero feels
# ----------------------------------------------------------------------
@dataclass
class Mood:
    """Follows one hero and remembers what just happened to them."""

    clock: float = 0.0
    face: str = "calm"
    gaze: tuple = (0, 0)
    head: tuple = (0, 0)
    blink: float = 0.0
    wet: float = 0.0
    grin: float = 0.0
    hurt: float = 0.0
    healed: float = 0.0
    fight: float = 0.0
    joy: float = 0.0                        # a good effect has just begun
    proud: float = 0.0                      # a new level or more strength
    glow: tuple = GOLD
    dying: float = -1.0
    _had: frozenset | None = None
    _growth: tuple | None = None
    _hp: float | None = None
    _soaked: frozenset = frozenset()
    _crit: float = -1.0
    _strike: float = -1.0
    _next_look: float = 1.0
    _next_blink: float = 2.0
    _target: tuple = (0, 0)
    _follow: float = 0.0
    _who: int = 0
    dice: random.Random = field(default_factory=lambda: random.Random(7))

    def update(self, player, dt: float, on_water: bool = False) -> None:
        dt = max(0.0, min(0.25, float(dt)))
        self.clock += dt
        if self._who != id(player):
            # Another hero (new game, loaded save): forget the old one's pains.
            clock, self._who = self.clock, id(player)
            for name in ("wet", "grin", "hurt", "healed", "fight", "joy", "proud"):
                setattr(self, name, 0.0)
            self._had = self._growth = None
            self._hp, self._soaked, self.dying = None, frozenset(), -1.0
            self._crit = getattr(player, "last_crit_time", -1.0)
            self._strike = getattr(player, "last_strike_time", -1.0)
            self.clock = clock
        for name in ("wet", "grin", "hurt", "healed", "fight", "joy", "proud"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))

        effects = player.statuses.effects
        have = frozenset(key for key in GOOD if key in effects)
        if self._had is not None and have - self._had:
            self.joy, self.glow = JOY_SECONDS, GOOD[min(have - self._had)]
        self._had = have
        growth = (getattr(player, "level", 1), int(getattr(player, "stats", {}).get("STR", 0)))
        if self._growth is not None and any(new > old for new, old
                                            in zip(growth, self._growth)):
            self.proud, self.glow = PROUD_SECONDS, GOLD
        self._growth = growth
        hp = float(player.hp)
        if self._hp is not None:
            if hp < self._hp - 0.01:
                self.hurt = HURT_SECONDS
            elif hp >= self._hp + max(3.0, 0.08 * player.max_hp):
                self.healed = HEAL_SECONDS
        self._hp = hp
        # Flames or acid that vanish on a water tile were washed off.
        soaked = frozenset(key for key, effect in effects.items() if effect.washable)
        if on_water and self._soaked - soaked:
            self.wet = WET_SECONDS
        self._soaked = soaked
        if "burn" in effects:
            self.wet = 0.0

        crit = getattr(player, "last_crit_time", -1.0)
        if crit != self._crit:
            self._crit, self.grin = crit, GRIN_SECONDS
        strike = getattr(player, "last_strike_time", -1.0)
        if strike != self._strike or getattr(player, "pending", None) is not None:
            self._strike, self.fight = strike, FIGHT_SECONDS
        if self.hurt and not {"poison", "bleed", "burn", "corrosion"} & effects.keys():
            self.fight = max(self.fight, FIGHT_SECONDS / 2)

        if not getattr(player, "alive", True):
            self.dying = 0.0 if self.dying < 0.0 else self.dying + dt
        else:
            self.dying = -1.0
        self.face = self._pick(player, effects)
        self._look_around(player, dt)

    def _pick(self, player, effects) -> str:
        if self.dying >= 0.0:
            return "dead"
        for key, face in (("freeze", "frozen"), ("stun", "dazed"), ("terror", "scared")):
            if key in effects:
                return face
        if self.proud:
            return "smile"
        if self.grin:
            return "grin"
        if self.hurt:
            return "pain"
        for key, face in (("burn", "scream"), ("battle_cry", "shout"), ("charm", "smitten"),
                          ("chill", "scared"), ("blind", "worried"), ("confusion", "dizzy")):
            if key in effects:
                return face
        if self.joy and not self.hurt:
            return "smile"
        if self.fight or "kai" in effects:
            return "angry"
        for keys, face in ((("poison", "corrosion"), "sick"),
                           (("bleed", "cripple", "root"), "pain"),
                           (("weaken", "slow"), "tired")):
            if any(key in effects for key in keys):
                return face
        ratio = player.hp / max(1, player.max_hp)
        if self.healed or self.joy:
            return "smile"
        if ratio < 0.25:
            return "worried"
        return "calm"

    def _look_around(self, player, dt: float) -> None:
        now = self.clock
        # --- blinking ---------------------------------------------------------
        self.blink = max(0.0, self.blink - dt)
        if now >= self._next_blink:
            self.blink = 0.17
            self._next_blink = now + self.dice.uniform(2.0, 5.5)
        # --- eyes first, the head a moment later --------------------------------
        if self.face in ("frozen", "dead"):
            self.gaze = self.head = (0, 0)
            self.blink = 0.0
            return
        if self.face == "dizzy":
            self.gaze = (round(2 * math.cos(now * 5)), round(math.sin(now * 5)))
            self.head = (round(1.4 * math.sin(now * 2.4)), 0)
            return
        if self.face == "dazed":
            self.gaze, self.head = (0, 0), (round(1.5 * math.sin(now * 3.0)), 1)
            return
        if self.face in ("scared", "scream"):
            self.gaze = (2 if math.sin(now * 9) > 0 else -2, 0)
            self.head = (round(math.sin(now * 31)), 0)
            return
        if self.face in ("angry", "grin", "shout", "pain"):
            self.gaze = (0, 0)
            self.head = (0, 1 if self.face == "angry" else 0)
            self._next_look = now + 0.8
            return
        if getattr(player, "moving", False):
            # On the way: eyes on the road, the head nods with the steps.
            side = getattr(player, "facing", (0.0, 1.0))[0]
            self._target = (int(np.sign(side)) * 2 if abs(side) > 0.35 else 0, 0)
            self.gaze = self._target
            self.head = (self._target[0] // 2, 1 if math.sin(now * 11) > 0.2 else 0)
            self._next_look = now + 0.6
            return
        if now >= self._next_look:
            self._target = self.dice.choice(((0, 0), (0, 0), (2, 0), (-2, 0), (2, -1), (-2, 0),
                                             (1, 1), (-1, 1), (0, -1)))
            self._follow = now + 0.28
            self._next_look = now + self.dice.uniform(1.4, 3.8)
        self.gaze = self._target
        if now >= self._follow:
            goal = (self._target[0], max(-1, min(1, self._target[1])))
            step = tuple(int(np.sign(goal[i] - self.head[i])) for i in (0, 1))
            if step != (0, 0):
                self.head = (self.head[0] + step[0], self.head[1] + step[1])
                self._follow = now + 0.12


_GRID = np.mgrid[0:H, 0:W]


# ----------------------------------------------------------------------
# Painting helpers (all on the 110x148 grid, colours are RGB)
# ----------------------------------------------------------------------
def _tint(image, mask, color, amount) -> None:
    image[mask] = image[mask] * (1 - amount) + np.array(color, np.float32) * amount


def _shade(image, mask, factor) -> None:
    image[mask] = np.clip(image[mask] * np.array(factor, np.float32), 0, 255)


def _dot(image, x, y, color, amount=1.0) -> None:
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        image[y, x] = image[y, x] * (1 - amount) + np.array(color, np.float32) * amount


def _line(image, x0, y0, x1, y1, color, mask=None, amount=1.0) -> None:
    steps = int(max(abs(x1 - x0), abs(y1 - y0), 1))
    for i in range(steps + 1):
        x = round(x0 + (x1 - x0) * i / steps)
        y = round(y0 + (y1 - y0) * i / steps)
        if 0 <= x < W and 0 <= y < H and (mask is None or mask[y, x]):
            _dot(image, x, y, color, amount)


def _stamp(image, x, y, rows, colors) -> None:
    """Small sprite from text rows; a space is transparent."""
    for dy, row in enumerate(rows):
        for dx, mark in enumerate(row):
            if mark != " ":
                _dot(image, x + dx, y + dy, colors[mark])


@lru_cache(maxsize=8)
def _noise(seed: int, cell: int = 6) -> np.ndarray:
    """Soft fixed noise 0..1, for blotches and crumbling."""
    rng = np.random.default_rng(seed)
    grid = rng.random((H // cell + 3, W // cell + 3))
    y, x = np.mgrid[0:H, 0:W] / cell
    j, i = y.astype(int), x.astype(int)
    v, u = y - j, x - i
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    soft = ((grid[j, i] * (1 - u) + grid[j, i + 1] * u) * (1 - v)
            + (grid[j + 1, i] * (1 - u) + grid[j + 1, i + 1] * u) * v)
    return (0.75 * soft + 0.25 * rng.random((H, W))).astype(np.float32)


@lru_cache(maxsize=4)
def _parts(kind: str) -> dict:
    """The picture taken apart once: base, clean face, masks, outline."""
    sheet = _sheet()
    look = LOOKS[kind]
    image = sheet[f"{kind}_image"].astype(np.float32)
    figure, face = sheet[f"{kind}_figure"] > 0, sheet[f"{kind}_face"] > 0
    clean = image.copy()

    def wipe(x0, x1, y0, y1):
        """Skin over a feature, taken from just above and below it."""
        above, below = image[y0 - 1, x0:x1 + 1], image[y1 + 1, x0:x1 + 1]
        for y in range(y0, y1 + 1):
            part = (y - y0 + 1) / (y1 - y0 + 2)
            clean[y, x0:x1 + 1] = above if part < 0.5 else below

    brows = []
    for x0, x1, y0, y1 in look.brows:
        box = image[y0:y1 + 1, x0:x1 + 1]
        tone = box.sum(2)
        ground = np.maximum(image[y0 - 1, x0:x1 + 1].sum(1), image[y1 + 1, x0:x1 + 1].sum(1))
        hair = tone < ground[None, :] * (0.80 if kind == "varazslo" else 0.62)
        brows.append((hair, box.copy()))
        wipe(x0, x1, y0, y1)
    if not look.masked:
        x0, x1, y = look.mouth
        wipe(x0, x1, y - 2, y + 2)
    crest = np.where(figure.any(0), figure.argmax(0), H)
    above = np.arange(H)[:, None] < look.neck + 14
    return dict(image=image, clean=clean, figure=figure, face=face, brows=brows, crest=crest,
                back=sheet[f"{kind}_back"].astype(np.float32),
                headgear=figure & above & ~face)


def _shift(image, mask, dx, dy, look) -> tuple[np.ndarray, np.ndarray]:
    """Turn the head: whole pixel rows slide, less and less down the neck."""
    if not dx and not dy:
        return image, mask
    rows = np.arange(H)
    weight = np.clip((look.neck + 16 - rows) / 22, 0, 1)
    source = np.clip(rows - np.rint(dy * weight).astype(int), 0, H - 1)[:, None]
    # The border column fills the gap that a sliding row leaves behind.
    column = np.clip(np.arange(W) - np.rint(dx * weight).astype(int)[:, None], 0, W - 1)
    return image[source, column], mask[source, column]


# ----------------------------------------------------------------------
# Face
# ----------------------------------------------------------------------
#: face: (inner brow, outer brow, open eye rows removed, mouth)
FACES = {
    "calm": (0, 0, 0, ""), "angry": (2, -1, 1, "clench"), "grin": (2, -2, 1, "grin"),
    "pain": (1, 1, 2, "clench"), "scream": (-2, 1, -1, "open"), "shout": (2, -1, 0, "shout"),
    "scared": (-2, 1, -1, "open"), "dazed": (-1, 0, 0, "slack"), "dizzy": (-1, 1, 0, "wave"),
    "worried": (-2, 1, 0, "sad"), "sick": (-1, 1, 1, "wave"), "tired": (-1, 1, 2, "sad"),
    "smitten": (-1, -1, 0, "smile"), "smile": (0, 0, 0, "smile"), "frozen": (-1, 0, -1, "open"),
    "dead": (0, 0, 9, "slack"),
}


def _mouth(canvas, look, shape, clock) -> None:
    if not shape:
        return
    x0, x1, y = look.mouth
    cloth = look.masked
    dark = (38, 12, 16) if cloth else (46, 16, 22)
    throat = (24, 6, 10) if cloth else (122, 30, 36)
    lip = (150, 78, 56) if cloth else (176, 92, 78)
    teeth = (232, 224, 204)
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2 + {"grin": 3, "shout": 1}.get(shape, 0)
    for x in range(math.floor(mid - half), math.ceil(mid + half) + 1):
        u = (x - mid) / half                    # -1..1 across the mouth
        bend = u * u
        if shape in ("grin", "smile"):
            rise = 5.0 if shape == "grin" else 1.6
            row = round(y + 1 - rise * bend + (0 if shape == "smile" else 0.9 * u))
            _dot(canvas, x, row, dark)
            if shape == "grin" and abs(u) < 0.86 and not cloth:
                _dot(canvas, x, row + 1, teeth if x % 3 else (170, 156, 140))
                thick = 2 if abs(u) < 0.6 else 1
                if thick == 2:
                    _dot(canvas, x, row + 2, (206, 194, 172) if x % 3 else (150, 136, 122))
                _dot(canvas, x, row + 1 + thick, dark)
            elif abs(u) < 0.8:
                _dot(canvas, x, row + 1, lip)
        elif shape == "clench":
            if cloth:
                _dot(canvas, x, round(y + 1.4 * bend), dark)
                continue
            _dot(canvas, x, y - 1, dark)
            if abs(u) < 0.92:
                _dot(canvas, x, y, teeth if x % 2 else (178, 164, 148))
            _dot(canvas, x, y + 1, dark)
        elif shape in ("open", "shout", "slack"):
            tall = {"open": 3.2, "shout": 4.2, "slack": 1.8}[shape]
            if shape == "slack":
                u *= 1.35
            if abs(u) > 1:
                continue
            reach = round(tall * math.sqrt(1 - u * u))
            for row in range(-reach // 2, reach + 1):
                color = throat if abs(u) < 0.8 and row < reach else dark
                if row == -reach // 2 and shape == "shout" and not cloth and abs(u) < 0.8:
                    color = teeth
                _dot(canvas, x, y + row, color)
        elif shape == "sad":
            _dot(canvas, x, round(y - 1 + 2.4 * bend), dark)
            if abs(u) < 0.6:
                _dot(canvas, x, round(y + 2.4 * bend), lip)
        elif shape == "wave":
            _dot(canvas, x, round(y + 1.1 * math.sin(u * 5 + clock * 2.5)), dark)


def _eyes(canvas, parts, look, mood, effects, face) -> None:
    clock = mood.clock
    _inner, _outer, shut, _shape = FACES[face]
    if mood.blink and face not in ("scared", "scream", "dazed"):
        shut = 9
    glow = None
    if "mind_vision" in effects:
        glow = (96, 240, 236)
    elif "kai" in effects:
        glow = (255, 60, 40)
    for side, (x0, x1, y0, y1) in enumerate(look.eyes):
        rows = y1 - y0 + 1
        cut = min(rows, max(0, shut))
        skin = np.median(parts["image"][y0 - 4:y0 - 1, x0:x1 + 1], axis=(0, 1)) * 0.86
        if shut < 0:                                        # wide open
            y0 -= 1
            canvas[y0, x0:x1 + 1] = look.white
            canvas[y0 - 1, x0:x1 + 1] = (34, 16, 26)
        canvas[y0:y1 + 1, x0:x1 + 1] = look.white
        canvas[y0, x0:x1 + 1] *= 0.74 if shut >= 0 else 1.0
        gx, gy = mood.gaze
        if face == "dizzy" and side:
            gx, gy = -gx, -gy
        px = int(np.clip(look.pupils[side] + gx, x0, x1 - 2))
        top = y0 + (1 if shut < 0 else 0)
        for y in range(top, y1 + 1):
            if not top <= y - gy <= y1 + 1:
                continue
            canvas[y, px:px + 3] = look.iris if glow is None else glow
        cy = int(np.clip((top + y1 + 1) // 2 + gy, top, y1))
        if glow is None:
            canvas[cy, px + 1] = (18, 8, 14)
            canvas[max(top, cy - 1), px] = (255, 255, 255)
        else:
            canvas[top:y1 + 1, x0:x1 + 1] = canvas[top:y1 + 1, x0:x1 + 1] * 0.45 \
                + np.array(glow, np.float32) * 0.55
            canvas[cy, px + 1] = (255, 255, 255)
        if face == "dazed":
            # A turning spiral instead of the pupil.
            canvas[y0:y1 + 1, x0:x1 + 1] = look.white
            middle = (x0 + x1) / 2
            for step in range(9):
                angle = step * 0.85 + clock * 6
                _dot(canvas, round(middle + (0.4 + step * 0.36) * math.cos(angle)),
                     round((y0 + y1) / 2 + (0.2 + step * 0.17) * math.sin(angle)), (40, 24, 40))
        elif face == "smitten":
            beat = clock % 0.8 < 0.4
            _stamp(canvas, (x0 + x1) // 2 - 2, y0, ("h h h" if beat else " h h ", "hhhhh",
                                                    " hhh ", "  h  "),
                   {"h": (240, 60, 130)})
        elif face == "dead":
            canvas[y0:y1 + 1, x0:x1 + 1] = skin
        if "blind" in effects:
            canvas[y0:y1 + 1, x0:x1 + 1] = (196, 200, 208)
            canvas[cy, px:px + 3] = (160, 166, 180)
        if cut and face not in ("dead", "dazed"):
            canvas[y0:y0 + cut, x0:x1 + 1] = skin
            line = min(y1, y0 + cut)
            canvas[line if cut < rows else y1, x0:x1 + 1] = (44, 22, 30)


def _brows(canvas, parts, look, face) -> None:
    inner, outer, _shut, _mouth_shape = FACES[face]
    for side, ((x0, x1, y0, _y1), (hair, box)) in enumerate(zip(look.brows, parts["brows"])):
        rows, columns = np.nonzero(hair)
        for row, column in zip(rows, columns):
            along = column / max(1, x1 - x0)            # 0 left .. 1 right
            near = along if side == 0 else 1 - along    # 1 beside the nose
            _dot(canvas, x0 + column, y0 + row + round(outer + (inner - outer) * near),
                 box[row, column])


# ----------------------------------------------------------------------
# Wounds, hair, effects on the figure
# ----------------------------------------------------------------------
_SCRATCHES = (  # dx, dy from the nose bridge, length, slant
    (-15, 6, 9, 0.55), (-12, 5, 9, 0.55), (-9, 5, 8, 0.55), (9, 8, 9, -0.7),
    (12, 7, 7, -0.7), (-4, -13, 8, 0.9), (6, 20, 7, 0.4), (-13, 21, 6, -0.5))


def _wounds(canvas, parts, look, ratio, bleeding, clock) -> None:
    face = parts["face"]
    cx, cy = look.nose, look.eyes[0][2] + 4
    if ratio < 0.5:
        for dx, dy, length, slant in _SCRATCHES:
            x, y = cx + dx, cy + dy
            _line(canvas, x + 1, y, x + 1 + length * slant, y + length, (92, 28, 30), face, 0.45)
            _line(canvas, x, y, x + length * slant, y + length, (178, 34, 36), face, 0.9)
    if ratio < 0.25:
        # Blood from the hairline over brow and cheek, a cut lip, smears.
        smear = _noise(5, 7) > 0.66
        rows = np.arange(H)[:, None]
        _tint(canvas, face & smear & (rows < cy + 24), (132, 14, 20), 0.55)
        for dx, reach, width in ((-14, 34, 2), (-9, 17, 1), (10, 27, 2), (4, 12, 1),
                                 (15, 40, 1)):
            x = cx + dx
            column = np.nonzero(face[:, int(np.clip(x, 0, W - 1))])[0]
            if not len(column):
                continue
            start = column[0]
            for i in range(reach):
                wobble = round(1.2 * math.sin(i * 0.33 + dx))
                for w in range(width if i < reach - 3 else 1):
                    if start + i < H and 0 <= x + w + wobble < W and face[start + i,
                                                                          x + w + wobble]:
                        _dot(canvas, x + w + wobble, start + i,
                             (164, 16, 22) if w == 0 else (112, 8, 16), 0.95)
        if not look.masked:
            x = look.mouth[1] - 2
            for i in range(9):
                _dot(canvas, x, look.mouth[2] + 2 + i, (158, 14, 22))
    if bleeding:
        # Fresh drops keep running down.
        for index, dx in enumerate((-12, 3, 13)):
            x = cx + dx
            run = (clock * 13 + index * 17) % 46
            for i in range(int(run)):
                y = look.hairline + 6 + i
                if y < H and face[y, x]:
                    _dot(canvas, x, y, (150, 12, 20), 0.85)
            y = int(look.hairline + 6 + run)
            for ox, oy in ((0, 0), (0, 1), (1, 1), (0, 2)):
                if y + oy < H and face[min(H - 1, y + oy), min(W - 1, x + ox)]:
                    _dot(canvas, x + ox, y + oy, (214, 26, 34))


def _messy(canvas, parts, look, kind, clock) -> np.ndarray:
    """Strands out of place; returns the pixels added around the head."""
    extra = np.zeros((H, W), bool)
    rng = random.Random(3)
    dark = tuple(c * 0.62 for c in look.hair)
    face, crest = parts["face"], parts["crest"]
    sway = math.sin(clock * 1.7)
    if kind == "harcos":
        for x in range(look.crown[0], look.crown[1], 4):
            length, lean = rng.randint(4, 9), rng.uniform(-0.9, 0.9)
            for i in range(length):
                px, py = round(x + lean * i + sway * i / 9), int(crest[x]) + 2 - i
                if 0 <= px < W - 1 and 0 <= py < H:
                    for w in range(2 if i < length * 0.6 else 1):
                        _dot(canvas, px + w, py, (96, 80, 82) if w and i < 5 else look.hair)
                        extra[py, px + w] = True
    # Locks falling over the forehead and beside the eyes.
    columns = np.nonzero(face.any(0))[0]
    for index in range(7):
        x = int(columns[0] + 3 + (columns[-1] - columns[0] - 6) * (index + rng.random() * 0.5) / 7)
        top = int(np.argmax(face[:, x]))
        length, lean = rng.randint(9, 19), rng.uniform(-0.45, 0.45)
        for i in range(-1, length):
            px = round(x + lean * i + 1.6 * math.sin(i * 0.4 + index) + sway * i / 16)
            if 0 <= px < W - 1 and top + i < H:
                _dot(canvas, px, top + i, look.hair)
                if i < length * 0.7:
                    _dot(canvas, px + 1, top + i, dark)
                if i < length * 0.35:
                    _dot(canvas, px - 1, top + i, look.hair)
    return extra


def _figure_effects(canvas, parts, look, kind, mood, effects) -> None:
    """Everything that colours skin and cloth."""
    clock, face, figure = mood.clock, parts["face"], parts["figure"]
    head = figure & (np.arange(H)[:, None] < look.neck + 6)
    cx, cy = look.nose, look.eyes[0][2] + 4
    if "weaken" in effects or "slow" in effects:
        grey = canvas[figure].mean(1, keepdims=True)
        canvas[figure] = canvas[figure] * 0.45 + grey * 0.55
        for x0, x1, _y0, y1 in look.eyes:
            _shade(canvas, _box(x0, x1, y1 + 1, y1 + 3), (0.62, 0.55, 0.72))
    if "slow" in effects:
        _tint(canvas, figure, (92, 128, 190), 0.30)
    if "chill" in effects:          # blue with cold, rime creeps up from below
        _tint(canvas, figure, (120, 176, 226), 0.42 + 0.06 * math.sin(clock * 5))
        rime = figure & (_noise(21, 4) > 0.62) & (np.arange(H)[:, None] > look.neck - 4)
        _tint(canvas, rime, (236, 248, 255), 0.75)
    if "terror" in effects:
        _tint(canvas, face, (226, 222, 236), 0.42)
        for index, (dx, dy) in enumerate(((-16, -16), (15, -13), (18, 2))):
            slide = (clock * 9 + index * 5) % 14
            _stamp(canvas, cx + dx, round(cy + dy + slide), (" w ", "wbw", " b "),
                   {"w": (226, 244, 255), "b": (120, 184, 226)})
    if "poison" in effects:
        pulse = 0.50 + 0.08 * math.sin(clock * 4)
        _tint(canvas, face, (72, 170, 52), pulse)
        _tint(canvas, figure & ~face, (70, 150, 60), 0.28)
        blotch = face & (_noise(9, 5) > 0.70)
        _tint(canvas, blotch, (36, 96, 34), 0.55)
        x = look.mouth[0] + 2
        for i in range(6 + int(2 * math.sin(clock * 3))):       # drool
            _dot(canvas, x, look.mouth[2] + 2 + i, (150, 220, 90), 0.9)
    if "corrosion" in effects:
        rng = random.Random(8)
        for x in range(look.crown[0] + 1, look.crown[1]):
            # A slimy cap that ends in slow, thick drips.
            top = int(parts["crest"][x])
            for i in range(4 + round(1.5 * math.sin(x * 0.5))):
                _dot(canvas, x, top + i, (150, 200, 54) if i else (208, 240, 116), 0.9)
        x = look.crown[0] + 3
        while x < look.crown[1] - 3:
            top, wide = int(parts["crest"][x]), rng.randint(1, 3)
            reach = rng.randint(10, 44) * (0.86 + 0.14 * math.sin(clock * 1.3 + x))
            for i in range(int(reach)):
                broad = wide if i < 5 or i > reach - 4 else max(1, wide - 1)
                for w in range(broad):
                    if top + i < H and x + w < W:
                        _dot(canvas, x + w, top + i, (200, 236, 104) if w == 0 and i % 7 < 4
                             else (128, 182, 44), 0.88)
            x += rng.randint(5, 10)
    if "charm" in effects:
        for x0, x1, _y0, y1 in look.eyes:
            _tint(canvas, face & _box(x0 - 1, x1 + 1, y1 + 5, y1 + 10), (244, 96, 134), 0.42)
    if "battle_cry" in effects:
        _tint(canvas, face, (220, 70, 40), 0.22)
        for x0, x1, _y0, y1 in look.eyes:                       # war paint
            for i in range(2):
                _line(canvas, x0, y1 + 4 + i * 3, x1, y1 + 5 + i * 3, (196, 38, 30), face)
    if "cripple" in effects:
        # A bandage round the head, a red spot soaking through.
        top = look.hairline + 3
        rows, columns = np.nonzero(face)
        for x in range(columns.min(), columns.max() + 1):
            for i in range(6):
                y = top + i + round((x - cx) * -0.10)
                if face[y, x]:
                    canvas[y, x] = (214, 204, 180) if i not in (0, 5) and (x + i * 3) % 9 \
                        else (164, 152, 130)
        _tint(canvas, _disc(cx - 10, top + 4, 3), (168, 26, 28), 0.8)
    if "hex" in effects:
        _tint(canvas, figure, (112, 44, 168), 0.34)
    if "armor_break" in effects:
        # Jagged splits run down the chest, bright on one edge.
        for index, start in enumerate((cx - 24, cx - 2, cx + 22)):
            x = start
            for i in range(34):
                y = look.top + VIEW - 34 + i
                x += (1, 1, -1, 1, -1, -1, 0)[(i + index * 3) % 7]
                if y < H and 0 < x < W - 2 and figure[y, x]:
                    _dot(canvas, x, y, (18, 12, 12))
                    _dot(canvas, x + 1, y, (236, 172, 108), 0.8)
    if "herb_armor" in effects or "bark" in effects:
        bark = figure & (np.arange(H)[:, None] + 26 * _noise(6, 7) > look.neck + 12)
        grain = (_noise(12, 5) * 5).astype(int) % 2 == 0
        _tint(canvas, bark, (120, 88, 52), 0.66)
        _tint(canvas, bark & grain, (70, 48, 28), 0.5)
        rim = head & ~face & (_noise(4, 6) > 0.56)
        _tint(canvas, rim, (126, 94, 56), 0.75)
    if "marked" in effects:
        y = look.hairline + 8
        turn = clock * 1.2
        for step in range(28):
            angle = step * math.tau / 28
            _dot(canvas, round(cx - 4 + 6 * math.cos(angle)), round(y + 6 * math.sin(angle)),
                 (255, 70, 30) if (step + int(turn * 4)) % 7 else (255, 220, 130))
        for dx, dy in ((0, 0), (0, -7), (0, 7), (-7, 0), (7, 0), (0, -8), (0, 8), (-8, 0), (8, 0)):
            _dot(canvas, cx - 4 + dx, y + dy, (255, 60, 30))
    if "sniper_mark" in effects:                                # crosshair on the heart
        x, y, red = cx + 2, look.top + VIEW - 17, (255, 74, 58)
        for step in range(40):
            angle = step * math.tau / 40
            _dot(canvas, round(x + 9 * math.cos(angle)), round(y + 9 * math.sin(angle)), red)
        for i in range(4, 13):
            for dx, dy in ((i, 0), (-i, 0), (0, i), (0, -i)):
                _dot(canvas, x + dx, y + dy, red)
    if "soul_mark" in effects:
        glow = 0.75 + 0.25 * math.sin(clock * 4)
        _stamp(canvas, cx - 7, look.hairline + 3,
               ("   s   ", " ssSss ", "ss S ss", "s SSS s", "ss S ss", " ssSss ", "   s   "),
               {"s": (150 * glow, 60, 200 * glow), "S": (240, 190, 255)})
    if "death_mark" in effects:
        pulse = 0.65 + 0.35 * math.sin(clock * 5)
        color = (232 * pulse + 20, 40, 80)
        _stamp(canvas, cx - 7, look.hairline + 4,
               (" sssss ", "sssssss", "s  s  s", "sss sss", " sssss ", " s s s "), {"s": color})
    if "blind" in effects:
        band = face & _box(0, W - 1, look.eyes[0][2] - 5, look.eyes[0][3] + 4)
        _shade(canvas, band, (0.46, 0.46, 0.56))
    if mood.wet:
        share = min(1.0, mood.wet / 1.5)
        _shade(canvas, head, 1 - 0.22 * share * np.array((1.2, 0.9, 0.5)))
        for index in range(16):                 # running streaks that catch the light
            x = int(look.crown[0] + 2 + index * (look.crown[1] - look.crown[0] - 4) / 15)
            start = int(parts["crest"][x]) + 3 + index * 23 % 40
            for i in range(9 + index * 7 % 13):
                px = x + round(math.sin((start + i) * 0.21 + index))
                if start + i < look.neck + 8 and figure[start + i, px]:
                    _dot(canvas, px, start + i, (214, 238, 255), 0.55 * share)
                    _dot(canvas, px + 1, start + i, (40, 66, 104), 0.35 * share)
        for index in range(11):
            x = int(look.crown[0] + 3 + (index * 37) % (look.crown[1] - look.crown[0] - 6))
            y = parts["crest"][x] + (clock * (17 + index % 4 * 5) + index * 23) % 86
            _stamp(canvas, x, round(y), ("w", "b", "b"),
                   {"w": (236, 248, 255), "b": (112, 178, 230)})
    if mood.healed:
        _tint(canvas, figure, (130, 255, 140), 0.22 * mood.healed / HEAL_SECONDS)
    if mood.hurt:
        _tint(canvas, figure, (255, 40, 30), 0.42 * mood.hurt / HURT_SECONDS)


@lru_cache(maxsize=256)
def _box(x0, x1, y0, y1) -> np.ndarray:
    mask = np.zeros((H, W), bool)
    mask[max(0, y0):y1 + 1, max(0, x0):x1 + 1] = True
    return mask


@lru_cache(maxsize=256)
def _disc(x, y, radius) -> np.ndarray:
    rows, columns = _GRID
    return (columns - x) ** 2 + (rows - y) ** 2 <= radius * radius


# ----------------------------------------------------------------------
# Behind and in front of the figure
# ----------------------------------------------------------------------
def _outline(mask, width) -> np.ndarray:
    grown = mask
    for _ in range(width):
        grown = grown | np.roll(grown, 1, 0) | np.roll(grown, -1, 0) \
            | np.roll(grown, 1, 1) | np.roll(grown, -1, 1)
    return grown & ~mask


def _behind(canvas, mask, look, mood, effects) -> None:
    clock = mood.clock
    for key, color, width in (("kai", (235, 44, 30), 5), ("bless", (255, 226, 130), 4),
                              ("enchant", (240, 176, 84), 3), ("death_mark", (150, 16, 56), 4),
                              ("mind_vision", (70, 210, 206), 3), ("herb_heal", (96, 220, 90), 3),
                              ("poison_ward", (120, 220, 110), 2), ("charm", (255, 96, 170), 5),
                              ("hex", (168, 84, 220), 4), ("soul_mark", (186, 92, 226), 3)):
        if key in effects:
            for ring in range(width, 0, -1):
                power = (0.75 - 0.12 * ring) * (0.75 + 0.25 * math.sin(clock * 5 + ring))
                _tint(canvas, _outline(mask, ring), color, max(0.0, power))
    if "haste" in effects:
        for index in range(12):
            y = 14 + index * 10
            x = W - (clock * 190 + index * 47) % (W + 50)
            _line(canvas, x, y, x + 24, y, (255, 214, 130), None, 0.75)
    if "bless" in effects:
        centre, bob = look.nose - 2, round(math.sin(clock * 2))
        top = int(look.top + 4 + bob)
        for step in range(60):
            angle = step * math.tau / 60
            _dot(canvas, round(centre + 20 * math.cos(angle)), round(top + 4 * math.sin(angle)),
                 (255, 240, 170) if math.sin(angle) < 0.3 else (232, 190, 80))


def _flames(canvas, parts, look, clock, dx) -> None:
    """The hair (or the hood) burns: tongues of fire along the crest."""
    crest = parts["crest"]
    for x in range(look.crown[0], look.crown[1] + 1):
        u = (x - look.crown[0]) / (look.crown[1] - look.crown[0])
        wave = (math.sin(x * 0.62 + clock * 9) + math.sin(x * 0.27 - clock * 13)
                + 0.7 * math.sin(x * 1.31 + clock * 17)) / 2.7
        tall = (13 + 11 * wave) * (0.45 + 1.1 * math.sqrt(max(0.0, u * (1 - u)) * 4) * 0.6)
        base = int(crest[x]) + 9 + round(3 * math.sin(x * 0.8 + clock * 7))
        full = tall + 9
        for i in range(int(full)):
            heat = 1 - i / full
            color = ((255, 246, 176) if heat > 0.78 else (255, 200, 64) if heat > 0.55
                     else (246, 128, 32) if heat > 0.28 else (198, 52, 22))
            _dot(canvas, x + dx, base - i, color, 0.95 if heat > 0.2 else 0.75)
    for index in range(9):                      # sparks
        life = (clock * 0.9 + index * 0.137) % 1
        x = look.crown[0] + (index * 29) % 56 + 4 * math.sin(clock * 6 + index)
        _dot(canvas, x + dx, look.top + 40 - life * 46, (255, 214, 96), 1 - life * 0.6)


def _ice(canvas, look, clock) -> None:
    """Shut in a block of ice."""
    canvas[:] = canvas * (0.42, 0.56, 0.62) + np.array((62, 96, 116), np.float32)
    y0, y1 = look.top + 3, look.top + VIEW - 4
    rows, columns = _GRID
    # Three big facets, each one lit differently.
    left = columns < 24 + (rows - y0) * 0.16
    lid = rows < y0 + 10 - (columns - 55) * 0.05
    right = columns > 90 - (rows - y0) * 0.10
    for part, light in ((left, 26), (right, -30), (lid, 48)):
        canvas[part] = np.clip(canvas[part] + light, 0, 255)
    for ax, ay, bx, by in ((24, y0 + 10, 40, y1), (90, y0 + 10, 80, y1), (4, y0, 24, y0 + 10),
                           (105, y0, 90, y0 + 9), (24, y0 + 11, 90, y0 + 9),
                           (38, y0 + 40, 56, y0 + 62), (56, y0 + 62, 50, y0 + 82),
                           (56, y0 + 62, 74, y0 + 74), (70, y0 + 16, 62, y0 + 34)):
        _line(canvas, ax, ay, bx, by, (236, 250, 255), None, 0.75)
        _line(canvas, ax + 1, ay + 1, bx + 1, by + 1, (112, 168, 204), None, 0.5)
    frost = _noise(33, 5) + 0.9 * np.maximum(
        np.abs(columns - 55) / 51.0, np.abs(rows - (y0 + y1) / 2) / 49.0) ** 3
    canvas[frost > 1.15] = (232, 246, 255)
    band = (columns + rows * 0.7 - (clock * 46) % 330 + 60)
    canvas[(band > 0) & (band < 6)] += 34
    for index in range(4):
        if (clock * 1.3 + index * 0.31) % 1 < 0.22:
            x, y = (18, 84, 66, 30)[index], y0 + (16, 30, 84, 70)[index]
            _stamp(canvas, x, y, ("  w  ", "  w  ", "wwwww", "  w  ", "  w  "),
                   {"w": (255, 255, 255)})


def _rejoice(canvas, look, mood) -> None:
    """Behind the hero: a wave of light, and golden rays for a new level."""
    left = max(mood.joy / JOY_SECONDS, mood.proud / PROUD_SECONDS)
    ys, xs = _GRID
    cx, cy = look.nose, look.top + 46
    dx, dy = xs - cx, ys - cy
    far = np.hypot(dx, dy)
    wave = (1.0 - left) * 96.0
    ring = np.clip(1.0 - np.abs(far - wave) / 9.0, 0.0, 1.0) * left
    light = np.clip(1.0 - far / 74.0, 0.0, 1.0) * 0.55 * left
    if mood.proud:
        turn = np.arctan2(dy, dx) + mood.clock * 0.7
        light = np.maximum(light, (np.sin(turn * 12) > 0.15) * 0.62 * min(1.0, 2.2 * left))
    power = np.clip(np.maximum(ring, light), 0.0, 1.0)[:, :, None]
    canvas[:] = canvas * (1.0 - power) + np.array(mood.glow) * power


def _sparks(canvas, look, mood) -> None:
    """Sparks rise in front of the hero for as long as the joy lasts."""
    count = 22 if mood.proud else 12
    for index in range(count):
        speed = 34 + (index * 13) % 30
        rise = (mood.clock * speed + index * 41) % (VIEW + 10)
        x = 6 + (index * 37) % (W - 12) + 3 * math.sin(mood.clock * 3 + index)
        y = look.top + VIEW - rise
        color = (255, 250, 220) if index % 3 == 0 else mood.glow
        _dot(canvas, round(x), round(y), color)
        if index % 2 == 0:
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                _dot(canvas, round(x) + ox, round(y) + oy, mood.glow, 0.7)


_HEARTS = ((" h h ", "hwhhh", "hhhhh", " hhd ", "  d  "),
           (" hh hh ", "hwwhhhh", "hwhhhhh", "hhhhhhd", " hhhhd ", "  hhd  ", "   d   "),
           ("h h", "hhh", " d "))


_FLAKES = ((" w ", "www", " w "), ("w w", " w ", "w w"), ("  w  ", " www ", "wwwww", " www ", "  w  "))


def _snow(canvas, look, clock) -> None:
    """Numb with cold: flakes sink past the face."""
    for index in range(16):
        life = (clock * (0.30 + 0.07 * (index % 4)) + index * 0.173) % 1
        x = 6 + (index * 37) % 98 + 5 * math.sin(clock * 1.8 + index * 2.3)
        _stamp(canvas, round(x), round(look.top - 4 + life * (VIEW + 4)), _FLAKES[index % 3],
               {"w": (244, 251, 255)})


def _love(canvas, look, clock, cx) -> None:
    """Charmed: hearts rise and sway, three circle the head, all of it beats."""
    colors = {"h": (252, 84, 156), "w": (255, 214, 232), "d": (190, 30, 104)}
    beat = max(0.0, math.sin(clock * 5.4)) ** 2
    _tint(canvas, np.ones((H, W), bool), (255, 92, 164), 0.05 + 0.10 * beat)
    for index in range(9):
        life = (clock * (0.34 + 0.05 * (index % 3)) + index * 0.137) % 1
        shape = _HEARTS[index % 3]
        x = 8 + (index * 41) % 92 + 6 * math.sin(clock * 2.6 + index * 1.9)
        _stamp(canvas, round(x), round(look.top + VIEW - 6 - life * (VIEW + 6)), shape, colors)
    for index in range(3):
        turn = clock * 2.2 + index * math.tau / 3
        if math.sin(turn) > -0.35:              # the far side is behind the head
            _stamp(canvas, round(cx + 32 * math.cos(turn)) - 3,
                   round(look.eyes[0][2] - 26 + 6 * math.sin(turn) - 2 * beat), _HEARTS[1], colors)


def _front(canvas, mask, parts, look, mood, effects, barrier) -> None:
    clock, dx = mood.clock, mood.head[0]
    top, cx = look.top, look.nose + dx
    if "burn" in effects:
        _flames(canvas, parts, look, clock, dx)
    if "root" in effects:
        for index in range(7):
            x = 8 + index * 15
            for i in range(30 + (index * 11) % 18):
                y = top + VIEW - i
                px = round(x + 4 * math.sin(i * 0.23 + index * 1.7) + math.sin(clock + index) * i
                           / 40)
                _dot(canvas, px, y, (74, 54, 30))
                _dot(canvas, px + 1, y, (120, 90, 50))
                if i % 9 == 4:
                    side = 2 if (i // 9 + index) % 2 else -3
                    _stamp(canvas, px + side, y, ("gg", "Gg"),
                           {"g": (98, 168, 62), "G": (56, 110, 40)})
    if "poison" in effects:
        for index in range(7):
            life = (clock * 0.45 + index * 0.19) % 1
            x = 14 + (index * 31) % 82 + 2 * math.sin(clock * 3 + index)
            y = top + VIEW - 6 - life * 84
            size = 1 + index % 3
            for step in range(10):
                angle = step * math.tau / 10
                _dot(canvas, round(x + size * math.cos(angle)), round(y + size * math.sin(angle)),
                     (142, 220, 84), 0.9 * (1 - life * 0.6))
            _dot(canvas, x - 1, y - 1, (226, 255, 190), 1 - life)
    if "stun" in effects:
        for index in range(4):
            angle = clock * 4 + index * math.tau / 4
            x, y = cx + 25 * math.cos(angle), top + 12 + 5 * math.sin(angle)
            _stamp(canvas, round(x) - 2, round(y) - 2,
                   ("  y  ", " yYy ", "yYYYy", " yYy ", " y y "),
                   {"y": (240, 196, 60), "Y": (255, 244, 170)})
    if "confusion" in effects:
        for arm in range(3):
            for step in range(16):
                angle = clock * 3 + arm * math.tau / 3 + step * 0.17
                _dot(canvas, round(cx + (30 + step * 0.6) * math.cos(angle)),
                     round(top + 40 + (26 + step * 0.4) * math.sin(angle)),
                     (206, 156, 255), 0.35 + step / 24)
        _stamp(canvas, cx + 20, top + 6 + round(2 * math.sin(clock * 4)),
               (" qqq ", "q   q", "   q ", "  q  ", "     ", "  q  "), {"q": (232, 206, 255)})
    if "blind" in effects:
        rows, columns = _GRID
        fog = np.sin(columns * 0.09 + clock) + np.sin(rows * 0.13 - clock * 0.8) \
            + np.sin((columns + rows) * 0.05 + clock * 1.7)
        far = np.hypot(columns - cx, rows - top - 50) / 58
        dark = np.clip(far * 0.75 + fog * 0.10, 0.08, 0.86)[:, :, None]
        canvas[:] = canvas * (1 - dark) + np.array((14, 14, 22), np.float32) * dark
    if "charm" in effects:
        _love(canvas, look, clock, cx)
    if "herb_heal" in effects or mood.healed:
        heart, color = (" h ", "hhh", " h "), (140, 250, 130)
        for index in range(6):
            life = (clock * 0.5 + index * 0.17) % 1
            x = 12 + (index * 37) % 86 + 3 * math.sin(clock * 2 + index)
            _stamp(canvas, round(x), round(top + 88 - life * 76), heart, {"h": color})
    if "levitate" in effects:
        for index in range(8):
            life = (clock * 0.6 + index * 0.125) % 1
            x = 8 + (index * 41) % 94
            _line(canvas, x, top + VIEW - life * 60, x, top + VIEW - 8 - life * 60,
                  (208, 186, 248), None, 1 - life)
    if "enchant" in effects or "battle_cry" in effects:
        for index in range(7):
            life = (clock * 0.8 + index * 0.143) % 1
            x, y = 10 + (index * 53) % 90, top + 94 - life * 88
            if (clock * 5 + index) % 2 < 1.4:
                _stamp(canvas, round(x), round(y), (" e ", "eEe", " e "),
                       {"e": (240, 170, 70), "E": (255, 246, 200)})
    if "poison_ward" in effects:
        for index in range(5):
            angle = clock * 1.1 + index * math.tau / 5
            _stamp(canvas, round(cx + 40 * math.cos(angle)) - 1,
                   round(top + 52 + 42 * math.sin(angle)) - 1, (" ll", "lLl", "ll "),
                   {"l": (110, 210, 100), "L": (206, 255, 180)})
    if "mind_vision" in effects:
        for x0, x1, y0, _y1 in look.eyes:
            for i in range(int(8 + 3 * math.sin(clock * 6))):
                _dot(canvas, (x0 + x1) // 2 + dx + round(math.sin(i * 0.7 + clock * 5)), y0 - 3 - i,
                     (110, 240, 236), 0.75 - i * 0.05)
    if "time_bubble" in effects:
        rows, columns = _GRID
        far = np.hypot(columns - 55, rows - top - 51)
        canvas[far < 47] = canvas[far < 47] * 0.86 + np.array((240, 226, 70), np.float32) * 0.14
        canvas[(far > 46) & (far < 49)] = (250, 236, 110)
        for hour in range(12):
            angle = hour * math.tau / 12
            _dot(canvas, round(55 + 43 * math.cos(angle)), round(top + 51 + 43 * math.sin(angle)),
                 (255, 250, 190))
        angle = clock * 0.5
        _line(canvas, 55 + 30 * math.cos(angle), top + 51 + 30 * math.sin(angle),
              55 + 44 * math.cos(angle), top + 51 + 44 * math.sin(angle), (255, 250, 200))
    if "shield" in effects or barrier:
        rows, columns = _GRID
        far = np.hypot((columns - 55) / 49.0, (rows - top - 51) / 49.0)
        cells = ((columns + (rows // 6 % 2) * 5) % 10 == 0) | (rows % 6 == 0)
        color = np.array((120, 206, 244), np.float32)
        rim = (far > 0.93) & (far < 1.0)
        canvas[rim] = canvas[rim] * 0.25 + color * 0.75
        glint = cells & (far < 0.93) & (far > 0.62 + 0.1 * math.sin(clock * 3))
        canvas[glint] = canvas[glint] * 0.62 + color * 0.38


# ----------------------------------------------------------------------
# Death: ash, then the skull
# ----------------------------------------------------------------------
SKULL_W, SKULL_H = 62, 72


@lru_cache(maxsize=1)
def _skull() -> tuple[np.ndarray, np.ndarray]:
    """A head-sized skull, lit from the upper left: ``(colours, mask)``."""
    y, x = np.mgrid[0:SKULL_H, 0:SKULL_W].astype(float)
    x = np.abs(x - 30.5)                                    # both halves alike
    side = np.sign(np.mgrid[0:SKULL_H, 0:SKULL_W][1] - 30.5)

    def oval(cx, cy, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2

    brain = oval(0, 25, 30.5, 25)
    cheek = oval(17, 41, 10, 9)
    upper = (x < 16.5 - (y - 44) * 0.16) & (y > 38) & (y < 56)
    jaw = (x < 20 - np.maximum(0, y - 58) ** 2 * 0.075) & (y > 53) & (y < 71.5)
    hinge = (x > 15) & (x < 22 - (y - 46) * 0.12) & (y > 44) & (y < 62)
    shape = (brain < 1) | (cheek < 1) | upper | jaw | hinge
    # Light by the bend of the dome, then in five flat tones like the portraits.
    signed = x * side
    light = 0.80 - 0.0125 * (signed + 12) - 0.011 * (y - 14)
    light += 0.20 * np.exp(-(((signed + 9) / 11) ** 2 + ((y - 12) / 8) ** 2))
    light -= 0.30 * np.clip(brain - 0.62, 0, 1) * (y < 44)
    light += 0.16 * np.exp(-oval(15, 29.5, 11, 2.6)) + 0.18 * np.exp(-oval(19, 43, 6, 2.6))
    light -= 0.34 * np.exp(-oval(25, 34, 5, 7)) + 0.30 * np.exp(-oval(14, 51, 4, 5))
    light -= 0.20 * (y > 56) * np.clip((y - 56) / 15, 0, 1)
    light += 0.07 * (_noise(41, 5)[:SKULL_H, :SKULL_W] - 0.5)
    tones = np.array(((62, 48, 46), (112, 92, 78), (160, 140, 112), (204, 188, 154),
                      (234, 224, 196)), np.float32)
    image = tones[np.clip((light * 5.2).astype(int), 0, 4)]
    # Sockets, nose and the gap between the jaws.
    eye = oval(13.2, 34 + 0 * x, 9.2, 7.6) + 0.10 * ((y - 34) / 7.6) * ((x - 13.2) / 9.2) * -6
    rim, hole = eye < 1.28, eye < 1.0
    nose = (x < 1.0 + (y - 40) * 0.52) & (y > 40) & (y < 49.5) & ~((x < 1) & (y > 47))
    gap = (np.abs(y - 58.5 - x * x * 0.004) < 1.3) & (x < 16)
    image[rim & shape] = (92, 74, 66)
    image[hole] = (14, 8, 12)
    image[hole & (y > 37) & (signed * np.sign(side) < 14)] = (30, 18, 22)
    image[nose] = (20, 12, 16)
    # Teeth: two rows with dark gaps.
    for top, bottom, reach in ((51.5, 57.2, 14.5), (59.8, 64.5, 13)):
        row = (y > top) & (y < bottom) & (x < reach)
        image[row] = (226, 214, 180)
        image[row & (y > bottom - 1.6)] = (188, 170, 134)
        image[row & ((x + 0.5).astype(int) % 4 == 3)] = (70, 52, 48)
        image[(np.abs(y - (top if top < 55 else bottom)) < 0.8) & (x < reach)] = (132, 112, 92)
    image[gap] = (18, 10, 14)
    # A crack over the left temple.
    for cx, cy in ((12, 4), (12, 5), (13, 6), (14, 7), (14, 8), (13, 9), (14, 10), (15, 11),
                   (16, 12), (16, 13), (12, 10), (11, 11), (17, 14), (17, 15)):
        image[cy, cx] = (70, 52, 48)
    solid = shape | hole | nose
    core = solid.copy()
    core[1:-1, 1:-1] = solid[1:-1, 1:-1] & solid[:-2, 1:-1] & solid[2:, 1:-1] \
        & solid[1:-1, :-2] & solid[1:-1, 2:]
    core[0] = core[-1] = core[:, 0] = core[:, -1] = False
    image[solid & ~core] = (26, 18, 22)
    return image, solid


DEATH_ASH = 2.6                 # seconds until only the skull is left


def _dying(canvas, back, mask, look, time) -> np.ndarray:
    """The figure greys out, crumbles from below, a skull sinks to the bottom."""
    share = min(1.0, time / DEATH_ASH)
    out = back * (0.62 - 0.22 * share)
    grey = canvas.mean(2, keepdims=True) * np.array((0.82, 0.80, 0.78), np.float32) + 14
    ash = canvas * (1 - min(1.0, share * 2.4)) + grey * min(1.0, share * 2.4)
    rows, columns = _GRID
    height = (look.top + VIEW - rows) / VIEW            # 0 below, 1 on top
    side = np.abs(columns - look.nose) / 60
    order = 0.62 * height + 0.38 * _noise(17, 8) - 0.18 * side + 0.12
    front = share * 1.25 - 0.12
    stay = mask & (order > front)
    out[stay] = ash[stay]
    glow = stay & (order < front + 0.035) & (share > 0.05)
    out[glow] = out[glow] * 0.35 + np.array((226, 120, 58), np.float32) * 0.65
    rng = np.random.default_rng(5)                      # flakes on the wind
    for seed in range(130):
        x, y = rng.integers(8, 102), rng.integers(look.top, look.top + VIEW)
        if not mask[y, x]:
            continue
        age = (front - order[y, x]) * DEATH_ASH / 1.25
        if 0 < age < 1.3:
            _dot(out, x + age * 26 + 3 * math.sin(age * 7 + seed), y - age * 15 + 22 * age * age,
                 (170, 162, 154) if seed % 3 else (96, 90, 88), 1 - age / 1.3)
    if share > 0.45:
        fall = max(0.0, time - DEATH_ASH * 0.8)
        image, solid = _skull()
        ground = look.top + VIEW - SKULL_H - 2
        high = look.eyes[0][2] - 34                     # its sockets behind the eyes
        y = high + 150 * fall * fall
        if y >= ground:
            hop = fall - math.sqrt((ground - high) / 150)
            y = ground - max(0.0, 7 * math.sin(min(math.pi, hop * 9)) * (hop < 0.35))
        shown = min(1.0, (share - 0.45) / 0.3)
        x0 = int(np.clip(look.nose - SKULL_W // 2, 5, W - SKULL_W - 5))
        y0 = int(np.clip(y, 0, H - SKULL_H))
        spot = out[y0:y0 + SKULL_H, x0:x0 + SKULL_W]
        spot[solid] = spot[solid] * (1 - shown) + image[solid] * shown
        for x in range(12, 100):                        # the heap it lies on
            tall = share * (9 - 7 * ((x - look.nose) / 46) ** 2) + _noise(17, 8)[3, x]
            for i in range(int(max(0, tall))):
                _dot(out, x, look.top + VIEW - 1 - i, (112, 106, 104) if (x + i) % 3 else
                     (76, 72, 72))
    return out


# ----------------------------------------------------------------------
def paint(kind: str, mood: Mood, effects, ratio: float, barrier: bool = False) -> np.ndarray:
    """The square HUD picture, ``VIEW`` x ``VIEW`` x 3 bytes."""
    look, parts = LOOKS[kind], _parts(kind)
    face = mood.face
    canvas = parts["clean" if FACES[face][3] else "image"].copy()
    if not FACES[face][3]:
        for x0, x1, y0, y1 in look.brows:
            canvas[y0:y1 + 1, x0:x1 + 1] = parts["clean"][y0:y1 + 1, x0:x1 + 1]
    _brows(canvas, parts, look, face)
    _mouth(canvas, look, FACES[face][3], mood.clock)
    figure = parts["figure"]
    _figure_effects(canvas, parts, look, kind, mood, effects)
    _wounds(canvas, parts, look, ratio, "bleed" in effects, mood.clock)
    _eyes(canvas, parts, look, mood, effects, face)
    if ratio < 0.5:
        extra = _messy(canvas, parts, look, kind, mood.clock)
        if extra.any():
            figure = figure | extra
    if "burn" in effects:
        soot = parts["face"] & (_noise(27, 5) > 0.68)
        _shade(canvas, soot, (0.45, 0.42, 0.42))
        light = 0.16 + 0.06 * math.sin(mood.clock * 19)
        _tint(canvas, figure, (255, 150, 50), light)

    dx, dy = mood.head
    if dx:
        # The face slides a pixel more than the head: it seems to turn.
        inner = parts["face"]
        turned = np.roll(canvas, int(np.sign(dx)), axis=1)
        canvas = np.where((inner & np.roll(inner, int(np.sign(dx)), axis=1))[:, :, None],
                          turned, canvas)
    if "levitate" in effects:
        dy += round(2 * math.sin(mood.clock * 2.2)) - 2
    canvas, mask = _shift(canvas, figure, dx, dy, look)
    if face not in ("frozen", "dead") and math.sin(mood.clock * 1.9) > 0.35:
        # Breathing: the shoulders rise by one pixel.
        low = look.neck + 18
        canvas[low:H - 1], mask[low:H - 1] = canvas[low + 1:H].copy(), mask[low + 1:H].copy()

    if face == "dead":
        out = _dying(canvas, parts["back"], mask, look, mood.dying)
    else:
        out = parts["back"].copy()
        if "terror" in effects or ratio < 0.25:
            pulse = 0.5 + 0.5 * math.sin(mood.clock * 6)
            _tint(out, np.ones((H, W), bool), (96, 8, 16) if ratio < 0.25 else (60, 20, 78),
                  0.18 + 0.22 * pulse)
        if mood.joy or mood.proud:
            _rejoice(out, look, mood)
        _behind(out, mask, look, mood, effects)
        seen = 0.34 + 0.08 * math.sin(mood.clock * 2.5) if "invisible" in effects else 1.0
        out[mask] = out[mask] * (1 - seen) + canvas[mask] * seen
        if seen < 1:
            _tint(out, _outline(mask, 1), (206, 226, 240), 0.6)
        _front(out, mask, parts, look, mood, effects, barrier)
        if mood.joy or mood.proud:
            edge = _outline(mask, 1) | _outline(mask, 2)
            _tint(out, edge, mood.glow, 0.7 * max(mood.joy / JOY_SECONDS,
                                                  mood.proud / PROUD_SECONDS))
            _sparks(out, look, mood)
        if "chill" in effects:
            _snow(out, look, mood.clock)
        if "freeze" in effects:
            _ice(out, look, mood.clock)
    left = (W - VIEW) // 2
    return np.clip(out[look.top:look.top + VIEW, left:left + VIEW], 0, 255).astype(np.uint8)


class LivingPortrait:
    """The HUD's portrait: one ``Mood`` and the last painted picture."""

    def __init__(self) -> None:
        self.mood = Mood()
        self._image = None
        self._stamp = None
        self._time = None
        self._calm: dict = {}               # finished pictures of a healthy hero

    def surface(self, player, now: float, size, on_water: bool = False):
        """A pygame surface of ``size`` or ``None`` without the picture sheet."""
        import pygame
        from game.ui.portraits import _portrait_key

        kind = _portrait_key(getattr(player, "hero_class", "harcos"))
        if not available(kind):
            return None
        elapsed = 0.0 if self._time is None else now - self._time
        stamp = (kind, tuple(size), id(player))
        if self._image is not None and stamp == self._stamp and 0.0 <= elapsed < 1.0 / FPS:
            return self._image
        self._time = now
        self.mood.update(player, elapsed, on_water)
        mood, effects = self.mood, player.statuses.effects
        ratio = player.hp / max(1, player.max_hp)
        barrier = getattr(player, "barrier", 0.0) >= 1.0
        # Without wounds and effects only a few poses exist: paint each once.
        pose = None
        if not effects and not barrier and ratio >= 0.5 and mood.dying < 0.0 \
                and not (mood.wet or mood.hurt or mood.healed or mood.joy or mood.proud) \
                and mood.face != "smile":
            pose = (stamp[:2], mood.face, mood.gaze, mood.head, mood.blink > 0.0,
                    math.sin(mood.clock * 1.9) > 0.35)
            image = self._calm.get(pose)
            if image is not None:
                self._image, self._stamp = image, stamp
                return image
        picture = paint(kind, mood, effects, ratio, barrier)
        image = pygame.image.frombuffer(picture.tobytes(), (VIEW, VIEW), "RGB")
        if tuple(size) != (VIEW, VIEW):
            image = pygame.transform.scale(image, size)
        if pose is not None:
            if len(self._calm) > 96:
                self._calm.clear()
            self._calm[pose] = image
        self._image, self._stamp = image, stamp
        return image


__all__ = ["LivingPortrait", "Mood", "paint", "available", "LOOKS", "FACES", "DRAWN", "VIEW"]
