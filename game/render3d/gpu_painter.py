"""Paints the sorted faces of a frame on the graphics card, in one call.

pygame fills polygons one by one on the processor, which is what a crowded
frame spends most of its time on.  The SDL library that pygame itself brings
along can hand all of them to the graphics card at once; the finished picture
is copied back, so everything else keeps drawing on the same surface.

It is an extra, never a need: without a suitable card, after any error, or when
the processor turns out to be quicker, ``paint`` answers False and the renderer
goes on with pygame.  All calls must come from the thread of the window.
"""

from __future__ import annotations

import ctypes
import statistics
import sys
import time
from itertools import chain

import numpy as np
import pygame

_ARGB8888 = 0x16362004
_HIDDEN, _ACCELERATED, _CAN_TARGET, _TARGET = 0x8, 0x2, 0x8, 2
_SOFTWARE = b"software"
_PROBE = (18, 52, 86)               # painted outside the picture, read back now and then
_TRIAL = 12                         # frames each side gets before the quicker one stays


class _Info(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("flags", ctypes.c_uint32), ("count", ctypes.c_uint32),
                ("formats", ctypes.c_uint32 * 16), ("width", ctypes.c_int), ("height", ctypes.c_int)]


class _Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]


def _library():
    """The very SDL that pygame has loaded, also inside a packed program."""
    if sys.platform == "win32":
        library = ctypes.CDLL("SDL2.dll")
    else:
        with open("/proc/self/maps", encoding="utf-8") as maps:
            path = next(line.split()[-1] for line in maps if "libSDL2-2" in line)
        library = ctypes.CDLL(path)
    pointer, number, byte = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint8
    for name, arguments, result in (
            ("SDL_CreateWindow", (ctypes.c_char_p, number, number, number, number, ctypes.c_uint32), pointer),
            ("SDL_CreateRenderer", (pointer, number, ctypes.c_uint32), pointer),
            ("SDL_CreateTexture", (pointer, ctypes.c_uint32, number, number, number), pointer),
            ("SDL_GetRenderDriverInfo", (number, pointer), number),
            ("SDL_GetNumRenderDrivers", (), number),
            ("SDL_SetRenderTarget", (pointer, pointer), number),
            ("SDL_SetRenderDrawColor", (pointer, byte, byte, byte, byte), number),
            ("SDL_RenderClear", (pointer,), number),
            ("SDL_RenderGeometryRaw", (pointer, pointer, pointer, number, pointer, number, pointer, number,
                                       number, pointer, number, number), number),
            ("SDL_RenderReadPixels", (pointer, pointer, ctypes.c_uint32, pointer, number), number),
            ("SDL_DestroyTexture", (pointer,), None), ("SDL_DestroyRenderer", (pointer,), None),
            ("SDL_DestroyWindow", (pointer,), None)):
        function = getattr(library, name)
        function.argtypes, function.restype = arguments, result
    return library


def _quads(outlines) -> tuple[np.ndarray, np.ndarray]:
    """Outlines of any length as rows of four corners, and how many rows each takes."""
    rows, parts = [], []
    for points in outlines:
        count = len(points)
        if count == 4:
            rows.append(points)
            parts.append(1)
        elif count == 3:
            rows.append((points[0], points[1], points[2], points[2]))
            parts.append(1)
        elif count < 3:
            rows.append((points[0], points[-1], points[-1], points[0]))
            parts.append(1)
        else:                       # a fan: 0 1 2 3, 0 3 4 5, ...
            made = 0
            for k in range(1, count - 1, 2):
                rows.append((points[0], points[k], points[k + 1], points[min(k + 2, count - 1)]))
                made += 1
            parts.append(made)
    flat = np.fromiter(chain.from_iterable(chain.from_iterable(rows)), dtype=np.float32, count=len(rows) * 8)
    return flat.reshape(-1, 4, 2), np.array(parts, dtype=np.int64)


