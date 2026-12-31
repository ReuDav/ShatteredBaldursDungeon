"""Baldur's Gate style fullscreen item examiner overlay.

Opened by clicking an item in the backpack (Shift+click, middle click) or in
the shop (right click).  Layout: stone-and-parchment frame, the item name on
top, the drawn illustration on a crumpled parchment sheet on the left and the
multi-sentence description, stats (THAC0 / damage / AC / STR) and class
restrictions on the right.
"""

from __future__ import annotations

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core.dice_and_rules import ability_mod
from game.data.item_lore import (class_restriction_text, item_description,
                                 unknown_potion_description)
from game.data.items import (ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS,
                             curse_level, strength_needed, weapon_damage_text,
                             armor_value_known, gear_fully_identified, visible_enchantment, is_helm,
                             is_potion, is_scroll, item_display_color,
                             item_display_name, split_upgrade, thrown_durability)
from game.core import jewels
from game.data.jewelry import is_jewel
from game.data.strength import weak_grip_text
from game.data.plants import is_seed
from game.data.wands import is_wand, recharge_time, wand_lines
from game.ui import theme as T
from game.ui.item_illustrations import fallback_illustration, load_illustration


def examine_kind(key: str) -> str:
    """Examiner/tooltip kind for any item key."""
    base = split_upgrade(key or "")[0]
    if base in WEAPONS:
        return "weapon"
    if base in ARMORS:
        return "helm" if is_helm(base) else "armor"
    if base in SHIELDS:
        return "shield"
    if base in KEYS:
        return "key"
    return "consumable"


