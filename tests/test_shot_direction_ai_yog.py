"""Shot direction, chasm-aware enemy AI, ranged aggro and Yog-Dzewa scale.

Focused regression tests for:
* neither the hero nor enemies can fire/throw/cast an aimed attack backwards,
* enemies steer around chasms (including diagonal pairs) and never route
  through the void,
* a ranged weapon, ability or harmful thrown draught provokes the target,
  including distant monsters and passive bosses, so it hunts the hero,
* Yog-Dzewa renders at scale 0.65 with a hitbox that matches its visible mesh.
"""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.tengu import Tengu  # noqa: E402
from game.bosses.yog_dzewa import YogDzewa  # noqa: E402
from game.config import TILE, YOG_HITBOX_RADIUS, YOG_MODEL_SCALE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.pathfinding import find_path  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL, Level  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.data.zones import zone_for  # noqa: E402
from game.render3d.models import model_for_entity  # noqa: E402


def open_level():
    """A 24x24 walled room with a wide, monster-free floor."""
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(hero_class=None, seed=7):
    level = open_level()
    player = Player(*level.start, hero_class)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


def dummy(engine, x, y, hp=500):
    monster = Monster(x, y, name="Gyakorlóbábú", team="enemy", max_hp=hp, ac=10,
                      thac0=20, attack=None, ai_kind="stationary", sprite="dummy")
    engine.level.entities.append(monster)
    return monster


def run_for(engine, seconds, dt=0.05):
    for _ in range(int(math.ceil(seconds / dt))):
        engine.update(dt)


class TestShotDirection(unittest.TestCase):
    def test_hero_cannot_shoot_a_ranged_weapon_backwards(self):
        level, player, engine = fresh_engine()
        ranged_key = next(key for key, weapon in WEAPONS.items() if weapon.ranged)
        player.add_item(ranged_key, 1)
        self.assertTrue(player.equip(ranged_key))
        self.assertTrue(player.attack_style().ranged)
        behind = dummy(engine, player.x - 2 * TILE, player.y)
        player.facing = (1.0, 0.0)
        player.attack_cooldown = 0.0
        self.assertFalse(engine.player_attack(behind))
        self.assertIsNone(player.pending)
        self.assertEqual(engine.projectiles, [])
        # Once the hero faces the target, the shot is allowed.
        player.facing = (-1.0, 0.0)
        self.assertTrue(engine.player_attack(behind))
        self.assertIsNotNone(player.pending)

    def test_hero_cannot_throw_a_weapon_or_potion_backwards(self):
        level, player, engine = fresh_engine()
        player.facing = (1.0, 0.0)
        player.add_item("dart", 1)
        left = (player.x - 3 * TILE, player.y)
        self.assertFalse(engine.throw_weapon("dart", left))
        self.assertEqual(player.item_count("dart"), 1)
        self.assertEqual(engine.projectiles, [])

        player.add_item("toxic_gas", 1)
        player.identified_potions.add("toxic_gas")
        self.assertFalse(engine.throw_potion("toxic_gas", *left))
        self.assertEqual(player.item_count("toxic_gas"), 1)
        self.assertEqual(engine.ground_effects, [])

        # Facing the aim point makes both throws valid.
        player.facing = (-1.0, 0.0)
        self.assertTrue(engine.throw_weapon("dart", left))
        self.assertTrue(engine.throw_potion("toxic_gas", *left))

    def test_hero_cannot_cast_an_aimed_ability_backwards(self):
        level, player, engine = fresh_engine(hero_class="varazslo")
        target = dummy(engine, player.x - 4 * TILE, player.y)
        player.facing = (1.0, 0.0)
        self.assertFalse(engine.begin_ability("arcane_missile",
                                              aim=(target.x, target.y)))
        self.assertIsNone(player.pending)
        self.assertFalse(player.cooldowns.get("arcane_missile", 0.0) > 0.0)
        player.facing = (-1.0, 0.0)
        self.assertTrue(engine.begin_ability("arcane_missile",
                                             aim=(target.x, target.y)))
        self.assertIsNotNone(player.pending)

    def test_area_abilities_work_backwards_and_targeted_ones_need_facing(self):
        # Wizard area effects hit enemies behind the hero without turning.
        level, player, engine = fresh_engine(hero_class="varazslo", seed=17)
        frost_target = dummy(engine, player.x - 2 * TILE, player.y)
        chain_target = dummy(engine, player.x - 4 * TILE, player.y + TILE)
        player.facing = (1.0, 0.0)
        self.assertTrue(engine.begin_ability("frost_nova"))
        run_for(engine, 0.6)
        self.assertLess(frost_target.hp, frost_target.max_hp)
        self.assertTrue(engine.begin_ability("chain_lightning",
                                             aim=(chain_target.x, chain_target.y)))
        run_for(engine, 0.6)
        self.assertLess(chain_target.hp, chain_target.max_hp)

        # Rogue smoke bomb is also an area effect: no facing needed.
        level, rogue, rogue_engine = fresh_engine(hero_class="zsivany", seed=19)
        behind = dummy(rogue_engine, rogue.x - 1.5 * TILE, rogue.y)
        rogue.facing = (1.0, 0.0)
        self.assertTrue(rogue_engine.begin_ability("smoke_bomb"))
        run_for(rogue_engine, 0.3)
        self.assertTrue(behind.statuses.has("blind"))

        # Targeted strike and projectile abilities still require facing.
        level, fighter, fighter_engine = fresh_engine(hero_class="harcos", seed=21)
        close = dummy(fighter_engine, fighter.x - 1.2 * TILE, fighter.y)
        fighter.facing = (1.0, 0.0)
        self.assertFalse(fighter_engine.begin_ability("power_strike",
                                                      aim=(close.x, close.y)))
        self.assertIsNone(fighter.pending)

    def test_enemy_ranged_attack_turns_instead_of_firing_backwards(self):
        level, player, engine = fresh_engine()
        monster = make_monster("cultist", player.x + 3 * TILE, player.y, 1)
        monster.hp = monster.max_hp = 500
        monster.facing = (1.0, 0.0)      # back turned to the hero on the left
        monster.attack_cooldown = 0.0
        level.entities.append(monster)
        engine._monster_decide(monster, monster.attack, monster.distance_tiles(player))
        self.assertIsNone(monster.pending)
        self.assertEqual(engine.projectiles, [])
        self.assertLess(monster.facing[0], -0.9)
        # Next decision, now facing the hero, the windup can start.
        monster.attack_cooldown = 0.0
        engine._monster_decide(monster, monster.attack, monster.distance_tiles(player))
        self.assertIsNotNone(monster.pending)
        # Direct firing is also refused while the target is behind.
        monster.pending = None
        monster.facing = (1.0, 0.0)
        self.assertFalse(engine.fire_projectile(
            monster, monster.attack, (player.x, player.y)))
        self.assertEqual(engine.projectiles, [])

    def test_evil_eye_must_turn_before_its_beam(self):
        level, player, engine = fresh_engine()
        eye = make_monster("evil_eye", player.x + 4 * TILE, player.y, 4)
        eye.hp = eye.max_hp = 500
        eye.facing = (1.0, 0.0)
        eye.attack_cooldown = 0.0
        level.entities.append(eye)
        engine._monster_decide(eye, eye.attack, eye.distance_tiles(player))
        self.assertEqual(engine.beams, [])
        self.assertLess(eye.facing[0], -0.9)
        eye.attack_cooldown = 0.0
        engine._monster_decide(eye, eye.attack, eye.distance_tiles(player))
        self.assertEqual(len(engine.beams), 1)


