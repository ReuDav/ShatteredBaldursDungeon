"""Attack animations: heroes, abilities, combos and enemies (visual only)."""
import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

from game.config import TILE
from game.core.gladiator import COMBO_DEFS
from game.data.abilities import ABILITIES
from game.data.bestiary import TEMPLATES
from game.render3d import ability_fx, enemy_anim, hero_anim
from game.render3d.mob_models import MOB_BUILDERS
from tools.dojo.runner import DojoGame


class AttackAnimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.game = DojoGame(seed=5)
        cls.game.start_dojo("harcos")
        cls.game.paused = False

    def draw(self):
        game, camera = self.game, self.game.renderer.camera
        surface = pygame.Surface((camera.view_w, camera.view_h))
        game.renderer.draw(surface, game.level, game.engine, game.player)

    def test_weights_peak_when_the_blow_lands(self):
        for windup in (0.18, 0.3, 0.58):
            w, s = enemy_anim.attack_weights(windup, windup, windup + 0.32)
            self.assertGreater(s, 0.95)
            w, s = enemy_anim.attack_weights(windup + 0.32, windup, windup + 0.32)
            self.assertLess(abs(w) + abs(s), 0.05)

    def test_every_enemy_has_a_rig(self):
        sprites = {template.sprite for template in TEMPLATES.values()}
        self.assertEqual(sprites - set(enemy_anim.RIGS) - set(MOB_BUILDERS), set())

    def test_every_ability_and_combo_has_its_own_move(self):
        plain = hero_anim.Move()
        for key in [*ABILITIES, *(combo[0] for combo in COMBO_DEFS), "throw"]:
            with self.subTest(key=key):
                self.assertIn(key, hero_anim.MOVES)
                self.assertNotEqual(hero_anim.MOVES[key], plain)

    def test_every_enemy_draws_through_its_whole_attack(self):
        game, player = self.game, self.game.player
        for key in TEMPLATES:
            with self.subTest(enemy=key):
                before = set(map(id, game.level.entities))
                game.engine.spawn_near(key, player.x + TILE, player.y, 0.2)
                new = [e for e in game.level.entities if id(e) not in before]
                if not new:
                    continue        # needs special ground (piranhas: water)
                game.engine.play_attack_anim(new[0], 0.3)
                for elapsed in (0.0, 0.15, 0.3, 0.45):
                    new[0].attack_anim_elapsed = elapsed
                    self.draw()
                for entity in new:
                    game.level.entities.remove(entity)

    def test_effects_draw_and_expire(self):
        game, player = self.game, self.game.player
        for kind in ability_fx._DRAW:
            with self.subTest(kind=kind):
                game.engine.fx.clear()
                game.engine.add_fx(kind, player.x, player.y, 0.5, wait=0.1,
                                   delay=0.2, radius=1.5, dx=1.0, dy=0.0,
                                   tx=player.x + TILE, ty=player.y, points=[
                                       (player.x, player.y),
                                       (player.x + TILE, player.y)])
                for _ in range(7):
                    self.draw()
                    game.engine._update_visuals(0.1)
                self.assertEqual(game.engine.fx, [])

    def test_blow_keeps_its_aim_when_the_monster_walks_off(self):
        engine, player = self.game.engine, self.game.player
        before = set(map(id, self.game.level.entities))
        engine.spawn_near("goblin", player.x + TILE, player.y, 0.2)
        goblin = next(e for e in self.game.level.entities if id(e) not in before)
        goblin.facing = (-1.0, 0.0)
        engine.play_attack_anim(goblin, 0.3)
        goblin.facing = (1.0, 0.0)
        self.assertEqual(goblin.attack_facing, (-1.0, 0.0))
        self.game.level.entities.remove(goblin)


if __name__ == "__main__":
    unittest.main()