def examine_details(game, kind: str | None, key: str) -> dict:
    """Title, description, stats, restriction and notes for one item."""
    player = getattr(game, "player", None)
    base = split_upgrade(key)[0]
    if kind is None:
        kind = examine_kind(key)
    title = item_display_name(key, player)
    restriction = class_restriction_text(key)
    notes: list[str] = []
    stats: list[str] = []
    enchant = visible_enchantment(key, player)

    if kind == "weapon" and base in WEAPONS:
        entry = WEAPONS[base]
        full = gear_fully_identified(key, player) if player is not None else False
        upgrade = (player.weapon_upgrade(key) if full and player is not None else 0)
        curse = curse_level(key) if full else 0
        hit = int(entry.hit_bonus) + upgrade - curse
        if player is not None:
            thac0 = max(1, player.thac0 - player.proficiency_thac0_bonus(key) - hit)
            if not full:
                thac0 = player.thac0
            strength = player.strength
        else:
            thac0 = 20 - hit
            strength = 10
        stats.append(f"THAC0: {thac0} (alacsonyabb a jobb)")
        stats.append(f"{weapon_damage_text(entry, upgrade, curse)}")
        stats.append(f"Támadás bónusz: {hit:+d} · hatótáv: {entry.reach:.1f} csempe")
        stats.append(f"Támadási sebesség: {1.0 / entry.cooldown:.1f} ütés/mp".replace(".", ","))
        req = strength_needed(key if full else base)
        if req:
            gap = max(0, req - int(strength))
            extra = f" - hiányzik {gap}: {weak_grip_text(gap)}" if gap else ""
            stats.append(f"Erőszint-követelmény (STR): {req}{extra}")
        else:
            stats.append("Erőszint-követelmény (STR): nincs")
        if entry.ranged:
            stats.append("Típus: távolsági / dobó fegyver")
        dur_left, dur_max = thrown_durability(key, player)
        if dur_max:
            suffix = " (hamarosan eltörik!)" if dur_left <= 1 else ""
            stats.append(f"Tartósság: {dur_left}/{dur_max} találat{suffix}")
        if not full:
            notes.append("A fejlesztési szint és az átok mértéke rejtve van az azonosításig.")
    elif kind in ("armor", "shield", "helm"):
        table = SHIELDS if kind == "shield" else ARMORS
        entry = table.get(base)
        if entry is not None:
            full = gear_fully_identified(key, player) if player is not None else False
            worn = armor_value_known(key, player)
            if worn:
                if kind == "armor":
                    ac, req = player.armor_ac_mod(key), player.armor_str_req(key)
                elif kind == "helm":
                    ac, req = player.helm_ac_mod(key), player.helm_str_req(key)
                else:
                    ac, req = player.shield_ac_mod(key), player.shield_str_req(key)
            else:
                ac, req = int(entry.ac_mod), int(entry.str_req)
            if worn:
                stats.append(f"AC: {ac:+d} (alacsonyabb a jobb) · védelem: {abs(ac)} pont")
            else:
                stats.append(f"AC: {ac:+d} körül, a valódi érték felvéve derül ki")
            if req:
                stats.append(f"Erőszint-követelmény (STR): {req}")
            else:
                stats.append("Erőszint-követelmény (STR): nincs")
            stats.append({"armor": "Típus: testpáncél",
                          "helm": "Típus: fejsisak",
                          "shield": "Típus: pajzs"}[kind])
            if not full:
                notes.append("A fejlesztési szint és az átok mértéke rejtve van az azonosításig.")
    else:
        entry = CONSUMABLES.get(base) or KEYS.get(base)
        count = player.item_count(key) if player is not None else 0
        stats.append(f"Készlet: {count}")
        if is_jewel(key):
            stats.append(f"Hatás: {jewels.effect_text(key, player)}")
            if player is not None and not gear_fully_identified(key, player):
                notes.append("Felvéve kiderül, hogy átkozott-e; a pontos hatás séta közben vagy "
                             "azonosítástól. Az átkozott gyűrű nem ereszti az ujjadat.")
        if is_wand(key):
            stats += wand_lines(key)
            left = (player.wand_charge.get(key, 0.0) if player is not None else 0.0)
            stats.append(f"Újratöltés: {recharge_time(key):.2f} mp".replace(".", ","))
            stats.append(f"Állapot: még {left:.1f} mp" if left > 0.0 else "Állapot: töltve")
            notes.append("Gyorshelyről a kurzor felé süthető el, a hátizsákból "
                         "előbb célozni kell. Fejlesztési tekercs erősíti, és "
                         "0,75 mp-cel rövidíti a töltést.")
        if is_seed(key):
            notes.append("Dobd el, vagy ültesd magad alá: a növény azonnal kinő. "
                         "Arra hat, aki legközelebb rálép, legyen az barát vagy "
                         "ellenség, és egy használat után elfogy.")
        if base == "dew_vial" and player is not None:
            from game.core.dew import (DEW_VIAL_MAX, clamp_dew,
                                       dew_vial_heal_amount, dew_vial_stage)
            charge = clamp_dew(getattr(player, "dew_charge", 0))
            stats.append(f"Töltet: {charge}/{DEW_VIAL_MAX} "
                         f"({dew_vial_stage(charge)})")
            stats.append(f"Gyógyítás iváskor: "
                         f"+{dew_vial_heal_amount(player.max_hp, charge)} HP "
                         f"(max HP × töltet / 20)")
            notes.append("Minden letaposott magas fű 10% eséllyel ad egy "
                         "Harmatcseppet (max 20/20). 20/20-nál az Ankh "
                         "megáldható a hátizsákból.")
        if base == "ankh" and player is not None \
                and getattr(player, "ankh_blessed", False):
            stats.append(f"Megáldva: {player.blessed_ankhs}/"
                         f"{player.item_count('ankh')} (fehér fénnyel villog)")
            notes.append("Megáldott Ankh: halálkor az egész szint érintetlen "
                         "marad, 70-100% max HP-val éledsz fel, 5 mp "
                         "halhatatlansággal; az Ankh eltűnik.")
        if entry is not None:
            stats.append(f"Típus: {getattr(entry, 'kind', 'tárgy')}")
        if is_potion(key) or is_scroll(key):
            known = player.knows_item(key) if player is not None else False
            if not known:
                notes.append("Azonosítatlan: a hatása az első használatig rejtve marad.")

    if is_potion(key) and player is not None and not player.knows_item(key):
        description = unknown_potion_description(key, player)
    elif is_scroll(key) and player is not None and not player.knows_item(key):
        description = ("Ismeretlen tekercs. A pergamenre írt rúna még nem olvasható, "
                       "és a tekercs hatása az első felolvasásig rejtve marad.")
    else:
        description = item_description(key)
    if enchant is not None:
        notes.append(f"Bűvölet: {enchant.name} — {enchant.description}")
    return {
        "title": title,
        "kind": kind,
        "description": description,
        "stats": stats,
        "restriction": f"Kaszt-megkötés: {restriction}",
        "notes": notes,
        "has_illustration": True,
    }


