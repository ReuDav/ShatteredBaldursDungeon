"""Rat/crab, open-door and editor compatibility regressions."""
import unittest
from unittest.mock import patch

from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides
from tests.rig_checks import bones, loose_joints


def bounds(part):
    return tuple((min(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices),
                  max(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


def boxes_overlap(a, b, tolerance=0.0):
    return all(a[i][0] <= b[i][1] + tolerance and b[i][0] <= a[i][1] + tolerance
               for i in range(3))


class CreatureAndSceneryTest(unittest.TestCase):
    def test_editor_part_ids_and_hide_overrides(self):
        original_counts = {'rat': 8, 'crab': 26, 'door_open': 23,
                           'door_open_double_left': 10, 'door_open_double_right': 10,
                           'pylon': 3, 'throne': 10}
        for key,count in original_counts.items():
            with self.subTest(key=key):
                mesh=build_model(key)
                self.assertEqual([p.id for p in mesh.parts[:count]],
                                 [f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.faces),len(mesh.face_parts))
                with patch('game.render3d.overrides.load_overrides',
                           return_value={key:{'parts':{'part_0':{'hidden':True}}}}):
                    self.assertLess(len(apply_overrides(key,mesh).faces),len(mesh.faces))

    def test_the_rat_keeps_its_tail_and_four_legs(self):
        rat = build_model('rat', (120, 100, 80))
        self.assertLessEqual({'head', 'tail', 'legL', 'legR', 'hindL', 'hindR'}, bones(rat))
        self.assertEqual(loose_joints(rat), [])

    def test_crab_eight_legs_and_two_claws_meet_the_shell(self):
        crab = build_model('crab', (176, 88, 64))
        legs = {f'leg{i}{side}' for i in range(4) for side in 'LR'}
        self.assertLessEqual(legs | {'clawL', 'clawR'}, bones(crab))
        self.assertEqual(loose_joints(crab), [])

    def test_open_door_straps_are_at_two_heights(self):
        mesh=build_model('door_open')
        lower,upper=bounds(mesh.parts[13]),bounds(mesh.parts[14])
        self.assertLess(lower[2][1],upper[2][0])
        for key in ('door_open_double_left','door_open_double_right'):
            mesh=build_model(key)
            lower,upper=bounds(mesh.parts[5]),bounds(mesh.parts[6])
            self.assertLess(lower[2][1],upper[2][0])
            handle=bounds(mesh.parts[7])
            self.assertAlmostEqual(handle[0][0],handle[0][1])
            self.assertGreater(handle[2][1]-handle[2][0],0.08)
            part=mesh.parts[7].mesh
            face=part.faces[0]
            a,b,c=(part.vertices[i] for i in face.indices[:3])
            nx=(b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1])
            self.assertGreater(nx if key.endswith('left') else -nx,0.0)


if __name__ == '__main__':
    unittest.main()
