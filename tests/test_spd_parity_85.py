"""SPD 3.3.8 parity checks (~85%) for RNG, loot, rooms and regional quotas.

These tests prove the new parity rules and guard the SBD-only rules that
must never change: 4 base classes, +20 upgrade cap, +1..+3 / -1..-3 rolls,
Succubus, piranha, Tengu mask, Gladiator, Kensai, Kai, Yog-Dzewa scale/XP.
"""

from __future__ import annotations

import random
import unittest

from game.config import YOG_HITBOX_RADIUS, YOG_MODEL_SCALE
from game.core.combat_engine import (
    SUCCUBUS_BLINK_COOLDOWN, SUCCUBUS_CHARM_CHANCE, SUCCUBUS_CHARM_DURATION,
)
from game.core.dungeon_generator import (
    DungeonGenerator, region_quota_plan, SPECIAL_ROOM_TYPES,
)
from game.core.gladiator import COMBO_DEFS, COMBO_TIMEOUT, COMBO_STEP
from game.data import spd_parity as parity
from game.data.abilities import ABILITIES
from game.data.bestiary import ENEMY_XP, RARE_VARIANTS, TEMPLATES, make_monster, maybe_rare_variant
from game.data.classes import HERO_CLASSES, SUBCLASSES
from game.data.items import (
    ARMORS, CURSE_CHANCE, MAX_CURSE, MAX_UPGRADE, SHIELDS, UPGRADE_CHANCES,
    WEAPONS, enchantment_of, gear_drop, is_cursed, maybe_curse, maybe_enchant,
    roll_upgrade, weighted_spawn_count,
)
from game.data.spd_parity import (
    SPD_NATIVE_ITEMS, SPECIAL_ROOM_SOLVER, spd_equivalent, spawn_weights_for_depth,
    weighted_monster_key,
)

SEEDS = (4242, 77, 991, 5)


def overlap(observed: dict, expected: dict) -> float:
    """Overlap coefficient of two discrete distributions (1.0 = identical)."""
    keys = set(observed) | set(expected)
    total_a = sum(observed.values()) or 1
    total_b = sum(expected.values()) or 1
    common = sum(min(observed.get(k, 0) / total_a, expected.get(k, 0) / total_b)
                 for k in keys)
    return common


def parity_score(observed: dict, expected: dict) -> float:
    """1 - total variation distance; >= 0.85 means ~85% parity."""
    keys = set(observed) | set(expected)
    total_a = sum(observed.values()) or 1
    total_b = sum(expected.values()) or 1
    tv = 0.5 * sum(abs(observed.get(k, 0) / total_a - expected.get(k, 0) / total_b)
                   for k in keys)
    return 1.0 - tv


def floor_count(level, key: str) -> int:
    count = sum(1 for item in level.items if getattr(item, "key", "") == key)
    count += sum(1 for chest in level.chests for loot in chest.loot if loot == key)
    return count


class TestRegionalQuotas(unittest.TestCase):
    REGIONS = ("sewers", "prison", "caves", "dwarven", "hell")

    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in SEEDS:
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                cls.levels[(seed, floor)] = generator.generate(floor)

    def test_exact_quota_per_region_and_floor_plan(self):
        from game.data.zones import ZONES
        for seed in SEEDS:
            for key, quota in parity.REGION_QUOTA.items():
                for zone in ZONES:
                    if zone.key == "final":
                        continue
                    floors = range(zone.start_floor, zone.end_floor + 1)
                    total = 0
                    for floor in floors:
                        level = self.levels[(seed, floor)]
                        plan = region_quota_plan(seed, floor)[key]
                        self.assertEqual(floor_count(level, key), plan,
                                         f"seed {seed} floor {floor} {key}")
                        total += floor_count(level, key)
                    self.assertEqual(total, quota,
                                     f"seed {seed} {zone.key} {key}")
        for seed in SEEDS:
            level = self.levels[(seed, 26)]
            # Floor 26 is a boss floor: zero ground loot of any kind.
            self.assertEqual(floor_count(level, "upgrade_scroll"), 0)
            self.assertEqual(floor_count(level, "strength_potion"), 0)
            self.assertEqual(floor_count(level, "remove_curse"), 0)
            self.assertEqual(level.items, [])
            self.assertEqual(level.chests, [])

    def test_upgrade_scroll_and_strength_floors_differ_across_seeds(self):
        plans = set()
        for seed in SEEDS:
            plans.add(tuple(region_quota_plan(seed, floor)["strength_potion"]
                            for floor in range(1, 6)))
        self.assertGreater(len(plans), 1)

    def test_no_random_upgrade_scroll_outside_the_limited_drop(self):
        # The random scroll batch never uses the upgrade scroll; every copy
        # on a floor comes from the quota engine.
        for seed in SEEDS[:2]:
            for floor in range(1, 27):
                level = self.levels[(seed, floor)]
                plan = region_quota_plan(seed, floor)
                self.assertEqual(floor_count(level, "upgrade_scroll"),
                                 plan["upgrade_scroll"])
                for chest in level.chests:
                    self.assertNotIn("upgrade_scroll", chest.loot,
                                     f"seed {seed} floor {floor}")
                    self.assertNotIn("strength_potion", chest.loot,
                                     f"seed {seed} floor {floor}")


