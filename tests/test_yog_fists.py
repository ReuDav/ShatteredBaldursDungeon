"""Yog-Dzewa's six fists: each keeps the rules it has in SPD."""

import unittest

from game.bosses import yog_dzewa as Y
from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.dungeon_generator import DungeonGenerator
from game.core.combat_log import CombatLog
from game.core.player import Player
from game.core.world import FLOOR, WATER


def hall(seed=11):
    level = DungeonGenerator(seed=seed).generate(26)
    player = Player(*level.start)
    player.max_hp = player.hp = 9000
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    for entity in list(level.entities):         # without the throne guards
        if entity is not player and entity is not level.boss:
            level.entities.remove(entity)
    return level, player, engine, level.boss


def run(engine, seconds):
    for _ in range(int(round(seconds / 0.05))):
        engine.update(0.05)


def duel(kind, gap=2.5):
    """One fist beside the hero, far from the eye, which keeps quiet."""
    level, player, engine, eye = hall()
    cx, cy = level.arena_room.center
    spot = next((tx, ty) for ty in range(cy + 7, cy + 12) for tx in range(cx - 8, cx + 8)
                if all(level.tile(tx + ox, ty + oy) == FLOOR
                       and not level.is_solid_tile(tx + ox, ty + oy)
                       for ox in range(-2, 5) for oy in range(-2, 3)))
    player.x, player.y = (spot[0] + 0.5) * TILE, (spot[1] + 0.5) * TILE
    fist = Y.FIST_CLASSES[kind](player.x + gap * TILE, player.y, 26, owner=eye)
    fist.engine = engine
    engine.spawn_entity(fist)
    eye.phase, eye.hp = 2, 700
    eye.fists.append(fist)
    eye.laser_timer = eye.summon_timer = 1e9
    return level, player, engine, eye, fist


class TestTheEye(unittest.TestCase):
    def test_three_fists_one_of_each_pair(self):
        level, player, engine, eye = hall()
        player.x, player.y = eye.x + 5 * TILE, eye.y
        run(engine, 0.1)
        self.assertEqual(eye.phase, 1)
        sights = [level.sight_limit]
        for mark in (700, 400, 100):
            for _ in range(10):
                engine.apply_damage(eye, 5000, "physical", player)
            self.assertEqual(eye.hp, mark)
            run(engine, 0.1)
            self.assertEqual(len(eye.fists), 1)
            self.assertEqual(engine.apply_damage(eye, 50, "physical", player), 0)
            sights.append(level.sight_limit)
            fist = eye.fists[0]
            fist.hp, fist.alive = 0, False
            engine._on_death(fist, player)
            run(engine, 0.1)
            eye.gloom = 0.0
        self.assertEqual(len(eye.spawned), 3)
        for pair in Y.FIST_PAIRS:
            self.assertEqual(sum(kind in pair for kind in eye.spawned), 1)
        self.assertEqual(sights, sorted(sights, reverse=True))
        self.assertEqual(eye.phase, 5)
        self.assertGreaterEqual(len(eye.minions), 3)
        for _ in range(5):
            engine.apply_damage(eye, 50, "physical", player)
        self.assertFalse(eye.alive)
        self.assertFalse(any(minion.alive for minion in eye.minions))
        self.assertIsNone(level.sight_limit)

    def test_more_wounds_mean_more_rays_and_a_gap_beside_the_hero(self):
        _level, player, engine, eye = hall()
        player.x, player.y = eye.x + 6 * TILE, eye.y
        eye.phase = 1
        for hp, rays in ((1000, 1), (600, 2), (200, 3)):
            eye.hp = hp
            engine.beams.clear()
            eye._death_ray(engine)
            self.assertEqual(len(engine.beams), rays)
            self.assertGreaterEqual(engine.beams[0].delay, 1.7)

    def test_a_loaded_game_continues_at_the_right_fist(self):
        for hp, phase in ((1000, 1), (700, 1), (650, 2), (400, 2), (250, 3), (100, 3), (40, 4)):
            eye = Y.YogDzewa(0, 0)
            eye.hp = hp
            eye._read_phase()
            self.assertEqual(eye.phase, phase, hp)


    def test_the_iris_shows_the_phase_and_follows_the_hero(self):
        green, orange, violet, red = Y.LOOKS["yog"]
        for hp, colour in ((1000, green), (650, orange), (350, violet), (90, red)):
            _level, player, engine, eye = hall()
            self.assertEqual(eye.accent_color, green)
            eye.hp = hp
            player.x, player.y = eye.x + 3 * TILE, eye.y + 4 * TILE
            run(engine, 2.0)
            self.assertEqual(eye.accent_color, colour)
            self.assertAlmostEqual(eye.facing[0], 0.6, delta=0.05)
            self.assertAlmostEqual(eye.facing[1], 0.8, delta=0.05)

    def test_the_third_fist_already_comes_under_a_red_eye(self):
        _level, player, engine, eye = hall()
        eye.hp, eye.phase = 101, 3
        player.x = eye.x + 5 * TILE
        engine.apply_damage(eye, 50, "physical", player)
        run(engine, 0.2)
        self.assertEqual((eye.hp, len(eye.fists)), (100, 1))
        self.assertEqual(eye.accent_color, Y.LOOKS["yog"][3])
        fist = eye.fists[0]
        self.assertEqual(fist.accent_color, Y.LOOKS[fist.kind][Y.CHOSEN[fist.kind]])


