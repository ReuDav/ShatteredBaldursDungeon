"""Detailed boss models retain original parts and provide medium-distance LOD."""
import math
import unittest
from game.render3d.models import build_model
from game.render3d import enemy_lod
from game.render3d.renderer3d import entity_yaw
from game.render3d.organic_boss_model import _original_build_goo, _original_build_yog


class BossDetailsTest(unittest.TestCase):
    def test_model_local_front_faces_entity_direction(self):
        fronts = {'dm100':(0,-1), 'dm200':(1,0), 'dm201':(1,0),
                  'succubus':(0,-1), 'dm300':(0,-1), 'dwarf_king':(0,-1),
                  'yog':(0,-1), 'fist_earth':(0,-1), 'fist_fire':(0,-1),
                  'fist_dark':(0,-1), 'fist_hunger':(0,-1),
                  'demon':(0,1), 'gnoll':(0,1)}
        for sprite, (x,y) in fronts.items():
            for facing in ((1.,0.),(0.,1.),(-1.,0.),(0.,-1.)):
                with self.subTest(sprite=sprite, facing=facing):
                    yaw=entity_yaw(sprite,facing)
                    self.assertAlmostEqual(x*math.cos(yaw)-y*math.sin(yaw),facing[0])
                    self.assertAlmostEqual(x*math.sin(yaw)+y*math.cos(yaw),facing[1])

    def test_organic_boss_legacy_geometry(self):
        for sprite, builder, count in (('goo', _original_build_goo, 12),
                                        ('yog', _original_build_yog, 156)):
            with self.subTest(sprite=sprite):
                color=(160,48,54)
                full=build_model(sprite,color)
                old=builder(color)
                self.assertGreater(len(full.faces),len(old.faces))
                self.assertEqual([p.id for p in full.parts[:count]],
                                 [f'part_{i}' for i in range(count)])
                for a,b in zip(full.parts[:count],old.parts[:count]):
                    self.assertEqual(a.mesh.vertices,b.mesh.vertices)
                    self.assertEqual(a.mesh.faces,b.mesh.faces)
                    self.assertEqual(a.offset,b.offset)
                    self.assertEqual(a.scale,b.scale)
                self.assertEqual(len(full.faces),len(full.face_parts))
                self.assertIs(enemy_lod.select_enemy_mesh(sprite,color,None,full,100),full)

    def test_goo_stands_on_the_floor(self):
        mesh = build_model('goo', (60, 60, 70))
        heights = [v[2] for v in mesh.vertices]
        self.assertGreaterEqual(min(heights), -0.01)
        self.assertGreater(max(heights), 0.35)

    def test_goo_has_no_eyes(self):
        mesh = build_model('goo', (60, 60, 70))
        pale = [face for face in mesh.faces if min(face.color) > 200]
        self.assertEqual(pale, [])

    def test_legacy_parts_and_mid_distance_meshes(self):
        color = (161, 143, 119)
        originals = {'dwarf_king':44, 'crystal':10,
                     'fist_earth':7, 'fist_fire':7, 'fist_dark':7, 'fist_hunger':7}
        boss_original = {'dwarf_king':enemy_lod._legacy_dwarf_king}
        for sprite, count in originals.items():
            with self.subTest(sprite=sprite):
                full = build_model(sprite, color)
                base = (boss_original.get(sprite) or enemy_lod._BUILDERS[sprite])(color, None)
                self.assertGreaterEqual(len(full.faces), 2 * len(base.faces))
                self.assertEqual(len(full.faces), len(full.face_parts))
                self.assertEqual([p.id for p in full.parts[:count]],
                                 [f'part_{i}' for i in range(count)])
                for index, (a,b) in enumerate(zip(full.parts[:count], base.parts[:count])):
                    # Fist parts 0..5 are intentionally reshaped; their IDs,
                    # material role, offsets and scales stay in place.
                    if not (sprite.startswith('fist_') and index <= 5):
                        self.assertEqual(a.mesh.vertices, b.mesh.vertices)
                        self.assertEqual(a.mesh.faces, b.mesh.faces)
                    self.assertEqual(a.offset, b.offset)
                    self.assertEqual(a.scale, b.scale)
                medium = enemy_lod.select_enemy_mesh(sprite, color, None, full, 100)
                if sprite in boss_original:
                    self.assertIs(medium, full)
                else:
                    self.assertLess(len(medium.faces), .85 * len(full.faces))
                self.assertIs(enemy_lod.select_enemy_mesh(sprite,color,None,full,150),full)
                self.assertAlmostEqual(max(v[2] for v in medium.vertices),
                                       max(v[2] for v in full.vertices))
