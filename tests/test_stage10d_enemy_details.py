"""Check upgraded enemies and their cheaper medium-distance meshes."""
import math
import unittest
from unittest.mock import patch
from game.render3d.models import build_model
from game.render3d.enemy_lod import select_enemy_mesh


class DetailedEnemyTest(unittest.TestCase):
    def test_gnoll_mesh_parts_and_spear(self):
        m = build_model('gnoll', (156, 133, 104))
        self.assertGreater(len(m.faces), 400)
        self.assertEqual(len(m.faces), len(m.face_parts))
        self.assertGreaterEqual(len(m.parts), 30)
        self.assertEqual([p.id for p in m.parts], [f'part_{i}' for i in range(len(m.parts))])
        def box(part):
            return tuple((min(v[a] + part.offset[a] for v in part.mesh.vertices),
                          max(v[a] + part.offset[a] for v in part.mesh.vertices)) for a in range(3))
        hand, spear = box(m.parts[14]), box(m.parts[27])
        self.assertTrue(all(hand[a][0] <= spear[a][1] and spear[a][0] <= hand[a][1]
                            for a in range(3)))
        self.assertGreater(box(m.parts[17])[1][1],box(m.parts[16])[1][1])
        for vertex in m.vertices:
            self.assertTrue(all(math.isfinite(x) for x in vertex))

    def test_demon_variants_and_medium_mesh(self):
        color=(172, 63, 60)
        for sprite in ('demon', 'blood_demon'):
            with self.subTest(sprite=sprite):
                full=build_model(sprite,color)
                medium=select_enemy_mesh(sprite,color,None,full,100)
                self.assertGreater(len(full.faces), 560)
                self.assertLess(len(medium.faces), len(full.faces)*.85)
                self.assertEqual(len(full.faces), len(full.face_parts))
                self.assertEqual([p.id for p in full.parts],
                                 [f'part_{i}' for i in range(len(full.parts))])
                self.assertIs(select_enemy_mesh(sprite,color,None,full,150),full)
                self.assertAlmostEqual(max(v[2] for v in medium.vertices),
                                       max(v[2] for v in full.vertices))

    def test_remaining_enemy_variants_and_lod(self):
        keys = ('evil_eye', 'elemental_fire', 'elemental_frost',
                'elemental_shock', 'elemental_chaos', 'dm100', 'dm200', 'dm201')
        color = (156, 133, 104)
        for sprite in keys:
            with self.subTest(sprite=sprite):
                full = build_model(sprite, color)
                self.assertGreater(len(full.faces), 300)
                self.assertEqual(len(full.faces), len(full.face_parts))
                self.assertEqual([p.id for p in full.parts],
                                 [f'part_{i}' for i in range(len(full.parts))])
                for f in full.faces:
                    self.assertGreaterEqual(len(f.indices), 3)
                    self.assertTrue(all(0 <= i < len(full.vertices) for i in f.indices))
                med = select_enemy_mesh(sprite, color, None, full, 100)
                self.assertLess(len(med.faces), .85 * len(full.faces))
                self.assertIs(select_enemy_mesh(sprite, color, None, full, 150), full)
                self.assertAlmostEqual(max(v[2] for v in med.vertices),
                                       max(v[2] for v in full.vertices), places=2)

    def test_medium_gnoll_is_cheaper_and_preserves_overrides(self):
        color=(156,133,104)
        full=build_model('gnoll',color)
        middle=select_enemy_mesh('gnoll',color,None,full,100)
        self.assertLess(len(middle.faces), len(full.faces)*.85)
        self.assertAlmostEqual(max(v[2] for v in middle.vertices),
                               max(v[2] for v in full.vertices))
        self.assertIs(select_enemy_mesh('gnoll',color,None,full,150), full)
        # LOD does not discard user-defined part edits.
        with patch('game.render3d.overrides.load_overrides',
                   return_value={'gnoll': {'parts': {'part_0': {'hidden': True}}}}):
            fresh=build_model('gnoll',(157,134,105))
            self.assertIs(select_enemy_mesh('gnoll',(157,134,105),None,fresh,100),fresh)