class TestRangedProvocation(unittest.TestCase):
    def test_ranged_projectile_hit_makes_a_distant_monster_chase(self):
        level, player, engine = fresh_engine(hero_class="varazslo", seed=11)
        goblin = make_monster("goblin", player.x + 10 * TILE, player.y, 1)
        goblin.hp = goblin.max_hp = 500
        # Idle monsters now patrol; hold this one still during the windup so
        # the aimed bolt hits, then the wound wakes its AI for the chase.
        goblin.no_ai = True
        level.entities.append(goblin)
        self.assertGreater(goblin.distance_tiles(player), goblin.aggro_range)
        self.assertFalse(getattr(goblin, "provoked", False))
        player.facing = (1.0, 0.0)
        self.assertTrue(engine.begin_ability("arcane_missile",
                                             aim=(goblin.x, goblin.y)))
        for _ in range(90):
            engine.update(0.02)
            if getattr(goblin, "provoked", False):
                break
        self.assertTrue(goblin.provoked)
        self.assertTrue(goblin.aggro)
        self.assertLess(goblin.hp, goblin.max_hp)
        start_x = goblin.x
        run_for(engine, 1.0)
        self.assertLess(goblin.x, start_x - TILE * 0.8)

    def test_harmful_thrown_potion_provokes_an_enemy_in_the_cloud(self):
        level, player, engine = fresh_engine(seed=13)
        goblin = make_monster("goblin", player.x + 9 * TILE, player.y, 1)
        goblin.hp = goblin.max_hp = 500
        level.entities.append(goblin)
        player.facing = (1.0, 0.0)
        player.add_item("toxic_gas", 1)
        player.identified_potions.add("toxic_gas")
        self.assertTrue(engine.throw_potion("toxic_gas", goblin.x, goblin.y))
        start_x = goblin.x
        engine.update(0.05)
        self.assertTrue(goblin.provoked)
        run_for(engine, 0.7, dt=0.05)
        self.assertLess(goblin.x, start_x - TILE * 0.4)
        self.assertTrue(goblin.statuses.has("poison") or goblin.hp < goblin.max_hp)

    def test_wounded_passive_boss_wakes_up(self):
        level, player, engine = fresh_engine(seed=17)
        tengu = Tengu(player.x + 10 * TILE, player.y, floor=10)
        tengu.hp = tengu.max_hp = 900
        level.entities.append(tengu)
        self.assertTrue(tengu.no_ai)
        engine.apply_damage(tengu, 12, "physical", player)
        self.assertTrue(tengu.provoked)
        self.assertTrue(tengu.aggro)
        self.assertTrue(tengu.alerted)
        self.assertFalse(tengu.no_ai)
        # Like SPD's Tengu he never walks: the wound makes him jump once,
        # after that he stands and throws.
        engine.update(0.05)
        start = (tengu.x, tengu.y)
        run_for(engine, 0.9)
        self.assertEqual((tengu.x, tengu.y), start)


