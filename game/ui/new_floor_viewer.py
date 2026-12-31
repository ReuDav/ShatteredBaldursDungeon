"""NewFloorViewer - interactive floor inspector for Shattered Baldurs' Dungeon.

The viewer runs on top of the real ``Game`` loop, so the hero is controlled
with the normal movement keys and the normal stairs / click-to-walk logic.
It adds:

* free floor switching: ``[`` / ``]`` (previous / next), ``Home`` / ``End``
  (floor 1 / 27), and ``J`` + floor number + ``Enter`` (direct jump);
* endless stamina: every tick the stamina bar is forced to its maximum;
* invulnerability: every tick HP is restored, statuses are cleared and the
  player's ``viewer_invulnerable`` flag swallows every damage source
  (monsters, traps including the grim trap, poison/fire hazards, hunger and
  chasm falls);
* free chasm crossing: the hero walks over chasms without the jump popup.

The minimap controls (zoom / pan / resize / follow-lock) also work here:
the wheel zooms over the minimap, dragging pans it, the corner grip resizes
it, ``M`` toggles follow-lock, ``-`` / ``+`` zoom and ``N`` cycles the size
presets.  The minimap settings are saved in ``settings.json``.

Start it with::

    python main.py --new-floor-viewer --seed 4242 --depth 12

Controls
--------
    W A S D / mouse      move the hero (normal game controls)
    Shift                sprint (stamina never drains)
    E / click            interact, open doors, use stairs
    [ / ]                previous / next floor
    J + number + Enter   jump to a floor (1..26)
    Home / End           first / last floor
    M                    minimap follow-lock (re-centre on the hero)
    - / +                minimap zoom out / in
    N                    minimap size preset
    Esc                  normal in-game menu
"""

from __future__ import annotations

import pygame

from game.config import TILE


