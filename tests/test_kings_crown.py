"""The dwarf king's crown: heroic armour, its twelve powers, old saves."""

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"

from game.config import TILE
from game.core import crown_powers
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.player import Player
from game.data import crown
from game.data.abilities import ABILITIES
from game.data.bestiary import make_monster
from game.data.items import item_display_name, item_visual, split_upgrade, worn_key
from game.render3d.models import build_model
from tests.test_subclasses_mask import open_level


def hero(cls="harcos", power=None, armor="chain+2"):
    level = open_level()
    player = Player(10.5 * TILE, 11.5 * TILE, cls)
    player.max_hp = player.hp = 400
    level.entities.append(player)
    engine = CombatEngine(level, player, CombatLog(), seed=3)
    level.update_fov(player.x, player.y, force=True)
    if armor:
        player.add_item(armor)
        player.equip(armor)
    if power:
        player.add_item(crown.KEY)
        assert crown_powers.accept(player, power)
    return engine, player


def foe(engine, dx=2.0, dy=0.0):
    monster = make_monster("gnoll_brute", engine.player.x + dx * TILE, engine.player.y + dy * TILE, 15)
    monster.max_hp = monster.hp = 500
    monster.no_ai = True
    engine.level.entities.append(monster)
    return monster


def run(engine, seconds):
    for _ in range(int(round(seconds / 0.05))):
        engine.update(0.05)


def use(engine, key, target=None, aim=None):
    done = engine.begin_ability(key, aim=aim, target=target)
    run(engine, 0.7)
    return done


