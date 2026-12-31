"""Dice and AD&D 2e inspired combat math.

Everything in this module is pure Python: no pygame, no wall clock, no global
random state.  All randomness flows through :class:`DiceRoller`, which is
seedable, so every rule here is deterministic and unit-testable.

Implemented formulas (also documented in README):

* ability modifier   ``mod(S) = floor((S - 10) / 2)``
* armor class        ``AC_eff = AC_base + armor_mod - DEX_bonus + misc``
* THAC0 hit roll     ``roll = d20 + STR_hit + PROF + MISC``
                     hit if ``roll >= THAC0 - AC_eff``  (nat 20 hit, nat 1 miss)
* ascending mode     hit if ``roll >= 20 - AC_eff`` (equivalent threshold,
                     exposed as a rules toggle)
* damage             ``max(1, dice + STR_dmg + weapon + buff)``, doubled dice on crit
* mitigation         ``max(0, floor((raw - flat_dr) * (1 - resist)))``
* saving throw       success if ``d20 + save_bonus + stat_mod >= DC``
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Dice notation
# ---------------------------------------------------------------------------

_DICE_RE = re.compile(r"^\s*(\d*)\s*[dD]\s*(\d+)\s*(?:([+-])\s*(\d+))?\s*$")
ALLOWED_SIDES = frozenset({4, 6, 8, 10, 12, 20, 100})
MAX_DICE = 40


@dataclass(frozen=True)
class Dice:
    """A parsed ``NdM + K`` dice expression."""

    count: int
    sides: int
    bonus: int = 0

    def __post_init__(self) -> None:
        if self.count < 1 or self.count > MAX_DICE:
            raise ValueError(f"dice count out of range: {self.count}")
        if self.sides not in ALLOWED_SIDES:
            raise ValueError(f"unsupported die size: d{self.sides}")

    def __str__(self) -> str:
        text = f"{self.count}d{self.sides}"
        if self.bonus > 0:
            text += f"+{self.bonus}"
        elif self.bonus < 0:
            text += f"{self.bonus}"
        return text

    def with_count(self, count: int) -> "Dice":
        return Dice(count, self.sides, self.bonus)


def parse_dice(text: str) -> Dice:
    """Parse ``"2d6+3"`` / ``"d20"`` / ``"1d8 - 1"`` into :class:`Dice`."""
    match = _DICE_RE.match(text or "")
    if not match:
        raise ValueError(f"invalid dice notation: {text!r}")
    count = int(match.group(1) or 1)
    sides = int(match.group(2))
    bonus = 0
    if match.group(3):
        bonus = int(match.group(4)) * (1 if match.group(3) == "+" else -1)
    return Dice(count, sides, bonus)


@dataclass
class Roll:
    """The concrete result of rolling a :class:`Dice` expression."""

    dice: list[int]
    sides: int
    bonus: int = 0
    label: str = ""

    @property
    def total(self) -> int:
        return sum(self.dice) + self.bonus

    def detail(self) -> str:
        faces = ", ".join(str(v) for v in self.dice)
        mod = f"{self.bonus:+d}" if self.bonus else ""
        return f"{len(self.dice)}d{self.sides}[{faces}]{mod}"


class DiceRoller:
    """Seedable RNG wrapper.  One instance per run keeps rolls reproducible."""

    def __init__(self, seed: int | None = None) -> None:
        self.seed = seed
        self._rng = random.Random(seed)
        self.history: list[Roll] = []
        self.roll_count = 0

    def die(self, sides: int) -> int:
        if sides < 2:
            raise ValueError("a die needs at least two sides")
        self.roll_count += 1
        return self._rng.randint(1, sides)

    def d20(self) -> int:
        return self.die(20)

    def roll(self, count: int, sides: int, bonus: int = 0, label: str = "") -> Roll:
        faces = [self.die(sides) for _ in range(count)]
        result = Roll(faces, sides, bonus, label)
        self.history.append(result)
        if len(self.history) > 400:
            del self.history[:200]
        return result

    def roll_dice(self, dice: Dice, label: str = "") -> Roll:
        return self.roll(dice.count, dice.sides, dice.bonus, label)

    def roll_notation(self, notation: str, label: str = "") -> Roll:
        return self.roll_dice(parse_dice(notation), label)

    def chance(self, probability: float) -> bool:
        return self._rng.random() < probability


# ---------------------------------------------------------------------------
# Ability scores
# ---------------------------------------------------------------------------

STAT_KEYS = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
STAT_NAMES = {
    "STR": "Erő",
    "DEX": "Ügyesség",
    "CON": "Állóképesség",
    "INT": "Intelligencia",
    "WIS": "Bölcsesség",
    "CHA": "Karizma",
}
DEFAULT_STATS = {key: 10 for key in STAT_KEYS}


def ability_mod(score: int) -> int:
    """``floor((S - 10) / 2)``.  16 -> +3, 14 -> +2, 10 -> 0, 8 -> -1."""
    return (int(score) - 10) // 2


def stat_mod(stats: dict[str, int], key: str) -> int:
    return ability_mod(stats.get(key, 10))


# ---------------------------------------------------------------------------
# Armor class
# ---------------------------------------------------------------------------

BASE_AC = 10


def effective_ac(base: int = BASE_AC, armor_mod: int = 0, dex_bonus: int = 0, misc: int = 0) -> int:
    """AD&D style descending AC: lower is better.  DEX and shields subtract."""
    return int(base) + int(armor_mod) - int(dex_bonus) + int(misc)


#: No armour class gets better than this.
BEST_AC = -8


def soften_ac(raw: int) -> int:
    """Below zero only every second point of armour class counts."""
    raw = int(raw)
    return raw if raw >= 0 else max(BEST_AC, -((1 - raw) // 2))


def dex_ac_bonus(dex: int) -> int:
    """Positive DEX modifier lowers (improves) AC."""
    return ability_mod(dex)


# ---------------------------------------------------------------------------
# Attack rolls
# ---------------------------------------------------------------------------

@dataclass
class AttackRoll:
    natural: int
    total: int
    threshold: int
    hit: bool
    crit: bool
    fumble: bool
    ac: int
    thac0: int
    mode: str
    parts: dict[str, int]

    def describe(self, attacker: str = "", target: str = "") -> str:
        """Plain combat line, without die notation or target numbers."""
        who = f"{attacker} -> {target}: " if attacker or target else ""
        if self.crit:
            verdict = "KRITIKUS TALÁLAT"
        elif self.fumble:
            verdict = "KRITIKUS MELLÉ"
        elif self.hit:
            verdict = "TALÁLAT"
        else:
            verdict = "MELLÉ"
        return f"{who}{verdict}"


def _d20_hit_chance(threshold: int, bonus: int, nat20_auto_hit: bool,
                    nat1_auto_miss: bool) -> float:
    """Exact hit chance over the 20 faces of a d20."""
    hits = 0
    for natural in range(1, 21):
        hit = natural + bonus >= threshold
        if natural == 20 and nat20_auto_hit:
            hit = True
        if natural == 1 and nat1_auto_miss:
            hit = False
        hits += 1 if hit else 0
    return hits / 20.0


def attack_roll(
    roller: DiceRoller,
    *,
    thac0: int,
    ac: int,
    str_hit_mod: int = 0,
    prof_bonus: int = 0,
    misc_bonus: int = 0,
    mode: str = "thac0",
    nat20_auto_hit: bool = True,
    nat1_auto_miss: bool = True,
    hit_multiplier: float = 1.0,
    evade_multiplier: float = 1.0,
) -> AttackRoll:
    """Roll a d20 attack.

    ``mode="thac0"``: hit when ``roll >= THAC0 - AC``.
    ``mode="ascending"``: classic attack-bonus mode; AC is converted with
    ``asc_ac = 20 - AC`` so the same descending AC values can be reused.
    ``hit_multiplier`` / ``evade_multiplier`` scale the hit chance (and the
    defender's dodge chance) by a factor, e.g. 1.25 for the mirror images.
    """
    if mode not in ("thac0", "ascending"):
        raise ValueError(f"unknown attack mode: {mode}")
    natural = roller.d20()
    bonus = int(str_hit_mod) + int(prof_bonus) + int(misc_bonus)
    total = natural + bonus
    threshold = int(thac0) - int(ac) if mode == "thac0" else 20 - int(ac)
    hit = total >= threshold
    crit = natural == 20
    fumble = natural == 1
    if crit and nat20_auto_hit:
        hit = True
    if fumble and nat1_auto_miss:
        hit = False
    if not crit and not fumble and (hit_multiplier != 1.0 or evade_multiplier != 1.0):
        base_p = _d20_hit_chance(threshold, bonus, nat20_auto_hit,
                                 nat1_auto_miss)
        p = min(1.0, base_p * max(0.0, float(hit_multiplier)))
        p = 1.0 - min(1.0, (1.0 - p) * max(0.0, float(evade_multiplier)))
        if hit and p < base_p:
            keep = p / base_p if base_p > 0.0 else 0.0
            if not roller.chance(keep):
                hit = False
        elif not hit and p > base_p:
            gain = (p - base_p) / (1.0 - base_p) if base_p < 1.0 else 0.0
            if roller.chance(gain):
                hit = True
    return AttackRoll(
        natural=natural,
        total=total,
        threshold=threshold,
        hit=hit,
        crit=crit,
        fumble=fumble,
        ac=int(ac),
        thac0=int(thac0),
        mode=mode,
        parts={"STR": int(str_hit_mod), "Prof": int(prof_bonus), "Misc": int(misc_bonus)},
    )


# ---------------------------------------------------------------------------
# Damage
# ---------------------------------------------------------------------------

@dataclass
class DamageRoll:
    raw: int
    final: int
    dice: Roll
    str_mod: int
    weapon_mod: int
    buff_mod: int
    flat_dr: int
    resist_pct: float
    crit: bool

    def describe(self) -> str:
        """Player-facing damage line: only the result, never the formula."""
        text = f"{self.final} sebzés"
        if self.flat_dr or self.resist_pct:
            blocked = max(0, self.raw - self.final)
            if blocked:
                text += f" ({blocked} felfogva)"
        if self.crit:
            text += " - KRITIKUS"
        return text


def roll_damage(
    roller: DiceRoller,
    dice: Dice,
    *,
    str_mod: int = 0,
    weapon_mod: int = 0,
    buff_mod: int = 0,
    crit: bool = False,
    crit_multiplier: int = 2,
    flat_dr: int = 0,
    resist_pct: float = 0.0,
    min_damage: int = 1,
) -> DamageRoll:
    """Roll damage, apply critical doubling, then flat DR and percent resist."""
    count = dice.count * (max(1, crit_multiplier) if crit else 1)
    rolled = roller.roll(count, dice.sides, dice.bonus)
    raw = rolled.total + int(str_mod) + int(weapon_mod) + int(buff_mod)
    raw = max(int(min_damage), raw)
    after_dr = max(0, raw - max(0, int(flat_dr)))
    resist = min(0.95, max(0.0, float(resist_pct)))
    final = max(0, math.floor(after_dr * (1.0 - resist)))
    return DamageRoll(raw, final, rolled, int(str_mod), int(weapon_mod), int(buff_mod), int(flat_dr), resist, crit)


# ---------------------------------------------------------------------------
# Saving throws
# ---------------------------------------------------------------------------

@dataclass
class SaveResult:
    natural: int
    total: int
    dc: int
    success: bool
    save_bonus: int
    stat_mod: int

    def describe(self, label: str = "") -> str:
        """Plain player-facing sentence: what was resisted and how it went.

        No die notation or target number: the combat log names the danger
        (poison, fire, corrosive slime, death...) and says SIKERES or
        SIKERTELEN, which is all the player needs.
        """
        prefix = f"{label}: " if label else "Mentődobás: "
        verdict = "SIKERES" if self.success else "SIKERTELEN"
        return f"{prefix}{verdict}"


def saving_throw(
    roller: DiceRoller,
    *,
    dc: int,
    save_bonus: int = 0,
    stat_mod: int = 0,
) -> SaveResult:
    natural = roller.d20()
    total = natural + int(save_bonus) + int(stat_mod)
    return SaveResult(natural, total, int(dc), total >= int(dc), int(save_bonus), int(stat_mod))


# ---------------------------------------------------------------------------
# Experience / level progression
# ---------------------------------------------------------------------------

# Pixel Dungeon scaling: crossing level L needs 5 + L * 5 XP.  The table
# covers levels 1 -> 30: 10, 15, 20, ... 150 XP per step.
MAX_LEVEL = 30
LEVEL_XP_PER_LEVEL = tuple(5 + level * 5 for level in range(1, MAX_LEVEL))


def _cumulative_xp(steps: tuple[int, ...]) -> tuple[int, ...]:
    thresholds = [0]
    total = 0
    for step in steps:
        total += step
        thresholds.append(total)
    return tuple(thresholds)


# LEVEL_XP[L - 1] is the total XP needed to reach level L.
LEVEL_XP = _cumulative_xp(LEVEL_XP_PER_LEVEL)


def xp_for_next_level(level: int) -> int | None:
    """XP needed to go from ``level`` to ``level + 1`` (None at level 30)."""
    if level < 1 or level >= MAX_LEVEL:
        return None
    return LEVEL_XP_PER_LEVEL[level - 1]


def level_for_xp(xp: int) -> int:
    level = 1
    for index, threshold in enumerate(LEVEL_XP, start=1):
        if xp >= threshold:
            level = index
    return level


def xp_to_next_level(xp: int, level: int) -> int | None:
    if level >= len(LEVEL_XP):
        return None
    return max(0, LEVEL_XP[level] - xp)
