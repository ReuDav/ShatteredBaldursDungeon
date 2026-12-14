"""Isolated reference-rasterizer tests; not a test of game integration."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import unittest
import pygame
from game.render3d.depth_prototype import DepthPrototype,clip_near


class DepthPrototypeTest(unittest.TestCase):
    def test_near_clip_splits_crossing_triangle(self):
        p=clip_near([(-1,0,.5),(1,0,2),(0,1,2)],near=1)
        self.assertEqual(len(p),4)
        self.assertEqual(sum(abs(v[2]-1)<1e-9 for v in p),2)
        self.assertTrue(all(v[2]>=1 for v in p))
        self.assertEqual(clip_near([(0,0,.5),(1,0,.5),(0,1,.5)],1),[])

    def test_intersecting_depth_is_order_independent(self):
        sloped=((8,8,1.0),(56,8,.1),(8,56,.1))
        # Avoid exact intersection ties at pixel centres: ties deliberately
        # keep the first fragment and cannot be order-independent.
        flat=((8,8,.4137),(56,8,.4137),(8,56,.4137))
        def draw(reverse):
            r=DepthPrototype(64,64,(0,0,0));items=[(sloped,(255,0,0)),(flat,(0,0,255))]
            for v,c in reversed(items) if reverse else items:r.draw_screen_triangle(v,c)
            return r
        a,b=draw(False),draw(True)
        self.assertEqual(pygame.image.tostring(a.surface,'RGB'),pygame.image.tostring(b.surface,'RGB'))
        self.assertEqual(a.surface.get_at((12,12))[:3],(255,0,0))
        self.assertEqual(a.surface.get_at((40,12))[:3],(0,0,255))

    def test_triangle_shared_edge_has_no_holes(self):
        r=DepthPrototype(32,32,(0,0,0));red=(200,10,20)
        r.draw_screen_triangle(((5,5,1),(25,5,1),(5,25,1)),red)
        r.draw_screen_triangle(((25,5,1),(25,25,1),(5,25,1)),red)
        for y in range(5,25):
            for x in range(5,25):self.assertEqual(r.surface.get_at((x,y))[:3],red)

    def test_equal_depth_keeps_first_color(self):
        r=DepthPrototype(32,32,(0,0,0));tri=((1,1,.3),(30,1,.3),(1,30,.3))
        r.draw_screen_triangle(tri,(255,0,0));r.draw_screen_triangle(tri,(0,0,255))
        self.assertEqual(r.surface.get_at((4,4))[:3],(255,0,0))

    def test_perspective_clip_and_viewport(self):
        r=DepthPrototype(64,64,(0,0,0))
        n=r.draw_view_triangle(((-2,-1,.1),(1,-1,1),(0,1,1)),(30,220,70),focal=28,near=.16)
        self.assertGreater(n,0)
        self.assertLessEqual(n,64*64)
        self.assertEqual(r.draw_view_triangle(((0,0,.05),(1,0,.05),(0,1,.05)),(1,2,3),focal=28),0)

    def test_orthographic_linear_depth_and_clear(self):
        r=DepthPrototype(32,32,(0,0,0));near=((2,2,-2),(30,2,-2),(2,30,-2));far=((2,2,-5),(30,2,-5),(2,30,-5))
        r.draw_screen_triangle(near,(9,200,9));r.draw_screen_triangle(far,(200,9,9))
        self.assertEqual(r.surface.get_at((4,4))[:3],(9,200,9))
        r.clear();r.draw_screen_triangle(far,(200,9,9));self.assertEqual(r.surface.get_at((4,4))[:3],(200,9,9))

    def test_degenerate_and_alpha_rejected(self):
        r=DepthPrototype(16,16)
        self.assertEqual(r.draw_screen_triangle(((1,1,1),(2,2,1),(3,3,1)),(1,2,3)),0)
        with self.assertRaises(ValueError):r.draw_screen_triangle(((1,1,1),(10,1,1),(1,10,1)),(1,2,3,128))
        with self.assertRaises(ValueError):clip_near([(0,0,1)],0)


if __name__=='__main__':unittest.main()
