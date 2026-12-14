"""Editable creature and dressing checks for the stage-nine model revisions."""
import unittest
from unittest.mock import patch
from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides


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

    def test_golem_head_and_limbs_overlap_torso(self):
        m=build_model('golem',(140,130,115))
        for index in (0,1,2,3,5):
            self.assertTrue(overlaps(bounds(m.parts[index]),bounds(m.parts[4])),index)
        self.assertLessEqual(len(m.faces),340)

    def test_skeleton_hips_collar_and_weapon_hand(self):
        m=build_model('skeleton',(200,195,175))
        self.assertTrue(all(overlaps(bounds(m.parts[12]),bounds(m.parts[i])) for i in (0,2,4)))
        self.assertTrue(all(overlaps(bounds(m.parts[13]),bounds(m.parts[i])) for i in (1,3,4)))
        self.assertTrue(all(overlaps(bounds(m.parts[17]),bounds(m.parts[i])) for i in (3,11)))
        self.assertLessEqual(len(m.faces),760)

    def test_corpse_and_hanging_connections(self):
        m=build_model('corpse')
        self.assertTrue(overlaps(bounds(m.parts[0]),bounds(m.parts[2])))
        self.assertTrue(all(overlaps(bounds(m.parts[0]),bounds(m.parts[i])) for i in (1,6,7)))
        h=build_model('hanging_skeleton')
        self.assertTrue(overlaps(bounds(h.parts[0]),bounds(h.parts[2])))
        self.assertTrue(overlaps(bounds(h.parts[18]),bounds(h.parts[21])))
        self.assertTrue(all(overlaps(bounds(h.parts[22]),bounds(h.parts[i])) for i in (8,12,15)))


if __name__=='__main__':unittest.main()
