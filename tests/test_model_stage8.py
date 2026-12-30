"""Regression tests for editable bat, spider and scenery revisions."""
import unittest
from unittest.mock import patch
from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides
from tests.rig_checks import bones, loose_joints


def bounds(part):
    return tuple((min(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices),
                  max(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


def overlap(a,b,tolerance=0):
    return all(a[i][0] <= b[i][1] + tolerance and b[i][0] <= a[i][1] + tolerance
               for i in range(3))


class BatSpiderSceneryTest(unittest.TestCase):
    def test_original_part_ids_and_overrides(self):
        for key,count in (('bat',5),('spider',13),('bone_pile',14),('torch',2),('torch_small',3)):
            with self.subTest(key=key):
                mesh=build_model(key,(120,100,80))
                self.assertEqual([p.id for p in mesh.parts[:count]], [f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.faces),len(mesh.face_parts))
                with patch('game.render3d.overrides.load_overrides',
                           return_value={key:{'parts':{'part_0':{'hidden':True}}}}):
                    self.assertLess(len(apply_overrides(key,mesh).faces),len(mesh.faces))

    def test_bat_wings_meet_body_and_keep_flat_colors(self):
        bat = build_model('bat', (120, 100, 80))
        self.assertLessEqual({'wingL', 'wingR'}, bones(bat))
        self.assertEqual(loose_joints(bat), [])
        self.assertLessEqual(len(bat.faces), 300)
        self.assertGreater(len({f.color for f in bat.faces}), 3)

    def test_spider_eight_legs_reach_the_body(self):
        spider = build_model('spider', (100, 130, 160))
        self.assertLessEqual({f'leg{i}{side}' for i in range(4) for side in 'LR'}, bones(spider))
        self.assertEqual(loose_joints(spider), [])

    def test_bone_eye_positions_and_flame_attachment(self):
        pile=build_model('bone_pile')
        for eye in pile.parts[-2:]:self.assertTrue(overlap(bounds(eye),bounds(pile.parts[1])))
        for key in ('torch','torch_small'):
            mesh=build_model(key)
            self.assertTrue(overlap(bounds(mesh.parts[0]),bounds(mesh.parts[1])))


if __name__=='__main__':unittest.main()
