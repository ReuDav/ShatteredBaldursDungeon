"""How strong is every weapon and suit, floor by floor?

Expected values, no dice: the hero is a real ``Player`` with real gear, the
enemies come from the real spawn tables.  One number matters most: the share
of his life an average kill costs the hero (``cost``).

    python helper/balance_report.py [--csv FILE]
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game.core.dice_and_rules import DiceRoller, _d20_hit_chance, level_for_xp, xp_to_next_level  # noqa: E402,F401
from game.core.map_profiles import ENEMY_MULTIPLIER, SPD_MOBS, spd_reference  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.data import spd_parity as parity  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.strength import grip_share  # noqa: E402
from game.data.items import ARMORS, SHIELDS, WEAPONS, is_helm, is_thrown_weapon, weapon_is_two_handed  # noqa: E402

SPAWNS = parity._DEPTH_SPAWN_WEIGHTS
#: What a careful player wears when he reaches each region.
REGULAR = ((5, "leather", "buckler"), (10, "studded", "round_shield"), (15, "chain", "kite"),
           (20, "splint", "large_shield"), (26, "plate", "greatshield"))


def average(dice) -> float:
    return dice.count * (dice.sides + 1) / 2 + dice.bonus


def enemies(floor: int) -> list[tuple]:
    table = SPAWNS[min(26, floor)]
    total = sum(table.values())
    return [(make_monster(key, 0, 0, floor), share / total) for key, share in table.items()]


def progress(floor: int) -> tuple[int, int, int]:
    """Hero level, strength and scrolls of upgrade in the middle of a floor."""
    xp = 0.0
    for depth in range(1, floor + 1):
        kills = spd_reference(SPD_MOBS, depth) * ENEMY_MULTIPLIER * (0.5 if depth == floor else 1.0)
        level = level_for_xp(int(xp))
        if level < parity.respawn_max_hero_level(depth):
            xp += kills * sum(m.xp * share for m, share in enemies(depth))
    regions = floor / 5.0
    return level_for_xp(int(xp)), 10 + int(regions * 2), int(regions * 3)


def hero(floor: int, weapon: str, armor: str = "cloth", shield: str | None = None, helm: str | None = None,
         kind: str = "harcos", up: tuple[int, int, int] = (0, 0, 0)) -> Player:
    player = Player(0, 0, kind)
    level, strength, _scrolls = progress(floor)
    for _ in range(level - 1):                  # the average roll of the life die
        player.max_hp += 5.5 + player.stat_mod("CON")
        player.thac0 = max(2, player.thac0 - 1)
        player.level += 1
        if player.level % 3 == 0:
            player.prof_bonus += 1
    player.stats["STR"] = strength
    name = lambda key, n: f"{key}+{n}" if n else key
    player.weapon_key, player.armor_key = name(weapon, up[0]), name(armor, up[1])
    player.shield_key = name(shield, up[2]) if shield and not weapon_is_two_handed(weapon) else None
    player.helm_key = helm
    return player


def hero_dps(player, enemy) -> float:
    style = player.attack_style()
    if style.ranged:
        damage, chance, crit = average(style.dice), 1.0, 0.0
    else:
        str_mod, prof, misc = player.hit_mods()
        extra = style.hit_bonus if DOUBLE_COUNTED else 0
        chance = _d20_hit_chance(player.effective_thac0() - enemy.ac_eff, str_mod + prof + misc + extra, True, True)
        damage, crit = average(style.dice) + player.damage_bonus(), 0.05
        if player.weapon_missing():                 # too heavy: half the blows, no critical one
            chance, crit = chance * grip_share(player.weapon_missing()), 0.0
    normal = max(0.0, max(1.0, damage) - enemy.flat_dr)
    dice = style.dice.count * (style.dice.sides + 1) / 2 * (player.crit_multiplier() - 1)
    return (normal * chance + crit * dice) * (1 - enemy.resist_pct) / max(style.cooldown, style.windup)


def enemy_dps(enemy, player) -> float:
    style = enemy.attack
    damage = average(style.dice) * enemy.damage_scale
    chance = 1.0 if style.ranged else _d20_hit_chance(
        enemy.thac0 - player.ac_eff, enemy.hit_mods()[2] + style.hit_bonus, True, True)
    return damage * (chance + (0.0 if style.ranged else 0.05 * 0.8)) / max(style.cooldown, style.windup)


def melee_chance(floor: int, player) -> float:
    rows = [(m, s) for m, s in enemies(floor) if not m.attack.ranged]
    total = sum(s for _m, s in rows) or 1.0
    return sum(s * _d20_hit_chance(m.thac0 - player.ac_eff, m.attack.hit_bonus, True, True) for m, s in rows) / total


def cost(floor: int, player) -> tuple[float, float]:
    """(seconds an average kill takes, percent of the hero's life it costs)."""
    seconds = life = 0.0
    style = player.attack_style()
    for enemy, share in enemies(floor):
        dps = max(0.05, hero_dps(player, enemy))
        time = enemy.max_hp / dps
        free = 0.0                              # blows before the enemy closes in
        if style.reach > enemy.attack.reach and enemy.speed > 0:
            free = (min(style.reach, 6.0) - enemy.attack.reach) / enemy.speed
        seconds += share * time
        life += share * max(0.0, time - free) * enemy_dps(enemy, player)
    return seconds, 100.0 * life / player.max_hp


def _double_counted() -> bool:
    """Does the engine add the weapon's hit bonus a second time?"""
    import inspect

    from game.core.combat_engine import CombatEngine
    return "misc + style.hit_bonus" in inspect.getsource(CombatEngine._melee_attack)


DOUBLE_COUNTED = _double_counted()


def region_kit(floor: int) -> tuple[str, str]:
    return next((armor, shield) for last, armor, shield in REGULAR if floor <= last)


def weapon_rows(floor: int, level: int, strength: int | None = None) -> list[tuple]:
    """Every weapon on this floor; ``strength`` replaces the usual one."""
    armor, shield = region_kit(floor)
    rows = []
    for key, weapon in WEAPONS.items():
        player = hero(floor, key, armor, shield, "steel_cap", up=(level, 0, 0))
        player.stats["STR"] = strength or player.strength
        dps = sum(share * hero_dps(player, enemy) for enemy, share in enemies(floor))
        rows.append((key, weapon.tier, dps, *cost(floor, player)))
    return sorted(rows, key=lambda row: row[4])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="")
    args = parser.parse_args()
    print("szint  hős  ERŐ tekercs  élet | AC és a szörnyek találati esélye")
    for floor in (1, 3, 6, 9, 12, 15, 18, 21, 24, 25):
        level, strength, scrolls = progress(floor)
        armor, shield = region_kit(floor)
        line = f"{floor:5d} {level:4d} {strength:4d} {scrolls:5d} "
        kits = (("vászon", ("cloth", None, None), 0), ("szokásos", (armor, shield, "steel_cap"), 0),
                ("epikus", ("epic_armor", "epic_shield", "royal_helm"), 0),
                ("epikus+", ("epic_armor", "epic_shield", "royal_helm"), scrolls))
        for name, (body, off, helm), up in kits:
            player = hero(floor, "longsword", body, off, helm, up=(0, up - up // 2, up // 2))
            if name == "vászon":
                line += f"{player.max_hp:5.0f} |"
            secs, life = cost(floor, player)
            line += f" {name} {player.ac_eff:+d} {melee_chance(floor, player):4.0%} ({life:5.1f}%/ölés)"
        print(line)
    print("\nHárom út azonos számú tekerccsel (élet%/ölés, zárójelben mp/ölés)")
    for floor in (6, 12, 18, 24):
        up = progress(floor)[2]
        armor, shield = region_kit(floor)
        ways = (("kard és pajzs, vegyesen", "longsword", armor, shield, (up - up // 2, up // 4, up // 4)),
                ("minden a páncélba", "longsword", armor, shield, (0, up - up // 2, up // 2)),
                ("minden a kardba", "longsword", armor, shield, (up, 0, 0)),
                ("nagy csatabárd, vegyesen", "greataxe", armor, None, (up - up // 2, up // 2, 0)),
                ("könnyű vért, gyors penge", "assassins_blade", "studded", "round_shield", (up - up // 2, up // 4, up // 4)),
                ("epikus szett, sima kard", "longsword", "epic_armor", "epic_shield", (0, 0, 0)))
        cells = []
        for name, weapon, body, off, ups in ways:
            secs, life = cost(floor, hero(floor, weapon, body, off, "steel_cap", up=ups))
            cells.append(f"{name} {life:.1f} ({secs:.1f})")
        print(f"{floor:3d}: " + " | ".join(cells))
    table = []
    for floor, up in ((3, 0), (13, 3), (24, 0), (24, 12)):
        rows = weapon_rows(floor, up)
        print(f"\n{floor}. szint, +{up} fegyver: kulcs, fok, sebzés/mp, mp/ölés, élet%/ölés")
        near = [row for row in rows if not WEAPONS[row[0]].ranged]
        for row in near[:14] + [None] + near[-6:]:
            print("   ..." if row is None else f"   {row[0]:18s} {row[1]} {row[2]:6.1f} {row[3]:6.1f} {row[4]:6.1f}")
        print("   távoli: " + ", ".join(f"{r[0]} {r[2]:.1f}" for r in rows if WEAPONS[r[0]].ranged))
        table += [(floor, up, *row) for row in rows]
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(("floor", "upgrade", "weapon", "tier", "dps", "seconds_per_kill", "life_percent_per_kill"))
            writer.writerows(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
