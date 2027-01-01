"""Baldur's Gate style tilted perspective camera for the software renderer.

The camera is split into a logical goal state (``target_goal``,
``desired_yaw``, ``desired_pitch``, ``target_distance`` and ``mode``) and a
damped render state (``target``, ``yaw``, ``pitch_deg`` and ``distance``).
Every frame the render state moves towards the goal with a delta-time based
exponential smoothing (``1 - exp(-speed * dt)``); ``dt`` is clamped to 0.05 s
so a long frame or an alt-tab never makes the view jump.

Automatic context profiles widen the view in open halls and tighten it in
corridors without any menu.  Manual zoom and pitch always modify the player's
own base values, so the automatic profile never overrides them.  The render
basis vectors are pre-allocated lists updated in place, so a steady camera
frame allocates no new vectors or matrices.
"""

from __future__ import annotations

import math

from game.config import TILE, VIEW_H, VIEW_W

NEAR = 0.16

# Zoom limits (horizontal orbit radius, in tiles).  The camera height follows
# the radius, so zooming keeps the BG tilt, but the closest stops are much
# tighter than before: at MIN_DISTANCE the camera sits almost on the hero's
# shoulder and the armour layers, hands and weapon are clearly readable.
MIN_DISTANCE = 1.55
MAX_DISTANCE = 23.0
DEFAULT_DISTANCE = 9.5
# The camera never sinks below this height, or the close-up looks up the
# hero's nose instead of at the model.
MIN_HEIGHT = 0.95

# How far the camera focus may be pushed away from the hero (edge panning and
# drag-panning share this budget).
PAN_LIMIT = 30.0

# Tilt limits in degrees: 20 is almost eye level and 70 looks straight down.
PITCH_MIN = 20.0
PITCH_MAX = 70.0
DEFAULT_PITCH = 35.0
DEFAULT_YAW = math.radians(-16.0)

# A long frame must not teleport the damping state.
MAX_DT = 0.05

# Automatic context profile offsets around the player's own zoom and pitch:
# (distance offset in tiles, pitch offset in degrees).
PROFILE_OFFSETS = (
    (-1.4, -5.0),   # 0: corridor / narrow passage
    (0.0, 0.0),     # 1: ordinary room
    (1.3, 4.0),     # 2: large / open hall or arena
)
PROFILE_OPEN_ROOM_AREA = 64
PROFILE_SMOOTH_SPEED = 1.7
YAW_SMOOTH_SPEED = 18.0
PITCH_SMOOTH_SPEED = 7.5
ZOOM_SMOOTH_SPEED = 9.0
TARGET_SMOOTH_SPEED = 13.0
LOOKAHEAD_SMOOTH_SPEED = 6.0
# Below this many tiles the camera ignores microscopic hero movement, so a
# hero stepping between pixels never makes the view tremble.
TARGET_DEADZONE = 0.004
TARGET_SETTLE = 0.002
LOOKAHEAD_MAX = 1.25
# A jump larger than this (teleport scroll, chasm, knockback) cuts the view
# to the new focus instead of flying across the whole level.
TELEPORT_SNAP_DISTANCE = 2.75
CONTEXT_SAMPLE_RADIUS = 3

# --- the hero's own cameras (behind his back, through his eyes) ---------------
#: Degrees above (+) or below (-) the line from his back to his chest.
TILT_MIN, TILT_MAX, DEFAULT_TILT = -40.0, 80.0, 24.0
#: Degrees he looks down (+) or up (-).
GAZE_MIN, GAZE_MAX, DEFAULT_GAZE = -55.0, 65.0, 8.0
FOLLOW_DISTANCE = 4.6
KNEES, CHEST, EYES = 0.36, 0.80, 0.98
WALL_HEIGHT = 1.46                      # a little more than the masonry
LIFT_MAX = 60.0                         # steeper than this it comes closer instead
NEAREST = 0.34
WALL_SMOOTH_SPEED = 7.0


#: How far down the picture the middle of the lens points.
_HORIZON = {"orbit": 0.60, "behind": 0.58, "eyes": 0.50}


def _clamp_dt(dt: float) -> float:
    return 0.0 if dt <= 0.0 else (MAX_DT if dt > MAX_DT else dt)


def _wrap_angle(angle: float) -> float:
    return (angle + math.pi) % math.tau - math.pi


def _clamp(value: float, low: float, high: float) -> float:
    return low if value < low else (high if value > high else value)


