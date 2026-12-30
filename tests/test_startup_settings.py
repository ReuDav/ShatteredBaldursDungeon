"""The game must start with every settings file a player can end up with."""

import json
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest

from game.game import Game


def _start(tmp_path, monkeypatch, text):
    monkeypatch.setenv("DOTEYE_SETTINGS_DIR", str(tmp_path))
    (tmp_path / "settings.json").write_text(text, encoding="utf-8")
    return Game()


def test_saved_free_camera_does_not_stop_the_next_start(tmp_path, monkeypatch):
    # Reported crash: 'Game' object has no attribute 'player'.
    game = _start(tmp_path, monkeypatch, json.dumps({"camera_mode": "free"}))
    assert game.camera_mode == "free"
    assert game.player is None
    game.draw()
    game.start_new_game("harcos", seed=4242)
    game.run(max_frames=3)
    assert game.player is not None


@pytest.mark.parametrize("data", [
    {"seed": "not a number"},
    {"seed": None, "camera_mode": 5, "camera_pitch": "x", "camera_distance": []},
    {"music_volume": "loud", "sfx_volume": None, "mouse_move": "a",
     "mouse_sensitivity": {}, "weather_precipitation": "wet"},
    {"minimap": "wide", "keybinds": [1, 2], "attack_mode": 7},
])
def test_damaged_values_fall_back_to_defaults(tmp_path, monkeypatch, data):
    assert _start(tmp_path, monkeypatch, json.dumps(data)).mode == "menu"


@pytest.mark.parametrize("text", ["", "{", "[]", "null"])
def test_unreadable_settings_file_is_ignored(tmp_path, monkeypatch, text):
    assert _start(tmp_path, monkeypatch, text).mode == "menu"


def test_missing_mixer_only_silences_the_game(tmp_path, monkeypatch):
    class NoMixer:
        def __getattr__(self, name):
            raise NotImplementedError("mixer module not available")

    monkeypatch.setattr("game.audio.pygame.mixer", NoMixer())
    game = _start(tmp_path, monkeypatch, "{}")
    assert not game.audio.enabled
    game.start_new_game("harcos", seed=4242)
    game.audio.play_sfx("ui_click", 0.5)
    game.run(max_frames=3)
