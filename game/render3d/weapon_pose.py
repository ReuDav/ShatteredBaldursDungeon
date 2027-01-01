"""Shared weapon grip convention and detailed attack animations.

Every weapon follows one held-space convention:

* **Palm anchor:** the held mesh origin ``PALM_ANCHOR = (0, 0, 0)`` is the
  centre of the right palm.  ``models.build_weapon_in_hand`` moves the ground
  model so its grip point lands exactly on this origin.
* **Blade / strike axis:** the weapon points along local ``+Z``; the head,
  blade or lash leaves the palm upward.  The renderer tilts ``+Z`` toward the
  hero's facing (``-Y``) and slightly outward (``+X``), so a weapon never sits
  backwards, sideways or inside the torso in the idle pose.
* **Per-family calibration:** carry tilt, recovery time and the four attack
  phases (windup -> snap/release -> follow-through + hit-stop -> recovery) are
  defined per weapon family in this module.

``attack_pose(family, t, hit_fraction)`` returns the held pose offsets used by
the renderer; it is pure and allocation-light (a small dict per frame).
"""

from __future__ import annotations

from functools import lru_cache
import math

from game.data.wands import WAND_KEYS
from game.data.items import split_upgrade, weapon_is_two_handed

# Held-space conventions (see module docstring).
PALM_ANCHOR = (0.0, 0.0, 0.0)
BLADE_AXIS = (0.0, 0.0, 1.0)
BLADE_FORWARD = (0.0, -1.0, 0.0)

# ---------------------------------------------------------------------------
# Weapon families (animation + grip calibration)
# ---------------------------------------------------------------------------

_FAMILY_MEMBERS: dict[str, tuple[str, ...]] = {
    "whip": ("whip",),
    "dagger": ("dagger", "poisoned_dagger", "dirk"),
    "sword": ("worn_shortsword", "rapier", "shortsword", "sword",
              "bastard_sword", "scimitar", "sickle", "sai", "longsword",
              "runic_blade", "assassins_blade", "katana",
              "wakizashi", "ninjato"),
    "two_handed_sword": ("broadsword", "greatsword", "war_scythe"),
    "axe": ("hand_axe", "tomahawk", "pickaxe", "battle_axe", "greataxe"),
    "blunt": ("cudgel", "club", "mace", "morning_star", "flail",
              "war_hammer", "light_hammer", "throwing_club", "throwing_hammer",
              "throwing_stone", "force_cube"),
    "fist": ("knuckleduster", "stone_gauntlet"),
    "polearm": ("spear", "fishing_spear", "trident", "javelin",
                "throwing_spear"),
    "sweep_polearm": ("glaive", "quarterstaff"),
    "staff": ("mage_staff", "wand"),
    "thrown": ("shuriken", "boomerang", "heavy_boomerang", "bolas", "sling",
               "throwing_knife", "poisoned_throwing_knife", "kunai", "dart",
               "incendiary_dart",
               "curare_dart", "tipped_dart"),
    "bow": ("bow", "shortbow", "longbow", "composite_longbow"),
    "crossbow": ("crossbow", "light_crossbow", "heavy_crossbow"),
}

_WEAPON_FAMILY: dict[str, str] = {
    # The zapped wands are items, not weapons, but are held the same way.
    **dict.fromkeys(WAND_KEYS, "staff"),
    **{key: family for family, keys in _FAMILY_MEMBERS.items() for key in keys},
}

#: Old coarse animation categories still accepted by ``attack_pose``.
_CATEGORY_ALIASES = {
    "blade": "sword",
    "polearm": "polearm",
    "whip": "whip",
    "axe": "axe",
    "blunt": "blunt",
    "ranged": "bow",
    "thrown": "thrown",
}

FAMILY_LABELS = {
    "whip": "Ostor",
    "dagger": "Tőr / kés",
    "sword": "Egykezes kard",
    "two_handed_sword": "Kétkezes kard / pallos",
    "axe": "Fejsze / balta",
    "blunt": "Buzogány / kalapács",
    "fist": "Puszta kéz / vasököl",
    "polearm": "Lándzsa / döfő rúd",
    "sweep_polearm": "Alabárd / hosszúbot (söprés)",
    "staff": "Varázspálca / bot",
    "thrown": "Dobófegyver",
    "bow": "Íj",
    "crossbow": "Számszeríj",
    "unarmed": "Puszta kéz",
}


