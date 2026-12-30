"""The start menu of the all-in-one program and every tool behind it."""

import importlib
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

import main as program
from game import __version__
from game.ui import launcher


@pytest.fixture
def menu():
    pygame.init()
    pygame.display.set_mode(launcher.SIZE)
    return launcher.Launcher()


def _click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1)


def test_buttons_fit_and_do_not_overlap(menu):
    rects = list(menu.buttons.values())
    frame = pygame.Rect(70, 50, 1140, 630)
    assert len(rects) == len(launcher.TOOLS) + 2
    for index, rect in enumerate(rects):
        assert frame.contains(rect)
        assert rect.collidelist(rects[index + 1:]) == -1
    for key, (_label, note) in launcher.TOOLS.items():
        assert launcher.theme.text_width(note, 14) < menu.buttons[key].width - 24


def test_mouse_works_at_every_window_size(menu):
    for size in ((1280, 720), (1920, 1200), (800, 600)):
        menu.window_size = size
        for key, rect in menu.buttons.items():
            pos = (rect.centerx * size[0] / 1280, rect.centery * size[1] / 720)
            assert menu.handle(_click(pos)) == key
    menu.window_size = launcher.SIZE
    assert menu.handle(_click((5, 5))) is None


def test_keyboard_reaches_every_entry(menu):
    seen, todo = {launcher.GAME}, [launcher.GAME]
    while todo:
        here = todo.pop()
        for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            menu.selected = here
            there = menu.move(*step)
            if there not in seen:
                seen.add(there)
                todo.append(there)
    assert seen == set(menu.buttons)
    menu.selected = "items"
    enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    assert menu.handle(enter) == "items"
    escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    assert menu.handle(escape) == launcher.QUIT


def test_menu_draws_and_closes_cleanly():
    assert launcher.Launcher("hiba").choose(max_frames=2) == launcher.QUIT
    pygame.init()                       # fonts must work again afterwards
    assert launcher.theme.get_font(16).render("x", True, (1, 1, 1))


@pytest.mark.parametrize("key", list(launcher.TOOLS))
def test_every_entry_reaches_its_own_tool(monkeypatch, key):
    modules = {
        "dojo": "tools.dojo.runner", "new-floor": "helper.new_floor_viewer_main",
        "floor": "helper.seed_map_viewer", "items": "helper.item_viewer",
        "entities": "helper.entity_viewer", "icons": "helper.icon_viewer",
        "editor": "helper.model_editor", "weapon-fit": "helper.weapon_fit_harness",
        "spawn-audit": "tools.spawn_audit.runner",
    }
    calls = []
    monkeypatch.setattr(importlib.import_module(modules[key]), "main",
                        lambda *argv: calls.append(argv))
    assert program.main(["--tool", key]) == 0
    assert len(calls) == 1


def test_failed_tool_leaves_a_readable_report(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "user_data_dir", lambda: tmp_path)
    module = importlib.import_module("helper.icon_viewer")
    monkeypatch.setattr(module, "main", lambda argv: 1 / 0)
    assert program.main(["--tool", "icons"]) == 1
    report = launcher.error_log().read_text(encoding="utf-8")
    assert f"v{__version__}" in report and "ZeroDivisionError" in report
    assert program.main(["--tool", "nincs-ilyen"]) == 2


def test_menu_comes_back_after_a_failed_game(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, "user_data_dir", lambda: tmp_path)
    shown = []

    def run(message=""):
        shown.append(message)
        return launcher.GAME if len(shown) < 3 else launcher.QUIT

    codes = iter([1, RuntimeError("x")])

    def game(argv):
        assert argv == ["--play"]
        code = next(codes)
        if isinstance(code, Exception):
            raise code
        return code

    monkeypatch.setattr(launcher, "run", run)
    monkeypatch.setattr(program, "run_main", game)
    assert program.main([]) == 0
    assert shown[0] == "" and "hibával leállt" in shown[1] and shown[2]


def test_item_viewer_catalogue_builds():
    # It could not start since the trap rework removed ``TrapType.weight``.
    from helper.item_viewer import _build_catalog
    assert _build_catalog()


def test_launch_opens_the_tool_and_then_the_menu(monkeypatch):
    order = []
    monkeypatch.setattr(launcher, "run_tool",
                        lambda key: order.append(key) or "vége")
    monkeypatch.setattr(launcher, "run",
                        lambda message="": order.append(message) or launcher.QUIT)
    assert program.main(["--launch", "items"]) == 0
    assert order == ["items", "vége"]
