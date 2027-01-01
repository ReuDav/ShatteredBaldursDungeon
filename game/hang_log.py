"""Writes down where the game stood when it froze or was torn down.

An exception reaches ``hiba.txt`` by itself.  A frozen main loop or a crash
inside a library leaves nothing, so Python's own ``faulthandler`` keeps watch:
without a sign of life for ``PATIENCE`` seconds it writes every thread's stack
to ``fagyas.txt`` in the user data folder.
"""

from __future__ import annotations

import faulthandler
import time

from game.paths import user_data_dir

PATIENCE = 20.0
NAME = "fagyas.txt"

_file = None
_next = 0.0


def start(folder=None) -> None:
    """Begin to watch; an older note is kept until there is a new one."""
    global _file, _next
    stop()
    try:
        _file = open((folder or user_data_dir()) / NAME, "a", encoding="utf-8")
        if _file.tell() > 200_000:
            _file.truncate(0)
        faulthandler.enable(_file)
    except (OSError, ValueError, RuntimeError):
        _file = None
    _next = 0.0


def beat() -> None:
    """The main loop is alive.  Re-arms the watch once a second."""
    global _next
    now = time.monotonic()
    if _file is None or now < _next:
        return
    _next = now + 1.0
    faulthandler.dump_traceback_later(PATIENCE, file=_file)


def stop() -> None:
    global _file
    if _file is None:
        return
    faulthandler.cancel_dump_traceback_later()
    faulthandler.disable()
    _file.close()
    _file = None


__all__ = ["NAME", "PATIENCE", "beat", "start", "stop"]