def weapon_family(weapon_key: str | None) -> str:
    """Animation/grip family of a weapon key (``None`` -> ``unarmed``)."""
    if not weapon_key:
        return "unarmed"
    stem = split_upgrade(str(weapon_key))[0]
    if not stem:
        return "unarmed"
    return _WEAPON_FAMILY.get(stem, "sword")


# ---------------------------------------------------------------------------
# Grip calibration
# ---------------------------------------------------------------------------

# (forward, outward) carry tilt in radians.  Forward leans local +Z toward the
# hero's aim (-Y), outward leans it away from the torso (+X).  Both are angles
# in body space: the wrist takes up whatever the arm does.
_FAMILY_TILT: dict[str, tuple[float, float]] = {
    "whip": (0.30, 0.32),
    "dagger": (0.70, 0.22),
    "sword": (0.54, 0.28),
    "two_handed_sword": (0.32, 0.26),
    "axe": (0.50, 0.24),
    "blunt": (0.50, 0.24),
    "fist": (0.22, 0.24),
    "polearm": (0.16, 0.10),
    "sweep_polearm": (0.32, 0.26),
    "staff": (0.16, 0.10),
    "thrown": (0.70, 0.20),
    "bow": (0.10, 0.06),
    "crossbow": (0.76, 0.04),
    "unarmed": (0.24, 0.22),
}

# Forward arm bend (radians, negative swings the hand toward -Y) applied to
# the weapon arm in idle and attack.  A straight hanging arm puts the wrist
# directly behind the palm, so an upright blade would run through the wrist;
# bending the arm forward separates forearm (up-back) from the weapon
# (up-forward).  Shared by the renderer and the weapon-fit harness.
_CARRY_ARM_PITCH: dict[str, float] = {
    "whip": -0.22,
    "dagger": -0.24,
    "sword": -0.26,
    "two_handed_sword": -0.10,
    "axe": -0.24,
    "blunt": -0.24,
    "fist": -0.10,
    "polearm": -0.22,
    "sweep_polearm": -0.20,
    "staff": -0.24,
    "thrown": -0.24,
    "bow": -0.24,
    "crossbow": -0.24,
    "unarmed": 0.0,
}