class CameraRig:
    """Camera goal/render state machine with adaptive, menu-free profiles.

    ``yaw`` follows the usual top-down convention: an orbit around the focus.
    ``rotate(radians)`` turns the camera right for positive radians (clockwise
    seen from above), so dragging right or pressing the right camera key turns
    the view to the right.
    """

    def __init__(self) -> None:
        # --- logical goal state -------------------------------------
        self.mode = "follow"
        self.target_goal = [0.0, 0.0]
        self.desired_yaw = DEFAULT_YAW
        self.desired_pitch = DEFAULT_PITCH
        # Player-owned manual zoom/pitch: the automatic profile adds only a
        # small contextual offset around these values.
        self.target_distance = DEFAULT_DISTANCE
        self.base_pitch = DEFAULT_PITCH
        # Damped render state.
        self.target = [0.0, 0.0]
        self.yaw = DEFAULT_YAW
        self.pitch_deg = DEFAULT_PITCH
        self.distance = DEFAULT_DISTANCE
        self.offset = [0.0, 0.0]
        self.lookahead = [0.0, 0.0]
        self.lookahead_goal = [0.0, 0.0]
        self._follow_hero = [0.0, 0.0]
        self._profile_distance_offset = 0.0
        self._profile_pitch_offset = 0.0
        # Context cache: only a new tile / combat state recomputes openness.
        self._ctx_level = None
        self._ctx_tx = -999999
        self._ctx_ty = -999999
        self.context_kind = 1
        self.context_combat = False
        # The running game looks over the hero's shoulder or through his eyes;
        # tools and staged scenes keep the classic orbit around a spot.
        self.behind = False
        self.staged = False
        self.tilt = DEFAULT_TILT
        self.gaze = DEFAULT_GAZE
        self._lift = 0.0                # degrees the walls push it up
        self._reach = DEFAULT_DISTANCE  # tiles from his chest to the lens
        self._framed = "orbit"
        self.ground = 0.0                       # height of the floor under the hero
        self._returning = False         # gliding home from a free look round
        # While True (a UI overlay owns the input) world pan/orbit is paused.
        self.input_blocked = False
        # Map clamp values from the last follow/clamp call.
        self._map_w = 0.0
        self._map_h = 0.0
        self._margin_x = 0.0
        self._margin_y = 0.0
        self.fov = math.radians(55.0)
        # The frustum half-tangents never change: caching them keeps the
        # per-tile visibility test free of two tan() calls.
        self._tan_v = math.tan(self.fov * 0.5)
        self._tan_h = self._tan_v * VIEW_W / VIEW_H
        self._dirty = True
        # Pre-allocated render basis (lists so updates never allocate).
        self._position = [0.0, 0.0, 0.0]
        self._look = [0.0, -1.0, 0.0]
        self._right = [1.0, 0.0, 0.0]
        self._up = [0.0, 0.0, 1.0]
        self.forward = [0.0, -1.0]
        self.right = [1.0, 0.0]
        self._sync_horizontal()
        self.render_scale = 1.0
        self.viewport_w = VIEW_W
        self.viewport_h = VIEW_H
        self._base_focal = (VIEW_H * 0.5) / math.tan(self.fov * 0.5)
        self._base_center_x = VIEW_W * 0.5
        self._base_center_y = VIEW_H * 0.60
        self._focal = self._base_focal
        self.center_x = self._base_center_x
        self.center_y = self._base_center_y

    # ------------------------------------------------------------------
    # Viewport / resolution
    # ------------------------------------------------------------------
    def set_viewport(self, width: int, height: int) -> None:
        """Adapt the frustum and principal point to a new viewport size.

        Wider or taller windows keep the vertical field of view and extend
        the horizontal coverage instead of adding black bars.  The focal
        length follows the viewport height so the perspective stays stable.
        """
        width = max(320, int(width))
        height = max(200, int(height))
        if width == self.viewport_w and height == self.viewport_h:
            return
        self.viewport_w = width
        self.viewport_h = height
        self._tan_h = self._tan_v * width / height
        self._base_focal = (height * 0.5) / math.tan(self.fov * 0.5)
        self._base_center_x = width * 0.5
        self._base_center_y = height * _HORIZON[self.view]
        self._focal = self._base_focal * self.render_scale
        self.center_x = self._base_center_x * self.render_scale
        self.center_y = self._base_center_y * self.render_scale
        # A resize must re-project every cached static face on the next draw.
        self._dirty = True

    def set_render_scale(self, scale: float) -> None:
        """Shrink the projected image without changing the field of view.

        The 3D pass is rendered into a smaller surface and upscaled, so one
        pixel on that surface covers more than one output pixel.  Scaling the
        focal length and the principal point together keeps exactly the same
        framing; only the sampling resolution changes.
        """
        if abs(scale - self.render_scale) < 1e-3:
            return
        self.render_scale = scale
        self._focal = self._base_focal * scale
        self.center_x = self._base_center_x * scale
        self.center_y = self._base_center_y * scale

    @property
    def view(self) -> str:
        """``orbit`` (classic), ``behind`` the hero or ``eyes``."""
        if not self.behind or self.staged or self.mode == "free":
            return "orbit"
        return "eyes" if self.mode == "first" else "behind"

    @property
    def view_w(self) -> int:
        return max(1, int(self.viewport_w * self.render_scale))

    @property
    def view_h(self) -> int:
        return max(1, int(self.viewport_h * self.render_scale))

    # ------------------------------------------------------------------
    # Render-state geometry
    # ------------------------------------------------------------------
    @property
    def height(self) -> float:
        # The tilt angle and the orbit radius together decide the eye height,
        # so the player can flatten the view without breaking the zoom.
        return max(MIN_HEIGHT, self.distance * math.tan(math.radians(self.pitch_deg)))

    @property
    def focal(self) -> float:
        return self._focal

    @property
    def zoom_ratio(self) -> float:
        span = MAX_DISTANCE - MIN_DISTANCE
        view = self.view
        away = self.distance if view == "orbit" else self._reach if view == "behind" else 0.0
        return max(0.0, min(1.0, (away - MIN_DISTANCE) / span))

    @property
    def base_pitch_deg(self) -> float:
        """The player's manual pitch (without the automatic profile offset)."""
        return self.base_pitch

    @property
    def base_distance(self) -> float:
        """The player's manual zoom target (without the profile offset)."""
        return self.target_distance

    @property
    def profile_distance_offset(self) -> float:
        return self._profile_distance_offset

    @property
    def profile_pitch_offset(self) -> float:
        return self._profile_pitch_offset

    def _sync_horizontal(self) -> None:
        s = math.sin(self.yaw)
        c = math.cos(self.yaw)
        self.forward[0] = -s
        self.forward[1] = -c
        self.right[0] = c
        self.right[1] = -s

    # ------------------------------------------------------------------
    # Manual input
    # ------------------------------------------------------------------
    def rotate(self, radians: float) -> None:
        """Turn the camera: positive radians turn right (clockwise from above)."""
        self.desired_yaw = _wrap_angle(self.desired_yaw - radians)

    def set_yaw(self, radians: float, immediate: bool = False) -> None:
        self.desired_yaw = _wrap_angle(float(radians))
        if immediate:
            self.yaw = self.desired_yaw
            self._sync_horizontal()
            self._dirty = True

    def set_pitch(self, degrees: float) -> None:
        """Set the player's manual tilt (20 = low, 70 = top-down)."""
        value = _clamp(float(degrees), PITCH_MIN, PITCH_MAX)
        self.base_pitch = value
        self.desired_pitch = _clamp(value + self._profile_pitch_offset,
                                    PITCH_MIN, PITCH_MAX)
        # Manual input takes effect at once.
        self.pitch_deg = self.desired_pitch
        self._dirty = True

    def adjust_pitch(self, delta: float) -> None:
        self.set_pitch(self.base_pitch + float(delta))

    def tip(self, degrees: float) -> None:
        """Drag up or down: over his head, level with his back, or from the floor."""
        view = self.view
        if view == "behind":
            self.tilt = _clamp(self.tilt + degrees, TILT_MIN, TILT_MAX)
        elif view == "eyes":
            self.gaze = _clamp(self.gaze + degrees, GAZE_MIN, GAZE_MAX)
        else:
            self.adjust_pitch(degrees)
        self._dirty = True

    def track(self, tx: float, ty: float, dt: float) -> None:
        """Stay with the hero; a teleport cuts."""
        goal, here = self.target_goal, self.target
        goal[0], goal[1] = float(tx), float(ty)
        self._follow_hero[0], self._follow_hero[1] = goal
        far = math.hypot(goal[0] - here[0], goal[1] - here[1])
        if far < 0.2:
            self._returning = False
        if self.view == "eyes" or (far > TELEPORT_SNAP_DISTANCE and not self._returning):
            here[0], here[1] = goal
        elif far > TARGET_DEADZONE:
            amount = 1.0 - math.exp(-TARGET_SMOOTH_SPEED * _clamp_dt(dt))
            here[0] += (goal[0] - here[0]) * amount
            here[1] += (goal[1] - here[1]) * amount
        else:
            return
        self._dirty = True

    def sink(self, height: float, dt: float | None = None) -> None:
        """The ground under the hero lies lower: on the steps the lens goes down too."""
        gap = height - self.ground
        if abs(gap) < 1e-4:
            return
        self.ground += gap * (1.0 if dt is None else 1.0 - math.exp(-9.0 * _clamp_dt(dt)))
        self._dirty = True

    def turn_behind(self, facing, speed: float = 0.0, dt: float = 0.0) -> None:
        """Glide (or, without ``speed``, cut) round to the hero's back."""
        goal = math.atan2(-facing[0], -facing[1])
        if speed <= 0.0:
            self.set_yaw(goal, immediate=True)
            return
        gap = _wrap_angle(goal - self.desired_yaw)
        self.desired_yaw = _wrap_angle(self.desired_yaw + gap * (1.0 - math.exp(-speed * _clamp_dt(dt))))

    def _clear_tilt(self, wall: float, reach: float) -> float:
        """Lowest tilt that shows his knees over a wall ``wall`` tiles behind him."""
        tilt = max(0.0, self.tilt)
        while tilt < 89.0:
            angle = math.radians(tilt)
            flat, high = reach * math.cos(angle), CHEST + reach * math.sin(angle)
            if flat <= wall or KNEES + (high - KNEES) * wall / flat >= WALL_HEIGHT:
                return tilt
            tilt += 1.0
        return tilt

    def clear_walls(self, solid, dt: float | None = None) -> None:
        """Rise over the walls behind the hero, or come closer, but never hide him.

        ``solid(tx, ty)`` tells where masonry stands.  Without ``dt`` the new
        place is taken at once.
        """
        tilt, reach = self.tilt, self.target_distance
        lift = 0.0
        if tilt < 0.0:                          # the floor stops it on the way down
            reach = min(reach, (CHEST - 0.10) / max(0.05, math.sin(math.radians(-tilt))))
        dx, dy = math.sin(self.yaw), math.cos(self.yaw)
        x, y = self.target
        away, end = 0.0, min(7.0, reach * math.cos(math.radians(tilt)))
        while away < end:
            away += 0.10
            if not solid(int(x + dx * away), int(y + dy * away)):
                continue
            need = self._clear_tilt(max(0.05, away - 0.10), reach)
            if need <= tilt:
                break
            if need <= LIFT_MAX and tilt >= 4.0:
                lift = need - tilt
            else:
                lift = max(0.0, min(LIFT_MAX, 36.0) - tilt) if tilt >= 4.0 else 0.0
                reach = min(reach, max(NEAREST, (away - 0.16) / math.cos(math.radians(tilt + lift))))
            break
        amount = 1.0 if dt is None else 1.0 - math.exp(-WALL_SMOOTH_SPEED * _clamp_dt(dt))
        if abs(lift - self._lift) > 0.02 or abs(reach - self._reach) > 0.002:
            self._lift += (lift - self._lift) * amount
            self._reach += (reach - self._reach) * amount
            self._dirty = True

    def set_mode(self, mode: str) -> str:
        """Select follow/free mode; the camera owns the only copy of it.

        The switch keeps the current yaw, pitch, zoom and render position, so
        there is no jump in either direction.  Returning to follow lets the
        damped target glide back onto the hero.
        """
        mode = mode if mode in ("free", "first") else "follow"
        if mode == self.mode:
            return self.mode
        self._returning = self.mode == "free"
        self.mode = mode
        # The render position becomes the new goal: no pop on either switch.
        self.target_goal[0] = self.target[0]
        self.target_goal[1] = self.target[1]
        self.offset[0] = 0.0
        self.offset[1] = 0.0
        self.lookahead[0] = 0.0
        self.lookahead[1] = 0.0
        self.lookahead_goal[0] = 0.0
        self.lookahead_goal[1] = 0.0
        self._dirty = True
        return self.mode

    def toggle_mode(self) -> str:
        if self.behind:                 # behind him, through his eyes, free
            return self.set_mode({"follow": "first", "first": "free"}.get(self.mode, "follow"))
        return self.set_mode("free" if self.mode == "follow" else "follow")

    def set_input_blocked(self, blocked: bool) -> None:
        """Pause/resume world pan and orbit (an overlay owns the input)."""
        self.input_blocked = bool(blocked)

    # ------------------------------------------------------------------
    # Pan and offset
    # ------------------------------------------------------------------
    def pan(self, dx: float, dy: float, limit: float = PAN_LIMIT) -> None:
        """Drag/edge pan: offset in follow mode, world pan in free mode."""
        if self.view != "orbit":
            return                      # the hero's own cameras stay on him
        if self.mode == "free":
            self.target[0] += dx
            self.target[1] += dy
            self.target_goal[0] = self.target[0]
            self.target_goal[1] = self.target[1]
            self._dirty = True
        else:
            self.offset[0] = _clamp(self.offset[0] + dx, -limit, limit)
            self.offset[1] = _clamp(self.offset[1] + dy, -limit, limit)
            self._refresh_follow_goal(use_lookahead=False)
        self._dirty = True

    def reset_offset(self) -> None:
        self.offset[0] = 0.0
        self.offset[1] = 0.0
        self._refresh_follow_goal(use_lookahead=False)

    def clamp_offset(self, level, px: float, py: float) -> None:
        """Keep the free-pan offset inside the map around the hero."""
        if level is None:
            return
        low_x = -px + 1.0
        high_x = max(low_x, level.w - px - 1.0)
        low_y = -py + 1.0
        high_y = max(low_y, level.h - py - 1.0)
        new_x = _clamp(self.offset[0], low_x, high_x)
        new_y = _clamp(self.offset[1], low_y, high_y)
        if new_x != self.offset[0] or new_y != self.offset[1]:
            self.offset[0] = new_x
            self.offset[1] = new_y
            self._refresh_follow_goal(use_lookahead=False)

    # Horizontal camera basis, used for camera-relative WASD and edge panning.
    # ``yaw`` orbits the camera around the target, so the view direction always
    # points from the camera towards the target.  The legacy tuple helpers stay
    # for callers that need a pair; the hot path reads ``forward``/``right``.
    def forward_xz(self) -> tuple[float, float]:
        return (self.forward[0], self.forward[1])

    def right_xz(self) -> tuple[float, float]:
        return (self.right[0], self.right[1])

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------
    def zoom(self, steps: float) -> None:
        """Change the manual zoom target; positive steps pull back."""
        self.target_distance = _clamp(self.target_distance + steps,
                                      MIN_DISTANCE, MAX_DISTANCE)

    def zoom_in(self, steps: float = 1.0) -> None:
        self.zoom(-abs(steps))

    def zoom_out(self, steps: float = 1.0) -> None:
        self.zoom(abs(steps))

    def zoom_to(self, distance: float, immediate: bool = False) -> None:
        self.target_distance = _clamp(float(distance), MIN_DISTANCE, MAX_DISTANCE)
        if immediate:
            self.distance = self.target_distance
            self._dirty = True

    def reset_zoom(self) -> None:
        self.target_distance = DEFAULT_DISTANCE

    def snap_profile(self) -> None:
        """Jump the automatic context profile to its goal (floor load)."""
        goal_d, goal_p = PROFILE_OFFSETS[self.context_kind]
        self._profile_distance_offset = goal_d
        self._profile_pitch_offset = goal_p
        self.desired_pitch = _clamp(self.base_pitch + goal_p,
                                    PITCH_MIN, PITCH_MAX)
        self.pitch_deg = self.desired_pitch
        self.distance = _clamp(self.target_distance + goal_d,
                               MIN_DISTANCE, MAX_DISTANCE)
        self._dirty = True

    def reset_profile(self, reset_yaw: bool = True) -> None:
        """Quick reset: manual zoom, tilt (and optionally yaw) to the base."""
        self.target_distance = FOLLOW_DISTANCE if self.behind else DEFAULT_DISTANCE
        self.tilt, self.gaze = DEFAULT_TILT, DEFAULT_GAZE
        self.base_pitch = DEFAULT_PITCH
        self.desired_pitch = _clamp(DEFAULT_PITCH + self._profile_pitch_offset,
                                    PITCH_MIN, PITCH_MAX)
        if reset_yaw:
            self.desired_yaw = DEFAULT_YAW

    def update_zoom(self, dt: float) -> None:
        dt = _clamp_dt(dt)
        goal = _clamp(self.target_distance + self._profile_distance_offset,
                      MIN_DISTANCE, MAX_DISTANCE)
        delta = goal - self.distance
        if abs(delta) < TARGET_SETTLE:
            if self.distance != goal:
                self.distance = goal
                self._dirty = True
            return
        amount = 1.0 - math.exp(-ZOOM_SMOOTH_SPEED * dt)
        self.distance += delta * amount
        if abs(goal - self.distance) < TARGET_SETTLE:
            self.distance = goal
        self._dirty = True

    # ------------------------------------------------------------------
    # Adaptive context profile
    # ------------------------------------------------------------------
    def invalidate_context(self) -> None:
        self._ctx_level = None
        self._ctx_tx = -999999
        self._ctx_ty = -999999

    def update_context(self, level, px: float, py: float,
                       combat: bool = False) -> None:
        """Pick the automatic profile from the hero's surroundings.

        The open/corridor decision only runs when the hero enters a new tile
        or the combat state changes, so the per-frame cost is one comparison.
        """
        tx = int(px)
        ty = int(py)
        combat = bool(combat)
        if (level is self._ctx_level and tx == self._ctx_tx
                and ty == self._ctx_ty and combat == self.context_combat):
            return
        self._ctx_level = level
        self._ctx_tx = tx
        self._ctx_ty = ty
        self.context_combat = combat
        if level is None:
            self.context_kind = 1
            return
        room = None
        for candidate in getattr(level, "rooms", ()):
            if candidate.contains(tx, ty):
                room = candidate
                break
        if room is not None:
            area = room.w * room.h
            arena = getattr(level, "arena_room", None)
            if room is arena or area >= PROFILE_OPEN_ROOM_AREA:
                self.context_kind = 2
                return
            if room.w <= 3 or room.h <= 3:
                self.context_kind = 0
                return
            self.context_kind = 1
            return
        # A corridor or a roomless cave passage: openness decides whether it
        # is a tight tunnel or a wide open pocket.
        tiles = level.tiles
        width = len(tiles[0])
        height = len(tiles)
        open_count = total = 0
        y0 = max(0, ty - CONTEXT_SAMPLE_RADIUS)
        y1 = min(height, ty + CONTEXT_SAMPLE_RADIUS + 1)
        x0 = max(0, tx - CONTEXT_SAMPLE_RADIUS)
        x1 = min(width, tx + CONTEXT_SAMPLE_RADIUS + 1)
        for yy in range(y0, y1):
            row = tiles[yy]
            for xx in range(x0, x1):
                total += 1
                tile = row[xx]
                if tile in (1, 2, 3, 4, 8, 10):   # floor, door, water, stairs, chasm, sludge
                    open_count += 1
        ratio = open_count / total if total else 0.0
        self.context_kind = 2 if ratio >= 0.58 else 0

    # ------------------------------------------------------------------
    # Follow / free target
    # ------------------------------------------------------------------
    def _map_margins(self, level) -> None:
        if level is None:
            return
        self._map_w = float(level.w)
        self._map_h = float(level.h)
        self._margin_x = min(level.w * 0.5, max(1.5, self.distance * 0.36))
        self._margin_y = min(level.h * 0.5, max(1.5, self.distance * 0.28))

    def _refresh_follow_goal(self, use_lookahead: bool = True) -> None:
        if self.mode != "follow":
            return
        gx = self._follow_hero[0] + self.offset[0]
        gy = self._follow_hero[1] + self.offset[1]
        if use_lookahead:
            gx += self.lookahead[0]
            gy += self.lookahead[1]
        if self._map_w > 0.0 and self._map_h > 0.0:
            gx = _clamp(gx, self._margin_x,
                        max(self._margin_x, self._map_w - self._margin_x))
            gy = _clamp(gy, self._margin_y,
                        max(self._margin_y, self._map_h - self._margin_y))
        self.target_goal[0] = gx
        self.target_goal[1] = gy

    def set_lookahead(self, dx: float, dy: float) -> None:
        """Set the look-ahead goal (tiles) towards motion/target/cursor."""
        length = math.hypot(dx, dy)
        if length > LOOKAHEAD_MAX:
            scale = LOOKAHEAD_MAX / length
            dx *= scale
            dy *= scale
        self.lookahead_goal[0] = dx
        self.lookahead_goal[1] = dy

    def follow(self, tx: float, ty: float, level,
               smooth: bool = False, snap_on_jump: bool = True) -> None:
        """Track the hero.

        ``smooth=True`` only updates the logical goal; the render target glides
        towards it in :meth:`update`.  The default (``smooth=False``) keeps the
        old immediate snap for direct callers and tests, without look-ahead.
        A sudden hero jump (teleport) cuts the target to the new goal.
        """
        tx = float(tx)
        ty = float(ty)
        if self.mode == "follow":
            old_x = self._follow_hero[0]
            old_y = self._follow_hero[1]
            jumped = (math.hypot(tx - old_x, ty - old_y)
                      > TELEPORT_SNAP_DISTANCE)
            self._follow_hero[0] = tx
            self._follow_hero[1] = ty
            if not smooth or (jumped and snap_on_jump):
                self.lookahead[0] = 0.0
                self.lookahead[1] = 0.0
                self.lookahead_goal[0] = 0.0
                self.lookahead_goal[1] = 0.0
            self._map_margins(level)
            self._refresh_follow_goal(use_lookahead=smooth)
            if not smooth or (jumped and snap_on_jump):
                self.target[0] = self.target_goal[0]
                self.target[1] = self.target_goal[1]
                self._dirty = True
            return
        # Free mode ignores the hero; the game clamps the focus to the level.
        self._map_margins(level)

    def snap_to(self, tx: float, ty: float) -> None:
        """Immediate focus cut (floor change, teleport, focus reset)."""
        tx = float(tx)
        ty = float(ty)
        self.offset[0] = 0.0
        self.offset[1] = 0.0
        self.lookahead[0] = 0.0
        self.lookahead[1] = 0.0
        self.lookahead_goal[0] = 0.0
        self.lookahead_goal[1] = 0.0
        self._follow_hero[0] = tx
        self._follow_hero[1] = ty
        self.target[0] = tx
        self.target[1] = ty
        self.target_goal[0] = tx
        self.target_goal[1] = ty
        self._dirty = True

    # Explicit alias kept for the camera-update contract.
    def snap_to_target(self, tx: float, ty: float) -> None:
        self.snap_to(tx, ty)

    def clamp_target(self, level) -> None:
        """Keep the camera focus inside the walkable map bounds."""
        if level is None:
            return
        self._map_margins(level)
        max_x = max(self._margin_x, self._map_w - self._margin_x)
        max_y = max(self._margin_y, self._map_h - self._margin_y)
        gx = _clamp(self.target_goal[0], self._margin_x, max_x)
        gy = _clamp(self.target_goal[1], self._margin_y, max_y)
        if gx != self.target_goal[0] or gy != self.target_goal[1]:
            self.target_goal[0] = gx
            self.target_goal[1] = gy
        self._dirty = True

    def clamp_free(self, level) -> None:
        """Keep a free camera's focus inside the level, even after a teleport."""
        if level is None:
            return
        low_x, high_x = 0.5, max(0.5, level.w - 0.5)
        low_y, high_y = 0.5, max(0.5, level.h - 0.5)
        changed = False
        for point in (self.target, self.target_goal):
            px = _clamp(point[0], low_x, high_x)
            py = _clamp(point[1], low_y, high_y)
            if px != point[0] or py != point[1]:
                point[0] = px
                point[1] = py
                changed = True
        if changed:
            self._dirty = True

    # ------------------------------------------------------------------
    # Per-frame damping
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        """Advance every damped render value towards its goal."""
        dt = _clamp_dt(dt)
        self._update_profile(dt)
        self._update_yaw_pitch(dt)
        self.update_zoom(dt)
        self._update_lookahead(dt)
        self._update_target(dt)

    def _update_profile(self, dt: float) -> None:
        goal_d, goal_p = PROFILE_OFFSETS[self.context_kind]
        if abs(goal_d - self._profile_distance_offset) > TARGET_SETTLE \
                or abs(goal_p - self._profile_pitch_offset) > 0.01:
            amount = 1.0 - math.exp(-PROFILE_SMOOTH_SPEED * dt)
            self._profile_distance_offset += (
                goal_d - self._profile_distance_offset) * amount
            self._profile_pitch_offset += (
                goal_p - self._profile_pitch_offset) * amount
            if abs(goal_d - self._profile_distance_offset) < TARGET_SETTLE:
                self._profile_distance_offset = goal_d
            if abs(goal_p - self._profile_pitch_offset) < 0.01:
                self._profile_pitch_offset = goal_p
            self.desired_pitch = _clamp(
                self.base_pitch + self._profile_pitch_offset,
                PITCH_MIN, PITCH_MAX)
            self._dirty = True

    def _update_yaw_pitch(self, dt: float) -> None:
        dyaw = _wrap_angle(self.desired_yaw - self.yaw)
        if abs(dyaw) > 0.0001:
            amount = 1.0 - math.exp(-YAW_SMOOTH_SPEED * dt)
            if abs(dyaw) < 0.0008:
                self.yaw = self.desired_yaw
            else:
                self.yaw = _wrap_angle(self.yaw + dyaw * amount)
            self._sync_horizontal()
            self._dirty = True
        dpitch = self.desired_pitch - self.pitch_deg
        if abs(dpitch) > 0.01:
            amount = 1.0 - math.exp(-PITCH_SMOOTH_SPEED * dt)
            self.pitch_deg = _clamp(self.pitch_deg + dpitch * amount,
                                    PITCH_MIN, PITCH_MAX)
            if abs(self.desired_pitch - self.pitch_deg) < 0.01:
                self.pitch_deg = self.desired_pitch
            self._dirty = True

    def _update_target(self, dt: float) -> None:
        if self.mode != "follow":
            return
        gx = self.target_goal[0]
        gy = self.target_goal[1]
        dx = gx - self.target[0]
        dy = gy - self.target[1]
        # Dead zone: ignore microscopic hero steps (no camera tremor).
        if abs(dx) <= TARGET_DEADZONE and abs(dy) <= TARGET_DEADZONE:
            return
        dist2 = dx * dx + dy * dy
        if dist2 < TARGET_SETTLE * TARGET_SETTLE:
            self.target[0] = gx
            self.target[1] = gy
        else:
            amount = 1.0 - math.exp(-TARGET_SMOOTH_SPEED * dt)
            self.target[0] += dx * amount
            self.target[1] += dy * amount
        self._dirty = True

    def _update_lookahead(self, dt: float) -> None:
        dx = self.lookahead_goal[0] - self.lookahead[0]
        dy = self.lookahead_goal[1] - self.lookahead[1]
        if abs(dx) <= TARGET_SETTLE and abs(dy) <= TARGET_SETTLE:
            if self.lookahead[0] != self.lookahead_goal[0] \
                    or self.lookahead[1] != self.lookahead_goal[1]:
                self.lookahead[0] = self.lookahead_goal[0]
                self.lookahead[1] = self.lookahead_goal[1]
            else:
                return
        else:
            amount = 1.0 - math.exp(-LOOKAHEAD_SMOOTH_SPEED * dt)
            self.lookahead[0] += dx * amount
            self.lookahead[1] += dy * amount
        if self.mode == "follow":
            self._refresh_follow_goal(use_lookahead=True)

    # ------------------------------------------------------------------
    # Render basis / projection
    # ------------------------------------------------------------------
    def _recompute(self) -> None:
        view = self.view
        if view != self._framed:
            self._framed = view
            self._base_center_y = self.viewport_h * _HORIZON[view]
            self.center_y = self._base_center_y * self.render_scale
        if view != "orbit":
            self._recompute_hero(view)
            return
        tx, ty = self.target
        sin_y = math.sin(self.yaw)
        cos_y = math.cos(self.yaw)
        px = tx + sin_y * self.distance
        py = ty + cos_y * self.distance
        pz = self.height
        pos = self._position
        pos[0] = px
        pos[1] = py
        pos[2] = pz
        # Look from the eye towards the ground focus, normalised in place.
        lx = tx - px
        ly = ty - py
        lz = -pz
        inv = 1.0 / (math.sqrt(lx * lx + ly * ly + lz * lz) or 1.0)
        lx *= inv
        ly *= inv
        lz *= inv
        look = self._look
        look[0] = lx
        look[1] = ly
        look[2] = lz
        # right = cross((0, 0, 1), look), normalised in place.
        rx = -ly
        ry = lx
        inv_r = 1.0 / (math.sqrt(rx * rx + ry * ry) or 1.0)
        rx *= inv_r
        ry *= inv_r
        right = self._right
        right[0] = rx
        right[1] = ry
        right[2] = 0.0
        # up = cross(look, right), already unit length.
        up = self._up
        up[0] = ly * 0.0 - lz * ry
        up[1] = lz * rx - lx * 0.0
        up[2] = lx * ry - ly * rx
        self._dirty = False

    def _recompute_hero(self, view: str) -> None:
        """The lens behind the hero's back or between his eyes."""
        fx, fy = self.forward
        angle = math.radians(self.gaze if view == "eyes" else
                             _clamp(self.tilt + self._lift, TILT_MIN, TILT_MAX))
        c, s = math.cos(angle), math.sin(angle)
        x, y = self.target
        if view == "eyes":
            self._position[:] = (x + fx * 0.05, y + fy * 0.05, EYES + self.ground)
        else:
            r = self._reach
            self._position[:] = (x - fx * r * c, y - fy * r * c, max(0.08, CHEST + self.ground + r * s))
        self._look[:] = (fx * c, fy * c, -s)
        self._right[:] = (self.right[0], self.right[1], 0.0)
        self._up[:] = (fx * s, fy * s, c)
        self._dirty = False

    def ray(self, screen_x: float, screen_y: float) -> tuple[tuple, tuple]:
        """Eye and direction through a point of the screen."""
        self._ensure()
        dx = (screen_x / self.render_scale - self.center_x) / self._focal
        dy = (self.center_y - screen_y / self.render_scale) / self._focal
        return tuple(self._position), tuple(
            self._look[i] + self._right[i] * dx + self._up[i] * dy for i in range(3))

    def _ensure(self) -> None:
        if self._dirty:
            self._recompute()

    @property
    def position(self) -> list[float]:
        self._ensure()
        return self._position

    # ------------------------------------------------------------------
    def project(self, point) -> tuple[float, float, float] | None:
        """Project a tile-space point to screen pixels; depth is in tiles."""
        self._ensure()
        px, py, pz = self._position
        dx, dy, dz = point[0] - px, point[1] - py, point[2] - pz
        look = self._look
        depth = dx * look[0] + dy * look[1] + dz * look[2]
        if depth <= NEAR:
            return None
        right = self._right
        up = self._up
        focal = self._focal
        sx = self.center_x + (dx * right[0] + dy * right[1] + dz * right[2]) / depth * focal
        sy = self.center_y - (dx * up[0] + dy * up[1] + dz * up[2]) / depth * focal
        return sx, sy, depth

    def project_face(self, vertices) -> tuple[list[tuple[int, int]], float] | None:
        """Fast multi-vertex projection: the per-frame hot path.

        The camera basis is unpacked into locals and every vertex is projected
        inline (no per-vertex function call, no tuple allocation for the
        relative vector) because the world renderer calls this thousands of
        times per frame.
        """
        self._ensure()
        px, py, pz = self._position
        lx, ly, lz = self._look
        rx, ry, rz = self._right
        ux, uy, uz = self._up
        focal = self._focal
        center_x = self.center_x
        center_y = self.center_y
        points: list[tuple[int, int]] = []
        total = 0.0
        if len(vertices) == 4:
            # Static masonry and most model parts are quads.  Unrolling the
            # four projections removes the per-vertex loop and append calls
            # from the hottest path in the software renderer.
            (ax, ay, az), (bx, by, bz), (cx, cy, cz), (ex, ey, ez) = vertices
            dx = ax - px
            dy = ay - py
            dz = az - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            dx = bx - px
            dy = by - py
            dz = bz - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            dx = cx - px
            dy = cy - py
            dz = cz - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            dx = ex - px
            dy = ey - py
            dz = ez - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            return points, total / 4.0
        if len(vertices) == 3:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = vertices
            dx = ax - px
            dy = ay - py
            dz = az - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            dx = bx - px
            dy = by - py
            dz = bz - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            dx = cx - px
            dy = cy - py
            dz = cz - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            points.append((int(center_x + (dx * rx + dy * ry + dz * rz) / depth * focal),
                           int(center_y - (dx * ux + dy * uy + dz * uz) / depth * focal)))
            total += depth
            return points, total / 3.0
        for point in vertices:
            dx = point[0] - px
            dy = point[1] - py
            dz = point[2] - pz
            depth = dx * lx + dy * ly + dz * lz
            if depth <= NEAR:
                return None
            sx = center_x + (dx * rx + dy * ry + dz * rz) / depth * focal
            sy = center_y - (dx * ux + dy * uy + dz * uz) / depth * focal
            points.append((int(sx), int(sy)))
            total += depth
        return points, total / len(vertices)

    def in_view(self, center, radius: float = 1.0) -> bool:
        """Cheap frustum test before the (much costlier) face projection.

        A circle of ``radius`` around ``center`` is rejected when it lies
        behind the camera or entirely outside the horizontal / vertical field
        of view.  Thousands of static faces are tested every frame, so this
        keeps the off-screen geometry out of the polygon pipeline.  The basis
        is assumed to be current: the renderer refreshes it once per frame.
        """
        px, py, pz = self._position
        dx = center[0] - px
        dy = center[1] - py
        dz = center[2] - pz
        lx, ly, lz = self._look
        depth = dx * lx + dy * ly + dz * lz
        if depth <= NEAR - radius:
            return False
        rx, ry, rz = self._right
        lateral = abs(dx * rx + dy * ry + dz * rz)
        ux, uy, uz = self._up
        vertical = abs(dx * ux + dy * uy + dz * uz)
        tan_v = self._tan_v
        tan_h = self._tan_h
        span = max(depth, NEAR)
        return (lateral <= span * tan_h + radius * 1.7 and
                vertical <= span * tan_v + radius * 1.7)

    def screen_to_world(self, screen_x: float, screen_y: float) -> tuple[float, float]:
        """Inverse projection onto the z=0 floor plane, in world pixels."""
        self._ensure()
        # The caller hands in logical (full-size) mouse coordinates while the
        # camera projects the low-resolution 3D surface, so scale the point in.
        screen_x /= self.render_scale
        screen_y /= self.render_scale
        dx = (screen_x - self.center_x) / self._focal
        dy = (self.center_y - screen_y) / self._focal
        direction = (
            self._look[0] + self._right[0] * dx + self._up[0] * dy,
            self._look[1] + self._right[1] * dx + self._up[1] * dy,
            self._look[2] + self._right[2] * dx + self._up[2] * dy,
        )
        if abs(direction[2]) < 1e-5:
            return 0.0, 0.0
        t = -self._position[2] / direction[2]
        if t < 0:
            return 0.0, 0.0
        return ((self._position[0] + direction[0] * t) * TILE,
                (self._position[1] + direction[1] * t) * TILE)


# Public names kept compatible: the game and tests historically import
# ``Camera3D``; the new collision-free name is ``CameraRig``.
Camera3D = CameraRig
CameraController = CameraRig
