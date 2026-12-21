"""Piranha in-game check helper: finds an aquarium floor and prints a short route.

This script does not change game logic.  It generates a floor with the real
DungeonGenerator, locates the ``aquarium`` special room (water pool with
piranhas) and prints what to look for in the running game.

Usage:
    python helper/piranha_manual_check.py
    python helper/piranha_manual_check.py --seed 4242 --floor 6
    python helper/piranha_manual_check.py --floor 12 --scan 40
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator


def find_aquarium(seed: int, floor: int):
    """Return (level, room, piranhas) for the floor, or None if no aquarium."""
    level = DungeonGenerator(seed).generate(floor)
    room = level.special_rooms.get("aquarium")
    if room is None:
        return None
    fish = [entity for entity in level.entities
            if getattr(entity, "template_key", "") == "piranha" and entity.alive]
    return level, room, fish


def water_tiles(level, room) -> int:
    from game.core.world import WATER
    return sum(1 for ty in range(room.y, room.y + room.h)
               for tx in range(room.x, room.x + room.w)
               if level.tile(tx, ty) == WATER)


def describe(seed: int, floor: int, level, room, fish) -> None:
    start_tx, start_ty = int(level.start[0] // TILE), int(level.start[1] // TILE)
    cx, cy = room.center
    dx, dy = cx - start_tx, cy - start_ty
    hx = "jobbra" if dx > 0 else ("balra" if dx < 0 else "egy vonalban")
    hy = "lefelé" if dy > 0 else ("felfelé" if dy < 0 else "egy vonalban")
    print(f"Seed: {seed}  |  szint: {floor}  |  zóna: {level.zone.name}")
    print(f"Kezdő csempe: ({start_tx}, {start_ty})  |  lépcső: "
          f"({int(level.stairs[0] // TILE)}, {int(level.stairs[1] // TILE)})")
    print(f"Akvárium terem: x={room.x}..{room.x + room.w - 1}, "
          f"y={room.y}..{room.y + room.h - 1}  "
          f"({room.w}x{room.h}), vízcsempe: {water_tiles(level, room)}")
    print(f"Irány a kezdőtől: {abs(dx)} csempe {hx}, {abs(dy)} csempe {hy}")
    print(f"Piráják: {len(fish)}")
    for index, entity in enumerate(fish, 1):
        variant = " (ritka)" if getattr(entity, "rare_variant", False) else ""
        print(f"  {index}. {entity.name}{variant}  csempe: "
              f"({int(entity.x // TILE)}, {int(entity.y // TILE)})  "
              f"HP: {entity.hp}/{entity.max_hp}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=4242)
    parser.add_argument("--floor", type=int, default=6,
                        help="akvárium a 6., 12., 18. és 24. szinten lehet")
    parser.add_argument("--scan", type=int, default=40,
                        help="hány következő seedet próbáljon, ha nincs akvárium")
    args = parser.parse_args()

    chosen = None
    for seed in range(args.seed, args.seed + max(1, args.scan)):
        found = find_aquarium(seed, args.floor)
        if found is not None:
            chosen = (seed, *found)
            break
    if chosen is None:
        print(f"Nem találtam akváriumot a(z) {args.floor}. szinten "
              f"{args.seed}..{args.seed + args.scan - 1} seed között.")
        return 1

    seed, level, room, fish = chosen
    describe(seed, args.floor, level, room, fish)
    print()
    print("Játékbeli próba:")
    print(f"  1. Indítsd: python main.py --seed {seed}")
    print(f"  2. Új játék, majd a 0 gombbal nyisd meg a konzolt, és írd be: goto {args.floor}")
    print("  3. Keresd fel a vizet (akvárium); a piráják a tóban maradnak.")
    print("  4. Vízben maradás: csalogasd/csapd őket a part felé; nem lépnek ki.")
    print("  5. 1 blokkos harapás: a part széléről egy csempe távolságban harapnak,")
    print("     két csempe távolságból nem.")
    print("  6. Szárazföldi provokálás: lőj rájuk (pl. íj, varázslat); a parton")
    print("     állva nem jönnek ki, visszatérnek a vízbe.")
    print("  7. Sült hús: öld meg őket; a vízben Sült hús (meat) marad, felvehető")
    print("     (kattintás vagy E), és a HUD-on a kill számláló +1-et lép.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
