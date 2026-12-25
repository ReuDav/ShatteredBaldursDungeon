"""Compare generated floor terrain shares with the depth_01-depth_25 reference.

Generates ``--seeds`` floors for a fixed set of depths with the real dungeon
generator and prints a Markdown table.  Categories are mutually exclusive:

* WALL  = WALL tiles
* CHASM = CHASM tiles
* WATER = WATER tiles
* FLOOR = every other tile (floor, doors, stairs, pillars, rubble, statues,
  sludge, lava)

Reference values come from ``game.core.map_profiles.MEASURED`` (the combined
120-seed depth_01-depth_25 PNG analysis).

Usage:
    python tools/compare_floor_profiles.py
    python tools/compare_floor_profiles.py --seeds 20
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game.core.dungeon_generator import DungeonGenerator
from game.core.map_profiles import MEASURED
from game.core.world import CHASM, WALL, WATER

DEFAULT_FLOORS = (1, 5, 6, 10, 11, 15, 16, 20, 21, 25, 26)


def measure_floor(generator: DungeonGenerator, floor: int) -> dict[str, float]:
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
    return {key: 100.0 * value / total for key, value in counts.items()}


def reference(floor: int) -> dict[str, float]:
    # The game has 26 floors; its floor 25 uses SPD depth 24 and its final
    # floor 26 uses SPD depth 25.
    depth = floor - 1 if floor >= 25 else floor
    return MEASURED.get(depth, MEASURED[25])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=10,
                        help="number of seeds (1..N) averaged per floor")
    parser.add_argument("--floors", default=",".join(map(str, DEFAULT_FLOORS)),
                        help="comma-separated SBD floor numbers")
    args = parser.parse_args()
    floors = [int(part) for part in args.floors.split(",") if part.strip()]

    print("| Szint | Gen WALL % | Ref WALL % | Gen FLOOR % | Ref FLOOR % | "
          "Gen CHASM % | Ref CHASM % | Gen WATER % | Ref WATER % |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for floor in floors:
        totals = {"WALL": 0.0, "FLOOR": 0.0, "CHASM": 0.0, "WATER": 0.0}
        for seed in range(1, args.seeds + 1):
            generator = DungeonGenerator(seed=seed)
            shares = measure_floor(generator, floor)
            for key, value in shares.items():
                totals[key] += value
        gen = {key: value / args.seeds for key, value in totals.items()}
        ref = reference(floor)
        tag = " (boss)" if floor % 5 == 0 else (" (final)" if floor == 26 else "")
        print(f"| {floor}{tag} | {gen['WALL']:.1f} | {ref['WALL']:.1f} | "
              f"{gen['FLOOR']:.1f} | {ref['FLOOR']:.1f} | "
              f"{gen['CHASM']:.1f} | {ref['CHASM']:.1f} | "
              f"{gen['WATER']:.1f} | {ref['WATER']:.1f} |")


if __name__ == "__main__":
    main()
