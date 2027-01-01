"""Encrypted save slots (``saves/slot<N>.sav``).

The payload is still the same line oriented text, but it never touches the
disk in the clear.  A save file is an authenticated container::

    SBDSAV=2
    SLOT=1
    NONCE=<32 hex characters>
    BODY=<base64 ciphertext>
    MAC=<hex HMAC-SHA256>

* The keys are derived per slot (and per file nonce) with HMAC-SHA256 from
  the game's master key, so two slots never share a keystream, and a file
  copied to another slot stops validating.  There is no user password to
  stretch, so no password-hashing step is involved.
* The body is XORed with an HMAC-SHA256 counter-mode keystream and signed with
  a separate MAC key over the header, the nonce and the ciphertext, so any
  hand edit, truncation or bit flip fails the signature before decryption.
* Only this module can unpack a slot: the master key material lives in the
  game, and ``read_save`` is the single entry point that decrypts and parses.

A file that fails the signature or the parser is treated as corrupt: it is
deleted and a readable Hungarian notice is queued for the UI
(``take_save_notices``).  The payload parser still ignores blank lines and
``#`` comments, validates every required field and reports a readable error
instead of crashing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import math
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from game.config import TILE
from game.core import amulet, jewels
from game.core.dice_and_rules import BASE_AC, STAT_KEYS
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.core.status import make_effect
from game.data.wands import is_wand, split_charge, with_charge
from game.data import crown
from game.data.classes import HERO_CLASSES, SUBCLASSES, base_class_key, hero_class
from game.data.items import (
    CONSUMABLES,
    ARMORS,
    LEGACY_PROFICIENCY_KEYS,
    REFUNDED_PROFICIENCY_KEYS,
    PROFICIENCY_MAX,
    PROFICIENCY_NAMES,
    SHIELDS,
    WEAPONS,
    curse_level,
    enchantment_of,
    find_item,
    split_upgrade,
    upgraded_key,
    with_curse,
    with_tag,
)
from game.data.jewelry import FIELDS, modern_key, slot_fits
from game.paths import save_dir

#: Optional lines for worn jewellery -> player field, and field -> slot.
JEWEL_LINES = {slot.upper(): name for slot, name in FIELDS.items()}
JEWEL_SLOTS = {name: slot for slot, name in FIELDS.items()}
#: What the weapon line says of a hero who fights with his fists.
BARE_HANDS = "fists"

#: Version of the line oriented payload (unchanged, so the parser stays the
#: same for in-memory round trips).
SAVE_VERSION = 1
#: Version of the encrypted container written to ``slot<N>.sav``.
SAVE_FILE_VERSION = 2
_SAVE_MAGIC = "SBDSAV"
_SAVE_SUFFIX = ".sav"
#: Key material for the slot key derivation.  It never leaves the game, which
#: is what makes a save unreadable (and unforgeable) outside the load path.
_MASTER_KEY = b"ShatteredBaldursDungeon::save::v2::<do-not-share>"


def _preserve_enchant(source_key: str, normalised: str) -> str:
    """Re-attach the enchantment and curse suffixes stripped by ``upgraded_key``."""
    if is_wand(source_key):             # keeps its rolled recharge time
        return with_charge(normalised, split_charge(source_key)[1])
    enchant = enchantment_of(source_key)
    result = f"{normalised}~{enchant.key}" if enchant is not None else normalised
    curse = curse_level(source_key)
    return with_tag(with_curse(result, curse) if curse else result, source_key)


def _floor_list(floors: dict[str, int]) -> str:
    return ",".join(f"{key}:{int(floor)}" for key, floor in sorted(floors.items()))


def _read_floors(text: str) -> dict[str, int]:
    """``dagger:1,club:3``; anything that is no known item is skipped."""
    found = {}
    for chunk in text.split(","):
        key, mark, floor = chunk.strip().partition(":")
        if not mark or not floor.isdigit():
            continue
        try:
            find_item(key)
        except KeyError:
            continue
        found[key] = max(1, min(amulet.HALL, int(floor)))
    return found


REQUIRED_FIELDS = (
    "VERSION", "SEED", "DUNGEON_LEVEL", "CLASS", "LEVEL", "HP", "MAX_HP",
    "POS_X", "POS_Y",
)


class SaveError(ValueError):
    """A save file is missing, unreadable or invalid."""


class SaveIntegrityError(SaveError):
    """The container signature failed: the file was damaged or hand-edited."""


# ---------------------------------------------------------------------------
# Sealing: slot key derivation, keystream, signature
# ---------------------------------------------------------------------------

def _derive_keys(slot: int, nonce: bytes) -> tuple[bytes, bytes]:
    """Return ``(encryption_key, mac_key)`` for one slot and file nonce.

    The master key is already the only secret, so one HMAC-SHA256 step per key
    is enough: there is no user password to stretch.  The slot and the file
    nonce keep every slot and every write on its own key, and the two labels
    keep the keystream and the signature on separate keys.
    """
    context = f"sbd-save-slot:{int(slot)}:".encode("ascii") + nonce
    enc_key = hmac.new(_MASTER_KEY, b"enc|" + context, hashlib.sha256).digest()
    mac_key = hmac.new(_MASTER_KEY, b"mac|" + context, hashlib.sha256).digest()
    return enc_key, mac_key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    """HMAC-SHA256 in counter mode: a distinct keystream for every file."""
    chunks = bytearray()
    counter = 0
    while len(chunks) < length:
        chunks += hmac.new(key, nonce + counter.to_bytes(8, "big"),
                           hashlib.sha256).digest()
        counter += 1
    return bytes(chunks[:length])


def _xor(data: bytes, stream: bytes) -> bytes:
    return bytes(left ^ right for left, right in zip(data, stream))


def _signature(mac_key: bytes, slot: int, nonce: bytes, body: bytes) -> str:
    message = (f"{_SAVE_MAGIC}{SAVE_FILE_VERSION}|{int(slot)}|".encode("ascii")
               + nonce + body)
    return hmac.new(mac_key, message, hashlib.sha256).hexdigest()


def _seal(slot: int, payload: str) -> str:
    """Wrap a plaintext payload into the authenticated slot container."""
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(slot, nonce)
    raw = payload.encode("utf-8")
    body = _xor(raw, _keystream(enc_key, nonce, len(raw)))
    return "\n".join((
        "# Shattered Baldurs' Dungeon - titkosított mentés "
        "(slot-kulcs + HMAC-SHA256 aláírás)",
        f"{_SAVE_MAGIC}={SAVE_FILE_VERSION}",
        f"SLOT={int(slot)}",
        f"NONCE={nonce.hex()}",
        f"BODY={base64.b64encode(body).decode('ascii')}",
        f"MAC={_signature(mac_key, slot, nonce, body)}",
    )) + "\n"


def _unseal(text: str, source: str = "") -> tuple[int, str]:
    """Verify and decrypt a container; return ``(slot, plaintext payload)``."""
    prefix = f"{source}: " if source else ""
    header: dict[str, str] = {}
    for line in text.lstrip("\ufeff").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            raise SaveIntegrityError(prefix + "sérült mentésfájl (ismeretlen sor).")
        key, _, value = stripped.partition("=")
        header[key.strip().upper()] = value.strip()
    missing = [key for key in (_SAVE_MAGIC, "SLOT", "NONCE", "BODY", "MAC")
               if key not in header]
    if missing:
        raise SaveIntegrityError(
            prefix + "sérült mentésfájl, hiányzó fejléc: " + ", ".join(missing))
    try:
        version = int(header[_SAVE_MAGIC])
    except ValueError as exc:
        raise SaveIntegrityError(prefix + "ismeretlen mentésformátum.") from exc
    if version != SAVE_FILE_VERSION:
        raise SaveIntegrityError(
            prefix + f"nem támogatott mentésformátum: {version}")
    try:
        slot = int(header["SLOT"])
        nonce = bytes.fromhex(header["NONCE"])
        body = base64.b64decode(header["BODY"], validate=True)
    except (ValueError, TypeError) as exc:
        raise SaveIntegrityError(prefix + "sérült mentésfájl (olvashatatlan fejléc).") from exc
    if not 1 <= slot <= 99 or len(nonce) != 16:
        raise SaveIntegrityError(prefix + "sérült mentésfájl (érvénytelen slot vagy nonce).")
    enc_key, mac_key = _derive_keys(slot, nonce)
    expected = _signature(mac_key, slot, nonce, body)
    if not hmac.compare_digest(expected, header["MAC"].lower()):
        raise SaveIntegrityError(
            prefix + "a mentés aláírása nem egyezik: a fájlt módosították vagy megsérült.")
    raw = _xor(body, _keystream(enc_key, nonce, len(body)))
    try:
        return slot, raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SaveIntegrityError(prefix + "sérült mentésfájl (hibás tartalom).") from exc


# ---------------------------------------------------------------------------
# Corrupt-file reporting
# ---------------------------------------------------------------------------

_save_notices: list[str] = []
_legacy_checked: set[str] = set()


def take_save_notices() -> list[str]:
    """Return (and clear) the messages the UI still has to show."""
    global _save_notices
    notices, _save_notices = _save_notices, []
    return notices


def _purge(path: Path, reason: str) -> None:
    """Delete one corrupt/tampered save file and queue a clear notice."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        _save_notices.append(
            f"{path.name}: sérült mentés, nem törölhető ({reason}).")
        return
    _save_notices.append(
        f"{path.name}: sérült mentés - a rendszer törölte ({reason}).")


