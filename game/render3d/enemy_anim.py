"""Attack animation of every enemy, built from its existing model.

Creature models are single meshes made of separate closed pieces.  The first
time a model attacks, its pieces are sorted into bones (arm, head, tail, wing,
claw, weapon ...) by where they sit; afterwards an attack only multiplies a few
small matrices, and an idle creature costs nothing extra.

Everything here lives in the *canonical frame*: x sideways, +y forward, z up,
feet on z = 0.  ``pose`` returns vertices and face records in that frame.

An attack has two weights: ``w`` (wind-up) and ``s`` (strike).  The strike
arrives exactly when the engine lands the blow (end of the wind-up timer).
"""

from __future__ import annotations

import math

from game.render3d.mob_moves import Fall

try:
    import numpy as np
except ImportError:                     # the game also runs without numpy
    np = None


def _smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def attack_weights(elapsed: float, windup: float, total: float) -> tuple[float, float]:
    """``(w, s)`` at ``elapsed`` seconds of an attack."""
    snap = min(0.13, 0.40 * windup)
    draw = max(1e-3, windup - snap)
    if elapsed < draw:
        u = elapsed / draw
        return u * u * (3.0 - 2.0 * u), 0.0
    if elapsed < windup:
        u = (elapsed - draw) / snap
        u = 1.0 - (1.0 - u) ** 2
        return 1.0 - u, u
    u = min(1.0, (elapsed - windup) / max(0.02, total - windup))
    hold = 0.22                         # the blow stands for a moment
    if u < hold:
        return 0.0, 1.0
    u = (u - hold) / (1.0 - hold)
    return 0.0, 1.0 - u * u * (3.0 - 2.0 * u)


# ---------------------------------------------------------------------------
# Small matrix kit: a bone transform is (3x3 rotation, offset)
# ---------------------------------------------------------------------------

