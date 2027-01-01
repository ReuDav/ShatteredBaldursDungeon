"""Tests for the stamina bar, sparse doors, floor keys, mimics and the well."""

import math
import unittest

from game.config import TILE
from game.core.dice_and_rules import DiceRoller
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.core.status import make_effect
from game.core.world import DOOR, PILLAR, RUBBLE, WALL, Chest
from game.data.bestiary import TEMPLATES
from game.game import Game


class FakeRng:
    """Deterministic stand-in for ``random.Random`` used by the generator."""

    def __init__(self, roll: float = 0.0) -> None:
        self.roll = float(roll)
        self.calls = 0

    def random(self) -> float:
        return self.roll

    def randint(self, a: int, b: int) -> int:
        self.calls += 1
        span = max(1, b - a + 1)
        return a + (self.calls * 7) % span

    def choice(self, seq):
        self.calls += 1
        return seq[self.calls % len(seq)]

    def shuffle(self, seq) -> None:
        return None


class TestStamina(unittest.TestCase):
    def test_base_max_stamina_per_class(self):
        for key in ("harcos", "koborlo", "varazslo"):
            player = Player(0, 0, key)
            self.assertEqual(player.max_stamina, 50, key)
            self.assertEqual(player.stamina, 50.0, key)
        rogue = Player(0, 0, "zsivany")
        self.assertEqual(rogue.max_stamina, 75)
        self.assertEqual(rogue.stamina, 75.0)

    def test_each_level_adds_ten_max_stamina(self):
        player = Player(0, 0, "harcos")
        player.gain_xp(400000, DiceRoller())
        self.assertGreater(player.level, 2)
        self.assertEqual(player.max_stamina, 50 + 10 * (player.level - 1))

    def test_sprint_drains_and_refills(self):
        player = Player(0, 0, "harcos")
        player.moving = True
        player.tick_stamina(1.0, sprinting=True)
        self.assertTrue(player.sprinting)
        self.assertAlmostEqual(player.stamina, 50 - Player.SPRINT_DRAIN)
        self.assertGreater(player.speed_multiplier, 1.0)
        # Standing still is not sprinting: the bar waits out its delay first.
        player.moving = False
        drained = player.stamina
        player.tick_stamina(0.4)
        self.assertAlmostEqual(player.stamina, drained)
        player.tick_stamina(2.0)
        self.assertGreater(player.stamina, drained)

    def test_empty_bar_forces_walking_until_recovered(self):
        player = Player(0, 0, "harcos")
        player.moving = True
        for _ in range(20):
            player.tick_stamina(0.25, sprinting=True)
            if player.stamina_exhausted:
                break
        self.assertEqual(player.stamina, 0.0)
        self.assertTrue(player.stamina_exhausted)
        self.assertFalse(player.sprinting)
        self.assertEqual(player.speed_multiplier, 1.0)
        self.assertFalse(player.can_sprint())
        player.tick_stamina(3.0)
        self.assertGreater(player.stamina, 0.0)
        self.assertTrue(player.can_sprint())

    def test_sprint_covers_more_ground_than_walking(self):
        from types import SimpleNamespace
        from game.core.world import FLOOR, Level, Room
        tiles = [[WALL for _ in range(20)] for _ in range(20)]
        for y in range(2, 18):
            for x in range(2, 18):
                tiles[y][x] = FLOOR
        level = Level(1, SimpleNamespace(key="sewers", has_water=False), tiles,
                      [Room(2, 2, 16, 16)], (10.5 * TILE, 10.5 * TILE),
                      (10.5 * TILE, 10.5 * TILE), 1)
        walker = Player(10.5 * TILE, 10.5 * TILE, "harcos")
        runner = Player(10.5 * TILE, 10.5 * TILE, "harcos")
        walker.move(level, 1.0, 0.0, 0.2)
        walked = walker.x - 10.5 * TILE
        runner.sprinting = True
        runner.move(level, 1.0, 0.0, 0.2)
        sprinted = runner.x - 10.5 * TILE
        self.assertGreater(walked, 0.0)
        self.assertGreater(sprinted, walked * 1.3)

    def test_stamina_only_drains_while_actually_moving(self):
        player = Player(0, 0, "harcos")
        player.moving = False
        player.tick_stamina(1.0, sprinting=True)
        self.assertFalse(player.sprinting)
        self.assertGreater(player.stamina, 49.0)   # no drain, straight refill

    def test_idle_and_paused_hero_stop_leg_animation(self):
        game = Game(seed=7)
        game.start_new_game("harcos", seed=7)
        game.player.moving = True
        game._move_player(1 / 60)
        self.assertFalse(game.player.moving)
        game.player.moving = True
        game.paused = True
        game.update(1 / 60)
        self.assertFalse(game.player.moving)


