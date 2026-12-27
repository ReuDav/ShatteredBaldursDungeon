"""Compare generated floor terrain shares and generation ratios with the reference.

Generates ``--seeds`` floors for a fixed set of depths with the real dungeon
generator and prints Markdown tables:

* terrain shares WALL / CHASM / WATER / FLOOR against ``map_profiles.MEASURED``
  (the combined 120-seed depth_01-depth_25 PNG analysis);
* generation metrics: room count, loot (loose items + chest loot entries +
  bone piles), special enemies (elite or rare-variant monsters) and the ratios
  against the base reference:
    - rooms / ``zone.room_count``  -> target ``ROOM_MULTIPLIER`` (2.75x, the
      hard minimum ``ceil(baseline * 2.75)``; shop/vault rooms come on top),
    - loot / previous-build average -> target ``LOOT_MULTIPLIER`` (1.35x),
    - enemies / previous-build average -> target ``ENEMY_MULTIPLIER`` (1.55x),
    - special enemies / previous-build average -> ``SPECIAL_ENEMY_MULTIPLIER``
      (1.25x).
  ``PREVIOUS_BUILD`` below is the 10-seed measurement of commit e87b667 on the
  ordinary floors (1-4, 6-9, 11-14, 16-19, 21-25); the ``--floors`` list can
  be given explicitly to evaluate that same set.

Usage:
    python tools/compare_floor_profiles.py
    python tools/compare_floor_profiles.py --seeds 20
    python tools/compare_floor_profiles.py --seeds 10 --floors 1,2,3,4,6,7,8,9,11,12,13,14,16,17,18,19,21,22,23,24,25
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game.core.dungeon_generator import DungeonGenerator
from game.core.map_profiles import (
    ENEMY_MULTIPLIER, LOOT_MULTIPLIER, MEASURED, ROOM_MULTIPLIER,
    SPECIAL_ENEMY_MULTIPLIER,
)
from game.core.world import CHASM, WALL, WATER

DEFAULT_FLOORS = (1, 5, 6, 10, 11, 15, 16, 20, 21, 25, 26)

#: Floors without ordinary loot/special-enemy generation: the four fixed boss
#: arenas (5, 10, 15, 20) and the hand-built final chamber (26).
ORDINARY_EXCLUDE = frozenset({5, 10, 15, 20, 26})
ORDINARY_FLOORS = tuple(f for f in range(1, 27) if f not in ORDINARY_EXCLUDE)

#: Measured averages of commit e87b667 (before the 1.5x / 1.25x multipliers),
#: 10 seeds (1..10), ordinary floors 1-4, 6-9, 11-14, 16-19, 21-25.
PREVIOUS_BUILD = {
    "seeds": 10,
    "rooms_avg": 13.6714,
    "room_base_avg": 9.6667,
    "loot_avg": 29.5190,
    "items_avg": 11.5857,
    "chests_avg": 4.8333,
    "piles_avg": 2.9238,
    "chest_loot_avg": 15.0095,
    "enemies_avg": 10.3667,
    "special_avg": 1.3381,
    "elites_avg": 1.2810,
    "rare_avg": 0.0667,
}


def measure_floor(generator: DungeonGenerator, floor: int) -> dict:
    level = generator.generate(floor)
    counts = {"WALL": 0, "FLOOR": 0, "CHASM": 0, "WATER": 0}
    total = 0
    for row in level.tiles:
        for tile in row:
            total += 1
            if tile == WALL:
                counts["WALL"] += 1
            elif tile == CHASM:
                counts["CHASM"] += 1
            elif tile == WATER:
                counts["WATER"] += 1
            else:
                counts["FLOOR"] += 1
    shares = {key: 100.0 * value / total for key, value in counts.items()}
    items = len(level.items)
    chests = len(level.chests)
    piles = len(level.bone_piles)
    chest_loot = sum(len(getattr(c, "loot", ()) or ()) for c in level.chests)
    enemies = [e for e in level.entities
               if getattr(e, "team", "") == "enemy" and getattr(e, "alive", True)]
    elites = sum(1 for e in enemies if getattr(e, "elite", False))
    rare = sum(1 for e in enemies if getattr(e, "rare_variant", False))
    special = sum(1 for e in enemies
                  if getattr(e, "elite", False) or getattr(e, "rare_variant", False))
    shares.update({
        "rooms": len(level.rooms),
        "spd_reference": bool(getattr(level, "spd_reference", False)),
        "room_base": level.zone.room_count,
        "items": items,
        "chests": chests,
        "piles": piles,
        "chest_loot": chest_loot,
        "loot": items + chest_loot + piles,
        "enemies": len(enemies),
        "elites": elites,
        "rare": rare,
        "special": special,
    })
    return shares


def reference(floor: int) -> dict[str, float]:
    # The game has 26 floors; its floor 25 uses SPD depth 24 and its final
    # floor 26 uses SPD depth 25.
    depth = floor - 1 if floor >= 25 else floor
    return MEASURED.get(depth, MEASURED[25])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seeds", type=int, default=10,
                        help="number of seeds (1..N) averaged per floor")
    parser.add_argument("--floors", default=",".join(map(str, DEFAULT_FLOORS)),
                        help="comma-separated SBD floor numbers")
    args = parser.parse_args()
    floors = [int(part) for part in args.floors.split(",") if part.strip()]

    per_floor: dict[int, dict] = {}
    for floor in floors:
        totals: dict[str, float] = {}
        spd_reference = False
        for seed in range(1, args.seeds + 1):
            generator = DungeonGenerator(seed=seed)
            values = measure_floor(generator, floor)
            spd_reference = spd_reference or values["spd_reference"]
            for key, value in values.items():
                if isinstance(value, bool):
                    continue
                totals[key] = totals.get(key, 0.0) + float(value)
        avg = {key: value / args.seeds for key, value in totals.items()}
        avg["spd_reference"] = spd_reference
        per_floor[floor] = avg

    print("| Szint | Gen WALL % | Ref WALL % | Gen FLOOR % | Ref FLOOR % | "
          "Gen CHASM % | Ref CHASM % | Gen WATER % | Ref WATER % |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for floor in floors:
        gen = per_floor[floor]
        ref = reference(floor)
        tag = " (boss)" if floor % 5 == 0 else (" (final)" if floor == 26 else "")
        print(f"| {floor}{tag} | {gen['WALL']:.1f} | {ref['WALL']:.1f} | "
              f"{gen['FLOOR']:.1f} | {ref['FLOOR']:.1f} | "
              f"{gen['CHASM']:.1f} | {ref['CHASM']:.1f} | "
              f"{gen['WATER']:.1f} | {ref['WATER']:.1f} |")

    print("\n### Szoba / loot / különleges ellenség arányok (generátor, "
          f"{args.seeds} seed átlag)\n")
    print("| Szint | Szobák | Alap szobák | Szoba/alap | Loot | Tárgy | Láda | "
          "Csont | Ellenség | Különleges | Elit | Ritka |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for floor in floors:
        gen = per_floor[floor]
        ratio = gen["rooms"] / max(1, gen["room_base"])
        print(f"| {floor} | {gen['rooms']:.1f} | {gen['room_base']:.0f} | "
              f"{ratio:.2f}x | {gen['loot']:.1f} | {gen['items']:.1f} | "
              f"{gen['chests']:.1f} | {gen['piles']:.1f} | {gen['enemies']:.1f} | "
              f"{gen['special']:.1f} | {gen['elites']:.1f} | {gen['rare']:.2f} |")

    ordinary = [f for f in floors if f not in ORDINARY_EXCLUDE]
    if ordinary:
        n = len(ordinary)
        rooms_avg = sum(per_floor[f]["rooms"] for f in ordinary) / n
        loot_avg = sum(per_floor[f]["loot"] for f in ordinary) / n
        special_avg = sum(per_floor[f]["special"] for f in ordinary) / n
        items_avg = sum(per_floor[f]["items"] for f in ordinary) / n
        chests_avg = sum(per_floor[f]["chests"] for f in ordinary) / n
        piles_avg = sum(per_floor[f]["piles"] for f in ordinary) / n
        enemies_avg = sum(per_floor[f]["enemies"] for f in ordinary) / n
        room_ref_floors = [f for f in ordinary if not per_floor[f]["spd_reference"]]
        if room_ref_floors:
            rooms_avg_ref = sum(per_floor[f]["rooms"] for f in room_ref_floors) / len(room_ref_floors)
            base_avg_ref = sum(per_floor[f]["room_base"] for f in room_ref_floors) / len(room_ref_floors)
        else:
            rooms_avg_ref, base_avg_ref = rooms_avg, 0.0
        print("\n### Összesítő (nem-boss, nem-final szintek)\n")
        print(f"- Érintett szintek: {n} db ({','.join(map(str, ordinary))}); "
              f"ebből szoba-alap referencia (nem SPD-referencia): {len(room_ref_floors)} db.")
        if base_avg_ref:
            print(f"- Szobák: **{rooms_avg_ref:.2f}** / alap {base_avg_ref:.2f} = "
                  f"**{rooms_avg_ref / base_avg_ref:.3f}x** "
                  f"(cél: ROOM_MULTIPLIER = {ROOM_MULTIPLIER}x).")
        print(f"- Loot: **{loot_avg:.2f}** (tárgy {items_avg:.2f}, láda {chests_avg:.2f}, "
              f"csont {piles_avg:.2f}); előző build {PREVIOUS_BUILD['loot_avg']:.2f} -> "
              f"**{loot_avg / PREVIOUS_BUILD['loot_avg']:.3f}x** "
              f"(cél: LOOT_MULTIPLIER = {LOOT_MULTIPLIER}x).")
        print(f"- Ellenségek: **{enemies_avg:.2f}**; előző build "
              f"{PREVIOUS_BUILD['enemies_avg']:.2f} -> "
              f"**{enemies_avg / PREVIOUS_BUILD['enemies_avg']:.3f}x** "
              f"(cél: ENEMY_MULTIPLIER = {ENEMY_MULTIPLIER}x).")
        print(f"- Különleges ellenségek (elit vagy ritka): **{special_avg:.3f}** / "
              f"{enemies_avg:.2f} ellenség; előző build {PREVIOUS_BUILD['special_avg']:.3f} -> "
              f"**{special_avg / PREVIOUS_BUILD['special_avg']:.3f}x** "
              f"(cél: SPECIAL_ENEMY_MULTIPLIER = {SPECIAL_ENEMY_MULTIPLIER}x).")
        if list(ordinary) != list(ORDINARY_FLOORS):
            print("- Megjegyzés: az előző build referenciája a teljes ordináriumra "
                  "(1-4, 6-9, 11-14, 16-19, 21-25) vonatkozik; a teljes összesítőhöz "
                  "add meg ugyanezt a szintlistát a --floors kapcsolóval.")


if __name__ == "__main__":
    main()
