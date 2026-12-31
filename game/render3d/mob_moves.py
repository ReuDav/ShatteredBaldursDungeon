"""How the creatures move: standing, walking, striking and dying.

Every clip is a short list of key poses (see :mod:`mob_rig`).  An attack clip
runs from 0 to 2: the blow lands at exactly 1, when the engine deals the
damage.  A death clip runs from 0 to 1 and may also grey, flatten or fade the
body.  A creature owns several attack clips and takes turns with them.

The key poses follow the original sprites: the ghoul crumples onto its knees,
the thief leaves an empty hood, the scorpion drowns in its own green blood, the
spinner swells and bursts, of the skeleton only the skull remains.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np

from game.render3d.lash import AT_REST, settle
from game.render3d.mob_rig import FREE, Pose, Rig, added, blend, mirrored, posed


def _ease(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _ramp(a: float, b: float, x: float) -> float:
    return _ease(min(1.0, max(0.0, (x - a) / (b - a))))


def _sq(flat: float, wide: float) -> tuple:
    """Height and width of a soft body, written like a bone (see ``bend``)."""
    return 0.0, 0.0, 0.0, wide - 1.0, flat - 1.0, 0.0


def play(clip, t: float) -> Pose:
    """The pose of a clip at ``t``; before the first key it grows out of rest."""
    before, pose = 0.0, {}
    for moment, key in clip:
        if t <= moment:
            share = (t - before) / max(1e-6, moment - before)
            # The last stretch before the blow snaps, everything else glides.
            share = share ** 1.8 if moment == 1.0 else _ease(share)
            return blend(pose, key, share)
        before, pose = moment, key
    return pose


# ---------------------------------------------------------------------------
# People: root > hips > chest > head, armL/R > foreL/R > weapon, legL/R > shinL/R
# ---------------------------------------------------------------------------
_CHOP = ((0.72, dict(chest=(14, 0, -20), head=(-8, 0, 12), armR=(168, -10, 0), foreR=(48, 0, 0),
                     weapon=(18, 0, 0), armL=(-20, 12, 0), foreL=(30, 0, 0), root=(0, 0, 0, 0, -.05, .01),
                     legR=(-14, 0, 0), legL=(12, 0, 0))),
         (1.0, dict(chest=(-30, 0, 18), head=(14, 0, -8), armR=(66, 0, 12), foreR=(6, 0, 0),
                    weapon=(-82, 0, 0), armL=(-38, 14, 0), foreL=(20, 0, 0), root=(0, 0, 0, 0, .13, -.03),
                    legR=(26, 0, 0), shinR=(-24, 0, 0), legL=(-24, 0, 0))),
         (1.35, dict(chest=(-32, 0, 20), head=(14, 0, -8), armR=(52, 0, 14), foreR=(4, 0, 0),
                     weapon=(-84, 0, 0), armL=(-34, 14, 0), root=(0, 0, 0, 0, .12, -.03),
                     legR=(26, 0, 0), shinR=(-24, 0, 0), legL=(-24, 0, 0))),
         (2.0, {}))
_SLASH = ((0.72, dict(chest=(6, 0, -52), head=(0, 0, 38), armR=(42, -74, -16), foreR=(38, 0, 0),
                      weapon=(-24, 0, -34), armL=(38, 14, 0), foreL=(46, 0, 0), root=(0, 0, 0, 0, -.04, 0),
                      legR=(-18, 0, 0), legL=(14, 0, 0))),
          (1.0, dict(chest=(-14, 0, 44), head=(6, 0, -30), armR=(82, -8, 40), foreR=(6, 0, 0),
                     weapon=(-80, 0, 26), armL=(-30, 26, 0), foreL=(24, 0, 0), root=(0, 0, 0, 0, .12, -.02),
                     legR=(24, 0, 0), shinR=(-18, 0, 0), legL=(-22, 0, 0))),
          (1.35, dict(chest=(-12, 0, 58), head=(6, 0, -42), armR=(70, 10, 58), foreR=(18, 0, 0),
                      weapon=(-78, 0, 40), armL=(-26, 24, 0), root=(0, 0, 0, 0, .11, -.02),
                      legR=(24, 0, 0), shinR=(-18, 0, 0), legL=(-22, 0, 0))),
          (2.0, {}))
_STAB = ((0.72, dict(chest=(8, 0, -34), head=(-4, 0, 26), armR=(-42, -8, 0), foreR=(104, 0, 0),
                     weapon=(-60, 0, 0), armL=(56, 10, 0), foreL=(34, 0, 0), root=(0, 0, 0, 0, -.06, -.02),
                     legR=(-20, 0, 0), legL=(16, 0, 0), shinL=(-14, 0, 0))),
         (1.0, dict(chest=(-16, 0, 26), head=(10, 0, -18), armR=(86, 0, 8), foreR=(4, 0, 0),
                    weapon=(-76, 0, -20), armL=(-46, 16, 0), foreL=(20, 0, 0), root=(0, 0, 0, 0, .17, -.05),
                    legR=(38, 0, 0), shinR=(-38, 0, 0), legL=(-34, 0, 0))),
         (1.3, dict(chest=(-16, 0, 26), head=(10, 0, -18), armR=(86, 0, 8), foreR=(4, 0, 0),
                    weapon=(-76, 0, -20), armL=(-42, 16, 0), foreL=(20, 0, 0), root=(0, 0, 0, 0, .16, -.05),
                    legR=(38, 0, 0), shinR=(-38, 0, 0), legL=(-34, 0, 0))),
         (2.0, {}))
_GUARD = dict(armL=(38, 6, 14), foreL=(96, 0, 0), armR=(38, -6, -14), foreR=(96, 0, 0))
_PUNCH = ((0.65, added(_GUARD, dict(chest=(4, 0, -30), head=(0, 0, 22), armR=(-52, -8, 0), foreR=(14, 0, 0),
                                    root=(0, 0, 0, 0, -.03, -.01), legR=(-14, 0, 0), legL=(12, 0, 0)))),
          (1.0, dict(chest=(-12, 0, 36), head=(6, 0, -28), armR=(90, 0, 6), foreR=(2, 0, 0),
                     armL=(24, 10, 10), foreL=(112, 0, 0), root=(0, 0, 0, 0, .14, -.02),
                     legR=(24, 0, 0), shinR=(-26, 0, 0), legL=(-26, 0, 0))),
          (1.25, dict(chest=(-12, 0, 36), head=(6, 0, -28), armR=(90, 0, 6), foreR=(2, 0, 0),
                      armL=(24, 10, 10), foreL=(112, 0, 0), root=(0, 0, 0, 0, .13, -.02),
                      legR=(24, 0, 0), shinR=(-26, 0, 0), legL=(-26, 0, 0))),
          (2.0, {}))
_KICK = ((0.65, added(_GUARD, dict(chest=(12, 0, 18), head=(-10, 0, -12), legR=(86, 0, 0), shinR=(-112, 0, 0),
                                   root=(0, 0, 0, 0, -.02, .02), legL=(-6, 0, 0)))),
         (1.0, dict(chest=(30, 0, -12), head=(-24, 0, 8), legR=(104, 0, 0), shinR=(-2, 0, 0),
                    legL=(-14, 0, 0), armL=(46, 20, 0), foreL=(70, 0, 0), armR=(-30, -34, 0),
                    foreR=(40, 0, 0), root=(0, 0, 0, 0, .12, .02))),
         (1.3, dict(chest=(30, 0, -12), head=(-24, 0, 8), legR=(102, 0, 0), shinR=(-6, 0, 0),
                    legL=(-14, 0, 0), armL=(46, 20, 0), foreL=(70, 0, 0), armR=(-30, -34, 0),
                    foreR=(40, 0, 0), root=(0, 0, 0, 0, .11, .02))),
         (2.0, {}))
_CLAW = ((0.7, dict(chest=(12, 0, -40), head=(-6, 0, 30), armR=(128, -40, 0), foreR=(44, 0, 0),
                    armL=(18, 12, 0), foreL=(40, 0, 0), root=(0, 0, 0, 0, -.05, .01),
                    legR=(-16, 0, 0), legL=(14, 0, 0))),
         (1.0, dict(chest=(-24, 0, 40), head=(14, 0, -30), armR=(58, 6, 34), foreR=(16, 0, 0),
                    armL=(-34, 16, 0), foreL=(30, 0, 0), root=(0, 0, 0, 0, .15, -.03),
                    legR=(28, 0, 0), shinR=(-30, 0, 0), legL=(-28, 0, 0))),
         (1.3, dict(chest=(-24, 0, 50), head=(14, 0, -36), armR=(40, 12, 40), foreR=(20, 0, 0),
                    armL=(-34, 16, 0), foreL=(30, 0, 0), root=(0, 0, 0, 0, .14, -.03),
                    legR=(28, 0, 0), shinR=(-30, 0, 0), legL=(-28, 0, 0))),
         (2.0, {}))
_BITE = ((0.7, dict(chest=(16, 0, 0), head=(26, 0, 0), jaw=(-26, 0, 0), armL=(74, 34, 0), foreL=(36, 0, 0),
                    armR=(74, -34, 0), foreR=(36, 0, 0), root=(0, 0, 0, 0, -.06, .01),
                    legR=(-14, 0, 0), legL=(10, 0, 0))),
         (1.0, dict(chest=(-38, 0, 0), head=(18, 0, 14), jaw=(4, 0, 0), armL=(98, 4, 0), foreL=(30, 0, 0),
                    armR=(98, -4, 0), foreR=(30, 0, 0), root=(0, 0, 0, 0, .19, -.04),
                    legR=(30, 0, 0), shinR=(-34, 0, 0), legL=(-26, 0, 0))),
         (1.35, dict(chest=(-36, 0, 0), head=(16, 0, -16), jaw=(2, 0, 0), armL=(96, 4, 0), foreL=(34, 0, 0),
                     armR=(96, -4, 0), foreR=(34, 0, 0), root=(0, 0, 0, 0, .17, -.04),
                     legR=(30, 0, 0), shinR=(-34, 0, 0), legL=(-26, 0, 0))),
         (2.0, {}))
_SLAM = ((0.75, dict(chest=(18, 0, 0), head=(-10, 0, 0), armL=(172, 8, 0), armR=(172, -8, 0), foreL=(22, 0, 0),
                     foreR=(22, 0, 0), root=(0, 0, 0, 0, -.03, .04), legL=(4, 0, 0), legR=(-4, 0, 0))),
         (1.0, dict(chest=(-42, 0, 0), head=(20, 0, 0), armL=(64, 4, 0), armR=(64, -4, 0), foreL=(6, 0, 0),
                    foreR=(6, 0, 0), root=(0, 0, 0, 0, .10, -.05), legL=(20, 0, 0), shinL=(-26, 0, 0),
                    legR=(20, 0, 0), shinR=(-26, 0, 0))),
         (1.4, dict(chest=(-44, 0, 0), head=(20, 0, 0), armL=(58, 4, 0), armR=(58, -4, 0), foreL=(4, 0, 0),
                    foreR=(4, 0, 0), root=(0, 0, 0, 0, .09, -.05), legL=(20, 0, 0), shinL=(-26, 0, 0),
                    legR=(20, 0, 0), shinR=(-26, 0, 0))),
         (2.0, {}))
_HOOK = ((0.72, dict(chest=(4, 0, -48), head=(0, 0, 34), armR=(46, -70, 0), foreR=(52, 0, 0), armL=(20, 8, 0),
                     root=(0, 0, 0, 0, -.03, 0), legR=(-12, 0, 0), legL=(10, 0, 0))),
         (1.0, dict(chest=(-14, 0, 46), head=(6, 0, -32), armR=(80, -14, 44), foreR=(26, 0, 0), armL=(-20, 14, 0),
                    root=(0, 0, 0, 0, .11, -.02), legR=(20, 0, 0), shinR=(-16, 0, 0), legL=(-18, 0, 0))),
         (1.35, dict(chest=(-12, 0, 56), head=(6, 0, -40), armR=(70, 0, 60), foreR=(30, 0, 0), armL=(-20, 14, 0),
                     root=(0, 0, 0, 0, .10, -.02), legR=(20, 0, 0), shinR=(-16, 0, 0), legL=(-18, 0, 0))),
         (2.0, {}))
_ZAP = ((0.8, dict(chest=(10, 0, -26), head=(-4, 0, 20), armR=(28, -20, 0), foreR=(112, 0, 0), armL=(44, 16, 0),
                   foreL=(60, 0, 0), root=(0, 0, 0, 0, -.02, .02), robe=(3, 0, 0))),
        (1.0, dict(chest=(-14, 0, 24), head=(8, 0, -18), armR=(94, 0, 4), foreR=(4, 0, 0), weapon=(-30, 0, 0),
                   armL=(-24, 16, 0), foreL=(30, 0, 0), root=(0, 0, 0, 0, .05, 0), robe=(-5, 0, 0))),
        (1.4, dict(chest=(-12, 0, 24), head=(8, 0, -18), armR=(98, 0, 4), foreR=(6, 0, 0), weapon=(-26, 0, 0),
                   armL=(-20, 16, 0), foreL=(30, 0, 0), root=(0, 0, 0, 0, .04, 0), robe=(-4, 0, 0))),
        (2.0, {}))
_SUMMON = ((0.8, dict(chest=(16, 0, 0), head=(14, 0, 0), armL=(150, 34, 0), armR=(150, -34, 0), foreL=(24, 0, 0),
                      foreR=(24, 0, 0), root=(0, 0, 0, 0, 0, .06), robe=(3, 0, 0))),
           (1.0, dict(chest=(-18, 0, 0), head=(4, 0, 0), armL=(92, 10, 0), armR=(92, -10, 0), foreL=(6, 0, 0),
                      foreR=(6, 0, 0), weapon=(-26, 0, 0), root=(0, 0, 0, 0, .06, 0), robe=(-6, 0, 0))),
           (1.4, dict(chest=(-16, 0, 0), head=(4, 0, 0), armL=(86, 16, 0), armR=(86, -16, 0), foreL=(8, 0, 0),
                      foreR=(8, 0, 0), weapon=(-26, 0, 0), root=(0, 0, 0, 0, .05, 0), robe=(-5, 0, 0))),
           (2.0, {}))


def _man_idle(rig: Rig, time: float) -> Pose:
    breath = math.sin(time * 2.1)
    return added(rig.options.get("stance", {}), dict(
        chest=(1.4 * breath, 0, 1.2 * math.sin(time * 0.9)), head=(-1.0 * breath, 0, 3.0 * math.sin(time * 0.7)),
        armL=(2.0 * breath, 1.5, 0), armR=(-1.6 * breath, -1.5, 0),
        robe=(1.2 * math.sin(time * 1.3), 1.0 * math.sin(time * 1.1), 0),
        wingL=(0, 0, 7 * breath), wingR=(0, 0, -7 * breath),
        cape=(2.5 * breath - 1.0, 0, 0)))


def _man_walk(rig: Rig, time: float) -> Pose:
    pace = rig.options.get("pace", 1.0)
    swing = math.sin(time * 9.0 * pace)
    lift = math.cos(time * 9.0 * pace)
    stride = 30.0 * rig.options.get("stride", 1.0)
    arm = 0.30 if rig.options.get("weapon") else 0.75
    return added(rig.options.get("stance", {}), dict(
        root=(0, 0, 0, 0, 0, 0.016 * abs(lift)), hips=(0, 0, 5 * swing), chest=(-5, 0, -9 * swing),
        head=(3, 0, 4 * swing), legL=(stride * swing, 0, 0), shinL=(-20 - 22 * lift if lift > 0 else -14, 0, 0),
        legR=(-stride * swing, 0, 0), shinR=(-20 + 22 * lift if lift < 0 else -14, 0, 0),
        armL=(-stride * 0.75 * swing, 2, 0), foreL=(10, 0, 0),
        armR=(stride * arm * swing, -2, 0), foreR=(10, 0, 0),
        robe=(5 * lift, 4 * swing, 0), wingL=(0, 0, 12 * lift - 6),
        wingR=(0, 0, 6 - 12 * lift), cape=(-14 - 4 * lift, 0, 3 * swing)))


# ---------------------------------------------------------------------------
# Beasts
# ---------------------------------------------------------------------------
_POUNCE = ((0.7, dict(body=(-8, 0, 0, 0, -.10, -.05), head=(18, 0, 0), tail=(-18, 0, 18), legL=(24, 0, 0),
                      legR=(24, 0, 0), hindL=(-14, 0, 0), hindR=(-14, 0, 0))),
           (1.0, dict(body=(8, 0, 0, 0, .26, .08), head=(-20, 0, 0), jaw=(-22, 0, 0), tail=(26, 0, -14),
                      legL=(66, 0, 0), legR=(48, 0, 0), hindL=(-40, 0, 0), hindR=(-40, 0, 0))),
           (1.25, dict(body=(-4, 0, 0, 0, .22, 0), head=(-6, 0, 0), tail=(6, 0, 10), legL=(20, 0, 0),
                       legR=(20, 0, 0), hindL=(-10, 0, 0), hindR=(-10, 0, 0))),
           (2.0, {}))
_GNAW = ((0.6, dict(body=(4, 0, -8, 0, -.04, 0), head=(10, 0, 26), tail=(0, 0, -30))),
         (1.0, dict(body=(-4, 0, 6, 0, .13, 0), head=(-12, 0, -22), jaw=(-20, 0, 0), tail=(0, 0, 34),
                    legL=(18, 0, 0))),
         (1.3, dict(body=(-2, 0, -4, 0, .11, 0), head=(-8, 0, 20), jaw=(-8, 0, 0), tail=(0, 0, -20),
                    legL=(18, 0, 0))),
         (2.0, {}))
_PINCH = ((0.7, dict(body=(8, 0, -10, 0, -.05, .03), clawR=(26, 0, -30), clawL=(8, 0, 12))),
          (1.0, dict(body=(-6, 0, 14, 0, .14, 0), clawR=(-6, 0, 34, 0, .09, 0), clawL=(4, 0, 18))),
          (1.3, dict(body=(-6, 0, 14, 0, .13, 0), clawR=(-8, 0, 30, 0, .08, 0), clawL=(4, 0, 18))),
          (2.0, {}))
_CRUSH = ((0.7, dict(body=(14, 0, 0, 0, -.05, .05), clawR=(40, 0, -40), clawL=(40, 0, 40))),
          (1.0, dict(body=(-12, 0, 0, 0, .15, -.01), clawR=(-14, 0, 30, 0, .06, 0), clawL=(-14, 0, -30, 0, .06, 0))),
          (1.35, dict(body=(-12, 0, 0, 0, .14, -.01), clawR=(-14, 0, 34, 0, .05, 0),
                      clawL=(-14, 0, -34, 0, .05, 0))),
          (2.0, {}))
_STING = ((0.75, dict(body=(-4, 0, 0, 0, -.05, -.02), tail1=(16, 0, 0), tail2=(22, 0, 0), tail3=(24, 0, 0),
                      sting=(26, 0, 0), clawL=(12, 0, 16), clawR=(12, 0, -16))),
          (1.0, dict(body=(4, 0, 0, 0, .05, .02), tail1=(-34, 0, 0), tail2=(-26, 0, 0), tail3=(-18, 0, 0),
                     sting=(-22, 0, 0), clawL=(-4, 0, 30), clawR=(-4, 0, -30))),
          (1.3, dict(body=(3, 0, 0, 0, .03, .01), tail1=(-24, 0, 0), tail2=(-20, 0, 0), tail3=(-10, 0, 0),
                     sting=(-10, 0, 0), clawL=(0, 0, 22), clawR=(0, 0, -22))),
          (2.0, {}))
#: The same shot from a coiled, sideways tail.
_WHIP = ((0.75, dict(body=(0, 0, -14, 0, -.03, 0), tail1=(10, 26, 0), tail2=(18, 30, 0), tail3=(30, 24, 0),
                     sting=(20, 0, 0), clawL=(20, 0, 10), clawR=(4, 0, -10))),
         (1.0, dict(body=(2, 0, 10, 0, .05, 0), tail1=(-30, -14, 0), tail2=(-26, -18, 0), tail3=(-20, -10, 0),
                    sting=(-26, 0, 0), clawL=(0, 0, 26), clawR=(0, 0, -26))),
         (1.3, dict(body=(2, 0, 8, 0, .03, 0), tail1=(-20, -8, 0), tail2=(-18, -10, 0), tail3=(-10, 0, 0),
                    sting=(-10, 0, 0), clawL=(0, 0, 20), clawR=(0, 0, -20))),
         (2.0, {}))
_SWOOP = ((0.65, dict(body=(26, 0, 0, 0, -.12, .20), wingL=(0, 48, 0), wingR=(0, -48, 0), tipL=(0, 20, 0),
                      tipR=(0, -20, 0))),
          (1.0, dict(body=(-34, 0, 0, 0, .26, -.10), wingL=(0, -34, -24), wingR=(0, 34, 24), tipL=(0, -16, 0),
                     tipR=(0, 16, 0), jaw=(-24, 0, 0), legL=(60, 0, 0), legR=(60, 0, 0))),
          (1.3, dict(body=(6, 0, 0, 0, .18, .02), wingL=(0, 30, 0), wingR=(0, -30, 0))),
          (2.0, {}))
_RAKE = ((0.65, dict(body=(34, 0, 0, 0, -.06, .10), wingL=(0, 60, 20), wingR=(0, -60, -20), legL=(30, 0, 0),
                     legR=(30, 0, 0))),
         (1.0, dict(body=(30, 0, 0, 0, .22, 0), wingL=(0, -30, 0), wingR=(0, 30, 0), legL=(96, 0, 0),
                    legR=(84, 0, 0))),
         (1.3, dict(body=(20, 0, 0, 0, .18, .04), wingL=(0, 40, 0), wingR=(0, -40, 0), legL=(70, 0, 0),
                    legR=(70, 0, 0))),
         (2.0, {}))
_STRIKE = ((0.7, dict(neck1=(26, 0, 0), neck2=(22, 0, 0), head=(-34, 0, 0), jaw=(-6, 0, 0), tail=(0, 0, 16))),
           (1.0, dict(neck1=(-52, 0, 0, 0, .06, 0), neck2=(-20, 0, 0), head=(46, 0, 0), jaw=(-40, 0, 0),
                      tail=(0, 0, -14))),
           (1.25, dict(neck1=(-46, 0, 0, 0, .05, 0), neck2=(-18, 0, 0), head=(44, 0, 0), jaw=(-4, 0, 0),
                       tail=(0, 0, -10))),
           (2.0, {}))
_SIDEWIND = ((0.7, dict(neck1=(14, 0, 40), neck2=(10, 0, 26), head=(-20, 0, -40), tail=(0, 0, -24))),
             (1.0, dict(neck1=(-44, 0, -10, 0, .05, 0), neck2=(-16, 0, -10), head=(40, 0, 6), jaw=(-38, 0, 0),
                        tail=(0, 0, 26))),
             (1.25, dict(neck1=(-40, 0, -12, 0, .04, 0), neck2=(-14, 0, -10), head=(36, 0, 6), jaw=(-4, 0, 0),
                         tail=(0, 0, 20))),
             (2.0, {}))
_HOP = ((0.7, dict(body=(0, 0, 0, 0, -.05, 0, 1.0), squash=_sq(0.62, 1.22))),
        (1.0, dict(body=(-10, 0, 0, 0, .28, .10, 1.0), squash=_sq(1.12, 0.96))),
        (1.25, dict(body=(0, 0, 0, 0, .24, 0, 1.0), squash=_sq(0.58, 1.26))),
        (2.0, {}))
_LASH = ((0.7, dict(body=(8, 0, 0, 0, -.06, 0), squash=_sq(1.30, 0.84))),
         (1.0, dict(body=(-26, 0, 0, 0, .18, 0), squash=_sq(0.92, 1.12))),
         (1.25, dict(body=(-22, 0, 0, 0, .16, 0), squash=_sq(0.84, 1.16))),
         (2.0, {}))
_GAZE = ((0.85, dict(body=(-6, 0, 0, 0, .02, .05, .94), lids=(0, 0, 0, 0, 0, 0, .90))),
         (1.0, dict(body=(14, 0, 0, 0, -.12, .02, 1.08))),
         (1.5, dict(body=(10, 0, 0, 0, -.08, .02, 1.04))),
         (2.0, {}))
_FLARE = ((0.7, dict(body=(8, 0, 0, 0, -.06, -.03, .86), ring=(0, 0, 90, 0, 0, 0, .8), armL=(40, 30, 0),
                     armR=(40, -30, 0))),
          (1.0, dict(body=(-22, 0, 0, 0, .18, .04, 1.14), ring=(0, 0, 230, 0, 0, 0, 1.35), armL=(92, 6, 0),
                     armR=(92, -6, 0))),
          (1.3, dict(body=(-14, 0, 0, 0, .14, .02, 1.06), ring=(0, 0, 300, 0, 0, 0, 1.15), armL=(80, 10, 0),
                     armR=(80, -10, 0))),
          (2.0, dict(ring=(0, 0, 360, 0, 0, 0, 1.0))))
_SWIPE = ((0.7, dict(body=(4, 0, -40, 0, -.04, .02), armR=(70, -60, 0), ring=(0, 0, -60))),
          (1.0, dict(body=(-10, 0, 40, 0, .15, 0), armR=(86, 10, 40), ring=(0, 0, 120))),
          (1.3, dict(body=(-8, 0, 50, 0, .13, 0), armR=(76, 20, 54), ring=(0, 0, 160))),
          (2.0, {}))
_SNAP = ((0.7, dict(body=(16, 0, 0, 0, -.12, .02), jaw=(-34, 0, 0), tail=(0, 0, 28))),
         (1.0, dict(body=(-10, 0, 0, 0, .30, .10), jaw=(6, 0, 0), tail=(0, 0, -34))),
         (1.3, dict(body=(-14, 0, 14, 0, .20, .02), jaw=(0, 0, 0), tail=(0, 0, 26))),
         (2.0, {}))
_ROLL = ((0.7, dict(body=(0, -34, -14, 0, -.10, .02), jaw=(-30, 0, 0), tail=(0, 0, -26))),
         (1.0, dict(body=(0, 40, 10, 0, .28, .06), jaw=(4, 0, 0), tail=(0, 0, 34))),
         (1.3, dict(body=(0, 14, 0, 0, .18, .02), tail=(0, 0, -18))),
         (2.0, {}))
_REAR = ((0.7, dict(body=(30, 0, 0, 0, -.05, .06), leg0L=(46, 0, 20), leg0R=(46, 0, -20), leg1L=(20, 0, 0),
                      leg1R=(20, 0, 0))),
         (1.0, dict(body=(-14, 0, 0, 0, .20, .02), leg0L=(-18, 0, -14), leg0R=(-18, 0, 14), jaw=(-20, 0, 0))),
         (1.3, dict(body=(-12, 0, 0, 0, .18, 0), leg0L=(-14, 0, -10), leg0R=(-14, 0, 10))),
         (2.0, {}))
#: The abdomen swings under the body and squirts a web forward.
_SPIT = ((0.75, dict(body=(10, 0, 0, 0, -.04, .05), tail=(-30, 0, 0))),
         (1.0, dict(body=(26, 0, 0, 0, -.02, .10), tail=(-74, 0, 0, 0, .06, -.02))),
         (1.4, dict(body=(20, 0, 0, 0, -.02, .08), tail=(-60, 0, 0, 0, .04, -.02))),
         (2.0, {}))

#: A whip (``lash``: see ``game.render3d.lash``).  Over the head and straight down the middle.
_CRACK = ((0.70, dict(chest=(16, 0, -22), head=(-10, 0, 14), armR=(176, -12, 0), foreR=(50, 0, 0), armL=(-16, 22, 0),
                      foreL=(34, 0, 0), root=(0, 0, 0, 0, -.05, .01), legR=(-14, 0, 0), legL=(12, 0, 0),
                      lash=(246, 0, 34, 0, 0, 0))),
          (0.90, dict(chest=(-8, 0, 2), head=(2, 0, 0), armR=(132, 0, 6), foreR=(24, 0, 0), armL=(-28, 20, 0),
                      foreL=(26, 0, 0), root=(0, 0, 0, 0, .05, -.01), legR=(8, 0, 0), legL=(-8, 0, 0),
                      lash=(142, 0, 96, 0, 0, 0))),
          (1.0, dict(chest=(-24, 0, 16), head=(12, 0, -8), armR=(84, 0, 10), foreR=(4, 0, 0), armL=(-38, 18, 0),
                     foreL=(20, 0, 0), root=(0, 0, 0, 0, .12, -.03), legR=(24, 0, 0), shinR=(-22, 0, 0), legL=(-22, 0, 0),
                     lash=(88, 0, 6, 0, 0, 0))),
          (1.35, dict(chest=(-26, 0, 18), head=(12, 0, -8), armR=(62, 0, 12), foreR=(4, 0, 0), armL=(-34, 18, 0),
                      root=(0, 0, 0, 0, .11, -.03), legR=(24, 0, 0), shinR=(-22, 0, 0), legL=(-22, 0, 0),
                      lash=(66, 0, -10, 0, 30, 120))),
          (2.0, dict(lash=AT_REST)))
#: Level with the waist, from her right to her left.
_SWEEP = ((0.70, dict(chest=(6, 0, -50), head=(0, 0, 36), armR=(58, -78, -10), foreR=(20, 0, 0), armL=(36, 14, 0),
                      foreL=(46, 0, 0), root=(0, 0, 0, 0, -.04, 0), legR=(-18, 0, 0), legL=(14, 0, 0),
                      lash=(84, -128, 0, -44, 0, 0))),
          (0.90, dict(chest=(-4, 0, -6), head=(2, 0, 6), armR=(76, -40, 10), foreR=(10, 0, 0), armL=(4, 20, 0),
                      foreL=(34, 0, 0), root=(0, 0, 0, 0, .05, -.01), legR=(6, 0, 0), legL=(-6, 0, 0),
                      lash=(88, -34, 0, -74, 0, 0))),
          (1.0, dict(chest=(-12, 0, 32), head=(6, 0, -24), armR=(84, -8, 30), foreR=(4, 0, 0), armL=(-28, 26, 0),
                     foreL=(24, 0, 0), root=(0, 0, 0, 0, .11, -.02), legR=(22, 0, 0), shinR=(-18, 0, 0), legL=(-20, 0, 0),
                     lash=(88, 4, 0, -8, 0, 0))),
          (1.30, dict(chest=(-12, 0, 56), head=(6, 0, -42), armR=(74, 8, 56), foreR=(14, 0, 0), armL=(-26, 24, 0),
                      root=(0, 0, 0, 0, .10, -.02), legR=(22, 0, 0), shinR=(-18, 0, 0), legL=(-20, 0, 0),
                      lash=(80, 74, -10, 34, 0, 0))),
          (2.0, dict(lash=AT_REST)))
#: Back again across the body, from her left to her right.
_BACKLASH = ((0.70, dict(chest=(4, 0, 46), head=(0, 0, -34), armR=(82, 10, 62), foreR=(64, 0, 0), armL=(-18, 18, 0),
                         foreL=(30, 0, 0), root=(0, 0, 0, 0, -.03, 0), legR=(14, 0, 0), legL=(-14, 0, 0),
                         lash=(92, 122, 0, 46, 0, 0))),
             (0.90, dict(chest=(-4, 0, 14), head=(2, 0, -10), armR=(86, 0, 32), foreR=(26, 0, 0), armL=(-4, 20, 0),
                         foreL=(30, 0, 0), root=(0, 0, 0, 0, .04, -.01), legR=(-2, 0, 0), legL=(4, 0, 0),
                         lash=(94, 40, 0, 72, 0, 0))),
             (1.0, dict(chest=(-8, 0, -20), head=(4, 0, 16), armR=(86, -24, -4), foreR=(4, 0, 0), armL=(30, 18, 0),
                        foreL=(30, 0, 0), root=(0, 0, 0, 0, .11, -.02), legR=(-20, 0, 0), legL=(22, 0, 0), shinL=(-18, 0, 0),
                        lash=(90, -2, 0, 8, 0, 0))),
             (1.30, dict(chest=(-6, 0, -44), head=(4, 0, 32), armR=(70, -66, -14), foreR=(10, 0, 0), armL=(36, 16, 0),
                         root=(0, 0, 0, 0, .10, -.02), legR=(-20, 0, 0), legL=(22, 0, 0), shinL=(-18, 0, 0),
                         lash=(80, -78, -8, -34, 0, 0))),
             (2.0, dict(lash=AT_REST)))
#: From below: the whip runs over the floor and snaps up in front of the hero.
_SNAKE = ((0.70, dict(chest=(10, 0, -30), head=(-4, 0, 24), armR=(-56, -14, 0), foreR=(16, 0, 0), armL=(44, 12, 0),
                      foreL=(40, 0, 0), root=(0, 0, 0, 0, -.06, -.02), legR=(-18, 0, 0), legL=(16, 0, 0), shinL=(-12, 0, 0),
                      lash=(-62, 0, -10, 0, 46, 0))),
          (0.88, dict(chest=(-6, 0, 0), head=(2, 0, 2), armR=(10, -6, 0), foreR=(14, 0, 0), armL=(6, 14, 0),
                      foreL=(34, 0, 0), root=(0, 0, 0, 0, .06, -.04), legR=(12, 0, 0), shinR=(-14, 0, 0), legL=(-10, 0, 0),
                      lash=(30, 0, -36, 0, 34, 90))),
          (1.0, dict(chest=(-12, 0, 22), head=(8, 0, -16), armR=(74, 0, 6), foreR=(6, 0, 0), armL=(-34, 16, 0),
                     foreL=(20, 0, 0), root=(0, 0, 0, 0, .14, -.04), legR=(30, 0, 0), shinR=(-30, 0, 0), legL=(-28, 0, 0),
                     lash=(72, 0, 34, 0, 10, 180))),
          (1.35, dict(chest=(-4, 0, 26), head=(8, 0, -18), armR=(112, 0, 8), foreR=(16, 0, 0), armL=(-30, 16, 0),
                      root=(0, 0, 0, 0, .12, -.03), legR=(28, 0, 0), shinR=(-28, 0, 0), legL=(-26, 0, 0),
                      lash=(104, 0, 60, 0, 26, 260))),
          (2.0, dict(lash=AT_REST)))

#: Machines: a stamp of the front legs, a charge, a fist on a piston.
_STOMP = ((0.75, dict(body=(24, 0, 0, 0, -.10, .14), leg0L=(34, -16, 0), leg0R=(34, 16, 0), shin0L=(18, 0, 0), shin0R=(18, 0, 0))),
          (1.0, dict(body=(-14, 0, 0, 0, .14, -.10), leg0L=(-18, 6, 0), leg0R=(-18, -6, 0), leg1L=(-10, 0, 0), leg1R=(-10, 0, 0))),
          (1.35, dict(body=(-10, 0, 0, 0, .12, -.08), leg0L=(-14, 6, 0), leg0R=(-14, -6, 0))), (2.0, {}))
_RAM = ((0.7, dict(root=(0, 0, 0, 0, -.14, 0), body=(10, 0, 0), armL=(-20, 0, 0), armR=(-20, 0, 0))),
        (1.0, dict(root=(0, 0, 0, 0, .24, 0), body=(-14, 0, 0), armL=(16, 0, 8), armR=(16, 0, -8))),
        (1.3, dict(root=(0, 0, 0, 0, .18, 0), body=(-9, 0, 0), armL=(10, 0, 6), armR=(10, 0, -6))), (2.0, {}))
_FIST = ((0.7, dict(body=(4, 0, -20), armR=(-26, 0, 0, 0, -.10, 0), fistR=(0, 0, 0, 0, -.08, 0))),
         (1.0, dict(body=(-7, 0, 24, 0, .05, 0), armR=(4, 0, 10, 0, .08, 0), fistR=(0, 0, 0, 0, .24, 0))),
         (1.3, dict(body=(-5, 0, 18, 0, .04, 0), armR=(3, 0, 8, 0, .06, 0), fistR=(0, 0, 0, 0, .18, 0))), (2.0, {}))
_SPARK = ((0.8, dict(body=(10, 0, 0, 0, -.04, .10), coil=(0, 0, 300, 0, 0, .02, 1.35), lids=(-24, 0, 0))),
          (1.0, dict(body=(-10, 0, 0, 0, .06, .02), coil=(0, 0, 380, 0, 0, .04, 1.7), lids=(-34, 0, 0))),
          (1.4, dict(body=(-6, 0, 0, 0, .03, .01), coil=(0, 0, 420, 0, 0, .02, 1.3), lids=(-20, 0, 0))), (2.0, {}))
_VENT = ((0.8, dict(body=(9, 0, 0, 0, -.05, .02), jaw=(-20, 0, 0, 0, .02, 0), coil=(-10, 0, 0, 0, -.03, -.03), armL=(-12, 0, 16), armR=(-12, 0, -16))),
         (1.0, dict(body=(-8, 0, 0, 0, .05, -.01), jaw=(-52, 0, 0, 0, .05, -.02), coil=(14, 0, 0, 0, .05, .04, 1.12), armL=(-16, 0, 26), armR=(-16, 0, -26))),
         (1.5, dict(body=(-5, 0, 0, 0, .03, 0), jaw=(-44, 0, 0, 0, .04, -.02), armL=(-12, 0, 20), armR=(-12, 0, -20))), (2.0, {}))

ATTACKS = dict(
    stomp=_STOMP, ram=_RAM, fist=_FIST, fistL=tuple((t, mirrored(p)) for t, p in _FIST), spark=_SPARK, vent=_VENT,
    chop=_CHOP, slash=_SLASH, stab=_STAB, punch=_PUNCH, jab=tuple((t, mirrored(p)) for t, p in _PUNCH),
    kick=_KICK, claw=_CLAW, clawL=tuple((t, mirrored(p)) for t, p in _CLAW), bite=_BITE, slam=_SLAM,
    hook=_HOOK, hookL=tuple((t, mirrored(p)) for t, p in _HOOK), zap=_ZAP, summon=_SUMMON,
    pounce=_POUNCE, gnaw=_GNAW, pinch=_PINCH, pinchL=tuple((t, mirrored(p)) for t, p in _PINCH), crush=_CRUSH,
    sting=_STING, whip=_WHIP, swoop=_SWOOP, rake=_RAKE, strike=_STRIKE, sidewind=_SIDEWIND, hop=_HOP,
    crack=_CRACK, sweep=_SWEEP, backlash=_BACKLASH, snake=_SNAKE,
    lash=_LASH, gaze=_GAZE, flare=_FLARE, swipe=_SWIPE, snap=_SNAP, roll=_ROLL, rear=_REAR, spit=_SPIT)


def _still(_rig, _time) -> Pose:
    return {}


def _legs(time: float, rate: float, size: float, count: int = 4) -> Pose:
    """Side legs of a crab or spider: neighbours step in turn."""
    pose = {}
    for i in range(count):
        step = math.sin(time * rate + i * math.pi * 0.9)
        lift = max(0.0, math.cos(time * rate + i * math.pi * 0.9))
        pose[f"leg{i}L"] = (0, 10 * lift * size, 16 * step * size)
        pose[f"leg{i}R"] = (0, -10 * lift * size, 16 * step * size)
    return pose


def _beast_idle(rig, time):
    b = math.sin(time * 2.6)
    return dict(body=(0, 0, 0, 0, 0, .004 * b), head=(3 * b, 0, 9 * math.sin(time * 0.8)),
                tail=(3 * b, 0, 14 * math.sin(time * 1.7)), jaw=(-2 - 2 * b, 0, 0))


def _beast_walk(rig, time):
    s, c = math.sin(time * 13), math.cos(time * 13)
    return dict(body=(3 * c, 0, 0, 0, 0, .014 * abs(s)), head=(-4 * c, 0, 0), tail=(6 * c, 0, 16 * s),
                legL=(34 * s, 0, 0), legR=(-34 * s, 0, 0), hindL=(-32 * s, 0, 0), hindR=(32 * s, 0, 0))


def _shell_idle(rig, time):
    b = math.sin(time * 2.0)
    return dict(body=(0, 0, 0, 0, 0, .006 * b), clawL=(3 * b, 0, 5 * math.sin(time * 1.1)),
                clawR=(-3 * b, 0, -5 * math.sin(time * 1.3)), tail1=(2 * b, 0, 0), tail2=(3 * b, 4 * b, 0),
                tail3=(3 * b, 0, 0), sting=(6 * math.sin(time * 3.1), 0, 0))


def _shell_walk(rig, time):
    return added(_shell_idle(rig, time), dict(_legs(time, 15, 1.2), body=(0, 2 * math.sin(time * 15), 0)))


def _fly_idle(rig, time):
    beat = math.sin(time * 17)
    return dict(body=(6, 0, 0, 0, 0, .045 * math.sin(time * 17 + 1.6) + .03 * math.sin(time * 2)),
                wingL=(0, 8 + 38 * beat, 0), wingR=(0, -8 - 38 * beat, 0),
                tipL=(0, 26 * math.sin(time * 17 - 0.9), 0), tipR=(0, -26 * math.sin(time * 17 - 0.9), 0))


def _snake_idle(rig, time):
    s = math.sin(time * 1.6)
    return dict(neck1=(2 * s, 0, 5 * math.sin(time * 1.1)), neck2=(-2 * s, 0, 6 * math.sin(time * 1.1 + 1)),
                head=(2 * s, 0, 7 * math.sin(time * 0.9)), tail=(0, 0, 5 * s))


def _snake_walk(rig, time):
    s, c = math.sin(time * 8), math.cos(time * 8)
    return dict(body=(0, 0, 8 * s), neck1=(-10, 0, -10 * s), neck2=(4, 0, 12 * c), head=(6, 0, -9 * c),
                tail=(0, 0, 26 * c))


def _blob_idle(rig, time):
    s = math.sin(time * 2.4)
    return dict(squash=_sq(1.0 + .05 * s, 1.0 - .03 * s))


def _blob_walk(rig, time):
    s = abs(math.sin(time * 6))
    return dict(body=(0, 0, 0, 0, 0, .06 * s), squash=_sq(0.84 + .30 * s, 1.10 - .16 * s))


def _alive(rig, time) -> Pose:
    """Flames that lick, feelers that writhe, an eye that blinks."""
    pose = {}
    blink = time % 3.7
    shut = 40.0 * math.sin(min(1.0, blink / 0.26) * math.pi) if blink < 0.26 else 0.0
    if "lids" in rig.index:
        pose["lids"] = (-2.0 + shut * 0.4, 0, 0, 0, 0, 0, 1.0 + 0.0002 * shut)
        pose["jaw"] = (-3 - 3 * math.sin(time * 1.4), 0, 0)
    for i in range(8):
        name = f"flame{i}"
        if name in rig.index:
            beat = math.sin(time * (7.0 + i % 3) + i * 1.9)
            pose[name] = (9 * beat, 8 * math.sin(time * 5.3 + i * 2.3), 0, 0, 0, 0.012 * beat, 1.0 + 0.24 * beat)
        name = f"feeler{i}"
        if name in rig.index:
            pose[name] = (13 * math.sin(time * 1.9 + i * 1.3), 12 * math.sin(time * 1.5 + i * 2.1), 9 * math.sin(time * 1.2 + i))
    return pose


def _float_idle(rig, time):
    s = math.sin(time * 1.9)
    return dict(_alive(rig, time), body=(2 * s, 2 * math.sin(time * 1.3), 0, 0, 0, .05 * s), ring=(0, 0, time * 50 % 360),
                tail=(8 * math.sin(time * 2.3), 6 * math.sin(time * 1.7), 0), armL=(6 * s, 4, 0),
                armR=(-6 * s, -4, 0), legL=(10 * s, 0, 0), legR=(-10 * s, 0, 0), head=(2 * s, 0, 0))


def _float_walk(rig, time):
    return added(_float_idle(rig, time), dict(body=(-10, 0, 0), tail=(-22, 0, 0), armL=(18, 0, 0),
                                              armR=(18, 0, 0)))


def _fish_idle(rig, time):
    return dict(body=(0, 0, 4 * math.sin(time * 4), 0, 0, .02 * math.sin(time * 2)),
                tail=(0, 0, 20 * math.sin(time * 5)), jaw=(-6 - 4 * math.sin(time * 3), 0, 0))


def _fish_walk(rig, time):
    return dict(body=(0, 0, 8 * math.sin(time * 14)), tail=(0, 0, -34 * math.sin(time * 14)), jaw=(-10, 0, 0))


def _machine_idle(rig, time):
    """The engine idles: a fine shake, the lamp looks about."""
    shake = math.sin(time * 34)
    return dict(body=(0, 0, 5 * math.sin(time * .9), 0, 0, .0025 * shake), lids=(-5 - 5 * math.sin(time * 1.3), 0, 0), coil=(0, 0, 4 * shake),
                fistL=(0, 0, 0, 0, .008 * math.sin(time * 2.1), 0), fistR=(0, 0, 0, 0, .008 * math.sin(time * 1.7), 0))


def _machine_walk(rig, time):
    pose = _machine_idle(rig, time)
    roll = -math.degrees(time * 6.0) % 360.0
    for i in range(4):
        pose[f"wheel{i}L"] = pose[f"wheel{i}R"] = (roll, 0, 0)
    for i in range(2):
        for mark, side in (("L", 1), ("R", -1)):
            beat = time * 11 + (math.pi if (i == 0) == (mark == "L") else 0.0)
            pose[f"leg{i}{mark}"] = (15 * math.sin(beat), side * 12 * max(0.0, math.cos(beat)), 0)
    pose["body"] = (1.6 * math.sin(time * 11), 1.2 * math.sin(time * 7), 0, 0, 0, .008 * abs(math.sin(time * 11)))
    return pose


def _orb_idle(rig, time):
    beat = math.sin(time * 2.3)
    return dict(body=(0, 0, 0, 0, 0, .035 * math.sin(time * 1.6), 1.0 + .035 * beat),
                shell=(8 * math.sin(time * .7), 0, 0, 0, 0, 0, 1.0 + .05 * math.sin(time * 4.6)),
                crust=(0, 10 * math.sin(time * .9), 9 * math.sin(time * 1.1), 0, 0, 0, 1.0 - .05 * math.sin(time * 4.6)),
                hole=(5 * math.sin(time * 1.3), 0, 9 * math.sin(time * .8)))


FAMILIES = {"machine": (_machine_idle, _machine_walk), "man": (_man_idle, _man_walk), "beast": (_beast_idle, _beast_walk),
            "shell": (_shell_idle, _shell_walk), "flyer": (_fly_idle, _fly_idle),
            "snake": (_snake_idle, _snake_walk), "blob": (_blob_idle, _blob_walk),
            "floater": (_float_idle, _float_walk), "orb": (_orb_idle, _orb_idle), "fish": (_fish_idle, _fish_walk),
            "prop": (_still, _still)}


# ---------------------------------------------------------------------------
# Deaths
# ---------------------------------------------------------------------------
@dataclass
class Fall:
    """One moment of a death: the pose and what happens to the whole body."""
    pose: Pose
    grey: float = 0.0           # towards ash
    flat: float = 1.0           # height of the body
    wide: float = 1.0           # its spread on the floor
    fade: float = 1.0           # 1 solid .. 0 gone
    gore: float = 0.0           # share of the wound colour
    blood: tuple = (74.0, 206.0, 40.0)


_KNEES = dict(root=(0, 0, 0, 0, 0, -.15), legL=(8, 0, 0), shinL=(-84, 0, 0), legR=(-2, 0, 0), shinR=(-80, 0, 0),
              chest=(-20, 0, 0), head=(-24, 0, 0), armL=(14, 6, 0), armR=(14, -6, 0), foreL=(12, 0, 0),
              foreR=(12, 0, 0), weapon=(-50, 0, 0), robe=(0, 0, 0, 0, 0, -.06))
_CURLED = dict(root=(-34, 0, 0, 0, .02, -.20), legL=(86, 0, 0), shinL=(-140, 0, 0), legR=(80, 0, 0),
               shinR=(-136, 0, 0), chest=(-46, 0, 0), head=(-38, 0, 0), armL=(70, 8, 0), armR=(66, -8, 0),
               foreL=(28, 0, 0), foreR=(30, 0, 0), weapon=(-90, 0, 30))
_PRONE = dict(root=(-86, 0, 0, 0, -.18, .09), legL=(-4, 0, 6), shinL=(-6, 0, 0), legR=(6, 0, -6), shinR=(-18, 0, 0),
              chest=(4, 0, 0), head=(20, 0, 24), armL=(150, 24, 0), armR=(40, -30, 0), foreL=(20, 0, 0),
              foreR=(26, 0, 0), weapon=(-40, 0, 40), cape=(12, 0, 0))
_SUPINE = dict(root=(84, 0, 0, 0, .20, .10), legL=(6, 0, 8), shinL=(-10, 0, 0), legR=(16, 0, -8), shinR=(-30, 0, 0),
               chest=(-4, 0, 0), head=(-16, 0, -20), armL=(-10, 62, 0), armR=(-14, -70, 0), foreL=(14, 0, 0),
               foreR=(10, 0, 0), weapon=(-20, 0, 60))
_SLUMP = dict(root=(-14, 0, 0, 0, 0, -.24), legL=(70, 0, 10), shinL=(-30, 0, 0), legR=(74, 0, -10),
              shinR=(-34, 0, 0), chest=(-26, 0, 0), head=(-34, 0, 0), armL=(20, 14, 0), armR=(20, -14, 0),
              foreL=(20, 0, 0), foreR=(20, 0, 0))
_SIDE = dict(root=(0, 82, 0, -.12, 0, .13), legL=(26, 0, 0), shinL=(-40, 0, 0), legR=(8, 0, 0), shinR=(-20, 0, 0),
             chest=(-14, 0, 0), head=(-10, 14, 0), armL=(50, 0, 0), armR=(30, 0, 0), foreL=(30, 0, 0),
             foreR=(26, 0, 0), weapon=(-30, 0, 20))


def _crumple(rig, u):
    """Down on the knees and forward onto the floor (ghoul, monk, warlock)."""
    pose = play(((0.32, _KNEES), (0.72, _CURLED), (1.0, added(_CURLED, dict(
        root=(-22, 0, 0, 0, .02, -.05), chest=(-6, 0, 0))))), u)
    return Fall(pose, flat=1.0 - 0.30 * _ramp(0.72, 1.0, u))


def _topple(rig, u):
    return Fall(play(((0.28, _KNEES), (0.75, _PRONE), (0.85, added(_PRONE, dict(root=(0, 0, 0, 0, 0, .03)))),
                      (1.0, _PRONE)), u))


def _thrown(rig, u):
    """Knocked onto the back."""
    return Fall(play(((0.20, dict(chest=(22, 0, 0), head=(26, 0, 0), armL=(-20, 40, 0), armR=(-20, -40, 0),
                                  root=(8, 0, 0, 0, -.04, .02))),
                      (0.62, _SUPINE), (0.75, added(_SUPINE, dict(root=(-5, 0, 0, 0, 0, .03)))),
                      (1.0, _SUPINE)), u))


def _sit(rig, u):
    """A heavy body sits down, then rolls onto its side (gnolls)."""
    return Fall(play(((0.38, _SLUMP), (0.85, _SIDE), (1.0, _SIDE)), u))


def _petrify(rig, u):
    """The king: the colour drains away, then stone falls to pieces."""
    grey = _ramp(0.0, 0.45, u)
    shiver = 1.6 * math.sin(u * 160) * _ramp(0.25, 0.5, u) * (u < 0.55)
    pose = blend({}, dict(chest=(-8 + shiver, 0, shiver), head=(-16, 0, 0), armR=(-10, -4, 0), foreR=(-8, 0, 0),
                          weapon=(-34, 0, 0), legL=(4, 0, 0), legR=(-4, 0, 0)), _ramp(0.0, 0.4, u))
    if u > 0.52:
        pose = added(pose, {})
        pose[FREE] = _pieces(rig, (u - 0.52) / 0.48, spread=0.34, hop=0.25, seed=5)
    return Fall(pose, grey=grey)


def _pieces(rig, t: float, spread: float, hop: float, seed: int, shrink: float = 0.0,
            keep=()) -> dict[str, tuple]:
    """Every bone flies its own arc and comes to rest on the floor."""
    rng = random.Random(seed)
    out = {}
    fall = 2.6
    for i, name in enumerate(rig.names):
        a, far, spin = rng.uniform(0, math.tau), rng.uniform(0.45, 1.0) * spread, rng.uniform(-1, 1)
        lift = rng.uniform(0.5, 1.0) * hop
        if name in keep or (i == 0 and len(rig.names) > 1):
            continue
        x, y, z = rig.pivot[i]
        ground = 0.05 * (1 + 0.6 * rng.random())
        # Ballistic fall until the piece meets the floor, then it lies still.
        t_hit = (4 * lift + math.sqrt(16 * lift * lift + 4 * fall * max(0.0, z - ground))) / (2 * fall)
        k = min(t, t_hit)
        height = z + 4 * lift * k - fall * k * k
        if t > t_hit:
            hop_t = t - t_hit
            height = ground + max(0.0, 0.55 * hop_t - fall * hop_t * hop_t)
        share = min(1.0, t / max(1e-6, t_hit)) if t_hit > 0 else 1.0
        turn = spin * 150 * share
        out[name] = (turn, 70 * spin * share, turn * 0.6, math.cos(a) * far * share, math.sin(a) * far * share,
                     max(ground, height) - z, 1.0 - shrink * min(1.0, t))
    return out


def _bones(rig, u):
    """The skeleton drops into a heap; its skull tumbles last and lies on top."""
    free = _pieces(rig, u * 1.15, spread=0.30, hop=0.06, seed=9, keep=("head", "jaw"))
    i = rig.index["head"]
    z = float(rig.pivot[i][2])
    fall = _ramp(0.12, 0.62, u) ** 2
    hop = max(0.0, math.sin(min(1.0, max(0.0, (u - 0.62) / 0.25)) * math.pi)) * 0.09
    spin = -360 * _ramp(0.05, 0.75, u)
    free["head"] = (spin, 0, 22 * _ramp(0.6, 0.9, u), 0, .05 * _ramp(0.1, 0.8, u),
                    -(z - 0.07) * fall + hop - 0.0)
    return Fall({FREE: free})


def _empty_hood(rig, u):
    """Nobody is left inside: the cloak sinks to the floor (thief, necromancer)."""
    gone = _ramp(0.05, 0.40, u)
    small = 1.0 - 0.97 * gone
    pose = dict(face=(0, 0, 0, 0, 0, 0, small), armL=(10 * gone, 4, 0), armR=(10 * gone, -4, 0),
                foreL=(0, 0, 0, 0, 0, 0, 1 - 0.6 * gone), foreR=(0, 0, 0, 0, 0, 0, 1 - 0.6 * gone),
                legL=(0, 0, 0, 0, 0, 0, small), legR=(0, 0, 0, 0, 0, 0, small),
                chest=(-26 * _ramp(0.15, 0.9, u), 0, 0), head=(-30 * _ramp(0.1, 0.8, u), 0, 8 * gone))
    if "weapon" in rig.index:
        i = rig.index["weapon"]
        t = max(0.0, u - 0.1)
        z = float(rig.pivot[i][2])
        pose[FREE] = {"weapon": (-60 * _ramp(0.1, 0.5, u), 0, 50 * _ramp(0.1, 0.5, u), .10 * _ramp(0.1, 0.5, u),
                                 .06, -min(z - .03, 3.0 * t * t))}
    return Fall(pose, flat=1.0 - 0.90 * _ramp(0.12, 0.92, u), wide=1.0 + 0.22 * _ramp(0.3, 1.0, u))


def _acid(rig, u):
    """The scorpion: green blood wells up, the legs give way, the tail drops."""
    pose = play(((0.25, dict(body=(8, 0, 6, 0, 0, .03), tail1=(12, 0, 0), tail2=(10, 0, 0), clawL=(24, 0, 24),
                             clawR=(24, 0, -24))),
                 (0.60, dict(body=(-4, 6, 0, 0, 0, -.09), tail1=(-40, 20, 0), tail2=(-30, 10, 0), tail3=(-10, 0, 0),
                             clawL=(-10, 0, 30), clawR=(-10, 0, -30))),
                 (1.0, dict(body=(-4, 8, 0, 0, 0, -.13), tail1=(-78, 34, 0), tail2=(-40, 14, 0), tail3=(-20, 0, 0),
                            sting=(-30, 0, 0), clawL=(-14, 0, 36), clawR=(-14, 0, -36)))), u)
    limp = _ramp(0.3, 0.8, u)
    for i in range(4):
        pose[f"leg{i}L"], pose[f"leg{i}R"] = (0, 24 * limp, 6 * (i - 1.5) * limp), (0, -24 * limp, 6 * (i - 1.5) * limp)
    return Fall(pose, flat=1.0 - 0.28 * _ramp(0.5, 1.0, u), gore=_ramp(0.10, 0.75, u))


def _swell(rig, u):
    """The spinner: it bloats, then flies apart."""
    if u < 0.45:
        k = _ease(u / 0.45)
        return Fall(dict(body=(0, 0, 0, 0, 0, .05 * k, 1.0 + 0.34 * k + 0.03 * math.sin(u * 90) * k)),
                    gore=0.35 * k, blood=rig.options.get("blood", Fall.blood))
    t = (u - 0.45) / 0.55
    return Fall({FREE: _pieces(rig, t, spread=0.75, hop=0.30, seed=3, shrink=0.45)}, gore=0.75,
                blood=rig.options.get("blood", Fall.blood))


def _puddle(rig, u):
    k = _ramp(0.0, 0.85, u)
    return Fall(dict(body=(0, 0, 0, 0, 0, .10 * math.sin(min(1.0, u * 4) * math.pi)), eyes=(0, 0, 0, 0, 0, 0, 1 - k)),
                flat=max(0.07, 1.0 + 0.25 * math.sin(min(1.0, u * 4) * math.pi) - 0.94 * k), wide=1.0 + 0.40 * k)


def _rubble(rig, u):
    """The golem sinks to its knees and breaks into rocks."""
    pose = play(((0.35, added(_KNEES, dict(chest=(-6, 0, 0)))), (0.5, added(_KNEES, dict(chest=(-14, 0, 0))))), u)
    if u > 0.42:
        pose = dict(pose)
        pose[FREE] = _pieces(rig, (u - 0.42) / 0.58, spread=0.30, hop=0.05, seed=11)
    return Fall(pose, grey=0.25 * _ramp(0.3, 0.8, u))


def _smoke(rig, u):
    """The succubus and spirits: they curl up in the air and dissolve."""
    k = _ramp(0.0, 1.0, u)
    pose = dict(root=(0, 0, 220 * k, 0, 0, .28 * k), chest=(24 * math.sin(k * math.pi), 0, 0), head=(26 * k, 0, 0),
                armL=(60 * k, 46 * k, 0), armR=(60 * k, -46 * k, 0), legL=(18 * k, 0, 0), legR=(-10 * k, 0, 0),
                shinL=(-50 * k, 0, 0), shinR=(-34 * k, 0, 0), body=(18 * k, 0, 0, 0, 0, 0, 1 - 0.5 * k),
                tail=(-40 * k, 0, 0))
    return Fall(pose, fade=1.0 - _ramp(0.35, 1.0, u), grey=0.55 * k, wide=1.0 - 0.35 * k)


def _flip(rig, u):
    """Small beasts end on their backs, legs in the air."""
    k = _ramp(0.08, 0.55, u)
    kick = 14 * math.sin(u * 40) * (1.0 - _ramp(0.55, 0.95, u))
    top = rig.height
    pose = dict(root=(0, 178 * k, 0, 0, 0, 0.82 * top * k + 0.30 * top * math.sin(k * math.pi)), head=(16 * k, 0, 0),
                jaw=(-16 * k, 0, 0), tail=(0, 0, 26 * k), legL=(20 + kick, 0, 0), legR=(20 - kick, 0, 0),
                hindL=(-24 - kick, 0, 0), hindR=(-24 + kick, 0, 0), clawL=(-20, 0, 24 * k), clawR=(-20, 0, -24 * k))
    for i in range(4):
        pose[f"leg{i}L"], pose[f"leg{i}R"] = (0, -30 * k + kick, 0), (0, 30 * k - kick, 0)
    return Fall(pose)


def _drop(rig, u):
    """A flyer folds its wings and falls out of the air."""
    k = _ramp(0.0, 0.55, u) ** 1.6
    z = rig.options.get("air", 0.5)
    pose = dict(body=(-70 * k, 30 * k, 200 * k, 0, 0, -z * k + 0.05 * math.sin(min(1, max(0, (u - .55) / .2)) * math.pi)),
                wingL=(0, 20 - 46 * k, -20 * k), wingR=(0, -20 + 46 * k, 20 * k), tipL=(0, 30 * k, 0),
                tipR=(0, -30 * k, 0), legL=(-30, 0, 0), legR=(-30, 0, 0), jaw=(-20 * k, 0, 0))
    return Fall(pose, flat=1.0 - 0.45 * _ramp(0.55, 0.9, u))


def _deflate(rig, u):
    """The evil eye sinks to the floor and goes limp."""
    k = _ramp(0.05, 0.50, u) ** 1.4
    z = rig.options.get("air", 0.3)
    pose = dict(body=(20 * k, 14 * k, 0, 0, 0, -z * k), lids=(0, 0, 0, 0, 0, 0, 1.0), tail=(-60 * k, 0, 0))
    return Fall(pose, flat=1.0 - 0.52 * _ramp(0.48, 1.0, u), wide=1.0 + 0.24 * _ramp(0.48, 1.0, u),
                grey=0.35 * _ramp(0.5, 1.0, u))


def _limp(rig, u):
    """A snake: one last rearing, then every coil goes slack."""
    pose = play(((0.25, dict(neck1=(22, 0, 14), neck2=(26, 0, -10), head=(10, 0, 0), jaw=(-34, 0, 0), tail=(0, 0, 40))),
                 (0.65, dict(neck1=(-70, 0, 30), neck2=(-26, 0, 20), head=(20, 30, 0), jaw=(-26, 0, 0), tail=(0, 0, -20))),
                 (1.0, dict(neck1=(-76, 0, 34), neck2=(-26, 0, 24), head=(18, 60, 0), jaw=(-18, 0, 0),
                            tail=(0, 0, -14)))), u)
    return Fall(pose, flat=1.0 - 0.30 * _ramp(0.6, 1.0, u))


def _snuff(rig, u):
    """An elemental flares up once and burns out."""
    k = _ramp(0.18, 1.0, u)
    size = 1.0 + 0.28 * math.sin(min(1.0, u / 0.18) * math.pi) - 0.86 * k
    return Fall(dict(body=(0, 0, 160 * k, 0, 0, .14 * k, max(0.05, size)), ring=(0, 0, 500 * u, 0, 0, 0, 1 + 1.4 * k)),
                fade=1.0 - _ramp(0.55, 1.0, u), grey=0.7 * k)


def _wreck(rig, u):
    """A machine: it jerks, tips over and loses its parts."""
    jerk = 5 * math.sin(u * 120) * (u < 0.35)
    pose = dict(root=(-70 * _ramp(0.30, 0.65, u), jerk, jerk, 0, 0, .10 * _ramp(0.35, 0.65, u)))
    if u > 0.5:
        pose[FREE] = _pieces(rig, (u - 0.5) / 0.5, spread=0.55, hop=0.22, seed=17, keep=("body",))
    return Fall(pose, grey=0.35 * _ramp(0.3, 0.8, u))


DEATHS = dict(crumple=_crumple, topple=_topple, thrown=_thrown, sit=_sit, petrify=_petrify, bones=_bones,
              hood=_empty_hood, acid=_acid, swell=_swell, puddle=_puddle, rubble=_rubble, smoke=_smoke, flip=_flip,
              drop=_drop, deflate=_deflate, limp=_limp, snuff=_snuff, wreck=_wreck)


# ---------------------------------------------------------------------------
# What the renderer asks for
# ---------------------------------------------------------------------------
def stance(rig: Rig, time: float, moving: bool) -> Pose:
    idle, walk = FAMILIES[rig.family]
    return (walk if moving else idle)(rig, time)


def striking(rig: Rig, base: Pose, elapsed: float, windup: float, total: float, count: int,
             ranged: bool = False) -> Pose:
    """The running attack over the stance; ``count`` picks the next clip."""
    names = rig.ranged if ranged else rig.attacks
    clip = ATTACKS[names[count % len(names)]]
    t = elapsed / max(1e-6, windup) if elapsed < windup else \
        1.0 + (elapsed - windup) / max(1e-6, total - windup)
    # The stance gives way at once and comes back at the very end.
    hold = min(1.0, t / 0.35) if t < 1.0 else min(1.0, (2.0 - t) / 0.45)
    pose = play(clip, min(2.0, t))
    return blend(base, added(rig.options.get("stance", {}), pose) if rig.options.get("keep") else pose,
                 _ease(max(0.0, hold)))


def dying(rig: Rig, share: float) -> Fall:
    return DEATHS[rig.death](rig, min(1.0, max(0.0, share)))


def bend(rig: Rig, pose: Pose, arrays, flat: float = 1.0, wide: float = 1.0):
    """Vertices, normals and centres of ``arrays`` in this pose."""
    verts, corners, _counts, normals, centers = arrays[:5]
    verts, normals, centers = posed(rig, settle(rig, pose), verts, normals, centers, corners)
    soft = pose.get("squash")
    if soft is not None:
        wide, flat = wide * (1.0 + soft[3]), flat * (1.0 + soft[4])
    if flat != 1.0 or wide != 1.0:
        size = np.array((wide, wide, flat))
        verts, centers, normals = verts * size, centers * size, normals / size
        normals = normals / np.maximum(1e-9, np.linalg.norm(normals, axis=1))[:, None]
    return verts, normals, centers


def stain(fall: Fall, colors, glow):
    """Ash and acid over the colours of a dying body."""
    if fall.grey > 0.0:
        ash = colors.mean(axis=1, keepdims=True) * 0.80 + 40.0
        colors = colors + (ash - colors) * fall.grey
        glow = glow * (1.0 - fall.grey)
    if fall.gore > 0.0:
        rank = np.arange(len(colors)) * 7919 % 101 / 101.0
        hit = rank < fall.gore * 0.8
        colors = colors.copy()
        colors[hit] = np.array(fall.blood) * (0.70 + 0.15 * (np.arange(len(colors))[hit] % 3))[:, None]
    return colors, glow


__all__ = ["ATTACKS", "DEATHS", "FAMILIES", "Fall", "stance", "striking", "dying", "play", "bend", "stain"]
