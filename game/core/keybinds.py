"""Rebindable keyboard controls, persisted with the other settings.

One action can be bound to one key.  The settings screen edits this mapping and
``Game`` asks it for every gameplay key, so remapping never requires touching
the input code.
"""

from __future__ import annotations

import pygame

ACTION_DEFS: tuple[tuple[str, str, int], ...] = (
    ("move_up", "Mozgás fel", pygame.K_w),
    ("move_down", "Mozgás le", pygame.K_s),
    ("move_left", "Mozgás balra", pygame.K_a),
    ("move_right", "Mozgás jobbra", pygame.K_d),
    ("sprint", "Futás (tartva)", pygame.K_LSHIFT),
    ("pause", "Aktív szünet", pygame.K_SPACE),
    ("interact", "Ajtó nyitása, csukása / interakció", pygame.K_LCTRL),
    ("bolt_door", "Ajtó bereteszelése / kinyitása", pygame.K_b),
    ("search", "Keresés (rejtett ajtók, csapdák)", pygame.K_r),
    ("pickup_dropped", "Eldobott tárgy felvétele", pygame.K_f),
    ("drop_item", "Tárgy eldobása (hátizsák)", pygame.K_g),
    ("throw_item", "Ártalmas ital eldobása", pygame.K_t),
    ("attack", "Alap támadás", pygame.K_1),
    ("ability_1", "Képesség 1", pygame.K_2),
    ("ability_2", "Képesség 2", pygame.K_3),
    ("item_heal", "Gyógyital", pygame.K_4),
    ("ability_3", "Képesség 3", pygame.K_5),
    ("item_holy", "Szentelt víz", pygame.K_6),
    ("item_antidote", "Ellenméreg ital", pygame.K_7),
    ("camera_left", "Nézet forgatása balra (tartva)", pygame.K_q),
    ("camera_right", "Nézet forgatása jobbra (tartva)", pygame.K_e),
    ("camera_zoom_in", "Kamera közelebb", pygame.K_PAGEUP),
    ("camera_zoom_out", "Kamera távolabb", pygame.K_PAGEDOWN),
    ("camera_mode", "Kamera: követő / belső / szabad", pygame.K_v),
    ("inventory", "Hátizsák", pygame.K_i),
    ("talents", "Képességfa", pygame.K_k),
    ("almanac", "Almanach", pygame.K_j),
    ("log_filter", "Naplószűrő", pygame.K_l),
    ("help", "Súgó", pygame.K_F1),
    ("menu", "Játékmenü / vissza", pygame.K_ESCAPE),
)

DEFAULT_BINDINGS: dict[str, int] = {action: key for action, _label, key in ACTION_DEFS}
ACTION_LABELS: dict[str, str] = {action: label for action, label, _key in ACTION_DEFS}

# Slots shown in the settings screen (all actions, grouped for collapsible
# scrolling sections in both the main menu and the in-game keybind panel).
SETTINGS_ACTIONS: tuple[str, ...] = tuple(DEFAULT_BINDINGS)
KEY_SECTIONS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("movement", "Mozgás és szünet",
     ("move_up", "move_down", "move_left", "move_right", "sprint", "pause")),
    ("combat", "Harc és képességek",
     ("interact", "bolt_door", "search", "pickup_dropped", "drop_item", "throw_item", "attack",
      "ability_1", "ability_2", "item_heal", "ability_3", "item_holy",
      "item_antidote")),
    ("camera", "Kamera",
     ("camera_left", "camera_right", "camera_zoom_in", "camera_zoom_out",
      "camera_mode")),
    ("system", "Rendszer és napló",
     ("inventory", "talents", "almanac", "log_filter", "help", "menu")),
)


# Sprint and the door are *meant* to live on a modifier, so they are exempt from
# the modifier ban below; every other action still refuses one.
MODIFIER_ACTIONS = frozenset({"sprint", "interact"})

CTRL_KEYS = frozenset({pygame.K_LCTRL, pygame.K_RCTRL})

#: Settings of 1.12.1 and before keep their keys in the old layout: E and Q worked
#: the doors, comma and full stop turned the view.
LAYOUT = 2
_OLD_KEYS = {"interact": pygame.K_e, "bolt_door": pygame.K_q,
             "camera_left": pygame.K_COMMA, "camera_right": pygame.K_PERIOD}
_SPARE_KEYS = (pygame.K_b, pygame.K_h, pygame.K_o, pygame.K_x, pygame.K_z, pygame.K_u)

