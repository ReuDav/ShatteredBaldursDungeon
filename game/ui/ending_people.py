"""Little pixel people for the closing scenes: the hero, the king, a town.

A figure is drawn once per pose and step and then only blitted; ``look`` is a
plain dict, so a whole crowd can be rolled from a seed.
"""

from __future__ import annotations

import math
from functools import lru_cache

import pygame

CELL_W, CELL_H, FOOT = 26, 34, 30       # one cell; the feet stand on row FOOT
MID = 13

SKINS = ((236, 194, 158), (222, 176, 138), (196, 146, 108), (150, 104, 74), (112, 76, 54))
HAIRS = ((62, 42, 30), (28, 24, 26), (142, 92, 44), (206, 164, 82), (168, 72, 38), (188, 186, 184))
CLOTHS = ((168, 58, 50), (62, 98, 150), (84, 128, 66), (186, 142, 62), (122, 78, 140),
          (70, 132, 132), (150, 96, 60), (196, 188, 170), (176, 92, 118), (88, 90, 104))

#: The hero of each class, as on the portraits.
HEROES = {
    "harcos": dict(skin=1, hair=(34, 28, 28), cloth=(158, 132, 98), trim=(196, 52, 40),
                   legs=(74, 60, 50), cape=(176, 40, 34), scarf=(206, 58, 42), hat="", stubble=True),
    "varazslo": dict(skin=0, hair=(70, 44, 92), cloth=(104, 62, 162), trim=(232, 190, 88),
                     legs=(60, 42, 86), hat="pointed", hatcolor=(92, 52, 150), skirt=True),
    "zsivany": dict(skin=1, hair=(44, 32, 26), cloth=(92, 62, 42), trim=(54, 44, 40),
                    legs=(48, 40, 38), hat="hood", hatcolor=(76, 54, 40), cape=(62, 46, 38)),
    "koborlo": dict(skin=1, hair=(74, 48, 28), cloth=(74, 118, 58), trim=(134, 92, 52),
                     legs=(82, 62, 44), hat="hood", hatcolor=(58, 102, 48), cape=(52, 88, 44)),
}
KING = dict(skin=0, hair=(214, 212, 208), cloth=(150, 34, 46), trim=(240, 200, 92),
            legs=(110, 26, 36), hat="crown", beard=(222, 220, 214), skirt=True,
            cape=(126, 24, 40), ermine=True)
QUEEN = dict(skin=0, hair=(196, 136, 58), cloth=(58, 84, 158), trim=(240, 214, 130),
             legs=(48, 70, 136), hat="crown", skirt=True, long=True)
GUARD = dict(skin=1, hair=(60, 44, 34), cloth=(60, 82, 136), trim=(222, 188, 90),
             legs=(66, 66, 78), hat="helm", hatcolor=(176, 182, 194), spear=True)
HATS = ("", "", "", "cap", "wide", "veil", "bald", "chef", "hood")


def hero_look(hero_class: str) -> dict:
    return HEROES.get(hero_class, HEROES["harcos"])


def townsfolk(rng) -> dict:
    woman = rng.random() < 0.5
    hat = rng.choice(HATS)
    hair = rng.choice(HAIRS)
    if woman and hat in ("bald", "chef"):
        hat = "veil"
    look = dict(skin=rng.randrange(len(SKINS)), hair=hair, cloth=rng.choice(CLOTHS),
                trim=rng.choice(CLOTHS), legs=rng.choice(((74, 60, 50), (58, 56, 66), (96, 78, 58))),
                hat=hat, hatcolor=rng.choice(CLOTHS), skirt=woman, long=woman)
    if not woman and rng.random() < 0.4:
        look["beard"] = hair
    if rng.random() < 0.2:                      # a child
        look["small"] = True
        look.pop("beard", None)
    look["flag"] = rng.random() < 0.18
    return look


def _dark(color, by: float = 0.72):
    return tuple(int(c * by) for c in color)


def _lite(color, by: float = 0.22):
    return tuple(int(c + (255 - c) * by) for c in color)


def _limb(cell, color, x0, y0, x1, y1) -> None:
    """A two pixel wide arm from the shoulder to the hand."""
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for step in range(steps + 1):
        u = step / steps
        cell.fill(color, (round(x0 + (x1 - x0) * u), round(y0 + (y1 - y0) * u), 2, 2))


