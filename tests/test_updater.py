"""The program replaces itself by the newest release, and only by a sound one."""

import hashlib
import http.server
import io
import json
import os
import subprocess
import tarfile
import threading

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from game import __version__, updater
from game.ui import launcher

NEW = b"new program " * 40000


class Server:
    def __init__(self):
        self.files, self.asked, self.release = {}, [], {}
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.asked.append(self.path)
                body = json.dumps(outer.release).encode() if self.path == "/latest" \
                    else outer.files.get(self.path)
                self.send_response(200 if body is not None else 404)
                self.end_headers()
                self.wfile.write(body or b"")

            def log_message(self, *args):
                pass

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.http.server_port}/"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def offer(self, version="99.0.0", data=NEW, windows=True, **wrong):
        name = f"ShatteredBaldursDungeon-{version}{'-windows.exe' if windows else '-linux.tar.gz'}"
        self.files["/" + name] = data
        asset = {"name": name, "size": len(data), "browser_download_url": self.base + name,
                 "digest": "sha256:" + hashlib.sha256(data).hexdigest(), **wrong}
        self.release = {"tag_name": f"v{version}", "assets": [asset]}


@pytest.fixture
def server(monkeypatch, tmp_path):
    monkeypatch.setenv("DOTEYE_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setattr(updater, "user_data_dir", lambda: tmp_path)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    found = Server()
    monkeypatch.setenv(updater.TEST_URL, found.base + "latest")
    yield found
    found.http.shutdown()


@pytest.fixture
def program(tmp_path):
    folder = tmp_path / "jatek"
    folder.mkdir()
    path = folder / "Az en jatekom.exe"
    path.write_bytes(b"old program")
    return path


@pytest.fixture
def runs(monkeypatch):
    """Every program that would have been started; the trial succeeds."""
    started = []

    class Done:
        returncode = 0

    monkeypatch.setattr(updater.subprocess, "run", lambda command, **_k: started.append(command) or Done)
    monkeypatch.setattr(updater.subprocess, "Popen", lambda command, **_k: started.append(command))
    Done.started = started
    return Done


def search(program, current="1.0.0"):
    found = updater.Updater(program, current)
    found.work()
    return found


def leftovers(program):
    return sorted(path.name for path in program.parent.iterdir())


def test_versions_are_numbers_not_words():
    assert updater.parse_version("v1.10.2") > updater.parse_version("1.9.9")
    for bad in ("", None, "1.2", "v1.2.3-beta", "1.2.3.4", "latest"):
        assert updater.parse_version(bad) is None


def test_the_whole_way(server, program, runs):
    server.offer()
    found = search(program)
    assert (found.state, found.progress) == ("ready", 1.0)
    assert runs.started == [[str(found.fresh), updater.TRIAL, "99.0.0"]]
    assert program.read_bytes() == b"old program"       # nothing swapped yet
    assert found.install()
    assert program.read_bytes() == NEW
    assert runs.started[-1] == [str(program)]
    assert leftovers(program) == ["Az en jatekom.exe", "Az en jatekom.regi.exe"]
    server.offer(version="99.0.0")
    assert search(program, "99.0.0").state == "current"
    assert leftovers(program) == ["Az en jatekom.exe"]  # the old one went


def test_a_finished_download_is_used_next_time(server, program, runs):
    server.offer()
    search(program)
    again = search(program)
    assert again.state == "ready"
    assert len(runs.started) == 1 and server.asked.count("/ShatteredBaldursDungeon-99.0.0-windows.exe") == 1
    again.fresh.write_bytes(b"somebody else wrote here")
    assert search(program).state == "ready"
    assert again.fresh.read_bytes() == NEW


@pytest.mark.parametrize("version", ["1.0.0", "0.9.9", "1.0", "x"])
def test_nothing_newer(server, program, runs, version):
    server.offer(version=version)
    assert search(program).state == "current"
    assert leftovers(program) == [program.name] and not runs.started


@pytest.mark.parametrize("wrong", [
    {"digest": "sha256:" + "0" * 64}, {"digest": None}, {"digest": "md5:12"}, {"size": 12}, {"size": 10 ** 7},
    {"size": 10 ** 12}, {"name": "ShatteredBaldursDungeon-98.0.0-windows.exe"},
    {"browser_download_url": "https://example.com/ShatteredBaldursDungeon-99.0.0-windows.exe"},
    {"browser_download_url": "file:///C:/Windows/notepad.exe"}])
def test_an_unsound_file_is_never_installed(server, program, runs, wrong):
    server.offer(**wrong)
    found = search(program)
    assert found.state == "failed" and not found.install()
    assert leftovers(program) == [program.name] and not runs.started
    assert program.read_bytes() == b"old program"


def test_a_version_that_does_not_start_is_left_alone(server, program, runs):
    server.offer()
    runs.returncode = 1
    assert search(program).state == "failed"
    assert leftovers(program) == [program.name]
    count = len(server.asked)
    assert search(program).state == "failed"            # and not fetched again and again
    assert len(server.asked) == count + 1
    runs.returncode = 0
    server.offer(version="99.0.1", data=NEW + b"repaired")
    assert search(program).state == "ready"


def test_without_a_network(monkeypatch, server, program, runs):
    monkeypatch.setenv(updater.TEST_URL, "http://127.0.0.1:9/latest")
    assert search(program).state == "offline"
    monkeypatch.setenv(updater.TEST_URL, server.base + "latest")
    server.release = ["strange"]
    assert search(program).state == "offline"
    server.release = {"tag_name": "v99.0.0", "draft": True}
    assert search(program).state == "current"


def test_a_failed_swap_goes_back(monkeypatch, server, program, runs):
    server.offer()
    found = search(program)
    monkeypatch.setattr(updater.subprocess, "Popen", lambda *_a, **_k: (_ for _ in ()).throw(OSError("no")))
    assert not found.install()
    assert found.state == "failed" and program.read_bytes() == b"old program"


def test_linux_takes_only_the_program(monkeypatch, server, program, runs):
    monkeypatch.setattr(updater.sys, "platform", "linux")
    pack = io.BytesIO()
    with tarfile.open(fileobj=pack, mode="w:gz") as tar:
        for name, data in (("../../evil", b"x"), ("ShatteredBaldursDungeon/ShatteredBaldursDungeon", NEW)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    server.offer(data=pack.getvalue(), windows=False)
    found = search(program)
    assert found.state == "ready" and found.fresh.read_bytes() == NEW
    assert not (program.parent.parent.parent / "evil").exists()


def test_only_github_and_only_encrypted(monkeypatch):
    for url in ("http://evil.example/", "http://127.0.0.1.evil.example:80/", "http://localhost/", "ftp://localhost:1/"):
        monkeypatch.setenv(updater.TEST_URL, url)
        assert updater._test_server() is None
        with pytest.raises(updater.UpdateError):
            updater._open(url)
    assert updater.LATEST.startswith("https://api.github.com/repos/ReuDav/")


def test_a_source_checkout_is_never_replaced(monkeypatch):
    assert updater.program() is None and updater.begin() is None
    assert not launcher.Launcher().can_update


def test_the_switch_and_the_menu(monkeypatch, server, program, runs):
    begun = []
    monkeypatch.setattr(updater, "program", lambda: program)
    monkeypatch.setattr(updater.Updater, "start", lambda self: begun.append(self) or self)
    monkeypatch.setattr(updater, "_active", None)
    pygame.init()
    pygame.display.set_mode(launcher.SIZE)
    menu = launcher.Launcher()
    assert menu.auto_update
    assert launcher.SWITCH.collidelist(list(menu.buttons.values())) == -1
    spot = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=launcher.SWITCH.center, button=1)
    assert menu.handle(spot) is None
    assert not menu.auto_update and not updater.enabled() and updater.begin() is None
    assert menu.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f)) is None
    assert updater.enabled() and begun == [menu.updater]
    for state in ("checking", "downloading", "trying", "ready", "current", "offline", "failed"):
        menu.updater.state, menu.updater.version = state, "99.10.10"
        menu.updater.detail = "a letöltött fájl nagyobb a vártnál"
        menu.draw()
        assert launcher.theme.text_width(menu.updater.line(), 14) < 450
    menu.updater.state = "ready"
    assert menu.choose(max_frames=3) == launcher.UPDATE


def test_the_trial_tells_the_truth():
    assert updater.trial(__version__) == 0
    assert updater.trial("0.0.1") == 3
