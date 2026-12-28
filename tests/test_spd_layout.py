"""The room plan of an ordinary floor: SPD's edge-to-edge rooms and loops."""

import random
import unittest

from game.core import spd_layout
from game.core.dungeon_generator import HEIGHT, WIDTH, DungeonGenerator
from game.core.world import CHASM, SOLID
from game.data import spd_parity
from game.data.zones import BOSS_FLOORS
from game.render3d import scenery_tiles
from tests.test_spd_parity_85 import floor_count


def make_plan(seed: int, zone: str = "sewers", shop=None):
    rng = random.Random(seed)
    body = [("empty", rng.randint(4, 9), rng.randint(4, 8)) for _ in range(12)]
    return spd_layout.plan(rng, zone, 3, WIDTH, HEIGHT, [("empty", 5, 5), ("empty", 5, 5)],
                           body, [("special", 6, 6)], shop=shop)


class TestPlan(unittest.TestCase):
    def setUp(self):
        zones = ("sewers", "prison", "caves", "dwarven", "hell")
        self.plans = [make_plan(seed, zones[seed % 5], (9, 7) if seed % 3 == 0 else None)
                      for seed in range(15)]
        for plan in self.plans:
            self.assertIsNotNone(plan)

    def test_everything_fits_and_no_two_rooms_overlap(self):
        for plan in self.plans:
            for index, a in enumerate(plan.cells):
                self.assertTrue(1 <= a.x0 < a.x1 <= WIDTH - 2 and 1 <= a.y0 < a.y1 <= HEIGHT - 2)
                for b in plan.cells[index + 1:]:
                    # Sharing the wall line is wanted, sharing floor is not.
                    inside = min(a.x1, b.x1) - max(a.x0, b.x0) > 0 \
                        and min(a.y1, b.y1) - max(a.y0, b.y0) > 0
                    self.assertFalse(inside)

    def test_every_link_is_a_door_in_the_shared_wall(self):
        for plan in self.plans:
            for cell in plan.cells:
                self.assertTrue(cell.links)
                for other, door in cell.links.items():
                    self.assertEqual(other.links[cell], door)
                    self.assertTrue(cell.allows(*door) and other.allows(*door))

    def test_all_rooms_hang_together_and_there_is_a_loop(self):
        for plan in self.plans:
            seen, stack = {plan.cells[0]}, [plan.cells[0]]
            while stack:
                for other in stack.pop().links:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
            self.assertEqual(len(seen), len(plan.cells))
            links = sum(len(cell.links) for cell in plan.cells) // 2
            self.assertGreaterEqual(links, len(plan.cells))     # a tree has one less

    def test_shop_and_special_rooms_have_one_door(self):
        for plan in self.plans:
            for cell in plan.of("shop") + plan.of("special"):
                self.assertEqual(len(cell.links), 1)


class TestFloors(unittest.TestCase):
    def test_needs_of_a_floor_are_always_met(self):
        """Seeds where a key or a potion once slipped into a chasm."""
        for seed, floor in ((77, 9), (5, 24), (1, 4), (4, 22), (4242, 19)):
            level = DungeonGenerator(seed=seed).generate(floor)
            reach = DungeonGenerator._walkable_region(level, level.start,
                                                      blocked_tiles=SOLID | {CHASM})
            with self.subTest(seed=seed, floor=floor):
                self.assertNotIn(floor, BOSS_FLOORS)
                keys = [item for item in level.items if item.key == "floor_key"]
                self.assertTrue(keys)
                self.assertTrue(any((int(k.x // 32), int(k.y // 32)) in reach for k in keys))
                for room in level.special_rooms:
                    solver = spd_parity.SPECIAL_ROOM_SOLVER.get(room)
                    if solver:
                        self.assertGreaterEqual(floor_count(level, solver), 1, room)


class TestEmbers(unittest.TestCase):
    def test_touching_ember_tiles_never_look_the_same(self):
        for ty in range(12):
            for tx in range(12):
                here = scenery_tiles.ember_look(tx, ty)[0]
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        if ox or oy:
                            self.assertNotEqual(here,
                                                scenery_tiles.ember_look(tx + ox, ty + oy)[0])

    def test_the_ground_under_the_embers_is_the_region_floor(self):
        """The same embers look different in every region, because the floor does."""
        def ground(region):
            mesh = scenery_tiles.ember_tile(region, 1, 0, 0)
            return sorted(face.color for face in mesh.faces if not face.glow)
        looks = [ground(region) for region in ("sewers", "prison", "caves", "city", "halls")]
        for index, look in enumerate(looks):
            for other in looks[index + 1:]:
                self.assertNotEqual(look, other)


if __name__ == "__main__":
    unittest.main()