class TestSolverPotionsAndKeys(unittest.TestCase):
    def test_every_solver_room_guarantees_its_potion(self):
        seen_rooms = set()
        for seed in SEEDS:
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 26):
                level = generator.generate(floor)
                for room_key in level.special_rooms:
                    solver = SPECIAL_ROOM_SOLVER.get(room_key)
                    if solver is None:
                        continue
                    seen_rooms.add(room_key)
                    self.assertGreaterEqual(floor_count(level, solver), 1,
                                            f"seed {seed} floor {floor} {room_key}")

    def test_every_locked_chest_and_diamond_chest_has_its_key(self):
        from game.data.zones import BOSS_FLOORS
        for seed in SEEDS:
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                if floor in BOSS_FLOORS:
                    self.assertEqual(level.chests, [], f"floor {floor}")
                    self.assertEqual([item.key for item in level.items],
                                     ["skull_key"] if floor == 10 else [], f"floor {floor}")
                    continue
                locked = [chest for chest in level.chests
                          if getattr(chest, "locked", False)]
                self.assertEqual(len(locked), 1, f"seed {seed} floor {floor}")
                self.assertGreaterEqual(
                    sum(1 for item in level.items if item.key == "floor_key"), 1)
                diamond = [chest for chest in level.chests
                           if getattr(chest, "diamond_locked", False)]
                if diamond:
                    key_found = sum(1 for item in level.items
                                    if item.key == "diamond_key")
                    key_found += sum(1 for pile in level.bone_piles
                                     if getattr(pile, "special_key", None) == "diamond_key")
                    self.assertGreaterEqual(key_found, 1,
                                            f"seed {seed} floor {floor}")


