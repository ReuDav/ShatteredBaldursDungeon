"""Hero attack choreography: body, alternating blows, abilities and combos.

``weapon_pose`` knows how a weapon family is held and swung.  This module adds
what the rest of the body does, turns repeated blows into a sequence, and gives
every class ability and gladiator combo its own movement.

Angles are radians in the hero's body space (he faces -Y).
Arm keys are ``(raise, across, lean, outward)`` as in ``weapon_pose._HOLD``;
left-arm keys are ``(raise, across)``; body keys are
``(lean, twist, stance, step, rise)``: lean + forward, twist + right shoulder
back, stance = half the angle between the legs, step / rise in tiles.
"""

from __future__ import annotations

from dataclasses import dataclass


# family: (wind-up body, strike body)
_BODY: dict[str, tuple[tuple, tuple]] = {
    "sword": ((-0.10, 0.45, 0.12, -0.04, 0.0), (0.20, -0.32, 0.42, 0.14, 0.0)),
    "dagger": ((-0.04, 0.50, 0.18, -0.05, 0.0), (0.26, -0.42, 0.55, 0.22, 0.0)),
    "axe": ((-0.20, 0.32, 0.12, -0.04, 0.02), (0.34, -0.28, 0.42, 0.12, 0.0)),
    "blunt": ((-0.18, 0.34, 0.12, -0.04, 0.02), (0.32, -0.28, 0.42, 0.12, 0.0)),
    "two_handed_sword": ((-0.16, 0.36, 0.18, -0.05, 0.02), (0.32, -0.30, 0.50, 0.16, 0.0)),
    "sweep_polearm": ((0.0, 0.55, 0.22, -0.03, 0.0), (0.12, -0.55, 0.42, 0.12, 0.0)),
    "polearm": ((-0.06, 0.50, 0.26, -0.08, 0.0), (0.16, -0.30, 0.58, 0.20, 0.0)),
    "staff": ((-0.12, 0.28, 0.10, -0.02, 0.02), (0.14, -0.28, 0.28, 0.07, 0.0)),
    "thrown": ((-0.16, 0.55, 0.24, -0.04, 0.0), (0.30, -0.45, 0.50, 0.12, 0.0)),
    "fist": ((0.06, 0.50, 0.20, -0.04, 0.0), (0.20, -0.55, 0.45, 0.18, 0.0)),
    "unarmed": ((0.06, 0.50, 0.20, -0.04, 0.0), (0.20, -0.55, 0.45, 0.18, 0.0)),
    "whip": ((-0.08, 0.40, 0.16, -0.03, 0.0), (0.14, -0.40, 0.34, 0.08, 0.0)),
    "bow": ((-0.05, 0.10, 0.28, 0.0, 0.0), (-0.09, 0.06, 0.28, -0.02, 0.0)),
    "crossbow": ((0.05, 0.0, 0.26, 0.0, 0.0), (-0.12, 0.0, 0.26, -0.05, 0.0)),
}


@dataclass(frozen=True)
class Move:
    """One movement; None keeps the weapon family's own keys."""

    wind: tuple | None = None           # right arm at the end of the wind-up
    hit: tuple | None = None            # right arm at the blow
    left_wind: tuple | None = None
    left_hit: tuple | None = None
    body_wind: tuple | None = None
    body_hit: tuple | None = None
    #: Two-handed weapon: (pitch, yaw, forward, up) at wind-up and blow.
    both_wind: tuple | None = None
    both_hit: tuple | None = None
    spin: float = 0.0                   # turns of the whole body
    recovery: float = 0.0               # seconds; 0 = the family's own
    trail: tuple | None = None          # colour of the weapon's streak
    wide: float = 1.0                   # width of that streak


# Second and third blow of a series; the first is the family's own.
_BACKHAND_BOTH = dict(both_wind=(-0.55, -0.95, 0.02, 0.24), both_hit=(0.95, 0.62, -0.10, 0.04),
                      body_wind=(-0.10, -0.42, 0.18, -0.04, 0.0),
                      body_hit=(0.28, 0.30, 0.46, 0.16, 0.0))
