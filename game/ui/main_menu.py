"""Shattered Baldurs' Dungeon start menu.

Screens: main, class choice, three save slots, and rebindable settings.
The main screen stays deliberately sparse: title, four buttons, nothing else.
"""

from __future__ import annotations

import math

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core.dice_and_rules import BASE_AC, ability_mod, dex_ac_bonus
from game.core.keybinds import (ACTION_LABELS, KEY_SECTIONS, SETTINGS_ACTIONS,
                               SPRINT_ACTION, is_modifier, key_name)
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
        # Menu state: scroll/collapse state and keybind feedback.
        self.settings_scroll = 0.0
        self.settings_scroll_max = 0.0
        self.collapsed: set[str] = set()
        self.feedback = ""
        self.feedback_ok = True
        self.feedback_until = 0.0
        self.last_layout_info = {"ok": True, "clipped": [], "overlaps": [],
                                 "count": 0}
        self._bg_surface: pygame.Surface | None = None
        self._glow_surface: pygame.Surface | None = None
        self._embers = [(0.17 * i, 0.31 * i, 0.4 + 0.13 * (i % 5))
                        for i in range(24)]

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

    def _go(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.settings_scroll = 0.0

    def _set_feedback(self, message: str, ok: bool = True) -> None:
        self.feedback = message
        self.feedback_ok = bool(ok)
        self.feedback_until = self.time + 4.5

    def scroll_by(self, delta: float) -> None:
        if self.state == "settings" and self.capture is None:
            self.settings_scroll = max(0.0, min(self.settings_scroll_max,
                                                self.settings_scroll + delta))

    # ------------------------------------------------------------------
    def click(self, pos) -> tuple[str, object] | None:
        for rect, action, payload in self.hits:
            if rect.collidepoint(pos):
                if action == "toggle_section":
                    section = str(payload)
                    if section in self.collapsed:
                        self.collapsed.discard(section)
                    else:
                        self.collapsed.add(section)
                    return None
                return action, payload
        return None

    def key(self, key: int, game=None):
        if self.capture is not None:
            if key == pygame.K_ESCAPE:
                self._set_feedback("Átállítás megszakítva.", False)
                self.capture = None
                return None
            if is_modifier(key) and self.capture != SPRINT_ACTION:
                self._set_feedback("A módosítóbillentyű önmagában nem használható.",
                                   False)
                return None
            if game is not None:
                action = self.capture
                swapped, old_key = game.keybinds.swap_preview(action, key)
                if game.keybinds.assign(action, key):
                    game.persist_settings()
                    label = ACTION_LABELS.get(action, action)
                    message = f"{label} → {key_name(key)}"
                    if swapped:
                        message += (f" · csere: {ACTION_LABELS.get(swapped, swapped)}"
                                   f" → {key_name(old_key)}")
                    self._set_feedback(message, True)
                else:
                    self._set_feedback("Ez a gomb nem rendelhető ehhez a művelethez.",
                                       False)
                # Ignore the key's auto-repeat until it is released, so a held
                # key cannot scroll the settings list after the rebind.
                game._capture_release_key = key
            self.capture = None
            return None
        if key == pygame.K_ESCAPE:
            if self.state != "root":
                self._go("root")
                self.message = ""
                return None
            return ("quit", None)
        if self.state == "settings":
            if key in (pygame.K_DOWN, pygame.K_s):
                self.scroll_by(34.0)
                return None
            if key in (pygame.K_UP, pygame.K_w):
                self.scroll_by(-34.0)
                return None
            if key == pygame.K_PAGEDOWN:
                self.scroll_by(240.0)
                return None
            if key == pygame.K_PAGEUP:
                self.scroll_by(-240.0)
                return None
            if key == pygame.K_HOME:
                self.scroll_by(-9999.0)
                return None
            if key == pygame.K_END:
                self.scroll_by(9999.0)
                return None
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
        self.last_layout_info = T.validate_layout(
            [rect for rect, _action, _payload in self.hits],
            pygame.Rect(0, 0, LOGICAL_W, LOGICAL_H))

    # ------------------------------------------------------------------
    def _build_background(self) -> pygame.Surface:
        bg = pygame.Surface((LOGICAL_W, LOGICAL_H))
        bg.fill((9, 8, 7))
        for index in range(22):
            tone = 9 + index
            pygame.draw.rect(bg, (tone, tone - 1, tone - 2),
                             (0, index * (LOGICAL_H // 22), LOGICAL_W,
                              LOGICAL_H // 22 + 1))
        horizon = 430
        pygame.draw.rect(bg, (16, 14, 12), (0, horizon, LOGICAL_W,
                                            LOGICAL_H - horizon))
        for row in range(9):
            y = horizon + int((LOGICAL_H - horizon) * (row / 8.0) ** 1.6)
            pygame.draw.line(bg, (26, 23, 19), (0, y), (LOGICAL_W, y), 1)
        for column in range(-4, 14):
            x_top = LOGICAL_W // 2 + (column - 4) * 64
            x_bottom = LOGICAL_W // 2 + (column - 4) * 140
            pygame.draw.line(bg, (24, 21, 17), (x_top, horizon),
                             (x_bottom, LOGICAL_H), 1)
        for x in (96, 292, 988, 1184):
            pygame.draw.rect(bg, (30, 26, 21), (x - 34, 110, 68, horizon - 110))
            pygame.draw.rect(bg, (37, 32, 26), (x - 34, 110, 12, horizon - 110))
            pygame.draw.rect(bg, (22, 19, 15), (x + 18, 110, 16, horizon - 110))
            pygame.draw.rect(bg, (44, 38, 29), (x - 46, 96, 92, 22))
            pygame.draw.rect(bg, (34, 29, 23), (x - 46, horizon - 18, 92, 18))
        pygame.draw.arc(bg, (48, 41, 31), (250, 20, 780, 300), math.pi, math.tau, 8)
        pygame.draw.arc(bg, (30, 26, 21), (270, 34, 740, 280), math.pi, math.tau, 4)
        for x, y in ((150, 300), (1130, 300)):
            pygame.draw.rect(bg, (58, 42, 28), (x - 4, y, 8, 70))
            pygame.draw.circle(bg, (244, 172, 82), (x, y), 7)
            pygame.draw.circle(bg, (255, 230, 170), (x, y), 3)
        vignette = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        for index in range(14):
            pygame.draw.rect(vignette, (0, 0, 0, 10 + index * 3),
                             (0, 0, LOGICAL_W, LOGICAL_H), 18 - index)
        bg.blit(vignette, (0, 0))
        return bg

    def _background(self, surface) -> None:
        if self._bg_surface is None:
            self._bg_surface = self._build_background()
        # Subtle parallax drift of the whole dungeon backdrop.
        drift_x = int(math.sin(self.time * 0.22) * 10.0)
        drift_y = int(math.cos(self.time * 0.17) * 4.0)
        surface.fill((9, 8, 7))
        surface.blit(self._bg_surface, (drift_x, drift_y))
        if self._glow_surface is None:
            glow = pygame.Surface((144, 144), pygame.SRCALPHA)
            for ring in range(70, 6, -7):
                alpha = max(6, int(86 * (1.0 - ring / 70.0) ** 1.4))
                pygame.draw.circle(glow, (238, 144, 52, alpha), (72, 72), ring)
            self._glow_surface = glow
        for x, y in ((150, 300), (1130, 300)):
            pulse = 0.5 + 0.5 * math.sin(self.time * 2.2 + x * 0.01)
            self._glow_surface.set_alpha(int(150 + 105 * pulse))
            surface.blit(self._glow_surface,
                         (x - 72 - drift_x, y - 72 - drift_y))
            pygame.draw.circle(surface, (255, 224, 150),
                               (x - drift_x, y - drift_y),
                               max(2, int(4 + 2 * pulse)))
        # Drifting warm embers give the title screen quiet ambient motion.
        for index, (sx, sy, speed) in enumerate(self._embers):
            ex = int((sx * LOGICAL_W + self.time * 9.0 * speed) % LOGICAL_W)
            ey = int((LOGICAL_H * 0.92 - (self.time * 24.0 * speed + sy * 260) % 560))
            if 80 < ey < 520 or index % 3 == 0:
                alpha = int(70 + 70 * (0.5 + 0.5 * math.sin(self.time * 2.0 + index)))
                pygame.draw.circle(surface, (alpha, int(alpha * 0.68), int(alpha * 0.32)),
                                   (ex, ey), 2)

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
        title_glow = 0.5 + 0.5 * math.sin(self.time * 1.8)
        pygame.draw.line(surface, (int(128 + 70 * title_glow), int(100 + 56 * title_glow),
                                   int(54 + 34 * title_glow)),
                         (LOGICAL_W // 2 - 300, 232),
                         (LOGICAL_W // 2 + 300, 232), 2)
        for index, (action, label, y, primary) in enumerate(entries):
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
    def _compact_row(self, surface, label, mouse_pos, value: str,
                     action, value_rect: pygame.Rect, label_rect: pygame.Rect,
                     active: bool = False) -> None:
        """One responsive settings row: label left, value button right."""
        size = 12
        while size > 9 and T.text_width(label, size) > label_rect.width:
            size -= 1
        T.text(surface, label, (label_rect.x, label_rect.y + 4), size,
               T.PARCHMENT)
        hover = value_rect.collidepoint(mouse_pos)
        T.panel(surface, value_rect,
                (62, 50, 30) if active else
                ((48, 40, 29) if hover else (24, 21, 17)),
                T.GOLD_BRIGHT if active or hover else T.GOLD_DIM, 1,
                inner=False)
        T.text(surface, value, (value_rect.centerx, value_rect.y + 4), 11,
               T.GOLD_BRIGHT if active else T.PARCHMENT, align="center")
        if action is not None:
            self._hit(value_rect, action)

    def _draw_settings(self, surface, game, mouse_pos) -> None:
        T.text(surface, "BEÁLLÍTÁSOK", (LOGICAL_W // 2, 18), 30, T.GOLD_BRIGHT,
               bold=True, align="center")
        panel = pygame.Rect(110, 58, 1060, 600)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "Változtatás azonnal érvényes · gombra kattintva nyomd le az újat",
               (panel.centerx, panel.y + 8), 11, T.PARCHMENT_DIM, align="center")

        audio = getattr(game, "audio", None)
        volume = int(round(getattr(audio, "volume", 0.55) * 100))
        muted = bool(getattr(audio, "muted", False))
        sfx_volume = int(round(getattr(audio, "sfx_volume", 0.80) * 100))
        sfx_muted = bool(getattr(audio, "sfx_muted", False))
        camera = game.renderer.camera

        # Fixed top-left: audio and mute with immediate visual readout.
        left_box = pygame.Rect(panel.x + 20, panel.y + 32, 500, 144)
        T.panel(surface, left_box, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "HANG ÉS NÉMÍTÁS", (left_box.x + 12, left_box.y + 7),
               12, T.GOLD, bold=True)
        for row_index, (prefix, vol, is_muted, down, up, toggle) in enumerate((
                ("Zene", volume, muted, "volume_down", "volume_up", "toggle_mute"),
                ("Effektek", sfx_volume, sfx_muted, "sfx_down", "sfx_up",
                 "toggle_sfx_mute"))):
            row_y = left_box.y + 32 + row_index * 34
            T.text(surface, prefix, (left_box.x + 12, row_y + 4), 12, T.PARCHMENT)
            minus = pygame.Rect(left_box.x + 98, row_y, 30, 24)
            self._button(surface, minus, "−", mouse_pos)
            self._hit(minus, down)
            readout = pygame.Rect(minus.right + 5, row_y, 68, 24)
            T.panel(surface, readout, (20, 18, 15), T.GOLD_DIM, 1, inner=False)
            T.text(surface, "Némítva" if is_muted else f"{vol}%",
                   (readout.centerx, readout.y + 4), 11,
                   (214, 126, 108) if is_muted else T.PARCHMENT,
                   align="center")
            plus = pygame.Rect(readout.right + 5, row_y, 30, 24)
            self._button(surface, plus, "+", mouse_pos)
            self._hit(plus, up)
            mute_btn = pygame.Rect(plus.right + 10, row_y, 154, 24)
            self._button(surface, mute_btn,
                         "Vissza a hangra" if is_muted else "Némítás", mouse_pos)
            self._hit(mute_btn, toggle)
            bar_rect = pygame.Rect(left_box.x + 12, row_y + 27,
                                   left_box.width - 24, 3)
            T.hp_bar(surface, bar_rect, vol / 100.0,
                     (168, 70, 62) if is_muted else T.GOLD_DIM,
                     back=(28, 24, 20))
        T.text(surface, "A zene végtelen loop; az effektek külön csatornapoolon.",
               (left_box.x + 12, left_box.bottom - 18), 10,
               (132, 122, 102), shadow=False)

        # Fixed top-right: camera and mouse controls.
        right_box = pygame.Rect(panel.x + 540, panel.y + 32, 500, 144)
        T.panel(surface, right_box, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "KAMERA ÉS EGÉR", (right_box.x + 12, right_box.y + 7),
               12, T.GOLD, bold=True)
        row1 = right_box.y + 32
        T.text(surface, "Kameramód", (right_box.x + 12, row1 + 4), 12, T.PARCHMENT)
        mode_rect = pygame.Rect(right_box.x + 100, row1, 150, 24)
        self._button(surface, mode_rect,
                     "Követő" if getattr(game, "camera_mode", "follow") == "follow"
                     else "Szabad / drag", mouse_pos)
        self._hit(mode_rect, "camera_toggle")
        T.text(surface, "Dőlés", (right_box.x + 270, row1 + 4), 12, T.PARCHMENT)
        p_minus = pygame.Rect(right_box.x + 322, row1, 28, 24)
        self._button(surface, p_minus, "−", mouse_pos)
        self._hit(p_minus, "pitch_down")
        T.text(surface, f"{camera.pitch_deg:.0f}°",
               (right_box.x + 386, row1 + 4), 12, T.GOLD, align="center")
        p_plus = pygame.Rect(right_box.x + 424, row1, 28, 24)
        self._button(surface, p_plus, "+", mouse_pos)
        self._hit(p_plus, "pitch_up")

        row2 = right_box.y + 66
        T.text(surface, "Mozgás egérrel", (right_box.x + 12, row2 + 4), 12, T.PARCHMENT)
        mouse_rect = pygame.Rect(right_box.x + 112, row2, 140, 24)
        options = ("Bal", "Jobb", "Mindkettő")
        self._button(surface, mouse_rect, options[max(0, min(2, game.mouse_move))],
                     mouse_pos)
        self._hit(mouse_rect, "cycle_mouse")
        T.text(surface, "Érzékenység", (right_box.x + 270, row2 + 4), 12, T.PARCHMENT)
        s_minus = pygame.Rect(right_box.x + 352, row2, 28, 24)
        self._button(surface, s_minus, "−", mouse_pos)
        self._hit(s_minus, "sens_down")
        T.text(surface, f"{getattr(game, 'mouse_sensitivity', 1.0):.1f}×",
               (right_box.x + 404, row2 + 4), 11, T.GOLD, align="center")
        s_plus = pygame.Rect(right_box.x + 438, row2, 28, 24)
        self._button(surface, s_plus, "+", mouse_pos)
        self._hit(s_plus, "sens_up")
        T.text(surface, "Jobb/középső húzás: forgatás · Shift + húzás: eltolás",
               (right_box.x + 12, right_box.y + 102), 10,
               (132, 122, 102), shadow=False)
        T.text(surface, "F11 vagy Alt+Enter: teljes képernyő (oldalsáv nélkül).",
               (right_box.x + 12, right_box.y + 118), 10,
               (132, 122, 102), shadow=False)

        # Feedback line above the keybind scroll container.
        fb_y = panel.y + 180
        if self.feedback and self.time <= self.feedback_until:
            T.text(surface, self.feedback[:104], (panel.centerx, fb_y), 11,
                   (150, 212, 140) if self.feedback_ok else (226, 130, 112),
                   align="center")
        elif self.capture is not None:
            T.text(surface, f"Új gomb: {ACTION_LABELS.get(self.capture, self.capture)}",
                   (panel.centerx, fb_y), 11, T.GOLD_BRIGHT, align="center")
        else:
            T.text(surface, "Billentyűkiosztás · kattints a szekcióra a nyitáshoz/záráshoz",
                   (panel.centerx, fb_y), 11, T.PARCHMENT_DIM, align="center")

        viewport = pygame.Rect(panel.x + 20, panel.y + 200,
                               panel.width - 60, 296)
        T.panel(surface, viewport, (20, 18, 15), T.GOLD_DIM, 1, inner=False)
        content_w = viewport.width - 16
        col_w = (content_w - 14) // 2
        total_h = 0
        for section_id, _title, actions in KEY_SECTIONS:
            total_h += 32
            if section_id not in self.collapsed:
                total_h += ((len(actions) + 1) // 2) * 26 + 8
        self.settings_scroll_max = max(0.0, float(total_h - viewport.height + 8))
        self.settings_scroll = max(0.0, min(self.settings_scroll_max,
                                            self.settings_scroll))
        old_clip = surface.get_clip()
        surface.set_clip(viewport)
        y = viewport.y + 4 - int(self.settings_scroll)
        for section_id, title, actions in KEY_SECTIONS:
            header = pygame.Rect(viewport.x + 2, y, content_w, 27)
            collapsed = section_id in self.collapsed
            h_hover = header.collidepoint(mouse_pos)
            if header.bottom >= viewport.y and header.y <= viewport.bottom:
                T.panel(surface, header, (42, 35, 27) if h_hover else (30, 26, 21),
                        T.GOLD_BRIGHT if h_hover else T.GOLD_DIM, 1, inner=False)
                arrow = "+" if collapsed else "−"
                T.text(surface, arrow, (header.x + 8, header.y + 4), 13,
                       T.GOLD_BRIGHT, bold=True, shadow=False)
                T.text(surface, f"{title}  ({len(actions)})",
                       (header.x + 26, header.y + 6), 12, T.GOLD, bold=True,
                       shadow=False)
                if viewport.contains(header):
                    self._hit(header, "toggle_section", section_id)
            y += 32
            if collapsed:
                continue
            for index, action in enumerate(actions):
                col = index % 2
                row = index // 2
                rect = pygame.Rect(viewport.x + 4 + col * (col_w + 14),
                                   y + row * 26, col_w, 23)
                if rect.bottom < viewport.y or rect.y > viewport.bottom:
                    continue
                key_rect = pygame.Rect(rect.right - 148, rect.y, 144, 22)
                label_rect = pygame.Rect(rect.x + 4, rect.y, rect.width - 160, 23)
                active = self.capture == action
                label = ACTION_LABELS.get(action, action)
                current = game.keybinds.key(action)
                value = "Nyomj gombot…" if active else key_name(current)
                self._compact_row(surface, label, mouse_pos, value,
                                  None, key_rect, label_rect, active=active)
                if viewport.contains(key_rect):
                    self._hit(key_rect, "bind", action)
            y += ((len(actions) + 1) // 2) * 26 + 8
        surface.set_clip(old_clip)
        track = pygame.Rect(viewport.right + 6, viewport.y, 12, viewport.height)
        T.draw_scrollbar(surface, track, int(self.settings_scroll),
                         int(total_h + 8), viewport.height)
        if self.settings_scroll_max > 0:
            T.text(surface, "Görgő / nyilak: lista",
                   (viewport.right, viewport.bottom + 6), 10,
                   (126, 116, 98), align="right", shadow=False)

        buttons = (
            ("back", "Vissza", False),
            ("reset_keys", "Alapértelmezés", False),
            ("save_settings", "Mentés", True),
        )
        width, gap = 190, 30
        total = len(buttons) * width + (len(buttons) - 1) * gap
        x = panel.centerx - total // 2
        y = panel.bottom - 52
        for action, label, primary in buttons:
            rect = pygame.Rect(x, y, width, 38)
            self._button(surface, rect, label, mouse_pos, primary=primary)
            self._hit(rect, action)
            x += width + gap
