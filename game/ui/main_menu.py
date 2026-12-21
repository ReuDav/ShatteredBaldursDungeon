"""Shattered Baldurs' Dungeon start menu.

Screens: main, class choice, three save slots, and rebindable settings.
The main screen stays deliberately sparse: title, four buttons, nothing else.
"""

from __future__ import annotations

import math

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core.dice_and_rules import BASE_AC, ability_mod, dex_ac_bonus
from game.core.keybinds import (ACTION_LABELS, SETTINGS_ACTIONS, SPRINT_ACTION,
                               is_modifier, key_name)
from game.core.save_txt import SaveMeta, list_slots, take_save_notices
from game.data.classes import CLASS_ORDER, HERO_CLASSES
from game.data.items import ARMORS, SHIELDS, WEAPONS, item_name, upgrade_labels
from game.ui import theme as T
from game.ui.portraits import class_portrait, portrait_or_badge


class MainMenu:
    def __init__(self) -> None:
        self.state = "root"            # root | classes | load | settings
        self.selected = "harcos"
        self.hits: list[tuple[pygame.Rect, str, object]] = []
        self.slots: list[SaveMeta | None] | None = None
        self.capture: str | None = None
        self.message = ""
        self.time = 0.0

    # ------------------------------------------------------------------
    def refresh_saves(self) -> None:
        self.slots = list_slots()
        # A corrupt or hand-edited slot was deleted by the loader: say so on
        # the save list instead of silently dropping the entry.
        notices = take_save_notices()
        if notices:
            self.message = notices[0]

    def update(self, dt: float) -> None:
        self.time += dt

    # ------------------------------------------------------------------
    def click(self, pos) -> tuple[str, object] | None:
        for rect, action, payload in self.hits:
            if rect.collidepoint(pos):
                return action, payload
        return None

    def key(self, key: int, game=None):
        if self.capture is not None:
            if is_modifier(key) and self.capture != SPRINT_ACTION:
                # Keep waiting: a modifier cannot be an action key on its own
                # (sprint is the one action that exists on a modifier).
                return None
            if key != pygame.K_ESCAPE and game is not None:
                game.keybinds.assign(self.capture, key)
            self.capture = None
            return None
        if key == pygame.K_ESCAPE:
            if self.state != "root":
                self.state = "root"
                self.message = ""
                return None
            return ("quit", None)
        if self.state == "classes":
            if pygame.K_1 <= key <= pygame.K_4:
                self.selected = CLASS_ORDER[key - pygame.K_1]
                return None
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return ("start", self.selected)
        return None

    # ------------------------------------------------------------------
    def draw(self, surface, game, mouse_pos) -> None:
        self.hits = []
        self._background(surface)
        if self.state == "root":
            self._draw_root(surface, mouse_pos)
        elif self.state == "classes":
            self._draw_classes(surface, mouse_pos)
        elif self.state == "load":
            self._draw_load(surface, mouse_pos)
        else:
            self._draw_settings(surface, game, mouse_pos)

    # ------------------------------------------------------------------
    def _background(self, surface) -> None:
        surface.fill((9, 8, 7))
        for index in range(22):
            tone = 9 + index
            pygame.draw.rect(surface, (tone, tone - 1, tone - 2),
                             (0, index * (LOGICAL_H // 22), LOGICAL_W,
                              LOGICAL_H // 22 + 1))
        horizon = 430
        pygame.draw.rect(surface, (16, 14, 12), (0, horizon, LOGICAL_W,
                                                 LOGICAL_H - horizon))
        for row in range(9):
            y = horizon + int((LOGICAL_H - horizon) * (row / 8.0) ** 1.6)
            pygame.draw.line(surface, (26, 23, 19), (0, y), (LOGICAL_W, y), 1)
        for column in range(-4, 14):
            x_top = LOGICAL_W // 2 + (column - 4) * 64
            x_bottom = LOGICAL_W // 2 + (column - 4) * 140
            pygame.draw.line(surface, (24, 21, 17), (x_top, horizon),
                             (x_bottom, LOGICAL_H), 1)
        for x in (96, 292, 988, 1184):
            pygame.draw.rect(surface, (30, 26, 21), (x - 34, 110, 68, horizon - 110))
            pygame.draw.rect(surface, (37, 32, 26), (x - 34, 110, 12, horizon - 110))
            pygame.draw.rect(surface, (22, 19, 15), (x + 18, 110, 16, horizon - 110))
            pygame.draw.rect(surface, (44, 38, 29), (x - 46, 96, 92, 22))
            pygame.draw.rect(surface, (34, 29, 23), (x - 46, horizon - 18, 92, 18))
        pygame.draw.arc(surface, (48, 41, 31), (250, 20, 780, 300), math.pi, math.tau, 8)
        pygame.draw.arc(surface, (30, 26, 21), (270, 34, 740, 280), math.pi, math.tau, 4)
        for x, y in ((150, 300), (1130, 300)):
            for radius in range(96, 8, -12):
                alpha = max(6, 42 - radius // 3)
                glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
                pygame.draw.circle(glow, (224, 132, 46, alpha), (radius, radius), radius)
                surface.blit(glow, (x - radius, y - radius))
            pygame.draw.rect(surface, (58, 42, 28), (x - 4, y, 8, 70))
            pygame.draw.circle(surface, (244, 172, 82), (x, y), 7)
            pygame.draw.circle(surface, (255, 230, 170), (x, y), 3)
        vignette = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        for index in range(14):
            pygame.draw.rect(vignette, (0, 0, 0, 10 + index * 3),
                             (0, 0, LOGICAL_W, LOGICAL_H), 18 - index)
        surface.blit(vignette, (0, 0))

    # ------------------------------------------------------------------
    def _button(self, surface, rect, label, mouse_pos, primary=False,
                enabled=True) -> None:
        hover = rect.collidepoint(mouse_pos) and enabled
        fill = (54, 43, 30) if hover else (32, 27, 22)
        if primary:
            fill = (78, 58, 30) if hover else (52, 40, 24)
        T.panel(surface, rect, fill, T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        color = T.GOLD_BRIGHT if enabled else (100, 92, 78)
        T.text(surface, label, (rect.centerx, rect.y + rect.height // 2 - 10),
               18 if primary else 16, color, bold=True, align="center")

    def _hit(self, rect, action, payload=None) -> None:
        self.hits.append((rect, action, payload))

    # ------------------------------------------------------------------
    def _draw_root(self, surface, mouse_pos) -> None:
        T.text(surface, "SHATTERED BALDURS'", (LOGICAL_W // 2, 66), 50,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "DUNGEON", (LOGICAL_W // 2, 122), 66, T.GOLD, bold=True,
               align="center")
        T.text(surface, "A MÉLYSÉG SZEMÉNEK ÁTKA", (LOGICAL_W // 2, 198), 17,
               T.PARCHMENT_DIM, align="center")
        pygame.draw.line(surface, T.GOLD_DIM, (LOGICAL_W // 2 - 300, 232),
                         (LOGICAL_W // 2 + 300, 232), 2)
        pygame.draw.circle(surface, T.GOLD, (LOGICAL_W // 2, 232), 4)

        entries = (
            ("new", "Új játék", 292, True),
            ("load", "Mentés betöltése", 362, False),
            ("settings", "Beállítások / Billentyűkiosztás", 432, False),
            ("quit", "Kilépés", 502, False),
        )
        for action, label, y, primary in entries:
            rect = pygame.Rect(LOGICAL_W // 2 - 210, y, 420, 54)
            self._button(surface, rect, label, mouse_pos, primary=primary)
            self._hit(rect, action)
        T.text(surface, "v1.0", (LOGICAL_W - 20, LOGICAL_H - 28), 11,
               (92, 84, 68), align="right", shadow=False)

    # ------------------------------------------------------------------
    def _draw_classes(self, surface, mouse_pos) -> None:
        T.text(surface, "VÁLASSZ KASZTOT", (LOGICAL_W // 2, 26), 32, T.GOLD_BRIGHT,
               bold=True, align="center")

        card_w, card_h, gap = 282, 492, 18
        total = len(CLASS_ORDER) * card_w + (len(CLASS_ORDER) - 1) * gap
        x0 = (LOGICAL_W - total) // 2
        for index, key in enumerate(CLASS_ORDER):
            cls = HERO_CLASSES[key]
            rect = pygame.Rect(x0 + index * (card_w + gap), 84, card_w, card_h)
            selected = key == self.selected
            hover = rect.collidepoint(mouse_pos)
            border = T.GOLD_BRIGHT if selected else (T.GOLD_DIM if hover else (70, 60, 46))
            T.panel(surface, rect, (30, 25, 20) if not hover else (38, 32, 25),
                    border, 3 if selected else 2)

            portrait = pygame.Rect(rect.x + 16, rect.y + 14, rect.width - 32, 182)
            self._draw_portrait(surface, portrait, cls)

            T.text(surface, cls.name, (rect.centerx, rect.y + 204), 23, T.GOLD_BRIGHT,
                   bold=True, align="center")
            T.text(surface, cls.title, (rect.centerx, rect.y + 232), 12,
                   T.PARCHMENT_DIM, align="center")

            stat_y = rect.y + 258
            for stat_index, stat in enumerate(("STR", "DEX", "CON", "INT", "WIS", "CHA")):
                col, row = stat_index % 3, stat_index // 3
                value = cls.stats[stat]
                T.text(surface, f"{stat} {value}", (rect.x + 26 + col * 84,
                                                   stat_y + row * 21),
                       12, T.PARCHMENT)
                T.text(surface, f"{ability_mod(value):+d}",
                       (rect.x + 22 + col * 84, stat_y + row * 21), 11,
                       (122, 140, 116), align="right")

            armor = ARMORS[cls.armor]
            shield = SHIELDS.get(cls.shield) if cls.shield else None
            helm = ARMORS.get(cls.helm) if cls.helm else None
            ac = (BASE_AC + armor.ac_mod + (helm.ac_mod if helm else 0)
                  + (shield.ac_mod if shield else 0)
                  - dex_ac_bonus(cls.stats["DEX"]))
            T.text(surface, f"HP {cls.max_hp}   ·   THAC0 {cls.thac0}   ·   AC {ac}",
                   (rect.centerx, stat_y + 50), 13, T.GOLD, bold=True, align="center")
            T.text(surface, f"{WEAPONS[cls.weapon].name} · {armor.name}",
                   (rect.centerx, stat_y + 72), 11, T.PARCHMENT_DIM, align="center")

            font = T.get_font(11)
            lines = T.wrap_text(cls.description, font, rect.width - 40)
            y = stat_y + 94
            for line in lines[:5]:
                T.text(surface, line, (rect.x + 20, y), 11, T.PARCHMENT, shadow=False)
                y += 14

            if selected:
                tag = pygame.Rect(rect.centerx - 52, rect.bottom - 26, 104, 18)
                pygame.draw.rect(surface, (60, 47, 28), tag)
                T.text(surface, "KIVÁLASZTVA", (tag.centerx, tag.y + 2), 10,
                       T.GOLD_BRIGHT, bold=True, align="center")
            self._hit(rect, "class", key)

        start = pygame.Rect(LOGICAL_W // 2 - 150, 612, 300, 50)
        self._button(surface, start, "Indulás", mouse_pos, primary=True)
        self._hit(start, "start", self.selected)
        back = pygame.Rect(48, 618, 160, 42)
        self._button(surface, back, "Vissza", mouse_pos)
        self._hit(back, "back")
        T.text(surface, "1–4: kaszt · Enter: indulás · Esc: vissza",
               (LOGICAL_W - 48, 630), 12, T.PARCHMENT_DIM, align="right")

    def _draw_portrait(self, surface, rect, cls) -> None:
        T.panel(surface, rect, (18, 16, 14), T.GOLD_DIM, 1, inner=False)
        image = class_portrait(cls.key, rect.size, mode="contain")
        if image is not None:
            surface.blit(image, rect.topleft)
            shade = pygame.Surface(rect.size, pygame.SRCALPHA)
            shade.fill((0, 0, 0, 0))
            for index in range(40):
                pygame.draw.line(shade, (0, 0, 0, int(2 + index * 1.2)),
                                 (0, rect.height - index), (rect.width, rect.height - index))
            surface.blit(shade, rect.topleft)
        else:
            self._procedural_portrait(surface, rect, cls)
        pygame.draw.rect(surface, T.GOLD_DIM, rect, 1)

    def _procedural_portrait(self, surface, rect, cls) -> None:
        cx, cy = rect.centerx, rect.centery + 12
        pygame.draw.rect(surface, cls.portrait, rect.inflate(-4, -4))
        for radius in range(84, 10, -16):
            glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            alpha = max(4, 22 - radius // 6)
            pygame.draw.circle(glow, (*cls.color, alpha), (radius, radius), radius)
            surface.blit(glow, (cx - radius, cy - radius - 6))
        pygame.draw.ellipse(surface, cls.accent, (cx - 64, cy + 18, 128, 88))
        pygame.draw.ellipse(surface, tuple(max(0, c - 24) for c in cls.accent),
                            (cx - 48, cy + 30, 96, 70))
        if cls.key == "harcos":
            pygame.draw.arc(surface, (176, 178, 184), (cx - 30, cy - 58, 60, 62),
                            math.pi, math.tau, 9)
            pygame.draw.rect(surface, (150, 152, 158), (cx - 32, cy - 32, 64, 12))
            pygame.draw.rect(surface, (116, 118, 124), (cx - 5, cy - 34, 10, 34))
        elif cls.key == "koborlo":
            pygame.draw.ellipse(surface, (46, 62, 40), (cx - 40, cy - 62, 80, 92))
            pygame.draw.ellipse(surface, (32, 44, 30), (cx - 28, cy - 48, 56, 60))
        elif cls.key == "varazslo":
            pygame.draw.polygon(surface, (58, 46, 84),
                                [(cx, cy - 94), (cx - 48, cy - 26), (cx + 48, cy - 26)])
            pygame.draw.ellipse(surface, (36, 30, 50), (cx - 40, cy - 34, 80, 90))
        else:
            pygame.draw.ellipse(surface, (40, 36, 30), (cx - 40, cy - 56, 80, 90))
            pygame.draw.rect(surface, (26, 24, 21), (cx - 30, cy - 20, 60, 16))
        pygame.draw.circle(surface, (196, 164, 126), (cx, cy - 12), 24)
        pygame.draw.circle(surface, (110, 88, 62), (cx, cy - 12), 24, 1)
        pygame.draw.line(surface, (40, 32, 24), (cx - 11, cy - 16), (cx - 4, cy - 16), 2)
        pygame.draw.line(surface, (40, 32, 24), (cx + 4, cy - 16), (cx + 11, cy - 16), 2)
        pygame.draw.line(surface, (104, 74, 56), (cx - 7, cy + 4), (cx + 7, cy + 4), 2)

    # ------------------------------------------------------------------
    def _draw_load(self, surface, mouse_pos) -> None:
        if self.slots is None:
            self.refresh_saves()
        T.text(surface, "MENTÉS BETÖLTÉSE", (LOGICAL_W // 2, 54), 30, T.GOLD_BRIGHT,
               bold=True, align="center")
        slots = self.slots or [None, None, None]
        y = 140
        for index, meta in enumerate(slots[:3]):
            rect = pygame.Rect(300, y, 680, 100)
            filled = meta is not None and meta.valid
            hover = filled and rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (42, 35, 26) if hover else (26, 23, 19),
                    T.GOLD_BRIGHT if hover else (T.GOLD_DIM if filled else (62, 56, 46)), 2)
            T.text(surface, f"{index + 1}. slot", (rect.x + 18, rect.y + 10), 15,
                   T.GOLD, bold=True)
            if meta is None:
                T.text(surface, "Üres", (rect.x + 18, rect.y + 38), 20,
                       (124, 116, 100))
                T.text(surface, "Nincs mentés ebben a slotban.", (rect.x + 120, rect.y + 44),
                       12, T.PARCHMENT_DIM)
            elif not meta.valid:
                T.text(surface, "Sérült mentés", (rect.x + 18, rect.y + 38), 18,
                       (216, 126, 108), bold=True)
                T.text(surface, meta.error[:90], (rect.x + 18, rect.y + 66), 11,
                       (180, 140, 122))
            else:
                T.text(surface, f"{meta.class_name} · {meta.level}. szint", (rect.x + 18, rect.y + 36),
                       20, T.PARCHMENT, bold=True)
                T.text(surface, f"HP {meta.hp}/{meta.max_hp}  ·  {meta.floor}. szint — "
                                f"{meta.zone_name}", (rect.x + 18, rect.y + 64), 12,
                       T.PARCHMENT_DIM)
                hunger_minutes = int(max(0.0, meta.hunger) // 60)
                hunger_secs = int(max(0.0, meta.hunger) % 60)
                hunger_state = ("Jóllakott" if meta.hunger < 300 else
                                "Éhes" if meta.hunger < 600 else "ÉHEZŐ")
                T.text(surface, f"Éhség: {hunger_state} {hunger_minutes}:{hunger_secs:02d}",
                       (rect.x + 330, rect.y + 64), 11,
                       (148, 196, 112) if meta.hunger < 300 else
                       ((226, 190, 96) if meta.hunger < 600 else (224, 84, 64)))
                items = [f"{item_name(key)} x{qty}"
                         for key, qty in sorted(meta.items.items()) if qty][:4]
                upgrades = upgrade_labels(meta.upgrades)
                summary = " · ".join(items)
                if upgrades:
                    summary += ("   |   " if summary else "") + " · ".join(upgrades)
                if summary:
                    T.text(surface, summary[:96], (rect.x + 18, rect.y + 82), 10,
                           (168, 156, 128), shadow=False)
                T.text(surface, meta.saved_at.replace("T", " "),
                       (rect.right - 112, rect.y + 66), 11, (128, 118, 98), align="right")
                portrait = pygame.Rect(rect.right - 94, rect.y + 9, 80, 82)
                T.panel(surface, portrait, (16, 14, 12), T.GOLD_DIM, 1, inner=False)
                surface.blit(portrait_or_badge(meta.hero_class, portrait.size,
                                               mode="contain"), portrait.topleft)
                pygame.draw.rect(surface, T.GOLD_DIM, portrait, 1)
                self._hit(rect, "load_path", str(meta.path))
            y += 118
        if self.message:
            T.text(surface, self.message[:110], (LOGICAL_W // 2, 500), 12,
                   (218, 126, 108), align="center")

        back = pygame.Rect(LOGICAL_W // 2 - 90, 628, 180, 44)
        self._button(surface, back, "Vissza", mouse_pos)
        self._hit(back, "back")

    # ------------------------------------------------------------------
    def _draw_settings(self, surface, game, mouse_pos) -> None:
        # Camera controls persist through the same action handler as the game
        # menu (camera_toggle / pitch_down / pitch_up).
        T.text(surface, "BEÁLLÍTÁSOK", (LOGICAL_W // 2, 34), 30, T.GOLD_BRIGHT,
               bold=True, align="center")
        panel = pygame.Rect(120, 74, 1040, 540)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "Kattints a billentyűre, majd nyomd le az új gombot.",
               (panel.centerx, panel.y + 10), 12, T.PARCHMENT_DIM, align="center")

        actions = SETTINGS_ACTIONS
        half = (len(actions) + 1) // 2
        for index, action in enumerate(actions):
            col = 0 if index < half else 1
            row = index if col == 0 else index - half
            x = panel.x + 28 + col * 508
            y = panel.y + 34 + row * 22
            rect = pygame.Rect(x, y, 476, 20)
            T.text(surface, ACTION_LABELS.get(action, action), (rect.x + 6, rect.y + 2),
                   11, T.PARCHMENT)
            key_rect = pygame.Rect(rect.right - 120, rect.y, 118, 19)
            active = self.capture == action
            hover = key_rect.collidepoint(mouse_pos)
            T.panel(surface, key_rect, (62, 50, 30) if active else
                    ((45, 38, 28) if hover else (22, 19, 16)),
                    T.GOLD_BRIGHT if active or hover else T.GOLD_DIM, 1, inner=False)
            label = "Nyomj gombot…" if active else key_name(game.keybinds.key(action))
            T.text(surface, label, (key_rect.centerx, key_rect.y + 2), 10,
                   T.GOLD_BRIGHT if active else T.PARCHMENT, align="center")
            self._hit(key_rect, "bind", action)

        mouse_y = panel.y + 318
        mouse_rect = pygame.Rect(panel.x + 28, mouse_y, 320, 28)
        options = ("Bal", "Jobb", "Mindkettő")
        T.text(surface, "Mozgás egérrel:", (mouse_rect.x, mouse_rect.y + 4), 12,
               T.PARCHMENT)
        value_rect = pygame.Rect(mouse_rect.x + 168, mouse_rect.y, 128, 26)
        hover = value_rect.collidepoint(mouse_pos)
        T.panel(surface, value_rect, (45, 38, 28) if hover else (22, 19, 16),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1, inner=False)
        T.text(surface, options[max(0, min(2, game.mouse_move))],
               (value_rect.centerx, value_rect.y + 4), 12, T.PARCHMENT, align="center")
        self._hit(value_rect, "cycle_mouse")
        T.text(surface, "Jobb vagy középső egérgomb húzása: kameraforgatás · "
                        "Shift + húzás: kamera eltolása",
               (panel.x + 28, mouse_y + 38), 10, T.PARCHMENT_DIM, shadow=False)

        # Camera mode and tilt are shared with the in-game menu.
        camera = game.renderer.camera
        cam_y = mouse_y + 62
        T.text(surface, "Kameramód:", (panel.x + 28, cam_y + 4), 12, T.PARCHMENT)
        mode_rect = pygame.Rect(panel.x + 148, cam_y, 150, 26)
        hover = mode_rect.collidepoint(mouse_pos)
        T.panel(surface, mode_rect, (45, 38, 28) if hover else (22, 19, 16),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1, inner=False)
        T.text(surface, "Követő" if getattr(game, "camera_mode", "follow") == "follow"
               else "Szabad / drag", (mode_rect.centerx, mode_rect.y + 4), 12,
               T.PARCHMENT, align="center")
        self._hit(mode_rect, "camera_toggle")
        T.text(surface, "Dőlésszög:", (panel.x + 330, cam_y + 4), 12, T.PARCHMENT)
        for action, label, x in (("pitch_down", "−", 440), ("pitch_up", "+", 566)):
            rect = pygame.Rect(panel.x + x, cam_y, 32, 26)
            self._button(surface, rect, label, mouse_pos)
            self._hit(rect, action)
        T.text(surface, f"{camera.pitch_deg:.0f}°", (panel.x + 513, cam_y + 4), 12,
               T.GOLD, align="center")

        # Main-menu music and SFX: volume controls and separate mute switches.
        audio = getattr(game, "audio", None)
        volume = int(round(getattr(audio, "volume", 0.55) * 100))
        muted = bool(getattr(audio, "muted", False))
        music_y = mouse_y + 90
        T.text(surface, "Főmenü zene:", (panel.x + 28, music_y + 4), 12, T.PARCHMENT)
        quiet = pygame.Rect(panel.x + 138, music_y, 34, 26)
        self._button(surface, quiet, "−", mouse_pos)
        self._hit(quiet, "volume_down")
        readout = pygame.Rect(quiet.right + 6, music_y, 74, 26)
        T.panel(surface, readout, (22, 19, 16), T.GOLD_DIM, 1, inner=False)
        T.text(surface, "Némítva" if muted else f"{volume}%",
               (readout.centerx, readout.y + 4), 12,
               (200, 120, 100) if muted else T.PARCHMENT, align="center")
        loud = pygame.Rect(readout.right + 6, music_y, 34, 26)
        self._button(surface, loud, "+", mouse_pos)
        self._hit(loud, "volume_up")
        mute = pygame.Rect(loud.right + 10, music_y, 116, 26)
        self._button(surface, mute, "Vissza a hangra" if muted else "Némítás",
                     mouse_pos)
        self._hit(mute, "toggle_mute")

        sfx_volume = int(round(getattr(audio, "sfx_volume", 0.80) * 100))
        sfx_muted = bool(getattr(audio, "sfx_muted", False))
        sfx_x = panel.x + 566
        T.text(surface, "Effektek:", (sfx_x, music_y + 4), 12, T.PARCHMENT)
        s_quiet = pygame.Rect(sfx_x + 72, music_y, 34, 26)
        self._button(surface, s_quiet, "−", mouse_pos)
        self._hit(s_quiet, "sfx_down")
        s_readout = pygame.Rect(s_quiet.right + 6, music_y, 74, 26)
        T.panel(surface, s_readout, (22, 19, 16), T.GOLD_DIM, 1, inner=False)
        T.text(surface, "Némítva" if sfx_muted else f"{sfx_volume}%",
               (s_readout.centerx, s_readout.y + 4), 12,
               (200, 120, 100) if sfx_muted else T.PARCHMENT, align="center")
        s_loud = pygame.Rect(s_readout.right + 6, music_y, 34, 26)
        self._button(surface, s_loud, "+", mouse_pos)
        self._hit(s_loud, "sfx_up")
        s_mute = pygame.Rect(s_loud.right + 10, music_y, 120, 26)
        self._button(surface, s_mute,
                     "Vissza a hangra" if sfx_muted else "Némítás", mouse_pos)
        self._hit(s_mute, "toggle_sfx_mute")
        T.text(surface, "A zene végtelen looppal szól; az effektek külön hangon, "
                        "csatornapoolozva szólnak.",
               (panel.x + 28, music_y + 32), 10, (128, 118, 98), shadow=False)

        buttons = (
            ("back", "Vissza", False),
            ("reset_keys", "Alapértelmezés", False),
            ("save_settings", "Mentés", True),
        )
        width, gap = 190, 30
        total = len(buttons) * width + (len(buttons) - 1) * gap
        x = panel.centerx - total // 2
        y = panel.bottom - 58
        for action, label, primary in buttons:
            rect = pygame.Rect(x, y, width, 42)
            self._button(surface, rect, label, mouse_pos, primary=primary)
            self._hit(rect, action)
            x += width + gap