def carry_arm_pitch(weapon_key: str | None) -> float:
    """Forward carry bend of the weapon arm for a weapon key."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    if not stem:
        return 0.0
    return _CARRY_ARM_PITCH.get(weapon_family(stem), -0.22)

# ---------------------------------------------------------------------------
# One-handed holds: carry, wind-up and strike
# ---------------------------------------------------------------------------
# Key poses as (raise, across, lean, outward), all radians in body space:
# ``raise`` swings the straight arm forward from hanging (0) to level (pi/2)
# and up; ``across`` turns it toward the other side of the body; ``lean`` and
# ``outward`` aim the weapon, 0 = upright, pi/2 = pointing at the target.
# The weapon has no travel of its own: it only ever goes where the hand goes.
_HOLD: dict[str, tuple[tuple[float, float], tuple, tuple]] = {
    # family: ((raise, across) carried, wind-up, strike)
    "dagger": ((0.50, 0.00), (-0.45, 0.00, 1.25, 0.08), (1.38, 0.22, 1.50, 0.00)),
    "sword": ((0.45, 0.00), (1.95, -0.45, -0.45, 0.35), (0.80, 0.45, 1.45, -0.05)),
    "axe": ((0.45, 0.00), (2.25, -0.15, -0.55, 0.18), (0.98, 0.18, 1.60, 0.00)),
    "blunt": ((0.45, 0.00), (2.10, -0.20, -0.50, 0.22), (0.98, 0.18, 1.50, 0.00)),
    "fist": ((0.40, 0.05), (-0.45, 0.00, 0.0, 0.0), (1.45, 0.28, 0.0, 0.0)),
    "unarmed": ((0.00, 0.00), (-0.45, 0.00, 0.0, 0.0), (1.45, 0.28, 0.0, 0.0)),
    "polearm": ((0.62, 0.00), (-0.30, 0.00, 1.40, 0.04), (1.42, 0.14, 1.55, 0.00)),
    "staff": ((0.62, 0.00), (1.75, -0.25, -0.20, 0.15), (1.30, 0.20, 0.95, 0.00)),
    "thrown": ((0.50, 0.00), (2.45, -0.20, -0.60, 0.12), (1.20, 0.25, 1.35, 0.00)),
    "bow": ((1.15, 0.25), (1.42, 0.25, 0.04, 0.02), (1.42, 0.25, 0.04, 0.02)),
    # Too big to dangle beside the knee: carried in front on the palm.
    "force_cube": ((0.95, 0.10), (2.10, -0.20, -0.30, 0.06), (1.10, 0.18, 0.30, 0.00)),
    "crossbow": ((0.72, 0.55), (1.12, 0.50, 1.50, 0.00), (1.05, 0.50, 1.32, 0.00)),
}
#: A crossbow is carried nearly level, further over than the shared tilt goes.
_EXTRA_LEAN = {"crossbow": 0.44}

# Turn around the weapon's own axis.  Models are drawn with their profile in
# the X-Z plane, so without a turn the hero would strike with the flat of the
# blade.  Edges, axe bits and bow bellies face forward, short of a full
# quarter turn so the profile still shows from the front and the back.
_TWIST_DEFAULT = 1.05
_TWIST = {
    "sickle": -1.05, "war_scythe": -1.05, "flail": -1.05,
    # One-edged blades bend back towards their spine: the edge is the outer
    # side of the curve, and that side goes first.
    "katana": -1.05, "wakizashi": -1.05, "ninjato": -1.05, "scimitar": -1.05,
    "assassins_blade": -1.05,
    # The string clears the inside of the bow arm.
    "bow": 2.00, "shortbow": 2.00, "longbow": 2.00,
    "composite_longbow": 2.00,
    "crossbow": 0.0, "light_crossbow": 0.0, "heavy_crossbow": 0.0,
    "knuckleduster": 0.0, "stone_gauntlet": 0.0, "whip": 0.0,
}


#: Which side of the model cuts: +1 the +X side, -1 the -X side, 0 both.
#: The wrist rolls during a cut so that this side travels first.
CUTTING_SIDE = {
    "katana": 1, "wakizashi": 1, "ninjato": 1, "scimitar": 1, "sickle": 1, "war_scythe": 1,
    "hand_axe": -1, "tomahawk": -1, "battle_axe": -1, "glaive": -1, "greataxe": 0,
}


def cutting_side(weapon_key: str | None) -> int | None:
    """+1, -1 or 0 for a two-edged weapon; None when nothing on it cuts."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    if stem in CUTTING_SIDE:
        return CUTTING_SIDE[stem]
    return 0 if weapon_family(stem) in ("sword", "dagger", "two_handed_sword") and \
        stem not in _FLAT_WEAPONS else None


def weapon_twist(weapon_key: str | None) -> float:
    """Turn of a held weapon around its own axis, in radians."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    if stem in _FLAT_WEAPONS:
        return 0.0
    return _TWIST.get(stem, _TWIST_DEFAULT)


#: How a hurled weapon travels: "point" flies tip first and rolls slowly,
#: "spin" turns flat like a disc, "tumble" goes end over end.
_FLIGHT_POINT = frozenset({
    "kunai", "throwing_knife", "poisoned_throwing_knife", "item_dart",
})
_FLIGHT_SPIN = frozenset({"shuriken", "boomerang", "heavy_boomerang", "bolas"})


def flight_style(weapon_key: str | None) -> str:
    """Flight of a thrown weapon or of a launcher's ammunition."""
    key = str(weapon_key or "")
    stem = split_upgrade(key)[0] or key
    if stem in _FLIGHT_SPIN:
        return "spin"
    if (stem in _FLIGHT_POINT or stem.endswith("dart")
            or weapon_family(stem) == "polearm"):
        return "point"
    return "tumble"


def one_handed_hold(weapon_key: str | None, arm_swing: float = 0.0,
                    pose: dict | None = None) -> tuple:
    """``(raise, across, lean, outward)`` of the weapon arm right now.

    ``arm_swing`` is the walking pitch of the arm (positive = backwards) and
    ``pose`` the running :func:`attack_pose`, if any.
    """
    stem = split_upgrade(str(weapon_key or ""))[0]
    family = weapon_family(stem)
    (lift, across), wind, hit = (
        _HOLD.get(stem) or _HOLD.get(family, _HOLD["sword"]))
    lean, outward = weapon_hold_tilt(stem)
    lean += _EXTRA_LEAN.get(family, 0.0)
    rest = (lift, across, lean, outward)
    # An ability, a combo or the next blow of a series brings its own keys.
    if pose is not None and pose.get("wind_key"):
        wind = pose["wind_key"]
    if pose is not None and pose.get("hit_key"):
        hit = pose["hit_key"]
    if stem in _FLAT_WEAPONS:
        wind, hit = wind[:2] + (-0.30, 0.06), hit[:2] + (0.30, 0.0)
    if pose is None:
        loose = 1.0 if family == "unarmed" else 0.45
        return (lift - arm_swing * loose, across,
                lean - arm_swing * 0.12, outward)
    w, s, f = pose["windup"], pose["strike"], pose["follow"]
    return tuple(r + (a - r) * w + (b - r) * s + (b - a) * 0.10 * f
                 for r, a, b in zip(rest, wind, hit))


