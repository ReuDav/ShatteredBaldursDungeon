"""The start menu's scene follows the clock and never fails to draw."""

import datetime as dt
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.ui import menu_backdrop as mb  # noqa: E402


class TestCalendar(unittest.TestCase):
    def test_easter_dates(self):
        for year, month, day in ((2024, 3, 31), (2025, 4, 20), (2026, 4, 5),
                                 (2027, 3, 28), (2038, 4, 25)):
            self.assertEqual(mb.easter_sunday(year), dt.date(year, month, day))

    def test_holidays_and_seasons(self):
        for text, holiday, season in (
                ("2026-12-27", "christmas", "winter"),
                ("2026-12-31", "newyear", "winter"),
                ("2027-01-01", "newyear", "winter"),
                ("2026-12-06", "mikulas", "winter"),
                ("2026-02-14", "valentine", "winter"),
                ("2026-03-15", "national", "spring"),
                ("2026-04-05", "easter", "spring"),
                ("2026-08-20", "august20", "summer"),
                ("2026-10-31", "halloween", "autumn"),
                ("2026-11-01", "allsaints", "autumn"),
                ("2026-06-10", None, "summer")):
            date = dt.date.fromisoformat(text)
            with self.subTest(date=text):
                self.assertEqual(mb.holiday_of(date), holiday)
                self.assertEqual(mb.season_of(date), season)

    def test_light_weights_always_sum_to_one(self):
        for month in range(1, 13):
            for minute in range(0, 1440, 7):
                light = mb.light_of(dt.datetime(2026, month, 15, minute // 60,
                                                minute % 60))
                self.assertAlmostEqual(sum(light.values()), 1.0, places=6)

    def test_weather_is_steady_within_a_spell_and_fits_the_season(self):
        for day in range(1, 366):
            now = dt.datetime(2026, 1, 1, 10, 0) + dt.timedelta(days=day)
            weather = mb.weather_of(now)
            self.assertEqual(weather, mb.weather_of(now.replace(hour=11, minute=59)))
            if mb.season_of(now.date()) != "winter":
                self.assertNotEqual(weather, "snow")
            else:
                self.assertNotIn(weather, ("rain", "storm"))


class TestDrawing(unittest.TestCase):
    def test_every_holiday_and_weather_draws_day_and_night(self):
        surface = pygame.Surface((1280, 720))
        dates = ("2026-12-27", "2026-12-31", "2026-12-06", "2026-02-14",
                 "2026-03-15", "2026-04-05", "2026-05-01", "2026-08-20",
                 "2026-10-31", "2026-11-01", "2026-07-07")
        cases = [(date, hour, None) for date in dates for hour in (12, 22)]
        cases += [("2026-07-07", 18, weather) for weather in mb.WEATHERS]
        for date, hour, weather in cases:
            with self.subTest(date=date, hour=hour, weather=weather):
                now = dt.datetime.fromisoformat(date).replace(hour=hour)
                scene = mb.MenuBackdrop(lambda now=now: now, weather)
                for time in (0.0, 6.6, 17.2):
                    scene.draw(surface, time)
                colors = {tuple(surface.get_at((x, 660)))[:3]
                          for x in range(0, 1280, 16)}
                self.assertGreater(len(colors), 3)

    def test_scene_is_repainted_only_when_the_minute_changes(self):
        now = [dt.datetime(2026, 7, 7, 12, 0)]
        scene = mb.MenuBackdrop(lambda: now[0], "clear")
        surface = pygame.Surface((1280, 720))
        scene.draw(surface, 0.0)
        land = scene._land
        scene.draw(surface, 5.0)
        self.assertIs(scene._land, land)
        now[0] = dt.datetime(2026, 7, 7, 12, 1)
        scene.draw(surface, 7.0)
        self.assertIsNot(scene._land, land)


if __name__ == "__main__":
    unittest.main()