class TestLootParity(unittest.TestCase):
    def test_item_count_matches_spd_60_30_10(self):
        rng = random.Random(12345)
        counts = {3: 0, 4: 0, 5: 0}
        for _ in range(4000):
            counts[weighted_spawn_count(rng)] += 1
        score = parity_score(counts, {3: 6, 4: 3, 5: 1})
        self.assertGreaterEqual(score, 0.97, counts)

    def test_pre_upgrade_matches_spd_75_20_5_and_plus3(self):
        rng = random.Random(4321)
        counts = {0: 0, 1: 0, 2: 0, 3: 0}
        for _ in range(8000):
            counts[roll_upgrade(rng, 10)] += 1
        expected = {0: 0.74, 1: 0.20, 2: 0.05, 3: 0.01}
        dar = {k: counts[k] / 8000 for k in counts}
        self.assertGreaterEqual(parity_score(dar, expected), 0.95, counts)
        # The SBD scale never leaves +1..+3.
        self.assertEqual(set(UPGRADE_CHANCES), {(1, 0.20), (2, 0.05), (3, 0.01)})

    def test_curse_and_enchant_match_spd_rates(self):
        # Difference report cursed branch: Random.Int(4)==0 then Int(5)==0 = 5%.
        self.assertAlmostEqual(CURSE_CHANCE, 0.05)
        rng = random.Random(999)
        weapon_cursed = sum(1 for i in range(8000)
                            if is_cursed(maybe_curse(f"sword+{i % 3}", rng, 5)))
        self.assertAlmostEqual(weapon_cursed / 8000, 0.05, delta=0.015)
        armor_cursed = sum(1 for i in range(8000)
                           if is_cursed(maybe_curse(f"chain+{i % 3}", rng, 5)))
        self.assertAlmostEqual(armor_cursed / 8000, 0.05, delta=0.015)
        # Curse values stay on the SBD -1..-3 scale.
        keys = [maybe_curse("plate", rng, 5) for _ in range(400)]
        levels = sorted({int(str(k).split("!curse")[1]) for k in keys if is_cursed(k)})
        self.assertTrue(set(levels) <= {1, 2, 3})
        self.assertLessEqual(MAX_CURSE, 3)
        weapons = sum(1 for i in range(4000)
                      if enchantment_of(gear_drop(f"sword+{i % 2}" if i % 2 else "sword",
                                                  random.Random(i), 5)) is not None)
        self.assertGreater(weapons, 0)
        rng2 = random.Random(7777)
        ench_w = sum(1 for _ in range(4000)
                     if enchantment_of(maybe_enchant("dagger", rng2, 1)) is not None)
        ench_a = sum(1 for _ in range(4000)
                     if enchantment_of(maybe_enchant("leather", rng2, 1)) is not None)
        self.assertAlmostEqual(ench_w / 4000, 0.10, delta=0.025)
        self.assertAlmostEqual(ench_a / 4000, 0.15, delta=0.03)

    def test_mimic_chance_is_spd_one_in_twenty(self):
        self.assertAlmostEqual(parity.SPD_MIMIC_CHANCE, 0.05)
        flagged = total = 0
        for seed in (31337, 4242, 77, 991, 5050, 808, 2024, 64, 7, 12, 99, 1234, 555, 8080):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                for chest in level.chests:
                    # The 1/20 normal-Mimic roll belongs to ordinary chests;
                    # locked/diamond chests use the 1/10 golden rule and
                    # ordinary golden mimics are counted separately.
                    if chest.locked or chest.diamond_locked:
                        continue
                    total += 1
                    if chest.mimic and not chest.golden_mimic:
                        flagged += 1
        self.assertGreater(total, 200)
        rate = flagged / total
        self.assertGreater(rate, 0.02)
        self.assertLess(rate, 0.08)

    def test_unique_items_have_an_spd_equivalent_in_the_same_tier_class(self):
        for key in list(WEAPONS) + list(ARMORS) + list(SHIELDS):
            eq = spd_equivalent(key)
            self.assertIn(eq, SPD_NATIVE_ITEMS, key)
            if key not in SPD_NATIVE_ITEMS:
                self.assertIn(key, parity.SPD_EQUIVALENT, key)


class TestSpawnParity(unittest.TestCase):
    def test_depth_one_rota_matches_spd_75_25(self):
        rng = random.Random(2024)
        counts: dict[str, int] = {}
        for _ in range(4000):
            key = weighted_monster_key(rng, 1)
            counts[key] = counts.get(key, 0) + 1
        rat = (counts.get("rat", 0) + counts.get("albino_rat", 0)) / 4000
        snake = counts.get("sewer_snake", 0) / 4000
        self.assertAlmostEqual(rat, 0.75, delta=0.03)
        self.assertAlmostEqual(snake, 0.25, delta=0.03)

    def test_weight_tables_are_normalised_and_zone_safe(self):
        from tests.test_zone_monsters import WIKI_POOLS
        from game.data.zones import ZONES
        pool_of = {}
        for zone in ZONES:
            for floor in range(zone.start_floor, zone.end_floor + 1):
                pool_of[floor] = WIKI_POOLS[zone.key]
        for floor in range(1, 27):
            weights = spawn_weights_for_depth(floor)
            self.assertAlmostEqual(sum(weights.values()), 100.0, delta=0.5, msg=floor)
            self.assertTrue(set(weights) <= pool_of[floor], (floor, set(weights) - pool_of[floor]))

    def test_key_depth_rotas(self):
        self.assertEqual(weighted_depth_top(6), "skeleton")
        self.assertEqual(weighted_depth_top(21), "succubus")
        self.assertEqual(weighted_depth_top(26), "demon")

    def test_rare_variants_stay_two_percent(self):
        rng = random.Random(42)
        rare = total = 0
        for _ in range(4000):
            monster = make_monster("rat", 0.0, 0.0, 1)
            maybe_rare_variant(monster, rng)
            rare += int(getattr(monster, "rare_variant", False))
            total += 1
        self.assertAlmostEqual(rare / total, 0.02, delta=0.01)
        self.assertIn("rat", RARE_VARIANTS)