class ItemExaminer:
    """Fullscreen stone/parchment item sheet with drawn illustration."""

    PANEL = pygame.Rect(70, 36, 1140, 648)
    CLOSE_RECT = pygame.Rect(70 + 1140 - 64, 36 + 18, 46, 46)

    def __init__(self) -> None:
        self._kind: str | None = None
        self._key: str | None = None
        self._dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        self._dim.fill((0, 0, 0, 185))
        self._frame_cache: pygame.Surface | None = None
        self._parchment_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._illustration_cache: dict[tuple[str, int, int], pygame.Surface] = {}
        self.last_details: dict | None = None

    @property
    def is_open(self) -> bool:
        return self._kind is not None and self._key is not None

    @property
    def key(self) -> str | None:
        return self._key

    @property
    def kind(self) -> str | None:
        return self._kind

    def open(self, kind: str | None, key: str) -> None:
        base = split_upgrade(key)[0]
        if base not in WEAPONS and base not in ARMORS and base not in SHIELDS \
                and base not in CONSUMABLES and base not in KEYS:
            return
        self._kind = kind or examine_kind(key)
        self._key = key
        self.last_details = None

    def close(self) -> None:
        self._kind = None
        self._key = None

    def hit_close(self, pos) -> bool:
        return self.is_open and self.CLOSE_RECT.collidepoint(pos)

    # ------------------------------------------------------------------
    def _parchment(self, size: tuple[int, int], tone: int = 0) -> pygame.Surface:
        """Slightly crumpled parchment sheet, cached per size."""
        key = (int(size[0]), int(size[1]), tone)
        cached = self._parchment_cache.get(key)
        if cached is not None:
            return cached
        w, h = max(8, int(size[0])), max(8, int(size[1]))
        surface = pygame.Surface((w, h))
        base = (226, 205, 160) if tone == 0 else (236, 216, 172)
        surface.fill(base)
        # Crease lines: deterministic diagonals and soft shadow bands.
        step = max(18, w // 9)
        for index in range(1, 9):
            x = (index * step * 7) % max(1, w)
            shade = (204, 181, 134) if index % 2 else (240, 222, 180)
            pts = [(x, 0), (x - step // 2, h // 3),
                   (x + step // 3, (2 * h) // 3), (x - step // 4, h)]
            pygame.draw.lines(surface, shade, False, pts, 2)
        for index in range(1, 6):
            y = (index * h * 5) // 31
            pygame.draw.line(surface, (210, 188, 142), (0, y),
                             (w, y + (index % 2) * 6), 1)
        # Darkened, worn edges.
        for inset, color in ((0, (120, 92, 58)), (3, (168, 140, 96)),
                             (6, (204, 178, 130))):
            pygame.draw.rect(surface, color, (inset, inset, w - inset * 2,
                                              h - inset * 2), 1)
        for cx, cy, radius in ((w // 5, h // 4, w // 9),
                               ((w * 3) // 4, (h * 2) // 3, w // 8)):
            blot = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(blot, (150, 114, 66, 20), (radius, radius), radius)
            surface.blit(blot, (cx - radius, cy - radius))
        self._parchment_cache[key] = surface
        return surface

    def _frame(self) -> pygame.Surface:
        """Stone outer frame with the big parchment field inside."""
        if self._frame_cache is not None:
            return self._frame_cache
        w, h = self.PANEL.size
        surface = pygame.Surface((w, h))
        # Carved stone blocks around the edge.
        surface.fill((66, 62, 56))
        block = 46
        for row, y in enumerate(range(0, h, block)):
            offset = (row % 2) * (block // 2)
            for x in range(-offset, w, block):
                shade = 74 + ((row * 13 + x) % 3) * 6
                pygame.draw.rect(surface, (shade, shade - 4, shade - 10),
                                 (x + 2, y + 2, block - 4, block - 4))
                pygame.draw.rect(surface, (46, 42, 38),
                                 (x + 2, y + 2, block - 4, block - 4), 1)
        inner = pygame.Rect(22, 22, w - 44, h - 44)
        surface.blit(self._parchment(inner.size, tone=0), inner.topleft)
        pygame.draw.rect(surface, (110, 86, 54), inner, 3)
        pygame.draw.rect(surface, (236, 214, 164), inner.inflate(-8, -8), 1)
        # Corner rivets.
        for cx, cy in ((14, 14), (w - 14, 14), (14, h - 14), (w - 14, h - 14)):
            pygame.draw.circle(surface, (34, 30, 26), (cx, cy), 8)
            pygame.draw.circle(surface, (142, 124, 92), (cx, cy), 6)
            pygame.draw.circle(surface, (212, 192, 150), (cx - 2, cy - 2), 2)
        self._frame_cache = surface
        return surface

    def _illustration(self, key: str, title: str, size: tuple[int, int]):
        cache_key = (split_upgrade(key)[0], int(size[0]), int(size[1]))
        cached = self._illustration_cache.get(cache_key)
        if cached is not None:
            return cached
        image = load_illustration(key, size)
        if image is None:
            image = fallback_illustration(title, size)
        self._illustration_cache[cache_key] = image
        return image

    def draw(self, surface, game, mouse_pos) -> None:
        if not self.is_open:
            return
        key = self._key or ""
        details = examine_details(game, self._kind, key)
        self.last_details = details
        panel = self.PANEL
        surface.blit(self._dim, (0, 0))
        surface.blit(self._frame(), panel.topleft)

        # Title on top of the parchment field.
        title = details["title"]
        font_title = T.get_title_font(30)
        while len(title) > 4 and font_title.size(title)[0] > panel.width - 170:
            title = title[:-2]
        if title != details["title"]:
            title += "…"
        T.text(surface, title, (panel.centerx, panel.y + 34), 30, (58, 36, 20),
               bold=True, align="center", shadow=False)
        pygame.draw.line(surface, (128, 98, 58),
                         (panel.x + 48, panel.y + 82),
                         (panel.right - 48, panel.y + 82), 2)

        # Left: drawn illustration on its own crumpled parchment sheet.
        ill = pygame.Rect(panel.x + 46, panel.y + 98, 430, panel.height - 166)
        surface.blit(self._parchment(ill.size, tone=1), ill.topleft)
        pygame.draw.rect(surface, (118, 90, 54), ill, 2)
        inner = ill.inflate(-18, -18)
        image = self._illustration(key, details["title"], inner.size)
        surface.blit(image, (inner.centerx - image.get_width() // 2,
                             inner.centery - image.get_height() // 2))
        T.text(surface, "Illusztráció", (ill.centerx, ill.bottom - 24), 11,
               (112, 86, 52), align="center", shadow=False)

        # Right: description, stats, class restriction.
        tx = ill.right + 30
        max_w = panel.right - 42 - tx
        cursor = panel.y + 102
        desc_lines = T.wrap_text(details["description"], T.get_font(16), max_w)
        for line in desc_lines[:9]:
            T.text(surface, line, (tx, cursor), 16, (52, 34, 20), shadow=False)
            cursor += 22
        cursor = max(cursor + 8, panel.y + 288)
        pygame.draw.line(surface, (128, 98, 58), (tx, cursor),
                         (panel.right - 44, cursor), 1)
        cursor += 12
        for line in details["stats"]:
            for wrapped in T.wrap_text(line, T.get_font(16, bold=True), max_w)[:2]:
                T.text(surface, wrapped, (tx, cursor), 16, (66, 42, 22),
                       bold=True, shadow=False)
                cursor += 24
        cursor += 6
        for line in T.wrap_text(details["restriction"], T.get_font(15), max_w)[:2]:
            T.text(surface, line, (tx, cursor), 15, (96, 50, 30),
                   shadow=False)
            cursor += 22
        for line in details["notes"]:
            for wrapped in T.wrap_text(line, T.get_font(14), max_w)[:2]:
                T.text(surface, wrapped, (tx, cursor), 14, (104, 70, 40),
                       shadow=False)
                cursor += 20
        T.text(surface, "Esc vagy X — bezárás", (panel.x + 52, panel.bottom - 44),
               13, (76, 54, 32), shadow=False)

        # Close button: a real clickable carved square.
        close = self.CLOSE_RECT
        hover = close.collidepoint(mouse_pos)
        pygame.draw.rect(surface, (122, 54, 42) if hover else (88, 44, 36), close)
        pygame.draw.rect(surface, (242, 214, 150) if hover else (186, 160, 112),
                         close, 2)
        T.text(surface, "X", (close.centerx, close.y + 7), 24,
               (246, 232, 196), bold=True, align="center", shadow=False)