class TestArmour(unittest.TestCase):
    def test_every_class_chooses_one_of_three(self):
        self.assertEqual(len(crown.ALL), 12)
        for cls, powers in crown.POWERS.items():
            self.assertEqual(len(powers), 3)
            for power in powers:
                engine, player = hero(cls, power.key)
                self.assertIn(power.key, player.abilities)
                self.assertIn(power.key, player.super_slots)
                self.assertEqual((player.item_count(crown.KEY), power.cooldown), (0, 45.0))
                self.assertIs(ABILITIES[power.key], power)

    def test_the_worn_armour_keeps_all_it_was(self):
        for key in ("leather", "plate+3", "chain+1!curse2", "scale+2?k3f9"):
            _engine, player = hero(armor=key)
            ac, text = player.ac_eff, split_upgrade(key)
            player.add_item(crown.KEY)
            self.assertTrue(crown_powers.accept(player, "crown_leap"))
            self.assertTrue(crown.is_hero_armor(player.armor_key))
            self.assertEqual((player.ac_eff, split_upgrade(player.armor_key)), (ac, text))
            self.assertEqual((player.item_count(key), player.item_count(player.armor_key)), (0, 1))
            self.assertEqual(worn_key(player.armor_key, player, armor=True), "hero_harcos")
            self.assertEqual(item_visual(player.armor_key, player), "item_hero_harcos")
            self.assertIn("A hős lemezvértje", item_display_name(player.armor_key, player))

    def test_the_choice_is_final_and_needs_an_armour(self):
        _engine, player = hero(power="crown_leap")
        player.add_item(crown.KEY)
        self.assertFalse(crown_powers.accept(player, "crown_endure"))
        self.assertEqual((player.crown_power, player.item_count(crown.KEY)), ("crown_leap", 1))
        _engine, player = hero()
        player.armor_key = ""
        player.add_item(crown.KEY)
        self.assertFalse(crown_powers.accept(player, "crown_leap"))
        self.assertFalse(crown_powers.accept(hero("zsivany")[1], "crown_leap"))

    def test_the_power_sleeps_without_it_and_may_move(self):
        engine, player = hero(power="crown_endure")
        old = player.armor_key
        player.add_item("plate+1")
        player.equip("plate+1")
        self.assertFalse(engine.begin_ability("crown_endure"))
        self.assertTrue(crown_powers.transfer(player, old))
        self.assertEqual((player.armor_key, player.item_count(old)), ("plate+1?hero", 0))
        self.assertTrue(engine.begin_ability("crown_endure"))

    def test_an_upgrade_keeps_it_heroic(self):
        _engine, player = hero(power="crown_leap")
        player.upgrade_armor(player.armor_key)
        self.assertEqual(split_upgrade(player.armor_key)[1], 3)
        self.assertTrue(crown_powers.ready(player))

    def test_the_kensai_needs_no_armour(self):
        _engine, player = hero()
        player.become_subclass("kensai")
        player.add_item(crown.KEY)
        self.assertTrue(crown_powers.accept(player, "crown_shockwave"))
        self.assertTrue(crown_powers.ready(player))
        self.assertEqual((player.armor_key, worn_key("", player, armor=True)), ("", "hero_kensai"))
        self.assertFalse(worn_key(player.helm_key, player))      # his head stays bare

    def test_every_path_has_an_armour_of_its_own(self):
        from game.data.classes import SUBCLASSES, base_class_key
        looks = set()
        for path in SUBCLASSES:
            _engine, player = hero(base_class_key(path))
            player.add_item(crown.KEY)
            crown_powers.accept(player, crown.choices(path)[0].key)
            before = crown.outfit(player)
            self.assertEqual(before, base_class_key(path))
            player.become_subclass(path)                    # the mask after the crown
            self.assertEqual(crown.outfit(player), path)
            self.assertEqual(worn_key(player.armor_key, player, armor=True), f"hero_{path}")
            if path != "kensai":
                self.assertIn(crown.ARMOR_NAMES[path], item_display_name(player.armor_key, player))
                self.assertEqual(item_visual(player.armor_key, player), f"item_hero_{path}")
            mesh = build_model(f"item_hero_{path}")
            looks.add((len(mesh.faces), mesh.faces[0].color, mesh.faces[-1].color))
        self.assertEqual((len(SUBCLASSES), len(looks), len(crown.ARMOR_NAMES)), (8, 8, 12))

    def test_arms_and_legs_take_the_colours_of_the_outfit(self):
        from game.render3d import models
        from game.render3d.hero_suits import DYES
        from game.data.classes import base_class_key
        for kind in crown.ARMOR_NAMES:
            if kind == "kensai":
                continue                                    # has limbs of his own
            base = base_class_key(kind)
            player = Player(0, 0, base)
            look = (f"player_{base}", player.color, player.accent_color)
            plain, heroic = (models.build_player_parts(*look, armor) for armor in ("plate", f"hero_{kind}"))
            old = {pair[0] for pair in DYES[f"hero_{kind}"]}
            for name in ("arm_r", "leg_l", "leg_r"):
                before, after = plain[name][0], heroic[name][0]
                self.assertEqual(before.vertices, after.vertices)
                changed = sum(a.color != b.color for a, b in zip(before.faces, after.faces))
                self.assertGreater(changed, len(before.faces) * 0.4, (kind, name))
                self.assertFalse(old & {face.color for face in after.faces}, (kind, name))

    def test_the_kensai_has_bare_strong_arms_and_folded_boots(self):
        from game.render3d import models
        player = Player(0, 0, "harcos")
        look = ("player_harcos", player.color, player.accent_color)
        plain, master = (models.build_player_parts(*look, armor) for armor in ("plate", "hero_kensai"))

        def width(mesh, low, high):
            xs = [v[0] for v in mesh.vertices if low <= v[2] <= high]
            return max(xs) - min(xs)
        for name in ("arm_l", "arm_r"):
            self.assertGreater(width(master[name][0], -0.20, 0.0), 1.25 * width(plain[name][0], -0.20, 0.0))
            self.assertEqual(master[name][1], plain[name][1])
            self.assertAlmostEqual(min(v[2] for v in master[name][0].vertices), -0.475)     # the grip stays
        for name in ("leg_l", "leg_r"):
            self.assertGreater(width(master[name][0], -0.30, -0.28), 1.2 * width(master[name][0], -0.24, -0.23))
            self.assertAlmostEqual(min(v[2] for v in master[name][0].vertices), -0.452)
        with_shield = models.build_player_parts(*look, "hero_kensai", "buckler")
        self.assertGreater(len(with_shield["arm_l"][0].faces), len(master["arm_l"][0].faces))

    def test_models(self):
        for key in ("item_kings_crown", *(f"item_hero_{kind}" for kind in crown.ARMOR_NAMES)):
            mesh = build_model(key)
            self.assertGreater(len(mesh.faces), 90, key)
            self.assertTrue(all(0 <= i < len(mesh.vertices) for face in mesh.faces for i in face.indices))


