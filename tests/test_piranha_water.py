"""Piranha rules: water-only spawn/move, 1-tile bite, no dry chase, meat drop."""

from __future__ import annotations

import unittest

from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.pathfinding import find_path
from game.core.player import Player
from game.core.world import FLOOR, WALL, WATER, WATER_TILES, Level
from game.data.bestiary import make_monster, maybe_rare_variant
from game.data.zones import zone_for


def pool_level():
    """A 24x24 room with a 4x4 water pool on the left and dry floor right."""
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    for y in range(8, 12):
        for x in range(8, 12):
            tiles[y][x] = WATER
    return Level(1, zone_for(1), tiles, [], (8 * TILE, 8 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def pool_engine(seed=17):
    level = pool_level()
    player = Player(14 * TILE, 10 * TILE)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


class TestPiranhaWaterRules(unittest.TestCase):
    def test_piranha_template_reach_is_one_block_and_has_meat_loot(self):
        fish = make_monster("piranha", 0, 0, 1)
        self.assertEqual(fish.attack.reach, 1.0)
        self.assertFalse(fish.attack.ranged)
        self.assertTrue(fish.is_aquatic)
        self.assertIn("meat", fish.loot)

    def test_can_swim_and_water_only_snapping(self):
        level = pool_level()
        water = (10.5 * TILE, 9.5 * TILE)
        dry = (15.5 * TILE, 10.5 * TILE)
        self.assertTrue(level.can_swim(*water, 9))
        self.assertFalse(level.can_swim(*dry, 9))
        self.assertIsNone(level.snap_to_floor(*dry, 9, max_ring=2,
                                              allowed=WATER_TILES))
        snapped = level.snap_to_floor(*dry, 9, max_ring=10,
                                      allowed=WATER_TILES)
        self.assertIsNotNone(snapped)
        self.assertTrue(level.is_water(*snapped))

        fish = make_monster("piranha", *dry, 1)
        level.entities.append(fish)
        self.assertTrue(level.ensure_on_floor(fish))
        self.assertTrue(level.is_water(fish.x, fish.y))

    def test_movement_never_leaves_water_even_when_pushed_toward_dry_land(self):
        level = pool_level()
        fish = make_monster("piranha", 11.5 * TILE, 9.5 * TILE, 1)
        level.entities.append(fish)
        for _ in range(120):
            fish.move(level, 1.0, 0.0, 0.1)
            self.assertTrue(level.is_water(fish.x, fish.y))
        for _ in range(120):
            fish.move(level, 0.0, 1.0, 0.1)
            self.assertTrue(level.is_water(fish.x, fish.y))

    def test_water_only_pathfinding_uses_only_water_tiles(self):
        level = pool_level()
        start = (8.5 * TILE, 8.5 * TILE)
        goal = (11.5 * TILE, 11.5 * TILE)
        path = find_path(level, *start, *goal, 9, allow_chasm=False,
                         allow_chasm_fallback=False, allowed=WATER_TILES)
        self.assertTrue(path)
        for wx, wy in path:
            self.assertTrue(level.is_water(wx, wy), (wx, wy))
        # No route across the dry floor to the far side of the room.
        far_dry = (18.5 * TILE, 16.5 * TILE)
        self.assertEqual(find_path(level, *start, *far_dry, 9,
                                   allow_chasm=False,
                                   allow_chasm_fallback=False,
                                   allowed=WATER_TILES), [])

    def test_piranha_chases_a_wet_hero_only_through_water(self):
        level = pool_level()
        fish = make_monster("piranha", 8.5 * TILE, 9.5 * TILE, 1)
        fish.home = (fish.x, fish.y)
        level.entities.append(fish)
        player = Player(11.5 * TILE, 9.5 * TILE)
        engine = CombatEngine(level, player, CombatLog(), seed=5)
        start_dist = fish.distance_tiles(player)
        for _ in range(12):
            engine.update(0.05)
        self.assertLess(fish.distance_tiles(player), start_dist)
        self.assertTrue(level.is_water(fish.x, fish.y))

    def test_piranha_never_chases_dry_hero_even_when_provoked(self):
        level = pool_level()
        home = (9.5 * TILE, 9.5 * TILE)
        fish = make_monster("piranha", 11.5 * TILE, 9.5 * TILE, 1)
        fish.home = home
        level.entities.append(fish)
        player = Player(14.5 * TILE, 9.5 * TILE)  # 3 tiles away on dry floor
        engine = CombatEngine(level, player, CombatLog(), seed=9)
        engine.apply_damage(fish, 1, "physical", player)
        self.assertTrue(fish.provoked)
        for _ in range(80):
            engine.update(0.05)
            self.assertTrue(level.is_water(fish.x, fish.y))
        # It went back toward its home tile, not toward the hero on dry land.
        self.assertLessEqual(fish.x, 11.5 * TILE + 0.01)
        self.assertFalse(level.is_water(player.x, player.y))

    def test_bite_reaches_one_block_including_from_water_to_dry_shore(self):
        level = pool_level()
        fish = make_monster("piranha", 11.5 * TILE, 9.5 * TILE, 1)
        fish.home = (fish.x, fish.y)
        level.entities.append(fish)
        # Exactly one tile away on the dry shore: allowed to bite.
        shore = Player(12.5 * TILE, 9.5 * TILE)
        engine = CombatEngine(level, shore, CombatLog(), seed=3)
        fish.attack_cooldown = 0.0
        engine._monster_decide(fish, fish.attack, fish.distance_tiles(shore))
        self.assertIsNotNone(fish.pending)
        fish.pending = None
        fish.attack_cooldown = 0.0

        # Two tiles away: out of the 1-block reach, and no dry chase.
        far = Player(13.5 * TILE, 9.5 * TILE)
        engine.player = far
        engine._monster_decide(fish, fish.attack, fish.distance_tiles(far))
        self.assertIsNone(fish.pending)
        self.assertIsNone(fish.ai_dir)

    def test_death_drops_cooked_meat_and_keeps_kill_and_xp(self):
        level = pool_level()
        fish = make_monster("piranha", 10.5 * TILE, 9.5 * TILE, 1)
        fish.home = (fish.x, fish.y)
        level.entities.append(fish)
        player = Player(14 * TILE, 10 * TILE)
        engine = CombatEngine(level, player, CombatLog(), seed=13)
        kills_before = engine.kills
        xp_before = player.xp
        engine.apply_damage(fish, 999, "physical", player)
        self.assertFalse(fish.alive)
        self.assertEqual(engine.kills, kills_before + 1)
        self.assertGreaterEqual(player.xp, xp_before + 3)
        meat = [item for item in level.items if item.key == "meat"]
        self.assertEqual(len(meat), 1)
        self.assertTrue(level.is_water(meat[0].x, meat[0].y))

    def test_rare_piranha_also_drops_meat(self):
        from game.data.bestiary import RARE_VARIANTS
        import random
        fish = make_monster("piranha", 0, 0, 1)
        for _ in range(500):
            fish = make_monster("piranha", 0, 0, 1)
            maybe_rare_variant(fish, random.Random(_), chance=1.0)
            if fish.rare_variant:
                break
        self.assertTrue(fish.rare_variant)
        self.assertIn(RARE_VARIANTS["piranha"].drop, fish.loot)
        self.assertIn("meat", fish.loot)

    def test_generated_aquarium_piranhas_all_spawn_on_water(self):
        generator = DungeonGenerator(4242)
        found_any = False
        for floor in range(1, 27):
            level = generator.generate(floor)
            for fish in level.entities:
                if getattr(fish, "template_key", "") == "piranha":
                    found_any = True
                    self.assertTrue(level.is_water(fish.x, fish.y),
                                    (floor, fish.x, fish.y))
            if "aquarium" in level.special_rooms:
                room = level.special_rooms["aquarium"]
                fish_in_room = [f for f in level.entities
                                if getattr(f, "template_key", "") == "piranha"
                                and room.contains(int(f.x // TILE),
                                                  int(f.y // TILE))]
                self.assertTrue(fish_in_room)
        self.assertTrue(found_any)


if __name__ == "__main__":
    unittest.main()