class TestChasmAwareAI(unittest.TestCase):
    def _barrier_level(self, gap_y=8):
        level = open_level()
        for y in range(6, 18):
            if y != gap_y:
                level.tiles[y][11] = CHASM
        return level

    def test_enemy_path_never_falls_back_across_a_chasm(self):
        level = self._barrier_level(gap_y=-1)
        start = (8 * TILE, 10 * TILE)
        end = (14 * TILE, 10 * TILE)
        self.assertEqual(find_path(level, start[0], start[1], end[0], end[1],
                                   radius=11, allow_chasm_fallback=False), [])
        # The hero's jump fallback is still available when requested.
        self.assertTrue(find_path(level, start[0], start[1], end[0], end[1],
                                  radius=11, allow_chasm_fallback=True))

    def test_chasing_enemy_walks_around_a_chasm_barrier(self):
        level = self._barrier_level(gap_y=8)
        player = Player(8 * TILE, 12 * TILE)
        engine = CombatEngine(level, player, CombatLog(), seed=19)
        goblin = make_monster("goblin", 14 * TILE, 12 * TILE, 1)
        goblin.hp = goblin.max_hp = 500
        level.entities.append(goblin)
        start_x = goblin.x
        for _ in range(100):
            engine.update(0.05)
            tile = level.tile_at_px(goblin.x, goblin.y)
            self.assertNotEqual(tile, CHASM)
            self.assertTrue(level.can_stand(goblin.x, goblin.y, goblin.radius))
        self.assertLess(goblin.x, start_x - 2 * TILE)
        # It took the dry detour through the gap, never the blocked row.
        self.assertLess(goblin.x, 11 * TILE)

    def test_enemy_does_not_wedge_between_two_diagonal_chasms(self):
        level = open_level()
        level.tiles[10][10] = CHASM
        level.tiles[11][11] = CHASM
        start = ((10 + 0.5) * TILE, (11 + 0.5) * TILE)
        goal = ((11 + 0.5) * TILE, (10 + 0.5) * TILE)
        path = find_path(level, start[0], start[1], goal[0], goal[1],
                         radius=11, allow_chasm_fallback=False)
        self.assertTrue(path)
        nodes = [(int(start[0] // TILE), int(start[1] // TILE))]
        nodes += [(int(px // TILE), int(py // TILE)) for px, py in path]
        for tx, ty in nodes:
            self.assertNotEqual(level.tile(tx, ty), CHASM)
        for (ax, ay), (bx, by) in zip(nodes, nodes[1:]):
            if abs(ax - bx) == 1 and abs(ay - by) == 1:
                # No diagonal squeeze whose two side tiles are the chasm pair.
                self.assertTrue(
                    level.tile(bx, ay) != CHASM and level.tile(ax, by) != CHASM)

        # AI movement through the same diagonal pinch never enters a chasm.
        player = Player(goal[0], goal[1])
        engine = CombatEngine(level, player, CombatLog(), seed=23)
        goblin = make_monster("goblin", start[0], start[1], 1)
        goblin.hp = goblin.max_hp = 500
        level.entities.append(goblin)
        for _ in range(60):
            engine.update(0.05)
            self.assertNotEqual(level.tile_at_px(goblin.x, goblin.y), CHASM)
            self.assertTrue(level.can_stand(goblin.x, goblin.y, goblin.radius))
        # The diagonal tile is a place of its own: it holds it and strikes from
        # there instead of standing about.
        self.assertLessEqual(goblin.distance_to(player),
                             math.hypot(goal[0] - start[0], goal[1] - start[1]) + 1e-6)
        self.assertGreaterEqual(goblin.attack_anim_count, 1)


class TestYogScaleAndHitbox(unittest.TestCase):
    def test_yog_model_and_entity_use_065_scale(self):
        self.assertAlmostEqual(YOG_MODEL_SCALE, 0.65)
        yog = YogDzewa(100, 100)
        self.assertAlmostEqual(yog.scale, 0.65)
        self.assertEqual(yog.radius, YOG_HITBOX_RADIUS)
        _mesh, scale = model_for_entity(yog)
        self.assertAlmostEqual(scale, 0.65)

    def test_yog_hitbox_matches_the_scaled_visible_mesh(self):
        yog = YogDzewa(100, 100)
        mesh, scale = model_for_entity(yog)
        visible_radius = max(math.hypot(v[0], v[1]) for v in mesh.vertices) * \
            scale * TILE
        self.assertAlmostEqual(yog.radius, visible_radius, delta=1.0)
        self.assertEqual(yog.radius, round(visible_radius))


if __name__ == "__main__":
    unittest.main()
