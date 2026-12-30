"""The streamed score: choice of piece, fallback, loops and the remix plans."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


from game import audio
from game.audio import AudioManager


class FakeMusic:
    def __init__(self, broken=False):
        self.calls, self.broken = [], broken

    def load(self, path):
        if self.broken:
            raise OSError("broken file")
        self.calls.append(("load", Path(path).name))

    def play(self, loops=0, fade_ms=0):
        self.calls.append(("play", loops))

    def fadeout(self, _ms):
        self.calls.append(("fadeout",))

    def set_volume(self, value):
        self.calls.append(("volume", round(value, 2)))

    def stop(self):
        self.calls.append(("stop",))

    pause = unpause = stop


class TestStream(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        (folder / "zene").mkdir()
        for name in ("sewers_a", "sewers_b", "sewers_boss_a", "city_a"):
            (folder / "zene" / f"{name}.ogg").touch()
        for target in (patch("game.audio._audio_dir", return_value=folder),):
            target.start()
            self.addCleanup(target.stop)
        audio.track_paths.cache_clear()
        self.addCleanup(audio.track_paths.cache_clear)
        self.manager = AudioManager(0.5)
        if not self.manager.enabled:
            self.skipTest("no mixer")
        self.music = FakeMusic()
        change = patch("pygame.mixer.music", self.music, create=True)
        change.start()
        self.addCleanup(change.stop)

    def test_variants_moods_and_regions(self):
        names = lambda *a: [path.stem for path in audio.track_paths(*a)]
        self.assertEqual(names("sewers"), ["sewers_a", "sewers_b"])
        self.assertEqual(names("sewers", "boss"), ["sewers_boss_a"])
        self.assertEqual(names("dwarven"), ["city_a"])
        self.assertEqual(names("caves"), [])

    def test_it_loops_forever_and_is_not_restarted(self):
        self.assertTrue(self.manager.play_zone("sewers", pick=1))
        self.assertEqual(self.music.calls[0], ("load", "sewers_b.ogg"))
        self.assertIn(("play", -1), self.music.calls)
        before = len(self.music.calls)
        self.assertTrue(self.manager.play_zone("sewers", pick=1))
        self.assertEqual(len(self.music.calls), before)

    def test_the_boss_piece_starts_after_the_fade_without_waiting(self):
        self.manager.play_zone("sewers")
        self.manager.play_zone("sewers", mood="boss", fade_ms=1)
        self.assertNotIn(("load", "sewers_boss_a.ogg"), self.music.calls)
        with patch("game.audio.time.monotonic", return_value=1e12):
            self.manager.update()
        self.assertIn(("load", "sewers_boss_a.ogg"), self.music.calls)

    def test_a_missing_mood_plays_the_calm_piece(self):
        self.manager.play_zone("sewers", mood="tense")
        self.assertEqual(self.music.calls[0], ("load", "sewers_a.ogg"))

    def test_a_broken_file_falls_back_to_the_region_track(self):
        self.music.broken = True
        with patch.object(self.manager, "_play", return_value=True) as play:
            self.assertTrue(self.manager.play_zone("sewers"))
        self.assertEqual(play.call_args.args[1], "zone:sewers")


if __name__ == "__main__":
    unittest.main()