_OVERHEAD_BOTH = dict(both_wind=(-1.05, -0.40, 0.0, 0.40), both_hit=(1.25, -0.42, -0.14, -0.02),
                      body_wind=(-0.26, 0.10, 0.14, -0.04, 0.05),
                      body_hit=(0.44, -0.08, 0.52, 0.16, 0.0))
_SERIES: dict[str, tuple[Move, ...]] = {
    "sword": (Move(),
              Move(wind=(1.30, 0.80, 0.10, -0.50), hit=(0.92, -0.35, 1.40, 0.35),
                   body_wind=(-0.04, -0.42, 0.16, -0.03, 0.0),
                   body_hit=(0.18, 0.30, 0.40, 0.14, 0.0)),
              Move(wind=(2.35, -0.10, -0.75, 0.12), hit=(0.85, 0.15, 1.62, 0.0),
                   body_wind=(-0.24, 0.16, 0.12, -0.05, 0.04),
                   body_hit=(0.38, -0.12, 0.52, 0.18, 0.0))),
    "dagger": (Move(),
               Move(wind=(1.05, 0.75, 1.00, -0.40), hit=(1.15, -0.30, 1.45, 0.35),
                    body_wind=(0.04, -0.40, 0.22, -0.03, 0.0),
                    body_hit=(0.22, 0.32, 0.50, 0.20, 0.0))),
    "axe": (Move(),
            Move(wind=(1.85, 0.55, -0.30, -0.40), hit=(0.95, -0.25, 1.50, 0.22),
                 body_wind=(-0.12, -0.36, 0.16, -0.04, 0.0),
                 body_hit=(0.30, 0.26, 0.44, 0.14, 0.0))),
    "staff": (Move(),
              Move(wind=(1.25, 0.70, 0.20, -0.45), hit=(1.20, -0.25, 1.05, 0.30),
                   body_wind=(0.0, -0.34, 0.12, -0.02, 0.0),
                   body_hit=(0.12, 0.28, 0.28, 0.08, 0.0))),
    "polearm": (Move(),
                Move(wind=(2.05, -0.10, 1.62, 0.04), hit=(1.62, 0.12, 1.92, 0.0),
                     body_wind=(-0.18, 0.40, 0.22, -0.06, 0.04),
                     body_hit=(0.26, -0.26, 0.54, 0.18, 0.0))),
    "fist": (Move(),
             Move(wind=(0.95, 0.55, 0.0, 0.0), hit=(0.80, 0.50, 0.0, 0.0),
                  left_wind=(-0.45, 0.0), left_hit=(1.48, 0.30),
                  body_wind=(0.06, -0.50, 0.20, -0.04, 0.0),
                  body_hit=(0.20, 0.55, 0.45, 0.18, 0.0))),
    "two_handed_sword": (Move(), Move(**_BACKHAND_BOTH), Move(**_OVERHEAD_BOTH)),
    "sweep_polearm": (Move(), Move(both_wind=(-0.30, -1.10, 0.0, 0.10),
                                   both_hit=(1.00, 0.70, -0.10, 0.02),
                                   body_wind=(0.0, -0.50, 0.22, -0.03, 0.0),
                                   body_hit=(0.12, 0.50, 0.42, 0.12, 0.0))),
}
_SERIES["blunt"] = _SERIES["axe"]
_SERIES["unarmed"] = _SERIES["fist"]

GOLD, RED, ICE = (255, 220, 130), (255, 84, 64), (170, 224, 255)

_CRUSH = Move(wind=(2.55, 0.05, -0.95, 0.05), hit=(0.78, 0.10, 1.72, 0.0),
              left_wind=(2.40, 0.25), left_hit=(0.80, 0.30),
              both_wind=(-1.20, -0.42, 0.02, 0.46), both_hit=(1.42, -0.44, -0.16, -0.10),
              body_wind=(-0.32, 0.12, 0.16, -0.08, 0.16),
              body_hit=(0.52, -0.10, 0.66, 0.26, 0.0), recovery=0.42,
              trail=GOLD, wide=1.4)