class GpuPainter:
    def __init__(self) -> None:
        self.sdl = _library()
        self.window = self.renderer = self.texture = None
        self.size = (0, 0)
        self.name, self.frames = "", 0
        self._index = np.empty(0, dtype=np.int32)
        self._times: dict[bool, list[float]] = {True: [], False: []}
        self.settled: bool | None = None        # True: the card is quicker

    @classmethod
    def create(cls) -> "GpuPainter | None":
        """A working painter, or None (no screen, no card, any trouble)."""
        try:
            if pygame.display.get_driver() in ("dummy", "offscreen"):
                return None
            painter = cls()
        except Exception:
            return None
        try:
            if painter._open():
                return painter
        except Exception:
            pass
        painter.close()
        return None

    def _open(self) -> bool:
        sdl, names = self.sdl, {}
        for index in range(sdl.SDL_GetNumRenderDrivers()):
            info = _Info()
            if sdl.SDL_GetRenderDriverInfo(index, ctypes.byref(info)) == 0 and info.name != _SOFTWARE:
                names[info.name] = index
        self.window = sdl.SDL_CreateWindow(b"", 0, 0, 16, 16, _HIDDEN)
        if not self.window:
            return False
        order = [b"direct3d11", b"direct3d12", b"metal", b"opengl", b"opengles2"]
        for name in sorted(names, key=lambda one: order.index(one) if one in order else 9):
            self.renderer = sdl.SDL_CreateRenderer(self.window, names[name], _ACCELERATED | _CAN_TARGET)
            if self.renderer:
                self.name = name.decode()
                return True
        return False

    def close(self) -> None:
        if self.texture:
            self.sdl.SDL_DestroyTexture(self.texture)
        if self.renderer:
            self.sdl.SDL_DestroyRenderer(self.renderer)
        if self.window:
            self.sdl.SDL_DestroyWindow(self.window)
        self.window = self.renderer = self.texture = None

    # --- which one is quicker? --------------------------------------------------
    @property
    def wanted(self) -> bool:
        """Should this frame go to the card?  Both sides take turns at first."""
        if self.renderer is None:
            return False
        if self.settled is None:
            return len(self._times[True]) <= len(self._times[False])
        return self.settled

    def note(self, on_card: bool, seconds: float) -> None:
        if self.settled is None:
            self._times[on_card].append(seconds)
            if min(len(times) for times in self._times.values()) >= _TRIAL:
                card, processor = (statistics.median(self._times[side]) for side in (True, False))
                self.settled = card < processor * 1.2      # lists cost it extra in the trial
                if not self.settled:
                    self.close()

    # --- painting ---------------------------------------------------------------
    def paint(self, surface: pygame.Surface, area: pygame.Rect, corners: np.ndarray, colors: np.ndarray) -> bool:
        """Paint quads (n, 4, 2) in order over the background of ``area``."""
        try:
            return self._paint(surface, area, corners, colors)
        except Exception:
            self.close()
            return False

    def _paint(self, surface, area, corners, colors) -> bool:
        if self.renderer is None or surface.get_bitsize() != 32 \
                or surface.get_masks()[:3] != (0xFF0000, 0xFF00, 0xFF):
            return False
        sdl, renderer = self.sdl, self.renderer
        if self.size != area.size:
            if self.texture:
                sdl.SDL_DestroyTexture(self.texture)
            self.texture = sdl.SDL_CreateTexture(renderer, _ARGB8888, _TARGET, area.w, area.h + 2)
            self.size = area.size
            if not self.texture:
                raise RuntimeError("no texture")
        failed = sdl.SDL_SetRenderTarget(renderer, self.texture)
        red, green, blue = surface.get_at(area.topleft)[:3]
        failed |= sdl.SDL_SetRenderDrawColor(renderer, red, green, blue, 255)
        failed |= sdl.SDL_RenderClear(renderer)
        if not len(corners):
            return True
        count = len(corners) + 1
        points = np.empty((count, 4, 2), dtype=np.float32)
        # pygame also paints the outline itself: grow every face by half a pixel.
        middle = corners.mean(axis=1, keepdims=True)
        away = corners - middle
        points[:-1] = corners + 0.5 + np.clip(away * 4.0, -0.5, 0.5)
        points[-1] = ((0, area.h), (4, area.h), (4, area.h + 2), (0, area.h + 2))
        paints = np.empty((count, 4, 4), dtype=np.uint8)
        paints[:-1, :, 0] = (colors >> 16 & 255)[:, None]
        paints[:-1, :, 1] = (colors >> 8 & 255)[:, None]
        paints[:-1, :, 2] = (colors & 255)[:, None]
        paints[-1, :, :3] = _PROBE
        paints[:, :, 3] = 255
        if len(self._index) < count * 6:
            first = np.arange(count + 1024, dtype=np.int32)[:, None] * 4
            self._index = (first + np.array((0, 1, 2, 0, 2, 3), dtype=np.int32)).ravel()
        failed |= sdl.SDL_RenderGeometryRaw(renderer, None, points.ctypes.data, 8, paints.ctypes.data, 4,
                                            None, 0, count * 4, self._index.ctypes.data, count * 6, 4)
        # Only the part with something on it comes back; the rest is background.
        low, high = points[:-1].min(axis=(0, 1)), points[:-1].max(axis=(0, 1))
        left, top = max(0, int(low[0])), max(0, int(low[1]))
        right, bottom = min(area.w, int(high[0]) + 1), min(area.h, int(high[1]) + 1)
        if right <= left or bottom <= top:
            return not failed                   # everything lies beyond the edges
        pixels = pygame.surfarray.pixels2d(surface)
        frame = _Rect(left, top, max(1, right - left), max(1, bottom - top))
        failed |= sdl.SDL_RenderReadPixels(renderer, ctypes.byref(frame), _ARGB8888,
                                           pixels.ctypes.data + (area.y + top) * surface.get_pitch()
                                           + (area.x + left) * 4,
                                           surface.get_pitch())
        del pixels
        self.frames += 1
        if self.frames % 30 == 1:               # is it really the card that painted?
            probe = np.zeros(1, dtype=np.uint32)
            spot = _Rect(1, area.h + 1, 1, 1)
            failed |= sdl.SDL_RenderReadPixels(renderer, ctypes.byref(spot), _ARGB8888, probe.ctypes.data, 4)
            failed |= int(probe[0]) & 0xFFFFFF != (_PROBE[0] << 16 | _PROBE[1] << 8 | _PROBE[2])
        if failed:
            raise RuntimeError("the graphics card gave up")
        return True