def _bone(pivot, rx=0.0, ry=0.0, rz=0.0, move=(0.0, 0.0, 0.0), scale=None):
    """Turn around ``pivot``; +rx lifts what hangs, -rx tips it forward."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    turn = np.array(((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))) @ \
        np.array(((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))) @ \
        np.array(((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx)))
    if scale is not None:
        turn = turn * np.asarray(scale)
    p = np.asarray(pivot, float)
    return turn, p + np.asarray(move, float) - turn @ p


def _join(outer, inner):
    return outer[0] @ inner[0], outer[0] @ inner[1] + outer[1]


_STILL = None if np is None else (np.eye(3), np.zeros(3))


# ---------------------------------------------------------------------------
# Rigs: style, and where the bones are (fractions of the model's height)
# ---------------------------------------------------------------------------
# Humanoids: side = beyond this |x| a piece belongs to an arm; hip / neck
# split legs, body and head; shoulder = (|x|, z).  ``weapon`` picks the pieces
# of a held weapon, ``grip`` is where the hand holds it.

_MAN = dict(side=0.165, hip=0.36, neck=0.75, shoulder=(0.21, 0.66))


def _man(style, **more):
    return dict(_MAN, style=style, **more)


RIGS: dict[str, dict] = {
    "gnoll": _man("spear", side=0.115, hip=0.27, neck=0.50, shoulder=(0.15, 0.44),
                  weapon=lambda x, y, z: x > 0.160 and y > 0.080,
                  grip=(0.184, 0.104, 0.40), second="chop"),
    "humanoid": _man("chop", weapon=lambda x, y, z: x > 0.235,
                     grip=(0.266, 0.0, 0.40), second="stab"),
    # He hurls the star of his right hand from behind the shoulder.
    "tengu": _man("chop", hand=-1, side=0.155, hip=0.33, neck=0.685, shoulder=(0.174, 0.65),
                  weapon=lambda x, y, z: x < -0.16 and y > 0.165 and z < 0.55,
                  grip=(-0.192, 0.155, 0.38), second="cast", death="smoke"),
    "goo": dict(style="blob", second="stomp", death="melt"),
    "yog": dict(style="gaze", second="burst", death="sink"),
    "mimic": dict(style="chomp", second="ram", death="pieces"),
    "dm100": dict(style="zap", second="ram", death="pieces"),
    "dm201": dict(style="gun", second="stomp", death="pieces"),
    "dm200": dict(style="ram", second="stomp", death="pieces"),
    "dm300": dict(style="stomp", second="ram", death="pieces"),
    "swarm": dict(style="burst", second="zap", death="pieces"),
    **{f"fist_{kind}": dict(style="fist", second="ram", death="pieces") for kind in (
        "burning", "soiled", "rotting", "rusted", "bright", "dark")},
}
# Variants keep the bones of the creature they were built from.
for _name in ("gnoll_brute", "armored_brute", "gnoll_brute_risen", "armored_brute_risen"):
    RIGS[_name] = RIGS["gnoll"]
RIGS["mimic_gold"] = RIGS["mimic_diamond"] = RIGS["mimic"]


class _Skeleton:
    """A model cut into bones, in the canonical frame."""

    def __init__(self, sprite: str, mesh, records, base_yaw: float) -> None:
        self.mesh = mesh                # keeps id(mesh) valid as a cache key
        self.rig = RIGS.get(sprite, dict(style="lunge"))
        ca, sa = math.cos(base_yaw), math.sin(base_yaw)
        turn = np.array(((ca, -sa, 0.0), (sa, ca, 0.0), (0.0, 0.0, 1.0)))
        self.points = np.array(mesh.vertices, float) @ turn.T
        self.normals = np.array([record[1] for record in records], float) @ turn.T
        self.centers = np.array([record[2] for record in records], float) @ turn.T
        self.static = [(record[0], record[3], record[4]) for record in records]
        self.low, self.high = self.points.min(0), self.points.max(0)
        self.height = max(1e-3, float(self.high[2]))
        self.tips: dict = {}
        piece = self._pieces(records)
        order = {root: i for i, root in enumerate(sorted(set(piece)))}
        self.piece = np.array([order[root] for root in piece])
        self.first = np.array([record[0][0] for record in records])
        self.loose = None
        names: list[str] = []
        of_piece = {}
        for root in sorted(set(piece)):
            cloud = self.points[[i for i, r in enumerate(piece) if r == root]]
            bone = self._bone_of(cloud.min(0), cloud.max(0))
            if bone not in names:
                names.append(bone)
            of_piece[root] = names.index(bone)
        self.bones = names
        index = np.array([of_piece[root] for root in piece])
        self.rows = [np.nonzero(index == i)[0] for i in range(len(names))]
        face = np.array([of_piece[piece[record[0][0]]] for record in records])
        self.face_rows = [np.nonzero(face == i)[0] for i in range(len(names))]

    def _pieces(self, records) -> list[int]:
        parent = list(range(len(self.points)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for record in records:
            root = find(record[0][0])
            for i in record[0][1:]:
                parent[find(i)] = root
        return [find(i) for i in range(len(self.points))]

    # -- which bone a piece belongs to ---------------------------------
    def _bone_of(self, low, high) -> str:
        rig, style = self.rig, self.rig["style"]
        x, y, z = (low + high) * 0.5
        size = high - low
        if "side" in rig:
            h = self.height
            x, y, z = x / h, y / h, z / h
            wings = rig.get("wings")
            if wings is not None and y < wings and z > 0.40:
                return "wing+" if x > 0 else "wing-"
            weapon = rig.get("weapon")
            if weapon is not None and weapon(x, y, z):
                if style == "dual":
                    return "blade+" if x > 0 else "blade-"
                return "weapon"
            if z > rig["neck"]:
                return "head"
            if y < -0.14 and z < 0.60 and not rig.get("robe"):
                return "body"           # tail or cape
            reach = z > 0.17 and (abs(x) > rig["side"] * 1.15
                                  or (y > 0.16 and abs(x) > 0.09))
            if ((abs(x) > rig["side"] and z > rig["hip"] * 0.85 and size[2] < 0.5 * h)
                    or (reach and z < rig["hip"] and not rig.get("robe"))):
                return "arm+" if x > 0 else "arm-"
            if z < rig["hip"]:
                if rig.get("robe"):
                    return "robe"
                return "leg+" if x > 0 else "leg-"
            return "body"
        span = self.high - self.low
        along = (y - self.low[1]) / max(1e-6, span[1])     # 0 tail .. 1 nose
        tall = z / self.height
        if style == "burst":
            middle = max(size) > 0.55 * max(span)
            return "body" if middle or tall < 0.18 else "spark"
        if style == "chomp":
            return "lid" if tall > 0.55 and size[2] < 0.7 * self.height else "body"
        if style == "gun":
            return "gun" if tall > 0.70 and along > 0.62 else \
                "turret" if tall > 0.62 else "body"
        return "body"

    # -- posing --------------------------------------------------------
    def pose(self, w: float, s: float, clock: float, mirror: bool, count: int = 0):
        """Vertices, normals and centres for the weights ``w`` and ``s``.

        Every other pair of blows comes from the creature's second move.
        """
        style = self.rig["style"]
        second = self.rig.get("second")
        if second and count // 2 % 2:
            style = second
        moves = _MAN_MOVES(self, w, s, mirror, style) if "side" in self.rig else \
            _BEAST[style](self, w, s, clock, mirror)
        return self._moved(moves)

    def walk(self, clock: float):
        """Legs and arms swing, everything else bobs along."""
        h, swing = self.height, math.sin(clock * 9.0)
        bob = _bone((0.0, 0.0, 0.0), ry=0.03 * swing, move=(0.0, 0.0, 0.022 * h * abs(swing)))
        moves = {"root": bob, "body": bob}
        if "side" in self.rig:
            hip = (0.0, 0.0, self.rig["hip"] * h)
            sx, sz = (part * h for part in self.rig["shoulder"])
            for mark, side in (("+", 1), ("-", -1)):
                moves["leg" + mark] = _join(bob, _bone(hip, rx=0.5 * side * swing))
                moves["arm" + mark] = _join(bob, _bone((side * sx, 0.0, sz), rx=-0.18 * side * swing))
            hand = "arm+" if self.rig.get("hand", 1) > 0 else "arm-"
            moves["weapon"] = moves[hand]
        return self._moved(moves)

    def idle(self, clock: float):
        """A fist of Yog: the hand hovers, all that grows on it is alive."""
        piece, h = self.piece, self.height
        count = int(piece.max()) + 1
        if self.loose is None:
            size = np.maximum(1, np.bincount(piece, minlength=count))
            middle = np.stack([np.bincount(piece, self.points[:, k], count) / size for k in range(3)], 1)
            reach = np.zeros(count)
            np.maximum.at(reach, piece, np.linalg.norm(self.points - middle[piece], axis=1))
            # Small pieces are flames, tufts, crystals and drops; big ones the hand.
            self.loose = middle, np.clip(1.6 - reach / (0.16 * h), 0.0, 1.0)
        middle, free = self.loose
        phase = np.arange(count) * 2.399
        beat, sway = np.sin(clock * 6.5 + phase), np.sin(clock * 4.1 + phase * 1.7)
        bob = 0.030 * h * math.sin(clock * 1.8)
        out = []
        for cloud, owner in ((self.points, piece), (self.centers, piece[self.first])):
            away = cloud - middle[owner]
            grow = (1.0 + 0.30 * beat * free)[owner][:, None]
            moved = middle[owner] + away * grow
            moved[:, 0] += (0.022 * h * sway * free)[owner]
            moved[:, 2] += (0.020 * h * beat * free)[owner] + bob * np.clip(cloud[:, 2] / h, 0.0, 1.0)
            out.append(moved)
        points, centers = out
        return points, self.normals, centers

    def _moved(self, moves):
        points = np.empty_like(self.points)
        normals = np.empty_like(self.normals)
        centers = np.empty_like(self.centers)
        root = moves.get("root", _STILL)
        for name, rows, faces in zip(self.bones, self.rows, self.face_rows):
            turn, offset = moves.get(name) or moves.get(name[:-1]) or root
            points[rows] = self.points[rows] @ turn.T + offset
            centers[faces] = self.centers[faces] @ turn.T + offset
            normals[faces] = self.normals[faces] @ turn.T
        return points, normals, centers

    # -- dying ---------------------------------------------------------
    def fall(self, u: float):
        """``(vertices, normals, centres, Fall)`` at ``u`` (0..1) of the death."""
        kind, h = self.rig.get("death", "tip"), self.height
        if kind == "pieces":
            return self._wreck(u)
        ease = _smooth(u / 0.7)
        fall = Fall({})
        if kind == "melt":
            fall = Fall({}, flat=max(0.06, 1.0 - 0.94 * _smooth(u)), wide=1.0 + 0.45 * _smooth(u))
            root = _STILL
        elif kind == "sink":
            fall = Fall({}, flat=1.0 - 0.45 * _smooth((u - 0.4) / 0.6), grey=0.6 * ease,
                        fade=1.0 - _smooth((u - 0.7) / 0.3))
            root = _bone((0.0, 0.0, 0.3 * h), rx=0.30 * ease, rz=0.5 * ease, move=(0.0, 0.0, -0.22 * h * ease))
        elif kind == "smoke":
            root = _bone((0.0, 0.0, 0.0), rx=-0.5 * ease, move=(0.0, 0.05 * h, -0.10 * h * ease))
            fall = Fall({}, grey=0.7 * ease, fade=1.0 - _smooth((u - 0.45) / 0.55))
        else:                               # down on the haunches, then onto the side
            sit, over = _smooth(u / 0.4), _smooth((u - 0.38) / 0.45)
            root = _bone((0.0, 0.0, 0.0), rx=-0.18 * sit, ry=1.42 * over,
                         move=(-0.10 * h * over, 0.0, (-0.14 * sit + 0.27 * over) * h))
        moves = {"root": root, "body": root}
        if "side" in self.rig and kind in ("tip", "smoke"):
            hip = (0.0, 0.0, self.rig["hip"] * h)
            limp = _smooth(u / 0.6)
            for mark, side in (("+", 1), ("-", -1)):
                moves["leg" + mark] = _join(root, _bone(hip, rx=(0.7 + 0.25 * side) * limp))
            moves["head"] = _join(root, _bone((0.0, 0.0, self.rig["neck"] * h), rx=-0.55 * limp))
        points, normals, centers = self._moved(moves)
        size = np.array((fall.wide, fall.wide, fall.flat))
        points, centers = points * size, centers * size
        points[:, 2] = np.maximum(points[:, 2], 0.012)
        return points, normals, centers, fall

    def _wreck(self, u: float):
        """Every closed piece of the model comes off and drops to the floor."""
        shake = 0.02 * self.height * math.sin(u * 150.0) * (u < 0.3)
        t = max(0.0, u - 0.25) / 0.75
        points, centers = self.points.copy(), self.centers.copy()
        piece = self.piece
        rng = np.random.default_rng(len(piece))
        count = int(piece.max()) + 1
        middle = np.stack([np.bincount(piece, points[:, k], count) / np.maximum(1, np.bincount(piece, minlength=count))
                           for k in range(3)], 1)
        low = np.full(count, 9.0)
        np.minimum.at(low, piece, points[:, 2])
        drop = np.minimum(np.maximum(low - 0.02, 0.0), 2.6 * t * t * self.height)
        side = np.minimum(1.0, t * 1.6) * self.height * 0.42
        move = np.stack((middle[:, 0] * 0.5 + rng.uniform(-1, 1, count) * side,
                         middle[:, 1] * 0.5 + rng.uniform(-1, 1, count) * side,
                         -drop + 0.30 * self.height * rng.random(count) * math.sin(min(1.0, t * 1.4) * math.pi)), 1)
        move *= min(1.0, t * 4.0)
        points += move[piece] + (shake, 0.0, 0.0)
        centers += move[piece[self.first]] + (shake, 0.0, 0.0)
        points[:, 2] = np.maximum(points[:, 2], 0.012)
        return points, self.normals, centers, Fall({}, grey=0.5 * _smooth(u))


# ---------------------------------------------------------------------------
# Humanoid moves
# ---------------------------------------------------------------------------

def _MAN_MOVES(sk: _Skeleton, w: float, s: float, mirror: bool, style: str = "") -> dict:
    rig, h = sk.rig, sk.height
    style = style or rig["style"]
    hand = rig.get("hand", 1)           # the side that holds the weapon
    armed = "weapon" in sk.bones
    if mirror and not armed:
        hand = -hand
    sx, sz = rig["shoulder"][0] * h, rig["shoulder"][1] * h
    hip = (0.0, 0.0, rig["hip"] * h)
    near, far = ("arm+", "arm-") if hand > 0 else ("arm-", "arm+")
    pivot_near, pivot_far = (hand * sx, 0.0, sz), (-hand * sx, 0.0, sz)
    # Body: (lean, twist, forward, up); arms: raise around the shoulder.
    # ``weapon`` is the weapon's own tilt in the end, whatever the arm does.
    lean = twist = go = up = 0.0
    arm = other = sweep = 0.0
    tilt = None
    push = (0.0, 0.0, 0.0)
    if style == "chop":
        lean, twist = 0.20 * w - 0.34 * s, hand * (-0.40 * w + 0.45 * s)
        go = (-0.10 * w + 0.26 * s) * h
        arm, other = 2.5 * w + 0.75 * s, -0.5 * w + 0.5 * s
        tilt = 0.85 * w - 1.75 * s
    elif style == "stab":
        lean, twist = 0.10 * w - 0.42 * s, hand * (-0.62 * w + 0.60 * s)
        go = (-0.12 * w + 0.40 * s) * h
        arm, other = -0.75 * w + 0.95 * s, 0.7 * w - 0.6 * s
        tilt = -0.10 * w - 0.55 * s
    elif style == "spear":
        lean, twist = 0.08 * w - 0.22 * s, hand * (-0.50 * w + 0.35 * s)
        go = (-0.12 * w + 0.24 * s) * h
        arm, other = 0.35 * w + 0.95 * s, 0.9 * w + 0.6 * s
        tilt = -1.45 * w - 1.50 * s
        push = (0.0, (-0.14 * w + 0.22 * s) * h, 0.0)
    elif style == "dual":
        lean, go = 0.16 * w - 0.32 * s, (-0.10 * w + 0.34 * s) * h
        twist = hand * (-0.25 * w + 0.35 * s)
        arm = other = 1.55 * w - 0.25 * s
        sweep = -0.45 * w + 0.55 * s
    elif style == "claw":
        lean, twist = 0.18 * w - 0.38 * s, hand * (-0.55 * w + 0.65 * s)
        go = (-0.10 * w + 0.32 * s) * h
        bent = rig.get("bent", 0.0)     # arms already stretched forward
        arm = (2.30 - bent) * w + (0.70 - 0.8 * bent) * s
        other = 0.35 * w - 0.45 * s
        sweep = -0.45 * w + 0.60 * s
    elif style == "grab":
        lean, go = 0.16 * w - 0.45 * s, (-0.06 * w + 0.34 * s) * h
        arm = other = 0.95 * w - 0.25 * s
        sweep = -0.50 * w + 0.45 * s
        twist = hand * 0.12 * (w - s)
    elif style == "punch":
        lean, twist = 0.06 * w - 0.24 * s, hand * (-0.75 * w + 0.80 * s)
        go = (-0.06 * w + 0.36 * s) * h
        arm, other = -0.85 * w + 1.62 * s, 1.15 * w + 0.35 * s
        push = (0.0, 0.10 * s * h, 0.0)
    elif style == "slam":
        lean, go = 0.22 * w - 0.48 * s, (-0.05 * w + 0.20 * s) * h
        up = 0.07 * w * h
        arm = other = 2.75 * w + 0.95 * s
        sweep = 0.10 * w + 0.25 * s
    else:                               # cast
        lean, twist = 0.14 * w - 0.24 * s, hand * (-0.25 * w + 0.40 * s)
        go, up = (-0.05 * w + 0.10 * s) * h, 0.06 * w * h
        arm, other = 1.75 * w + 1.35 * s, 1.15 * w + 1.45 * s
        sweep = -0.25 * w + 0.10 * s
        tilt = 0.12 * w - 0.62 * s
    up += rig.get("hover", 0.0) * w * h
    root = _bone((0.0, 0.0, 0.0), move=(0.0, go * 0.55, up))
    body = _join(root, _bone(hip, rx=lean, rz=twist, move=(0.0, go * 0.45, 0.0)))
    # Arms swing inward (sweep) around the vertical as they come down.
    first = _join(body, _bone(pivot_near, rx=arm, rz=hand * sweep, move=push))
    second = _join(body, _bone(pivot_far, rx=other, rz=-hand * sweep))
    moves = {"root": root, "body": body, near: first, far: second,
             "robe": _join(root, _bone((0.0, 0.0, 0.0), rx=lean * 0.35)),
             "head": _join(body, _bone((0.0, 0.0, rig["neck"] * h),
                                       rx=-0.5 * lean, rz=-0.7 * twist))}
    stride = 0.30 * w - 0.55 * s        # a step into the blow
    moves["leg+"] = _join(root, _bone((0.0, 0.0, hip[2]), rx=-hand * stride))
    moves["leg-"] = _join(root, _bone((0.0, 0.0, hip[2]), rx=hand * stride))
    if armed:
        grip = np.asarray(rig["grip"]) * h
        own = tilt - lean - arm if tilt is not None else 0.0
        moves["weapon"] = _join(first, _bone(grip, rx=own))
    if style == "dual":
        for mark, bone, side in (("blade+", "arm+", 1), ("blade-", "arm-", -1)):
            grip = np.asarray(rig["grip"]) * h * (side, 1, 1)
            moves[mark] = _join(moves[bone], _bone(grip, rx=0.35 * w - 0.75 * s))
    beat = 0.55 * w - 0.45 * s
    for mark, side in (("wing+", 1), ("wing-", -1)):
        moves[mark] = _join(body, _bone((side * 0.10 * h, -0.10 * h, 0.55 * h),
                                        ry=-side * beat, rz=side * 0.45 * s))
    return moves


# ---------------------------------------------------------------------------
# Beasts, blobs and machines
# ---------------------------------------------------------------------------

def _blob(sk, w, s, clock, mirror):
    h = sk.height
    quiver = 0.05 * math.sin(clock * 40.0) * s * (1.0 - s) * 4.0
    flat = 1.0 - 0.34 * w + 0.20 * s + quiver
    wide = 1.0 + 0.17 * w - 0.08 * s
    return {"root": _bone((0.0, 0.0, 0.0), rx=-0.16 * s,
                          move=(0.0, (-0.08 * w + 0.36 * s) * h,
                                0.22 * h * math.sin(s * math.pi * 0.85)),
                          scale=(wide, wide + 0.18 * s, flat))}


def _burst(sk, w, s, clock, mirror):
    h = sk.height
    shake = 0.025 * math.sin(clock * 55.0) * w
    root = _bone((0.0, 0.0, 0.5 * h), rx=0.10 * w - 0.38 * s,
                 move=(shake * h, (-0.06 * w + 0.34 * s) * h, (0.16 * w) * h),
                 scale=(1.0 - 0.12 * w + 0.10 * s,) * 3)
    spread = 1.0 - 0.28 * w + 0.45 * s
    return {"root": root, "spark": _join(root, _bone(
        (0.0, 0.0, 0.45 * h), rz=(1.6 * w + 2.8 * s) * (-1 if mirror else 1),
        scale=(spread, spread, 1.0 + 0.2 * s)))}


def _gaze(sk, w, s, clock, mirror):
    h = sk.height
    shake = 0.018 * math.sin(clock * 60.0) * w * w
    return {"root": _bone((0.0, 0.0, 0.35 * h), rx=-0.10 * w + 0.26 * s,
                          move=(shake * h, (0.04 * w - 0.13 * s) * h, 0.05 * h * w),
                          scale=(1.0 - 0.06 * w + 0.08 * s, 1.0 - 0.06 * w,
                                 1.0 + 0.06 * w - 0.05 * s))}


def _chomp(sk, w, s, clock, mirror):
    h, length = sk.height, sk.high[1] - sk.low[1]
    hop = 0.30 * h * math.sin(min(1.0, s) * math.pi * 0.8)
    root = _bone((0.0, sk.low[1], 0.0), rx=0.20 * w - 0.16 * s,
                 move=(0.0, (-0.06 * w + 0.42 * s) * length, hop))
    return {"root": root, "lid": _join(root, _bone(
        (0.0, sk.low[1] + 0.05 * length, 0.50 * h), rx=0.62 * w - 0.24 * s))}


def _zap(sk, w, s, clock, mirror):
    h = sk.height
    shake = 0.02 * math.sin(clock * 70.0) * w
    side = -1 if mirror else 1
    return {"root": _bone((0.0, 0.0, 0.0), rx=0.10 * w - 0.20 * s,
                          rz=side * (-0.45 * w + 0.40 * s),
                          move=(shake * h, (-0.03 * w + 0.14 * s) * h, 0.0))}


def _gun(sk, w, s, clock, mirror):
    h = sk.height
    root = _bone((0.0, 0.0, 0.0), rx=0.05 * s, move=(0.0, -0.05 * s * h, -0.04 * w * h))
    turret = _join(root, _bone((0.0, 0.0, 0.7 * h), rx=-0.12 * w + 0.16 * s,
                               rz=0.05 * math.sin(clock * 30.0) * w))
    return {"root": root, "turret": turret, "gun": _join(
        turret, _bone((0.0, 0.0, 0.8 * h), move=(0.0, (0.03 * w - 0.17 * s) * h, 0.0)))}


def _ram(sk, w, s, clock, mirror):
    h = sk.height
    shake = 0.015 * math.sin(clock * 65.0) * w
    return {"root": _bone((0.0, sk.low[1], 0.0), rx=0.14 * w - 0.10 * s,
                          move=(shake * h, (-0.16 * w + 0.46 * s) * h, 0.0))}


def _stomp(sk, w, s, clock, mirror):
    h = sk.height
    side = -1 if mirror else 1
    return {"root": _bone((side * 0.5 * sk.high[0], 0.0, 0.0),
                          rx=0.12 * w - 0.18 * s, ry=side * 0.26 * w,
                          move=(0.0, (-0.03 * w + 0.16 * s) * h, 0.0),
                          scale=(1.0 + 0.04 * s, 1.0 + 0.04 * s, 1.0 - 0.07 * s))}


def _fist(sk, w, s, clock, mirror):
    h = sk.height
    return {"root": _bone((0.0, 0.0, 0.0), rx=0.40 * w - 0.20 * s,
                          move=(0.0, (-0.10 * w + 0.30 * s) * h, 0.95 * w * h),
                          scale=(1.0 + 0.12 * s, 1.0 + 0.12 * s, 1.0 - 0.20 * s))}


def _lunge(sk, w, s, clock, mirror):
    h = sk.height
    return {"root": _bone((0.0, 0.0, 0.0), rx=0.16 * w - 0.26 * s,
                          move=(0.0, (-0.10 * w + 0.32 * s) * h, 0.0))}


_BEAST = {"blob": _blob,
          "burst": _burst, "gaze": _gaze, "chomp": _chomp, "zap": _zap,
          "gun": _gun, "ram": _ram, "stomp": _stomp, "fist": _fist,
          "lunge": _lunge}

_CACHE: dict[int, _Skeleton] = {}


def _skeleton(sprite: str, mesh, records, base_yaw: float) -> _Skeleton:
    skeleton = _CACHE.get(id(mesh))
    if skeleton is None or skeleton.mesh is not mesh:
        if len(_CACHE) > 160:
            _CACHE.clear()
        skeleton = _CACHE[id(mesh)] = _Skeleton(sprite, mesh, records, base_yaw)
    return skeleton


def pose_arrays(sprite: str, mesh, records, base_yaw: float, w: float, s: float,
                clock: float = 0.0, mirror: bool = False, count: int = 0):
    """Posed ``(vertices, normals, centres)`` arrays in the canonical frame."""
    if np is None or not mesh.vertices:
        return None
    return _skeleton(sprite, mesh, records, base_yaw).pose(w, s, clock, mirror, count)


def walk_arrays(sprite: str, mesh, records, base_yaw: float, clock: float):
    """The same arrays of a walking creature."""
    if np is None or not mesh.vertices:
        return None
    return _skeleton(sprite, mesh, records, base_yaw).walk(clock)


def idle_arrays(sprite: str, mesh, records, base_yaw: float, clock: float):
    """A creature that never holds still: the fists of Yog-Dzewa."""
    if np is None or not mesh.vertices:
        return None
    return _skeleton(sprite, mesh, records, base_yaw).idle(clock)


def death_arrays(sprite: str, mesh, records, base_yaw: float, share: float):
    """``(vertices, normals, centres, Fall)`` of a dying creature."""
    return _skeleton(sprite, mesh, records, base_yaw).fall(min(1.0, max(0.0, share)))


def pose(sprite: str, mesh, records, base_yaw: float, w: float, s: float,
         clock: float = 0.0, mirror: bool = False):
    """The same as lists: ``(vertices, face records)``, or None."""
    posed = pose_arrays(sprite, mesh, records, base_yaw, w, s, clock, mirror)
    if posed is None:
        return None
    points, normals, centers = posed
    skeleton = _CACHE[id(mesh)]
    faces = [(indices, normal, center, color, glow)
             for (indices, color, glow), normal, center in
             zip(skeleton.static, normals.tolist(), centers.tolist())]
    return points.tolist(), faces


def streaks(mesh, elapsed: float, windup: float, total: float, mirror: bool) -> list:
    """Paths of the striking tips: lists of (inner, outer), newest first."""
    skeleton = _CACHE.get(id(mesh))
    if np is None or skeleton is None or "side" not in skeleton.rig:
        return []
    rig, bones = skeleton.rig, skeleton.bones
    style = rig["style"]
    if style in ("cast", "spear", "punch", "grab"):
        return []
    if "weapon" in bones:
        moving = ["weapon"]
    elif style == "dual":
        moving = ["blade+", "blade-"]
    elif style == "slam":
        moving = ["arm+", "arm-"]
    else:
        moving = ["arm-" if mirror else "arm+"]
    paths = []
    for bone in moving:
        if bone not in bones:
            continue
        ends = skeleton.tips.get(bone)
        if ends is None:
            cloud = skeleton.points[skeleton.rows[bones.index(bone)]]
            if bone.startswith("arm"):
                root = np.array((math.copysign(rig["shoulder"][0], 1 if bone[-1] == "+" else -1),
                                 0.0, rig["shoulder"][1])) * skeleton.height
            else:
                root = np.asarray(rig["grip"]) * skeleton.height
                if bone == "blade-":
                    root = root * (-1, 1, 1)
            outer = cloud[np.argmax(((cloud - root) ** 2).sum(1))]
            ends = skeleton.tips[bone] = np.stack((root + (outer - root) * 0.55, outer))
        path = []
        for index in range(6):
            w, s = attack_weights(max(0.0, elapsed - index * 0.018), windup, total)
            turn, offset = _MAN_MOVES(skeleton, w, s, mirror)[bone]
            path.append(tuple(map(tuple, (ends @ turn.T + offset).tolist())))
        paths.append(path)
    return paths
