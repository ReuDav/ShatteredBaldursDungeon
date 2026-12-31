"""Floor plans in the manner of Shattered Pixel Dungeon.

Rooms are not scattered and then joined by corridors.  They are laid edge to
edge, sharing their walls, along one big loop or a figure of eight that holds
both staircases; the remaining rooms branch off that loop.  Corridors are
rooms as well ("connections"): small cells whose floor only links their doors.
Every link is one door in a shared wall, and neighbours that merely happen to
touch are often linked too, which gives the short round trips SPD is known for.

The rules (angles along the loop, tunnel counts, branch weights, chance of
extra links) follow the behaviour of SPD's level builders; the code is written
for this project.  :func:`plan` returns a :class:`Plan` in map tiles, and
:func:`carve` writes it into the tile grid.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from game.core import room_shapes
from game.core.world import CHASM, DOOR, FLOOR, WATER, Room

#: Tunnels after a room of the loop / before a branched room (0, 1, 2).
PATH_TUNNELS = (2, 2, 1)
BRANCH_TUNNELS = (1, 1, 0)
#: Share of the rooms on the loop, plus a constant.
PATH_SHARE, PATH_EXTRA = 0.25, 3
#: Failed plans before the rooms shrink by a sixteenth.
SQUEEZE_AFTER = 25
#: Failed branches after which the inside of the loop counts as full.
CROWDED_AFTER = 12
#: Chance that touching rooms are linked; every pair is rolled twice.
EXTRA_LINK_CHANCE = 0.30

#: Connection rooms by region.
CONNECTIONS: dict[str, dict[str, int]] = {
    "sewers": {"tunnel": 20, "bridge": 1, "walkway": 2, "ring_tunnel": 2, "ring_bridge": 1},
    "prison": {"perimeter": 22, "walkway": 3},
    "caves": {"tunnel": 12, "walkway": 5, "ring_tunnel": 5, "ring_bridge": 3},
    "dwarven": {"perimeter": 18, "walkway": 3, "ring_tunnel": 3, "ring_bridge": 1},
    "hell": {"tunnel": 15, "bridge": 4, "walkway": 2, "ring_tunnel": 3, "ring_bridge": 2},
}
#: The first Halls floor only has plain tunnels.
PLAIN_FLOORS = frozenset((21,))
PITS = frozenset(("bridge", "walkway", "ring_bridge"))
#: Shapes that keep their own wall even towards a linked neighbour.
CLOSED_SHAPES = frozenset((
    "sewer_pipe", "special", "aquarium", "platform", "circle_pit", "circle_wall",
    "circle_basin", "skulls", "study", "cell_block", "ring"))


@dataclass(eq=False)
class Cell:
    """One room, walls included: ``x0..x1`` and ``y0..y1`` are wall tiles."""

    kind: str                      # start, exit, room, special, shop, link
    shape: str
    want: tuple[int, int]          # outer size it would like to have
    least: tuple[int, int]         # smallest outer size it accepts
    x0: int = 0
    y0: int = 0
    x1: int = 0
    y1: int = 0
    links: dict["Cell", tuple[int, int] | None] = field(default_factory=dict)

    @property
    def middle(self) -> tuple[float, float]:
        return (self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0

    @property
    def most_links(self) -> int:
        return 1 if self.kind in ("special", "shop") else 16

    @property
    def weight(self) -> int:
        """1 for an ordinary, 2 for a large and 3 for a giant room."""
        big = max(self.want)
        return 1 if self.kind != "room" or big <= 10 else 2 if big <= 14 else 3

    def resize(self, w: int, h: int) -> None:
        self.x1, self.y1 = self.x0 + w - 1, self.y0 + h - 1

    def move_to(self, x: int, y: int) -> None:
        w, h = self.x1 - self.x0, self.y1 - self.y0
        self.x0, self.y0, self.x1, self.y1 = x, y, x + w, y + h

    def room(self) -> Room:
        inner = Room(self.x0 + 1, self.y0 + 1, self.x1 - self.x0 - 1, self.y1 - self.y0 - 1)
        inner.shape = self.shape
        return inner

    def allows(self, x: int, y: int) -> bool:
        """May a door of this room stand on wall tile ``(x, y)``?"""
        if (x in (self.x0, self.x1)) == (y in (self.y0, self.y1)):
            return False                    # a corner, or not on the wall
        if self.shape == "sewer_pipe":      # pipes never hug a corner
            return self.x0 + 1 < x < self.x1 - 1 or self.y0 + 1 < y < self.y1 - 1
        return True


@dataclass
class Plan:
    cells: list[Cell]
    width: int
    height: int

    def of(self, kind: str) -> list[Cell]:
        return [cell for cell in self.cells if cell.kind == kind]


def _roll(rng, weights) -> int:
    pick = rng.random() * sum(weights)
    for index, weight in enumerate(weights):
        pick -= weight
        if pick < 0:
            return index
    return max(i for i, w in enumerate(weights) if w)


class _Deck:
    """Draws without replacement, so short and long tunnels stay balanced."""

    def __init__(self, rng, weights) -> None:
        self.rng, self.weights, self.left = rng, weights, list(weights)

    def draw(self) -> int:
        if sum(self.left) <= 0:
            self.left = list(self.weights)
        index = _roll(self.rng, self.left)
        self.left[index] -= 1
        return index


def _shared(a: Cell, b: Cell) -> tuple[int, int, int, int] | None:
    """The wall two touching rooms have in common (more than one tile)."""
    x0, x1 = max(a.x0, b.x0), min(a.x1, b.x1)
    y0, y1 = max(a.y0, b.y0), min(a.y1, b.y1)
    if (x0 == x1 and y1 - y0 >= 2) or (y0 == y1 and x1 - x0 >= 2):
        return x0, y0, x1, y1
    return None


def _spots(a: Cell, b: Cell) -> list[tuple[int, int]]:
    wall = _shared(a, b)
    if wall is None:
        return []
    x0, y0, x1, y1 = wall
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
            if a.allows(x, y) and b.allows(x, y)]


def _link(a: Cell, b: Cell) -> bool:
    if b in a.links or {a.kind, b.kind} == {"start", "exit"} \
            or len(a.links) >= a.most_links or len(b.links) >= b.most_links \
            or not _spots(a, b):
        return False
    a.links[b] = b.links[a] = None
    return True


def _unlink(cell: Cell) -> None:
    for other in cell.links:
        other.links.pop(cell, None)
    cell.links.clear()


def _bearing(ax: float, ay: float, bx: float, by: float) -> float:
    """Direction from a to b in degrees, 0 = up, clockwise."""
    return math.degrees(math.atan2(bx - ax, ay - by)) % 360.0


def _free_box(x: int, y: int, others, reach: int, rng) -> tuple[int, int, int, int]:
    """The free rectangle around a wall point, cut back by its neighbours."""
    left, top, right, bottom = x - reach, y - reach, x + reach, y + reach
    near = [c for c in others if c.x0 < right and c.x1 > left and c.y0 < bottom and c.y1 > top]
    near.sort(key=lambda c: math.hypot(max(c.x0 - x, 0, x - c.x1), max(c.y0 - y, 0, y - c.y1)))
    for c in near:
        if not (c.x0 < right and c.x1 > left and c.y0 < bottom and c.y1 > top):
            continue
        if c.x0 < x < c.x1 and c.y0 < y < c.y1:
            return x, y, x, y
        cuts = []
        if c.x0 >= x:
            cuts.append(((right - c.x0) * (bottom - top + 1), "right"))
        elif c.x1 <= x:
            cuts.append(((c.x1 - left) * (bottom - top + 1), "left"))
        if c.y0 >= y:
            cuts.append(((bottom - c.y0) * (right - left + 1), "bottom"))
        elif c.y1 <= y:
            cuts.append(((c.y1 - top) * (right - left + 1), "top"))
        if not cuts:
            return x, y, x, y
        rng.shuffle(cuts)
        side = min(cuts, key=lambda cut: cut[0])[1]
        if side == "right":
            right = c.x0
        elif side == "left":
            left = c.x1
        elif side == "bottom":
            bottom = c.y0
        else:
            top = c.y1
    return left, top, right, bottom


def _clamp(value, low, high):
    return max(low, min(high, value))


def _attach(others: list[Cell], old: Cell, new: Cell, angle: float, rng) -> bool:
    """Put ``new`` against a wall of ``old``, in the direction of ``angle``."""
    angle %= 360.0
    cx, cy = old.middle
    dx, dy = math.sin(math.radians(angle)), -math.cos(math.radians(angle))
    upright = abs(dy) * (old.x1 - old.x0) >= abs(dx) * (old.y1 - old.y0)
    if upright:
        wall = old.y0 if dy < 0 else old.y1
        x = _clamp(round(cx + dx / (dy or 1e-9) * (wall - cy)), old.x0 + 1, old.x1 - 1)
        y = wall
    else:
        wall = old.x0 if dx < 0 else old.x1
        y = _clamp(round(cy + dy / (dx or 1e-9) * (wall - cx)), old.y0 + 1, old.y1 - 1)
        x = wall
    left, top, right, bottom = _free_box(x, y, others, max(new.want), rng)
    w = min(new.want[0], right - left + 1)
    h = min(new.want[1], bottom - top + 1)
    if w < new.least[0] or h < new.least[1]:
        return False
    new.resize(w, h)
    if upright:
        ty = wall - (h - 1) if dy < 0 else wall
        centre = cx + dx / (dy or 1e-9) * (ty + (h - 1) / 2.0 - cy)
        tx = round(centre - (w - 1) / 2.0)
        tx = _clamp(tx, old.x0 + 2 - (w - 1), old.x1 - 2)
        tx = _clamp(tx, left, right - (w - 1))
    else:
        tx = wall - (w - 1) if dx < 0 else wall
        centre = cy + dy / (dx or 1e-9) * (tx + (w - 1) / 2.0 - cx)
        ty = round(centre - (h - 1) / 2.0)
        ty = _clamp(ty, old.y0 + 2 - (h - 1), old.y1 - 2)
        ty = _clamp(ty, top, bottom - (h - 1))
    new.move_to(tx, ty)
    # The box is a guess for awkward corners: prove that nothing overlaps.
    if any(c is not new and c.x0 < new.x1 and c.x1 > new.x0
           and c.y0 < new.y1 and c.y1 > new.y0 for c in others):
        return False
    return _link(new, old)


class _Builder:
    def __init__(self, rng, zone_key: str, floor: int, limits: tuple[int, int]) -> None:
        self.rng = rng
        self.limits = max(limits), min(limits)
        table = CONNECTIONS.get(zone_key, CONNECTIONS["sewers"])
        self.table = {"tunnel": 1} if floor in PLAIN_FLOORS else table
        self.path_deck = _Deck(rng, PATH_TUNNELS)
        self.branch_deck = _Deck(rng, BRANCH_TUNNELS)
        self.cells: list[Cell] = []
        self.crowded = False
        self.centres: dict[Cell, tuple[float, float]] = {}

    def put(self, old: Cell, new: Cell, angle: float) -> bool:
        """Attach a room unless the floor would outgrow the map."""
        if not _attach(self.cells, old, new, angle, self.rng):
            return False
        w = max(max(c.x1 for c in self.cells), new.x1) \
            - min(min(c.x0 for c in self.cells), new.x0) + 1
        h = max(max(c.y1 for c in self.cells), new.y1) \
            - min(min(c.y0 for c in self.cells), new.y0) + 1
        if max(w, h) > self.limits[0] or min(w, h) > self.limits[1]:
            _unlink(new)
            return False
        self.cells.append(new)
        return True

    def connection(self) -> Cell:
        shape = room_shapes.pick(self.rng, self.table)
        least = 5 if shape.startswith("ring") else 3
        # Two dice: middling sizes are the most common.
        size = [max(least, 3 + (self.rng.randint(0, 7) + self.rng.randint(0, 7)) // 2)
                for _ in range(2)]
        return Cell("link", shape, (size[0], size[1]), (least, least))

    def _curve(self, share: float, strength: float, offset: float) -> float:
        """Loop angle at ``share`` of the way: a circle flattened to an oval."""
        share += offset
        bend = 4 ** 4 * ((share % 0.5) - 0.25) ** 5 + 0.25 + 0.5 * math.floor(2 * share)
        return 360.0 * (strength * bend + (1.0 - strength) * share - offset)

    def loop(self, rooms: list[Cell], first_angle: float, strength: float,
             offset: float) -> bool:
        ring: list[Cell] = []
        for room in rooms:
            ring.append(room)
            ring += [self.connection() for _ in range(self.path_deck.draw())]
        head = last = ring[0]
        if head not in self.cells:
            head.resize(*head.want)
            self.cells.append(head)
        for index, cell in enumerate(ring[1:], 1):
            angle = first_angle + self._curve(index / len(ring), strength, offset)
            if not self.put(last, cell, angle):
                return False
            last = cell
        for _ in range(12):                 # tunnels until the ring is closed
            if len(ring) > 2 and _link(last, head):
                break
            cell = self.connection()
            if not self.put(last, cell, _bearing(*last.middle, *head.middle)):
                return False
            ring.append(cell)
            last = cell
        else:
            return False
        centre = (sum(c.middle[0] for c in ring) / len(ring),
                  sum(c.middle[1] for c in ring) / len(ring))
        for cell in ring:
            self.centres.setdefault(cell, centre)
        return True

    def _angle(self, cell: Cell) -> float:
        """Branches tend to grow towards the inside of the loop, while it has room."""
        if self.crowded:
            return self.rng.uniform(0.0, 360.0)
        centre = self.centres.get(cell)
        guesses = [self.rng.uniform(0.0, 360.0) for _ in range(5)]
        if centre is None:
            centre = next(iter(self.centres.values()))
        inward = _bearing(*cell.middle, *centre)
        return min(guesses, key=lambda a: abs((a - inward + 180.0) % 360.0 - 180.0))

    def branches(self, rooms: list[Cell]) -> bool:
        rng = self.rng
        hosts = [c for c in self.cells if c.most_links > 1 for _ in range(c.weight ** 2)]
        failures = 0
        for room in rooms:
            while True:
                if failures > 160:
                    return False
                self.crowded = failures > CROWDED_AFTER
                at, chain = rng.choice(hosts), []
                for _ in range(self.branch_deck.draw()):
                    cell = self.connection()
                    if not any(self.put(at, cell, self._angle(at)) for _try in range(3)):
                        chain.append(None)
                        break
                    self.centres.setdefault(cell, self.centres.get(at)
                                            or next(iter(self.centres.values())))
                    chain.append(cell)
                    at = cell
                if None not in chain and any(
                        self.put(at, room, self._angle(at))
                        for _try in range(10)):
                    break
                for cell in chain:
                    if cell is not None:
                        _unlink(cell)
                        self.cells.remove(cell)
                failures += 1
            hosts += [cell for cell in chain if rng.random() < 2.0 / 3.0]
            if room.most_links > 1 and rng.random() < 1.0 / 3.0:
                hosts += [room] * room.weight ** 2
        return True

    def touch(self) -> None:
        """Some of the rooms that touch by chance get a door as well."""
        for i, a in enumerate(self.cells):
            for b in self.cells[i + 1:]:
                if b not in a.links and _shared(a, b) is not None \
                        and self.rng.random() < 1.0 - (1.0 - EXTRA_LINK_CHANCE) ** 2:
                    _link(a, b)


def _build(rng, zone_key: str, floor: int, limits: tuple[int, int], start: Cell, way_out: Cell,
           rooms: list[Cell], specials: list[Cell], shop: Cell | None) -> list[Cell] | None:
    for cell in [start, way_out, *rooms, *specials] + ([shop] if shop else []):
        cell.links.clear()
        cell.move_to(0, 0)
    builder = _Builder(rng, zone_key, floor, limits)
    # Large rooms are likelier to be on the loop, but in any position.
    order = sorted(rooms, key=lambda c: rng.random() ** (1.0 / c.weight), reverse=True)
    quota, path = int(len(order) * PATH_SHARE) + PATH_EXTRA, []
    while quota > 0 and order:
        path.append(order.pop(0))
        quota -= path[-1].weight
    rng.shuffle(path)
    turn = rng.uniform(0.0, 360.0)
    if rng.random() < 0.5 or len(path) < 3:
        ring = [start, *path]
        ring.insert((len(ring) + 1) // 2, way_out)
        done = builder.loop(ring, turn, rng.uniform(0.0, 0.65), rng.uniform(0.0, 0.5))
    else:
        # Figure of eight: the biggest room is where the two loops meet.
        hub = max(path, key=lambda c: c.want[0] * c.want[1])
        path.remove(hub)
        if order:
            path.append(order.pop(0))
        half = len(path) // 2 + (rng.randint(0, 1) if len(path) % 2 else 0)
        first, second = [hub, *path[:half]], [hub, *path[half:]]
        first.insert((len(first) + 1) // 2, start)
        second.insert((len(second) + 1) // 2, way_out)
        strength = rng.uniform(0.3, 0.8)
        done = builder.loop(first, turn, strength, 0.0) \
            and builder.loop(second, turn + 180.0, strength, 0.0)
    if not done:
        return None
    if shop is not None:
        if not any(builder.put(start, shop, rng.uniform(0.0, 360.0)) for _try in range(14)):
            return None
    if not builder.branches(order + specials):
        return None
    builder.touch()
    return builder.cells


def _hang_doors(rng, cells: list[Cell]) -> bool:
    """One tile of the shared wall per link; doors never stand side by side."""
    taken: set[tuple[int, int]] = set()
    for cell in cells:
        for other in list(cell.links):
            if cell.links.get(other) is not None:
                continue
            spots = [(x, y) for x, y in _spots(cell, other)
                     if not any((x + ox, y + oy) in taken
                                for ox in (-1, 0, 1) for oy in (-1, 0, 1))]
            if not spots:
                del cell.links[other], other.links[cell]
                continue
            door = rng.choice(spots)
            taken.add(door)
            cell.links[other] = other.links[cell] = door
    # Dropping a link must not cut anything off.
    seen, stack = {cells[0]}, [cells[0]]
    while stack:
        for other in stack.pop().links:
            if other not in seen:
                seen.add(other)
                stack.append(other)
    return len(seen) == len(cells)


def plan(rng, zone_key: str, floor: int, width: int, height: int,
         ends: list[tuple[str, int, int]], rooms: list[tuple[str, int, int]],
         specials: list[tuple[str, int, int]], shop: tuple[int, int] | None = None,
         tries: int = 1200) -> Plan | None:
    """Lay out one floor inside ``width`` x ``height`` tiles.

    The room lists hold ``(shape, inner width, inner height)``.  A layout that
    does not close or does not fit is thrown away, exactly as SPD does it.
    """
    def cell(kind: str, entry) -> Cell:
        shape, w, h = entry
        small = {"ring": 5, "sewer_pipe": 5, "circle_basin": 9, "circle_wall": 8,
                 "circle_pit": 6, "cell_block": 8, "skulls": 8, "ritual": 7,
                 "library_ring": 7, "segmented_library": 8, "statues": 5}.get(shape, 5)
        least = min(small, w) + 2, min(small, h) + 2
        return Cell(kind, shape, (w + 2, h + 2), least)

    start, way_out = cell("start", ends[0]), cell("exit", ends[1])
    body = [cell("room", entry) for entry in rooms]
    extra = [cell("special", entry) for entry in specials]
    stall = None
    if shop is not None:
        stall = Cell("shop", "shop", (shop[0] + 2, shop[1] + 2), (shop[0] + 2, shop[1] + 2))
    for attempt in range(tries):
        if attempt and attempt % SQUEEZE_AFTER == 0:
            # Crowded floors would throw dice for many seconds: rather let
            # every room give up a little until the plan fits the map.
            for room in [start, way_out, *body, *extra]:
                room.want = (max(room.least[0], room.want[0] * 15 // 16),
                             max(room.least[1], room.want[1] * 15 // 16))
        cells = _build(rng, zone_key, floor, (width - 2, height - 2), start, way_out,
                       body, extra, stall)
        if cells is None:
            continue
        left, top = min(c.x0 for c in cells), min(c.y0 for c in cells)
        w = max(c.x1 for c in cells) - left + 1
        h = max(c.y1 for c in cells) - top + 1
        if (w > width - 2 or h > height - 2) and h <= width - 2 and w <= height - 2:
            for c in cells:                 # it fits when laid on its side
                c.x0, c.y0, c.x1, c.y1 = c.y0, c.x0, c.y1, c.x1
            left, top, w, h = top, left, h, w
        if w > width - 2 or h > height - 2:
            continue
        ox, oy = (width - w) // 2 - left, (height - h) // 2 - top
        for c in cells:
            c.move_to(c.x0 + ox, c.y0 + oy)
        if _hang_doors(rng, cells):
            return Plan(cells, w, h)
    return None


# ----------------------------------------------------------------------
# Carving
# ----------------------------------------------------------------------
def _inward(cell: Cell, door: tuple[int, int]) -> tuple[int, int]:
    x, y = door
    return (x + (x == cell.x0) - (x == cell.x1), y + (y == cell.y0) - (y == cell.y1))


def _line(tiles, a: tuple[int, int], b: tuple[int, int]) -> None:
    (ax, ay), (bx, by) = a, b
    for y in range(min(ay, by), max(ay, by) + 1):
        for x in range(min(ax, bx), max(ax, bx) + 1):
            tiles[y][x] = FLOOR


def _carve_tunnel(tiles, rng, cell: Cell, ring: bool) -> None:
    """Straight in from every door, then across to one common point."""
    doors = list(cell.links.values())
    margin = 2 if ring else 1
    cx = _clamp(round(sum(x for x, _ in doors) / len(doors) + rng.uniform(-0.5, 0.5)),
                cell.x0 + margin, cell.x1 - margin)
    cy = _clamp(round(sum(y for _, y in doors) / len(doors) + rng.uniform(-0.5, 0.5)),
                cell.y0 + margin, cell.y1 - margin)
    reach = 1 if ring else 0
    if ring:
        for y in range(cy - 1, cy + 2):
            for x in range(cx - 1, cx + 2):
                if (x, y) != (cx, cy):
                    tiles[y][x] = FLOOR
    for door in doors:
        x, y = _inward(cell, door)
        gx, gy = _clamp(x, cx - reach, cx + reach), _clamp(y, cy - reach, cy + reach)
        bend = (gx, y) if door[0] in (cell.x0, cell.x1) else (x, gy)
        _line(tiles, (x, y), bend)
        _line(tiles, bend, (gx, gy))


def _carve_perimeter(tiles, cell: Cell) -> None:
    """The shortest way round along the inside of the walls."""
    x0, y0, x1, y1 = cell.x0 + 1, cell.y0 + 1, cell.x1 - 1, cell.y1 - 1
    track = [(x, y0) for x in range(x0, x1 + 1)] + [(x1, y) for y in range(y0 + 1, y1 + 1)]
    if y1 > y0:
        track += [(x, y1) for x in range(x1 - 1, x0 - 1, -1)]
    if x1 > x0:
        track += [(x0, y) for y in range(y1 - 1, y0, -1)]
    stops = sorted({track.index(_inward(cell, door)) for door in cell.links.values()})
    total = len(track)
    if len(stops) == 1:
        tiles[track[stops[0]][1]][track[stops[0]][0]] = FLOOR
        return
    # Leave out the widest gap between two doors, pave the rest.
    gaps = [((stops[(i + 1) % len(stops)] - stop) % total, i) for i, stop in enumerate(stops)]
    skip = max(gaps)[1]
    at = stops[(skip + 1) % len(stops)]
    for step in range(total - max(gaps)[0] + 1):
        x, y = track[(at + step) % total]
        tiles[y][x] = FLOOR


def carve(tiles, rng, layout: Plan, pits: bool = True) -> tuple[list[Room], list[Room]]:
    """Write rooms, connections and door tiles; return ``(rooms, connections)``.

    Shapes inside the ordinary rooms are painted later by ``room_shapes``.
    """
    rooms: list[Room] = []
    for cell in layout.cells:
        if cell.kind != "link":
            room = cell.room()
            rooms.append(room)
            for y in range(cell.y0 + 1, cell.y1):
                for x in range(cell.x0 + 1, cell.x1):
                    tiles[y][x] = FLOOR
    links = layout.of("link")
    hollow = [c for c in links if pits and c.shape in PITS
              and min(c.x1 - c.x0, c.y1 - c.y0) > 2]
    for cell in hollow:
        for y in range(cell.y0 + 1, cell.y1):
            for x in range(cell.x0 + 1, cell.x1):
                tiles[y][x] = CHASM
    for i, a in enumerate(hollow):          # neighbouring pits become one
        for b in hollow[i + 1:]:
            wall = _shared(a, b)
            if wall is None:
                continue
            x0, y0, x1, y1 = wall
            for y in range(y0 + (y1 > y0), y1 + 1 - (y1 > y0)):
                for x in range(x0 + (x1 > x0), x1 + 1 - (x1 > x0)):
                    tiles[y][x] = CHASM
    for cell in links:
        if cell.shape in ("perimeter", "walkway"):
            _carve_perimeter(tiles, cell)
        else:
            _carve_tunnel(tiles, rng, cell, cell.shape.startswith("ring"))
    for cell in layout.cells:
        for other, door in cell.links.items():
            plain = cell.kind == "link" and other.kind == "link"
            tiles[door[1]][door[0]] = FLOOR if plain else DOOR
    return rooms, [cell.room() for cell in links]


def merge(tiles, rng, layout: Plan) -> int:
    """Open the wall between linked ordinary rooms where both sides are clear.

    Call this after the shapes are painted.  An ordinary room opens to one
    neighbour at most, a large one to any number.
    """
    used: set[Cell] = set()
    done = 0
    clear = (FLOOR, WATER)
    for cell in layout.cells:
        if cell.kind != "room" or cell.shape in CLOSED_SHAPES:
            continue
        for other, door in cell.links.items():
            if other.kind != "room" or other.shape in CLOSED_SHAPES \
                    or cell in used or other in used \
                    or ("hallway" in (cell.shape, other.shape) and cell.shape != other.shape) \
                    or tiles[door[1]][door[0]] != DOOR:
                continue
            x0, y0, x1, y1 = _shared(cell, other)
            along = (0, 1) if x0 == x1 else (1, 0)
            side = (along[1], along[0])
            run = [door]
            for sign in (-1, 1):
                x, y = door[0] + along[0] * sign, door[1] + along[1] * sign
                while x0 + along[0] <= x <= x1 - along[0] and y0 + along[1] <= y <= y1 - along[1] \
                        and tiles[y - side[1]][x - side[0]] in clear \
                        and tiles[y + side[1]][x + side[0]] in clear:
                    run.append((x, y))
                    x, y = x + along[0] * sign, y + along[1] * sign
            if len(run) < 3:
                continue
            for x, y in run:
                tiles[y][x] = FLOOR
            done += 1
            for one in (cell, other):
                if one.weight == 1:
                    used.add(one)
    return done


#: Share of the map under water before walls are taken off, and how smooth.
WATER_FILL = {"sewers": (0.30, 5), "prison": (0.30, 4), "caves": (0.30, 6),
              "dwarven": (0.30, 4), "hell": (0.15, 6)}
#: SPD's own shares above drowned most rooms once walls are three-dimensional:
#: this much of the map gets wet instead (lush floors: ``LUSH_WATER``), and no
#: ordinary room has water on more than ``ROOM_WATER`` of its floor.
WATER_SHARE = {"sewers": 0.11, "prison": 0.08, "caves": 0.12, "dwarven": 0.07, "hell": 0.04}
LUSH_WATER, ROOM_WATER = 0.22, 0.22


def patch(rng: "random.Random", width: int, height: int, fill: float,
          smooth: int) -> list[list[bool]]:
    """Organic blotches that cover about ``fill`` of the area.

    Random noise, smoothed a few times; what is missing to the wanted share is
    then grown on (or nibbled off) the rims of the blotches.
    """
    share = fill + (0.5 - fill) * 0.5
    grid = [[rng.random() < share for _ in range(width)] for _ in range(height)]

    def around(x: int, y: int) -> list[bool]:
        return [grid[j][i] for j in range(max(0, y - 1), min(height, y + 2))
                for i in range(max(0, x - 1), min(width, x + 2))]

    for _ in range(smooth):
        grid = [[2 * sum(cells) >= len(cells)
                 for cells in (around(x, y) for x in range(width))] for y in range(height)]
    missing = round(width * height * fill) - sum(map(sum, grid))
    want = missing > 0
    for _ in range(60):
        if missing == 0:
            break
        rim = [(x, y) for y in range(height) for x in range(width)
               if grid[y][x] != want and any(cell == want for cell in around(x, y))]
        if not rim:
            break
        rng.shuffle(rim)
        for x, y in rim[:abs(missing)]:
            grid[y][x] = want
        missing -= min(abs(missing), len(rim)) * (1 if want else -1)
    return grid
