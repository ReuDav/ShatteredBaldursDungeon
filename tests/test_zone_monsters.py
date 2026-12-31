"""Zone monster rosters: the wiki lists, and the strict bans.

The demon halls are the only home of the ripper demon; the scorpions live
there too and never reach the prison.  Every zone rolls its ordinary monsters
from its own wiki roster, so one seed and one floor is not enough proof: the
checks below walk several seeds over all 26 floors.
"""

from __future__ import annotations

import unittest

from game.core.dungeon_generator import DungeonGenerator
from game.data.bestiary import TEMPLATES
from game.data.zones import ZONES

# The ordinary spawn table of each zone, following the Shattered Pixel
# Dungeon wiki roster.
WIKI_POOLS: dict[str, set[str]] = {
    "sewers": {"rat", "albino_rat", "sewer_snake", "gnoll", "gnoll_exile",
               "crab", "hermit_crab", "slime", "caustic_slime",
               "swarm_of_flies"},
    "prison": {"skeleton", "crazy_thief", "crazy_bandit", "necromancer",
               "spectral_necromancer", "ghoul_warden", "dm100"},
    "caves": {"bat", "gnoll_brute", "armored_brute", "gnoll_shaman",
              "cave_spinner", "dm200", "dm201"},
    "dwarven": {"ghoul_dwarf", "dwarf_warlock", "dwarf_monk", "senior_monk",
                "elemental_fire", "elemental_frost", "elemental_shock",
                "elemental_chaos", "golem"},
    "hell": {"succubus", "elite_succubus", "evil_eye", "scorpio", "acidic_scorpio", "ripper"},
    "final": {"demon"},
}

# Creatures that a room, a chest or a boss puts on the floor by name instead
# of rolling the zone table: they may stand in any zone.
SET_PIECE_SPAWNS = {"piranha", "mimic", "blood_demon", "bone_skeleton",
                    "royal_ghoul", "yog_spawn", "demon_guard", "demon_spawner"}

# Never below the demon halls, not even by summoning.
BANNED_BELOW_HELL = {"ripper", "scorpio", "acidic_scorpio"}
EARLY_ZONES = ("sewers", "prison", "caves", "dwarven")

SEEDS = (4242, 77, 991, 5)
FLOORS = range(1, 27)


class TestZonePools(unittest.TestCase):
    def test_each_zone_table_is_exactly_its_wiki_list(self):
        for zone in ZONES:
            with self.subTest(zone=zone.key):
                rolled = [key for key, _weight in zone.monsters]
                self.assertEqual(len(rolled), len(set(rolled)), "duplicate entry")
                self.assertEqual(set(rolled), WIKI_POOLS[zone.key])
                self.assertTrue(all(weight > 0 for _key, weight in zone.monsters))
                self.assertTrue(set(rolled) <= set(TEMPLATES),
                                f"missing: {sorted(set(rolled) - set(TEMPLATES))}")


class TestGeneratedFloors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in SEEDS:
            generator = DungeonGenerator(seed)
            for floor in FLOORS:
                cls.levels[(seed, floor)] = generator.generate(floor)

    def monsters(self, level):
        for monster in level.entities:
            key = getattr(monster, "template_key", "")
            if monster.name in ("Élő szobor", "Őrszem"):
                continue        # furniture of a special room in a creature's shape
            if key and not getattr(monster, "is_boss", False):
                yield key

    def test_generated_monsters_stay_inside_the_zone_list(self):
        for (seed, floor), level in self.levels.items():
            allowed = WIKI_POOLS[level.zone.key] | SET_PIECE_SPAWNS
            for key in self.monsters(level):
                with self.subTest(seed=seed, floor=floor, monster=key):
                    self.assertIn(key, allowed, level.zone.key)

    def test_no_ripper_or_scorpion_below_the_demon_halls(self):
        for (seed, floor), level in self.levels.items():
            if level.zone.key not in EARLY_ZONES:
                continue
            for key in self.monsters(level):
                with self.subTest(seed=seed, floor=floor, monster=key):
                    self.assertNotIn(key, BANNED_BELOW_HELL)

    def test_each_early_zone_gets_ordinary_monsters(self):
        seen: dict[str, set[str]] = {}
        for level in self.levels.values():
            if not level.boss_floor:
                for key in self.monsters(level):
                    seen.setdefault(level.zone.key, set()).add(key)
        for zone_key in EARLY_ZONES:
            with self.subTest(zone=zone_key):
                self.assertTrue(seen.get(zone_key), f"{zone_key}: no monsters")


if __name__ == "__main__":
    unittest.main()
