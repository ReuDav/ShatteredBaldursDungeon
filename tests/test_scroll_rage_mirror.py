"""Scroll of Mirror Image, Scroll of Rage, floor-bound effects and rage shuffle."""

import math
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.combat_engine import (  # noqa: E402
    CombatEngine, MIRROR_IMAGE_LIMIT, RAGE_SPAWN_MULTIPLIER,
)
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dice_and_rules import DiceRoller, attack_roll  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.save_txt import apply_save, parse_save, serialize_game  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import FLOOR, WALL, Level  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.classes import HERO_CLASSES, SUBCLASSES  # noqa: E402
from game.data.items import (  # noqa: E402
    CONSUMABLES, SCROLL_KEYS, SCROLL_RUNES, build_run_appearances,
    item_display_name, scroll_rune_for,
)
from game.data.zones import zone_for  # noqa: E402
from game.game import Game  # noqa: E402


def open_level():
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(hero_class="harcos", seed=7):
    level = open_level()
    player = Player(*level.start, hero_class)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


class _AudioSpy:
    def __init__(self):
        self.calls = []

    def play_sfx(self, name, volume=1.0):
        self.calls.append((name, volume))


class TestFloorBoundEffects(unittest.TestCase):
    def tearDown(self):
        self.game.audio.shutdown()

    def test_effects_pause_on_descent_and_resume_on_return(self):
        self.game = Game(seed=99)
        self.game.start_new_game("harcos", seed=99)
        player = self.game.player
        player.statuses.add(make_effect("burn", duration=6.0))
        player.statuses.add(make_effect("shield", duration=8.0, ac_bonus=2))
        player.statuses.add(make_effect("battle_cry", duration=12.0))
        burn_left = player.statuses.get("burn").remaining
        self.game.load_floor(2, intro=False)
        # The old floor's effects are hidden and do not tick on floor 2.
        self.assertEqual(player.statuses.effects, {})
        for _ in range(12):
            self.game.engine.update(0.05)
        stashed = self.game.floor_effects[1]
        self.assertEqual(set(stashed), {"burn", "shield", "battle_cry"})
        self.assertAlmostEqual(stashed["burn"].remaining, burn_left, places=4)
        # A save made on floor 2 keeps the paused floor-1 effects.
        data = parse_save(serialize_game(self.game))
        fresh = Game(seed=5)
        fresh.start_new_game("harcos", seed=5)
        apply_save(fresh, data)
        self.assertEqual(fresh.floor, 2)
        self.assertEqual(fresh.player.statuses.effects, {})
        fresh.load_floor(1, intro=False)
        restored = fresh.player.statuses.effects
        self.assertEqual(set(restored), {"burn", "shield", "battle_cry"})
        self.assertAlmostEqual(restored["burn"].remaining, burn_left, places=1)
        self.assertEqual(restored["shield"].ac_mod, -2)
        fresh.audio.shutdown()


class TestMirrorImageScroll(unittest.TestCase):
    def test_two_copies_max_two_per_floor_and_stats(self):
        level, player, engine = fresh_engine()
        player.inventory["mirror_image"] = 3
        self.assertTrue(engine.use_item("mirror_image"))
        copies = [e for e in level.entities if getattr(e, "is_mirror_image", False)]
        self.assertEqual(len(copies), MIRROR_IMAGE_LIMIT)
        self.assertEqual(len(level.mirror_images), 2)
        self.assertEqual(engine.mirror_image_count(), 2)
        for copy in copies:
            self.assertEqual(copy.max_hp, 1)
            self.assertEqual(copy.hp, 1)
            self.assertEqual(copy.body_alpha, 191)
            self.assertAlmostEqual(copy.opacity, 0.75)
            self.assertAlmostEqual(copy.attack_chance_multiplier, 1.25)
            self.assertAlmostEqual(copy.evade_multiplier, 1.25)
            self.assertEqual(copy.team, player.team)
        # One point of damage dissolves a copy and frees its slot at once.
        victim = copies[0]
        dealt = engine.apply_damage(victim, 1, "physical", None)
        self.assertEqual(dealt, 1)
        self.assertFalse(victim.alive)
        self.assertNotIn(victim, level.entities)
        self.assertNotIn(victim, level.mirror_images)
        self.assertEqual(engine.mirror_image_count(), 1)
        # Using the scroll again refills up to two and reuses the pooled copy.
        player.use_cooldown = 0.0
        self.assertTrue(engine.use_item("mirror_image"))
        self.assertEqual(engine.mirror_image_count(), 2)
        self.assertIn(victim, level.entities)
        # With two alive copies the scroll is not consumed at all.
        player.use_cooldown = 0.0
        before = player.item_count("mirror_image")
        self.assertFalse(engine.use_item("mirror_image"))
        self.assertEqual(player.item_count("mirror_image"), before)
        self.assertEqual(engine.mirror_image_count(), 2)

    def test_copies_fight_for_the_hero(self):
        level, player, engine = fresh_engine()
        player.inventory["mirror_image"] = 1
        self.assertTrue(engine.use_item("mirror_image"))
        copy = level.mirror_images[0]
        enemy = make_monster("goblin", player.x + 5 * TILE, player.y, 1)
        enemy.home = (enemy.x, enemy.y)
        level.entities.append(enemy)
        copy.x, copy.y = enemy.x - 20.0, enemy.y
        copy.attack_cooldown = 0.0
        engine._update_mirror_images(0.05)
        self.assertIsNotNone(copy.pending)
        self.assertIs(copy.pending.target, enemy)

    def test_attack_and_evade_multipliers_raise_the_hit_chance(self):
        def hits(**kwargs):
            roller = DiceRoller(4242)
            return sum(1 for _ in range(3000)
                       if attack_roll(roller, thac0=20, ac=10, **kwargs).hit)

        base = hits()
        boosted = hits(hit_multiplier=1.25)
        dodged = hits(evade_multiplier=1.25)
        self.assertGreater(boosted, base)
        self.assertLess(dodged, base)
        self.assertAlmostEqual(boosted / base, 1.25, delta=0.10)
        self.assertAlmostEqual(dodged / base, 0.80, delta=0.10)