# Flat held objects keep their thumb-space pose; only a tiny tilt applies.
_FLAT_WEAPONS = frozenset({
    "shuriken", "throwing_stone", "force_cube", "bolas", "boomerang",
    "heavy_boomerang",
})

# Seconds of visible follow-through/recovery after the hit resolves.
_RECOVERY_SECONDS = {
    "whip": 0.26,
    "dagger": 0.08,
    "sword": 0.16,
    "two_handed_sword": 0.30,
    "axe": 0.20,
    "blunt": 0.20,
    "fist": 0.10,
    "polearm": 0.16,
    "sweep_polearm": 0.20,
    "staff": 0.16,
    "thrown": 0.14,
    "bow": 0.18,
    "crossbow": 0.22,
    "unarmed": 0.12,
}


def recovery_seconds(family: str, weapon_key: str | None = None) -> float:
    """Cosmetic post-hit recovery time for a weapon family."""
    return _RECOVERY_SECONDS.get(family, 0.14)


def weapon_hold_tilt(weapon_key: str | None) -> tuple[float, float]:
    """Carry angle in the palm: ``(forward, outward)`` in radians."""
    stem, _upgrade = split_upgrade(str(weapon_key or ""))
    if stem in _FLAT_WEAPONS:
        return 0.04, 0.06
    family = weapon_family(stem)
    return _FAMILY_TILT.get(family, (0.26, 0.24))


@lru_cache(maxsize=128)
def _grip_spec_cached(stem: str) -> dict:
    family = weapon_family(stem)
    two_handed = weapon_is_two_handed(stem) if stem else False
    return {
        "key": stem,
        "family": family,
        "label": FAMILY_LABELS.get(family, family),
        "anchor": PALM_ANCHOR,
        "axis": BLADE_AXIS,
        "forward": BLADE_FORWARD,
        "tilt": weapon_hold_tilt(stem),
        "flat": stem in _FLAT_WEAPONS,
        "two_handed": two_handed,
        "main_hand": "right",
        "off_hand": "left" if two_handed else "",
        "recovery_s": recovery_seconds(family, stem),
        "grip_bounds": grip_bounds(stem),
        "hilt_segments": hilt_segments(stem),
        "worn": stem in _WHOLE_GRIP,
    }


