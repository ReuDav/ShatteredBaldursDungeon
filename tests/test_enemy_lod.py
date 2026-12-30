"""Mid-distance creature meshes preserve identity and reduce renderer work."""
import unittest
from unittest.mock import patch

from game.render3d.enemy_lod import LOD_FAR_PX, LOD_NEAR_PX, select_enemy_mesh
from game.render3d.models import build_model


class EnemyLodTest(unittest.TestCase):
    def test_near_medium_far_bands(self):
        for sprite in ('rat', 'hellhound', 'goblin', 'skeleton', 'wraith'):
            with self.subTest(sprite=sprite):
                color = (172, 146, 122)
                full = build_model(sprite, color)
                select = lambda px: select_enemy_mesh(sprite, color, None, full, px)
                self.assertIs(select(LOD_NEAR_PX), full)
                coarse = select(LOD_FAR_PX)
                self.assertIsNot(coarse, full)
                self.assertIs(coarse, select(LOD_NEAR_PX - 0.1))
                self.assertLess(len(coarse.faces), len(full.faces))
                self.assertAlmostEqual(max(v[2] for v in coarse.vertices),
                                       max(v[2] for v in full.vertices), places=2)
                self.assertIs(select(LOD_FAR_PX - 0.1), build_model('entity_lod', color))

    def test_no_override_or_boss_regression(self):
        for sprite in ('goo', 'dwarf_king', 'yog'):
            full = build_model(sprite)
            self.assertIs(select_enemy_mesh(sprite, (180,160,130), None, full, 100), full)
        full = build_model('goblin', (170,145,123))
        with patch('game.render3d.overrides.load_overrides', return_value={'goblin': {'parts': {'part_0': {'hidden': True}}}}):
            self.assertIs(select_enemy_mesh('goblin', (170,145,123), None, full, 100), full)
