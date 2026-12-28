"""Tests for the visual/mechanical update: potions, chasms, diamond vault,
fire-immune demons, the stair refuge, the spawner and the rebuilt models."""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.dwarf_king import DwarfKing  # noqa: E402
from game.bosses.yog_dzewa import YogDzewa  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine, HEAL_FRACTIONS  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import CHASM, DOOR  # noqa: E402
from game.data.bestiary import make_monster  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d.models import build_model  # noqa: E402


def make_engine(floor=1, seed=7, hero="harcos"):
    level = DungeonGenerator(seed=seed).generate(floor)
    player = Player(level.start[0], level.start[1], hero)
    engine = CombatEngine(level, player, CombatLog(), seed=seed * 100 + floor)
    return level, player, engine


class TestScaledHealing(unittest.TestCase):
    def test_heal_potion_restores_45_percent_and_stops_bleeding(self):
        level, player, engine = make_engine(1)
        player.max_hp = 100
        player.hp = 1
        player.statuses.add(make_effect("bleed", duration=8.0))
        self.assertTrue(engine.use_item("heal_potion"))
        self.assertGreaterEqual(player.hp, 46)
        self.assertLessEqual(player.hp, 47)
        self.assertFalse(player.statuses.has("bleed"))
        self.assertGreater(len(engine.heal_bursts), 0)

    def test_greater_potion_is_eighty_percent(self):
        level, player, engine = make_engine(1)
        player.max_hp = 100
        player.hp = 1
        player.add_item("greater_heal")
        self.assertTrue(engine.use_item("greater_heal"))
        self.assertGreaterEqual(player.hp, 81)
        self.assertLessEqual(player.hp, 82)

    def test_small_potion_has_an_instant_and_a_delayed_stage(self):
        level, player, engine = make_engine(1)
        level.entities = [player]
        player.max_hp = 100
        player.hp = 1
        player.add_item("small_heal")
        self.assertTrue(engine.use_item("small_heal"))
        # 15% lands at once, the rest is queued over ten seconds.
        self.assertGreaterEqual(player.hp, 16)
        self.assertEqual(len(player.heal_queue), 3)
        for _ in range(240):
            engine.update(0.05)
        self.assertGreaterEqual(player.hp, 24)
        self.assertLessEqual(player.hp, 26)

    def test_healing_share_falls_with_depth(self):
        level, player, engine = make_engine(1)
        player.max_hp = 200
        player.hp = 1
        engine.use_item("heal_potion")
        shallow = player.hp - 1

        # A second identical draught is refused by the no-repeat rule, so the
        # deep measurement uses its own fresh floor-25 engine.
        level, player, engine = make_engine(25)
        player.max_hp = 200
        player.hp = 1
        engine.use_item("heal_potion")
        deep = player.hp - 1
        self.assertGreater(shallow, deep)
        # The deep potion still restores more than half of the shallow one.
        self.assertGreater(deep, shallow * 0.5)

    def test_heal_fractions_match_the_three_draughts(self):
        self.assertEqual(HEAL_FRACTIONS["small_heal"], 0.25)
        self.assertEqual(HEAL_FRACTIONS["heal_potion"], 0.45)
        self.assertEqual(HEAL_FRACTIONS["greater_heal"], 0.80)


