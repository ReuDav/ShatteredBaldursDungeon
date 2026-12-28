"""Streamed remixes: choice of piece, fallback, and the remixer's loop."""

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from game import audio
from game.audio import AudioManager

TOOL = Path(__file__).resolve().parents[1] / "tools" / "zene" / "remix.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("zene_remix", TOOL)
    module = importlib.util.module_from_spec(spec)
    sys.modules["zene_remix"] = module
    spec.loader.exec_module(module)
    return module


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
        (folder / "remix").mkdir()
        for name in ("sewers_a", "sewers_b", "sewers_boss_a", "city_a"):
            (folder / "remix" / f"{name}.ogg").touch()
        for target in (patch("game.audio._audio_dir", return_value=folder),):
            target.start()
            self.addCleanup(target.stop)
        audio.remix_paths.cache_clear()
        self.addCleanup(audio.remix_paths.cache_clear)
        self.manager = AudioManager(0.5)
        if not self.manager.enabled:
            self.skipTest("no mixer")
        self.music = FakeMusic()
        change = patch("pygame.mixer.music", self.music, create=True)
        change.start()
        self.addCleanup(change.stop)

    def test_variants_moods_and_regions(self):
        names = lambda *a: [path.stem for path in audio.remix_paths(*a)]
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


class TestRemixer(unittest.TestCase):
    def setUp(self):
        self.tool = load_tool()

    def test_sound_past_the_end_comes_in_at_the_start(self):
        track = self.tool.Track(1000)
        track.add(900 / self.tool.SR, np.ones((250, 2), np.float32))
        self.assertTrue((track.data[:150] == 1).all() and (track.data[900:] == 1).all())
        self.assertTrue((track.data[150:900] == 0).all())

    def test_bars_close_whatever_the_length(self):
        for beats in range(1, 40):
            self.assertEqual(sum(self.tool._bars(beats)), beats)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg missing")
    def test_a_whole_remix_is_longer_and_has_no_seam(self):
        rate = self.tool.SR
        t = np.arange(rate * 8) / rate
        tone = 0.2 * np.sin(2 * np.pi * 220 * t) * np.exp(-(t % 0.5) * 6)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "in.wav"
            self.tool.save(source, np.stack((tone, tone), 1))
            style = self.tool.STYLES["boss"]["a"]
            short = self.tool.Style(style.tempo, 0, 14, style.mix, 1.0, drums=style.drums)
            out = self.tool.remix([source], short, bpm=120, log=lambda *_: None)
        self.assertGreater(len(out) / rate, 13.9)
        steps = np.abs(np.diff(out[:, 0]))
        self.assertLessEqual(abs(out[0, 0] - out[-1, 0]), steps.max())
        self.assertLess(np.abs(out).max(), 1.0)


if __name__ == "__main__":
    unittest.main()
