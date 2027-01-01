"""Tall grass, surprise attacks, bolted doors, the helmet slot and Tengu's end."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.config import TILE
from game.core import bolts, surprise
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.entities import Monster
from game.core.player import Player
from game.core.save_txt import _decode_floor_state, _encode_floor_state
from game.core.status import make_effect
from game.core.world import DOOR, FLOOR, WALL, Vegetation
from game.data.bestiary import make_monster
from game.game import Game
from tests.test_combat import open_level


def at(tx, ty):
    return (tx + 0.5) * TILE, (ty + 0.5) * TILE


def scene(hero_class="harcos", key="goblin", gap=6, seed=5):
    """Hero at (6, 8), one creature ``gap`` tiles to his right, nothing else."""
    level = open_level()
    level.vegetation.clear()
    level.vegetation_blocks.clear()
    hero = Player(*at(6, 8), hero_class)
    hero.max_hp = hero.hp = 5000
    hero.thac0 = 20
    foe = make_monster(key, *at(6 + gap, 8), 1)
    foe.max_hp = foe.hp = 5000
    level.entities[:] = [foe]
    engine = CombatEngine(level, hero, CombatLog(), seed=seed)
    level.update_fov(hero.x, hero.y, force=True)
    return level, hero, foe, engine


def grow(level, *tiles):
    for tile in tiles:
        level.vegetation.append(Vegetation(*tile))
        level.vegetation_blocks.add(tile)


def signs(engine):
    return sum(fx["kind"] == "surprise" for fx in engine.fx)


class TestGrass(unittest.TestCase):
    def test_it_hides_what_stands_behind_it_from_both(self):
        level, hero, foe, _engine = scene()
        self.assertIn((12, 8), level.visible)
        self.assertTrue(level.has_los((foe.x, foe.y), (hero.x, hero.y)))
        grow(level, *((9, ty) for ty in range(2, 15)))
        level.update_fov(hero.x, hero.y, force=True)
        self.assertIn((9, 8), level.visible)            # the grass itself is seen
        self.assertNotIn((12, 8), level.visible)
        self.assertFalse(level.has_los((foe.x, foe.y), (hero.x, hero.y)))
        self.assertTrue(level.has_los((foe.x, foe.y), (hero.x, hero.y), grass=False))

    def test_a_hidden_hero_is_not_found(self):
        level, hero, foe, engine = scene(gap=4)
        grow(level, *((8, ty) for ty in range(1, 16)))
        for _ in range(60):
            engine.update(0.05)
        self.assertFalse(getattr(foe, "_detect_played", False))
        level.vegetation_blocks.clear()
        foe.x, foe.y = at(10, 8)
        for _ in range(60):
            engine.update(0.05)
        self.assertTrue(foe._detect_played)

    def test_boots_flatten_it_and_a_ranger_ploughs_it(self):
        for hero_class, cover in (("harcos", False), ("koborlo", True)):
            level, hero, _foe, engine = scene(hero_class, gap=9)
            grow(level, (7, 8))
            engine.update(0.05)                         # the floor learns who walks here
            level.trample_events.clear()
            for _ in range(3):                          # to and fro: one find at most
                level.update_fov(*at(7, 8), force=True)
                level.update_fov(*at(6, 8), force=True)
            veg = level.vegetation[0]
            self.assertEqual((veg.trampled, veg.furrowed), (not cover, cover))
            self.assertEqual((7, 8) in level.vegetation_blocks, cover)
            self.assertEqual(level.trample_events, [(7, 8)])
            self.assertEqual((9, 8) in level.visible, not cover)

    def test_creatures_tread_it_down(self):
        level, _hero, foe, engine = scene(gap=9)
        grow(level, (16, 8))
        surprise.tread(engine, foe)
        foe.x, foe.y = at(16, 8)
        surprise.tread(engine, foe)
        self.assertNotIn((16, 8), level.vegetation_blocks)
        self.assertFalse(level.trample_events)

    def test_furrows_survive_a_save(self):
        level, *_rest = scene()
        grow(level, (7, 8), (8, 8), (9, 8))
        level.vegetation[0].furrowed = level.vegetation[1].trampled = True
        level.tiles[3][3] = DOOR
        level.bolts[(3, 3)] = 4
        state = _decode_floor_state(_encode_floor_state(level.snapshot_state()).split("=", 1)[1])
        self.assertEqual([row[2] for row in state["vegetation"]], [2, 1, 0])
        self.assertEqual(state["bolts"], [(3, 3, 4)])
        for veg in level.vegetation:
            veg.furrowed = veg.trampled = False
        level.bolts.clear()
        level.apply_state(state)
        self.assertEqual([(v.furrowed, v.trampled) for v in level.vegetation],
                         [(True, False), (False, True), (False, False)])
        self.assertEqual((level.bolts, (3, 3) in level.locked_doors), ({(3, 3): 4}, True))


class TestSurprise(unittest.TestCase):
    def blows(self, hero, foe, engine, count=1):
        for _ in range(count):
            engine._melee_attack(hero, foe, hero.attack_style())

    def test_an_unaware_creature_is_always_hit(self):
        marks = 0
        for seed in range(40):
            _level, hero, foe, engine = scene(gap=1, seed=seed)
            foe.ac = -10                                # hardly ever hit in a fair fight
            self.blows(hero, foe, engine)
            self.assertLess(foe.hp, foe.max_hp)
            marks += signs(engine)
        self.assertEqual(marks, 40)

    def test_only_once_while_it_looks_on(self):
        _level, hero, foe, engine = scene(gap=1)
        self.blows(hero, foe, engine, 8)
        self.assertEqual(signs(engine), 1)
        for _ in range(60):
            engine.update(0.05)
        engine.fx.clear()
        self.blows(hero, foe, engine, 8)
        self.assertEqual(signs(engine), 0)

    def test_a_hunter_that_lost_sight_is_surprised_again(self):
        level, hero, foe, engine = scene(gap=1)
        foe.provoked = foe._detect_played = True
        foe.ai_kind = "melee"
        surprise.watch(engine, foe, hero)
        engine.time += 2.0
        self.assertFalse(surprise.unseen(engine, hero, foe))
        foe.x, foe.y = at(9, 8)
        grow(level, (8, 8))
        surprise.watch(engine, foe, hero)               # it cannot see him any more
        level.vegetation_blocks.clear()
        foe.x, foe.y = at(7, 8)
        surprise.watch(engine, foe, hero)               # round the corner, face to face
        self.assertTrue(surprise.unseen(engine, hero, foe))
        engine.time += surprise.REACTION + 0.01
        self.assertFalse(surprise.unseen(engine, hero, foe))

    def test_invisible_heroes_and_the_start_of_the_blow(self):
        _level, hero, foe, engine = scene(gap=1)
        foe.provoked = foe._detect_played = True
        surprise.watch(engine, foe, hero)
        engine.time += 5.0
        self.assertFalse(surprise.strikes(engine, hero, foe))
        hero.statuses.add(make_effect("invisible", duration=9.0))
        surprise.aim(engine, hero, foe)
        hero.statuses.remove("invisible")               # seen while the blade came down
        self.assertTrue(surprise.strikes(engine, hero, foe))

    def test_flail_and_heavy_weapons_never_surprise(self):
        _level, hero, foe, engine = scene(gap=1)
        hero.stats["STR"] = 14
        for key, able in (("sword", True), ("flail", False), ("greataxe", False)):
            hero.weapon_key = key
            self.assertEqual(surprise.strikes(engine, hero, foe), able, key)

    def test_daggers_strike_deep(self):
        def mean(unaware):
            total = 0
            for seed in range(150):
                _level, hero, foe, engine = scene(gap=1, seed=seed)
                hero.weapon_key = "dagger"
                foe.ac, hero.thac0 = 10, -10
                if not unaware:
                    foe.provoked = True
                self.blows(hero, foe, engine)
                total += foe.max_hp - foe.hp
            return total / 150
        self.assertGreater(mean(True), 1.25 * mean(False))

    def test_missiles_and_bosses(self):
        _level, hero, foe, engine = scene("koborlo", gap=5)
        shot = engine.make_missile(hero, hero.attack_style(), "Lövés")
        engine._hit_with_projectile(shot, foe)
        self.assertEqual(signs(engine), 1)
        boss = Monster(*at(8, 8), name="Őr", team="enemy", max_hp=100, ac=5, thac0=10, attack=None)
        boss.is_boss = boss.provoked = True
        self.assertFalse(surprise.unseen(engine, hero, boss))


class TestBolts(unittest.TestCase):
    def walled(self, gap=3):
        level, hero, foe, engine = scene(gap=gap)
        for ty in range(level.h):
            if level.tiles[ty][8] == FLOOR:
                level.tiles[ty][8] = WALL
        level.tiles[8][8] = DOOR
        hero.x, hero.y = at(7, 8)
        hero.x -= 6
        foe.x, foe.y = at(11, 8)
        level.opened_doors.add((8, 8))
        level.update_fov(hero.x, hero.y, force=True)
        return level, hero, foe, engine

    def test_one_key_bolts_and_opens(self):
        level, hero, _foe, engine = self.walled()
        self.assertIn((11, 8), level.visible)
        self.assertEqual(bolts.toggle(engine), "")
        self.assertIn((8, 8), level.bolts)
        self.assertNotIn((11, 8), level.visible)
        self.assertFalse(level.can_stand(*at(8, 8), 10))
        self.assertEqual(bolts.toggle(engine), "")
        self.assertFalse(level.bolts or (8, 8) in level.locked_doors)
        self.assertTrue(level.can_stand(*at(8, 8), 10))
        self.assertIn((8, 8), level.opened_doors)

    def test_not_on_somebodys_toes(self):
        level, hero, foe, engine = self.walled()
        foe.x, foe.y = at(8, 8)
        self.assertIn(foe.name, bolts.toggle(engine))
        foe.x, foe.y = at(11, 8)
        hero.x, hero.y = at(8, 8)
        self.assertIn("útban", bolts.toggle(engine))
        hero.x, hero.y = at(3, 8)
        self.assertIsNone(bolts.toggle(engine))
        self.assertFalse(level.bolts)

    def test_a_hunter_breaks_it_down_in_time(self):
        level, hero, foe, engine = self.walled()
        bolts.toggle(engine)
        for _ in range(100):                            # unaware: the door stays shut
            engine.update(0.05)
        self.assertEqual(level.bolts, {(8, 8): bolts.STRENGTH})
        foe.x, foe.y = at(11, 8)
        foe.provoked = foe.aggro = foe._detect_played = True
        start = engine.time
        while level.bolts and engine.time - start < 30:
            engine.update(0.05)
            self.assertGreater(foe.x, 8 * TILE)
        self.assertTrue(bolts.STRENGTH - 1 <= engine.time - start < 20, engine.time - start)
        self.assertIn((8, 8), level.opened_doors)


class TestFixes(unittest.TestCase):
    def game(self, floor=None):
        game = Game(seed=6)
        self.addCleanup(game.audio.shutdown)
        game.audio.muted = True
        game.start_new_game("harcos", seed=6)
        if floor:
            game.load_floor(floor, intro=False)
        game.transition = game.popup = None
        return game

    def test_an_upgraded_helmet_stays_on_the_head(self):
        game = self.game()
        hero = game.player
        hero.add_item("steel_cap")
        hero.equip("steel_cap")
        armour = hero.armor_key
        hero.add_item("upgrade_scroll", 2)
        game._apply_upgrade(("armor", "steel_cap"))
        self.assertEqual((hero.helm_key, hero.armor_key), ("steel_cap+1", armour))
        game._apply_upgrade(("armor", armour))
        self.assertEqual((hero.helm_key, hero.armor_key), ("steel_cap+1", f"{armour}+1"))

    def test_a_spoilt_save_is_mended(self):
        import tempfile
        from pathlib import Path
        from game.core.save_txt import load_game_file, save_game
        game = self.game()
        hero = game.player
        for key in ("steel_cap+1", "chain+2"):
            hero.add_item(key)
        hero.helm_key = hero.armor_key = "steel_cap+1"  # what 1.10.0 did
        folder = Path(tempfile.mkdtemp())
        load_game_file(game, save_game(game, 1, folder))
        self.assertEqual((game.player.helm_key, game.player.armor_key), ("steel_cap+1", "chain+2"))

    def test_tengu_may_fall_to_a_missile(self):
        game = self.game(10)
        hero, engine, fight = game.player, game.engine, game.level.tengu_fight
        fight.apply_layout("arena", engine)
        fight.state, boss = "arena", fight.boss
        boss.appear(engine, at(10, 4))
        boss.hp = 1
        hero.x, hero.y = at(10, 8)
        hero.add_item("throwing_knife", 3)
        self.assertTrue(engine.throw_weapon("throwing_knife", (boss.x, boss.y)))
        for shot in engine.projectiles:
            shot.x, shot.y, shot.flat_bonus = boss.x, boss.y, 500
        engine._update_projectiles(0.01)
        self.assertEqual((boss.alive, fight.state), (False, "won"))
        for _ in range(20):
            game.update(0.05)
            game.draw()

    def test_an_empty_view_reaches_the_graphics_card(self):
        """Right after Tengu's death nothing of the new floor is explored."""
        import numpy as np
        from game.render3d import gpu_painter
        game = self.game()
        game.draw()
        renderer = game.renderer
        renderer.camera.target = np.array((-900.0, -900.0, 0.0)) if isinstance(
            renderer.camera.target, np.ndarray) else (-900.0, -900.0, 0.0)
        seen, project = [], renderer._np_project
        renderer._np_project = lambda view, *rest: seen.append(
            project({**view, "I": view["I"][:0]}, *rest)) or seen[-1]
        game.level.fov_version += 1
        renderer._static_proj_key = None
        game.draw()
        self.assertTrue(seen)
        corners, colors = gpu_painter.merge(seen[-1], [])
        self.assertEqual((len(corners), len(colors)), (0, 0))

    def test_everything_new_can_be_drawn(self):
        """Ploughed grass is grey, a bolt and the yellow mark show up."""
        from game.render3d import regional_assets as RA
        from game.render3d.renderer3d import _furrowed
        green = RA.tall_vegetation_mesh("sewers", 0, 1.0)
        grey = _furrowed(green)
        spread = lambda mesh: max(max(f.color[:3]) - min(f.color[:3]) for f in mesh.faces)
        self.assertLess(spread(grey), 0.4 * spread(green))
        self.assertLess(max(v[2] for v in grey.vertices), 0.7 * max(v[2] for v in green.vertices))
        game = self.game()
        level, hero = game.level, game.player
        tx, ty = int(hero.x // TILE), int(hero.y // TILE)
        spot = next((tx + ox, ty + oy) for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if level.tile(tx + ox, ty + oy) == FLOOR)
        game.draw()
        plain = game.canvas.copy()
        grow(level, spot)
        level.vegetation[-1].furrowed = True
        game.draw()
        level.tiles[spot[1]][spot[0]] = DOOR
        level.topology_version += 1
        level.bolts[spot] = 3
        game.engine.add_fx("surprise", hero.x, hero.y, 1.0, surprise.YELLOW)
        game.draw()
        import pygame
        mask = pygame.mask.from_threshold(game.canvas, surprise.YELLOW, (12, 12, 12))
        before = pygame.mask.from_threshold(plain, surprise.YELLOW, (12, 12, 12))
        self.assertGreater(mask.count(), before.count() + 30)

    def test_scrolls_without_a_wait(self):
        game = self.game()
        hero, engine = game.player, game.engine
        for key in ("mirror_image", "upgrade_scroll", "magic_mapping"):
            hero.add_item(key, 2)
        self.assertTrue(engine.use_item("mirror_image"))
        self.assertEqual(hero.use_cooldown, 0.0)
        self.assertTrue(engine.use_item("magic_mapping"))
        self.assertEqual(hero.use_cooldown, 2.0)
        for key in ("mirror_image", "upgrade_scroll"):  # not even behind another scroll
            self.assertEqual(hero.consume_guard(key), "")
        self.assertTrue(hero.consume_guard("magic_mapping"))

    def test_the_chest_over_the_abyss_can_be_reached(self):
        from game.core.dungeon_generator import DungeonGenerator
        from game.core.world import CHASM
        found = 0
        for seed in range(14):
            for floor in (1, 2, 3, 7):
                generator = DungeonGenerator(seed)
                level = generator.generate(floor)
                room = level.special_rooms.get("weak_floor")
                if room is None:
                    continue
                found += 1
                inside = [(x, y) for x in range(room.x, room.x + room.w) for y in range(room.y, room.y + room.h)]
                self.assertGreaterEqual(sum(level.tile(*tile) == CHASM for tile in inside), 4)
                self.assertFalse([t for t in level.traps if room.contains(int(t.x // TILE), int(t.y // TILE))])
                self.assertTrue([c for c in level.chests if room.contains(int(c.x // TILE), int(c.y // TILE))])
                self.assertGreaterEqual(generator._within_reach(level, "levitation"), 1, (seed, floor))
        self.assertGreater(found, 3)


if __name__ == "__main__":
    unittest.main()
