"""Developer command tab: the ``0`` key opens a small console at the bottom.

The tab is a tester tool, not a game feature: it edits the running hero,
teleports between floors and toggles God Mode.  The drawing lives in the HUD;
this module only keeps the typed line, the history, the completion list and
the command execution, so the logic runs and tests without pygame.

Commands
--------
    add <item> [count]
    remove <item> [count]
    set <hp | stamina | xp | gold> <value>
    goto <1-26>
    godmode
    experienced
    clear
    help
"""

from __future__ import annotations

from dataclasses import dataclass, field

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

COMMANDS: tuple[str, ...] = ("add", "remove", "set", "goto", "godmode",
                             "dm", "experienced", "nocooldown",
                             "cooldown_off", "cooldown_on", "clear", "help")
SET_FIELDS: tuple[str, ...] = ("hp", "stamina", "xp", "gold")
MAX_LINES = 6


def item_keys() -> list[str]:
    """Every base item key, in a stable order."""
    return (list(WEAPONS) + list(ARMORS) + list(SHIELDS)
            + list(CONSUMABLES) + list(KEYS))


def item_names(player=None) -> list[str]:
    """Player-facing names for the completion list and the commands."""
    names: list[str] = []
    for key in item_keys():
        name = item_name(key)
        if name not in names:
            names.append(name)
        if player is not None:
            shown = item_display_name(key, player)
            if shown not in names:
                names.append(shown)
    return names


def item_choices(player=None) -> list[str]:
    """Keys and names together, for the completion list."""
    choices = item_keys()
    for name in item_names(player):
        if name not in choices:
            choices.append(name)
    return choices


def resolve_item(name: str, player=None) -> str | None:
    """Find an item key from a key, an exact name or a unique name prefix."""
    text = str(name or "").strip()
    if not text:
        return None
    lowered = text.lower()
    keys = item_keys()
    if text in keys:
        return text
    if lowered in keys:
        return lowered
    pairs: list[tuple[str, str]] = [(key.lower(), key) for key in keys]
    for key in keys:
        pairs.append((item_name(key).lower(), key))
        if player is not None:
            pairs.append((item_display_name(key, player).lower(), key))
    for label, key in pairs:
        if label == lowered:
            return key
    matches = [key for label, key in pairs if label.startswith(lowered)]
    unique = list(dict.fromkeys(matches))
    return unique[0] if len(unique) == 1 else None


@dataclass
class DevConsole:
    """Typed line, history and the last answers of the command tab."""

    buffer: str = ""
    history: list[str] = field(default_factory=list)
    output: list[str] = field(default_factory=list)
    history_index: int = -1

    # --- editing ---------------------------------------------------------
    def type_char(self, char: str) -> None:
        if char and char.isprintable() and len(self.buffer) < 96:
            self.buffer += char

    def backspace(self) -> None:
        self.buffer = self.buffer[:-1]

    def previous(self) -> None:
        if not self.history:
            return
        self.history_index = max(0, self.history_index - 1)
        self.buffer = self.history[self.history_index]

    def next_history(self) -> None:
        if not self.history:
            return
        self.history_index = min(len(self.history), self.history_index + 1)
        self.buffer = ("" if self.history_index >= len(self.history)
                       else self.history[self.history_index])

    def say(self, text: str) -> None:
        self.output.append(str(text))
        del self.output[:-MAX_LINES]

    # --- IntelliSense ----------------------------------------------------
    def suggestions(self, player=None) -> list[str]:
        """Completions for the word (or name) the caret is on."""
        text = self.buffer
        if not text.strip():
            return list(COMMANDS)
        head, _, word = text.rpartition(" ")
        lowered = word.lower()
        if not head.strip():
            return [cmd for cmd in COMMANDS if cmd.startswith(lowered)]
        command = head.strip().split()[0].lower()
        if command in ("add", "remove"):
            names = [name for name in item_choices(player)
                     if name.lower().startswith(lowered)]
            return names
        if command == "set":
            return [name for name in SET_FIELDS if name.startswith(lowered)]
        if command == "goto":
            return [floor for floor in ("1", "5", "10", "16", "21", "26")
                    if floor.startswith(lowered)]
        return []

    def complete(self, player=None) -> None:
        """Tab: fill in the first match, or the common start of all matches."""
        choices = self.suggestions(player)
        if not choices:
            return
        head, sep, word = self.buffer.rpartition(" ")
        prefix = head + sep
        lowered = word.lower()
        if len(choices) == 1:
            choice = choices[0]
        else:
            choice = choices[0]
            for other in choices[1:]:
                cut = 0
                while (cut < len(choice) and cut < len(other)
                       and choice[cut].lower() == other[cut].lower()):
                    cut += 1
                choice = choice[:cut]
        if choice.lower() == lowered:
            choice = choices[0]
        self.buffer = prefix + choice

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
            for row in answer.splitlines():
                self.say(row)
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
        return "\n".join((
            "add <tárgy> [db] - hozzáadás",
            "remove <tárgy> [db] - elvétel",
            "set <hp|stamina|xp|gold> <érték>",
            "goto <1-26> - ugrás szintre",
            "godmode - Isten mód ki/be",
            "dm300 phase - DM-300 következő fázis (15. szint)",
            "dm300 crystal - aktív kristály elpusztítása",
            "dm300 kill - DM-300 legyőzése (dm kill)",
            "experienced - minden tárgy azonosítása",
            "nocooldown - Nincs cooldown (Képességek) ki/be",
            "cooldown_off - cooldown kikapcsolása (nincs cooldown)",
            "cooldown_on - cooldown visszakapcsolása",
            "clear - fül törlése",
        ))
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
        key = resolve_item(" ".join(args), player)
        if key is None:
            return f"Ismeretlen tárgy: {' '.join(args)}"
        label = item_display_name(key, player)
        if command == "add":
            player.add_item(key, count)
            return f"Hozzáadva: {label} x{count} ({player.item_count(key)})"
        if not player.remove_item(key, count):
            return f"Nincs elég: {label} ({player.item_count(key)})"
        return f"Elvéve: {label} x{count} ({player.item_count(key)})"
    if command == "set":
        if len(args) < 2 or args[0].lower() not in SET_FIELDS:
            return "Használat: set <hp|stamina|xp|gold> <érték>"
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
        player.gold = max(0, value)
        return f"Arany: {player.gold}"
    if command == "goto":
        if getattr(game, "is_dojo_mode", False):
            blocker = getattr(game, "_dojo_block_transition", None)
            if callable(blocker):
                blocker()
            return "Dojo mód: nincs további szint."
        if not args or not args[0].isdigit():
            return "Használat: goto <1-26>"
        floor = max(1, min(26, int(args[0])))
        load = getattr(game, "load_floor", None)
        if not callable(load):
            return "A szintváltás itt nem érhető el."
        load(floor)
        return f"Ugrás: {floor}. szint"
    return f"Ismeretlen parancs: {command} (help)"
