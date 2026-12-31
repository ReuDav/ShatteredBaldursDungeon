"""A whip in a creature's hand: a chain of bones laid along a curve.

A clip does not turn the links one by one.  It only gives the pose an entry
``lash=(pitch, yaw, curl, sweep, wave, phase)`` in degrees, seen from the body:

* ``pitch`` is the way the whip leaves the hand: 0 hangs down, 90 points
  forward, 180 up, 270 back,
* ``yaw`` turns that to the left,
* ``curl`` and ``sweep`` add to pitch and yaw towards the tip, so the tip can
  lag behind the hand or overtake it,
* ``wave`` and ``phase`` lay the whip in bends.

:func:``settle`` turns the entry into bones that follow the hand.  Whatever
reaches the floor lies down on it.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, tube
from game.render3d.geometry import Color, shade
from game.render3d.mob_rig import FREE, Pose, Puppet, Rig, transforms

LINKS = 12
#: How the whip hangs when nobody moves it.
AT_REST = (20.0, -58.0, 4.0, -40.0, 34.0, 40.0)
FLOOR = .014


def _course(start, shape, length: float, floor: float = FLOOR):
    """``(place, pitch, yaw)`` of every link, and the tip."""
    pitch, yaw, curl, sweep, wave, phase = shape[:6]
    x, y, z = start
    out = []
    for i in range(LINKS):
        share = i / (LINKS - 1)
        p = math.radians(pitch + curl * share)
        w = math.radians(yaw + sweep * share + wave * share * math.sin(math.radians(phase) + share * 5.0))
        ahead, up = math.sin(p) * length, -math.cos(p) * length
        if z + up < floor:          # the rest of the link lies on the floor
            up = max(floor - z, -length)
            flat = math.sqrt(max(0.0, length * length - up * up))
            p = math.copysign(math.atan2(flat, -up), ahead)
            # A whip that comes straight down piles up instead of jumping to one side.
            ahead = flat * min(1.0, max(-1.0, 3.0 * ahead / length))
        out.append(((x, y, z), p, w))
        x, y, z = x - math.sin(w) * ahead, y + math.cos(w) * ahead, z + up
    return out, (x, y, z)


def add_whip(p: Puppet, bone: str, hand, color: Color, length: float = 1.55) -> None:
    """Hang a whip on ``bone``; ``hand`` is where the fingers close."""
    link = length / LINKS
    # Built without any turn to the side: ``settle`` turns the links from there.
    course, tip = _course(hand, (AT_REST[0], 0.0, AT_REST[2], 0.0, 0.0, 0.0), link)
    ends = [place for place, _pitch, _yaw in course[1:]] + [tip]
    parent = bone
    for i, ((place, _pitch, _yaw), end) in enumerate(zip(course, ends)):
        name = f"lash{i}"
        p.bone(name, parent, place)
        parent = name
        wide, thin = (.0125 - .0090 * (i + k) / LINKS for k in (0, 1))
        # Every link reaches a little into the next one, so bends stay closed.
        over = tuple(b + (b - a) * .10 for a, b in zip(place, end))
        p.put(name, tube([place, over], [wide, thin], shade(color, 1.0 if i % 2 else 1.35), sides=p.sides(5, 3)))
    if p.fine:
        p.put(parent, ball(tip, .0085, shade(color, 1.5), rz=.012, segments=4, rings=3))
    p.options["lash"] = dict(bone=bone, hand=tuple(hand), link=link, pitches=[pitch for _place, pitch, _yaw in course])


def settle(rig: Rig, pose: Pose) -> Pose:
    """The pose with the whip laid out from where the hand is now."""
    whip = rig.options.get("lash")
    if not whip:
        return pose
    turns, moves = transforms(rig, pose)
    hand = rig.index[whip["bone"]]
    start = turns[hand] @ whip["hand"] + moves[hand]
    shape = pose.get("lash") or AT_REST
    course, _tip = _course(start.tolist(), (*shape, *(0.0,) * 6)[:6], whip["link"])
    links = {}
    for i, ((place, pitch, yaw), rest) in enumerate(zip(course, whip["pitches"])):
        pivot = rig.pivots[rig.index[f"lash{i}"]]
        links[f"lash{i}"] = (math.degrees(pitch - rest), 0.0, math.degrees(yaw),
                             *(now - then for now, then in zip(place, pivot)))
    return {**pose, FREE: {**(pose.get(FREE) or {}), **links}}


__all__ = ["AT_REST", "LINKS", "add_whip", "settle"]