def weighted_depth_top(depth: int) -> str:
    table = spawn_weights_for_depth(depth)
    return max(table, key=table.get)


class TestPreservedUniqueRules(unittest.TestCase):
    def test_base_classes_and_subclasses_are_unchanged(self):
        self.assertEqual(len(HERO_CLASSES), 4)
        self.assertEqual(set(SUBCLASSES), {"gladiator", "kensai",
                                           "bergyilkos", "szabadfuto",
                                       "vador", "mesterlovesz",
                                       "nekromanta", "warlock"})

    def test_upgrade_and_curse_scales(self):
        self.assertEqual(MAX_UPGRADE, 20)
        self.assertEqual(MAX_CURSE, 3)

    def test_succubus_rules(self):
        self.assertEqual(SUCCUBUS_BLINK_COOLDOWN, 10.0)
        self.assertAlmostEqual(SUCCUBUS_CHARM_CHANCE, 0.33)
        self.assertEqual(SUCCUBUS_CHARM_DURATION, 10.0)

    def test_gladiator_kai_and_yog(self):
        self.assertEqual(COMBO_TIMEOUT, 7.5)
        self.assertEqual(COMBO_STEP, 3)
        self.assertEqual(len(COMBO_DEFS), 7)
        self.assertEqual(ABILITIES["kai"].cooldown, 75.0)
        self.assertEqual(ABILITIES["kai"].status_duration, 10.0)
        self.assertNotIn("yog_dzewa", ENEMY_XP)
        self.assertEqual(YOG_MODEL_SCALE, 0.65)
        self.assertEqual(YOG_HITBOX_RADIUS, 26)

    def test_piranha_rules(self):
        piranha = TEMPLATES["piranha"]
        self.assertIn("meat", piranha.loot)
        self.assertIn("aquatic", piranha.traits)
        self.assertEqual(piranha.reach, 1.0)


class TestSPDCategoryDeck(unittest.TestCase):
    """SPD ``Generator.random()`` category deck: real decreasing weights."""

    def test_deck_weights_decrease_and_reset_with_deck_swap(self):
        deck = parity.CategoryDeck(random.Random(11), using_first=True)
        self.assertEqual(deck.total(), 25.0)
        before = deck.snapshot()
        drawn = deck.draw()
        self.assertEqual(deck.probs[drawn], before[drawn] - 1.0)
        self.assertEqual(deck.total(), 24.0)
        for _ in range(24):
            deck.draw()
        self.assertEqual(deck.total(), 0.0)
        first_before = deck.using_first
        deck.draw()  # empty deck: switch to the second deck and refill
        self.assertNotEqual(deck.using_first, first_before)
        self.assertEqual(deck.total(), 24.0)

    def test_full_deck_matches_spd_folded_category_totals(self):
        # potion 8, scroll 8, gear 6 (WEAPON 2 + ARMOR 2/1 + MISSILE 1/2 +
        # RING 1 / ARTIFACT 1), food 1 (for STONE 1), seed 1, wand 1.
        for using_first in (True, False):
            deck = parity.CategoryDeck(random.Random(3), using_first=using_first)
            counts = {"potion": 0, "scroll": 0, "food": 0, "seed": 0,
                      "gear": 0, "wand": 0}
            for _ in range(25):
                counts[deck.draw()] += 1
            self.assertEqual(counts, {"potion": 8, "scroll": 8, "food": 1, "seed": 1,
                                      "gear": 6, "wand": 1})

    def test_floor_deck_is_deterministic_and_decays_with_depth(self):
        gen = DungeonGenerator(seed=4242)
        self.assertEqual(gen._floor_loot_deck(7).snapshot(),
                         DungeonGenerator(seed=4242)._floor_loot_deck(7).snapshot())
        self.assertNotEqual(gen._floor_loot_deck(7).total(),
                            gen._floor_loot_deck(1).total())
        self.assertGreaterEqual(gen._floor_loot_deck(30).total(), 0.0)