class TestTheFists(unittest.TestCase):
    def test_all_six_are_safe_beside_the_eye_only(self):
        for kind in Y.FIST_CLASSES:
            _level, player, engine, eye, fist = duel(kind)
            self.assertGreater(engine.apply_damage(fist, 20, "physical", player), 0, kind)
            fist.x, fist.y = eye.x + 2 * TILE, eye.y
            self.assertEqual(engine.apply_damage(fist, 20, "physical", player), 0, kind)

    def test_burning_sets_fire_and_dries_water(self):
        level, player, engine, _eye, fist = duel("burning")
        tx, ty = fist.tile()
        level.tiles[ty][tx] = WATER
        fist.speed, fist.zap_timer = 0.0, 0.1
        run(engine, 1.2)
        self.assertEqual(level.tile(tx, ty), FLOOR)
        self.assertTrue(player.statuses.has("burn"))
        self.assertTrue(any(e.get("field") == "fire" for e in engine.ground_effects))
        self.assertEqual(engine.apply_damage(fist, 30, "fire", player), 0)

    def test_soiled_roots_and_hides_in_grass(self):
        level, player, engine, _eye, fist = duel("soiled")
        fist.speed, fist.zap_timer = 0.0, 0.1
        run(engine, 1.2)
        self.assertTrue(player.statuses.has("root"))
        run(engine, 12.0)
        self.assertGreater(fist.grass_around(level), 2)
        self.assertLess(fist.damage_multiplier(), 0.7)
        self.assertGreater(fist.damage_multiplier(), 0.0)
        for veg in level.vegetation:
            veg.charred = True
        level.vegetation_blocks.clear()
        self.assertEqual(fist.damage_multiplier(), 1.0)

    def test_rotting_bleeds_heals_in_water_and_gasses(self):
        level, player, engine, _eye, fist = duel("rotting")
        fist.speed = 0.0
        engine.apply_damage(fist, 100, "physical", player)
        self.assertEqual(fist.hp, fist.max_hp)      # only a wound so far
        run(engine, 6.0)
        self.assertLess(fist.hp, fist.max_hp - 40)
        fist.wound, fist.hp = 0.0, 100
        tx, ty = fist.tile()
        level.tiles[ty][tx] = WATER
        run(engine, 3.0)
        self.assertGreater(fist.hp, 110)
        fist.zap_timer = 0.0
        run(engine, 1.5)
        self.assertTrue(any(e.get("field") == "toxic" for e in engine.ground_effects))

    def test_rusted_puts_its_wounds_off_and_cripples(self):
        _level, player, engine, _eye, fist = duel("rusted")
        engine.apply_damage(fist, 100, "physical", player)
        self.assertEqual(fist.hp, fist.max_hp)
        run(engine, 5.0)
        lost = fist.max_hp - fist.hp
        self.assertTrue(20 < lost < 60, lost)
        self.assertGreater(fist.radius, Y.BurningFist.radius)
        fist.zap_timer = 0.0
        run(engine, 1.5)
        self.assertTrue(player.statuses.has("cripple"))

    def test_deferred_wounds_can_kill(self):
        _level, player, engine, eye, fist = duel("rusted")
        fist.hp = 5
        engine.apply_damage(fist, 200, "physical", player)
        run(engine, 2.2)
        self.assertFalse(fist.alive)
        self.assertFalse(eye.shielded)

    def test_bright_and_dark_shoot_vanish_and_flash(self):
        for kind, status in (("bright", "blind"), ("dark", None)):
            _level, player, engine, eye, fist = duel(kind, gap=5.0)
            run(engine, 4.0)
            self.assertLess(player.hp, player.max_hp, kind)
            engine.apply_damage(fist, 1000 - 2, "physical", player)
            self.assertEqual(fist.hp, fist.max_hp // 2)     # half health is a stop
            engine.update(0.05)
            self.assertTrue(fist.fled)
            self.assertGreater(fist.distance_tiles(player), 7.5)
            self.assertGreater(engine.flash_alpha, 200)
            if status:
                self.assertTrue(player.statuses.has(status))
            else:
                self.assertGreater(eye.gloom, 5.0)


class TestModels(unittest.TestCase):
    def test_every_piece_has_three_different_variants(self):
        from game.render3d import boss_models as B
        makers = [B.tengu, B.yog, B.bomb, B.crystal, B.dart_trap, B.gate, B.torn_bars,
                  B.rack, B.junk,
                  B.halls_spire] + [lambda v, k=k: B.fist(f"fist_{k}", v) for k in Y.FIST_CLASSES]
        for make in makers:
            looks = [(tuple(m.vertices), tuple(f.color for f in m.faces))
                     for m in (make(v) for v in range(3))]
            self.assertEqual(len(set(looks)), 3)

    def test_models_are_light_and_stand_on_the_floor(self):
        from game.render3d import boss_models as B
        for make, most in ((B.tengu, 300), (B.yog, 620), (B.bomb, 60), (B.dart_trap, 40), (B.crystal, 80),
                           (B.gate, 100), (B.torn_bars, 90), (B.rack, 100), (B.junk, 100),
                           (B.halls_spire, 110)):
            for variant in range(3):
                mesh = make(variant)
                self.assertLessEqual(len(mesh.faces), most)
                self.assertGreaterEqual(min(v[2] for v in mesh.vertices), -0.05)
        for kind in Y.FIST_CLASSES:
            self.assertLess(len(B.fist(f"fist_{kind}", 0).faces), 300)

    def test_the_variant_travels_in_the_accent_colour(self):
        from game.render3d.models import model_for_entity
        meshes = {len(model_for_entity(Y.SoiledFist(0, 0, variant=v))[0].faces)
                  for v in range(3)}
        self.assertEqual(len(meshes), 3)

    def test_every_fist_has_its_own_effects(self):
        from game.render3d import fist_fx
        self.assertEqual(set(fist_fx._AURA), set(Y.FIST_CLASSES))
        self.assertEqual(set(Y.CHOSEN), set(Y.FIST_CLASSES))


if __name__ == "__main__":
    unittest.main()
