"""Geometry and editor regression tests for the scenery refactor."""
import math
import unittest
from unittest.mock import patch
from game.render3d.models import build_model
from game.render3d.overrides import apply_overrides


def bounds(part):
    return tuple((min(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices),
                  max(v[i] * part.scale[i] + part.offset[i] for v in part.mesh.vertices))
                 for i in range(3))


class SceneryModelsTest(unittest.TestCase):
    def test_existing_part_ids_and_overrides(self):
        old_counts = {'barricade': 9, 'bookshelf': 37, 'bookshelf_burning': 52,
                      'pedestal': 4, 'pillar': 3, 'stairs_down': 19,
                      'stairs_up': 9, 'stone_column': 8, 'well': 23}
        for key, count in old_counts.items():
            with self.subTest(key=key):
                mesh = build_model(key)
                self.assertEqual([p.id for p in mesh.parts[:count]],
                                 [f'part_{i}' for i in range(count)])
                self.assertEqual(len(mesh.face_parts), len(mesh.faces))
                with patch('game.render3d.overrides.load_overrides',
                           return_value={key: {'parts': {'part_0': {'hidden': True}}}}):
                    self.assertLess(len(apply_overrides(key, mesh).faces), len(mesh.faces))

    def test_books_fit_beneath_each_shelf(self):
        mesh = build_model('bookshelf')
        for index, z in enumerate((0.18, 0.56, 0.94, 1.30)):
            upper = (0.56, 0.94, 1.30, 1.48)[index]
            for part in mesh.parts[5+7*index:10+7*index]:
                lo,hi = bounds(part)[2]
                self.assertAlmostEqual(lo, z + 0.045)
                self.assertLessEqual(hi, upper + 1e-8)

    def test_well_blocks_retain_original_part_origins(self):
        mesh=build_model('well')
        for i,part in enumerate(mesh.parts[:8]):
            self.assertAlmostEqual(part.offset[0], 0.34*math.cos(math.tau*i/8))
            self.assertAlmostEqual(part.offset[1], 0.34*math.sin(math.tau*i/8))
            self.assertAlmostEqual(bounds(part)[2][1], 0.34)
        self.assertAlmostEqual(bounds(mesh.parts[0])[0][1],0.46,delta=0.01)

    def test_stair_marker_posts_intersect_markers_and_rail(self):
        mesh=build_model('stairs_up')
        for marker, rail, post in ((6,5,9),(8,7,10)):
            a,b,c=(bounds(mesh.parts[i]) for i in (marker,rail,post))
            for dim in range(3):
                self.assertLess(a[dim][0],c[dim][1]);self.assertGreater(a[dim][1],c[dim][0])
                self.assertLess(b[dim][0],c[dim][1]);self.assertGreater(b[dim][1],c[dim][0])

    def test_barricade_cross_braces_keep_editor_origins(self):
        mesh=build_model('barricade')
        signs=[]
        for part in mesh.parts[5:7]:
            self.assertEqual(part.offset,(0.0,-0.06,0.0))
            low=min(part.mesh.vertices,key=lambda p:p[2]);high=max(part.mesh.vertices,key=lambda p:p[2])
            signs.append(high[0]-low[0])
        self.assertLess(signs[0]*signs[1],0)


if __name__ == '__main__':
    unittest.main()
