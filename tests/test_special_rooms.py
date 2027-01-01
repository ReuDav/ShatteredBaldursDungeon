"""Special and hidden rooms: every type appears and decorates its room.

Every run walks its own shuffled queue of ``SPECIAL_ROOM_TYPES``, so one full run
sees all of them.  The checks below prove that each recorded room really
carries the decoration its type promises, and that the layout is seed-driven.
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import (  # noqa: E402
    DungeonGenerator, SPECIAL_ROOM_TYPES,
)
from game.core.world import CHASM, WATER  # noqa: E402
from game.data.items import FOOD_KEYS, is_potion  # noqa: E402


class TestSpecialRooms(unittest.TestCase):
    seed = 4242

    @classmethod
    def setUpClass(cls):
        generator = DungeonGenerator(cls.seed)
        cls.levels = [generator.generate(floor) for floor in range(1, 27)]

    # --- helpers -----------------------------------------------------
    @staticmethod
    def _ring_tiles(room):
        ring = set()
        for tx in range(room.x - 1, room.x + room.w + 1):
            ring.add((tx, room.y - 1))
            ring.add((tx, room.y + room.h))
        for ty in range(room.y, room.y + room.h):
            ring.add((room.x - 1, ty))
            ring.add((room.x + room.w, ty))
        return ring

    @staticmethod
    def _inside(room, obj) -> bool:
        return room.contains(int(obj.x // TILE), int(obj.y // TILE))

    def _shelves(self, level, room):
        ring = self._ring_tiles(room)
        return [s for s in level.bookshelves if (s.tx, s.ty) in ring]

    def _items(self, level, room):
        return [item for item in level.items if self._inside(room, item)]

    def _traps(self, level, room):
        return [trap for trap in level.traps if self._inside(room, trap)]

    def _chests(self, level, room):
        return [chest for chest in level.chests if self._inside(room, chest)]

    def _piles(self, level, room):
        return [pile for pile in level.bone_piles if self._inside(room, pile)]

    def _honeypot(self, level, room) -> bool:
        """Carpeted vault in the dwarven city, rich guarded room elsewhere."""
        if level.zone.key == "dwarven":
            return any((tx, ty) in level.carpets
                       for tx, ty in self._floor_tiles(level, room))
        return len(self._chests(level, room)) >= 2

    def _floor_tiles(self, level, room):
        return [(tx, ty)
                for ty in range(room.y, room.y + room.h)
                for tx in range(room.x, room.x + room.w)
                if room.contains(tx, ty)]

    # --- coverage ----------------------------------------------------
    def test_every_type_appears_over_a_run(self):
        seen = set()
        for level in self.levels:
            seen.update(level.special_rooms)
            self.assertLessEqual(len(level.special_rooms), 7, level.floor)
        self.assertEqual(seen, set(SPECIAL_ROOM_TYPES))
        self.assertEqual(len(seen), len(SPECIAL_ROOM_TYPES))

    def test_each_type_decorates_its_room(self):
        def water(level, room):
            return any(level.tile(tx, ty) == WATER
                       for tx, ty in self._floor_tiles(level, room))

        checks = {
            "library": lambda level, room: bool(self._shelves(level, room)),
            "storage": lambda level, room: any(
                room.contains(tx, ty) for tx, ty, *_ in level.barricades),
            "crypt": lambda level, room: bool(self._piles(level, room)),
            "pool": lambda level, room: water(level, room)
            and bool(self._chests(level, room)),
            "trap_run": lambda level, room: len(self._traps(level, room)) >= 5
            and bool(self._chests(level, room)),
            "statue": lambda level, room: any(
                e.name == "Élő szobor" and e.loot for e in level.entities),
            "sentry": lambda level, room: any(e.name == "Őrszem" for e in level.entities)
            and bool(self._chests(level, room)),
            "weak_floor": lambda level, room: bool(self._chests(level, room)) and any(
                level.tile(tx, ty) == CHASM for tx, ty in self._floor_tiles(level, room)),
            "island": lambda level, room: any(
                level.tile(tx, ty) == CHASM for tx, ty in self._floor_tiles(level, room)),
            "chest_room": lambda level, room: len(self._chests(level, room)) >= 2,
            "garden": lambda level, room: water(level, room) or any(
                room.contains(veg.tx, veg.ty) for veg in level.vegetation),
            "wells": lambda level, room: level.well is not None
            and room.contains(int(level.well[0] // TILE), int(level.well[1] // TILE)),
            "altar": lambda level, room: any(room.contains(tx, ty)
                                             for tx, ty in level.altars),
            "laboratory": lambda level, room: bool(self._shelves(level, room))
            and any(is_potion(item.key) for item in self._items(level, room)),
            "larder": lambda level, room: any(item.key in FOOD_KEYS
                                              for item in self._items(level, room)),
            "summoning": lambda level, room: any(trap.key == "summoning"
                                                 for trap in self._traps(level, room)),
            "hoard": lambda level, room: len(self._chests(level, room)) >= 2,
            "honeypot": self._honeypot,
        }
        self.assertEqual(set(checks), set(SPECIAL_ROOM_TYPES))
        for level in self.levels:
            for key, room in level.special_rooms.items():
                with self.subTest(floor=level.floor, room=key):
                    self.assertIn(room, level.rooms)
                    self.assertTrue(checks[key](level, room), key)

    # --- safety ------------------------------------------------------
    def test_special_rooms_have_no_random_monsters(self):
        """Only the room's own creatures may live there."""
        for seed in (4242, 77, 991, 5):
            generator = DungeonGenerator(seed)
            for floor in range(1, 27):
                level = (self.levels[floor - 1] if seed == self.seed
                         else generator.generate(floor))
                for key, room in level.special_rooms.items():
                    for entity in level.entities:
                        if getattr(entity, "team", "") != "enemy":
                            continue
                        tx, ty = int(entity.x // TILE), int(entity.y // TILE)
                        if not room.contains(tx, ty):
                            continue
                        with self.subTest(seed=seed, floor=floor, room=key,
                                          monster=getattr(entity, "template_key", "")):
                            self.assertIn((key, getattr(entity, "template_key", "")),
                                          (("pool", "piranha"), ("sentry", "dm100"),
                                           ("statue", "gnoll_brute")))

    def test_special_rooms_never_take_a_protected_room(self):
        for level in self.levels:
            # ``library_room`` is deliberately not protected: a library room
            # type records its own room there.
            protected = {id(level.start_room), id(level.stairs_room),
                         id(level.shop_room), id(level.diamond_room)}
            for key, room in level.special_rooms.items():
                with self.subTest(floor=level.floor, room=key):
                    self.assertNotIn(id(room), protected)
                    self.assertTrue(room.w >= 5 and room.h >= 5)

    def test_one_room_per_type_on_a_floor(self):
        for level in self.levels:
            rooms = [id(room) for room in level.special_rooms.values()]
            self.assertEqual(len(rooms), len(set(rooms)), level.floor)

    def test_the_way_on_stays_open(self):
        for level in self.levels:
            level.open_exit_wall()          # floor 26: sealed until the boss dies
            self.assertTrue(DungeonGenerator(1)._connected(
                level, level.start, level.stairs), level.floor)

    # --- seed-driven layouts ----------------------------------------
    def test_same_seed_rebuilds_the_same_rooms(self):
        first = DungeonGenerator(99).generate(7)
        second = DungeonGenerator(99).generate(7)
        as_layout = lambda level: {  # noqa: E731
            key: (room.x, room.y, room.w, room.h)
            for key, room in level.special_rooms.items()}
        self.assertEqual(as_layout(first), as_layout(second))

    def test_different_seeds_shift_the_layout(self):
        layouts = set()
        for seed in (99, 100, 101, 102):
            level = DungeonGenerator(seed).generate(7)
            layouts.add(tuple(sorted(
                (key, room.x, room.y, room.w, room.h)
                for key, room in level.special_rooms.items())))
        self.assertGreater(len(layouts), 1)


if __name__ == "__main__":
    unittest.main()