MOVES: dict[str, Move] = {
    # -- Warrior
    "power_strike": _CRUSH,
    "shield_bash": Move(wind=(-0.30, -0.10, 0.20, 0.30), hit=(-0.55, -0.15, 0.10, 0.35),
                        left_wind=(0.35, 0.55), left_hit=(1.50, 0.42),
                        both_wind=(0.10, 0.20, 0.10, 0.05), both_hit=(0.60, -0.60, -0.16, 0.12),
                        body_wind=(0.02, -0.55, 0.26, -0.10, -0.02),
                        body_hit=(0.24, 0.62, 0.62, 0.34, 0.0), recovery=0.34),
    "battle_cry": Move(wind=(0.60, 0.30, 0.90, 0.0), hit=(2.75, -0.30, 0.0, 0.25),
                       left_wind=(0.60, 0.30), left_hit=(2.20, -0.65),
                       both_wind=(0.55, 0.0, 0.0, -0.05), both_hit=(-0.30, -0.35, 0.02, 0.44),
                       body_wind=(0.34, 0.0, 0.24, 0.0, 0.0),
                       body_hit=(-0.26, 0.0, 0.34, 0.0, 0.0), recovery=0.75),
    "kai": Move(wind=(0.70, 0.60, 0.60, -0.40), hit=(1.05, 0.75, 0.0, -1.25),
                left_wind=(0.60, 0.40), left_hit=(1.05, 0.55),
                both_wind=(0.30, 0.20, 0.0, 0.0), both_hit=(-0.05, 0.10, -0.06, 0.14),
                body_wind=(0.20, 0.10, 0.30, 0.0, 0.0),
                body_hit=(0.02, 0.0, 0.52, 0.0, 0.0), recovery=0.80),
    # -- Ranger
    "aimed_shot": Move(wind=(1.52, 0.10, 1.50, 0.0), hit=(1.55, 0.05, 1.46, 0.0),
                       left_wind=(1.35, 0.60), left_hit=(0.55, -0.70),
                       body_wind=(-0.05, 0.30, 0.34, 0.0, 0.0),
                       body_hit=(-0.10, 0.20, 0.34, -0.03, 0.0), recovery=0.35),
    "snare_trap": Move(wind=(1.30, 0.20, 1.20, 0.0), hit=(0.85, 0.35, 1.30, 0.0),
                       left_wind=(1.50, 0.30), left_hit=(0.95, 0.35),
                       both_wind=(0.40, 0.10, 0.0, 0.05), both_hit=(0.90, -0.10, -0.08, -0.16),
                       body_wind=(0.05, 0.10, 0.30, 0.02, 0.0),
                       body_hit=(0.95, 0.0, 0.95, 0.10, 0.0), recovery=0.45),
    "hunters_mark": Move(wind=(0.30, 0.0, 0.40, 0.15), hit=(0.25, -0.10, 0.30, 0.20),
                         left_wind=(0.60, 0.70), left_hit=(1.58, 0.36),
                         both_wind=(0.30, 0.45, 0.0, 0.0), both_hit=(0.30, 0.45, 0.0, 0.0),
                         body_wind=(-0.05, -0.30, 0.16, 0.0, 0.0),
                         body_hit=(0.08, 0.42, 0.34, 0.06, 0.0), recovery=0.40),
    # -- Sorceress
    "arcane_missile": Move(wind=(2.20, -0.25, -0.35, 0.10), hit=(1.45, 0.12, 1.30, 0.0),
                           left_wind=(1.60, -0.30), left_hit=(1.45, 0.30),
                           both_wind=(-0.70, 0.10, 0.0, 0.30), both_hit=(1.20, -0.45, -0.12, 0.10),
                           body_wind=(-0.18, 0.40, 0.18, -0.04, 0.03),
                           body_hit=(0.20, -0.30, 0.40, 0.12, 0.0), recovery=0.35,
                           trail=(196, 160, 255)),
    "frost_nova": Move(wind=(2.75, 0.10, 0.0, 0.0), hit=(0.80, 0.30, 0.05, 0.0),
                       left_wind=(2.60, 0.10), left_hit=(0.75, 0.35),
                       both_wind=(-0.35, -0.40, 0.0, 0.44), both_hit=(0.25, -0.42, -0.10, -0.12),
                       body_wind=(-0.14, 0.0, 0.10, 0.0, 0.16),
                       body_hit=(0.40, 0.0, 0.62, 0.0, 0.0), recovery=0.55, trail=ICE),
    "chain_lightning": Move(wind=(2.70, -0.20, 0.10, 0.10), hit=(1.50, 0.05, 1.40, 0.0),
                            left_wind=(2.70, -0.20), left_hit=(1.50, 0.05),
                            both_wind=(-0.55, -0.35, 0.0, 0.42), both_hit=(1.35, -0.42, -0.12, 0.10),
                            body_wind=(-0.24, 0.0, 0.16, -0.02, 0.05),
                            body_hit=(0.24, 0.0, 0.44, 0.10, 0.0), recovery=0.50,
                            trail=(176, 208, 255)),
    # -- Rogue
    "backstab": Move(wind=(2.10, -0.05, 1.55, 0.0), hit=(1.05, 0.25, 1.95, 0.0),
                     left_wind=(1.60, 0.10), left_hit=(0.30, -0.35),
                     both_wind=(-0.90, -0.40, 0.0, 0.36), both_hit=(1.35, -0.42, -0.16, 0.0),
                     body_wind=(0.34, 0.45, 0.62, -0.10, 0.0),
                     body_hit=(0.36, -0.42, 0.78, 0.36, 0.0), recovery=0.32, trail=RED),
    "smoke_bomb": Move(wind=(0.40, 0.10, 0.60, 0.1), hit=(0.55, 0.20, 0.70, 0.1),
                       left_wind=(2.50, 0.0), left_hit=(0.55, 0.25),
                       both_wind=(0.30, 0.40, 0.0, 0.0), both_hit=(0.50, 0.30, 0.0, -0.04),
                       body_wind=(-0.12, -0.30, 0.14, 0.0, 0.03),
                       body_hit=(0.50, 0.30, 0.70, 0.0, 0.0), recovery=0.40),
    "shadow_step": Move(wind=(0.90, 0.75, 1.10, -0.3), hit=(-0.40, -0.35, 1.35, 0.35),
                        left_wind=(1.00, 0.75), left_hit=(-0.50, -0.35),
                        both_wind=(0.50, 0.20, 0.0, 0.0), both_hit=(0.95, 0.40, -0.02, -0.04),
                        body_wind=(0.45, 0.0, 0.62, -0.05, 0.0),
                        body_hit=(0.62, 0.0, 0.85, 0.12, 0.0), recovery=0.38),
    # -- Rogue talents and mask paths
    "roll": Move(wind=(0.90, 0.60, 0.90, 0.0), hit=(1.10, 0.75, 1.20, 0.0),
                 left_wind=(0.90, 0.60), left_hit=(1.10, 0.75),
                 both_wind=(0.60, 0.20, 0.0, -0.10), both_hit=(1.00, 0.35, -0.10, -0.20),
                 body_wind=(0.60, 0.0, 0.70, 0.0, -0.10),
                 body_hit=(1.15, 0.0, 1.00, 0.10, -0.22), recovery=0.42),
    "knife_fan": Move(wind=(1.20, 1.05, 0.90, -0.60), hit=(1.35, -0.75, 1.45, 0.45),
                      left_wind=(1.20, 0.90), left_hit=(1.35, -0.60),
                      both_wind=(0.40, -0.90, 0.0, 0.16), both_hit=(1.20, 0.80, -0.10, 0.06),
                      body_wind=(0.20, -0.65, 0.40, -0.05, 0.0),
                      body_hit=(0.16, 0.55, 0.62, 0.08, 0.0), recovery=0.36,
                      trail=(214, 220, 236), wide=1.2),
    "decoy": Move(wind=(1.50, 0.75, 0.30, 0.0), hit=(1.55, -0.70, 0.30, 0.0),
                  left_wind=(1.50, 0.75), left_hit=(1.55, -0.70),
                  both_wind=(0.20, 0.0, 0.0, 0.20), both_hit=(-0.10, -0.60, 0.0, 0.30),
                  body_wind=(0.16, 0.0, 0.20, 0.0, 0.0),
                  body_hit=(-0.10, 0.0, 0.46, 0.0, 0.03), recovery=0.45),
    "death_mark": Move(wind=(0.50, 0.40, 0.70, 0.0), hit=(1.55, 0.05, 1.55, 0.0),
                       left_wind=(0.20, 0.10), left_hit=(-0.30, -0.25),
                       both_wind=(0.40, 0.30, 0.0, 0.0), both_hit=(1.45, -0.30, -0.12, 0.10),
                       body_wind=(-0.10, 0.30, 0.16, -0.04, 0.0),
                       body_hit=(0.20, -0.28, 0.48, 0.14, 0.0), recovery=0.40, trail=RED),
    "shadow_cloak": Move(wind=(1.60, -0.35, 0.80, 0.0), hit=(0.70, 0.85, 0.90, -0.60),
                         left_wind=(1.60, -0.35), left_hit=(0.70, 0.85),
                         both_wind=(-0.20, -0.40, 0.0, 0.30), both_hit=(0.80, 0.50, 0.0, -0.06),
                         body_wind=(-0.10, -0.45, 0.18, 0.0, 0.04),
                         body_hit=(0.48, 0.35, 0.66, 0.0, 0.0), recovery=0.48),
    "freerun": Move(wind=(-0.40, 0.10, 1.10, 0.0), hit=(-0.75, -0.10, 1.35, 0.0),
                    left_wind=(0.80, 0.15), left_hit=(1.05, 0.20),
                    both_wind=(0.30, 0.10, 0.0, 0.0), both_hit=(0.55, 0.30, 0.0, -0.05),
                    body_wind=(0.35, 0.0, 0.75, -0.05, 0.0),
                    body_hit=(0.58, 0.0, 1.05, 0.10, 0.0), recovery=0.30),
    "blade_rush": Move(wind=(0.95, 0.95, 1.45, -0.55), hit=(1.05, -0.85, 1.60, 0.60),
                       left_wind=(0.50, 0.30), left_hit=(-0.60, -0.40),
                       both_wind=(0.55, -0.85, 0.0, 0.05), both_hit=(1.10, 0.95, -0.12, 0.0),
                       body_wind=(0.40, -0.55, 0.80, -0.08, 0.0),
                       body_hit=(0.62, 0.50, 1.00, 0.36, 0.0), recovery=0.40,
                       trail=(150, 232, 198), wide=1.5),
    # -- Gladiator combos
    "cleave": Move(wind=(1.50, -0.60, 1.10, 0.40), hit=(1.45, 0.20, 1.50, 0.0),
                   both_wind=(1.05, 0.90, 0.0, 0.10), both_hit=(1.35, 0.40, -0.06, 0.06),
                   body_wind=(0.05, 0.50, 0.30, 0.0, 0.0),
                   body_hit=(0.10, -0.20, 0.46, 0.0, 0.0), spin=1.0, recovery=0.45,
                   trail=(255, 206, 140), wide=1.3),
    "clobber": _CRUSH,
    "slam": _CRUSH,
    "parry": Move(wind=(1.30, 0.85, -0.10, -0.90), hit=(1.05, -0.35, 1.40, 0.30),
                  left_wind=(1.40, 0.55), left_hit=(0.60, 0.40),
                  both_wind=(0.0, -0.80, -0.04, 0.16), both_hit=(0.95, 0.60, -0.10, 0.04),
                  body_wind=(-0.08, -0.40, 0.36, -0.08, 0.0),
                  body_hit=(0.18, 0.34, 0.44, 0.14, 0.0), recovery=0.35,
                  trail=(150, 212, 250)),
    "shockwave": Move(wind=(2.70, 0.05, 0.10, 0.0), hit=(0.70, 0.25, 1.75, 0.0),
                      left_wind=(2.60, 0.10), left_hit=(0.75, 0.30),
                      both_wind=(-1.10, -0.42, 0.0, 0.46), both_hit=(1.50, -0.44, -0.14, -0.14),
                      body_wind=(-0.24, 0.0, 0.14, 0.0, 0.26),
                      body_hit=(0.60, 0.0, 0.72, 0.06, 0.0), recovery=0.50,
                      trail=(184, 172, 255), wide=1.4),
    "crush": _CRUSH,
    "execution": Move(wind=(2.60, -0.35, -1.05, 0.25), hit=(0.80, 0.45, 1.70, -0.1),
                      left_wind=(2.30, 0.35), left_hit=(0.70, 0.10),
                      both_wind=(-1.25, 0.05, 0.02, 0.46), both_hit=(1.45, -0.80, -0.16, -0.08),
                      body_wind=(-0.36, 0.40, 0.20, -0.10, 0.20),
                      body_hit=(0.56, -0.40, 0.72, 0.32, 0.0), recovery=0.55,
                      trail=RED, wide=1.7),
}
MOVES["zap"] = Move(wind=(1.95, 0.35, 0.35, 0.10), hit=(1.52, 0.02, 1.50, 0.0),
                    left_wind=(0.35, 0.25), left_hit=(-0.25, -0.20),
                    both_wind=(-0.20, -0.30, 0.0, 0.30), both_hit=(1.40, -0.20, -0.08, 0.10),
                    body_wind=(-0.14, 0.28, 0.16, -0.03, 0.02),
                    body_hit=(0.18, -0.24, 0.46, 0.12, 0.0), recovery=0.34,
                    trail=(214, 206, 250))
