"""Layered world renderer.

Draw order mirrors the design brief:
floor/environment -> shadows -> entities -> projectiles / lasers / telegraphs
-> lights & fog -> UI (drawn by hud.py).

All art is procedural so the game runs with zero external assets; replacing it
with real sprites only requires editing ``draw_entity`` / ``_draw_tile``.
"""

from __future__ import annotations

import math

import pygame

from game.config import TILE, VIEW_W, VIEW_H
from game.core.world import (
    DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE, STAIRS, WALL, WATER,
)
from game.data.items import find_item
from game.ui import theme as T

_LIGHT_CACHE: dict[int, pygame.Surface] = {}
_WARM_CACHE: dict[int, pygame.Surface] = {}


def _shade(color, factor: float):
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def _light_gradient(radius: int) -> pygame.Surface:
    radius = int(radius)
    cached = _LIGHT_CACHE.get(radius)
    if cached is not None:
        return cached
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    steps = 18
    for index in range(steps, 0, -1):
        frac = index / steps
        alpha = int(165 * (frac ** 1.6))
        pygame.draw.circle(surf, (0, 0, 0, alpha), (radius, radius), int(radius * frac))
    _LIGHT_CACHE[radius] = surf
    return surf


def _warm_gradient(radius: int) -> pygame.Surface:
    radius = int(radius)
    cached = _WARM_CACHE.get(radius)
    if cached is not None:
        return cached
    surf = pygame.Surface((radius * 2, radius * 2))
    surf.fill((0, 0, 0))
    steps = 16
    for index in range(steps, 0, -1):
        frac = index / steps
        value = int(46 * (1.0 - frac) + 4)
        pygame.draw.circle(surf, (value, int(value * 0.62), int(value * 0.28)),
                           (radius, radius), int(radius * frac))
    _WARM_CACHE[radius] = surf
    return surf


