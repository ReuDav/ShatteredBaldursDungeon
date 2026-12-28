"""Tile based A* pathfinding for click-to-move.

Paths are returned as world-pixel waypoints (tile centres).  The final waypoint
is the exact click if the clicked spot is walkable, so the character stops where
the green cross is.  Water is walkable but slower (handled by Entity.move).
"""

from __future__ import annotations

import heapq
import math

from game.config import TILE
from game.core.world import CHASM, WALKABLE


def _walkable(level, tx: int, ty: int, radius: int, allow_chasm: bool = False,
              allowed=None) -> bool:
    tile = level.tile(tx, ty)
    if tile == CHASM:
        # A jump crosses the gap, but a normal route never walks into one: only
        # the fallback pass enables this so a chasm across the only corridor
        # cannot make the stairs unreachable.
        return bool(allow_chasm) and (allowed is None or CHASM in allowed)
    if tile not in WALKABLE:
        return False
    if allowed is not None and tile not in allowed:
        return False
    cx = (tx + 0.5) * TILE
    cy = (ty + 0.5) * TILE
    return level.can_stand(cx, cy, radius, allowed=allowed)


def _nearest_open(level, tx: int, ty: int, radius: int, max_ring: int = 4,
                  allow_chasm: bool = False, allowed=None):
    if _walkable(level, tx, ty, radius, allow_chasm, allowed):
        return tx, ty
    for ring in range(1, max_ring + 1):
        best = None
        best_dist = 999.0
        for oy in range(-ring, ring + 1):
            for ox in range(-ring, ring + 1):
                if max(abs(ox), abs(oy)) != ring:
                    continue
                nx, ny = tx + ox, ty + oy
                if _walkable(level, nx, ny, radius, allow_chasm, allowed):
                    dist = math.hypot(ox, oy)
                    if dist < best_dist:
                        best, best_dist = (nx, ny), dist
        if best:
            return best
    return None


def find_path(level, start_px: float, start_py: float,
              end_px: float, end_py: float, radius: int = 11,
              allow_chasm: bool = False,
              allow_chasm_fallback: bool = True,
              allowed=None, avoid=frozenset()) -> list[tuple[float, float]]:
    """Return waypoints from start to end, or an empty list if unreachable.

    The first pass treats chasms as blocked (a walker goes around a hole); when
    that fails, a second pass allows jumping the gap so a level whose only
    route is bridged by a jump stays traversable.  A levitating hero passes
    ``allow_chasm=True`` and takes the direct route across the void.  Monsters
    pass ``allow_chasm_fallback=False`` so they never pick a route through a
    chasm just because no dry detour exists.  ``allowed`` limits the route to
    an explicit tile set (piranhas: WATER only).  ``avoid`` lists tiles to go
    around (known traps) as long as there is another way.
    """
    if avoid:
        path = _find_path(level, start_px, start_py, end_px, end_py, radius,
                          allow_chasm, allowed, avoid)
        if path:
            return path
    if allow_chasm:
        return _find_path(level, start_px, start_py, end_px, end_py, radius,
                          True, allowed)
    path = _find_path(level, start_px, start_py, end_px, end_py, radius,
                      False, allowed)
    if not path and allow_chasm_fallback and allowed is None:
        path = _find_path(level, start_px, start_py, end_px, end_py, radius,
                          True, allowed)
    return path


def _find_path(level, start_px: float, start_py: float,
               end_px: float, end_py: float, radius: int,
               allow_chasm: bool, allowed=None, avoid=frozenset()) -> list[tuple[float, float]]:
    sx, sy = int(start_px // TILE), int(start_py // TILE)
    gx, gy = int(end_px // TILE), int(end_py // TILE)
    goal = _nearest_open(level, gx, gy, radius, allow_chasm, allowed)
    if goal is None:
        return []
    gx, gy = goal
    if (sx, sy) == (gx, gy):
        if level.can_stand(end_px, end_py, radius, allowed=allowed):
            return [(end_px, end_py)]
        return [((gx + 0.5) * TILE, (gy + 0.5) * TILE)]

    start = (sx, sy)
    goal_node = (gx, gy)
    open_heap = [(0.0, start)]
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    cost: dict[tuple[int, int], float] = {start: 0.0}
    closed: set[tuple[int, int]] = set()

    def heuristic(node):
        dx = abs(node[0] - gx)
        dy = abs(node[1] - gy)
        return (dx + dy) + (math.sqrt(2) - 2) * min(dx, dy)

    found = False
    while open_heap:
        _score, node = heapq.heappop(open_heap)
        if node in closed:
            continue
        closed.add(node)
        if node == goal_node:
            found = True
            break
        if len(closed) > 6000:
            break
        nx, ny = node
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if ox == 0 and oy == 0:
                    continue
                tx, ty = nx + ox, ny + oy
                if avoid and (tx, ty) != goal_node and (
                        (tx, ty) in avoid or (ox and oy and (
                            (nx + ox, ny) in avoid or (nx, ny + oy) in avoid))):
                    continue
                if not _walkable(level, tx, ty, radius, allow_chasm, allowed):
                    continue
                if ox and oy:
                    # do not cut the corner between two walls
                    if not _walkable(level, nx + ox, ny, radius, allow_chasm, allowed) or \
                            not _walkable(level, nx, ny + oy, radius, allow_chasm, allowed):
                        continue
                step = math.sqrt(2) if ox and oy else 1.0
                new_cost = cost[node] + step
                if new_cost < cost.get((tx, ty), 1e9):
                    cost[(tx, ty)] = new_cost
                    came_from[(tx, ty)] = node
                    heapq.heappush(open_heap, (new_cost + heuristic((tx, ty)), (tx, ty)))

    if not found:
        return []
    tiles = [goal_node]
    node = goal_node
    while node != start:
        node = came_from[node]
        tiles.append(node)
    tiles.reverse()
    waypoints = [((tx + 0.5) * TILE, (ty + 0.5) * TILE) for tx, ty in tiles[1:]]
    if waypoints and level.can_stand(end_px, end_py, radius, allowed=allowed):
        waypoints[-1] = (end_px, end_py)
    return waypoints


__all__ = ["find_path"]
