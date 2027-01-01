"""The program keeps itself up to date from the releases on GitHub.

The start menu starts one background thread.  It asks for the latest release,
downloads the file of this system next to the program, compares it with the
SHA-256 that GitHub publishes and starts it once on trial.  Only then does the
menu swap the two files and start the new one; whatever goes wrong before, the
program that runs stays as it is.

Nothing happens in a source checkout, without a network, or when the player
has switched it off (``auto_update`` in the settings).
"""

from __future__ import annotations

import hashlib
import http.client
import itertools
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
from pathlib import Path

from game import __version__
from game.paths import load_settings, save_settings, user_data_dir

REPOSITORY = "ReuDav/ShatteredBaldursDungeon"
LATEST = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
FILES = f"https://github.com/{REPOSITORY}/releases/download/"
PAGE = f"https://github.com/{REPOSITORY}/releases/latest"
#: Tests point this at a server on their own machine; nothing else is taken.
TEST_URL = "DOTEYE_UPDATE_TEST_URL"
SETTING = "auto_update"
TRIAL = "--trial-start"
MOST_BYTES = 400 * 1024 * 1024
TIMEOUT = 8.0
#: Where systems other than the one of the build keep their certificates.
CERTIFICATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
                "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")


_numbers = itertools.count(1)
_active: "Updater | None" = None


class UpdateError(Exception):
    """Why the new version could not be installed, in the player's words."""


def parse_version(text) -> tuple[int, int, int] | None:
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(text or "").strip())
    return tuple(int(part) for part in found.groups()) if found else None


def enabled() -> bool:
    return load_settings().get(SETTING, True) is not False


def set_enabled(value: bool) -> None:
    save_settings({**load_settings(), SETTING: bool(value)})


def program() -> Path | None:
    """The file to replace, or None when this is not a packed program."""
    return Path(sys.executable).resolve() if getattr(sys, "frozen", False) else None


def _test_server() -> str | None:
    url = os.environ.get(TEST_URL, "")
    return url if re.match(r"http://(127\.0\.0\.1|localhost):\d+/", url) else None


def _context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    if os.name != "nt" and not context.cert_store_stats().get("x509_ca"):
        bundle = next((path for path in CERTIFICATES if os.path.exists(path)), None)
        if bundle:
            context.load_verify_locations(bundle)
    return context


def _open(url: str):
    """A page or a file; never over an unencrypted line."""
    test = _test_server()
    if not (url.startswith("https://") or (test and url.startswith(test.rsplit("/", 1)[0] + "/"))):
        raise UpdateError("nem biztonságos cím")
    request = urllib.request.Request(url, headers={"User-Agent": "game-updater",
                                                   "Accept": "application/vnd.github+json, */*"})
    answer = urllib.request.urlopen(request, timeout=TIMEOUT,
                                    context=_context() if url.startswith("https://") else None)
    if not test and not answer.geturl().startswith("https://"):
        answer.close()
        raise UpdateError("nem biztonságos átirányítás")
    return answer


