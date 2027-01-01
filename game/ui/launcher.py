"""Start menu of the all-in-one executable: the game and every tool.

``main.py`` opens it when the program starts without arguments.  The game runs
in the same process; a tool runs as a second copy of the program (``--tool
NAME``), so it owns its window and its settings, and the menu comes back when
the tool closes.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pygame

from game import __version__
from game.config import GAME_TITLE
from game.paths import project_root, user_data_dir
from game import updater as updates
from game.ui import theme
from game.ui.menu_backdrop import MenuBackdrop

SIZE = (1280, 720)
GAME = "game"
QUIT = "quit"
UPDATE = "update"
#: The switch of the automatic update, at the bottom of the panel.
SWITCH = pygame.Rect(820, 632, 372, 28)

#: key -> (label, what it is for).  The order is the order on the screen.
TOOLS: dict[str, tuple[str, str]] = {
    "dojo": ("Edzőterem", "Gyakorlás bábukon, ingyen bolttal"),
    "new-floor": ("Szintbejáró", "Bármelyik szint bejárása hőssel, sebezhetetlenül"),
    "floor": ("Szintnéző", "Mind a 26 szint térképe és 3D képe"),
    "items": ("Tárgynéző", "Minden fegyver, páncél és tárgy 3D-ben"),
    "entities": ("Lénynéző", "Ellenfelek, főellenségek és árusok 3D-ben"),
    "icons": ("Ikonnéző", "A képességek és tárgyak ikonjai"),
    "editor": ("Modellszerkesztő", "3D modellek átalakítása"),
    "weapon-fit": ("Fegyverpróba", "Hogyan áll a fegyver a hős kezében"),
    "spawn-audit": ("Ellenfél-felmérés", "Hol és mikor jelennek meg az ellenfelek"),
}


def error_log() -> Path:
    """Traceback of the last start that failed; safe to send to the author."""
    return user_data_dir() / "hiba.txt"


def tool_command(key: str) -> list[str]:
    """Command line of the second copy that runs one tool."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--tool", key]
    return [sys.executable, str(project_root() / "main.py"), "--tool", key]


