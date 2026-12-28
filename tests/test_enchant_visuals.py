"""Focused tests for the enchant visuals.

* an enchanted item preview carries a tint towards the enchantment colour,
* a plain preview has no tint,
* an enchanted tooltip asks for the badge with its enchantment,
* a cursed tooltip asks for the skull badge,
* a plain tooltip asks for no badge at all,
* the cursed badge really draws a pale skull.
"""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

pygame.font.init()

from game.config import LOGICAL_H, LOGICAL_W
from game.core.player import Player
from game.data.items import ENCHANTMENTS, with_curse, with_enchantment
from game.render3d.preview import draw_item_preview
from game.ui.hud import HUD


def render_preview(enchant):
    surface = pygame.Surface((160, 160))
    surface.fill((0, 0, 0))
    draw_item_preview(surface, pygame.Rect(8, 8, 144, 144), "item_sword",
                      (204, 206, 214), 0.4, relative=True, enchant=enchant)
    return surface


class TestEnchantCoating(unittest.TestCase):
    def test_an_enchanted_preview_is_tinted_towards_the_enchant_colour(self):
        plain = render_preview(None)
        coated = render_preview(ENCHANTMENTS["blazing"].color)  # orange

        red_shift = blue_shift = 0.0
        changed = 0
        for x in range(0, 160, 2):
            for y in range(0, 160, 2):
                base = plain.get_at((x, y))
                tinted = coated.get_at((x, y))
                if base[:3] != tinted[:3]:
                    changed += 1
                    red_shift += tinted.r - base.r
                    blue_shift += tinted.b - base.b
        self.assertGreater(changed, 100, "the coat changed too few pixels")
        # Orange lifts red more than blue on every coated face.
        self.assertGreater(red_shift / changed, blue_shift / changed + 15)

    def test_a_plain_preview_has_no_tint(self):
        # Calling the preview without an enchant colour must be identical to
        # passing None explicitly: no coat is added by default.
        default = pygame.Surface((160, 160))
        default.fill((0, 0, 0))
        draw_item_preview(default, pygame.Rect(8, 8, 144, 144), "item_sword",
                          (204, 206, 214), 0.4, relative=True)
        self.assertEqual(pygame.image.tobytes(render_preview(None), "RGB"),
                         pygame.image.tobytes(default, "RGB"))


class TestTooltipBadge(unittest.TestCase):
    def _tooltip_calls(self, key):
        player = Player(0, 0, "harcos")
        player.inventory[key] = 1
        player.equipped_gear_seen.add(key)      # worn once: its magic is known
        game = SimpleNamespace(player=player)
        hud = HUD()
        surface = pygame.Surface((LOGICAL_W, LOGICAL_H))
        with patch.object(HUD, "_enchant_badge") as badge, \
                patch("game.ui.hud.draw_item_preview") as preview:
            hud._item_tooltip(surface, game, (300, 300), "weapon", key)
        return badge, preview

    def test_an_enchanted_tooltip_shows_the_badge_and_the_coating(self):
        key = with_enchantment("sword", "blazing")
        badge, preview = self._tooltip_calls(key)
        self.assertEqual(badge.call_count, 1)
        enchant, cursed = badge.call_args.args[2], badge.call_args.args[3]
        self.assertEqual(enchant, ENCHANTMENTS["blazing"])
        self.assertFalse(cursed)
        # The preview is asked for the same enchantment colour as a coat.
        self.assertEqual(preview.call_args.kwargs.get("enchant"),
                         ENCHANTMENTS["blazing"].color)

    def test_a_cursed_tooltip_shows_the_skull_badge(self):
        key = with_curse("battle_axe", 2)
        badge, preview = self._tooltip_calls(key)
        self.assertEqual(badge.call_count, 1)
        enchant, cursed = badge.call_args.args[2], badge.call_args.args[3]
        self.assertIsNone(enchant)
        self.assertTrue(cursed)
        self.assertIsNone(preview.call_args.kwargs.get("enchant"))

    def test_a_plain_tooltip_shows_no_badge_and_no_coating(self):
        badge, preview = self._tooltip_calls("dagger")
        self.assertEqual(badge.call_count, 0)
        self.assertIsNone(preview.call_args.kwargs.get("enchant"))

    def test_the_cursed_badge_draws_a_pale_skull(self):
        hud = HUD()
        rect = pygame.Rect(8, 8, 22, 22)
        surface = pygame.Surface((40, 40))
        hud._enchant_badge(surface, rect, None, True)
        # The skull head is centred two pixels above the middle.
        head = surface.get_at((rect.centerx, rect.centery - 2))[:3]
        self.assertEqual(head, (238, 232, 220))

        other = pygame.Surface((40, 40))
        hud._enchant_badge(other, rect, ENCHANTMENTS["blazing"], False)
        self.assertNotEqual(other.get_at((rect.centerx, rect.centery - 2))[:3],
                            head)


if __name__ == "__main__":
    unittest.main()