class NewFloorViewer:
    """Viewer state and overlay; the real game loop does the simulation."""

    MAX_FLOOR = 27

    def __init__(self, game) -> None:
        self.game = game
        self.active = False
        self.show_help = True
        self.input_active = False
        self.floor_input = ""
        self.message = ""
        self.message_timer = 0.0
        self._font = None
        self._small = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def activate(self, floor: int | None = None) -> None:
        game = self.game
        self.active = True
        game.viewer = self
        game.floor_viewer = True
        self._goto(game.floor if floor is None else floor, "NewFloorViewer")

    def deactivate(self) -> None:
        self.active = False
        self.game.floor_viewer = False
        player = self.game.player
        if player is not None:
            player.viewer_invulnerable = False

    def set_message(self, text: str, seconds: float = 2.5) -> None:
        self.message = text
        self.message_timer = seconds

    # ------------------------------------------------------------------
    # Per-tick guarantees
    # ------------------------------------------------------------------
    def enforce(self) -> None:
        """Force the viewer guarantees after every simulation step."""
        game = self.game
        player = game.player
        level = game.level
        if player is None or level is None:
            return
        game.floor_viewer = True
        game.godmode = True
        game.state = "playing"
        game.paused = False
        game.popup = None
        game._popup_handler = None
        player.viewer_invulnerable = True
        player.godmode = True
        player.alive = True
        player.hp = player.max_hp
        player.stamina = float(player.max_stamina)
        player.stamina_exhausted = False
        player.stamina_delay = 0.0
        player.hunger = 0.0
        player.starving_timer = 0.0
        player.statuses.clear_all()
        level.exit_locked = False
        level.open_exit_wall()
        if game.engine is not None:
            game.engine.player_dead = False
            game.engine.victory = False

    def tick(self, dt: float) -> None:
        if self.message_timer > 0.0:
            self.message_timer = max(0.0, self.message_timer - dt)
        self.enforce()

    # ------------------------------------------------------------------
    # Floor switching
    # ------------------------------------------------------------------
    def _goto(self, floor: int, prefix: str) -> None:
        self.game.load_floor(floor)
        self.set_message(
            f"{prefix}: {self.game.floor}. szint – {self.game.level.zone.name}",
            3.0,
        )

    def change_floor(self, floor: int) -> None:
        self._goto(floor, "Szintugrás")

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def handle_key(self, key: int, char: str = "") -> bool:
        """Return True when the viewer consumed the key."""
        if not self.active:
            return False
        if self.input_active:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                text = self.floor_input.strip()
                self.input_active = False
                self.floor_input = ""
                if text.isdigit():
                    self.change_floor(int(text))
                else:
                    self.set_message("Érvénytelen szint (1..26).")
                return True
            if key == pygame.K_ESCAPE:
                self.input_active = False
                self.floor_input = ""
                self.set_message("Szintugrás megszakítva.")
                return True
            if key == pygame.K_BACKSPACE:
                self.floor_input = self.floor_input[:-1]
                return True
            digit = char if char.isdigit() else (
                chr(key) if pygame.K_0 <= key <= pygame.K_9 else "")
            if digit and len(self.floor_input) < 3:
                self.floor_input += digit
            return True
        if key == pygame.K_LEFTBRACKET:
            self.change_floor(self.game.floor - 1)
            return True
        if key == pygame.K_RIGHTBRACKET:
            self.change_floor(self.game.floor + 1)
            return True
        if key == pygame.K_HOME:
            self.change_floor(1)
            return True
        if key == pygame.K_END:
            self.change_floor(self.MAX_FLOOR)
            return True
        if key == pygame.K_j:
            self.input_active = True
            self.floor_input = ""
            self.set_message("Ugrás szintre: írd be a számot, Enter = ugrás, Esc = mégse.")
            return True
        if key == pygame.K_h:
            self.show_help = not self.show_help
            return True
        return False

    # ------------------------------------------------------------------
    # Overlay
    # ------------------------------------------------------------------
    def _fonts(self):
        if self._font is None:
            self._font = pygame.font.Font(None, 23)
            self._small = pygame.font.Font(None, 18)
        return self._font, self._small

    def draw(self, canvas, game) -> None:
        if not self.active or game.level is None:
            return
        font, small = self._fonts()
        lines = [
            f"NEW FLOOR VIEWER  |  {game.floor}. szint / {self.MAX_FLOOR}  |  {game.level.zone.name}",
            "WASD / egér: mozgás   E: interakció   Shift: sprint (végtelen stamina)",
            "[ / ]: előző / következő szint   J: szintugrás   Home / End: 1 / 27   H: súgó",
            "Sebezhetetlenség: AKTÍV   Végtelen stamina: AKTÍV   Szakadék: szabadon átjárható",
            "Minimap: görgő = zoom, húzás = tolás, sarokfogantyú = átméretezés",
            "Minimap: M = követés/középre   - / + = zoom   1:1 gomb = 100%   N = méret",
        ]
        if self.show_help:
            lines.append("J + szám + Enter: közvetlen szintugrás (1..26)")
        feedback = ""
        if self.input_active:
            feedback = f"Szintugrás: [{self.floor_input or '_'}]  (Enter = ugrás, Esc = mégse)"
        elif self.message and self.message_timer > 0.0:
            feedback = self.message
        if feedback:
            lines.append(feedback)
        width = max(font.size(line)[0] for line in lines[:2]) + 28
        width = max(width, max(small.size(line)[0] for line in lines[2:]) + 28)
        height = 18 + 25 + len(lines[2:]) * 19 + 12
        # Keep the panel below the existing top-left floor/zone panel and the
        # status chips (y 12..72), and above the bottom HUD bar (y 552).
        panel_x, panel_y = 16, 148
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill((10, 12, 16, 215))
        pygame.draw.rect(panel, (226, 186, 92, 230), panel.get_rect(), 2, border_radius=6)
        canvas.blit(panel, (panel_x, panel_y))
        y = panel_y + 10
        canvas.blit(font.render(lines[0], True, (255, 226, 132)), (panel_x + 14, y))
        y += 25
        for index, line in enumerate(lines[1:]):
            is_feedback = bool(feedback) and index == len(lines) - 2
            color = (255, 226, 132) if is_feedback else (228, 218, 198)
            canvas.blit(small.render(line, True, color), (panel_x + 14, y))
            y += 19