class WorldRenderer:
    def __init__(self) -> None:
        self.time = 0.0

    # ------------------------------------------------------------------
    def draw(self, surface, level, engine, player, camera, hover=None) -> None:
        self.time = engine.time
        surface.set_clip(pygame.Rect(0, 0, VIEW_W, VIEW_H))
        self._draw_tiles(surface, level, camera)
        self._draw_hazards(surface, level, camera)
        self._draw_traps(surface, level, player, camera)
        self._draw_items(surface, level, camera)
        self._draw_corpses(surface, level, camera)
        self._draw_entities(surface, level, engine, player, camera, hover)
        self._draw_projectiles(surface, engine, camera)
        self._draw_telegraphs(surface, engine, camera)
        self._draw_lighting(surface, level, engine, player, camera)
        self._draw_floating(surface, engine, camera)
        surface.set_clip(None)

    # ------------------------------------------------------------------
    def _draw_tiles(self, surface, level, camera) -> None:
        zone = level.zone
        cam_x, cam_y = camera
        start_tx = max(0, int(cam_x // TILE))
        start_ty = max(0, int(cam_y // TILE))
        end_tx = min(level.w, start_tx + VIEW_W // TILE + 2)
        end_ty = min(level.h, start_ty + VIEW_H // TILE + 2)
        time = self.time
        for ty in range(start_ty, end_ty):
            for tx in range(start_tx, end_tx):
                if (tx, ty) not in level.explored:
                    continue
                tile = level.tile(tx, ty)
                visible = (tx, ty) in level.visible
                x = tx * TILE - cam_x
                y = ty * TILE - cam_y
                rect = pygame.Rect(x, y, TILE, TILE)
                if tile == WALL:
                    self._draw_wall(surface, rect, zone, tx, ty, level, visible)
                elif tile == WATER:
                    self._draw_water(surface, rect, zone, tx, ty, time, visible)
                elif tile == LAVA:
                    self._draw_lava(surface, rect, zone, time, visible)
                elif tile == SLUDGE:
                    self._draw_sludge(surface, rect, zone, tx, ty, visible)
                elif tile == STAIRS:
                    pygame.draw.rect(surface, _shade(zone.floor, 0.85), rect)
                    self._draw_stairs(surface, rect, visible)
                elif tile == DOOR:
                    self._draw_floor(surface, rect, zone, tx, ty, visible)
                    self._draw_door(surface, rect, visible)
                elif tile == PILLAR:
                    self._draw_floor(surface, rect, zone, tx, ty, visible)
                    self._draw_pillar(surface, rect, zone, visible)
                elif tile == RUBBLE:
                    self._draw_floor(surface, rect, zone, tx, ty, visible)
                    self._draw_rubble(surface, rect, zone, visible)
                else:
                    self._draw_floor(surface, rect, zone, tx, ty, visible)

    def _draw_floor(self, surface, rect, zone, tx, ty, visible) -> None:
        variant = ((tx * 31 + ty * 17) % 4) - 1
        base = _shade(zone.floor if (tx + ty) % 3 else zone.floor_alt, 1.0 + variant * 0.02)
        if not visible:
            base = _shade(base, 0.42)
        pygame.draw.rect(surface, base, rect)
        h = (tx * 73856093) ^ (ty * 19349663)
        if h % 11 == 0:
            pygame.draw.line(surface, _shade(base, 0.78), (rect.x + 5, rect.y + 9),
                             (rect.x + 19, rect.y + 22), 1)
        if h % 17 == 0:
            pygame.draw.circle(surface, _shade(base, 1.12), (rect.x + 22, rect.y + 8), 2)
        if h % 29 == 0 and zone.key in ("sewers", "caves"):
            pygame.draw.circle(surface, _shade(zone.accent, 0.6 if not visible else 0.9),
                               (rect.x + 7, rect.y + 24), 2)

    def _draw_wall(self, surface, rect, zone, tx, ty, level, visible) -> None:
        base = _shade(zone.wall, 0.55 if not visible else 1.0)
        pygame.draw.rect(surface, base, rect)
        pygame.draw.rect(surface, _shade(base, 1.35), (rect.x, rect.y, rect.w, 4))
        pygame.draw.line(surface, _shade(base, 0.6), (rect.x, rect.bottom - 1),
                         (rect.right, rect.bottom - 1))
        h = (tx * 92837111) ^ (ty * 689287499)
        if h % 3 == 0:
            pygame.draw.line(surface, _shade(base, 0.78), (rect.x + 4, rect.y + 13),
                             (rect.x + 27, rect.y + 13), 1)
            pygame.draw.line(surface, _shade(base, 0.78), (rect.x + 16, rect.y + 13),
                             (rect.x + 16, rect.y + 30), 1)
        below = level.tile(tx, ty + 1)
        if below == FLOOR or below == WATER or below == SLUDGE:
            pygame.draw.line(surface, _shade(zone.wall, 0.45),
                             (rect.x, rect.y + TILE - 3), (rect.right, rect.y + TILE - 3), 3)

    def _draw_water(self, surface, rect, zone, tx, ty, time, visible) -> None:
        base = zone.water if visible else _shade(zone.water, 0.45)
        pygame.draw.rect(surface, base, rect)
        glow = int(10 * math.sin(time * 2.0 + tx * 0.7 + ty * 0.4))
        line_color = (min(255, base[0] + 22 + glow), min(255, base[1] + 40 + glow), min(255, base[2] + 40 + glow))
        pygame.draw.line(surface, line_color, (rect.x + 4, rect.y + 12 + glow % 5),
                         (rect.x + 20, rect.y + 12 + glow % 5), 1)
        pygame.draw.line(surface, _shade(line_color, 0.8), (rect.x + 12, rect.y + 22),
                         (rect.x + 28, rect.y + 22), 1)

    def _draw_sludge(self, surface, rect, zone, tx, ty, visible) -> None:
        """Olive / yellow-green sewer muck: four tile variants and bubbles."""
        variants = ((128, 132, 52), (118, 126, 46), (142, 140, 60),
                    (108, 116, 44))
        base = variants[(tx * 7 + ty * 13) % len(variants)]
        if not visible:
            base = _shade(base, 0.5)
        pygame.draw.rect(surface, base, rect)
        h = (tx * 73856093) ^ (ty * 19349663)
        gloss = _shade(base, 1.18)
        pygame.draw.circle(surface, gloss, (rect.x + 8 + h % 7,
                                            rect.y + 9 + (h >> 3) % 8), 3)
        pygame.draw.circle(surface, gloss, (rect.x + 20,
                                            rect.y + 20 + h % 5), 2)
        if h % 3 == 0:
            pygame.draw.circle(surface, _shade(base, 0.72),
                               (rect.x + 14, rect.y + 15), 2)

    def _draw_lava(self, surface, rect, zone, time, visible) -> None:
        pulse = int(20 + 14 * math.sin(time * 3 + rect.x * 0.1))
        base = (min(255, zone.water[0] + pulse), 40 + pulse // 3, 22)
        if not visible:
            base = _shade(base, 0.45)
        pygame.draw.rect(surface, base, rect)
        pygame.draw.line(surface, (250, 150, 50), (rect.x + 5, rect.y + 16),
                         (rect.x + 26, rect.y + 16), 1)

    def _draw_stairs(self, surface, rect, visible) -> None:
        shade = 0.55 if not visible else 1.0
        for index in range(4):
            inset = index * 4
            color = _shade((150 + index * 12, 124 + index * 10, 70), shade)
            pygame.draw.rect(surface, color, (rect.x + 6 + inset, rect.y + 6 + inset,
                                              TILE - 12 - inset * 2, TILE - 12 - inset * 2), 1)
        pygame.draw.circle(surface, _shade(T.GOLD_BRIGHT, shade), rect.center, 3)

    def _draw_door(self, surface, rect, visible) -> None:
        shade = 0.6 if not visible else 1.0
        wood = _shade((92, 60, 34), shade)
        pygame.draw.rect(surface, wood, (rect.x + 2, rect.y + 1, TILE - 4, TILE - 2))
        for offset in (8, 16, 24):
            pygame.draw.line(surface, _shade(wood, 0.7), (rect.x + offset, rect.y + 2),
                             (rect.x + offset, rect.bottom - 2), 1)
        pygame.draw.rect(surface, _shade(T.COPPER, shade), rect.inflate(-10, -6), 1)
        pygame.draw.circle(surface, _shade(T.GOLD, shade), (rect.right - 8, rect.centery), 2)

    def _draw_pillar(self, surface, rect, zone, visible) -> None:
        shade = 0.55 if not visible else 1.0
        center = (rect.centerx, rect.centery)
        pygame.draw.circle(surface, _shade((0, 0, 0), 1.0), (center[0] + 2, center[1] + 3), 12)
        pygame.draw.circle(surface, _shade(zone.wall, 1.35), center, 12)
        pygame.draw.circle(surface, _shade(zone.wall, 1.7), (center[0] - 2, center[1] - 3), 7)
        pygame.draw.circle(surface, _shade(T.STONE, shade), center, 12, 1)

    def _draw_rubble(self, surface, rect, zone, visible) -> None:
        shade = 0.55 if not visible else 1.0
        for ox, oy, r in ((10, 20, 5), (20, 14, 7), (24, 24, 4)):
            pygame.draw.circle(surface, _shade(zone.wall, 1.2 * shade),
                               (rect.x + ox, rect.y + oy), r)

    # ------------------------------------------------------------------
    def _draw_hazards(self, surface, level, camera) -> None:
        cam_x, cam_y = camera
        for hazard in level.hazards:
            x = int(hazard.x - cam_x)
            y = int(hazard.y - cam_y)
            radius = int(hazard.radius)
            if x < -radius or y < -radius or x > VIEW_W + radius or y > VIEW_H + radius:
                continue
            pulse = 0.5 + 0.5 * math.sin(self.time * 4 + hazard.x)
            alpha = int(55 + 35 * pulse)
            overlay = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*hazard.color, alpha), (radius, radius), radius)
            pygame.draw.circle(overlay, (*hazard.color, min(255, alpha + 70)),
                               (radius, radius), radius, 2)
            surface.blit(overlay, (x - radius, y - radius))

    def _draw_traps(self, surface, level, player, camera) -> None:
        cam_x, cam_y = camera
        for trap in level.traps:
            distance = math.hypot(trap.x - player.x, trap.y - player.y)
            if distance > 5 * TILE and not trap.revealed:
                continue
            x = int(trap.x - cam_x)
            y = int(trap.y - cam_y)
            color = (200, 90, 60) if trap.armed else (100, 100, 100)
            alpha = 150 if trap.revealed else 70
            overlay = pygame.Surface((28, 28), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*color, alpha), (14, 14), 9, 1)
            for angle in (0.5, 2.6, 4.7):
                ex = 14 + math.cos(angle) * 7
                ey = 14 + math.sin(angle) * 7
                pygame.draw.line(overlay, (*color, alpha), (14, 14), (ex, ey), 1)
            surface.blit(overlay, (x - 14, y - 14))

    def _draw_items(self, surface, level, camera) -> None:
        cam_x, cam_y = camera
        bob = math.sin(self.time * 3) * 2
        for item in level.items:
            x = int(item.x - cam_x)
            y = int(item.y - cam_y + bob)
            if not (0 <= x <= VIEW_W and 0 <= y <= VIEW_H):
                continue
            try:
                definition = find_item(item.key)
                color = getattr(definition, "color", T.GOLD)
            except KeyError:
                color = T.GOLD
            pygame.draw.circle(surface, (0, 0, 0), (x + 1, y + 3), 6)
            pygame.draw.circle(surface, color, (x, y), 5)
            pygame.draw.circle(surface, (255, 255, 255), (x - 1, y - 1), 2)
            glow = pygame.Surface((26, 26), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, 60), (13, 13), 11)
            surface.blit(glow, (x - 13, y - 13))

    def _draw_corpses(self, surface, level, camera) -> None:
        cam_x, cam_y = camera
        for corpse in level.corpses:
            x = int(corpse.x - cam_x)
            y = int(corpse.y - cam_y)
            pygame.draw.ellipse(surface, (30, 18, 18), (x - 14, y + 4, 28, 10))
            pygame.draw.line(surface, (200, 190, 165), (x - 8, y), (x + 8, y + 6), 3)
            pygame.draw.line(surface, (180, 170, 145), (x + 6, y - 4), (x + 10, y + 7), 2)
            pygame.draw.circle(surface, (210, 200, 175), (x - 10, y - 2), 4)
            if corpse.timer > corpse.delay * 0.55:
                pulse = int(120 + 80 * math.sin(self.time * 6))
                pygame.draw.circle(surface, (pulse, 90, 70), (x - 10, y - 2), 6, 1)

    # ------------------------------------------------------------------
    def _draw_entities(self, surface, level, engine, player, camera, hover) -> None:
        cam_x, cam_y = camera
        entities = sorted(level.entities, key=lambda e: e.y)
        for entity in entities:
            if not entity.alive:
                continue
            x = int(entity.x - cam_x)
            y = int(entity.y - cam_y)
            if entity is not player and not self._is_visible_session(level, entity, player):
                continue
            if x < -80 or y < -80 or x > VIEW_W + 80 or y > VIEW_H + 80:
                continue
            self._draw_entity(surface, entity, x, y, hover is entity)
        if player not in level.entities:
            self._draw_entity(surface, player, int(player.x - cam_x), int(player.y - cam_y), False)

    @staticmethod
    def _is_visible_session(level, entity, player) -> bool:
        if math.hypot(entity.x - player.x, entity.y - player.y) > 15 * TILE:
            return False
        return True

    def _draw_entity(self, surface, entity, x, y, hovered) -> None:
        r = max(6, int(entity.radius))
        moving_bob = math.sin(self.time * 8 + entity.x * 0.1) * (2 if entity.moving else 0)
        y = int(y + moving_bob)
        # shadow
        pygame.draw.ellipse(surface, (0, 0, 0, 110), (x - r, y + int(r * 0.55), r * 2, int(r * 0.8)))
        glow = None
        if hovered:
            pygame.draw.circle(surface, T.GOLD_BRIGHT, (x, y), r + 6, 1)
        sprite = entity.sprite
        handler = getattr(self, f"_sprite_{sprite}", None)
        if handler is not None:
            handler(surface, entity, x, y, r)
        else:
            self._sprite_humanoid(surface, entity, x, y, r)
        self._draw_windup(surface, entity, x, y, r)
        if not entity.is_player:
            self._draw_entity_bar(surface, entity, x, y, r)
        else:
            if entity.pending is not None:
                pass

    def _draw_entity_bar(self, surface, entity, x, y, r) -> None:
        if entity.hp >= entity.max_hp and not entity.statuses.effects:
            return
        width = max(26, r * 2)
        rect = pygame.Rect(x - width // 2, y - r - 16, width, 4)
        T.hp_bar(surface, rect, entity.hp_ratio,
                 T.HP_GREEN if entity.team != "player" else T.HP_RED)
        if entity.statuses.effects:
            dot_x = x - len(entity.statuses.effects) * 3
            for effect in list(entity.statuses.effects.values())[:5]:
                pygame.draw.circle(surface, effect.color, (dot_x, rect.y - 4), 2)
                dot_x += 6

    def _draw_windup(self, surface, entity, x, y, r) -> None:
        pending = entity.pending
        if pending is None:
            return
        progress = pending.progress
        color = (230, 180, 90) if entity.is_player else (220, 90, 70)
        radius = r + 7
        pygame.draw.arc(surface, color, (x - radius, y - radius, radius * 2, radius * 2),
                        -math.pi / 2, -math.pi / 2 + progress * math.tau, 3)
        if progress > 0.65:
            pygame.draw.circle(surface, color, (x, y - r - 6), 2)

    # --- procedural sprites ---------------------------------------------
    def _sprite_humanoid(self, surface, entity, x, y, r) -> None:
        color = entity.color
        pygame.draw.ellipse(surface, _shade(color, 0.55), (x - r * 0.7, y - r * 0.3, r * 1.4, r * 1.5))
        pygame.draw.ellipse(surface, color, (x - r * 0.55, y - r * 0.8, r * 1.1, r * 1.25))
        pygame.draw.circle(surface, _shade(color, 1.25), (x, y - r * 0.9), int(r * 0.42))
        pygame.draw.circle(surface, (30, 22, 18), (x - r * 0.16, y - r * 0.95), 2)
        pygame.draw.circle(surface, (30, 22, 18), (x + r * 0.16, y - r * 0.95), 2)
        if entity.attack is not None:
            angle = math.atan2(entity.facing[1], entity.facing[0])
            hx = x + math.cos(angle) * r * 1.25
            hy = y + math.sin(angle) * r * 0.5
            pygame.draw.line(surface, _shade(color, 1.3), (x + math.cos(angle) * r * 0.4, y),
                             (hx, hy), 3)

    def _sprite_player(self, surface, entity, x, y, r) -> None:
        cloak = (58, 66, 96)
        pygame.draw.ellipse(surface, (34, 38, 56), (x - r, y - r * 0.3, r * 2, r * 1.7))
        pygame.draw.ellipse(surface, cloak, (x - r * 0.75, y - r * 0.85, r * 1.5, r * 1.55))
        pygame.draw.circle(surface, (196, 174, 138), (x, y - r * 0.95), int(r * 0.44))
        pygame.draw.arc(surface, (30, 30, 42), (x - r * 0.5, y - r * 1.35, r, r * 0.9), math.pi, math.tau, 3)
        pygame.draw.line(surface, T.GOLD, (x - r * 0.7, y - r * 0.2), (x, y + r * 0.2), 1)
        pygame.draw.line(surface, T.GOLD, (x + r * 0.7, y - r * 0.2), (x, y + r * 0.2), 1)
        angle = math.atan2(entity.facing[1], entity.facing[0])
        hx = x + math.cos(angle) * r * 1.4
        hy = y + math.sin(angle) * r * 0.6
        pygame.draw.line(surface, (210, 210, 220), (x, y + 2), (hx, hy), 3)
        pygame.draw.circle(surface, T.GOLD_BRIGHT, (int(hx), int(hy)), 2)
        if getattr(entity, "shield_key", None):
            pygame.draw.circle(surface, (130, 150, 190), (x - r * 0.9, y + r * 0.1), int(r * 0.5), 2)

    def _sprite_rat(self, surface, entity, x, y, r) -> None:
        pygame.draw.ellipse(surface, entity.color, (x - r, y - r * 0.3, r * 2, r))
        pygame.draw.circle(surface, _shade(entity.color, 1.2), (x + r * 0.8, y - r * 0.35), int(r * 0.45))
        pygame.draw.circle(surface, (20, 16, 12), (x + r * 0.95, y - r * 0.45), 2)
        pygame.draw.line(surface, (150, 120, 100), (x - r, y), (x - r * 1.7, y - r * 0.5), 2)

    def _sprite_slime(self, surface, entity, x, y, r) -> None:
        wobble = int(2 * math.sin(self.time * 3 + x))
        pygame.draw.ellipse(surface, entity.color, (x - r, y - r * 0.5 + wobble, r * 2, r * 1.3))
        pygame.draw.ellipse(surface, _shade(entity.color, 1.3), (x - r * 0.4, y - r * 0.3, r * 0.6, r * 0.4))
        pygame.draw.circle(surface, (60, 90, 40), (x - r * 0.25, y), 2)

    def _sprite_goo(self, surface, entity, x, y, r) -> None:
        wobble = int(3 * math.sin(self.time * 2))
        pygame.draw.ellipse(surface, (30, 60, 24), (x - r, y - r * 0.4, r * 2, r * 1.4))
        pygame.draw.ellipse(surface, entity.color, (x - r * 0.9, y - r * 0.55 + wobble, r * 1.8, r * 1.25))
        for offset in (-0.5, 0.0, 0.5):
            pygame.draw.circle(surface, (150, 200, 90),
                               (int(x + offset * r), int(y - r * 0.3 + math.sin(self.time * 4 + offset) * 4)),
                               max(2, int(r * 0.12)))
        pygame.draw.circle(surface, (20, 30, 16), (int(x - r * 0.3), int(y - r * 0.15)), 3)
        pygame.draw.circle(surface, (20, 30, 16), (int(x + r * 0.3), int(y - r * 0.15)), 3)

    def _sprite_skeleton(self, surface, entity, x, y, r) -> None:
        bone = entity.color
        pygame.draw.line(surface, bone, (x, y - r * 0.6), (x, y + r * 0.7), 3)
        for offset in (-0.4, 0.0, 0.4):
            pygame.draw.line(surface, bone, (x - r * 0.45, y + offset * r), (x + r * 0.45, y + offset * r), 2)
        pygame.draw.circle(surface, bone, (x, y - r * 0.85), int(r * 0.38))
        pygame.draw.circle(surface, (20, 20, 20), (x - 3, y - r * 0.9), 2)
        pygame.draw.circle(surface, (20, 20, 20), (x + 3, y - r * 0.9), 2)
        pygame.draw.line(surface, (180, 180, 170), (x + r * 0.5, y), (x + r * 1.2, y - r * 0.8), 2)

    def _sprite_ghoul(self, surface, entity, x, y, r) -> None:
        self._sprite_humanoid(surface, entity, x, y, r)
        pygame.draw.line(surface, (220, 190, 160), (x - r * 0.8, y - r * 0.1),
                         (x - r * 1.3, y + r * 0.5), 2)
        pygame.draw.line(surface, (220, 190, 160), (x + r * 0.8, y - r * 0.1),
                         (x + r * 1.3, y + r * 0.5), 2)

    _sprite_ghoul_warden = _sprite_ghoul
    _sprite_ghoul_dwarf = _sprite_ghoul

    def _sprite_goblin(self, surface, entity, x, y, r) -> None:
        pygame.draw.ellipse(surface, entity.color, (x - r * 0.7, y - r * 0.4, r * 1.4, r * 1.4))
        pygame.draw.circle(surface, _shade(entity.color, 1.25), (x, y - r * 0.6), int(r * 0.5))
        pygame.draw.polygon(surface, _shade(entity.color, 0.8),
                            [(x - r * 0.45, y - r * 0.9), (x - r * 0.9, y - r * 1.3), (x - r * 0.3, y - r * 1.0)])
        pygame.draw.polygon(surface, _shade(entity.color, 0.8),
                            [(x + r * 0.45, y - r * 0.9), (x + r * 0.9, y - r * 1.3), (x + r * 0.3, y - r * 1.0)])
        pygame.draw.circle(surface, (230, 200, 80), (x - 3, y - r * 0.65), 2)
        pygame.draw.circle(surface, (230, 200, 80), (x + 3, y - r * 0.65), 2)

    def _sprite_zombie(self, surface, entity, x, y, r) -> None:
        pygame.draw.rect(surface, _shade(entity.color, 0.8), (x - r * 0.5, y - r * 0.7, r, r * 1.2))
        pygame.draw.circle(surface, entity.color, (x, y - r * 0.85), int(r * 0.4))
        pygame.draw.line(surface, entity.color, (x - r * 0.4, y - r * 0.2), (x - r * 1.3, y + r * 0.2), 3)
        pygame.draw.line(surface, entity.color, (x + r * 0.4, y - r * 0.2), (x + r * 1.2, y + r * 0.1), 3)
        pygame.draw.circle(surface, (180, 40, 40), (x, y - r * 0.3), 2)

    def _sprite_cultist(self, surface, entity, x, y, r) -> None:
        pygame.draw.polygon(surface, _shade(entity.color, 0.55),
                            [(x, y - r * 1.1), (x - r * 0.9, y + r * 0.9), (x + r * 0.9, y + r * 0.9)])
        pygame.draw.circle(surface, (30, 20, 24), (x, y - r * 0.75), int(r * 0.42))
        pygame.draw.circle(surface, (230, 60, 60), (x - 3, y - r * 0.8), 2)
        pygame.draw.circle(surface, (230, 60, 60), (x + 3, y - r * 0.8), 2)
        pygame.draw.line(surface, (150, 120, 80), (x + r * 0.8, y), (x + r * 1.1, y - r * 0.9), 2)

    def _sprite_bat(self, surface, entity, x, y, r) -> None:
        flap = int(6 * math.sin(self.time * 14 + x))
        pygame.draw.polygon(surface, entity.color,
                            [(x, y), (x - r * 1.2, y - r * 0.6 - flap), (x - r * 0.4, y + r * 0.2)])
        pygame.draw.polygon(surface, entity.color,
                            [(x, y), (x + r * 1.2, y - r * 0.6 - flap), (x + r * 0.4, y + r * 0.2)])
        pygame.draw.circle(surface, _shade(entity.color, 1.3), (x, y), int(r * 0.35))
        pygame.draw.circle(surface, (240, 80, 80), (x - 2, y), 1)
        pygame.draw.circle(surface, (240, 80, 80), (x + 2, y), 1)

    def _sprite_golem(self, surface, entity, x, y, r) -> None:
        pygame.draw.rect(surface, entity.color, (x - r * 0.7, y - r * 0.6, r * 1.4, r * 1.2), border_radius=4)
        pygame.draw.rect(surface, _shade(entity.color, 0.7), (x - r * 0.9, y - r * 0.2, r * 0.4, r * 0.9))
        pygame.draw.rect(surface, _shade(entity.color, 0.7), (x + r * 0.5, y - r * 0.2, r * 0.4, r * 0.9))
        pygame.draw.rect(surface, _shade(entity.color, 1.25), (x - r * 0.35, y - r * 1.0, r * 0.7, r * 0.5), border_radius=3)
        pygame.draw.circle(surface, (230, 180, 90), (x - 3, y - r * 0.75), 2)
        pygame.draw.circle(surface, (230, 180, 90), (x + 3, y - r * 0.75), 2)

    def _sprite_spider(self, surface, entity, x, y, r) -> None:
        for angle in (0.6, 1.2, 1.9, 2.5, 3.7, 4.3, 5.0, 5.6):
            ex = x + math.cos(angle) * r * 1.2
            ey = y + math.sin(angle) * r * 0.7
            pygame.draw.line(surface, _shade(entity.color, 0.8), (x, y), (ex, ey), 2)
        pygame.draw.circle(surface, entity.color, (x, y), int(r * 0.6))
        pygame.draw.circle(surface, (200, 220, 240), (x - 3, y - 2), 2)
        pygame.draw.circle(surface, (200, 220, 240), (x + 3, y - 2), 2)

    def _sprite_wraith(self, surface, entity, x, y, r) -> None:
        overlay = pygame.Surface((int(r * 2.4), int(r * 2.4)), pygame.SRCALPHA)
        cx, cy = int(r * 1.2), int(r * 1.2)
        pygame.draw.polygon(overlay, (*entity.color, 150),
                            [(cx, cy - r), (cx - r * 0.8, cy + r * 0.9), (cx + r * 0.8, cy + r * 0.9)])
        pygame.draw.circle(overlay, (200, 230, 250, 190), (cx, cy - r * 0.55), int(r * 0.35))
        surface.blit(overlay, (x - cx, y - cy))

    def _sprite_dwarf(self, surface, entity, x, y, r) -> None:
        pygame.draw.rect(surface, _shade(entity.color, 0.7), (x - r * 0.7, y - r * 0.5, r * 1.4, r * 1.2),
                         border_radius=5)
        pygame.draw.circle(surface, (210, 180, 140), (x, y - r * 0.65), int(r * 0.42))
        pygame.draw.polygon(surface, (210, 190, 160),
                            [(x - r * 0.3, y - r * 0.55), (x + r * 0.3, y - r * 0.55), (x, y + r * 0.1)])
        pygame.draw.circle(surface, (40, 34, 28), (x - 3, y - r * 0.7), 2)
        pygame.draw.circle(surface, (40, 34, 28), (x + 3, y - r * 0.7), 2)

    def _sprite_evoker(self, surface, entity, x, y, r) -> None:
        pygame.draw.polygon(surface, _shade(entity.color, 0.6),
                            [(x, y - r), (x - r * 0.85, y + r), (x + r * 0.85, y + r)])
        pygame.draw.circle(surface, (210, 190, 170), (x, y - r * 0.7), int(r * 0.36))
        pygame.draw.line(surface, (150, 120, 80), (x + r * 0.8, y + r * 0.6), (x + r * 1.0, y - r * 0.8), 2)
        pygame.draw.circle(surface, (240, 140, 70), (int(x + r), int(y - r * 0.9)), 3)

    _sprite_abyss_mage = _sprite_evoker

    def _sprite_hellhound(self, surface, entity, x, y, r) -> None:
        pygame.draw.ellipse(surface, _shade(entity.color, 0.75), (x - r, y - r * 0.3, r * 1.8, r * 0.9))
        pygame.draw.circle(surface, entity.color, (x + r * 0.85, y - r * 0.25), int(r * 0.4))
        pygame.draw.polygon(surface, (230, 170, 60),
                            [(x + r * 0.8, y - r * 0.55), (x + r * 1.0, y - r * 1.0),
                             (x + r * 1.05, y - r * 0.5)])
        for ox in (-0.6, 0.2):
            pygame.draw.line(surface, _shade(entity.color, 0.6),
                             (x + ox * r, y + r * 0.2), (x + ox * r, y + r * 0.8), 3)
        pygame.draw.circle(surface, (240, 120, 50), (x + r * 0.95, y - r * 0.3), 2)

    def _sprite_demon(self, surface, entity, x, y, r) -> None:
        pygame.draw.ellipse(surface, _shade(entity.color, 0.65), (x - r * 0.8, y - r * 0.6, r * 1.6, r * 1.5))
        pygame.draw.circle(surface, entity.color, (x, y - r * 0.8), int(r * 0.45))
        pygame.draw.polygon(surface, (40, 25, 25),
                            [(x - r * 0.4, y - r * 1.1), (x - r * 0.7, y - r * 1.6), (x - r * 0.15, y - r * 1.2)])
        pygame.draw.polygon(surface, (40, 25, 25),
                            [(x + r * 0.4, y - r * 1.1), (x + r * 0.7, y - r * 1.6), (x + r * 0.15, y - r * 1.2)])
        pygame.draw.circle(surface, (240, 190, 80), (x - 3, y - r * 0.85), 2)
        pygame.draw.circle(surface, (240, 190, 80), (x + 3, y - r * 0.85), 2)
        pygame.draw.line(surface, (60, 25, 25), (x, y - r * 0.6), (x, y + r * 0.4), 2)


    def _sprite_pylon(self, surface, entity, x, y, r) -> None:
        glow = 0.5 + 0.5 * math.sin(self.time * 4 + x)
        pygame.draw.circle(surface, (30, 50, 60), (x, y), int(r * 0.9))
        pygame.draw.polygon(surface, (100, 200, 230),
                            [(x, y - r), (x + r * 0.55, y), (x, y + r), (x - r * 0.55, y)])
        pygame.draw.polygon(surface, (220, 250, 255),
                            [(x, y - r * 0.6), (x + r * 0.25, y), (x, y + r * 0.6), (x - r * 0.25, y)])
        pygame.draw.circle(surface, (180, 240, 255), (x, y), int(r * (0.25 + 0.1 * glow)))
        pygame.draw.circle(surface, (120, 210, 240), (x, y), int(r + 4 * glow), 1)

    def _sprite_dm300(self, surface, entity, x, y, r) -> None:
        pygame.draw.polygon(surface, (60, 66, 70),
                            [(x - r, y + r * 0.7), (x - r * 0.7, y - r * 0.7), (x + r * 0.7, y - r * 0.7),
                             (x + r, y + r * 0.7)])
        pygame.draw.polygon(surface, entity.color,
                            [(x - r * 0.75, y + r * 0.4), (x - r * 0.55, y - r * 0.5),
                             (x + r * 0.55, y - r * 0.5), (x + r * 0.75, y + r * 0.4)])
        pygame.draw.rect(surface, (40, 44, 48), (x - r * 0.4, y - r * 0.2, r * 0.8, r * 0.5))
        pulse = 0.5 + 0.5 * math.sin(self.time * 5)
        pygame.draw.circle(surface, (int(140 + 80 * pulse), 120, 90), (x, y - r * 0.1), 5)
        pygame.draw.line(surface, (80, 80, 84), (x - r * 0.6, y + r * 0.7), (x - r * 0.8, y + r * 1.1), 4)
        pygame.draw.line(surface, (80, 80, 84), (x + r * 0.6, y + r * 0.7), (x + r * 0.8, y + r * 1.1), 4)

    def _sprite_tengu(self, surface, entity, x, y, r) -> None:
        pygame.draw.polygon(surface, (32, 32, 44), [(x, y - r), (x - r, y + r), (x + r, y + r)])
        pygame.draw.circle(surface, (200, 190, 170), (x, y - r * 0.65), int(r * 0.4))
        pygame.draw.polygon(surface, (220, 60, 60),
                            [(x - r * 0.4, y - r * 0.7), (x + r * 0.4, y - r * 0.7),
                             (x, y - r * 0.45)])
        pygame.draw.circle(surface, (20, 20, 20), (x - 3, y - r * 0.7), 2)
        pygame.draw.circle(surface, (20, 20, 20), (x + 3, y - r * 0.7), 2)
        for ox in (-0.7, 0.7):
            pygame.draw.line(surface, (120, 120, 150), (x + ox * r, y + 2), (x + ox * r * 1.6, y + r * 0.6), 2)

    def _sprite_dwarf_king(self, surface, entity, x, y, r) -> None:
        self._sprite_dwarf(surface, entity, x, y, r)
        pygame.draw.polygon(surface, T.GOLD_BRIGHT,
                            [(x - r * 0.45, y - r * 1.0), (x - r * 0.3, y - r * 1.5), (x - r * 0.1, y - r * 1.1),
                             (x, y - r * 1.6), (x + r * 0.1, y - r * 1.1), (x + r * 0.3, y - r * 1.5),
                             (x + r * 0.45, y - r * 1.0)])
        pygame.draw.circle(surface, (200, 40, 40), (x, y - r * 1.2), 2)
        pygame.draw.line(surface, (210, 200, 180), (x + r * 0.7, y), (x + r * 1.2, y - r * 1.2), 3)

    def _sprite_yog(self, surface, entity, x, y, r) -> None:
        pulse = math.sin(self.time * 2) * 3
        pygame.draw.circle(surface, (40, 20, 50), (x, y), int(r * 1.15))
        pygame.draw.circle(surface, (140, 60, 160), (x, y), int(r + pulse))
        pygame.draw.circle(surface, (210, 140, 230), (x, y), int(r * 0.75))
        pygame.draw.circle(surface, (40, 20, 50), (x, y), int(r * 0.4))
        pygame.draw.circle(surface, (250, 230, 250), (int(x - r * 0.12), int(y - r * 0.12)), max(2, int(r * 0.12)))
        for index in range(6):
            angle = index * math.tau / 6 + self.time * 0.2
            ex = x + math.cos(angle) * r * 1.5
            ey = y + math.sin(angle) * r * 1.5
            pygame.draw.line(surface, (120, 50, 140), (x, y), (ex, ey), 3)
            pygame.draw.circle(surface, (180, 90, 200), (int(ex), int(ey)), 3)

    def _sprite_fist_earth(self, surface, entity, x, y, r) -> None:
        self._draw_fist(surface, entity, x, y, r, (120, 95, 60))

    def _sprite_fist_fire(self, surface, entity, x, y, r) -> None:
        self._draw_fist(surface, entity, x, y, r, (160, 70, 30))

    def _sprite_fist_dark(self, surface, entity, x, y, r) -> None:
        self._draw_fist(surface, entity, x, y, r, (80, 60, 130))

    def _sprite_fist_hunger(self, surface, entity, x, y, r) -> None:
        self._draw_fist(surface, entity, x, y, r, (130, 45, 65))

    def _draw_fist(self, surface, entity, x, y, r, base) -> None:
        pygame.draw.circle(surface, _shade(base, 0.6), (x, y), int(r * 1.05))
        pygame.draw.circle(surface, base, (x, y), int(r * 0.9))
        for ox, oy in ((-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)):
            pygame.draw.circle(surface, _shade(base, 1.2), (int(x + ox * r), int(y + oy * r)), int(r * 0.3))
        pygame.draw.circle(surface, entity.color, (x, y), int(r * 0.9), 2)

    def _sprite_spawn(self, surface, entity, x, y, r) -> None:
        pygame.draw.circle(surface, entity.color, (x, y), int(r * 0.8))
        pygame.draw.circle(surface, (240, 220, 250), (x, y), int(r * 0.4))
        pygame.draw.circle(surface, (30, 20, 40), (x, y), int(r * 0.18))

    # ------------------------------------------------------------------
    def _draw_projectiles(self, surface, engine, camera) -> None:
        cam_x, cam_y = camera
        for projectile in engine.projectiles:
            x = int(projectile.x - cam_x)
            y = int(projectile.y - cam_y)
            if projectile.model_key:
                # A hurled weapon keeps its own long, pointed shape instead of
                # flying as a glowing round pellet.
                angle = math.atan2(projectile.vy, projectile.vx)
                ca, sa = math.cos(angle), math.sin(angle)
                long_axis = max(8, projectile.radius + 4)
                short_axis = 3
                points = [
                    (int(x + ca * long_axis), int(y + sa * long_axis)),
                    (int(x - sa * short_axis), int(y + ca * short_axis)),
                    (int(x - ca * long_axis), int(y - sa * long_axis)),
                    (int(x + sa * short_axis), int(y - ca * short_axis)),
                ]
                shadow = [(px + 2, py + 2) for px, py in points]
                pygame.draw.polygon(surface, (20, 16, 12), shadow)
                pygame.draw.polygon(surface, projectile.color, points)
                continue
            pygame.draw.circle(surface, (0, 0, 0), (x + 2, y + 2), projectile.radius + 1)
            pygame.draw.circle(surface, projectile.color, (x, y), projectile.radius)
            pygame.draw.circle(surface, (255, 255, 240), (x, y), max(2, projectile.radius // 2))
            pygame.draw.line(surface, _shade(projectile.color, 0.7),
                             (x - projectile.vx * 0.02, y - projectile.vy * 0.02), (x, y), 2)

    def _draw_telegraphs(self, surface, engine, camera) -> None:
        cam_x, cam_y = camera
        for circle in engine.circles:
            x = int(circle.x - cam_x)
            y = int(circle.y - cam_y)
            radius = int(circle.radius)
            if x < -radius or y < -radius or x > VIEW_W + radius or y > VIEW_H + radius:
                continue
            pulse = 0.5 + 0.5 * math.sin(self.time * 8)
            alpha = 40 + int(30 * pulse)
            overlay = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*circle.color, alpha), (radius, radius), radius)
            pygame.draw.circle(overlay, (*circle.color, 220), (radius, radius), radius, 2)
            if not circle.fired:
                inner = max(4, int(radius * (1.0 - circle.progress)))
                pygame.draw.circle(overlay, (*circle.color, 160), (radius, radius), inner, 2)
            else:
                flash = 120 - int(80 * min(1, (circle.timer - circle.delay) / max(0.01, circle.linger)))
                pygame.draw.circle(overlay, (255, 240, 220, max(0, flash)), (radius, radius), radius)
            surface.blit(overlay, (x - radius, y - radius))

        for beam in engine.beams:
            x = int(beam.x - cam_x)
            y = int(beam.y - cam_y)
            ex = int(beam.end[0] - cam_x)
            ey = int(beam.end[1] - cam_y)
            if beam.phase == "telegraph":
                pulse = 0.5 + 0.5 * math.sin(self.time * 12)
                width = 2 + int(2 * pulse)
                overlay = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
                pygame.draw.line(overlay, (*beam.color, 120), (x, y), (ex, ey), max(3, beam.width // 3))
                pygame.draw.line(overlay, (*beam.color, 210), (x, y), (ex, ey), width)
                pygame.draw.circle(overlay, (*beam.color, 200), (ex, ey), 5)
                surface.blit(overlay, (0, 0))
            elif beam.phase == "fire":
                overlay = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
                pygame.draw.line(overlay, (*beam.color, 90), (x, y), (ex, ey), beam.width + 14)
                pygame.draw.line(overlay, (*beam.color, 230), (x, y), (ex, ey), beam.width)
                pygame.draw.line(overlay, (255, 250, 255), (x, y), (ex, ey), max(3, beam.width // 3))
                surface.blit(overlay, (0, 0))

    # ------------------------------------------------------------------
    def _draw_lighting(self, surface, level, engine, player, camera) -> None:
        cam_x, cam_y = camera
        lights = [(player.x - cam_x, player.y - cam_y, 185, 1.0)]
        for torch_x, torch_y in level.torches:
            tile = (int(torch_x // TILE), int(torch_y // TILE))
            if tile not in level.explored:
                continue
            x, y = torch_x - cam_x, torch_y - cam_y
            if -100 < x < VIEW_W + 100 and -100 < y < VIEW_H + 100:
                flicker = 0.85 + 0.15 * math.sin(self.time * 9 + torch_x)
                lights.append((x, y, int(112 * flicker), 0.7))
                if tile in level.visible:
                    pygame.draw.circle(surface, (255, 190, 110), (int(x), int(y)), 3)
        if level.boss is not None and getattr(level.boss, "alive", False):
            lights.append((level.boss.x - cam_x, level.boss.y - cam_y, 150, 0.8))
        for projectile in engine.projectiles:
            lights.append((projectile.x - cam_x, projectile.y - cam_y, 54, 0.5))

        warm = pygame.Surface((VIEW_W, VIEW_H))
        warm.fill((0, 0, 0))
        for x, y, radius, strength in lights:
            gradient = _warm_gradient(radius)
            if strength < 1.0:
                gradient = gradient.copy()
                gradient.set_alpha(int(255 * strength))
            warm.blit(gradient, (int(x - radius), int(y - radius)), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(warm, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        dark = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        dark.fill((6, 7, 10, 152))
        for x, y, radius, _strength in lights:
            gradient = _light_gradient(radius)
            dark.blit(gradient, (int(x - radius), int(y - radius)), special_flags=pygame.BLEND_RGBA_SUB)
        surface.blit(dark, (0, 0))

        # fog / vignette on the far edges of the viewport
        vignette = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        for index in range(10):
            alpha = 6 + index * 3
            pygame.draw.rect(vignette, (5, 4, 6, alpha),
                             (0, 0, VIEW_W, VIEW_H), 14 - index)
        surface.blit(vignette, (0, 0))

    def _draw_floating(self, surface, engine, camera) -> None:
        cam_x, cam_y = camera
        for item in engine.floating:
            alpha = 255
            if item.age > item.life * 0.6:
                alpha = int(255 * (1 - (item.age - item.life * 0.6) / (item.life * 0.4)))
            image = T.get_font(15, True).render(item.text, True, item.color)
            image.set_alpha(max(0, alpha))
            x = int(item.x - cam_x - image.get_width() / 2)
            y = int(item.y - cam_y)
            surface.blit(image, (x + 1, y + 1))
            surface.blit(image, (x, y))