def save_block_reason(game) -> str | None:
    """Why this game may not be saved right now (``None`` when it may)."""
    if getattr(game, "is_dojo_mode", False):
        return "Dojo mód: a kampány mentése tiltott."
    player = getattr(game, "player", None)
    if player is None or getattr(game, "level", None) is None:
        return "Nincs aktív játék."
    state = str(getattr(game, "state", "playing"))
    if state in ("dead", "victory", "escaped", "ending", "crowned"):
        return "Játék vége: 0 HP-n nem menthetsz."
    if not bool(getattr(player, "alive", True)):
        return "Hős halott: 0 HP-n nem menthetsz."
    try:
        hp = int(getattr(player, "hp", 0))
    except (TypeError, ValueError):
        hp = 0
    if hp <= 0:
        return f"0 HP (HP: {hp}) - előbb gyógyíts."
    return None


def _migrate_legacy_slots(base: Path) -> None:
    """Import old plain ``slot_N.txt`` saves into sealed ``slotN.sav`` files."""
    marker = str(base.resolve())
    if marker in _legacy_checked:
        return
    _legacy_checked.add(marker)
    for legacy in sorted(base.glob("slot_*.txt")):
        try:
            slot = int(legacy.stem.split("_", 1)[1])
        except (IndexError, ValueError):
            continue
        target = base / f"slot{slot}{_SAVE_SUFFIX}"
        if target.exists():
            continue
        try:
            text = legacy.read_text(encoding="utf-8", errors="replace")
            parse_save(text, source=legacy.name)
        except (OSError, SaveError) as exc:
            _purge(legacy, str(exc))
            continue
        try:
            target.write_text(_seal(slot, text), encoding="utf-8")
        except OSError:
            continue
        legacy.unlink(missing_ok=True)
        _save_notices.append(
            f"Régi mentés átmozgatva: {legacy.name} -> {target.name}.")