class TestPowers(unittest.TestCase):
    def test_leap(self):
        engine, player = hero(power="crown_leap")
        enemy, x = foe(engine, 4.0), player.x
        self.assertTrue(use(engine, "crown_leap", aim=(player.x + 3 * TILE, player.y)))
        self.assertGreater(player.x, x + 2 * TILE)
        self.assertLess(enemy.hp, 500)
        self.assertTrue(enemy.statuses.has("stun"))
        self.assertGreater(player.cooldowns["crown_leap"], 43.0)

    def test_shockwave_only_in_front(self):
        engine, player = hero(power="crown_shockwave")
        front, back = foe(engine, 3.0), foe(engine, -2.0)
        self.assertTrue(use(engine, "crown_shockwave", aim=(player.x + 90, player.y)))
        self.assertLess(front.hp, 500)
        self.assertTrue(front.statuses.has("cripple"))
        self.assertEqual(back.hp, 500)

    def test_endure_gives_back_half_in_three_blows(self):
        engine, player = hero(power="crown_endure")
        enemy = foe(engine, 1.2)
        use(engine, "crown_endure")
        hp = player.hp
        engine.apply_damage(player, 80, "physical", enemy)
        self.assertEqual(hp - player.hp, 20)
        run(engine, 4.0)
        self.assertEqual((player.t.payback, player.t.payback_blow), (3, 10))    # 60 held back, half, by three
        hp = player.hp
        engine.apply_damage(player, 20, "physical", enemy)
        self.assertEqual(hp - player.hp, 20)

    def test_blast_takes_the_element_of_the_wand(self):
        for wand, status in ((None, "burn"), ("wand_frost+1", "freeze")):
            engine, player = hero("varazslo", "crown_blast")
            if wand:
                player.add_item(wand)
            near, far = foe(engine, 3.0), foe(engine, -6.0)
            self.assertTrue(use(engine, "crown_blast"))
            self.assertTrue(near.statuses.has(status), wand)
            self.assertLess(near.hp, 500)
            self.assertEqual(far.hp, 500)

    def test_wild_magic_costs_no_charge(self):
        engine, player = hero("varazslo", "crown_wild_magic")
        player.add_item("wand_frost+1")
        enemy = foe(engine, 3.0)
        self.assertTrue(use(engine, "crown_wild_magic", target=enemy))
        run(engine, 0.6)
        self.assertLess(enemy.hp, 500)
        self.assertFalse(any(player.wand_charge.values()))

    def test_beacon(self):
        engine, player = hero("varazslo", "crown_beacon")
        home = player.x, player.y
        self.assertTrue(use(engine, "crown_beacon"))
        self.assertLess(player.cooldowns["crown_beacon"], 1.1)
        run(engine, 1.0)
        player.x += 4 * TILE
        self.assertTrue(use(engine, "crown_beacon"))
        self.assertEqual((player.x, player.y), home)
        self.assertGreater(player.cooldowns["crown_beacon"], 43.0)

    def test_smoke(self):
        engine, player = hero("zsivany", "crown_smoke")
        enemy, x = foe(engine, 1.5, 1.0), player.x
        self.assertTrue(use(engine, "crown_smoke", aim=(player.x + 5 * TILE, player.y)))
        self.assertGreater(player.x, x + 4 * TILE)
        self.assertTrue(enemy.statuses.has("blind"))

    def test_verdict_falls_at_the_end(self):
        engine, player = hero("zsivany", "crown_verdict")
        enemy = foe(engine, 2.0)
        self.assertTrue(use(engine, "crown_verdict", target=enemy))
        for _ in range(3):
            engine.apply_damage(enemy, 40, "physical", player)
        self.assertEqual((enemy.hp, enemy.doom["sum"]), (500, 180))
        run(engine, 8.0)
        self.assertEqual((enemy.hp, enemy.doom), (320, None))
        self.assertFalse(enemy.statuses.has("death_mark"))

    def test_clone_and_hawk_serve_for_a_while(self):
        for cls, key, seconds in (("zsivany", "crown_clone", 12.0), ("koborlo", "crown_hawk", 20.0)):
            engine, player = hero(cls, key)
            self.assertTrue(use(engine, key))
            self.assertEqual([ally.ally_kind for ally in engine.level.allies], [key])
            run(engine, seconds + 0.5)
            self.assertEqual(engine.level.allies, [])

    def test_the_hawk_uncovers_the_map(self):
        engine, player = hero("koborlo", "crown_hawk")
        engine.level.explored.clear()
        use(engine, "crown_hawk")
        self.assertGreater(len(engine.level.explored), 120)

    def test_blades_reach_three(self):
        engine, player = hero("koborlo", "crown_blades")
        enemies = [foe(engine, 3.0, dy) for dy in (-2.0, 0.0, 2.0)] + [foe(engine, -5.0)]
        self.assertTrue(engine.begin_ability("crown_blades"))
        for _ in range(8):
            run(engine, 0.05)
        self.assertEqual(len([m for m in engine.projectiles if m.label == "Szellempengék"])
                         + sum(enemy.hp < 500 for enemy in enemies[:3]), 3)

    def test_nature(self):
        engine, player = hero("koborlo", "crown_nature")
        speed, pause = player.speed_multiplier, player.attack_style().cooldown
        use(engine, "crown_nature")
        self.assertAlmostEqual(player.speed_multiplier, speed * 1.5)
        self.assertAlmostEqual(player.attack_style().cooldown, pause / 1.5)
        run(engine, 10.0)
        self.assertAlmostEqual(player.speed_multiplier, speed)