def grip_spec(weapon_key: str | None) -> dict:
    """Explicit grip/anchor/axis convention for any weapon key."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    if not stem:
        return {
            "key": "", "family": "unarmed",
            "label": FAMILY_LABELS["unarmed"],
            "anchor": PALM_ANCHOR, "axis": BLADE_AXIS,
            "forward": BLADE_FORWARD,
            "tilt": _FAMILY_TILT["unarmed"], "flat": False,
            "two_handed": False,
            "main_hand": "right", "off_hand": "",
            "recovery_s": _RECOVERY_SECONDS["unarmed"],
            "grip_bounds": {"z_min": -0.08, "z_max": 0.05,
                            "tolerance": GRIP_TOLERANCE_M, "whole": False},
            "hilt_segments": ({"name": "unarmed", "z_min": -0.08,
                               "z_max": 0.05},),
            "worn": False,
        }
    return _grip_spec_cached(stem)


# ---------------------------------------------------------------------------
# Attack animation: windup -> snap/release -> follow-through -> recovery
# ---------------------------------------------------------------------------

# Per-family pose amplitudes (radians for arm/pitch/roll/yaw, tiles*0.1 for
# forward/side/lift).  ``over_*`` values add the follow-through overshoot past
# the strike pose; weapons with mass get a stronger overshoot and hit-stop.
_ANIM: dict[str, dict[str, float]] = {
    "whip": dict(arm_w=-0.85, arm_s=0.75, over_arm=0.16,
                 pitch_w=0.10, pitch_s=-0.15, over_pitch=-0.10,
                 roll_w=-0.45, roll_s=0.65, over_roll=0.16,
                 fwd_s=0.06, fwd_over=0.03, yaw_w=0.0, yaw_s=0.0, over_yaw=0.0,
                 side_w=0.0, side_s=0.0, side_over=0.0,
                 lift_w=0.02, lift_s=-0.01),
    "dagger": dict(arm_w=-0.55, arm_s=1.05, over_arm=0.10,
                   pitch_w=0.10, pitch_s=-0.30, over_pitch=-0.08,
                   roll_w=-0.35, roll_s=0.45, over_roll=0.08,
                   fwd_s=0.30, fwd_over=0.05, yaw_w=-0.12, yaw_s=0.10,
                   over_yaw=0.04, side_w=0.0, side_s=0.02, side_over=0.0,
                   lift_w=0.01, lift_s=0.01),
    "sword": dict(arm_w=-1.25, arm_s=0.95, over_arm=0.18,
                  pitch_w=0.30, pitch_s=-0.42, over_pitch=-0.12,
                  roll_w=-0.60, roll_s=0.90, over_roll=0.30,
                  fwd_s=0.12, fwd_over=0.04, yaw_w=-0.18, yaw_s=0.22,
                  over_yaw=0.08, side_w=-0.02, side_s=0.05, side_over=0.02,
                  lift_w=0.03, lift_s=-0.02),
    "two_handed_sword": dict(arm_w=-1.75, arm_s=1.25, over_arm=0.24,
                             pitch_w=0.42, pitch_s=-0.55, over_pitch=-0.16,
                             roll_w=-0.50, roll_s=0.75, over_roll=0.26,
                             fwd_s=0.18, fwd_over=0.07,
                             yaw_w=-0.22, yaw_s=0.28, over_yaw=0.10,
                             side_w=-0.03, side_s=0.06, side_over=0.02,
                             lift_w=0.05, lift_s=-0.03),
    "axe": dict(arm_w=-2.05, arm_s=1.55, over_arm=0.20,
                pitch_w=0.35, pitch_s=-0.55, over_pitch=-0.14,
                roll_w=-0.20, roll_s=0.25, over_roll=0.10,
                fwd_s=0.14, fwd_over=0.05, yaw_w=-0.08, yaw_s=0.12,
                over_yaw=0.04, side_w=-0.02, side_s=0.03, side_over=0.01,
                lift_w=0.04, lift_s=-0.03),
    "blunt": dict(arm_w=-1.55, arm_s=1.35, over_arm=-0.16,
                  pitch_w=0.25, pitch_s=-0.40, over_pitch=0.08,
                  roll_w=-0.10, roll_s=0.15, over_roll=0.06,
                  fwd_s=0.12, fwd_over=-0.03, yaw_w=-0.06, yaw_s=0.08,
                  over_yaw=0.02, side_w=-0.01, side_s=0.02, side_over=0.0,
                  lift_w=0.03, lift_s=-0.03),
    "fist": dict(arm_w=-0.45, arm_s=0.95, over_arm=0.08,
                 pitch_w=0.08, pitch_s=-0.12, over_pitch=-0.04,
                 roll_w=-0.20, roll_s=0.30, over_roll=0.10,
                 fwd_s=0.22, fwd_over=0.04, yaw_w=-0.10, yaw_s=0.16,
                 over_yaw=0.05, side_w=-0.02, side_s=0.03, side_over=0.01,
                 lift_w=0.01, lift_s=0.0),
    "polearm": dict(arm_w=-0.55, arm_s=0.42, over_arm=0.10,
                    pitch_w=0.16, pitch_s=0.30, over_pitch=0.05,
                    roll_w=-0.12, roll_s=0.10, over_roll=0.04,
                    fwd_s=0.60, fwd_over=0.10, yaw_w=0.10, yaw_s=-0.06,
                    over_yaw=0.02, side_w=0.0, side_s=0.01, side_over=0.0,
                    lift_w=0.02, lift_s=0.0),
    "sweep_polearm": dict(arm_w=-0.95, arm_s=0.75, over_arm=0.15,
                          pitch_w=0.22, pitch_s=-0.10, over_pitch=-0.06,
                          roll_w=-0.75, roll_s=0.85, over_roll=0.28,
                          fwd_s=0.26, fwd_over=0.06, yaw_w=-0.20, yaw_s=0.25,
                          over_yaw=0.10, side_w=-0.04, side_s=0.06,
                          side_over=0.02, lift_w=0.03, lift_s=-0.02),
    "staff": dict(arm_w=-1.05, arm_s=0.55, over_arm=-0.08,
                  pitch_w=0.28, pitch_s=-0.15, over_pitch=-0.05,
                  roll_w=-0.55, roll_s=0.55, over_roll=0.12,
                  fwd_s=0.20, fwd_over=0.04, yaw_w=-0.15, yaw_s=0.20,
                  over_yaw=0.06, side_w=-0.02, side_s=0.04, side_over=0.01,
                  lift_w=0.04, lift_s=-0.02),
    "thrown": dict(arm_w=-1.90, arm_s=1.10, over_arm=0.18,
                   pitch_w=0.20, pitch_s=-0.20, over_pitch=-0.08,
                   roll_w=-0.35, roll_s=0.50, over_roll=0.16,
                   fwd_s=0.22, fwd_over=0.06, yaw_w=-0.18, yaw_s=0.22,
                   over_yaw=0.08, side_w=-0.04, side_s=0.05,
                   side_over=0.02, lift_w=0.03, lift_s=-0.01),
    "bow": dict(arm_w=-0.60, arm_s=-0.05, over_arm=-0.12,
                pitch_w=0.12, pitch_s=-0.18, over_pitch=0.06,
                roll_w=-0.25, roll_s=0.20, over_roll=0.06,
                fwd_s=0.06, fwd_over=-0.02, yaw_w=-0.08, yaw_s=0.10,
                over_yaw=0.02, side_w=0.0, side_s=0.0, side_over=0.0,
                lift_w=0.02, lift_s=0.0),
    "crossbow": dict(arm_w=-0.50, arm_s=0.05, over_arm=-0.14,
                     pitch_w=0.20, pitch_s=-0.25, over_pitch=0.08,
                     roll_w=-0.05, roll_s=0.08, over_roll=0.04,
                     fwd_s=0.10, fwd_over=-0.03, yaw_w=-0.04, yaw_s=0.06,
                     over_yaw=0.02, side_w=0.0, side_s=0.0, side_over=0.0,
                     lift_w=0.03, lift_s=0.0),
    "unarmed": dict(arm_w=-0.50, arm_s=1.00, over_arm=0.10,
                    pitch_w=0.10, pitch_s=-0.15, over_pitch=-0.05,
                    roll_w=-0.15, roll_s=0.25, over_roll=0.08,
                    fwd_s=0.24, fwd_over=0.05, yaw_w=-0.10, yaw_s=0.14,
                    over_yaw=0.05, side_w=-0.02, side_s=0.03,
                    side_over=0.01, lift_w=0.01, lift_s=0.0),
}

_DEFAULT_HIT_FRACTION = 0.55

# ---------------------------------------------------------------------------
# Hilt / grip annotation (shared by the game and the weapon-fit harness)
# ---------------------------------------------------------------------------
#: Non-hilt surface may enter the hand/arm collider by at most this depth.
GRIP_TOLERANCE_M = 0.012
#: Extra held-space allowance above the guard/socket for the fingers that wrap
#: around the hilt (the fist is about 10 cm thick along the weapon axis).
GRIP_WRAP_M = 0.035

#: Held-space z bounds ``(z_min, z_max)`` of the hilt / grip zone, in metres.
#: Everything outside is blade, head, limb, tine or lash and must never cut
#: the hero.  Values come from the real held meshes' grip heights: blades stop
#: at the top of the guard, axes at the socket, polearms at the spearhead,
#: bows at the central grip, whips at the top of the handle.
_GRIP_BANDS: dict[str, tuple[float, float]] = {
    "dagger": (-0.051, 0.020), "poisoned_dagger": (-0.051, 0.020),
    "dirk": (-0.060, 0.030), "sai": (-0.052, 0.023),
    "assassins_blade": (-0.060, 0.030), "worn_shortsword": (-0.060, 0.029),
    "shortsword": (-0.058, 0.026), "sword": (-0.073, 0.033),
    "bastard_sword": (-0.130, 0.052), "longsword": (-0.092, 0.050),
    "scimitar": (-0.060, 0.029), "rapier": (-0.069, 0.037),
    "katana": (-0.150, 0.054), "wakizashi": (-0.085, 0.061),
    "ninjato": (-0.105, 0.075), "light_hammer": (-0.050, 0.170),
    "runic_blade": (-0.070, 0.035),
    "broadsword": (-0.135, 0.047), "greatsword": (-0.195, 0.079),
    "hand_axe": (-0.062, 0.190), "battle_axe": (-0.225, 0.576),
    "greataxe": (-0.260, 0.626), "tomahawk": (-0.053, 0.164),
    "pickaxe": (-0.046, 0.290),
    "cudgel": (-0.068, 0.150), "club": (-0.046, 0.200),
    "mace": (-0.050, 0.150), "flail": (-0.068, 0.100),
    "morning_star": (-0.046, 0.140), "war_hammer": (-0.260, 0.440),
    "throwing_club": (-0.046, 0.140), "throwing_hammer": (-0.053, 0.170),
    "spear": (-0.380, 0.720), "fishing_spear": (-0.260, 0.450),
    "trident": (-0.340, 0.645), "javelin": (-0.280, 0.480),
    "throwing_spear": (-0.300, 0.530), "glaive": (-0.380, 0.697),
    "quarterstaff": (-0.500, 0.740), "war_scythe": (-0.400, 0.555),
    "mage_staff": (-0.300, 0.580), "wand": (-0.050, 0.250),
    "dart": (-0.019, 0.070), "incendiary_dart": (-0.019, 0.070),
    "curare_dart": (-0.019, 0.070), "tipped_dart": (-0.019, 0.070),
    "throwing_knife": (-0.021, 0.045), "poisoned_throwing_knife": (-0.021, 0.045),
    "kunai": (-0.025, 0.070),
    "sling": (-0.034, 0.070),
    "bow": (-0.070, 0.070), "shortbow": (-0.060, 0.060),
    "longbow": (-0.070, 0.070), "composite_longbow": (-0.075, 0.075),
    "crossbow": (-0.046, 0.220), "light_crossbow": (-0.046, 0.170),
    "heavy_crossbow": (-0.046, 0.260),
    "whip": (-0.090, 0.240),
    "shuriken": (-0.030, 0.070), "boomerang": (-0.115, 0.050),
    "heavy_boomerang": (-0.115, 0.070), "bolas": (-0.060, 0.110),
    "throwing_stone": (-0.030, 0.120), "force_cube": (-0.070, 0.300),
    "knuckleduster": (-0.050, 0.215), "stone_gauntlet": (-0.050, 0.230),
}

#: Weapons worn in the palm / fist whose whole body is an allowed grip body:
#: flat thrown objects (shuriken, boomerang, stone, bolas, force cube), fist
#: weapons and a plain quarterstaff (all haft, no separate head).
_WHOLE_GRIP = frozenset({
    "shuriken", "boomerang", "heavy_boomerang", "bolas", "throwing_stone",
    "force_cube", "knuckleduster", "stone_gauntlet", "quarterstaff",
})

#: Local z of the off-hand grip on the two-handed weapons (metres).
_OFF_HAND_GRIP_Z: dict[str, float] = {
    "broadsword": -0.0819, "greatsword": -0.1170, "battle_axe": -0.1248,
    "war_hammer": -0.1326, "greataxe": -0.1482, "glaive": -0.1833,
    "war_scythe": -0.1833, "quarterstaff": -0.1716,
}


def off_hand_grip_z(weapon_key: str | None) -> float | None:
    """Local z of the second-hand grip, or None for one-handed weapons."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    return _OFF_HAND_GRIP_Z.get(stem)