@dataclass
class SaveData:
    version: int
    saved_at: str
    seed: int
    floor: int
    zone_name: str
    hero_class: str
    class_name: str
    name: str
    level: int
    xp: int
    hp: int
    max_hp: int
    thac0: int
    base_ac: int
    misc_ac: int
    pos: tuple[float, float, float]
    stats: dict[str, int]
    effects: dict[str, float]
    items: dict[str, int]
    weapons: list[str]
    equipped_weapon: str
    equipped_armor: str
    equipped_shield: str | None
    gold: int
    elapsed: float
    hunger: float = 0.0
    stamina: float = 50.0
    max_stamina: int = 50
    keys: tuple[int, ...] = ()
    final_boss_defeated: bool = False
    weapon_upgrades: dict[str, int] = field(default_factory=dict)
    floor_states: dict[int, dict] = field(default_factory=dict)
    identified_potions: tuple[str, ...] = ()
    identified_scrolls: tuple[str, ...] = ()
    known_gear: tuple[str, ...] = ()
    equipped_gear_seen: tuple[str, ...] = ()
    identified_gear: tuple[str, ...] = ()
    found_on: dict[str, int] = field(default_factory=dict)
    learnt_on: dict[str, int] = field(default_factory=dict)
    almanac_done: tuple[str, ...] = ()
    gear_walk: dict[str, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    equipped_helm: str | None = None
    # Dew Vial fill (0..20) and whether the carried Ankh is blessed.
    dew_charge: int = 0
    ankh_blessed: int = 0        # number of blessed Ankhs in the stack
    # Tengu-mask Harcos path: unspent proficiency points and category levels.
    proficiency_points: int = 0
    weapon_proficiency: dict[str, int] = field(default_factory=dict)
    # Skill tree ranks, chests with hidden rations, shield points, quick bar.
    talents: dict[str, int] = field(default_factory=dict)
    talent_bonus: dict[int, int] = field(default_factory=dict)
    demon_spawners: tuple[int, ...] = ()
    ascent: str = ""
    jewels: dict[str, str] = field(default_factory=dict)
    ration_stock: int = 0
    crown_power: str = ""
    goo_map: str = ""
    barrier: int = 0
    quick_slots: tuple[str, ...] = ()
    wand_charge: dict[str, float] = field(default_factory=dict)
    brewed_healing: int = 0
    # Total enemies defeated in the run (kept in sync with the HUD).
    kills: int = 0
    # Per-floor paused buffs/debuffs: floor -> key -> effect fields.
    floor_effects: dict[int, dict[str, dict]] = field(default_factory=dict)


@dataclass
class SaveMeta:
    path: Path
    slot_name: str
    saved_at: str = ""
    hero_class: str = "harcos"
    class_name: str = "?"
    level: int = 1
    hp: int = 0
    max_hp: int = 0
    floor: int = 1
    zone_name: str = ""
    valid: bool = True
    error: str = ""
    mtime: float = 0.0
    items: dict[str, int] = field(default_factory=dict)
    weapons: list[str] = field(default_factory=list)
    upgrades: dict[str, int] = field(default_factory=dict)
    hunger: float = 0.0


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def serialize_game(game) -> str:
    player = game.player
    cls = hero_class(getattr(player, "hero_class", None))
    level = game.level
    effects = ";".join(
        f"{key}:{effect.remaining:.2f}"
        for key, effect in sorted(player.statuses.effects.items())
    )
    lines = [
        "# Shattered Baldurs' Dungeon - mentés tartalma (titkosított konténerben)",
        "# A # kezdetű sorok és az üres sorok megjegyzések.",
        f"VERSION={SAVE_VERSION}",
        f"SAVED_AT={datetime.now().isoformat(timespec='seconds')}",
        f"SEED={game.seed}",
        f"DUNGEON_LEVEL={level.floor}",
        f"ZONE_NAME={level.zone.name}",
        f"CLASS={cls.key}",
        f"CLASS_NAME={cls.name}",
        f"NAME={player.name}",
        f"LEVEL={player.level}",
        f"XP={player.xp}",
        f"KILLS={int(getattr(player, 'total_kills', 0))}",
        f"HP={player.hp}",
        f"MAX_HP={player.max_hp}",
        f"THAC0={player.thac0}",
        f"BASE_AC={BASE_AC}",
        f"MISC_AC={player.misc_ac}",
        f"GOLD={player.gold}",
        f"ELAPSED={game.elapsed:.2f}",
        f"HUNGER={float(getattr(player, 'hunger', 0.0)):.2f}",
        f"STAMINA={float(getattr(player, 'stamina', 0.0)):.2f}",
        f"MAX_STAMINA={int(getattr(player, 'max_stamina', 50))}",
        "KEYS=" + ",".join(str(int(floor)) for floor in
                           sorted(getattr(player, "keys", set()))),
        f"FINAL_BOSS_DEFEATED={1 if getattr(game, 'final_boss_defeated', False) else 0}",
        f"DEW_CHARGE={max(0, min(20, int(getattr(player, 'dew_charge', 0))))}",
        f"ANKH_BLESSED={int(getattr(player, 'blessed_ankhs', 0))}",
        "IDENTIFIED_POTIONS=" + ",".join(
            sorted(getattr(player, "identified_potions", set()))),
        "IDENTIFIED_SCROLLS=" + ",".join(
            sorted(getattr(player, "identified_scrolls", set()))),
        "GEAR_KNOWN=" + ",".join(sorted(getattr(player, "known_gear", set()))),
        "GEAR_SEEN=" + ",".join(sorted(getattr(player, "equipped_gear_seen", set()))),
        "GEAR_IDENTIFIED=" + ",".join(sorted(getattr(player, "identified_gear", set()))),
        "ALMANAC_FOUND=" + _floor_list(getattr(player, "found_on", {})),
        "ALMANAC_LEARNT=" + _floor_list(getattr(player, "learnt_on", {})),
        "ALMANAC_DONE=" + ",".join(sorted(getattr(player, "almanac_done", ()))),
        "GEAR_WALK=" + ",".join(
            f"{key}:{float(value):.1f}" for key, value in
            sorted((getattr(player, "gear_walk", {}) or {}).items())),
        f"PROFICIENCY_POINTS={int(getattr(player, 'proficiency_points', 0))}",
        "PROFICIENCY=" + ",".join(
            f"{cat}:{int(level)}" for cat, level in sorted(
                (getattr(player, "weapon_proficiency", {}) or {}).items())
            if int(level) > 0),
        "TALENTS=" + ",".join(
            f"{key}:{int(rank)}" for key, rank in sorted(
                (getattr(player, "talents", {}) or {}).items())),
        # Only in the saves of a hero with points from the command tab.
        *(["TALENT_BONUS=" + ",".join(f"{tier}:{count}" for tier, count in sorted(bonus.items()))]
          if (bonus := {tier: int(count) for tier, count in
                        (getattr(player, "bonus_points", {}) or {}).items() if count > 0}) else []),
        # Only once a demon spawner has fallen: the floors it hung on.
        *(["DEMON_SPAWNERS=" + ",".join(str(int(floor)) for floor in sorted(fallen))]
          if (fallen := getattr(player, "spawners_destroyed", None)) else []),
        # Only what is worn.
        *(f"{line}={worn}" for line, field in JEWEL_LINES.items()
          if (worn := getattr(player, field, None))),
        # Only while the amulet is being carried up.
        *([f"ASCENT={player.ascent.to_text()}"] if getattr(player, "ascent", None) else []),
        f"RATION_STOCK={int(getattr(player, 'ration_stock', 0))}",
        *([] if getattr(getattr(game, "generator", None), "old_goo_map", False) else ["GOO_MAP=2"]),
        *([f"CROWN={player.crown_power}"] if getattr(player, "crown_power", "") else []),
        f"BARRIER={int(getattr(player, 'barrier', 0))}",
        "QUICK_SLOTS=" + ",".join(getattr(player, "quick_slots", ())),
        f"BREWED_HEALING={int(getattr(player, 'brewed_healing', 0))}",
        # Seconds until each wand is ready again.
        "WAND_CHARGE=" + ",".join(
            f"{key}:{left:.1f}" for key, left in
            sorted((getattr(player, "wand_charge", {}) or {}).items()) if left > 0.0),
        f"POS_X={player.x:.2f}",
        f"POS_Y={player.y:.2f}",
        "POS_Z=0.00",
    ]
    for stat in STAT_KEYS:
        lines.append(f"{stat}={player.stats.get(stat, 10)}")
    lines.append(f"ACTIVE_EFFECTS={effects}")
    lines.append("FLOOR_EFFECTS=" + _encode_floor_effects(game))
    lines.append("WEAPONS=" + ",".join(player.weapons))
    upgrades = getattr(player, "weapon_upgrades", {}) or {}
    lines.append("WEAPON_UPGRADES=" + ",".join(
        f"{key}:{int(upgrades.get(key, 0))}" for key in player.weapons
    ))
    lines.append(f"EQUIPPED_WEAPON={player.weapon_key or BARE_HANDS}")
    lines.append(f"EQUIPPED_ARMOR={player.armor_key}")
    lines.append(f"EQUIPPED_HELM={getattr(player, 'helm_key', None) or ''}")
    lines.append(f"EQUIPPED_SHIELD={player.shield_key or ''}")
    for key in sorted(player.inventory):
        count = player.inventory[key]
        if count:
            lines.append(f"ITEM={key}|QTY={count}")
    # Persistent floor states: every visited floor keeps its dead monsters,
    # opened chests, emptied bone piles, looted ground items and spent traps, so
    # walking up and down the stairs can never respawn loot or monsters.
    for state in _floor_state_lines(game):
        lines.append(state)
    return "\n".join(lines) + "\n"


def _encode_floor_effects(game) -> str:
    """Serialize the paused buffs/debuffs of the floors the hero left."""
    store = getattr(game, "floor_effects", None) or {}
    current = game.level.floor if getattr(game, "level", None) is not None else None
    chunks: list[str] = []
    for floor in sorted(store):
        if floor == current:
            continue          # the live floor's effects travel in ACTIVE_EFFECTS
        for key, effect in sorted(store[floor].items()):
            chunks.append("@".join((
                str(int(floor)), key, f"{float(effect.remaining):.2f}",
                f"{float(effect.tick_timer):.2f}", str(int(effect.potency)),
                f"{float(effect.duration):.2f}", str(int(effect.ac_mod)),
                f"{float(effect.speed_mult):.3f}",
                "1" if effect.stunned else "0", str(int(effect.tick_damage)),
                f"{float(effect.tick_interval):.2f}",
            )))
    return "|".join(chunks)


def _decode_floor_effects(payload: str) -> dict[int, dict[str, dict]]:
    """Parse FLOOR_EFFECTS back into floor -> key -> saved fields."""
    table: dict[int, dict[str, dict]] = {}
    for chunk in str(payload or "").split("|"):
        parts = chunk.strip().split("@")
        if len(parts) < 3:
            continue
        try:
            floor = max(1, min(amulet.HALL, int(parts[0])))
            key = parts[1].strip()
            make_effect(key)
            info = {
                "remaining": max(0.05, float(parts[2])),
                "tick_timer": max(0.0, float(parts[3])) if len(parts) > 3 else 0.0,
                "potency": int(parts[4]) if len(parts) > 4 else 0,
                "duration": float(parts[5]) if len(parts) > 5 else 0.0,
                "ac_mod": int(parts[6]) if len(parts) > 6 else 0,
                "speed_mult": float(parts[7]) if len(parts) > 7 else 1.0,
                "stunned": parts[8] == "1" if len(parts) > 8 else False,
                "tick_damage": int(parts[9]) if len(parts) > 9 else 0,
                "tick_interval": float(parts[10]) if len(parts) > 10 else 1.0,
            }
        except (KeyError, TypeError, ValueError):
            continue
        table.setdefault(floor, {})[key] = info
    return table


def _clean(text: str) -> str:
    for char in ",;@:|~":
        text = str(text).replace(char, " ")
    return text.strip()[:60]


def _encode_floor_state(state: dict) -> str:
    dead = ",".join(str(uid) for uid in state.get("dead", ()))
    monsters = ",".join(
        f"{row[0]}:{row[1]}:{row[2]:.1f}:{row[3]:.1f}:{row[4]:.2f}:{row[5]:.2f}"
        + (f":{int(row[6])}" if len(row) > 6 else "")
        for row in state.get("monsters", ())
    )
    chests = ",".join(str(index) for index in state.get("chests", ()))
    piles = ",".join(str(index) for index in state.get("piles", ()))
    traps = ",".join(str(index) for index in state.get("traps", ()))
    trap_states = ",".join(f"{index}:{name}"
                           for index, name in state.get("trap_states", ()))
    items = ",".join(
        f"{row[0]}@{row[1]:.1f}@{row[2]:.1f}" + ("@1" if len(row) > 3 and row[3] else "")
        for row in state.get("items", ())
    )
    corpses = ",".join(
        f"{row[0]:.1f}@{row[1]:.1f}@{row[2]}@{row[3]:.2f}@{row[4]:.2f}@{_clean(row[5])}"
        + (f"@{int(row[6])}" if len(row) > 6 else "@0")
        + (f"@{int(row[7])}" if len(row) > 7 else "@-1")
        for row in state.get("corpses", ())
    )
    doors = ",".join(f"{int(tx)}:{int(ty)}"
                     for tx, ty in state.get("opened_doors", ()))
    backpacks = "|".join(
        f"{row[0]:.1f}@{row[1]:.1f}@{','.join(str(key) for key in row[2])}"
        for row in state.get("backpacks", ()) if len(row) >= 3
    )
    fields = (
        str(state.get("floor", 1)),
        "1" if state.get("exit_locked", False) else "0",
        "1" if state.get("boss_defeated", False) else "0",
        str(state.get("boss_hp", -1)),
        "1" if state.get("boss_alive", False) else "0",
        dead, monsters, chests, piles, traps, items, corpses, doors,
        "1" if state.get("well_used", False) else "0",
        ",".join(str(index) for index in state.get("shop_sold", ())),
        backpacks,
        trap_states,
        # Field 17: exact shelf burn/char state; older saves stop at index 16.
        ",".join(f"{int(bool(row[0]))}:{int(bool(row[1]))}:"
                 f"{float(row[2]) if len(row) > 2 else (5.0 if row[0] else 0.0)!r}"
                 for row in state.get("bookshelves", ())),
        # Field 18: vegetation burn/char/trampled flags (visual state).
        ",".join(f"{int(bool(row[0]))}:{int(bool(row[1]))}:"
                 f"{int(row[2]) if len(row) > 2 else 0}"
                 for row in state.get("vegetation", ())),
        # Field 19: player-sold shop resales (index@key@buyback@by_player@cursed);
        # older saves stop at index 18 and decode with an empty resale list.
        ",".join(
            f"{int(row[0])}@{row[1]}@{int(row[2])}@{1 if row[3] else 0}@{1 if row[4] else 0}"
            for row in state.get("shop_resales", ()) if len(row) >= 5),
        # Field 20: gnoll brutes in their bleeding second life.
        ",".join(str(int(uid)) for uid in state.get("raging", ())),
        # Field 21: walls DM-300 has knocked down for good.
        ",".join(f"{int(tx)}:{int(ty)}"
                 for tx, ty in state.get("destroyed_walls", ())),
        # Fields 22-23: furniture burnt away (tx:ty:ember) and grown grass.
        ",".join(f"{int(tx)}:{int(ty)}:{int(ember)}"
                 for tx, ty, ember in state.get("burned_decor", ())),
        ",".join(f"{int(tx)}:{int(ty)}" for tx, ty in state.get("grown", ())),
        # Fields 24-25: living plants and Lotuses.
        ",".join(f"{int(tx)}:{int(ty)}:{key}" for tx, ty, key in state.get("plants") or ()),
        ",".join(f"{int(tx)}:{int(ty)}:{int(level)}:{life:.1f}"
                 for tx, ty, level, life in state.get("lotuses", ())),
        # Field 26: how far Tengu's prison has changed.
        str(state.get("arena") or ""),
        # Field 27: doors the hero bolted, with the blows they still stand.
        ",".join(f"{int(tx)}:{int(ty)}:{int(left)}" for tx, ty, left in state.get("bolts", ())),
    )
    return "FLOOR_STATE=" + ";".join(fields)


def _floor_state_lines(game) -> list[str]:
    levels = getattr(game, "levels", None) or {}
    # A freshly loaded game may not have revisited every saved floor yet.
    # Keep those saved states; live level snapshots override stale copies.
    saved = getattr(game, "floor_states", None) or {}
    lines: list[str] = []
    for floor in sorted(set(saved) | set(levels)):
        state = saved.get(floor)
        if floor in levels:
            try:
                state = levels[floor].snapshot_state()
            except Exception:  # pragma: no cover - a broken level never blocks a save
                pass
        if state is not None:
            lines.append(_encode_floor_state(state))
    return lines


def _decode_floor_state(payload: str) -> dict | None:
    parts = payload.split(";")
    if len(parts) < 11:
        return None
    try:
        floor = max(1, min(amulet.HALL, int(parts[0])))
        exit_locked = parts[1] == "1"
        boss_defeated = parts[2] == "1"
        boss_hp = int(parts[3])
        boss_alive = parts[4] == "1"
        dead = [int(uid) for uid in parts[5].split(",") if uid]
        monsters = []
        for chunk in parts[6].split(","):
            if not chunk:
                continue
            fields = chunk.split(":")
            uid, hp, x, y, fx, fy = fields[:6]
            revive = int(fields[6]) if len(fields) > 6 and fields[6] else 0
            monsters.append((int(uid), int(hp), float(x), float(y),
                             float(fx), float(fy), revive))
        chests = [int(index) for index in parts[7].split(",") if index]
        piles = [int(index) for index in parts[8].split(",") if index]
        traps = [int(index) for index in parts[9].split(",") if index]
        items = []
        for chunk in parts[10].split(","):
            if not chunk or "@" not in chunk:
                continue
            fields = chunk.split("@")
            if len(fields) < 3:
                continue
            key = fields[0]
            find_item(key)
            dropped = 1 if len(fields) > 3 and fields[3] == "1" else 0
            items.append((key, float(fields[1]), float(fields[2]), dropped))
        corpses = []
        for chunk in (parts[11] if len(parts) > 11 else "").split(","):
            fields = chunk.split("@")
            if len(fields) < 6:
                continue
            revive = int(fields[6]) if len(fields) > 6 and fields[6] else 0
            uid = int(fields[7]) if len(fields) > 7 and fields[7] else -1
            corpses.append((float(fields[0]), float(fields[1]), fields[2],
                            float(fields[3]), float(fields[4]), fields[5], revive,
                            uid))
        opened_doors = []
        for chunk in (parts[12] if len(parts) > 12 else "").split(","):
            if ":" not in chunk:
                continue
            tx, ty = chunk.split(":", 1)
            opened_doors.append((int(tx), int(ty)))
        well_used = len(parts) > 13 and parts[13] == "1"
        shop_sold = [int(index) for index in (parts[14] if len(parts) > 14 else "").split(",") if index]
        trap_states = []
        for chunk in (parts[16] if len(parts) > 16 else "").split(","):
            if ":" not in chunk:
                continue
            index, _, name = chunk.partition(":")
            if name not in ("discovered", "triggered"):
                continue
            trap_states.append((int(index), name))
        bookshelves = []
        for chunk in (parts[17] if len(parts) > 17 else "").split(","):
            if not chunk:
                continue
            burning, charred, remaining = chunk.split(":")
            seconds = float(remaining)
            if not (0.0 <= seconds <= 5.0):
                raise ValueError("invalid shelf burn time")
            bookshelves.append((int(burning), int(charred), seconds))
        vegetation = []
        for chunk in (parts[18] if len(parts) > 18 else "").split(","):
            if not chunk:
                continue
            fields_v = chunk.split(":")
            vegetation.append((int(fields_v[0]), int(fields_v[1]),
                               int(fields_v[2]) if len(fields_v) > 2 else 0))
        shop_resales = []
        for chunk in (parts[19] if len(parts) > 19 else "").split(","):
            if not chunk or "@" not in chunk:
                continue
            fields_r = chunk.split("@")
            if len(fields_r) < 5:
                continue
            key = fields_r[1]
            find_item(key)
            shop_resales.append((
                int(fields_r[0]), key, int(fields_r[2]),
                1 if fields_r[3] == "1" else 0,
                1 if fields_r[4] == "1" else 0,
            ))
        raging = [int(uid) for uid in
                  (parts[20] if len(parts) > 20 else "").split(",") if uid]
        destroyed_walls = []
        for chunk in (parts[21] if len(parts) > 21 else "").split(","):
            if chunk:
                tx, ty = chunk.split(":")
                destroyed_walls.append((int(tx), int(ty)))
        burned_decor = [tuple(int(part) for part in chunk.split(":")) for chunk in
                        (parts[22] if len(parts) > 22 else "").split(",") if chunk]
        grown = [tuple(int(part) for part in chunk.split(":")) for chunk in
                 (parts[23] if len(parts) > 23 else "").split(",") if chunk]
        plants = None if len(parts) <= 24 else [
            (int(tx), int(ty), key) for tx, ty, key in
            (chunk.split(":") for chunk in parts[24].split(",") if chunk)]
        lotuses = [(int(tx), int(ty), int(level), float(life)) for tx, ty, level, life in
                   (chunk.split(":") for chunk in
                    (parts[25] if len(parts) > 25 else "").split(",") if chunk)]
        bolts = [tuple(int(part) for part in chunk.split(":")) for chunk in
                 (parts[27] if len(parts) > 27 else "").split(",") if chunk]
        backpacks = []
        for chunk in (parts[15] if len(parts) > 15 else "").split("|"):
            if "@" not in chunk:
                continue
            fields_bp = chunk.split("@")
            if len(fields_bp) < 2:
                continue
            keys = [key for key in (fields_bp[2] if len(fields_bp) > 2 else "").split(",")
                    if key]
            for key in keys:
                find_item(key)
            backpacks.append((float(fields_bp[0]), float(fields_bp[1]), keys))
    except (ValueError, KeyError):
        return None
    return {
        "floor": floor, "exit_locked": exit_locked,
        "boss_defeated": boss_defeated, "boss_hp": boss_hp,
        "boss_alive": boss_alive, "dead": dead, "monsters": monsters,
        "chests": chests, "piles": piles, "traps": traps,
        "trap_states": trap_states,
        "items": items, "corpses": corpses, "opened_doors": opened_doors,
        "shop_sold": shop_sold,
        "burned_decor": burned_decor, "grown": grown,
        "plants": plants, "lotuses": lotuses,
        "well_used": well_used, "backpacks": backpacks,
        **({"bookshelves": bookshelves} if len(parts) > 17 else {}),
        **({"vegetation": vegetation} if len(parts) > 18 else {}),
        **({"shop_resales": shop_resales} if len(parts) > 19 else {}),
        "raging": raging, "destroyed_walls": destroyed_walls,
        "arena": parts[26] if len(parts) > 26 else "", "bolts": bolts,
    }


def save_path(slot: int = 1, directory: Path | None = None) -> Path:
    base = Path(directory) if directory is not None else save_dir()
    base.mkdir(parents=True, exist_ok=True)
    return base / f"slot{int(slot)}{_SAVE_SUFFIX}"


def save_game(game, slot: int = 1, directory: Path | None = None) -> Path:
    """Seal and write the current game state to ``slot<slot>.sav``.

    A dead or dying hero is refused here as well as in the UI: a save with
    ``HP <= 0`` must never reach the disk.
    """
    reason = save_block_reason(game)
    if reason is not None:
        raise SaveError(reason)
    path = save_path(slot, directory)
    temporary = path.with_name(path.name + ".tmp")
    from game.core.mob_brain import loot_on_the_floor
    with loot_on_the_floor(game.level):
        text = _seal(slot, serialize_game(game))
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(temporary, path)
    except OSError as exc:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise SaveError(f"Nem sikerült a mentés: {exc}") from exc
    return path


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _int(value: str, key: str) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError) as exc:
        raise SaveError(f"Érvénytelen szám a(z) {key} mezőben: {value!r}") from exc