class Launcher:
    def __init__(self, message: str = "") -> None:
        self.message = message
        self.selected = GAME
        self.time = 0.0
        self.backdrop = MenuBackdrop()
        self.canvas = pygame.Surface(SIZE)
        self.window_size = SIZE
        #: Looks for a new version; None in a source checkout or switched off.
        self.updater: updates.Updater | None = None
        self.can_update = updates.program() is not None
        self.auto_update = self.can_update and updates.enabled()
        self.buttons = self._layout()

    # -- layout --------------------------------------------------------
    @staticmethod
    def _layout() -> dict[str, pygame.Rect]:
        rects = {GAME: pygame.Rect(390, 205, 500, 74)}
        width, height, gap = 360, 72, 14
        left = (SIZE[0] - 3 * width - 2 * gap) // 2
        for index, key in enumerate(TOOLS):
            rects[key] = pygame.Rect(left + (index % 3) * (width + gap),
                                     345 + (index // 3) * (height + gap),
                                     width, height)
        rects[QUIT] = pygame.Rect(540, 624, 200, 44)
        return rects

    def at(self, pos) -> str | None:
        return next((key for key, rect in self.buttons.items()
                     if rect.collidepoint(pos)), None)

    def move(self, dx: int, dy: int) -> str:
        """Arrow keys: the nearest button in that direction."""
        here = self.buttons[self.selected]
        best = None
        for key, rect in self.buttons.items():
            ox, oy = rect.centerx - here.centerx, rect.centery - here.centery
            ahead = ox * dx + oy * dy
            if key == self.selected or ahead <= 0 or (dx and abs(oy) > 10):
                continue
            cost = ahead + 2 * abs(ox * dy + oy * dx) / 10
            if best is None or cost < best[0]:
                best = (cost, key)
        if best is not None:
            self.selected = best[1]
        return self.selected

    def flip_switch(self) -> None:
        """Automatic updates on or off; on means: look at once."""
        self.auto_update = not self.auto_update
        updates.set_enabled(self.auto_update)
        if self.updater is not None:
            self.updater.stop()
        self.updater = updates.begin() if self.auto_update else None

    def _draw_update(self, surface) -> None:
        if not self.can_update:
            return
        veil = pygame.Surface((1158, 62), pygame.SRCALPHA)
        veil.fill((10, 9, 8, 150))              # the camp fire shines through here
        surface.blit(veil, (61, 627), (0, 0, 470, 62))
        surface.blit(veil, (749, 627), (0, 0, 470, 62))
        mark = "be" if self.auto_update else "ki"
        theme.text(surface, f"Automatikus frissítés: {mark}  (F)", (SWITCH.right, SWITCH.y + 5), 14,
                   theme.PARCHMENT if self.auto_update else theme.PARCHMENT_DIM, align="right")
        line = self.updater.line() if self.updater is not None else ""
        if not line:
            return
        busy = self.updater.state in ("downloading", "trying", "ready")
        theme.text(surface, line, (76, SWITCH.y + 5), 14,
                   theme.GOLD_BRIGHT if busy else theme.PARCHMENT_DIM)
        if self.updater.state == "downloading":
            bar = pygame.Rect(76, SWITCH.y + 1, 330, 3)
            pygame.draw.rect(surface, theme.GOLD_DIM, bar)
            pygame.draw.rect(surface, theme.GOLD_BRIGHT, (*bar.topleft, int(bar.w * self.updater.progress), bar.h))

    # -- drawing -------------------------------------------------------
    def draw(self) -> pygame.Surface:
        surface = self.canvas
        self.backdrop.draw(surface, self.time)
        theme.panel(surface, (60, 40, 1160, 650), fill=(10, 9, 8), alpha=150)
        theme.text(surface, GAME_TITLE, (640, 66), 46, theme.GOLD_BRIGHT,
                   bold=True, align="center")
        theme.text(surface, "Mit szeretnél elindítani?", (640, 142), 20,
                   theme.PARCHMENT, align="center")
        theme.text(surface, "Eszközök", (640, 306), 22, theme.GOLD, bold=True,
                   align="center")
        for key, rect in self.buttons.items():
            hot = key == self.selected
            theme.panel(surface, rect,
                        fill=theme.PANEL_LIGHT if hot else theme.PANEL,
                        border=theme.GOLD_BRIGHT if hot else theme.GOLD_DIM,
                        alpha=235)
            colour = theme.GOLD_BRIGHT if hot else theme.PARCHMENT
            if key == GAME:
                theme.text(surface, "Játék indítása", (rect.centerx, rect.y + 18),
                           30, colour, bold=True, align="center")
            elif key == QUIT:
                theme.text(surface, "Kilépés", (rect.centerx, rect.y + 11), 18,
                           colour, align="center")
            else:
                label, note = TOOLS[key]
                theme.text(surface, label, (rect.x + 16, rect.y + 9), 20, colour)
                theme.text(surface, note, (rect.x + 16, rect.y + 42), 14,
                           theme.PARCHMENT_DIM)
        if self.message:
            theme.text(surface, self.message, (640, 174), 15, (236, 140, 110),
                       align="center")
        self._draw_update(surface)
        theme.text(surface, f"v{__version__}", (1204, 660), 14,
                   theme.PARCHMENT_DIM, align="right")
        theme.text(surface, "Nyilak és Enter vagy egér · Esc: kilépés",
                   (76, 660), 14, theme.PARCHMENT_DIM)
        return surface

    # -- input ---------------------------------------------------------
    def handle(self, event) -> str | None:
        """Selected entry once the player decided, else ``None``."""
        if event.type == pygame.QUIT:
            return QUIT
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            width, height = self.window_size
            spot = (event.pos[0] * SIZE[0] / max(1, width),
                    event.pos[1] * SIZE[1] / max(1, height))
            if self.can_update and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                    and SWITCH.collidepoint(spot):
                self.flip_switch()
                return None
            key = self.at(spot)
            if key is not None:
                self.selected = key
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    return key
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return QUIT
            if event.key == pygame.K_f and self.can_update:
                self.flip_switch()
                return None
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.selected
            step = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
                    pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}.get(event.key)
            if step:
                self.move(*step)
        return None

    def choose(self, max_frames: int | None = None) -> str:
        """Show the window until something is picked."""
        pygame.init()
        pygame.display.set_caption(GAME_TITLE)
        screen = pygame.display.set_mode(SIZE, pygame.RESIZABLE)
        clock = pygame.time.Clock()
        frames = 0
        try:
            while max_frames is None or frames < max_frames:
                self.window_size = screen.get_size()
                for event in pygame.event.get():
                    choice = self.handle(event)
                    if choice is not None:
                        return choice
                self.time += clock.tick(30) / 1000.0
                self.draw()
                if self.window_size == SIZE:
                    screen.blit(self.canvas, (0, 0))
                else:
                    pygame.transform.smoothscale(self.canvas, self.window_size,
                                                 screen)
                pygame.display.flip()
                if self.updater is not None and self.updater.state == "ready":
                    return UPDATE           # drawn once, so the player knows why
                screen = pygame.display.get_surface()
                frames += 1
            return QUIT
        finally:
            pygame.quit()
            theme_reset()


def theme_reset() -> None:
    """Fonts die with ``pygame.quit``; forget them with everything drawn."""
    for name in ("_font_cache", "_title_cache", "_text_cache", "_shade_cache",
                 "_stone_cache", "_width_cache", "_wrap_cache"):
        getattr(theme, name).clear()


def run_tool(key: str) -> str:
    """Run one tool to its end; the text says what went wrong, if anything."""
    log = error_log()
    log.unlink(missing_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        code = subprocess.run(tool_command(key), creationflags=flags,
                              stdin=subprocess.DEVNULL).returncode
    except OSError as exc:
        return f"{TOOLS[key][0]}: nem indítható ({exc})"
    if code == 0:
        return ""
    return f"{TOOLS[key][0]}: hibával leállt. Részletek: {log}"


def run(message: str = "") -> str:
    """The menu loop; returns ``GAME`` or ``QUIT``."""
    launcher = Launcher(message)
    launcher.updater = updates.begin()
    while True:
        choice = launcher.choose()
        if choice == UPDATE:
            if launcher.updater.install():
                return QUIT                 # the new version is on its way
            continue
        if choice in (GAME, QUIT):
            return choice
        launcher.message = run_tool(choice)
