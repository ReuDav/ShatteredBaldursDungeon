"""Baldur's Gate style tilted perspective camera for the software renderer."""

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


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _norm(v):
    length = math.sqrt(_dot(v, v)) or 1.0
    return (v[0] / length, v[1] / length, v[2] / length)


class Camera3D:
    """A perspective camera looking down at the dungeon floor.

    The target is in tile units.  ``yaw`` orbits the camera around the target,
    ``distance`` is the horizontal orbit radius and the height follows the
    selected tilt, giving a stable Baldur's Gate-like view.
    """

    def __init__(self) -> None:
        self.yaw = math.radians(-16.0)
        self.distance = DEFAULT_DISTANCE
        self.target_distance = DEFAULT_DISTANCE
        self.target = [0.0, 0.0]
        self.offset = [0.0, 0.0]
        # ``follow`` keeps the hero centred; ``free`` leaves the camera where
        # the player dragged it (still collision-clamped to the level).
        self.mode = "follow"
        # Tilt in degrees: 35 is the classic Baldur's Gate angle, 20 is almost
        # eye level and 70 looks straight down.
        self.pitch_deg = 35.0
        self.fov = math.radians(55.0)
        # The frustum half-tangents never change: caching them keeps the
        # per-tile visibility test free of two tan() calls.
        self._tan_v = math.tan(self.fov * 0.5)
        self._tan_h = self._tan_v * VIEW_W / VIEW_H
        self._dirty = True
        self._position = (0.0, 0.0, 0.0)
        self._look = (0.0, -1.0, 0.0)
        self._right = (1.0, 0.0, 0.0)
        self._up = (0.0, 0.0, 1.0)
        self.render_scale = 1.0
        self.viewport_w = VIEW_W
        self.viewport_h = VIEW_H
        self._base_focal = (VIEW_H * 0.5) / math.tan(self.fov * 0.5)
        self._base_center_x = VIEW_W * 0.5
        self._base_center_y = VIEW_H * 0.60
        self._focal = self._base_focal
        self.center_x = self._base_center_x
        self.center_y = self._base_center_y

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
        self._base_center_y = height * 0.60
        self._focal = self._base_focal * self.render_scale
        self.center_x = self._base_center_x * self.render_scale
        self.center_y = self._base_center_y * self.render_scale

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
    def view_w(self) -> int:
        return max(1, int(self.viewport_w * self.render_scale))

    @property
    def view_h(self) -> int:
        return max(1, int(self.viewport_h * self.render_scale))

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
        return max(0.0, min(1.0, (self.distance - MIN_DISTANCE) / span))

    def rotate(self, radians: float) -> None:
        self.yaw += radians
        self._dirty = True

    def set_pitch(self, degrees: float) -> None:
        """Adjust the camera tilt (20 = low, 70 = top-down)."""
        self.pitch_deg = max(20.0, min(70.0, float(degrees)))
        self._dirty = True

    def set_mode(self, mode: str) -> str:
        """Select follow/free mode; the camera owns the only copy of it."""
        mode = "free" if mode == "free" else "follow"
        if mode != self.mode:
            self.mode = mode
            self.offset = [0.0, 0.0]
            self._dirty = True
        return self.mode

    def toggle_mode(self) -> str:
        return self.set_mode("free" if self.mode == "follow" else "follow")

    def pan(self, dx: float, dy: float, limit: float = PAN_LIMIT) -> None:
        """Drag/edge pan: offset in follow mode, world pan in free mode."""
        if self.mode == "free":
            self.target[0] += dx
            self.target[1] += dy
        else:
            self.offset[0] = max(-limit, min(limit, self.offset[0] + dx))
            self.offset[1] = max(-limit, min(limit, self.offset[1] + dy))
        self._dirty = True

    def reset_offset(self) -> None:
        self.offset = [0.0, 0.0]
        self._dirty = True

    def clamp_offset(self, level, px: float, py: float) -> None:
        """Keep the free-pan offset inside the map around the hero."""
        if level is None:
            return
        self.offset[0] = max(-px + 1.0, min(max(-px + 1.0, level.w - px - 1.0),
                                          self.offset[0]))
        self.offset[1] = max(-py + 1.0, min(max(-py + 1.0, level.h - py - 1.0),
                                          self.offset[1]))

    # Horizontal camera basis, used for camera-relative WASD and edge panning.
    # ``yaw`` orbits the camera around the target, so the view direction always
    # points from the camera towards the target.
    def forward_xz(self) -> tuple[float, float]:
        return (-math.sin(self.yaw), -math.cos(self.yaw))

    def right_xz(self) -> tuple[float, float]:
        return (math.cos(self.yaw), -math.sin(self.yaw))

    # ------------------------------------------------------------------
    # Zoom is a target value that is eased every frame, so a mouse-wheel
    # notch glides instead of jumping.  Positive ``steps`` pulls back.
    def zoom(self, steps: float) -> None:
        self.target_distance = max(MIN_DISTANCE,
                                   min(MAX_DISTANCE, self.target_distance + steps))
        self._dirty = True

    def zoom_in(self, steps: float = 1.0) -> None:
        self.zoom(-abs(steps))

    def zoom_out(self, steps: float = 1.0) -> None:
        self.zoom(abs(steps))

    def reset_zoom(self) -> None:
        self.target_distance = DEFAULT_DISTANCE
        self._dirty = True

    def update_zoom(self, dt: float) -> None:
        if abs(self.target_distance - self.distance) < 0.002:
            self.distance = self.target_distance
            return
        amount = 1.0 - math.exp(-9.0 * max(0.0, dt))
        self.distance += (self.target_distance - self.distance) * amount
        self._dirty = True

    # ------------------------------------------------------------------
    def clamp_target(self, level) -> None:
        """Keep the camera focus inside the walkable map bounds."""
        if level is None:
            return
        margin = min(level.w * 0.5, max(1.5, self.distance * 0.36))
        margin_y = min(level.h * 0.5, max(1.5, self.distance * 0.28))
        self.target[0] = max(margin, min(max(margin, level.w - margin), self.target[0]))
        self.target[1] = max(margin_y, min(max(margin_y, level.h - margin_y), self.target[1]))
        self._dirty = True

    def clamp_free(self, level) -> None:
        """Keep a free camera's focus inside the level, even after a teleport."""
        if level is None:
            return
        before = tuple(self.target)
        self.target[0] = max(0.5, min(max(0.5, level.w - 0.5), self.target[0]))
        self.target[1] = max(0.5, min(max(0.5, level.h - 0.5), self.target[1]))
        if tuple(self.target) != before:
            self._dirty = True

    def follow(self, tx: float, ty: float, level) -> None:
        """Lock the camera onto the hero with pixel-precise, zero-lag tracking.

        Every gameplay tick (keyboard step, click-to-walk, slide, knockback or
        turn) moves the target to the hero's exact position, so even a one
        pixel move re-centres the view.  Manual drag/edge panning is expressed
        through ``offset``; the game decays it while the hero walks so the
        follow never fights the player's own camera work.
        """
        tx += self.offset[0]
        ty += self.offset[1]
        if level is not None:
            tx = max(0.5, min(max(0.5, level.w - 0.5), tx))
            ty = max(0.5, min(max(0.5, level.h - 0.5), ty))
        if self.target[0] != tx or self.target[1] != ty:
            self.target[0] = tx
            self.target[1] = ty
            self._dirty = True
        self.clamp_target(level)

    def snap_to(self, tx: float, ty: float) -> None:
        self.offset = [0.0, 0.0]
        self.target = [tx, ty]
        self._dirty = True

    # ------------------------------------------------------------------
    def _recompute(self) -> None:
        tx, ty = self.target
        self._position = (tx + math.sin(self.yaw) * self.distance,
                          ty + math.cos(self.yaw) * self.distance,
                          self.height)
        # The ground plane stays the projection anchor, but the principal
        # point sits lower on screen, so the hero's chest is framed centrally
        # instead of his feet.
        self._look = _norm(_sub((tx, ty, 0.0), self._position))
        self._right = _norm(_cross((0.0, 0.0, 1.0), self._look))
        self._up = _cross(self._look, self._right)
        self._dirty = False

    def _ensure(self) -> None:
        if self._dirty:
            self._recompute()

    @property
    def position(self) -> tuple[float, float, float]:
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