class TestSPDRoomKeysAndGoldenMimic(unittest.TestCase):
    @staticmethod
    def _room_at(level, x: float, y: float):
        from game.config import TILE
        tx, ty = int(x // TILE), int(y // TILE)
        for room in level.rooms:
            if room.contains(tx, ty):
                return room
        return None

    def test_every_lock_has_its_key_in_another_room(self):
        gen = DungeonGenerator(seed=4242)
        for floor in range(1, 27):
            level = gen.generate(floor)
            for chest in level.chests:
                if getattr(chest, "diamond_locked", False):
                    key = "diamond_key"
                elif getattr(chest, "locked", False):
                    key = "floor_key"
                else:
                    continue
                chest_room = self._room_at(level, chest.x, chest.y)
                spots = [item for item in level.items if getattr(item, "key", "") == key]
                spots += [pile for pile in level.bone_piles
                          if getattr(pile, "special_key", None) == key]
                self.assertTrue(spots, (floor, key))
                rooms = [self._room_at(level, s.x, s.y) for s in spots]
                self.assertTrue(all(r is not chest_room for r in rooms),
                                (floor, key, "key must not sit in the locked room"))
                self.assertIsNotNone(level.key_rooms.get(key), (floor, key))
                self.assertIsNot(level.key_rooms[key], chest_room, (floor, key))

    def test_late_passes_cannot_bring_a_key_back_to_its_lock(self):
        gen = DungeonGenerator(seed=4242)
        level = gen.generate(6)
        chest = next(c for c in level.chests if getattr(c, "locked", False))
        room = self._room_at(level, chest.x, chest.y)
        key = next(i for i in level.items if i.key == "floor_key")
        key.x, key.y = chest.x, chest.y
        level.altars.clear()
        level.special_rooms["altar"] = room
        gen._settle_keys_and_altars(level, 6)
        self.assertIsNot(self._room_at(level, key.x, key.y), room)
        self.assertNotIn("altar", level.special_rooms)

    def test_locked_and_diamond_chests_follow_the_golden_mimic_rule(self):
        gen = DungeonGenerator(seed=991)
        for floor in (1, 2, 10, 19, 25):
            level = gen.generate(floor)
            for chest in level.chests:
                locked_kind = (getattr(chest, "diamond_locked", False)
                               or getattr(chest, "locked", False))
                if not locked_kind:
                    continue
                if floor == 1:
                    self.assertFalse(chest.mimic, "depth 1 has no golden mimic")
                if chest.mimic:
                    self.assertTrue(chest.golden_mimic,
                                    "locked/diamond chest can only be a golden mimic")
                if chest.golden_mimic:
                    self.assertTrue(chest.mimic)

    def test_golden_mimic_rates_follow_the_spd_chances(self):
        from types import SimpleNamespace
        gen = DungeonGenerator(seed=1)
        level = SimpleNamespace(floor=10)
        rng = random.Random(7)
        locked_hits = sum(gen._roll_locked_mimic(rng, level) for _ in range(4000))
        self.assertAlmostEqual(locked_hits / 4000, parity.GOLDEN_MIMIC_CHANCE, delta=0.02)
        level_one = SimpleNamespace(floor=1)
        self.assertFalse(any(gen._roll_locked_mimic(rng, level_one)
                             for _ in range(2000)))
        self.assertEqual(parity.golden_branch_chance(["horned_helmet"]), 0.5)
        self.assertEqual(parity.golden_branch_chance(["sword+0"]), 0.0)
        self.assertAlmostEqual(parity.golden_branch_chance(["sword+1"]), 1 / 3, places=5)
        unique_hits = sum(gen._roll_golden_mimic(rng, level, ["horned_helmet"])
                          for _ in range(6000))
        self.assertAlmostEqual(unique_hits / 6000, 0.05, delta=0.015)
        plain_hits = sum(gen._roll_golden_mimic(rng, level, ["small_heal"])
                         for _ in range(3000))
        self.assertEqual(plain_hits, 0)
        prop_unique = sum(gen._roll_prop_chest_mimic(rng, level, ["horned_helmet"])[0]
                          for _ in range(6000))
        self.assertAlmostEqual(prop_unique / 6000, 0.05 + 0.95 * 0.05, delta=0.02)

    def test_golden_mimic_opens_without_key_and_keeps_unique_loot(self):
        from game.game import Game
        from game.core.world import Chest
        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        chest = Chest(x=game.level.start[0], y=game.level.start[1],
                      loot=["horned_helmet", "upgrade_scroll"], gold=10,
                      locked=True, diamond_locked=True, key_floor=game.floor,
                      mimic=True, golden_mimic=True, generated=True)
        game.level.chests.append(chest)
        keys_before = set(game.player.keys)
        game._open_chest(chest)
        self.assertTrue(chest.consumed)
        self.assertEqual(game.player.keys, keys_before, "golden mimic uses no key")
        mimics = [e for e in game.level.entities if getattr(e, "golden_mimic", False)]
        self.assertEqual(len(mimics), 1)
        self.assertIn("horned_helmet+1", mimics[0].mimic_loot)    # polished
        # Ground-only rule: the upgrade scroll never spawns in a Mimic, even
        # when a chest carries one in a synthetic test setup.
        self.assertNotIn("upgrade_scroll", mimics[0].mimic_loot)


class TestContainerLootAndPassageSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = []
        for seed in (4242, 77):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                level.open_exit_wall()      # floor 26: sealed until the boss dies
                cls.levels.append((seed, floor, level))

    def test_no_loose_loot_on_or_beside_chests_and_bone_piles(self):
        from game.config import TILE
        for seed, floor, level in self.levels:
            containers = list(level.chests) + list(level.bone_piles)
            for item in level.items:
                for container in containers:
                    self.assertFalse(
                        abs(item.x - container.x) <= TILE * 1.05
                        and abs(item.y - container.y) <= TILE * 1.05,
                        f"seed {seed} floor {floor}: {item.key} lies beside a container")

    def test_rooms_reachable_doors_real_walls_stairs_clear(self):
        import math
        from collections import deque
        from game.config import TILE
        from game.core.world import CHASM, DOOR, PILLAR, SOLID, WALL
        blocked = SOLID | {CHASM}
        for seed, floor, level in self.levels:
            start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
            seen = {start}
            queue = deque([start])
            while queue:
                x, y = queue.popleft()
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nxt = (x + ox, y + oy)
                    if nxt in seen or not level.in_bounds(*nxt):
                        continue
                    if level.tile(*nxt) in blocked:
                        continue
                    seen.add(nxt)
                    queue.append(nxt)
            for room in level.rooms:
                self.assertTrue(any((tx, ty) in seen
                                    for ty in range(room.y, room.y + room.h)
                                    for tx in range(room.x, room.x + room.w)),
                                f"seed {seed} floor {floor}: unreachable room {room}")
            for pos in (level.stairs, level.stairs_up):
                tx, ty = int(pos[0] // TILE), int(pos[1] // TILE)
                self.assertNotIn(level.tile(tx, ty), blocked,
                                 f"seed {seed} floor {floor}: blocked staircase")
                self.assertIn((tx, ty), seen,
                              f"seed {seed} floor {floor}: unreachable staircase")
                for trap in level.traps:
                    self.assertGreater(math.hypot(trap.x - pos[0], trap.y - pos[1]),
                                       TILE * 1.05,
                                       f"seed {seed} floor {floor}: trap on staircase")
            for ty in range(level.h):
                for tx in range(level.w):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    self.assertTrue(
                        (level.tile(tx - 1, ty) == WALL and
                         level.tile(tx + 1, ty) == WALL) or
                        (level.tile(tx, ty - 1) == WALL and
                         level.tile(tx, ty + 1) == WALL),
                        f"seed {seed} floor {floor}: door without real walls")
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        self.assertNotIn(level.tile(tx + ox, ty + oy), (CHASM, PILLAR),
                                         f"seed {seed} floor {floor}: obstacle at door")


class TestPotionAndScrollAppearanceSync(unittest.TestCase):
    def test_fixed_potions_never_shuffle_and_others_do(self):
        from game.data import spd_parity as parity
        from game.data.items import POTION_COLOR_NAMES, POTION_KEYS, SCROLL_KEYS, SCROLL_RUNES, build_run_appearances
        fixed = parity.SHUFFLE_FIXED_POTIONS
        self.assertEqual(fixed, frozenset({"small_heal", "heal_potion",
                                           "greater_heal", "antidote"}))
        signatures = set()
        for seed in (1, 2, 3, 4242, 77):
            colors, runes = build_run_appearances(seed)
            for key in fixed:
                self.assertEqual(colors[key], POTION_COLOR_NAMES[key])
            pool = [key for key in POTION_KEYS if key not in fixed]
            self.assertEqual(sorted(colors[key] for key in pool),
                             sorted(POTION_COLOR_NAMES[key] for key in pool))
            self.assertEqual(sorted(runes[key] for key in SCROLL_KEYS),
                             sorted(SCROLL_RUNES[key] for key in SCROLL_KEYS))
            signatures.add(tuple(colors[key] for key in POTION_KEYS))
        self.assertGreater(len(signatures), 1)

    def test_potion_colour_name_and_model_always_match(self):
        from types import SimpleNamespace
        from game.data import spd_parity as parity
        from game.data.items import (
            POTION_COLOR_RGB, POTION_KEYS, build_run_appearances,
            item_display_color, item_display_name, item_visual, potion_color_for,
        )
        from game.render3d.models import build_model
        for seed in (1, 2, 3, 4242, 77):
            colors, runes = build_run_appearances(seed)
            player = SimpleNamespace(potion_colors=colors, scroll_runes=runes,
                                     identified_potions=set(),
                                     identified_scrolls=set())
            for key in POTION_KEYS:
                colour = potion_color_for(key, player)
                self.assertIn(colour, item_display_name(key, player))
                self.assertIn("színű varázsital", item_display_name(key, player))
                rgb = item_display_color(key, player)
                self.assertEqual(rgb, POTION_COLOR_RGB[colour])
                visual = item_visual(key, player)
                if key in parity.SHUFFLE_FIXED_POTIONS:
                    self.assertEqual(visual, f"item_{key}")
                else:
                    self.assertEqual(visual, "item_potion")
                    mesh = build_model(visual, rgb)
                    self.assertIn(rgb, {face.color for face in mesh.faces},
                                  f"seed {seed} {key}: model colour mismatch")

    def test_scroll_rune_name_and_mesh_always_match(self):
        from types import SimpleNamespace
        from game.data.items import (
            SCROLL_KEYS, SCROLL_RUNES, build_run_appearances,
            item_display_name, item_visual, scroll_rune_for,
        )
        for seed in (1, 2, 3, 4242, 77):
            colors, runes = build_run_appearances(seed)
            player = SimpleNamespace(potion_colors=colors, scroll_runes=runes,
                                     identified_potions=set(),
                                     identified_scrolls=set())
            for key in SCROLL_KEYS:
                rune = scroll_rune_for(key, player)
                name = item_display_name(key, player)
                if rune == "SKULL":
                    self.assertEqual(name, "Fekete tekercs vörös koponyajellel")
                else:
                    self.assertIn(rune, name)
                canonical = next(scroll_key for scroll_key, carved
                                 in SCROLL_RUNES.items() if carved == rune)
                self.assertEqual(item_visual(key, player),
                                 f"item_scroll_{canonical}")

    def test_descriptions_do_not_hardcode_potion_colours(self):
        from game.data.items import CONSUMABLES
        for key in ("experience", "haste", "might", "corrosive_gas"):
            text = CONSUMABLES[key].description.lower()
            for word in ("arany", "narancs", "borostyán", "sárgászöld"):
                self.assertNotIn(word, text, (key, word))


if __name__ == "__main__":
    unittest.main()