class TestChasms(unittest.TestCase):
    def test_chasm_is_not_walkable_but_does_not_block_sight(self):
        level = DungeonGenerator(3).generate(13)
        chasm = [(tx, ty) for ty, row in enumerate(level.tiles)
                 for tx, value in enumerate(row) if value == CHASM]
        self.assertTrue(chasm)
        for tx, ty in chasm[:5]:
            self.assertFalse(level.can_stand((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8))
            self.assertFalse(level.blocks_sight(tx, ty))

    def test_region_chasm_density(self):
        """SPD's maps: caves and halls are the most broken, sewers the least."""
        shares = {}
        for seed in (1, 2, 3, 4):
            generator = DungeonGenerator(seed)
            for floor in (2, 8, 12, 22):
                level = generator.generate(floor)
                shares.setdefault(level.zone.key, []).append(level.chasm_tile_pct)
        mean = {key: sum(values) / len(values) for key, values in shares.items()}
        self.assertGreater(mean["caves"], mean["sewers"] * 1.4)
        self.assertGreater(mean["hell"], mean["sewers"] * 1.4)
        for key, value in mean.items():
            self.assertGreater(value, 1.5, key)
            self.assertLess(value, 14.0, key)

    def test_non_boss_floors_are_larger_and_multi_room(self):
        generator = DungeonGenerator(11)
        for floor in (1, 3, 8, 13, 18, 23):
            level = generator.generate(floor)
            self.assertGreaterEqual(len(level.rooms), 10, f"floor {floor}")
            self.assertGreaterEqual(len(level.rooms), level.zone.room_count,
                                    f"floor {floor}")

    def test_boss_rooms_are_spacious_arenas(self):
        generator = DungeonGenerator(4242)
        for floor in (5, 10, 15, 20):
            level = generator.generate(floor)
            room = level.stairs_room
            self.assertTrue(level.boss_floor)
            self.assertGreaterEqual(room.w, 11, f"floor {floor} arena width")
            self.assertGreaterEqual(room.h, 9, f"floor {floor} arena height")

    def test_clicking_a_chasm_asks_before_jumping(self):
        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        ptx = int(game.player.x // TILE)
        pty = int(game.player.y // TILE)
        game.level.tiles[pty][ptx + 1] = CHASM
        # A distant chasm click must not open the jump popup.
        game.level.tiles[1][1] = CHASM
        game._click_move(((1 + 0.5) * TILE, (1 + 0.5) * TILE))
        self.assertIsNone(game.popup)
        # A chasm directly beside the hero does ask for confirmation.
        game._click_move(((ptx + 1 + 0.5) * TILE, (pty + 0.5) * TILE))
        self.assertIsNotNone(game.popup)
        self.assertEqual(game.popup["title"], "Szakadék")
        self.assertEqual([b[0] for b in game.popup["buttons"]], ["igen", "megse"])
        game._popup_choice("megse")
        self.assertIsNone(game.popup)
        self.assertEqual(game.floor, 1)

    def test_fall_lands_on_a_legal_tile_and_inflicts_bleed_and_cripple(self):
        game = Game(seed=6)
        game.start_new_game("harcos", seed=6)
        game.engine.rng.random = lambda: 0.5      # 90% branch
        game.player.max_hp = 90
        game.player.hp = 90
        self.assertTrue(game._jump_into_chasm())
        self.assertEqual(game.floor, 2)
        self.assertTrue(game.level.can_stand(game.player.x, game.player.y,
                                             game.player.radius))
        self.assertTrue(game.player.statuses.has("bleed"))
        self.assertTrue(game.player.statuses.has("cripple"))
        bleed = game.player.statuses.get("bleed")
        self.assertGreaterEqual(bleed.duration, 5.0)
        self.assertLessEqual(bleed.duration, 10.0)
        lost = 90 - game.player.hp
        self.assertGreaterEqual(lost, 30)
        self.assertLessEqual(lost, 45)

    def test_ten_percent_fall_drops_into_the_diamond_vault(self):
        # The diamond vault is rolled at half the frequency of the floor-key
        # chest, so find a seed whose second floor actually has one.
        seed = next(s for s in range(1, 200)
                    if DungeonGenerator(s).generate(2).diamond_room is not None)
        game = Game(seed=seed)
        game.start_new_game("harcos", seed=seed)
        game.engine.rng.random = lambda: 0.01     # 10% branch
        self.assertTrue(game._jump_into_chasm())
        self.assertEqual(game.floor, 2)
        room = game.level.diamond_room
        self.assertIsNotNone(room)
        tile = (int(game.player.x // TILE), int(game.player.y // TILE))
        self.assertTrue(room.contains(*tile))
        self.assertTrue(any(pile.special_key == "diamond_key"
                            for pile in game.level.bone_piles))
        diamond_chest = next(chest for chest in game.level.chests
                             if chest.diamond_locked)
        self.assertTrue(room.contains(int(diamond_chest.x // TILE),
                                      int(diamond_chest.y // TILE)))
        pile = next(p for p in game.level.bone_piles if p.special_key)
        self.assertFalse(room.contains(int(pile.x // TILE), int(pile.y // TILE)),
                         "a gyémántkulcs nem lehet ugyanabban a szobában")


class TestDiamondVault(unittest.TestCase):
    def test_vault_has_a_separate_key_heap_and_a_locked_chest(self):
        seen = 0
        for seed in (4, 17, 88):
            generator = DungeonGenerator(seed)
            for floor in (2, 9, 14, 19):
                level = generator.generate(floor)
                if level.diamond_room is None:
                    continue
                seen += 1
                chest = next(c for c in level.chests if c.diamond_locked)
                self.assertTrue(level.diamond_room.contains(
                    int(chest.x // TILE), int(chest.y // TILE)))
                pile = next(p for p in level.bone_piles if p.special_key)
                # The key is deliberately in *another* room, far from both the
                # diamond chest and the floor-key chest.
                self.assertFalse(level.diamond_room.contains(
                    int(pile.x // TILE), int(pile.y // TILE)))
                floor_chest = next(c for c in level.chests
                                   if getattr(c, "locked", False))
                self.assertGreater(math.hypot(pile.x - floor_chest.x,
                                              pile.y - floor_chest.y), TILE * 3)
                # The vault door is a plain door, not a diamond lock.
                door_tiles = [(tx, ty) for ty, row in enumerate(level.tiles)
                              for tx, value in enumerate(row) if value == DOOR]
                self.assertTrue(door_tiles)
        self.assertGreater(seen, 0)

    def test_diamond_combo_is_twice_as_rare_as_the_floor_key_chest(self):
        total = 0
        diamond = 0
        for floor in range(1, 26):
            for seed in (3, 11, 29, 47):
                level = DungeonGenerator(seed).generate(floor)
                total += 1
                if level.diamond_room is not None:
                    diamond += 1
        self.assertGreater(diamond, 0)
        self.assertLess(diamond, total)
        # Roughly half of the floors: never the guaranteed floor-key chest.
        self.assertLessEqual(diamond / total, 0.75)

    def test_diamond_key_opens_only_the_diamond_chest(self):
        from game.core.world import Chest

        game = Game(seed=12)
        game.start_new_game("harcos", seed=12)
        chest = Chest(x=game.player.x + 40, y=game.player.y,
                      loot=["bread"], gold=5, diamond_locked=True, generated=True)
        game.level.chests.append(chest)
        game._open_chest(chest)
        self.assertFalse(chest.opened)
        game.player.add_item("diamond_key")
        game._open_chest(chest)
        self.assertTrue(chest.opened)
        self.assertEqual(game.player.item_count("diamond_key"), 0)
        self.assertGreaterEqual(game.player.item_count("bread"), 1)


class TestDemons(unittest.TestCase):
    def test_demons_are_immune_to_fire_and_burning(self):
        level, player, engine = make_engine(22)
        for key in ("demon", "hellhound", "abyss_mage", "blood_demon"):
            monster = make_monster(key, player.x + 80, player.y, 22)
            monster.hp = monster.max_hp
            before = monster.hp
            dealt = engine.apply_damage(monster, 60, "fire", player)
            self.assertEqual(dealt, 0, key)
            self.assertEqual(monster.hp, before, key)
            self.assertFalse(engine.try_status(monster, "burn"), key)
            self.assertFalse(monster.statuses.has("burn"), key)
            # Physical damage still lands normally.
            engine.apply_damage(monster, 5, "physical", player)
            self.assertLess(monster.hp, before, key)

    def test_demon_spawner_births_a_blood_demon_every_30_to_45_seconds(self):
        level, player, engine = make_engine(23)
        self.assertIsNotNone(level.demon_spawn_room)
        level.entities = [player]
        level.demon_spawn_timer = 0.0
        engine.update(0.05)
        spawned = [e for e in level.entities
                   if getattr(e, "template_key", "") == "blood_demon"]
        self.assertEqual(len(spawned), 1)
        self.assertGreaterEqual(level.demon_spawn_timer, 30.0)
        self.assertLessEqual(level.demon_spawn_timer, 45.0)
        self.assertTrue(spawned[0].fire_immune)
        # The simultaneous living cap holds the pressure finite.
        for _ in range(6):
            level.demon_spawn_timer = 0.0
            engine.update(0.05)
        living = [e for e in level.entities
                  if getattr(e, "template_key", "") == "blood_demon"]
        self.assertLessEqual(len(living), level.demon_spawn_limit)

    def test_mages_do_not_end_up_inside_walls(self):
        level, player, engine = make_engine(21)
        mage = make_monster("abyss_mage", player.x + 3 * TILE,
                            player.y + 3 * TILE, 21)
        level.entities = [player, mage]
        player.x = mage.x + 2 * TILE
        player.y = mage.y
        for _ in range(80):
            engine.update(0.05)
            self.assertTrue(level.can_stand(mage.x, mage.y, mage.radius))


class TestStairRefuge(unittest.TestCase):
    def test_nothing_spawns_inside_the_refuge(self):
        generator = DungeonGenerator(2024)
        for floor in (2, 4, 8, 12, 18, 23):
            level = generator.generate(floor)
            room = level.stairs_room
            for monster in level.entities:
                tile = (int(monster.x // TILE), int(monster.y // TILE))
                self.assertFalse(room.contains(*tile),
                                 f"floor {floor} spawn inside refuge")

    def test_monsters_do_not_follow_into_the_refuge(self):
        level, player, engine = make_engine(3)
        room = level.stairs_room
        player.x = (room.center[0] + 0.5) * TILE
        player.y = (room.center[1] + 0.5) * TILE
        player.hp = player.max_hp
        guard = make_monster("goblin", (room.x - 2.5) * TILE,
                             (room.center[1] + 0.5) * TILE, 3)
        guard.home = (guard.x, guard.y)
        level.entities = [player, guard]
        engine._refuge = engine._player_in_refuge()
        self.assertTrue(engine._refuge)
        hp_before = player.hp
        for _ in range(80):
            engine.update(0.05)
        tile = (int(guard.x // TILE), int(guard.y // TILE))
        self.assertFalse(room.contains(*tile))
        self.assertEqual(player.hp, hp_before)
        self.assertIsNone(guard.pending)


class TestBossesUpdate(unittest.TestCase):
    def test_dwarf_king_has_400_hp_and_four_phases(self):
        level, player, engine = make_engine(20)
        king = DwarfKing(player.x + 3 * TILE, player.y, 20)
        self.assertEqual(king.max_hp, 400)
        self.assertEqual(king.hp, 400)
        level.entities.append(king)
        king.hp = 290
        king.update_boss(0.01, engine)
        self.assertEqual(king.phase, 2)
        king.hp = 190
        king.update_boss(0.01, engine)
        self.assertEqual(king.phase, 3)
        king.hp = 90
        king.update_boss(0.01, engine)
        self.assertEqual(king.phase, 4)

    def test_yog_laser_has_a_readable_charge_before_it_fires(self):
        level, player, engine = make_engine(26)
        spot = level.snap_to_floor(player.x + 6 * TILE, player.y - 4 * TILE,
                                   9) or (player.x, player.y)
        yog = YogDzewa(spot[0], spot[1], 26)
        level.boss = yog
        level.entities.append(yog)
        yog.laser_timer = 0.0
        yog.update_boss(0.01, engine)
        self.assertTrue(engine.beams)
        beam = engine.beams[-1]
        self.assertGreaterEqual(beam.delay, 2.0)
        self.assertEqual(beam.phase, "telegraph")
        self.assertTrue(engine.visuals)
        # Cover shortens the beam: the far end is a real raycast hit.
        self.assertNotEqual(beam.end, (yog.x, yog.y))


class TestRebuiltModels(unittest.TestCase):
    def test_weapon_models_follow_their_sprites(self):
        # Every weapon is hand-built geometry now, the hurled family included.
        # Each one keeps the length its sprite is allotted, and rests on z = 0.
        from game.data.items import THROWN_WEAPONS
        from game.render3d.sprite_meshes import (FLAT_WEAPONS, SPRITE_WEAPONS,
                                                mesh_from_sprite, sprite_height)

        reliefs = ()  # nothing is traced from a picture any more
        crafted = tuple(THROWN_WEAPONS) + ("dagger", "poisoned_dagger", "dirk", "sai",
                   "assassins_blade", "worn_shortsword", "shortsword", "sword",
                   "longsword", "broadsword", "greatsword", "scimitar",
                   "rapier", "katana", "runic_blade", "hand_axe", "battle_axe",
                   "greataxe", "mace", "flail", "mage_staff", "spear",
                   "quarterstaff", "sickle", "whip", "war_hammer", "glaive",
                   "war_scythe", "crossbow", "knuckleduster", "stone_gauntlet",
                   "pickaxe")
        for key in reliefs + crafted:
            self.assertIsNotNone(mesh_from_sprite(SPRITE_WEAPONS[key]), key)
            mesh = build_model(f"item_{key}")
            verts = mesh.vertices
            # Resting on the floor, at the length the weapon really has.  A
            # haftless hurled object lies flat, so its length is its footprint.
            self.assertAlmostEqual(min(v[2] for v in verts), 0.0, delta=0.01)
            if key in FLAT_WEAPONS:
                footprint = max(max(v[0] for v in verts) - min(v[0] for v in verts),
                                max(v[1] for v in verts) - min(v[1] for v in verts))
                self.assertAlmostEqual(footprint, sprite_height(key), delta=0.03)
            else:
                self.assertAlmostEqual(max(v[2] for v in verts), sprite_height(key),
                                       delta=0.03)
            self.assertGreater(max(v[0] for v in verts) - min(v[0] for v in verts),
                               0.05, key)
            self.assertGreaterEqual(len({face.color for face in mesh.faces}), 3, key)
        # Every one of them needs enough faces to read as a solid object.
        for key in reliefs + crafted:
            self.assertGreaterEqual(len(build_model(f"item_{key}").faces), 35, key)

    def test_every_weapon_with_a_sprite_gets_a_sprite_model(self):
        from game.render3d.models import _BUILDERS
        from game.render3d.sprite_meshes import SPRITE_WEAPONS, mesh_from_sprite

        for key, relative in SPRITE_WEAPONS.items():
            self.assertIsNotNone(mesh_from_sprite(relative), relative)
            self.assertIn(f"item_{key}", _BUILDERS)

    def test_detailed_bosses_and_demons_have_real_geometry(self):
        for sprite in ("yog", "dwarf_king", "demon", "blood_demon", "hellhound",
                       "abyss_mage", "spawn"):
            mesh = build_model(sprite, (180, 90, 90))
            self.assertGreater(len(mesh.faces), 40, sprite)
        yog = build_model("yog", (180, 90, 190))
        king = build_model("dwarf_king", (190, 150, 70))
        self.assertGreater(len(yog.faces), 180)
        self.assertGreater(len(king.faces), 120)


if __name__ == "__main__":
    unittest.main()