class TestSparseDoors(unittest.TestCase):
    @staticmethod
    def _doorways(level):
        """Group adjacent door leaves: two leaves form one double doorway."""
        tiles = {(tx, ty) for ty, row in enumerate(level.tiles)
                 for tx, value in enumerate(row) if value == DOOR}
        count = 0
        while tiles:
            count += 1
            stack = [tiles.pop()]
            while stack:
                x, y = stack.pop()
                for neighbour in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if neighbour in tiles:
                        tiles.remove(neighbour)
                        stack.append(neighbour)
        return count

    def test_doorways_match_the_number_of_rooms(self):
        from game.core import goo_level
        from game.data.spd_boss_layouts import BOSS_LAYOUTS
        for seed in (4242, 77, 991):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                doorways = self._doorways(level)
                if floor in BOSS_LAYOUTS:
                    # SPD reference boss floors keep every door of the mask.
                    spec = goo_level.build(seed) if floor == 5 else BOSS_LAYOUTS[floor]
                    doors = {(tx, ty) for ty, row in enumerate(spec.rows)
                             for tx, ch in enumerate(row) if ch == "D"}
                    expected = 0
                    while doors:
                        expected += 1
                        stack = [doors.pop()]
                        while stack:
                            x, y = stack.pop()
                            for nxt in ((x + 1, y), (x - 1, y),
                                        (x, y + 1), (x, y - 1)):
                                if nxt in doors:
                                    doors.remove(nxt)
                                    stack.append(nxt)
                    self.assertEqual(doorways, expected,
                                     f"seed {seed} floor {floor}: reference doors")
                    continue
                # SPD's rooms share their walls and a door hangs in almost
                # every shared one: about one or two per room.
                self.assertLessEqual(doorways, 2.4 * len(level.rooms),
                                     f"seed {seed} floor {floor}: {doorways} doorways")

    def test_every_door_is_a_corridor_pinch(self):
        generator = DungeonGenerator(seed=4242)
        found = 0
        for floor in range(1, 27):
            level = generator.generate(floor)
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    found += 1
                    horizontal = (level.tile(tx - 1, ty) != WALL
                                  and level.tile(tx + 1, ty) != WALL)
                    vertical = (level.tile(tx, ty - 1) != WALL
                                and level.tile(tx, ty + 1) != WALL)
                    # A double door has its second leaf directly beside this
                    # tile; the pair still occupies one corridor pinch.
                    paired = any(level.tile(tx + ox, ty + oy) == DOOR
                                 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                    self.assertTrue((horizontal ^ vertical) or paired,
                                    f"floor {floor} door {(tx, ty)} is not a pinch")
        self.assertGreater(found, 0)


class TestVaultAndFloorKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        generator = DungeonGenerator(seed=4242)
        for floor in range(1, 27):
            cls.levels[floor] = generator.generate(floor)

    def test_every_floor_has_one_locked_chest_and_regions_carry_three_scrolls(self):
        from game.core.dungeon_generator import region_quota_plan
        from game.data.zones import BOSS_FLOORS
        for floor, level in self.levels.items():
            if floor in BOSS_FLOORS:
                # Boss floors carry zero chests and zero ground loot.
                self.assertEqual(level.chests, [], f"floor {floor}")
                self.assertEqual([item.key for item in level.items],
                                 ["skull_key"] if floor == 10 else [], f"floor {floor}")
                continue
            locked = [chest for chest in level.chests if getattr(chest, "locked", False)]
            self.assertEqual(len(locked), 1, f"floor {floor}")
            self.assertEqual(locked[0].key_floor, floor)
        # SPD parity: exactly 3 Scrolls of Upgrade per 5-floor region (1 on 26).
        for region in ((1, 5), (6, 10), (11, 15), (16, 20), (21, 25), (26, 26)):
            total = 0
            for floor in range(region[0], region[1] + 1):
                level = self.levels[floor]
                count = sum(1 for item in level.items
                            if getattr(item, "key", "") == "upgrade_scroll")
                count += sum(1 for chest in level.chests
                             for key in chest.loot if key == "upgrade_scroll")
                self.assertEqual(count, region_quota_plan(4242, floor)["upgrade_scroll"],
                                 f"floor {floor}")
                total += count
            # Floor 26 is a boss floor (zero loot); all other regions keep 3.
            expected = 0 if region == (26, 26) else 3
            self.assertEqual(total, expected, f"region {region}")

    def test_every_floor_has_its_key_on_the_far_side(self):
        from game.data.zones import BOSS_FLOORS
        for floor, level in self.levels.items():
            if floor in BOSS_FLOORS:
                continue
            locked = next(chest for chest in level.chests if chest.locked)
            keys = [item for item in level.items if item.key == "floor_key"]
            self.assertEqual(len(keys), 1, f"floor {floor}")
            self.assertGreater(math.hypot(keys[0].x - locked.x, keys[0].y - locked.y),
                               TILE, f"floor {floor}")

    def test_key_only_opens_the_chest_of_its_own_floor(self):
        game = Game(seed=131)
        game.start_new_game("harcos", seed=131)
        chest = next(c for c in game.level.chests if c.locked)
        game.player.keys = {game.floor + 1}
        game._open_chest(chest)
        self.assertFalse(chest.opened)
        game.player.keys = {game.floor}
        game._open_chest(chest)
        self.assertTrue(chest.opened)
        self.assertNotIn(game.floor, game.player.keys)

    def test_ground_key_is_registered_for_its_floor(self):
        game = Game(seed=131)
        game.start_new_game("harcos", seed=131)
        item = next(i for i in game.level.items if i.key == "floor_key")
        game.player.x, game.player.y = item.x, item.y
        game._collect_loot()
        self.assertIn(game.floor, game.player.keys)
        self.assertNotIn(item, game.level.items)

    def test_locked_chest_never_blocks_the_stairs(self):
        for floor, level in self.levels.items():
            from collections import deque
            sx, sy = int(level.start[0] // TILE), int(level.start[1] // TILE)
            gx, gy = int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)
            level.open_exit_wall()      # floor 26: sealed until the boss dies
            seen = {(sx, sy)}
            queue = deque([(sx, sy)])
            reached = False
            while queue and not reached:
                x, y = queue.popleft()
                if (x, y) == (gx, gy):
                    reached = True
                    break
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + ox, y + oy
                    if (nx, ny) in seen or not level.in_bounds(nx, ny):
                        continue
                    if level.tile(nx, ny) in (WALL, PILLAR, RUBBLE):
                        continue
                    seen.add((nx, ny))
                    queue.append((nx, ny))
            self.assertTrue(reached, f"floor {floor}")


class TestMimic(unittest.TestCase):
    def test_mimic_template_is_a_faint_reddish_chest(self):
        template = TEMPLATES["mimic"]
        red, green, blue = template.color
        self.assertGreater(red, green)
        self.assertGreater(red, blue)
        self.assertLess(red - blue, 70)      # subtle, not bright red
        self.assertEqual(template.sprite, "mimic")
        self.assertGreater(template.hp, 30)

    def test_chest_can_spawn_a_mimic_with_upgraded_loot(self):
        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        level = game.level
        level.entities = [entity for entity in level.entities if entity is game.player]
        chest = Chest(x=game.player.x + TILE, y=game.player.y, loot=["bread"], gold=5)
        level.chests.append(chest)
        game.engine.rng = FakeRng(0.0)
        game._open_chest(chest)
        self.assertTrue(chest.opened)
        mimic = next(entity for entity in level.entities
                     if getattr(entity, "template_key", "") == "mimic")
        self.assertGreaterEqual(len(mimic.mimic_loot), 2)
        self.assertGreaterEqual(mimic.gold, chest.gold * 2)
        before = list(level.items)
        game.engine.apply_damage(mimic, 99999, "physical", game.player)
        dropped = [item.key for item in level.items if item not in before]
        # Ground-only rule: a Mimic never drops an upgrade scroll.  (Other
        # upgrade scrolls already lying on the ground are allowed.)
        self.assertNotIn("upgrade_scroll", dropped)
        self.assertNotIn("strength_potion", dropped)
        self.assertGreaterEqual(len(dropped), 2)

    def test_one_percent_roll_decides_the_mimic(self):
        game = Game(seed=9)
        game.start_new_game("harcos", seed=9)
        level = game.level
        level.entities = [entity for entity in level.entities if entity is game.player]
        chest = Chest(x=game.player.x + TILE, y=game.player.y, loot=["bread"], gold=1)
        level.chests.append(chest)
        game.engine.rng = FakeRng(0.5)      # 50%: no mimic, normal reward
        game._open_chest(chest)
        self.assertFalse(any(getattr(entity, "template_key", "") == "mimic"
                             for entity in level.entities))
        self.assertGreaterEqual(game.player.item_count("bread"), 1)


class TestHealingWell(unittest.TestCase):
    def test_two_percent_roll_places_the_well(self):
        generator = DungeonGenerator(seed=8)
        level = generator.generate(2)
        start_room, stairs_room = level.rooms[0], level.rooms[-1]
        level.well = None
        generator._place_well(FakeRng(0.005), level, start_room, stairs_room)
        self.assertIsNotNone(level.well)
        level.well = None
        generator._place_well(FakeRng(0.5), level, start_room, stairs_room)
        self.assertIsNone(level.well)

    def test_stepping_on_the_well_heals_and_purges_debuffs_once(self):
        game = Game(seed=12)
        game.start_new_game("harcos", seed=12)
        level = game.level
        level.well = (game.player.x, game.player.y)
        level.well_used = False
        player = game.player
        player.hp = 3
        player.stamina = 4.0
        for key in ("poison", "bleed", "burn", "slow"):
            player.statuses.add(make_effect(key))
        player.statuses.add(make_effect("shield"))
        player.hunger = 700.0
        game._update_well()
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual(player.stamina, float(player.max_stamina))
        self.assertFalse(player.statuses.has("poison"))
        self.assertFalse(player.statuses.has("bleed"))
        self.assertFalse(player.statuses.has("burn"))
        self.assertFalse(player.statuses.has("slow"))
        self.assertTrue(player.statuses.has("shield"))     # buffs survive
        self.assertEqual(player.hunger, 0.0)
        self.assertTrue(level.well_used)
        player.hp = 4
        game._update_well()                                # one use per floor
        self.assertEqual(player.hp, 4)

    def test_well_state_roundtrips_through_the_save(self):
        import tempfile
        from pathlib import Path
        from game.core.save_txt import load_game_file, save_game
        game = Game(seed=15)
        game.start_new_game("harcos", seed=15)
        game.level.well = (game.player.x, game.player.y)
        game.level.well_used = True
        game.player.keys.add(game.floor)
        game.player.stamina = 17.0
        tmp = Path(tempfile.mkdtemp(prefix="sbd-well-"))
        try:
            path = save_game(game, slot=1, directory=tmp)
            other = Game(seed=15)
            other.start_new_game("harcos", seed=15)
            load_game_file(other, path)
            self.assertTrue(other.level.well_used)
            self.assertIn(game.floor, other.player.keys)
            self.assertAlmostEqual(other.player.stamina, 17.0)
        finally:
            for entry in tmp.glob("*"):
                entry.unlink(missing_ok=True)
            tmp.rmdir()


class TestEnvironmentDetail(unittest.TestCase):
    def test_plants_vines_and_waterfalls_are_rendered(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        kinds = set()
        for floor in (1, 5, 10, 15):
            game.load_floor(floor, intro=False)
            game.draw()
            kinds |= {face.kind for face in game.renderer._static}
        self.assertIn("plant", kinds)
        self.assertIn("vine", kinds)
        self.assertIn("waterfall", kinds)

    def test_locked_chest_uses_its_own_mesh(self):
        from game.render3d.models import build_model
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        locked = next(c for c in game.level.chests if c.locked)
        self.assertTrue(locked.locked)
        mesh = build_model("chest_locked")
        self.assertGreater(len(mesh.faces), 10)
        self.assertNotEqual(len(mesh.faces), len(build_model("chest").faces))


if __name__ == "__main__":
    unittest.main()
