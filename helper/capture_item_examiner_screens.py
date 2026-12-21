"""Capture one full info-window screenshot and description per item.

For every base item in the game this script opens the real ItemExaminer
overlay on the live game canvas with the hero knowing every item (so the
identified name, stats and description are shown), saves the screenshot to
``docs/item_examiner_screens/<key>.png`` and writes every description and
stat line to ``docs/item_descriptions.md``.

Run:  python helper/capture_item_examiner_screens.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.data.item_lore import UNKNOWN_POTION_TEMPLATE  # noqa: E402
from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, POTION_COLOR_NAMES, POTION_KEYS, SCROLL_KEYS,
    SHIELDS, WEAPONS, is_helm,
)
from game.game import Game  # noqa: E402
from game.ui.item_examiner import examine_details, examine_kind  # noqa: E402

OUT_DIR = ROOT / "docs" / "item_examiner_screens"
DOC_PATH = ROOT / "docs" / "item_descriptions.md"
SEED = 4242


def _groups() -> list[tuple[str, list[tuple[str, str]]]]:
    """Category title and (key, kind) pairs in a stable presentation order."""
    weapons: list[tuple[str, str]] = []
    for key in WEAPONS:
        weapons.append((key, "weapon"))
    armor: list[tuple[str, str]] = []
    for key in ARMORS:
        if key != "none":
            armor.append((key, "helm" if is_helm(key) else "armor"))
    shields = [(key, "shield") for key in SHIELDS]
    potions = [(key, "consumable") for key in POTION_KEYS]
    scrolls = [(key, "consumable") for key in SCROLL_KEYS]
    other = [(key, "consumable") for key in CONSUMABLES
             if key not in POTION_KEYS and key not in SCROLL_KEYS]
    keys = [(key, "key" if examine_kind(key) == "key" else "consumable")
            for key in KEYS]
    return [
        ("Fegyverek", weapons),
        ("Páncélok és sisakok", armor),
        ("Pajzsok", shields),
        ("Italok", potions),
        ("Tekercsek", scrolls),
        ("Egyéb fogyóeszközök", other),
        ("Kulcsok és egyéb tárgyak", keys),
    ]


def _mark_everything_known(player) -> None:
    player.identified_potions.update(POTION_KEYS)
    player.identified_scrolls.update(SCROLL_KEYS)
    for table in (WEAPONS, ARMORS, SHIELDS, CONSUMABLES, KEYS):
        player.known_gear.update(table)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    game = Game(seed=SEED)
    game.start_new_game("harcos", seed=SEED)
    player = game.player
    _mark_everything_known(player)
    game.log.clear()
    game.toast_text = ""
    game.toast_timer = 0.0
    if game.level is not None:
        game.level.update_fov(player.x, player.y, force=True)
    game.renderer.focus(player)

    lines: list[str] = [
        "# Tárgyleírások és statisztikák",
        "",
        "Minden tárgy a hős által teljesen azonosított állapotban, a "
        "Fejlesztés nélküli alap változatban (`+0`). A képernyőképek a "
        "`docs/item_examiner_screens/` mappában a tárgy kulcsa szerinti "
        "fájlnévvel találhatók.",
        "",
        "Az azonosítatlan italok leírása a következő sablont használja "
        "(a `<szín neve>` helyére az ital színe kerül):",
        "",
        f"> {UNKNOWN_POTION_TEMPLATE.replace('{color}', '<szín neve>')}",
        "",
        "Ismert színnevek: " + ", ".join(sorted(set(POTION_COLOR_NAMES.values()))) + ".",
        "",
        "Az azonosítatlan tekercsek leírása: *Ismeretlen tekercs. A felirata még "
        "nem olvasható, a hatása az első felolvasásig rejtve marad.*",
        "",
    ]
    total = 0
    missing: list[str] = []
    for title, entries in _groups():
        lines.append(f"## {title} ({len(entries)} tárgy)")
        lines.append("")
        for key, kind in entries:
            game.examiner.open(kind, key)
            game.draw()
            shot = OUT_DIR / f"{key}.png"
            pygame.image.save(game.canvas, str(shot))
            details = game.examiner.last_details
            if not details:
                missing.append(key)
                details = examine_details(game, kind, key)
            total += 1
            lines.append(f"### {details['title']} (`{key}`)")
            lines.append("")
            lines.append(f"![{details['title']}](item_examiner_screens/{key}.png)")
            lines.append("")
            lines.append(details["description"])
            lines.append("")
            for stat in details["stats"]:
                lines.append(f"- {stat}")
            lines.append(f"- {details['restriction']}")
            for note in details["notes"]:
                lines.append(f"- {note}")
            lines.append("")
    game.examiner.close()
    DOC_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"{total} screenshots written to {OUT_DIR}")
    print(f"descriptions written to {DOC_PATH}")
    if missing:
        print("missing details:", missing)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