def pick_asset(release: dict) -> dict:
    """The file of this system: ``{version, url, size, sha256}``."""
    version = str(release.get("tag_name", "")).removeprefix("v")
    ending = "-windows.exe" if sys.platform.startswith("win") else "-linux.tar.gz"
    test = _test_server()
    allowed = test.rsplit("/", 1)[0] + "/" if test else FILES
    for asset in release.get("assets") or ():
        name, url = str(asset.get("name", "")), str(asset.get("browser_download_url", ""))
        if name != f"ShatteredBaldursDungeon-{version}{ending}" or not url.startswith(allowed):
            continue
        digest = re.fullmatch(r"sha256:([0-9a-f]{64})", str(asset.get("digest") or ""))
        size = int(asset.get("size") or 0)
        if digest and 0 < size <= MOST_BYTES:
            return {"version": version, "url": url, "size": size, "sha256": digest.group(1)}
    raise UpdateError("nincs ellenőrizhető fájl")


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _clean_environment() -> dict[str, str]:
    """The new program must unpack itself, not use the files of this one."""
    left = {key: value for key, value in os.environ.items() if not key.startswith(("_MEI", "_PYI"))}
    if "LD_LIBRARY_PATH_ORIG" in left:
        left["LD_LIBRARY_PATH"] = left.pop("LD_LIBRARY_PATH_ORIG")
    elif os.name != "nt":
        left.pop("LD_LIBRARY_PATH", None)
    left["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return left


class Updater:
    """States: idle, checking, downloading, trying, ready, current, offline, failed."""

    def __init__(self, target: Path, current: str = __version__) -> None:
        self.target, self.current = target, current
        self.state, self.detail, self.version = "idle", "", ""
        self.progress = 0.0
        self.thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._part = target.with_name(f"{target.stem}.{os.getpid()}-{next(_numbers)}.letoltes")

    # --- files -------------------------------------------------------------
    @property
    def fresh(self) -> Path:
        """The new program, waiting beside the old one."""
        return self.target.with_name(f"{self.target.stem}.uj{self.target.suffix}")

    @property
    def old(self) -> Path:
        return self.target.with_name(f"{self.target.stem}.regi{self.target.suffix}")

    @staticmethod
    def _notes() -> Path:
        return user_data_dir() / "frissites.json"

    def _read_notes(self) -> dict:
        try:
            notes = json.loads(self._notes().read_text(encoding="utf-8"))
            return notes if isinstance(notes, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write_notes(self, **notes) -> None:
        try:
            self._notes().write_text(json.dumps(notes), encoding="utf-8")
        except OSError:
            pass

    # --- the thread --------------------------------------------------------
    def start(self) -> "Updater":
        self.thread = threading.Thread(target=self.work, name="updater", daemon=True)
        self.thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def work(self) -> None:
        try:
            self._sweep()
            self._work()
        except UpdateError as exc:
            self.state, self.detail = "failed", str(exc)
        except (OSError, ValueError, LookupError, TypeError, AttributeError, tarfile.TarError,
                http.client.HTTPException) as exc:
            # No network, a busy server, a strange answer: play on as before.
            self.state = "offline" if self.state == "checking" else "failed"
            self.detail = "megszakadt a letöltés" if self.state == "failed" else type(exc).__name__

    def _sweep(self) -> None:
        """The version before this one and broken downloads are not needed."""
        for part in self.target.parent.glob(f"{self.target.stem}.*.letoltes"):
            try:
                if time.time() - part.stat().st_mtime > 3600:
                    part.unlink()
            except OSError:
                pass
        for _ in range(20):
            try:
                self.old.unlink(missing_ok=True)
                return
            except OSError:
                if self._stop.wait(0.5):        # it may still be closing
                    return

    def _work(self) -> None:
        self.state = "checking"
        with _open(_test_server() or LATEST) as answer:
            release = json.loads(answer.read(2_000_000))
        newest, mine = parse_version(release.get("tag_name")), parse_version(self.current)
        if newest is None or mine is None or newest <= mine \
                or release.get("draft") or release.get("prerelease"):
            self.fresh.unlink(missing_ok=True)
            self.state = "current"
            return
        asset = pick_asset(release)
        self.version, notes = asset["version"], self._read_notes()
        if notes.get("failed") == asset["sha256"]:
            raise UpdateError("az új verzió itt nem indul el")
        if not (notes.get("ready") == asset["sha256"] and self.fresh.exists()
                and notes.get("program") == _sha256(self.fresh)):
            self._download(asset)
            self._try(asset)
        self.state = "ready"

    def _download(self, asset: dict) -> None:
        self.state, self.progress = "downloading", 0.0
        part = self._part
        try:
            try:
                file = part.open("wb")
            except OSError:
                raise UpdateError("a játék mappája nem írható") from None
            check, done = hashlib.sha256(), 0
            with file, _open(asset["url"]) as answer:
                while block := answer.read(1 << 18):
                    done += len(block)
                    if done > asset["size"]:
                        raise UpdateError("a letöltött fájl nagyobb a vártnál")
                    if self._stop.is_set():
                        raise UpdateError("leállítva")
                    file.write(block)
                    check.update(block)
                    self.progress = done / asset["size"]
            if done != asset["size"] or check.hexdigest() != asset["sha256"]:
                raise UpdateError("a letöltött fájl sérült, nem telepítem")
            if asset["url"].endswith(".tar.gz"):
                self._unpack(part)
            else:
                os.replace(part, self.fresh)
        finally:
            part.unlink(missing_ok=True)

    def _unpack(self, archive: Path) -> None:
        """Only the program itself comes out of the Linux archive."""
        with tarfile.open(archive, "r:gz") as tar:
            member = tar.getmember("ShatteredBaldursDungeon/ShatteredBaldursDungeon")
            if not member.isreg() or member.size > MOST_BYTES:
                raise UpdateError("a csomag hibás")
            with tar.extractfile(member) as source, self.fresh.open("wb") as goal:
                shutil.copyfileobj(source, goal)
        self.fresh.chmod(0o755)

    def _try(self, asset: dict) -> None:
        """Does it start here, and is it what it says it is?"""
        self.state = "trying"
        try:
            code = subprocess.run(
                [str(self.fresh), TRIAL, asset["version"]], timeout=120, env=_clean_environment(),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0).returncode
        except (OSError, subprocess.SubprocessError):
            code = -1
        if code != 0:
            self.fresh.unlink(missing_ok=True)
            self._write_notes(failed=asset["sha256"])
            raise UpdateError("az új verzió itt nem indul el")
        self._write_notes(ready=asset["sha256"], program=_sha256(self.fresh))

    # --- the swap ----------------------------------------------------------
    def install(self) -> bool:
        """Swap the files and start the new program.  True: this one may end."""
        if self.state != "ready":
            return False
        moved = False
        try:
            self.old.unlink(missing_ok=True)
            os.rename(self.target, self.old)    # a running program may be renamed
            moved = True
            os.rename(self.fresh, self.target)
            subprocess.Popen([str(self.target)], env=_clean_environment(), cwd=str(self.target.parent),
                             stdin=subprocess.DEVNULL, close_fds=True)
            return True
        except OSError:
            if moved:                           # back to what has worked so far
                if self.target.exists():
                    os.replace(self.target, self.fresh)
                os.rename(self.old, self.target)
            self.state, self.detail = "failed", "a fájl cseréje nem sikerült"
            return False

    # --- for the menu ------------------------------------------------------
    def line(self) -> str:
        return {
            "checking": "Új verzió keresése…",
            "downloading": f"Új verzió ({self.version}) letöltése: {int(self.progress * 100)}%",
            "trying": f"Új verzió ({self.version}) ellenőrzése…",
            "ready": f"Új verzió ({self.version}) telepítése, a program újraindul…",
            "current": "Ez a legújabb verzió.",
            "offline": "Az új verzió keresése most nem sikerült.",
            "failed": f"A frissítés elmaradt: {self.detail}.",
        }.get(self.state, "")


def trial(version: str) -> int:
    """``--trial-start VERSION``: a new download proves that it can run."""
    if parse_version(version) != parse_version(__version__):
        return 3
    import numpy  # noqa: F401
    import pygame  # noqa: F401
    from game.game import Game  # noqa: F401
    return 0


def begin() -> Updater | None:
    """Start to look for a new version, if this program may replace itself."""
    global _active
    target = program()
    if target is None or not enabled():
        return None
    if _active is None or _active._stop.is_set() or not (
            _active.state == "ready" or (_active.thread and _active.thread.is_alive())):
        _active = Updater(target).start()
    return _active                              # back from a game: the same search


__all__ = ["LATEST", "PAGE", "TRIAL", "UpdateError", "Updater", "begin", "enabled", "parse_version",
           "pick_asset", "program", "set_enabled", "trial"]