MOVES["throw"] = Move(wind=(2.45, -0.20, -0.60, 0.12), hit=(1.20, 0.25, 1.35, 0.0),
                      body_wind=(-0.16, 0.55, 0.24, -0.04, 0.0),
                      body_hit=(0.30, -0.45, 0.50, 0.12, 0.0), recovery=0.26)
# The other talents move like a relative: no second set of poses to keep.
MOVES.update({new: MOVES[old] for new, old in {
    "charge": "blade_rush", "improvised_throw": "throw", "ground_slam": "slam",
    "shield_wall": "shield_bash", "heroic_leap": "shockwave", "arena_king": "battle_cry",
    "sword_wind": "cleave", "spark_spray": "arcane_missile", "blink": "shadow_step",
    "mana_shield": "frost_nova", "gravity_well": "chain_lightning",
    "meteor": "frost_nova", "raise_skeleton": "frost_nova", "dark_bond": "decoy",
    "bone_blast": "death_mark", "blood_pact": "kai", "hex": "death_mark",
    "evasive_hop": "aimed_shot", "triple_shot": "aimed_shot", "seer_shot": "aimed_shot",
    "thorn_net": "snare_trap", "arrow_rain": "aimed_shot", "overgrowth": "snare_trap",
    "forest_wrath": "battle_cry", "headshot": "aimed_shot",
    # the dwarf king's crown
    "crown_leap": "shockwave", "crown_shockwave": "power_strike", "crown_endure": "shield_bash",
    "crown_blast": "frost_nova", "crown_wild_magic": "chain_lightning", "crown_beacon": "snare_trap",
    "crown_smoke": "smoke_bomb", "crown_verdict": "death_mark", "crown_clone": "decoy",
    "crown_blades": "knife_fan", "crown_nature": "battle_cry", "crown_hawk": "hunters_mark"}.items()})