class TestGame(unittest.TestCase):
    def setUp(self):
        from game.game import Game
        self.game = game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=5)
        game.transition = game.popup = None

    def test_from_the_bag_and_through_a_save(self):
        from game.core.save_txt import apply_save, parse_save, serialize_game
        game, player = self.game, self.game.player
        self.assertNotIn("CROWN=", serialize_game(game))
        player.add_item(crown.KEY)
        game._use_item(crown.KEY)
        self.assertEqual(len(game.popup["buttons"]), 4)
        for power in crown.choices("harcos"):
            self.assertIn(power.description, game.popup["text"])
        game.draw()
        game._popup_choice("cancel")
        self.assertEqual(player.item_count(crown.KEY), 1)
        game._use_item(crown.KEY)
        game._popup_choice("crown_endure")
        key = player.armor_key
        self.assertTrue(crown.is_hero_armor(key))
        self.assertFalse(game._shop_sell(key))
        text = serialize_game(game)
        apply_save(game, parse_save(text))
        self.assertEqual((game.player.crown_power, game.player.armor_key), ("crown_endure", key))
        self.assertIn("crown_endure", game.player.abilities)

    def test_another_armour_offers_the_move(self):
        game, player = self.game, self.game.player
        player.add_item(crown.KEY)
        crown_powers.accept(player, "crown_leap")
        player.add_item("leather")
        game._equip_from_backpack("leather")
        self.assertEqual(game.popup["title"], "Hősi páncél")
        game._popup_choice("move")
        self.assertEqual(player.armor_key, "leather?hero")

    def test_the_king_leaves_it_also_to_old_heroes(self):
        game = self.game
        game.load_floor(20)
        king = game.level.boss
        game.engine.update(0.05)
        king.throne_shielded, king.hp, king.BLEED_PER_SECOND = False, 5, 400
        game.engine.apply_damage(king, 50, "physical", game.player)
        for _ in range(40):
            game.engine.update(0.05)
        self.assertFalse(king.alive)
        here = [item.key for item in game.level.items]
        self.assertEqual(here, [crown.KEY])
        game.level.sanitize_boss_floor()
        self.assertEqual(len(game.level.items), 1)
        game.level.items.clear()                            # a save from before the crown
        game.level.boss_defeated = True                     # the gate has sunk
        crown_powers.leave_for_old_heroes(game.level, game.player)
        self.assertEqual([item.key for item in game.level.items], [crown.KEY])
        crown_powers.leave_for_old_heroes(game.level, game.player)
        self.assertEqual(len(game.level.items), 1)


if __name__ == "__main__":
    unittest.main()