class TestRageScroll(unittest.TestCase):
    def test_rage_scroll_shout_wave_target_and_spawn_multiplier(self):
        level, player, engine = fresh_engine(seed=11)
        engine.audio = _AudioSpy()
        monster = make_monster("goblin", player.x + 4 * TILE, player.y, 1)
        monster.home = (monster.x, monster.y)
        level.entities.append(monster)
        player.inventory["rage"] = 1
        self.assertTrue(engine.use_item("rage"))
        self.assertGreater(level.rage_timer, 0.0)
        self.assertAlmostEqual(level.spawn_multiplier, RAGE_SPAWN_MULTIPLIER)
        self.assertEqual(level.scaled_spawn_budget(5), 6)
        self.assertIn(("rage", 1.0), engine.audio.calls)
        red_waves = [q for q in engine.quakes if q.get("color", (0, 0, 0))[0] > 150
                     and q.get("delay", 0.0) > 0.0]
        self.assertGreaterEqual(len(red_waves), 2)
        self.assertTrue(monster.aggro)
        self.assertEqual(monster.rage_target, (player.x, player.y))
        self.assertGreaterEqual(monster.aggro_range, 30.0)
        # Enemies start moving toward the reading point.
        before = math.hypot(monster.x - player.x, monster.y - player.y)
        for _ in range(12):
            engine.update(0.05)
        after = math.hypot(monster.x - player.x, monster.y - player.y)
        self.assertLess(after, before)
        # Wandering is faster and lasts longer while the rage is active.
        monster.wander_timer = 0.0
        engine._wander_step(monster, 0.0)
        self.assertGreaterEqual(monster.wander_timer, 0.45)
        self.assertLessEqual(monster.wander_timer, 1.5)
        # When the rage ends the spawn multiplier returns to 1.0.
        level.rage_timer = 0.01
        engine.update(0.05)
        self.assertEqual(level.spawn_multiplier, 1.0)
        self.assertIsNone(monster.rage_target)
        self.assertEqual(level.scaled_spawn_budget(5), 5)

    def test_rage_sfx_maps_to_shout_and_files_exist(self):
        from game.audio import sfx_path, spd_sfx_name
        self.assertEqual(spd_sfx_name("rage"), "challenge")
        self.assertEqual(spd_sfx_name("mirror_image"), "meld")
        self.assertTrue(sfx_path("rage").exists())
        self.assertTrue(sfx_path("mirror_image").exists())


class TestScrollShelfAndShuffle(unittest.TestCase):
    def test_full_scroll_set_and_per_run_name_shuffle(self):
        required = {"identify", "upgrade_scroll", "remove_curse", "mirror_image",
                    "teleportation", "terror", "rage", "lullaby",
                    "psionic_blast", "recharging", "magic_mapping",
                    "enchantment"}
        self.assertLessEqual(required, set(SCROLL_KEYS))
        self.assertEqual(CONSUMABLES["rage"].name, "Düh tekercse")
        self.assertEqual(len(set(SCROLL_RUNES.values())), len(SCROLL_RUNES))
        self.assertLessEqual(set(SCROLL_KEYS), set(SCROLL_RUNES))
        colors_a, runes_a = build_run_appearances(11)
        colors_b, runes_b = build_run_appearances(22)
        self.assertNotEqual(runes_a, runes_b)
        self.assertEqual(sorted(runes_a[k] for k in SCROLL_KEYS),
                         sorted(SCROLL_RUNES[k] for k in SCROLL_KEYS))
        player = SimpleNamespace(potion_colors=colors_a, scroll_runes=runes_a,
                                 identified_potions={"heal_potion"},
                                 identified_scrolls=set())
        label = item_display_name("rage", player)
        self.assertNotIn("Düh", label)
        self.assertIn(scroll_rune_for("rage", player), label)
        self.assertEqual(scroll_rune_for("rage", player),
                         scroll_rune_for("rage", player))


class TestHarcosStarterKit(unittest.TestCase):
    def test_warrior_has_no_starting_helm_or_shield(self):
        for key in ("harcos", "gladiator", "kensai"):
            cls = HERO_CLASSES.get(key) or SUBCLASSES[key]
            self.assertIsNone(cls.helm, key)
            self.assertIsNone(cls.shield, key)
        hero = Player(0, 0, "harcos")
        self.assertIsNone(hero.helm_key)
        self.assertIsNone(hero.shield_key)
        self.assertEqual(hero.stats["STR"], 10)
        self.assertEqual(hero.armor_key, "cloth")
        self.assertEqual(hero.item_count("horned_helmet"), 0)
        self.assertEqual(hero.item_count("buckler"), 0)
        self.assertEqual(hero.weapon_key, "worn_shortsword")


if __name__ == "__main__":
    unittest.main()