COMBO_WINDUP = 0.16                     # combos land at once; show a short draw


# --- single weapons -----------------------------------------------------------
# What a weapon is made for decides how it moves: points are thrust, edges are
# drawn through the target, heads fall on it.  The rest uses its family's blows.
def _cut(wind, hit, lean=(-0.10, 0.20), twist=(0.45, -0.32), stance=(0.14, 0.42), step=(-0.04, 0.14), rise=0.0):
    return Move(wind=wind, hit=hit, body_wind=(lean[0], twist[0], stance[0], step[0], rise),
                body_hit=(lean[1], twist[1], stance[1], step[1], 0.0))


def _heave(wind, hit, lean=(-0.18, 0.34), twist=(0.36, -0.30), stance=(0.18, 0.50), step=(-0.05, 0.16), rise=0.02):
    return Move(both_wind=wind, both_hit=hit, body_wind=(lean[0], twist[0], stance[0], step[0], rise),
                body_hit=(lean[1], twist[1], stance[1], step[1], 0.0))


_THRUST = _cut((-0.40, 0.00, 1.40, 0.06), (1.42, 0.20, 1.52, 0.0), (-0.02, 0.20), (0.50, -0.42), (0.18, 0.56), (-0.06, 0.24))
_HIGH_THRUST = _cut((0.85, -0.15, 1.35, 0.10), (1.66, 0.12, 1.76, 0.0), (-0.06, 0.16), (0.40, -0.36), (0.16, 0.50), (-0.04, 0.20))
_FALLING = _cut((2.50, 0.00, -0.90, 0.05), (0.82, 0.12, 1.66, 0.0), (-0.24, 0.40), (0.16, -0.14), (0.14, 0.50), (-0.05, 0.16), 0.04)
_OVERHEAD, _BACKHAND = Move(**_OVERHEAD_BOTH), Move(**_BACKHAND_BOTH)
_SHORT = (Move(), _THRUST)
_BY_WEAPON: dict[str, tuple[Move, ...]] = {
    # From the shoulder to the hip, up again from the hip, then level.
    "katana": (_cut((2.35, -0.20, -0.70, 0.20), (0.72, 0.52, 1.35, -0.12), (-0.16, 0.26), (0.40, -0.38), (0.16, 0.52), (-0.05, 0.18), 0.03),
               _cut((0.55, 0.80, 1.20, -0.55), (1.80, -0.45, 0.70, 0.45), (0.10, 0.02), (-0.42, 0.36), (0.30, 0.42), (-0.02, 0.14)),
               _cut((1.25, -0.80, 1.20, 0.75), (1.15, 0.65, 1.48, -0.35), (0.02, 0.16), (0.62, -0.55), (0.26, 0.50), (-0.04, 0.18))),
    # The same edge on a short arm: quick slashes out of the wrist, no thrust.
    "wakizashi": (_cut((1.65, -0.42, -0.10, 0.42), (0.92, 0.52, 1.28, -0.15), (-0.04, 0.20), (0.40, -0.38), (0.18, 0.48), (-0.05, 0.20)),
                  _cut((1.10, 0.85, 0.55, -0.60), (1.05, -0.42, 1.32, 0.45), (0.02, 0.18), (-0.44, 0.34), (0.20, 0.46), (-0.03, 0.18)),
                  _cut((0.50, -0.55, 1.10, 0.55), (1.60, 0.40, 0.85, -0.25), (0.08, 0.06), (0.48, -0.30), (0.26, 0.42), (-0.04, 0.16))),
    "ninjato": (Move(), _THRUST, _cut((1.30, 0.80, 0.10, -0.50), (0.92, -0.35, 1.40, 0.35), (-0.04, 0.18), (-0.42, 0.30))),
    # A fencer's lunge: the whole body follows the point.
    "rapier": (_cut((-0.30, 0.05, 1.46, 0.05), (1.50, 0.18, 1.56, 0.0), (0.0, 0.18), (0.55, -0.48), (0.20, 0.74), (-0.10, 0.34)),
               _HIGH_THRUST,
               _cut((0.25, 0.35, 1.42, -0.10), (1.22, -0.04, 1.44, 0.05), (0.04, 0.24), (-0.20, -0.34), (0.22, 0.66), (-0.08, 0.28))),
    "shortsword": _SHORT, "worn_shortsword": _SHORT,
    "sai": (_THRUST, _HIGH_THRUST), "dirk": (_THRUST, _HIGH_THRUST),
    "assassins_blade": (_THRUST, _SERIES["dagger"][1]),
    # Wide round cuts that never stop.
    "scimitar": (_cut((1.55, -0.90, 0.45, 0.80), (1.02, 0.60, 1.42, -0.32), (-0.02, 0.18), (0.62, -0.50), (0.18, 0.46), (-0.04, 0.16)),
                 _cut((1.35, 0.92, 0.45, -0.75), (1.00, -0.52, 1.38, 0.45), (0.0, 0.18), (-0.56, 0.44), (0.18, 0.46), (-0.03, 0.16)),
                 _SERIES["sword"][2]),
    # Hooks: reach over and pull back in.
    "sickle": (_cut((1.50, -0.75, 0.25, 0.70), (0.82, 0.66, 1.00, -0.45), (-0.06, 0.16), (0.48, -0.44)),
               _cut((2.20, 0.00, -0.50, 0.10), (0.80, 0.22, 1.20, 0.0), (-0.18, 0.28), (0.18, -0.20))),
    "pickaxe": (_FALLING,), "light_hammer": (_FALLING, _SERIES["blunt"][1]),
    # The chain swings out far behind the shoulder first.
    "flail": (_cut((2.65, -0.40, -1.05, 0.50), (0.92, 0.36, 1.66, -0.08), (-0.26, 0.38), (0.52, -0.40), (0.14, 0.50), (-0.06, 0.18), 0.03),
              _cut((1.90, 0.88, -0.35, -0.80), (1.05, -0.42, 1.52, 0.42), (-0.10, 0.28), (-0.50, 0.40), (0.18, 0.48), (-0.04, 0.16))),
    "battle_axe": (Move(), _BACKHAND, _OVERHEAD),
    "greataxe": (_OVERHEAD, Move(), _BACKHAND),
    "war_hammer": (_OVERHEAD, _heave((-0.50, 0.55, 0.02, 0.22), (1.00, -0.90, -0.10, 0.02), twist=(0.55, -0.50))),
    "glaive": (_SERIES["sweep_polearm"][0], _SERIES["sweep_polearm"][1], _OVERHEAD),
    # Reaping: low and level, to and fro.
    "war_scythe": (_heave((0.25, 0.62, 0.0, 0.08), (1.12, -1.10, -0.10, -0.04), (0.06, 0.24), (0.66, -0.60), (0.24, 0.48)),
                   _heave((0.30, -1.10, 0.0, 0.08), (1.10, 0.66, -0.10, -0.04), (0.06, 0.24), (-0.56, 0.58), (0.24, 0.48))),
    # One end, the other end, and the butt straight ahead.
    "quarterstaff": (*_SERIES["sweep_polearm"],
                     _heave((0.85, -0.10, 0.16, 0.08), (1.20, -0.24, -0.20, 0.10), (-0.04, 0.22), (0.40, -0.34), (0.22, 0.56), (-0.08, 0.24))),
}


def blow(family: str, count: int, weapon: str | None = None) -> Move:
    """The ``count``-th blow in a row with a weapon, or with one of its family."""
    series = _BY_WEAPON.get(weapon or "") or _SERIES.get(family)
    return series[count % len(series)] if series else _PLAIN


_PLAIN = Move()


def move_for(key: str | None, family: str, count: int = 0, weapon: str | None = None) -> Move:
    return MOVES[key] if key in MOVES else blow(family, count, weapon)


def body_pose(move: Move, family: str, w: float, s: float) -> tuple:
    """``(lean, twist, stance, step, rise)`` for the attack weights."""
    wind, hit = _BODY.get(family, _BODY["sword"])
    wind, hit = move.body_wind or wind, move.body_hit or hit
    return tuple(a * w + b * s for a, b in zip(wind, hit))


def left_arm(move: Move, w: float, s: float, rest: float) -> tuple[float, float] | None:
    """``(raise, across)`` of the free arm, or None when the move leaves it."""
    if move.left_wind is None:
        return None
    start = (-rest, 0.0)                # ``rest`` is the arm's current pitch
    return tuple(r + (a - r) * w + (b - r) * s
                 for r, a, b in zip(start, move.left_wind, move.left_hit))