def guard_height(stem: str) -> float:
    """Top of the guard (or socket) above the palm of a held weapon."""
    return _GRIP_BANDS.get(stem, (-0.08, 0.05))[1]


def grip_bounds(weapon_key: str | None) -> dict:
    """Explicit hilt annotation: held-space z band and tolerance."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    low, high = _GRIP_BANDS.get(stem, (-0.08, 0.05))
    whole = stem in _WHOLE_GRIP
    fam = weapon_family(stem)
    if not whole:
        # The hand / finger volume always spans about 8 cm around the palm
        # along the weapon axis; a hilt ending at the guard is still covered
        # by the wrapped fingers.
        low = min(low, -0.08)
        high = max(high, 0.08)
        if fam not in ("whip", "bow"):
            high += GRIP_WRAP_M
    return {"z_min": low, "z_max": high,
            "tolerance": GRIP_TOLERANCE_M,
            "whole": whole}


def hilt_segments(weapon_key: str | None) -> tuple[dict, ...]:
    """Named hilt segments (handle, guard, off-hand grip) of one weapon."""
    stem = split_upgrade(str(weapon_key or ""))[0]
    bounds = grip_bounds(stem)
    low, high = bounds["z_min"], bounds["z_max"]
    if stem in _WHOLE_GRIP:
        return ({"name": "palm_body", "z_min": low, "z_max": high},)
    if weapon_family(stem) == "whip":
        return ({"name": "handle", "z_min": low, "z_max": high},)
    segments = [{"name": "main_grip", "z_min": low, "z_max": high}]
    second = _OFF_HAND_GRIP_Z.get(stem)
    if second is not None:
        segments.append({"name": "off_hand_grip", "z_min": second - 0.055,
                         "z_max": second + 0.055})
    if weapon_family(stem) == "bow":
        segments[0]["name"] = "bow_grip"
    return tuple(segments)


def _smooth(t: float) -> float:
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)


def _resolve_family(name: str) -> str:
    return _CATEGORY_ALIASES.get(name, name)


def attack_pose(family: str, progress_t: float,
                hit_fraction: float | None = None) -> dict:
    """Pose offsets for ``family`` at normalized animation time ``progress_t``.

    ``hit_fraction`` is the fraction of the whole clip where the hit resolves
    (end of the snap phase); the rest of the clip is follow-through, hit-stop
    and recovery.  Values are relative to the carry pose.
    """
    fam = _resolve_family(str(family or "sword"))
    params = _ANIM.get(fam, _ANIM["sword"])
    t = min(1.0, max(0.0, float(progress_t)))
    hit = (_DEFAULT_HIT_FRACTION if hit_fraction is None
           else min(0.92, max(0.25, float(hit_fraction))))

    windup_end = hit * 0.50
    snap_end = hit
    # A short impact freeze (hit-stop) right after the snap; heavier weapons
    # hold it longer because their recovery span is longer.
    hold_end = snap_end + (1.0 - hit) * 0.12
    follow_end = snap_end + (1.0 - hit) * 0.42

    rec = 0.0
    if t <= windup_end:
        w = _smooth(t / windup_end) if windup_end > 1e-6 else 1.0
        s = ft = 0.0
        phase = "windup"
    elif t <= snap_end:
        span = max(1e-6, snap_end - windup_end)
        u = (t - windup_end) / span
        w = 1.0 - _smooth(u)
        s = _smooth(u)                  # arrives exactly with the damage
        ft = 0.0
        phase = "snap"
    elif t <= hold_end:
        w = 0.0
        s = 1.0
        ft = 0.0
        phase = "hit-stop"
    elif t <= follow_end:
        span = max(1e-6, follow_end - hold_end)
        u = (t - hold_end) / span
        w = 0.0
        s = 1.0 - 0.55 * _smooth(u)
        ft = math.sin(math.pi * u)
        phase = "follow-through"
    else:
        span = max(1e-6, 1.0 - follow_end)
        u = (t - follow_end) / span
        settle = 1.0 - _smooth(u)
        w = ft = 0.0
        s = 0.45 * settle
        rec = math.sin(u * math.tau * 1.1) * (1.0 - u) ** 2
        phase = "recovery"

    arm = params["arm_w"] * w + params["arm_s"] * s + params["over_arm"] * ft
    pitch = (params["pitch_w"] * w + params["pitch_s"] * s
             + params["over_pitch"] * ft)
    roll = (params["roll_w"] * w + params["roll_s"] * s
            + params["over_roll"] * ft + rec * 0.04)
    yaw = (params["yaw_w"] * w + params["yaw_s"] * s
           + params["over_yaw"] * ft)
    side = (params["side_w"] * w + params["side_s"] * s
            + params["side_over"] * ft)
    lift = params["lift_w"] * w + params["lift_s"] * s
    return {
        "arm": arm, "weapon_pitch": pitch, "forward": params["fwd_s"] * s
        + params["fwd_over"] * ft, "roll": roll, "yaw": yaw, "side": side,
        "lift": lift, "phase": phase, "windup": w, "strike": s,
        "follow": ft, "hit_fraction": hit,
    }


def play_weapon_attack_anim(category: str, progress_t: float) -> dict:
    """Backward-compatible wrapper around :func:`attack_pose`.

    Accepts both the old coarse categories (``blade``, ``ranged`` ...) and
    the detailed family names.  The returned dict keeps the established keys
    ``arm``, ``weapon_pitch``, ``forward`` and ``roll`` and adds the phase
    details.
    """
    return attack_pose(category, progress_t)