def _float(value: str, key: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise SaveError(f"Érvénytelen szám a(z) {key} mezőben: {value!r}") from exc


def parse_save(text: str, source: str = "") -> SaveData:
    """Parse and validate a save file's contents."""
    raw: dict[str, str] = {}
    items_raw: list[str] = []
    floor_state_raw: list[str] = []
    warnings: list[str] = []
    for line in text.lstrip("\ufeff").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            warnings.append(f"Figyelmen kívül hagyott sor: {stripped[:60]!r}")
            continue
        key, _, value = stripped.partition("=")
        key = key.strip().upper()
        value = value.strip()
        if key == "ITEM":
            items_raw.append(value)
        elif key == "FLOOR_STATE":
            floor_state_raw.append(value)
        else:
            raw[key] = value

    missing = [key for key in REQUIRED_FIELDS if key not in raw]
    if missing:
        prefix = f"{source}: " if source else ""
        raise SaveError(prefix + "sérült mentés, hiányzó mező(k): " + ", ".join(missing))

    version = _int(raw["VERSION"], "VERSION")
    if version != SAVE_VERSION:
        raise SaveError(f"Nem támogatott mentésverzió: {version} (elvárt: {SAVE_VERSION})")

    cls_key = raw.get("CLASS", "harcos").strip().lower()
    if cls_key not in HERO_CLASSES and cls_key not in SUBCLASSES:
        warnings.append(f"Ismeretlen kaszt ({cls_key}), Harcosként töltjük be.")
        cls_key = "harcos"
    cls = hero_class(cls_key)

    stats = {stat: 10 for stat in STAT_KEYS}
    for stat in STAT_KEYS:
        if stat in raw:
            stats[stat] = max(1, min(25, _int(raw[stat], stat)))

    effects: dict[str, float] = {}
    for chunk in raw.get("ACTIVE_EFFECTS", "").replace(",", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        key, _, seconds = chunk.partition(":")
        key = key.strip()
        if not key:
            continue
        try:
            make_effect(key)
        except KeyError:
            warnings.append(f"Ismeretlen státuszhatás kihagyva: {key}")
            continue
        effects[key] = max(0.0, _float(seconds or "0", "ACTIVE_EFFECTS"))
    floor_effects = _decode_floor_effects(raw.get("FLOOR_EFFECTS", ""))

    items: dict[str, int] = {}
    for chunk in items_raw:
        name, _, qty_part = chunk.partition("|")
        name = modern_key(name.strip())
        quantity = 1
        if qty_part:
            qty_key, _, qty_value = qty_part.partition("=")
            if qty_key.strip().upper() == "QTY":
                quantity = _int(qty_value, "ITEM QTY")
        # Normalise legacy prefixes (``dagger-1``) to the modern upgrade key so
        # equipment and backpack rows never split into two stacks.
        base_name, upgrade_level = split_upgrade(name)
        try:
            find_item(base_name)
        except KeyError:
            warnings.append(f"Ismeretlen tárgy kihagyva: {name}")
            continue
        normalised = _preserve_enchant(name, upgraded_key(base_name, upgrade_level))
        if quantity > 0:
            items[normalised] = items.get(normalised, 0) + quantity

    weapons: list[str] = []
    for raw_key in raw.get("WEAPONS", "").split(","):
        raw_key = raw_key.strip()
        base, level = split_upgrade(raw_key)
        if not raw_key or base not in WEAPONS:
            continue
        exact = _preserve_enchant(raw_key, upgraded_key(base, level))
        if exact not in weapons:
            weapons.append(exact)
    weapon_upgrades: dict[str, int] = {}
    for chunk in raw.get("WEAPON_UPGRADES", "").split(","):
        chunk = chunk.strip()
        if not chunk or ":" not in chunk:
            continue
        name, _, level_text = chunk.partition(":")
        base, suffix_level = split_upgrade(name.strip())
        if base not in WEAPONS:
            warnings.append(f"Ismeretlen fejlesztett fegyver kihagyva: {name}")
            continue
        level = max(suffix_level, _int(level_text or "0", "WEAPON_UPGRADES"))
        exact = _preserve_enchant(name.strip(), upgraded_key(base, level))
        weapon_upgrades[exact] = level
        weapon_upgrades[base] = max(weapon_upgrades.get(base, 0), level)
    equipped_weapon = raw.get("EQUIPPED_WEAPON", "").strip()
    eq_base, eq_level = split_upgrade(equipped_weapon)
    if equipped_weapon == BARE_HANDS:
        equipped_weapon = ""
    elif eq_base not in WEAPONS:
        equipped_weapon = weapons[0] if weapons else cls.weapon
        warnings.append("Fegyver hiányzik - alapfegyver.")
    else:
        # Older saves stored the upgrade separately: fold it into the key.
        level = max(eq_level, weapon_upgrades.get(upgraded_key(eq_base, eq_level), 0),
                    weapon_upgrades.get(eq_base, 0))
        equipped_weapon = _preserve_enchant(equipped_weapon, upgraded_key(eq_base, level))
    if equipped_weapon and equipped_weapon not in weapons:
        weapons.insert(0, equipped_weapon)

    equipped_armor = raw.get("EQUIPPED_ARMOR", "").strip()
    armor_base, armor_level = split_upgrade(equipped_armor)
    if armor_base in ARMORS and ARMORS[armor_base].slot == "helm":
        # 1.10.0 could write an upgraded helmet into the place of the armour.
        own = [key for key in items if split_upgrade(key)[0] in ARMORS
               and ARMORS[split_upgrade(key)[0]].slot != "helm"]
        equipped_armor = max(own, key=lambda key: split_upgrade(key)[1], default=cls.armor) \
            if cls.key != "kensai" else ""
        armor_base, armor_level = split_upgrade(equipped_armor)
    if armor_base not in ARMORS:
        if cls.key == "kensai":
            # A Kensai wears no armour at all: an empty slot is correct.
            equipped_armor = ""
        else:
            equipped_armor = cls.armor
            warnings.append("Páncél hiányzik - alapvért.")
    else:
        equipped_armor = _preserve_enchant(equipped_armor,
                                           upgraded_key(armor_base, armor_level))
        if cls.key == "kensai":
            equipped_armor = ""
    equipped_shield = raw.get("EQUIPPED_SHIELD", "").strip() or None
    if equipped_shield is not None:
        shield_base, shield_level = split_upgrade(equipped_shield)
        if shield_base not in SHIELDS:
            equipped_shield = None
            warnings.append("Ismeretlen pajzs kihagyva.")
        else:
            equipped_shield = _preserve_enchant(equipped_shield,
                                                upgraded_key(shield_base, shield_level))
    equipped_helm = raw.get("EQUIPPED_HELM", "").strip() or None
    if cls.key == "kensai":
        equipped_helm = None
    elif equipped_helm is not None:
        helm_base, helm_level = split_upgrade(equipped_helm)
        helm_entry = ARMORS.get(helm_base)
        if helm_entry is None or helm_entry.slot != "helm":
            equipped_helm = None
            warnings.append("Ismeretlen sisak kihagyva.")
        else:
            equipped_helm = _preserve_enchant(equipped_helm,
                                              upgraded_key(helm_base, helm_level))

    floor = max(1, min(amulet.HALL, _int(raw["DUNGEON_LEVEL"], "DUNGEON_LEVEL")))
    hero_level = max(1, _int(raw["LEVEL"], "LEVEL"))
    # Saves written before stamina existed get the class base plus the per-level
    # growth, so an old hero loads with a correctly sized bar.
    default_stamina = ((75 if base_class_key(cls_key) == "zsivany" else 50)
                       + 10 * (hero_level - 1))
    max_stamina = max(1, _int(raw.get("MAX_STAMINA", str(default_stamina)),
                              "MAX_STAMINA"))
    stamina = min(float(max_stamina),
                  max(0.0, _float(raw.get("STAMINA", str(default_stamina)),
                                  "STAMINA")))
    keys = tuple(sorted({int(chunk) for chunk in raw.get("KEYS", "").split(",")
                         if chunk.strip().isdigit()}))
    pos_x = _float(raw["POS_X"], "POS_X")
    pos_y = _float(raw["POS_Y"], "POS_Y")
    pos_z = _float(raw.get("POS_Z", "0"), "POS_Z")
    proficiency_points = max(0, _int(raw.get("PROFICIENCY_POINTS", "0"),
                                     "PROFICIENCY_POINTS"))
    weapon_proficiency: dict[str, int] = {}
    for chunk in raw.get("PROFICIENCY", "").split(","):
        chunk = chunk.strip()
        if not chunk or ":" not in chunk:
            continue
        cat, _, level_text = chunk.partition(":")
        cat = cat.strip()
        if cat not in PROFICIENCY_NAMES:
            if cat in REFUNDED_PROFICIENCY_KEYS:
                # The three groups of 1.11: the points wait to be spent anew.
                proficiency_points += max(0, min(PROFICIENCY_MAX, _int(level_text or "0", "PROFICIENCY")))
                continue
            known = LEGACY_PROFICIENCY_KEYS.get(cat, "")
            if known:
                cat = known
            else:
                warnings.append(f"Nem ismert fegyver-járatosság kihagyva: {cat}")
                continue
        level = max(0, min(PROFICIENCY_MAX,
                           _int(level_text or "0", "PROFICIENCY")))
        if level:
            weapon_proficiency[cat] = max(weapon_proficiency.get(cat, 0), level)

    data = SaveData(
        version=version,
        saved_at=raw.get("SAVED_AT", ""),
        seed=_int(raw["SEED"], "SEED"),
        floor=floor,
        zone_name=raw.get("ZONE_NAME", ""),
        hero_class=cls.key,
        class_name=cls.name,
        name=raw.get("NAME", "A Mélység Vándora"),
        level=hero_level,
        xp=max(0, _int(raw.get("XP", "0"), "XP")),
        hp=max(0, _int(raw["HP"], "HP")),
        max_hp=max(1, _int(raw["MAX_HP"], "MAX_HP")),
        thac0=max(1, _int(raw.get("THAC0", "20"), "THAC0")),
        base_ac=_int(raw.get("BASE_AC", str(BASE_AC)), "BASE_AC"),
        misc_ac=_int(raw.get("MISC_AC", "0"), "MISC_AC"),
        pos=(pos_x, pos_y, pos_z),
        stats=stats,
        effects=effects,
        items=items,
        weapons=weapons,
        equipped_weapon=equipped_weapon,
        equipped_armor=equipped_armor,
        equipped_shield=equipped_shield,
        gold=max(0, _int(raw.get("GOLD", "0"), "GOLD")),
        elapsed=max(0.0, _float(raw.get("ELAPSED", "0"), "ELAPSED")),
        hunger=max(0.0, _float(raw.get("HUNGER", "0"), "HUNGER")),
        stamina=stamina,
        max_stamina=max_stamina,
        keys=keys,
        final_boss_defeated=_int(raw.get("FINAL_BOSS_DEFEATED", "0"),
                                 "FINAL_BOSS_DEFEATED") != 0,
        dew_charge=max(0, min(20, _int(raw.get("DEW_CHARGE", "0"),
                                        "DEW_CHARGE"))),
        ankh_blessed=max(0, _int(raw.get("ANKH_BLESSED", "0"),
                                 "ANKH_BLESSED")),
        weapon_upgrades=weapon_upgrades,
        floor_states={},
        identified_potions=tuple(sorted({
            chunk.strip() for chunk in raw.get("IDENTIFIED_POTIONS", "").split(",")
            if chunk.strip()})),
        identified_scrolls=tuple(sorted({
            chunk.strip() for chunk in raw.get("IDENTIFIED_SCROLLS", "").split(",")
            if chunk.strip()})),
        known_gear=tuple(sorted({
            chunk.strip() for chunk in raw.get("GEAR_KNOWN", "").split(",")
            if chunk.strip()})),
        found_on=_read_floors(raw.get("ALMANAC_FOUND", "")),
        learnt_on=_read_floors(raw.get("ALMANAC_LEARNT", "")),
        almanac_done=tuple(sorted({
            chunk.strip() for chunk in raw.get("ALMANAC_DONE", "").split(",")
            if chunk.strip()})),
        equipped_gear_seen=tuple(sorted({
            chunk.strip() for chunk in raw.get("GEAR_SEEN", "").split(",")
            if chunk.strip()})),
        identified_gear=tuple(sorted({
            chunk.strip() for chunk in raw.get("GEAR_IDENTIFIED", "").split(",")
            if chunk.strip()})),
        gear_walk={
            chunk.split(":", 1)[0]: float(chunk.split(":", 1)[1])
            for chunk in raw.get("GEAR_WALK", "").split(",")
            if ":" in chunk
        },
        warnings=warnings,
        equipped_helm=equipped_helm,
        proficiency_points=proficiency_points,
        weapon_proficiency=weapon_proficiency,
        talents={chunk.split(":", 1)[0].strip():
                 _int(chunk.split(":", 1)[1], "TALENTS")
                 for chunk in raw.get("TALENTS", "").split(",") if ":" in chunk},
        talent_bonus={tier: max(0, min(999, _int(chunk.split(":", 1)[1], "TALENT_BONUS")))
                      for chunk in raw.get("TALENT_BONUS", "").split(",") if ":" in chunk
                      and (tier := _int(chunk.split(":", 1)[0], "TALENT_BONUS")) in range(1, 6)},
        demon_spawners=tuple(sorted({int(chunk) for chunk in raw.get("DEMON_SPAWNERS", "").split(",")
                                     if chunk.strip().isdigit() and 21 <= int(chunk) <= 25})),
        ascent=raw.get("ASCENT", ""),
        jewels={field: modern_key(raw[line].strip()) for line, field in JEWEL_LINES.items() if raw.get(line)},
        crown_power=raw.get("CROWN", "").strip(),
        goo_map=raw.get("GOO_MAP", "").strip(),
        ration_stock=max(0, min(6, _int(raw.get("RATION_STOCK", "0"),
                                        "RATION_STOCK"))),
        barrier=max(0, _int(raw.get("BARRIER", "0"), "BARRIER")),
        quick_slots=tuple(chunk.strip() for chunk in
                          raw.get("QUICK_SLOTS", "").split(",") if chunk.strip()),
        brewed_healing=max(0, _int(raw.get("BREWED_HEALING", "0"), "BREWED_HEALING")),
        wand_charge={chunk.split(":", 1)[0]: max(0.0, _float(chunk.split(":", 1)[1],
                                                             "WAND_CHARGE"))
                     for chunk in raw.get("WAND_CHARGE", "").split(",")
                     if ":" in chunk},
        kills=max(0, _int(raw.get("KILLS", "0"), "KILLS")),
        floor_effects=floor_effects,
    )
    for payload in floor_state_raw:
        state = _decode_floor_state(payload)
        if state is None:
            warnings.append("Sérült szintállapot kihagyva.")
            continue
        data.floor_states[state["floor"]] = state
    if data.hp > data.max_hp:
        data.hp = data.max_hp
    # A save with a dead hero is invalid: it must never load as a playable
    # character, and saving one is refused in ``save_game``/the UI.
    if data.hp <= 0:
        prefix = f"{source}: " if source else ""
        raise SaveError(
            prefix + "a mentés 0 HP-s hőst tartalmaz - nem tölthető be.")
    # Every field the writer emits.  ``ITEM`` and ``FLOOR_STATE`` repeat, so
    # they never land in ``raw``: listing them here keeps a clean round trip
    # warning-free instead of calling the writer's own fields unknown.
    known = set(raw)
    expected = {
        "VERSION", "SAVED_AT", "SEED", "DUNGEON_LEVEL", "ZONE_NAME", "CLASS",
        "CLASS_NAME", "NAME", "LEVEL", "XP", "KILLS", "HP", "MAX_HP", "THAC0", "BASE_AC",
        "MISC_AC", "GOLD", "ELAPSED", "HUNGER", "STAMINA", "MAX_STAMINA", "KEYS",
        "FINAL_BOSS_DEFEATED", "DEW_CHARGE", "ANKH_BLESSED", "POS_X", "POS_Y",
                        "POS_Z", "ACTIVE_EFFECTS", "WEAPONS", "WEAPON_UPGRADES", "EQUIPPED_WEAPON",
                "EQUIPPED_ARMOR", "EQUIPPED_HELM", "EQUIPPED_SHIELD", "FLOOR_STATE", "ITEM",
                "IDENTIFIED_POTIONS", "IDENTIFIED_SCROLLS",
                "ALMANAC_FOUND", "ALMANAC_LEARNT", "ALMANAC_DONE",
                "GEAR_KNOWN", "GEAR_SEEN", "GEAR_IDENTIFIED", "GEAR_WALK",
                "PROFICIENCY_POINTS", "PROFICIENCY", "FLOOR_EFFECTS",
                "TALENTS", "TALENT_BONUS", "DEMON_SPAWNERS", "ASCENT", *JEWEL_LINES, "RATION_STOCK", "CROWN", "GOO_MAP", "BARRIER", "QUICK_SLOTS",
                "WAND_CHARGE", "BREWED_HEALING",
    } | set(STAT_KEYS)
    for extra in sorted(known - expected):
        data.warnings.append(f"Ismeretlen mező figyelmen kívül hagyva: {extra}")
    return data


def read_save(path: str | Path) -> SaveData:
    """Verify, decrypt and parse one ``.sav`` slot.

    This is the only way back from a sealed file: the signature is checked
    before anything is decrypted, and a slot copied under another slot number
    is rejected because its keys (and its signature) are slot specific.
    """
    path = Path(path)
    if not path.exists():
        raise SaveError(f"Mentés nem található: {path}")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise SaveError(f"Mentés nem olvasható: {exc}") from exc
    slot, payload = _unseal(text, source=path.name)
    stem = path.stem
    if stem.startswith("slot") and stem[4:].isdigit() and int(stem[4:]) != slot:
        raise SaveIntegrityError(
            f"{path.name}: {slot}. slot mentése - másolva nem érvényes.")
    return parse_save(payload, source=path.name)


def apply_save(game, data: SaveData) -> None:
    """Rebuild the dungeon and apply a parsed save to a Game instance."""
    game.seed = data.seed
    game.generator = DungeonGenerator(data.seed)
    # Until 1.13.0 floor 5 was the same for everybody: who has been there keeps it.
    game.generator.old_goo_map = data.goo_map != "2" and (data.floor == 5 or 5 in data.floor_states)
    game.log.clear()
    game.player = Player(0, 0, data.hero_class)
    game.player.total_kills = max(0, int(getattr(data, "kills", 0)))
    game.levels = {}
    game.floor_states = dict(data.floor_states)
    game.floor_effects = {}
    game.load_floor(data.floor, intro=False)

    player = game.player
    player.init_run_appearances(getattr(data, "seed", game.seed))
    player.known_gear = set(getattr(data, "known_gear", ()))
    player.equipped_gear_seen = set(getattr(data, "equipped_gear_seen", ()))
    player.identified_gear = set(getattr(data, "identified_gear", ()))
    player.found_on = dict(getattr(data, "found_on", {}))
    player.learnt_on = dict(getattr(data, "learnt_on", {}))
    player.almanac_done = set(getattr(data, "almanac_done", ()))
    # Wares on the current shop floor are known even in older saves or after
    # the restored known-gear set replaced the fresh-player markings.
    game.mark_shop_wares_known()
    player.gear_walk = {key: float(value) for key, value in
                        (getattr(data, "gear_walk", {}) or {}).items()}
    if not player.known_gear:
        # Older saves predate gear identification: the worn kit is known.
        for gear in (player.weapon_key, player.armor_key, player.helm_key,
                     player.shield_key, *player.weapons):
            player.mark_gear_known(gear)
    player.name = data.name
    player.class_name = data.class_name
    player.class_title = hero_class(data.hero_class).title
    player.stats.update(data.stats)
    player.level = data.level
    player.xp = data.xp
    player.gold = data.gold
    player.max_hp = data.max_hp
    player.hp = min(data.hp, data.max_hp)
    player.max_stamina = max(1, int(getattr(data, "max_stamina", 50)))
    player.stamina = max(0.0, min(float(getattr(data, "stamina",
                                                  player.max_stamina)),
                                  float(player.max_stamina)))
    player.stamina_exhausted = False
    player.keys = {int(floor) for floor in getattr(data, "keys", ())}
    player.thac0 = data.thac0
    player.misc_ac = data.misc_ac
    player.weapons = list(data.weapons)
    # The plain healing draught is always known, even in an older save.
    player.identified_potions = {"heal_potion"} | set(
        getattr(data, "identified_potions", ()))
    # Dew Vial charge and blessed Ankh survive a save/load round trip.
    player.dew_charge = max(0, min(20, int(getattr(data, "dew_charge", 0))))
    player.blessed_ankhs = int(getattr(data, "ankh_blessed", 0))
    player.identified_scrolls = set(getattr(data, "identified_scrolls", ()))
    player.weapon_upgrades = {key: split_upgrade(key)[1] for key in player.weapons}
    for key, upgrade_level in data.weapon_upgrades.items():
        if key in player.weapons:
            player.weapon_upgrades[key] = max(0, int(upgrade_level))
    player.weapon_key = data.equipped_weapon or None
    player.armor_key = data.equipped_armor or ""
    if not player.armor_key and not player.is_kensai:
        player.armor_key = hero_class(data.hero_class).armor
    player.helm_key = getattr(data, "equipped_helm", None)
    player.shield_key = data.equipped_shield
    if player.is_kensai:
        # A Kensai never wears armour or a helmet; both stay in the backpack.
        player.armor_key = ""
        player.helm_key = None
    player.proficiency_points = max(0, int(getattr(data, "proficiency_points", 0)))
    player.weapon_proficiency = {
        cat: max(0, min(PROFICIENCY_MAX, int(level)))
        for cat, level in (getattr(data, "weapon_proficiency", {}) or {}).items()
        if cat in PROFICIENCY_NAMES and int(level) > 0
    }
    player.proficiency_pending = player.is_kensai and player.proficiency_points > 0
    player.bonus_points = dict(getattr(data, "talent_bonus", {}) or {})
    player.restore_talents(getattr(data, "talents", {}) or {})
    player.spawners_destroyed = set(getattr(data, "demon_spawners", ()) or ())
    player.ascent = amulet.Ascent.from_text(getattr(data, "ascent", ""))
    player.crown_power = data.crown_power if data.crown_power in {
        power.key for power in crown.choices(data.hero_class)} else ""
    player.refresh_abilities()
    player.ration_stock = (int(getattr(data, "ration_stock", 0))
                           if player.talent("cached_rations")
                           or player.talent("natures_bounty") else 0)
    if getattr(data, "barrier", 0):
        player.grant_barrier(min(player.max_hp, data.barrier))
    # Worn gear counts as identified: its enchantment is already revealed.
    player.known_enchantments = {
        split_upgrade(key)[0] for key in
        (player.weapon_key, player.armor_key, player.helm_key, player.shield_key)
        if key and enchantment_of(key) is not None
    }
    player.inventory = dict(data.items)
    for name, slot in JEWEL_SLOTS.items():
        key = (getattr(data, "jewels", None) or {}).get(name)
        setattr(player, name, key if slot_fits(slot, key) else None)
    player.jewel_hp = jewels.total(player, "hp")        # already part of the saved life
    jewels.settle(player)
    # The reusable Dew Vial is always carried (older saves predate it).
    player.inventory.setdefault("dew_vial", 1)
    if player.item_count("ankh") <= 0:
        player.ankh_blessed = False
    player.armor_upgrades = {
        key: split_upgrade(key)[1] for key in player.inventory
        if split_upgrade(key)[1] and (split_upgrade(key)[0] in ARMORS
                                      or split_upgrade(key)[0] in SHIELDS)}
    # Old saves stored weapons only in WEAPONS=; make sure every owned weapon
    # still has an inventory count (x1) so the tooltip and the next save agree.
    for key in player.weapons:
        player.inventory.setdefault(key, 1)
    for gear in (player.armor_key, player.helm_key, player.shield_key):
        if gear and (not player.is_kensai or gear not in (player.armor_key,
                                                          player.helm_key)):
            player.inventory.setdefault(gear, 1)
    player.brewed_healing = getattr(data, "brewed_healing", 0)
    player.wand_charge = {key: left for key, left in
                          (getattr(data, "wand_charge", {}) or {}).items()
                          if player.item_count(key) > 0}
    slots = [key for key in getattr(data, "quick_slots", ())
             if key == "attack" or key in player.abilities
             or split_upgrade(key)[0] in CONSUMABLES or player.item_count(key) > 0]
    if len(slots) == len(player.quick_slots):
        player.quick_slots = slots
    player.attack_cooldown = 0.2
    player.pending = None
    player.statuses.clear_all()
    for key, remaining in data.effects.items():
        try:
            effect = make_effect(key)
        except KeyError:
            continue
        effect.remaining = max(0.05, remaining)
        if key not in player.statuses.immune:
            player.statuses.effects[key] = effect
    for floor, entries in (getattr(data, "floor_effects", {}) or {}).items():
        table = {}
        for key, info in entries.items():
            try:
                effect = make_effect(key)
            except KeyError:
                continue
            effect.remaining = max(0.05, float(info.get("remaining", 0.05)))
            effect.tick_timer = max(0.0, float(info.get("tick_timer", 0.0)))
            effect.potency = int(info.get("potency", effect.potency))
            if float(info.get("duration", 0.0)) > 0.0:
                effect.duration = float(info["duration"])
            effect.ac_mod = int(info.get("ac_mod", effect.ac_mod))
            effect.speed_mult = float(info.get("speed_mult", effect.speed_mult))
            effect.stunned = bool(info.get("stunned", effect.stunned))
            effect.tick_damage = int(info.get("tick_damage", effect.tick_damage))
            effect.tick_interval = float(info.get("tick_interval",
                                            effect.tick_interval))
            table[key] = effect
        if table:
            game.floor_effects[int(floor)] = table
    game.player.x, game.player.y = data.pos[0], data.pos[1]
    game.player.z = 0.0
    # The save container is signed, so a valid file carries the hero's real
    # position.  Only clearly broken coordinates (outside the map or NaN) are
    # snapped onto the floor; a saved position is never silently moved just
    # because a later layout changed the masonry around that tile.
    px, py = game.player.x, game.player.y
    if not (math.isfinite(px) and math.isfinite(py)) or px < 0 or py < 0 or \
            px >= game.level.w * TILE or py >= game.level.h * TILE or (
                (game.level.tengu_fight is not None or game.floor in (25, 26)) and not game.level.can_stand(
                    px, py, game.player.radius)):
        # Tengu's prison, floor 25 and 26 are other maps after an older save.
        game.level.ensure_on_floor(game.player)
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.focus(game.player)
    game.elapsed = data.elapsed
    game.player.hunger = max(0.0, float(getattr(data, "hunger", 0.0)))
    game.player.starving_timer = 0.0
    game.final_boss_defeated = data.final_boss_defeated
    game.state = "playing"
    game.ending = None
    game.mode = "playing"
    game.paused = False
    game.show_inventory = False
    game.show_help = False
    game.show_menu = False
    game.queued_orders = []
    game.hover_target = None
    game.log.add(
        f"Mentés betöltve: {data.class_name} {data.level}. szint, {data.floor}. szint.",
        "system",
    )
    for warning in data.warnings:
        game.log.add(f"Mentés: {warning}", "system")


def load_game_file(game, path: str | Path) -> SaveData:
    data = read_save(path)
    apply_save(game, data)
    return data


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------

def _meta(path: Path, data: SaveData, mtime: float, slot_name: str) -> SaveMeta:
    """One listed slot: the summary both save lists show."""
    return SaveMeta(
        path=path, slot_name=slot_name, saved_at=data.saved_at,
        hero_class=data.hero_class, class_name=data.class_name,
        level=data.level, hp=data.hp, max_hp=data.max_hp,
        floor=data.floor, zone_name=data.zone_name, valid=True, mtime=mtime,
        items=dict(data.items), weapons=list(data.weapons),
        upgrades=dict(data.weapon_upgrades), hunger=data.hunger,
    )


def list_slots(directory: Path | None = None, count: int = 3) -> list[SaveMeta | None]:
    """Return exactly ``count`` entries: SaveMeta for filled slots, None if empty.

    A slot that fails verification or parsing is corrupt: the file is deleted
    and a notice is queued (``take_save_notices``), so a hand-edited save can
    never be listed as loadable.
    """
    base = Path(directory) if directory is not None else save_dir()
    _migrate_legacy_slots(base)
    slots: list[SaveMeta | None] = []
    for slot in range(1, count + 1):
        path = base / f"slot{slot}{_SAVE_SUFFIX}"
        if not path.exists():
            slots.append(None)
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        try:
            data = read_save(path)
        except SaveError as exc:
            _purge(path, str(exc))
            slots.append(None)
            continue
        slots.append(_meta(path, data, mtime, f"slot{slot}"))
    return slots


def list_saves(directory: Path | None = None) -> list[SaveMeta]:
    base = Path(directory) if directory is not None else save_dir()
    if not base.exists():
        return []
    _migrate_legacy_slots(base)
    metas: list[SaveMeta] = []
    for path in sorted(base.glob(f"*{_SAVE_SUFFIX}")):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        try:
            data = read_save(path)
        except SaveError as exc:
            _purge(path, str(exc))
            continue
        metas.append(_meta(path, data, mtime, path.stem))
    metas.sort(key=lambda meta: meta.mtime, reverse=True)
    return metas
