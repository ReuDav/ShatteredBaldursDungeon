"""Developer command tab: the ``0`` key opens a small console at the bottom.

The tab is a tester tool, not a game feature: it edits the running hero,
teleports between floors and toggles God Mode.  The drawing lives in the HUD;
this module only keeps the typed line, the history, the completion list and
the command execution, so the logic runs and tests without pygame.

Names may be typed in part, from anywhere inside the name and without accents;
Tab and Shift+Tab step through the matches.  ``help`` lists the commands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from game.core import dev_cheats, dev_search
from game.data.items import (
    ARMORS,
    CONSUMABLES,
    KEYS,
    SHIELDS,
    WEAPONS,
    curse_level,
    enchantment_of,
    gear_curse_visible,
    gear_fully_identified,
    is_cursed,
    item_display_name,
    item_is_equipment,
    item_name,
    split_upgrade,
    thrown_durability,
)

COMMANDS: tuple[str, ...] = ("add", "remove", "set", "goto", "points", "maxtree",
                             "subclass", "crown", "spawn", "kill", "vision", "tp", "heal",
                             "effect", "amulet", "ending", "seed", "godmode", "dm", "experienced",
                             "nocooldown", "cooldown_off", "cooldown_on", "clear", "help")
SET_FIELDS: tuple[str, ...] = ("hp", "stamina", "xp", "gold", "level")
MAX_LINES = 80
#: Rows of answers the tab shows at once.
VISIBLE_LINES = 8
HELP = (
    "Tab / Shift+Tab: következő / előző találat · PageUp / PageDown: lapozás",
    "add <tárgy>[+N] [db] - hozzáadás · remove <tárgy> [db] - elvétel",
    "set <hp|stamina|xp|gold> <érték> · set level <1-30> - szint fel vagy le",
    "goto <1-27> - ugrás szintre",
    "amulet [0-3] - az Amulett nálad, az átok foka (zöld, sárga, narancs, piros) · ending - záró jelenet",
    "points <db> [kör 1-5] - képességpont (5 = alkaszt)",
    "maxtree - a teljes képességfa kimaxolása",
    "subclass <név> - váltás a kasztod két útja között",
    "crown <név> - a Törp Király koronájának képessége",
    "spawn <ellenfél> [db] · kill <all | ellenfél>",
    "vision (map) - az egész szint felfedezése",
    "tp - teleport ki/be: kattints a minimapra · tp <stairs|up|shop|boss>",
    "heal - teljes gyógyulás · effect <hatás> [mp] · effect clear",
    "seed - a pálya magja",
    "godmode - Isten mód ki/be",
    "nocooldown - nincs cooldown ki/be · cooldown_off · cooldown_on",
    "experienced - minden tárgy azonosítása",
    "dm300 phase | crystal | kill - DM-300 (15. szint)",
    "clear - fül törlése",
)


def item_keys() -> list[str]:
    """Every base item key, in a stable order."""
    return (list(WEAPONS) + list(ARMORS) + list(SHIELDS)
            + list(CONSUMABLES) + list(KEYS))


def item_entries(player=None, owned: bool = False) -> list[tuple]:
    """``(key, names)`` of every item, or of what the hero carries."""
    if owned:
        bag = getattr(player, "inventory", {}) or {}
        keys = [key for key in bag if player.item_count(key) > 0]
        keys += [key for key in getattr(player, "weapons", ()) or ()
                 if key not in keys and player.item_count(key) > 0]
    else:
        keys = item_keys()
    out = []
    for key in keys:
        names = [item_display_name(key, player)] if player is not None else []
        names += [name for name in (item_name(key), key) if name not in names]
        out.append((key, tuple(names)))
    return out


def resolve_item(name: str, player=None) -> str | None:
    """The item meant by a key, a name or an unmistakable part of a name."""
    return dev_search.pick(str(name or ""), item_entries(player))[0]


@dataclass
class DevConsole:
    """Typed line, history and the last answers of the command tab."""

    buffer: str = ""
    history: list[str] = field(default_factory=list)
    output: list[str] = field(default_factory=list)
    history_index: int = -1
    scroll: int = 0                     # rows back from the newest answer
    # Tab: the matches being stepped through, which one, and what stands
    # before and after the name in the line.
    matches: list[str] = field(default_factory=list)
    match_index: int = -1
    _frame: tuple[str, str] = ("", "")

    # --- editing ---------------------------------------------------------
    def type_char(self, char: str) -> None:
        if char and char.isprintable() and len(self.buffer) < 96:
            self.buffer += char
            self._stop_stepping()

    def backspace(self) -> None:
        self.buffer = self.buffer[:-1]
        self._stop_stepping()

    def _stop_stepping(self) -> None:
        self.matches, self.match_index = [], -1

    def page(self, step: int) -> None:
        """PageUp (+1) and PageDown (-1) through the answers."""
        most = max(0, len(self.output) - VISIBLE_LINES)
        self.scroll = max(0, min(most, self.scroll + step * (VISIBLE_LINES - 1)))

    def rows(self) -> list[str]:
        """The answers in sight, oldest first."""
        end = len(self.output) - min(self.scroll, max(0, len(self.output) - VISIBLE_LINES))
        return self.output[max(0, end - VISIBLE_LINES):end]

    def previous(self) -> None:
        if not self.history:
            return
        self.history_index = max(0, self.history_index - 1)
        self.buffer = self.history[self.history_index]
        self._stop_stepping()

    def next_history(self) -> None:
        if not self.history:
            return
        self.history_index = min(len(self.history), self.history_index + 1)
        self.buffer = ("" if self.history_index >= len(self.history)
                       else self.history[self.history_index])
        self._stop_stepping()

    def say(self, text: str) -> None:
        self.output.append(str(text))
        del self.output[:-MAX_LINES]

    # --- IntelliSense ----------------------------------------------------
    def _parts(self) -> tuple[str, str, str]:
        """The line as (what stands before, the name being typed, the count)."""
        text = self.buffer.lstrip()
        command, space, rest = text.partition(" ")
        if not space:
            return "", command, ""
        head = command + " "
        if command.lower() == "set":
            field_name, space, _value = rest.partition(" ")
            return head, field_name, space + _value
        # "add kard 3": the number belongs to the count, not to the name.
        found = re.match(r"(.*\S)(\s+\d+\s*)$", rest)
        if found and command.lower() in ("add", "remove", "spawn", "effect"):
            return head, found[1], found[2]
        return head, rest, ""

    def suggestions(self, player=None) -> list[str]:
        """Matches for what is being typed, the best first."""
        head, word, _tail = self._parts()
        if not head:
            starts = [cmd for cmd in COMMANDS if cmd.startswith(word.lower())]
            return starts or [cmd for cmd in COMMANDS if word.lower() in cmd]
        command = head.strip().lower()
        if command == "goto":
            return [str(floor) for floor in range(1, 28) if str(floor).startswith(word.strip())]
        entries = {
            "add": lambda: item_entries(player),
            "remove": lambda: item_entries(player, owned=player is not None),
            "set": lambda: [(name, (name,)) for name in SET_FIELDS],
            "spawn": dev_cheats.monsters,
            "kill": lambda: [("all", ("all",)), *dev_cheats.monsters()],
            "effect": lambda: [("clear", ("clear",)), *dev_cheats.effects()],
            "subclass": lambda: dev_cheats.paths(player),
            "crown": lambda: dev_cheats.crown_labels(player),
            "tp": lambda: [(key, (key,)) for key, _names in dev_cheats.PLACES],
        }.get(command)
        if entries is None:
            return []
        return [label for _rank, label, _key in dev_search.search(word, entries())]

    def complete(self, player=None, step: int = 1) -> None:
        """Tab: the next match; Shift+Tab (``step`` -1): the one before."""
        if not self.matches:
            head, _word, tail = self._parts()
            self.matches = self.suggestions(player)
            self._frame = head, tail
            self.match_index = -1 if step > 0 else 0
        if not self.matches:
            return
        self.match_index = (self.match_index + step) % len(self.matches)
        self.buffer = self._frame[0] + self.matches[self.match_index] + self._frame[1]

    def shown_matches(self, player=None) -> tuple[list[str], int]:
        """What the tab lists under the line, and which one is chosen (-1: none)."""
        if self.matches:
            return self.matches, self.match_index
        return self.suggestions(player), -1

    # --- commands --------------------------------------------------------
    def submit(self, game) -> bool:
        """Run the trimmed line; return True when a command was executed.

        An empty (or whitespace-only) line returns False and closes the
        console in the game layer.  A non-empty command always clears the
        input field first and returns True so focus stays on the input and
        the console stays open.
        """
        line = self.buffer.strip()
        self.buffer = ""
        self.history_index = -1
        self._stop_stepping()
        if not line:
            close = getattr(game, "close_console", None)
            if callable(close) and getattr(game, "show_console", False):
                close()
            return False
        if not self.history or self.history[-1] != line:
            self.history.append(line)
            del self.history[:-20]
        self.say("> " + line)
        answer = run_command(game, line)
        if answer:
            rows = answer.splitlines()
            for row in rows:
                self.say(row)
            # A long answer is read from its beginning.
            self.scroll = max(0, len(rows) - VISIBLE_LINES)
        else:
            self.scroll = 0
        return True

EQUIP_SLOT_ATTRS: tuple[str, ...] = (
    "helm_key", "armor_key", "shield_key", "weapon_key",
    "necklace_key", "ring_key_1", "ring_key_2",
)


def owned_item_keys(game) -> list[str]:
    """Every item key the hero owns, wears, or can still find nearby.

    Covers the backpack, all seven equipment slots (head, armour, shield,
    weapon, necklace and two rings), chest loot, ground items, Ankh
    backpacks, bone-pile finds and mimic stomach loot when those exist.
    """
    keys: list[str] = []

    def add(key) -> None:
        if isinstance(key, str) and key and key not in keys:
            keys.append(key)

    player = getattr(game, "player", None)
    if player is not None:
        inventory = getattr(player, "inventory", {}) or {}
        for key, count in inventory.items():
            try:
                if int(count) > 0:
                    add(key)
            except (TypeError, ValueError):
                add(key)
        for attr in EQUIP_SLOT_ATTRS:
            add(getattr(player, attr, None))
        for key in getattr(player, "weapons", ()) or ():
            try:
                if player.item_count(key) > 0:
                    add(key)
            except Exception:
                add(key)
    level = getattr(game, "level", None)
    if level is not None:
        for chest in getattr(level, "chests", ()) or ():
            for key in getattr(chest, "loot", ()) or ():
                add(key)
        for item in getattr(level, "items", ()) or ():
            add(item if isinstance(item, str) else getattr(item, "key", None))
        for bag in getattr(level, "backpacks", ()) or ():
            for key in getattr(bag, "items", ()) or ():
                add(key)
        for pile in getattr(level, "bone_piles", ()) or ():
            add(getattr(pile, "special_key", None))
        for entity in getattr(level, "entities", ()) or ():
            for key in getattr(entity, "mimic_loot", ()) or ():
                add(key)
    return keys


def _item_unknown(player, key: str) -> bool:
    """True while any hidden metadata of ``key`` is still unrevealed."""
    complete = getattr(player, "item_metadata_complete", None)
    if callable(complete):
        return not bool(complete(key))
    base = split_upgrade(key)[0]
    if base in getattr(player, "identified_potions", set()):
        pass
    elif hasattr(player, "identified_potions") and base in _potion_keys():
        return True
    elif hasattr(player, "identified_scrolls") and base in _scroll_keys():
        return base not in player.identified_scrolls
    if item_is_equipment(key):
        if not gear_fully_identified(key, player):
            return True
        if not gear_curse_visible(key, player):
            return True
        if enchantment_of(key) is not None:
            known = getattr(player, "known_enchantments", set())
            if base not in known:
                return True
    return False


def _potion_keys() -> frozenset[str]:
    from game.data.items import POTION_KEYS
    return frozenset(POTION_KEYS)


def _scroll_keys() -> frozenset[str]:
    from game.data.items import SCROLL_KEYS
    return frozenset(SCROLL_KEYS)


def _reveal_key(player, key: str) -> bool:
    """Reveal every metadata field of one key; return True if it was hidden."""
    hidden_before = _item_unknown(player, key)
    reveal = getattr(player, "reveal_item_metadata", None)
    if callable(reveal):
        reveal(key)
    else:
        base = split_upgrade(key)[0]
        if base in _potion_keys():
            known_potions = getattr(player, "identified_potions", None)
            if known_potions is None:
                known_potions = set()
                player.identified_potions = known_potions
            known_potions.add(base)
        elif base in _scroll_keys():
            known_scrolls = getattr(player, "identified_scrolls", None)
            if known_scrolls is None:
                known_scrolls = set()
                player.identified_scrolls = known_scrolls
            known_scrolls.add(base)
        if item_is_equipment(key):
            for attr in ("known_gear", "identified_gear", "equipped_gear_seen"):
                bucket = getattr(player, attr, None)
                if bucket is None:
                    bucket = set()
                    setattr(player, attr, bucket)
                bucket.add(key)
            if enchantment_of(key) is not None:
                known = getattr(player, "known_enchantments", None)
                if known is None:
                    known = set()
                    player.known_enchantments = known
                known.add(base)
    examined = getattr(player, "examined_items", None)
    if examined is not None:
        examined.add(key)
        examined.add(split_upgrade(key)[0])
    return hidden_before


def run_experienced(game) -> str:
    """Identify every owned/nearby item and refresh the inventory views."""
    player = getattr(game, "player", None)
    if player is None:
        return "Nincs játékos: előbb indíts egy játékot."
    keys = owned_item_keys(game)
    identified = 0
    for key in keys:
        if _reveal_key(player, key):
            identified += 1
    cursed = sum(1 for key in keys if is_cursed(key) and curse_level(key) > 0)
    blessed = sum(1 for key in keys if enchantment_of(key) is not None)
    upgraded = sum(1 for key in keys if split_upgrade(key)[1] > 0)
    durable = sum(1 for key in keys if thrown_durability(key, player)[1] > 0)
    # The console command changed only player knowledge; drop every cached
    # inventory/doll/tooltip surface so the next draw shows the real names,
    # +N tags, curse/bless colours and full descriptions at once.
    refresh = getattr(game, "refresh_inventory_ui", None)
    if callable(refresh):
        refresh()
    else:
        hud = getattr(game, "hud", None)
        hud_refresh = getattr(hud, "refresh_inventory", None)
        if callable(hud_refresh):
            hud_refresh()
    summary = (
        f"Tapasztalat: {identified} azonosítva ({len(keys)} tárgy; "
        f"átok {cursed}, bűvölet {blessed}, fejlesztés {upgraded}, "
        f"tartósság {durable})."
    )
    log = getattr(game, "log", None)
    add = getattr(log, "add", None)
    if callable(add):
        add(summary, "system")
    return summary


def run_command(game, line: str) -> str:
    """Run one line and return the answer for the console pane."""
    tokens = str(line or "").split()
    if not tokens:
        return ""
    command = tokens[0].lower()
    args = tokens[1:]
    player = getattr(game, "player", None)
    if player is None:
        return "Nincs játékos: előbb indíts egy játékot."
    if command in ("help", "?"):
        return "\n".join(HELP)
    if command == "clear":
        console = getattr(game, "console", None)
        if console is not None:
            console.output.clear()
        return ""
    if command == "godmode":
        toggle = getattr(game, "_toggle_godmode", None)
        if callable(toggle):
            toggle()
            return "God Mode: " + ("be" if getattr(game, "godmode", False) else "ki")
        return "A God Mode itt nem érhető el."
    if command in ("dm300", "dm"):
        hook = getattr(game, "debug_dm300", None)
        if not callable(hook):
            return "A DM-300 debug parancs itt nem érhető el."
        action = args[0].lower() if args else "help"
        return hook(action)
    if command == "experienced":
        reveal = getattr(game, "reveal_experienced", None)
        if callable(reveal):
            return reveal() or ""
        return run_experienced(game)
    if command in ("nocooldown", "noabilitycooldown", "cooldown_off",
                   "cooldown_on"):
        setter = getattr(game, "set_no_ability_cooldown", None)
        toggle = getattr(game, "toggle_no_ability_cooldown", None)
        if command == "cooldown_off" and callable(setter):
            state = bool(setter(True))
        elif command == "cooldown_on" and callable(setter):
            state = bool(setter(False))
        elif callable(toggle):
            state = bool(toggle())
        elif callable(setter):
            state = bool(setter(not bool(getattr(game, "no_ability_cooldown", False))))
        else:
            return "A cooldown kapcsoló itt nem érhető el."
        return ("Nincs cooldown (Képességek): "
                + ("BE - minden cooldown 0" if state else "KI"))
    if command in ("add", "remove"):
        count = 1
        if args and args[-1].isdigit():
            count = max(1, int(args.pop()))
        if not args:
            return f"Használat: {command} <tárgy> [db]"
        wanted, plus = " ".join(args), ""
        if command == "add":
            found = re.match(r"(.*?)\s*\+(\d+)$", wanted)
            if found:
                wanted, plus = found[1], f"+{int(found[2])}"
        key, others = dev_search.pick(wanted, item_entries(player, owned=command == "remove"))
        if key is None:
            return dev_cheats._unclear(wanted, others)
        if plus and item_is_equipment(key) and plus != "+0":
            key += plus
        label = item_display_name(key, player)
        if command == "add":
            player.add_item(key, count)
            return f"Hozzáadva: {label} x{count} ({player.item_count(key)})"
        if not player.remove_item(key, count):
            return f"Nincs elég: {label} ({player.item_count(key)})"
        return f"Elvéve: {label} x{count} ({player.item_count(key)})"
    if command == "points":
        return dev_cheats.points(game, args)
    if command == "maxtree":
        return dev_cheats.maxtree(game)
    if command == "crown":
        return dev_cheats.wear_crown(game, args)
    if command == "subclass":
        return dev_cheats.subclass(game, args)
    if command == "heal":
        return dev_cheats.heal(game)
    if command == "effect":
        return dev_cheats.effect(game, args)
    if command == "spawn":
        return dev_cheats.spawn(game, args)
    if command == "kill":
        return dev_cheats.kill(game, args)
    if command in ("vision", "map"):
        return dev_cheats.vision(game)
    if command == "tp":
        return dev_cheats.teleport(game, args)
    if command == "amulet":
        return dev_cheats.give_amulet(game, args)
    if command == "ending":
        return dev_cheats.ending(game)
    if command == "seed":
        return f"Seed: {getattr(game, 'seed', '?')} · {getattr(game, 'floor', '?')}. szint"
    if command == "set":
        if len(args) < 2 or args[0].lower() not in SET_FIELDS:
            return "Használat: set <hp|stamina|xp|gold|level> <érték>"
        field_name = args[0].lower()
        try:
            value = int(args[1])
        except ValueError:
            return f"Nem szám: {args[1]}"
        if field_name == "hp":
            player.hp = max(0, min(player.max_hp, value))
            return f"HP: {player.hp}/{player.max_hp}"
        if field_name == "stamina":
            player.stamina = float(max(0, min(player.max_stamina, value)))
            return f"Stamina: {int(player.stamina)}/{player.max_stamina}"
        if field_name == "xp":
            player.xp = max(0, value)
            return f"XP: {player.xp}"
        if field_name == "level":
            return dev_cheats.set_level(game, value)
        player.gold = max(0, value)
        return f"Arany: {player.gold}"
    if command == "goto":
        if getattr(game, "is_dojo_mode", False):
            blocker = getattr(game, "_dojo_block_transition", None)
            if callable(blocker):
                blocker()
            return "Dojo mód: nincs további szint."
        if not args or not args[0].isdigit():
            return "Használat: goto <1-27>"
        floor = max(1, min(27, int(args[0])))
        load = getattr(game, "load_floor", None)
        if not callable(load):
            return "A szintváltás itt nem érhető el."
        load(floor)
        return f"Ugrás: {floor}. szint"
    return f"Ismeretlen parancs: {command} (help)"
