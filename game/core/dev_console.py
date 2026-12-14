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
    item_display_name,
    item_name,
)

COMMANDS: tuple[str, ...] = ("add", "remove", "set", "goto", "godmode", "clear",
                             "help")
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
    def submit(self, game) -> None:
        line = self.buffer.strip()
        self.buffer = ""
        self.history_index = -1
        if not line:
            return
        if not self.history or self.history[-1] != line:
            self.history.append(line)
            del self.history[:-20]
        self.say("> " + line)
        answer = run_command(game, line)
        if answer:
            for row in answer.splitlines():
                self.say(row)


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
            "add <tárgy> [db] - tárgy hozzáadása",
            "remove <tárgy> [db] - tárgy elvétele",
            "set <hp|stamina|xp|gold> <érték>",
            "goto <1-26> - ugrás szintre",
            "godmode - Isten mód ki/be",
            "clear - a fül törlése",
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
            return f"Hozzáadva: {label} x{count} (nálad: {player.item_count(key)})"
        if not player.remove_item(key, count):
            return f"Nincs elég: {label} (nálad: {player.item_count(key)})"
        return f"Elvéve: {label} x{count} (nálad: {player.item_count(key)})"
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
        if not args or not args[0].isdigit():
            return "Használat: goto <1-26>"
        floor = max(1, min(26, int(args[0])))
        load = getattr(game, "load_floor", None)
        if not callable(load):
            return "A szintváltás itt nem érhető el."
        load(floor)
        return f"Ugrás: {floor}. szint"
    return f"Ismeretlen parancs: {command} (help)"