# Modifier keys cannot act as a standalone action key: a capture that ends on
# Shift/Ctrl/Alt would silently break the action.
MODIFIER_KEYS = frozenset({
    pygame.K_LSHIFT, pygame.K_RSHIFT,
    pygame.K_LCTRL, pygame.K_RCTRL,
    pygame.K_LALT, pygame.K_RALT,
    pygame.K_LSUPER, pygame.K_RSUPER,
    pygame.K_CAPSLOCK, pygame.K_NUMLOCK, pygame.K_SCROLLOCK,
})


def is_modifier(key: int | None) -> bool:
    return key is not None and int(key) in MODIFIER_KEYS


def key_name(key: int | None) -> str:
    if key is None:
        return "—"
    if key in CTRL_KEYS:
        return "Ctrl"
    try:
        name = pygame.key.name(int(key))
    except Exception:  # pragma: no cover - defensive
        return "?"
    return name.upper() if len(name) == 1 else name.title()


class Keybinds:
    def __init__(self, mapping: dict[str, int] | None = None) -> None:
        self.map: dict[str, int] = dict(DEFAULT_BINDINGS)
        if mapping:
            for action, key in mapping.items():
                if action in self.map:
                    try:
                        value = int(key)
                    except (TypeError, ValueError):
                        continue
                    if value in MODIFIER_KEYS and action not in MODIFIER_ACTIONS:
                        continue  # keep the default instead of a dead binding
                    self.map[action] = value
        self._repair_duplicate_keys()

    def _repair_duplicate_keys(self) -> None:
        """Resolve duplicate keys from older or hand-edited saved bindings.

        The action whose default owns a key keeps it; the other owners return
        to their defaults.  Valid swaps have no duplicates and stay untouched.
        A reset can collide with another custom binding, so repeat until every
        key has one owner.
        """
        while True:
            owners: dict[int, list[str]] = {}
            for action, key in self.map.items():
                owners.setdefault(key, []).append(action)
            conflicts = {key: actions for key, actions in owners.items()
                         if len(actions) > 1}
            if not conflicts:
                return
            for key, actions in conflicts.items():
                keeper = next((action for action in actions
                               if DEFAULT_BINDINGS[action] == key), actions[0])
                for action in actions:
                    if action != keeper:
                        self.map[action] = DEFAULT_BINDINGS[action]

    def key(self, action: str) -> int | None:
        return self.map.get(action)

    def owner_of(self, key: int, exclude: str | None = None) -> str | None:
        """Return the other action currently bound to ``key`` (conflict)."""
        for action, current in self.map.items():
            if action != exclude and current == key:
                return action
        return None

    def swap_preview(self, action: str, key: int) -> tuple[str | None, int | None]:
        """Preview the conflict swap: (other_action, its_new_key)."""
        other = self.owner_of(key, exclude=action)
        if other is None:
            return None, None
        return other, self.map.get(action)

    def matches(self, action: str, key: int) -> bool:
        return self.map.get(action) == key

    def assign(self, action: str, key: int) -> bool:
        """Bind ``action`` to ``key``, swapping with any action already using it.

        Modifier-only keys are rejected so an action never becomes unusable.
        """
        if action not in self.map:
            return False
        if is_modifier(key) and action not in MODIFIER_ACTIONS:
            return False
        for other, current in list(self.map.items()):
            if other != action and current == key:
                self.map[other] = self.map.get(action, key)
        self.map[action] = key
        return True

    def reset(self) -> None:
        self.map = dict(DEFAULT_BINDINGS)

    def to_dict(self) -> dict[str, int]:
        return dict(self.map)

    @classmethod
    def from_settings(cls, settings: dict) -> "Keybinds":
        raw = settings.get("keybinds") if isinstance(settings, dict) else None
        if not isinstance(raw, dict):
            return cls()
        return cls(raw if settings.get("keys_layout") == LAYOUT else cls._from_old_layout(raw))

    @staticmethod
    def _from_old_layout(raw: dict) -> dict:
        """Move the four keys that nobody changed; whatever the player chose stays."""
        new = dict(raw)
        moved = [action for action, key in _OLD_KEYS.items() if raw.get(action, key) == key]
        taken = {key for action, key in raw.items() if action not in moved}
        for action in moved:
            key = DEFAULT_BINDINGS[action]
            if key in taken:
                spare = tuple(CTRL_KEYS) if action == "interact" else _SPARE_KEYS
                key = next((k for k in (*spare, _OLD_KEYS[action]) if k not in taken), _OLD_KEYS[action])
            new[action] = key
            taken.add(key)
        return new

    def describe(self, action: str) -> str:
        return key_name(self.map.get(action))
