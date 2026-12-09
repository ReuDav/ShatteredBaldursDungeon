"""Global, platform independent configuration constants."""

from __future__ import annotations

GAME_TITLE = "Shattered Baldurs' Dungeon"

# Native window.  The renderer letterboxes a fixed logical surface so the
# layout is identical on Linux and Windows at any window size.
WINDOW_W = 1280
WINDOW_H = 720
LOGICAL_W = 1280
LOGICAL_H = 720
VIEW_W = 1280
VIEW_H = 552          # world viewport (above the HUD bar)
HUD_H = LOGICAL_H - VIEW_H
FPS = 60

TILE = 32

# Rules toggles exposed in the debug/rules overlay.
DEFAULT_RULES = {
    "attack_mode": "thac0",   # "thac0" (AD&D 2e, lower AC is better) or "ascending"
    "crit_multiplier": 2,     # critical hits roll the damage dice twice
    "nat20_auto_hit": True,
    "nat1_auto_miss": True,
}

# Key bindings (kept in one place so remapping/README stay in sync).
KEYS = {
    "up": ("w", "up"),
    "down": ("s", "down"),
    "left": ("a", "left"),
    "right": ("d", "right"),
    "pause": ("space",),
    "inventory": ("i",),
    "log_filter": ("l",),
    "swap_weapon": ("q",),
    "interact": ("e",),
    "help": ("f1",),
}

FONT_CANDIDATES = ("georgia", "palatino", "timesnewroman", "dejavuserif", "liberationserif")
