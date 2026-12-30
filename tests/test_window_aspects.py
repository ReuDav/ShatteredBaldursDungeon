"""The dungeon must be visible behind the HUD at every window shape."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from game.game import Game


@pytest.mark.parametrize("size", [
    (1280, 720), (1920, 1200), (1280, 800), (1024, 768), (1280, 1024),
    (2560, 1080), (3440, 1440), (900, 1200),
])
def test_world_is_not_covered_by_the_hud_layer(tmp_path, monkeypatch, size):
    # Reported: black dungeon at 1920x1200 while HUD and minimap were fine.
    monkeypatch.setenv("DOTEYE_SETTINGS_DIR", str(tmp_path))
    monkeypatch.setenv("DOTEYE_SAVE_DIR", str(tmp_path))
    game = Game(seed=4242)
    game.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
    game._configure_viewport()
    game.start_new_game("harcos", seed=4242)
    game.run(max_frames=8)
    game.toast_text, game.toast_timer = "", 0.0
    game.draw()
    # The hero is lit by a torch and stands in the middle of the view, away
    # from every HUD panel.
    width, height = game.view_w, game.view_h
    middle = game.canvas.subsurface(
        (width * 3 // 10, height * 3 // 10, width * 4 // 10, height * 6 // 10))
    pixels = pygame.surfarray.array3d(middle).sum(2)
    assert (pixels > 60).mean() > 0.25
    # ... and the HUD is still drawn on top at the bottom of the canvas.
    bar = game.canvas.subsurface((0, height + 10, width, 100))
    assert (pygame.surfarray.array3d(bar).sum(2) > 60).mean() > 0.1
