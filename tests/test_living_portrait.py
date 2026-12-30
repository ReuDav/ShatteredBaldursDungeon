"""Living portraits: faces, wounds, one look per effect, for all four heroes."""

import time
import unittest
from types import SimpleNamespace

import numpy as np

from game.core.status import EFFECT_FACTORIES, StatusSet, make_effect
from game.ui import living_portrait as LP


def hero(hp=100.0, **more):
    values = dict(hp=hp, max_hp=100, alive=True, statuses=StatusSet(), moving=False,
                  facing=(0.0, 1.0), pending=None, hero_class="harcos", barrier=0.0)
    return SimpleNamespace(**{**values, **more})


def picture(kind, effects=(), ratio=1.0, **mood):
    state = LP.Mood(clock=1.3)
    for name, value in mood.items():
        setattr(state, name, value)
    if "face" not in mood:
        state.face = "dead" if state.dying >= 0 else state._pick(hero(ratio * 100), set(effects))
    return LP.paint(kind, state, set(effects), ratio)


class TestPictures(unittest.TestCase):
    def test_every_effect_is_known(self):
        self.assertEqual(LP.DRAWN, set(EFFECT_FACTORIES))

    def test_every_state_changes_every_hero(self):
        for kind in LP.LOOKS:
            self.assertTrue(LP.available(kind))
            calm = picture(kind)
            self.assertEqual(calm.shape, (LP.VIEW, LP.VIEW, 3))
            states = {key: picture(kind, (key,)) for key in EFFECT_FACTORIES}
            states.update(half=picture(kind, ratio=0.4), low=picture(kind, ratio=0.1),
                          angry=picture(kind, face="angry"), grin=picture(kind, face="grin"),
                          wet=picture(kind, wet=4.0), dead=picture(kind, dying=4.0),
                          turned=picture(kind, head=(2, 0), gaze=(2, 0)))
            for name, image in states.items():
                changed = (np.abs(image.astype(int) - calm).sum(2) > 24).sum()
                self.assertGreater(changed, 25, f"{kind}: {name}")

    def test_poison_is_green_and_ice_is_blue(self):
        for kind in LP.LOOKS:
            look = LP.LOOKS[kind]
            x, y = look.nose - 4, look.hairline + 10 - look.top
            calm = picture(kind)[y:y + 6, x - 8:x].mean((0, 1))
            green = picture(kind, ("poison",))[y:y + 6, x - 8:x].mean((0, 1))
            ice = picture(kind, ("freeze",)).mean((0, 1))
            self.assertGreater(green[1] - green[0], calm[1] - calm[0] + 20)
            self.assertGreater(ice[2], ice[0] + 15)

    def test_every_pair_of_effects_can_be_painted(self):
        keys = sorted(EFFECT_FACTORIES)
        for index, key in enumerate(keys):
            picture("varazslo", (key, keys[index - 1], keys[index - 7]), 0.2, wet=1.0)


class TestMood(unittest.TestCase):
    def run_for(self, mood, player, seconds, water=False):
        for _ in range(int(seconds * 12)):
            mood.update(player, 1 / 12, water)

    def test_a_standing_hero_looks_around_and_blinks(self):
        mood, player, seen, blinks = LP.Mood(), hero(), set(), 0
        for _ in range(12 * 30):
            mood.update(player, 1 / 12)
            seen.add((mood.gaze, mood.head))
            blinks += mood.blink > 0
        self.assertGreater(len(seen), 5)
        self.assertGreater(blinks, 3)

    def test_fight_then_critical_then_calm(self):
        mood, player = LP.Mood(), hero()
        mood.update(player, 0.1)
        player.last_strike_time = 3.0
        mood.update(player, 0.1)
        self.assertEqual(mood.face, "angry")
        player.last_crit_time = 3.0
        mood.update(player, 0.1)
        self.assertEqual(mood.face, "grin")
        self.run_for(mood, player, 6)
        self.assertEqual(mood.face, "calm")

    def test_water_puts_the_hair_out_and_leaves_it_wet_for_a_while(self):
        mood, player = LP.Mood(), hero()
        player.statuses.add(make_effect("burn"))
        mood.update(player, 0.1)
        self.assertEqual(mood.face, "scream")
        player.statuses.clear_washable()
        mood.update(player, 0.1, on_water=True)
        self.assertGreater(mood.wet, 3.0)
        self.run_for(mood, player, 6)
        self.assertEqual(mood.wet, 0.0)

    def test_flames_that_burn_out_on_dry_land_leave_no_water(self):
        mood, player = LP.Mood(), hero()
        player.statuses.add(make_effect("burn"))
        mood.update(player, 0.1)
        player.statuses.clear_all()
        mood.update(player, 0.1)
        self.assertEqual(mood.wet, 0.0)

    def test_a_new_hero_does_not_inherit_the_old_ones_wounds(self):
        mood, old = LP.Mood(), hero(10.0)
        mood.update(old, 0.1)
        old.alive = False
        mood.update(old, 0.1)
        self.assertEqual(mood.face, "dead")
        fresh = hero()
        mood.update(fresh, 0.1)
        self.assertEqual((mood.face, mood.hurt, mood.healed), ("calm", 0.0, 0.0))

    def test_a_calm_hero_costs_almost_nothing(self):
        portrait, player = LP.LivingPortrait(), hero()
        now = 0.0
        for _ in range(600):
            now += 1 / 12
            portrait.surface(player, now, (102, 102))
        began = time.perf_counter()
        for _ in range(240):
            now += 1 / 12
            portrait.surface(player, now, (102, 102))
        self.assertLess((time.perf_counter() - began) / 240, 0.004)


class TestGoodNews(unittest.TestCase):
    def test_every_good_effect_starts_with_a_smile_and_a_glow(self):
        for key, color in LP.GOOD.items():
            mood, player = LP.Mood(), hero()
            mood.update(player, 1 / 12)
            player.statuses.add(make_effect(key))
            mood.update(player, 1 / 12)
            self.assertEqual((mood.face, mood.glow), ("smile", color), key)
            first = LP.paint("harcos", mood, {key}, 1.0)
            for _ in range(12 * 3):
                mood.update(player, 1 / 12)
            self.assertEqual(mood.joy, 0.0, key)
            later = LP.paint("harcos", mood, {key}, 1.0)
            changed = (np.abs(first.astype(int) - later).sum(2) > 40).sum()
            self.assertGreater(changed, 600, key)

    def test_a_new_level_and_new_strength_shine_golden(self):
        for change in (dict(level=2), dict(stats={"STR": 11})):
            mood, player = LP.Mood(), hero(level=1, stats={"STR": 10})
            for _ in range(5):
                mood.update(player, 1 / 12)
            self.assertEqual(mood.proud, 0.0)
            for name, value in change.items():
                setattr(player, name, value)
            mood.update(player, 1 / 12)
            self.assertGreater(mood.proud, 3.0)
            self.assertEqual((mood.face, mood.glow), ("smile", LP.GOLD))

    def test_bad_effects_bring_no_joy_and_a_loaded_hero_does_not_celebrate(self):
        mood, player = LP.Mood(), hero(level=1)
        mood.update(player, 1 / 12)
        player.statuses.add(make_effect("poison"))
        mood.update(player, 1 / 12)
        self.assertEqual(mood.joy, 0.0)
        mood.update(hero(level=9), 1 / 12)
        self.assertEqual(mood.proud, 0.0)


if __name__ == "__main__":
    unittest.main()
