"""Keeps the picture smooth: under load the least visible things go first.

The renderer's cost follows the number of faces, hardly their size, so the
guard drops what nobody can make out anyway: crumbs of a few pixels far from
the hero, far corners of the remembered dark, and at last the fine carving of
distant tiles.  It only acts on what the running game reports; tools and tests
that never report get the full picture.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thrift:
    speck: float            # faces up to this size (width + height, pixels) go
    far_speck: float        # and so many more per tile beyond three
    dark_speck: float       # the same in the remembered dark
    reach: int              # tiles of memory drawn around the hero
    carving: int | None     # tiles beyond this lose their fine carving


LEVELS = (Thrift(2, 0.0, 14, 18, None), Thrift(4, 0.6, 18, 15, None), Thrift(5, 1.1, 24, 13, None),
          Thrift(6, 1.6, 30, 12, 7), Thrift(7, 2.2, 38, 11, 5), Thrift(9, 2.8, 48, 10, 4))
#: Milliseconds of work a frame may take: above BUSY save more, below EASY less.
BUSY, EASY = 14.5, 10.5
_ALERT, _CALM = 5, 150      # frames in a row before a step down or up


class LoadGuard:
    def __init__(self) -> None:
        self.level, self._mean, self._over, self._under = 0, 0.0, 0, 0

    @property
    def thrift(self) -> Thrift:
        return LEVELS[self.level]

    def reset(self) -> None:
        self.__init__()

    def note(self, milliseconds: float) -> None:
        """The work of one finished frame, without the wait for the next one."""
        spent = min(60.0, float(milliseconds))      # a loading hitch is no load
        self._mean = spent if not self._mean else self._mean * 0.85 + spent * 0.15
        self._over = self._over + 1 if self._mean > BUSY else 0
        self._under = self._under + 1 if self._mean < EASY else 0
        if self._over >= _ALERT and self.level < len(LEVELS) - 1:
            self.level, self._over = self.level + 1, -10    # let the change show first
        elif self._under >= _CALM and self.level:
            self.level, self._under = self.level - 1, 0


__all__ = ["LEVELS", "LoadGuard", "Thrift"]
