"""Focused tests for the zone music cross-fade.

The music runs on two reserved mixer channels.  These tests use two short
generated WAV files, so they check the real channels and fade timing without
decoding the big shipped tracks.
"""

import os
import struct
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.audio import AudioManager


def write_silence(path: Path, seconds: float = 0.4) -> None:
    rate = 22050
    frames = int(rate * seconds)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(struct.pack("<h", 0) * 2 * frames)


class TestZoneCrossfade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.first = Path(self.tmp.name) / "first.wav"
        self.second = Path(self.tmp.name) / "second.wav"
        write_silence(self.first)
        write_silence(self.second)
        if pygame.mixer.get_init():
            pygame.mixer.stop()
        self.audio = AudioManager(0.5)
        if not self.audio.enabled or len(self.audio.channels) < 2:
            self.skipTest("no two-channel mixer on this machine")

    def tearDown(self):
        self.audio.shutdown()
        self.tmp.cleanup()

    def _paths(self, zone_key):
        return self.first if zone_key == "one" else self.second

    def test_the_old_and_new_track_overlap_during_the_fade(self):
        with patch("game.audio.zone_theme_path", side_effect=self._paths):
            self.assertTrue(self.audio.play_zone("one", fade_ms=200))
            self.assertTrue(self.audio.play_zone("two", fade_ms=200))
            # Both tracks are audible while the fade runs.
            self.assertEqual([ch.get_busy() for ch in self.audio.channels],
                             [True, True])
            self.assertEqual(self.audio.current_track, "zone:two")
            # The new channel starts quiet and climbs.
            new = self.audio.channels[1]
            self.assertLess(new.get_volume(), 0.5)
            time.sleep(0.4)
            busy = [ch.get_busy() for ch in self.audio.channels]
            self.assertEqual(sum(busy), 1, busy)
            self.assertTrue(busy[1], "the new track must keep playing")

    def test_volume_and_mute_touch_both_channels(self):
        with patch("game.audio.zone_theme_path", side_effect=self._paths):
            self.assertTrue(self.audio.play_zone("one", fade_ms=0))
            self.audio.set_volume(0.3)
            for channel in self.audio.channels:
                self.assertAlmostEqual(channel.get_volume(), 0.3, places=2)

            self.audio.toggle_mute()
            for channel in self.audio.channels:
                self.assertEqual(channel.get_volume(), 0.0)
            # Muting does not stop the music.
            self.assertTrue(self.audio.channels[0].get_busy())

            self.audio.toggle_mute()
            for channel in self.audio.channels:
                self.assertAlmostEqual(channel.get_volume(), 0.3, places=2)


if __name__ == "__main__":
    unittest.main()