def _paint(look: dict, pose: str, step: int) -> pygame.Surface:
    cell = pygame.Surface((CELL_W, CELL_H), pygame.SRCALPHA)
    skin = SKINS[look["skin"]]
    cloth, trim, legs = look["cloth"], look["trim"], look["legs"]
    kneel = pose == "kneel"
    small = 3 if look.get("small") else 0
    swing = (0, 2, 0, -2)[step % 4] if pose == "walk" else 0
    bob = 1 if pose == "walk" and step % 2 else 0
    hip = FOOT - (3 if kneel else 7 - small)            # row of the belt
    neck = hip - (8 - small // 2) + bob
    left, right = MID - 4, MID + 3                      # the body is 7 wide
    if look.get("cape"):
        flow = (0, 1, 1, 0)[step % 4]
        cell.fill(look["cape"], (left - 1 - flow, neck + 1, 9 + flow, FOOT - neck - 2))
        cell.fill(_dark(look["cape"]), (left - 1 - flow, FOOT - 3, 9 + flow, 2))
        if look.get("ermine"):
            cell.fill((238, 234, 226), (left - 1 - flow, FOOT - 2, 9 + flow, 2))
            for spot in (1, 4, 7):
                cell.fill((40, 36, 40), (left - 1 + spot, FOOT - 1, 1, 1))
    if kneel:
        cell.fill(legs, (MID - 3, hip, 6, 3))
        cell.fill(_dark(legs), (MID - 6, FOOT - 1, 7, 2))
    elif look.get("skirt"):
        rows = FOOT - hip
        for row in range(rows):
            wide = 7 + (row * (4 if look.get("long") else 2)) // max(1, rows)
            cell.fill(cloth, (MID - wide // 2 + (swing // 2 if row > rows // 2 else 0), hip + row, wide, 1))
        cell.fill(_dark(cloth), (MID + 1, hip, 2, rows))
        cell.fill(trim, (MID - 4 + swing // 2, FOOT - 1, 9, 1))
    else:
        cell.fill(legs, (MID - 3 + swing, hip, 3, FOOT - hip))
        cell.fill(_dark(legs), (MID - swing, hip, 3, FOOT - hip))
        for x in (MID - 3 + swing, MID - swing):
            cell.fill((46, 36, 32), (x, FOOT - 2, 4, 2))
    cell.fill(cloth, (left, neck, 7, hip - neck))
    cell.fill(_lite(cloth), (left, neck, 2, hip - neck))
    cell.fill(_dark(cloth), (right - 1, neck, 1, hip - neck))
    cell.fill(trim, (left, hip - 1, 7, 1))
    if look.get("scarf"):
        cell.fill(look["scarf"], (left, neck - 1, 7, 2))
    if look.get("ermine"):
        cell.fill((238, 234, 226), (left, neck, 7, 2))
        cell.fill((240, 200, 92), (MID - 1, neck + 3, 1, 1))
    # Arms: hands are skin, sleeves are cloth.
    sleeve = _dark(cloth, 0.86)
    hands = {"stand": ((left - 2, neck + 6), (right, neck + 6)),
             "walk": ((left - 1 - swing, neck + 6), (right + swing - 1, neck + 6)),
             "kneel": ((MID + 5, neck + 3), (MID + 6, neck + 4)),
             "hold": ((MID + 5, neck + 2), (MID + 6, neck + 3)),
             "raise": ((left - 1, neck + 6), (right + 1, neck - 9)),
             "cheer": ((left - 3, neck - 6 + step % 2), (right + 2, neck - 6 - step % 2)),
             "wave": ((left - 2, neck + 6), (right + 1 + (0, 2, 3, 2)[step % 4], neck - 6)),
             "clap": ((MID - 2 - step % 2 * 2, neck + 2), (MID + step % 2 * 2, neck + 2)),
             }[pose]
    for (x0, y0), (x1, y1) in zip(((left - 1, neck + 1), (right, neck + 1)), hands):
        _limb(cell, sleeve, x0, y0, x1, y1)
        cell.fill(skin, (x1, y1, 2, 2))
    if look.get("spear"):
        cell.fill((112, 80, 52), (right + 2, 2, 1, FOOT - 2))
        cell.fill((214, 220, 230), (right + 1, 0, 3, 4))
    if look.get("flag") and pose in ("cheer", "wave"):
        x, y = hands[1]
        cell.fill((112, 80, 52), (x, y - 6, 1, 7))
        cell.fill(trim, (x + 1, y - 6 + step % 2, 4, 3))
    # Head: six wide, seven tall.
    top = neck - 7
    if look.get("long") and look["hat"] != "veil":
        cell.fill(_dark(look["hair"], 0.85), (MID - 6, top + 1, 2, 9))
        cell.fill(_dark(look["hair"], 0.70), (MID + 3, top + 1, 2, 9))
    cell.fill(skin, (MID - 4, top, 7, 7))
    cell.fill(_dark(skin, 0.86), (MID + 2, top, 1, 7))
    for x in (MID - 2, MID + 1):
        cell.fill((34, 28, 32), (x, top + 3, 1, 2 if step % 7 else 1))
    if look.get("stubble"):
        cell.fill(_dark(skin, 0.74), (MID - 4, top + 5, 7, 2))
    if look.get("beard"):
        cell.fill(look["beard"], (MID - 4, top + 4, 7, 5))
        cell.fill(_dark(look["beard"], 0.84), (MID - 2, top + 9, 3, 2))
        cell.fill((150, 78, 70), (MID - 1, top + 5, 2, 1))
    hat, tone = look["hat"], look.get("hatcolor", trim)
    if hat != "bald":
        cell.fill(look["hair"], (MID - 4, top - 1, 7, 2))
        cell.fill(look["hair"], (MID - 5, top, 1, 4))
        cell.fill(look["hair"], (MID + 3, top, 1, 4))
    if hat == "crown":
        cell.fill((246, 206, 92), (MID - 4, top - 3, 7, 3))
        for x in (MID - 4, MID - 1, MID + 2):
            cell.fill((255, 226, 130), (x, top - 5, 1, 2))
        cell.fill((214, 48, 56), (MID - 1, top - 2, 1, 1))
        cell.fill((80, 190, 120), (MID + 1, top - 2, 1, 1))
    elif hat == "hood":
        cell.fill(tone, (MID - 5, top - 2, 9, 3))
        cell.fill(tone, (MID - 6, top, 2, 8))
        cell.fill(_dark(tone), (MID + 3, top, 2, 8))
        cell.fill(_lite(tone), (MID - 4, top - 3, 6, 1))
    elif hat == "pointed":
        cell.fill(tone, (MID - 7, top - 1, 13, 2))
        for row in range(7):
            cell.fill(tone, (MID - 4 + row // 2 + row // 5, top - 2 - row, 7 - row, 1))
        cell.fill(look["trim"], (MID - 4, top - 2, 7, 1))
    elif hat == "helm":
        cell.fill(tone, (MID - 5, top - 2, 9, 4))
        cell.fill(_lite(tone, 0.5), (MID - 4, top - 2, 2, 3))
        cell.fill(tone, (MID - 5, top + 2, 1, 3))
        cell.fill(_dark(tone), (MID + 3, top + 2, 1, 3))
        cell.fill((196, 48, 44), (MID - 1, top - 5, 1, 3))
    elif hat == "cap":
        cell.fill(tone, (MID - 5, top - 2, 8, 3))
        cell.fill(_dark(tone), (MID + 1, top, 4, 1))
    elif hat == "wide":
        cell.fill((210, 178, 98), (MID - 7, top - 1, 13, 2))
        cell.fill((226, 196, 118), (MID - 3, top - 4, 5, 3))
    elif hat == "veil":
        cell.fill(_lite(tone, 0.6), (MID - 5, top - 1, 9, 2))
        cell.fill(_lite(tone, 0.6), (MID - 5, top, 1, 8))
        cell.fill(_lite(tone, 0.45), (MID + 3, top, 1, 8))
    elif hat == "chef":
        cell.fill((244, 242, 236), (MID - 5, top - 5, 9, 4))
        cell.fill((222, 220, 214), (MID - 4, top - 1, 7, 1))
    return cell


@lru_cache(maxsize=1500)
def _cell(look: tuple, pose: str, step: int, flip: bool, scale: int) -> pygame.Surface:
    cell = _paint(dict(look), pose, step)
    if flip:
        cell = pygame.transform.flip(cell, True, False)
    if scale > 1:
        cell = pygame.transform.scale(cell, (CELL_W * scale, CELL_H * scale))
    return cell


def person(canvas, look: dict, x: float, foot: float, pose: str = "stand", time: float = 0.0,
           rate: float = 6.0, flip: bool = False, scale: int = 1) -> None:
    """Stand a figure on the point (x, foot)."""
    moving = pose in ("walk", "cheer", "wave", "clap")
    step = int(time * rate) % 4 if moving else (7 if math.sin(time * 1.7 + x) > 0.97 else 1)
    cell = _cell(tuple(sorted(look.items())), pose, step, flip, scale)
    canvas.blit(cell, (int(x) - (CELL_W - MID if flip else MID) * scale,
                       int(foot) - FOOT * scale))


__all__ = ["FOOT", "GUARD", "HEROES", "KING", "QUEEN", "SKINS", "hero_look", "person", "townsfolk"]
