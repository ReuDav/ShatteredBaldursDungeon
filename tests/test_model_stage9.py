"""Editable creature and dressing checks for the stage-nine model revisions."""
import unittest
from unittest.mock import patch
from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides
from tests.rig_checks import bones, loose_joints


def bounds(part):
    return tuple((min(v[i]*part.scale[i]+part.offset[i] for v in part.mesh.vertices),
                  max(v[i]*part.scale[i]+part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


def overlaps(a,b):
    return all(a[i][0] <= b[i][1] and b[i][0] <= a[i][1] for i in range(3))


class StageNineModelsTest(unittest.TestCase):
    def test_existing_editor_parts_and_override(self):
        for key,count in (('golem',8),('skeleton',12),('corpse',3),('hanging_skeleton',22)):
            with self.subTest(key=key):
                mesh=build_model(key,(120,100,80))
                self.assertEqual([p.id for p in mesh.parts[:count]],[f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.faces),len(mesh.face_parts))
                with patch('game.render3d.overrides.load_overrides',return_value={key:{'parts':{'part_0':{'hidden':True}}}}):
                    self.assertLess(len(apply_overrides(key,mesh).faces),len(mesh.faces))

    def test_golem_head_and_limbs_meet_the_torso(self):
        golem = build_model('golem', (140, 130, 115))
        self.assertLessEqual({'head', 'armL', 'armR', 'legL', 'legR', 'chest'}, bones(golem))
        self.assertEqual(loose_joints(golem), [])

    def test_skeleton_bones_hang_together(self):
        for key in ('skeleton', 'bone_skeleton'):
            skeleton = build_model(key, (200, 195, 175))
            self.assertLessEqual({'head', 'jaw', 'chest', 'hips', 'foreL', 'foreR', 'shinL', 'shinR'}, bones(skeleton))
            self.assertEqual(loose_joints(skeleton), [])
            self.assertLessEqual(len(skeleton.faces), 760)

    def test_corpse_and_hanging_connections(self):
        m=build_model('corpse')
        self.assertTrue(overlaps(bounds(m.parts[0]),bounds(m.parts[2])))
        self.assertTrue(all(overlaps(bounds(m.parts[0]),bounds(m.parts[i])) for i in (1,6,7)))
        h=build_model('hanging_skeleton')
        self.assertTrue(overlaps(bounds(h.parts[0]),bounds(h.parts[2])))
        self.assertTrue(overlaps(bounds(h.parts[18]),bounds(h.parts[21])))
        self.assertTrue(all(overlaps(bounds(h.parts[22]),bounds(h.parts[i])) for i in (8,12,15)))


if __name__=='__main__':unittest.main()