def _static_rows(np_static) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Corners, face numbers and depths of the static faces; kept for a still camera."""
    kept = np_static.get("quads")
    if kept is None:
        xs, ys = np_static["flat"]
        corners = np.stack((xs, ys), axis=1).astype(np.float32).reshape(-1, 4, 2)
        owner = np.arange(len(corners), dtype=np.int64)
        if np_static["long"]:                   # five corners and more: a fan of its own
            rows = sorted(np_static["long"])
            extra, parts = _quads([np_static["long"][row] for row in rows])
            owner = np.concatenate((owner, np.repeat(np.array(rows, dtype=np.int64), parts)))
            order = np.argsort(owner, kind="stable")
            corners, owner = np.concatenate((corners, extra))[order], owner[order]
        kept = np_static["quads"] = (corners, owner, np_static["rank"][owner])
    return kept


def fan_rows(screen: np.ndarray, corners: np.ndarray, counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Projected faces of a mesh as quads: ``(corners, number of the face)``."""
    owner = np.arange(len(corners))
    if corners.shape[1] < 4:
        corners = np.concatenate((corners, corners[:, -1:]), axis=1)
    pieces, owners = [corners[:, :4]], [owner]
    for k in range(3, corners.shape[1] - 1, 2):
        more = owner[counts > k + 1]
        if not len(more):
            break
        last = min(k + 2, corners.shape[1] - 1)
        pieces.append(corners[more][:, (0, k, k + 1, last)])
        owners.append(more)
    if len(pieces) == 1:
        return screen[pieces[0]].astype(np.float32), owner
    return screen[np.concatenate(pieces)].astype(np.float32), np.concatenate(owners)


def merge(np_static, faces, solids=()) -> tuple[np.ndarray, np.ndarray]:
    """Static faces, single moving ones and whole meshes, the farthest first.

    ``solids`` are ``(depths, quads, colours)`` straight from the projection.
    """
    corners, owner, depths = _static_rows(np_static)
    colors = np.asarray(np_static["colors"], dtype=np.int64)[owner]
    if not faces and not solids:
        return corners, colors
    pieces, paints, ranks = [corners], [colors], [depths]
    if faces:
        moving, parts = _quads([face[1] for face in faces])
        tints = np.fromiter(chain.from_iterable(face[2][:3] for face in faces), dtype=np.int64,
                            count=len(faces) * 3).reshape(-1, 3)
        pieces.append(moving)
        paints.append(np.repeat(tints[:, 0] << 16 | tints[:, 1] << 8 | tints[:, 2], parts))
        ranks.append(np.repeat(np.array([face[0] for face in faces]), parts))
    for depth, quads, paint in solids:
        ranks.append(depth)
        pieces.append(quads)
        paints.append(paint)
    order = np.argsort(-np.concatenate(ranks), kind="stable")       # equal depth: the static one first
    return np.concatenate(pieces)[order], np.concatenate(paints)[order]


__all__ = ["GpuPainter", "fan_rows", "merge"]
