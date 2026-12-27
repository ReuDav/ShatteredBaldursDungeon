"""Native build tool for Shattered Baldurs' Dungeon (Windows/Linux).

The game ships as a PyInstaller executable in the project root, with every
Python module and the whole ``assets/`` tree bundled.  This tool has a small
Tkinter GUI and a headless ``--build`` mode that does exactly the same work.

Logs
----
``build.log``  the full PyInstaller output, timestamped
``error.log``  a separate failure report (command, exit code, last output)

Usage
-----
    python helper/build_exe.py                 # GUI
    python helper/build_exe.py --build         # headless build of the game
    python helper/build_exe.py --build --target new_floor
                                               # ShatteredNewFloorViewer
    python helper/build_exe.py --build --target weapon_fit
                                               # weapon_fit_harness test exe
    python helper/build_exe.py --build --target all
                                               # every target, incl. new_floor
    python helper/build_exe.py --check         # verify the toolchain only
    python main.py --build-exe                 # same headless build

Targets
-------
game, floor, new_floor (ShatteredNewFloorViewer), dojo (SBD_Dojo), item, entity, icon,
weapon_fit (weapon_fit_harness), editor.
``all`` builds every target, including ``new_floor`` and ``weapon_fit``.

Build on the OS you target: PyInstaller does not cross-compile.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

APP_NAME = "ShatteredBaldursDungeon"
FLOOR_VIEWER_NAME = "ShatteredFloorViewer"
NEW_FLOOR_VIEWER_NAME = "ShatteredNewFloorViewer"
ITEM_VIEWER_NAME = "ShatteredItemViewer"
ENTITY_VIEWER_NAME = "ShatteredEntityViewer"
ICON_VIEWER_NAME = "icon_viewer"
WEAPON_FIT_NAME = "weapon_fit_harness"
SPAWN_AUDIT_NAME = "SBD_SpawnAudit"
DOJO_NAME = "SBD_Dojo"

# Targets that keep a console window (CLI flags, progress output on stdout).
CONSOLE_TARGETS = {"spawn_audit"}

# target -> (entry script, executable name, bundle assets, extra hidden import)
BUILD_TARGETS = {
    "game": ("main.py", APP_NAME, True, "helper.seed_map_viewer"),
    "editor": ("helper/model_editor_main.py", "ShatteredModelEditor", True,
               "helper.model_editor"),
    "floor": ("helper/floor_viewer_main.py", FLOOR_VIEWER_NAME, True,
              "helper.seed_map_viewer"),
    "new_floor": ("helper/new_floor_viewer_main.py", NEW_FLOOR_VIEWER_NAME,
                  True, "game.ui.new_floor_viewer"),
    "item": ("helper/item_viewer_main.py", ITEM_VIEWER_NAME, True,
             "helper.item_viewer"),
    "entity": ("helper/entity_viewer_main.py", ENTITY_VIEWER_NAME, True,
               "helper.entity_viewer"),
    "icon": ("helper/icon_viewer_main.py", ICON_VIEWER_NAME, True,
             "helper.icon_viewer"),
    "weapon_fit": ("helper/weapon_fit_harness_main.py", WEAPON_FIT_NAME, False,
                   ""),
    "spawn_audit": ("helper/spawn_audit_main.py", SPAWN_AUDIT_NAME, False,
                    "tools.spawn_audit.runner"),
    "dojo": ("helper/dojo_main.py", DOJO_NAME, True,
             "tools.dojo.runner"),
}


def project_root() -> Path:
    """Project root both in a checkout and inside a frozen helper build."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def weather_data_args(root: Path) -> list[str]:
    """Bundle main-menu weather config, manifest and sprite sheets."""
    args: list[str] = []
    config = root / "game" / "data" / "mainmenu_weather.json"
    manifest = root / "extracted_bg1_ee_gfx" / "mainmenu_weather_manifest.json"
    sheets = root / "extracted_bg1_ee_gfx" / "mainmenu_weather"
    if config.is_file():
        args += ["--add-data", f"{config}{os.pathsep}game/data"]
    if manifest.is_file():
        args += ["--add-data",
                 f"{manifest}{os.pathsep}extracted_bg1_ee_gfx"]
    if sheets.is_dir():
        args += ["--add-data",
                 f"{sheets}{os.pathsep}extracted_bg1_ee_gfx/mainmenu_weather"]
    return args


def pyinstaller_command(*, onefile: bool = True, windowed: bool = True,
                        name: str = APP_NAME, entry: str = "main.py",
                        bundle_assets: bool = True,
                        hidden_import: str = "helper.seed_map_viewer") -> list[str]:
    root = project_root()
    main_py = root / entry
    assets = root / "assets"
    if not main_py.exists():
        raise FileNotFoundError(f"A belépési pont nem található: {main_py}")
    if bundle_assets and not assets.is_dir():
        raise FileNotFoundError(f"assets mappa nem található: {assets}")
    if importlib.util.find_spec("PyInstaller") is not None:
        base = [sys.executable, "-m", "PyInstaller"]
    elif shutil.which("pyinstaller"):
        base = [shutil.which("pyinstaller") or "pyinstaller"]
    else:
        raise RuntimeError(
            "A PyInstaller nincs telepítve. Futtasd: python -m pip install pyinstaller"
        )
    command = base + [
        "--noconfirm", "--clean",
        "--onefile" if onefile else "--onedir",
        "--name", name,
        "--distpath", str(root),
        "--workpath", str(root / "build" / "pyinstaller"),
        "--specpath", str(root / "build" / "pyinstaller"),
        "--exclude-module", "tkinter",
        "--exclude-module", "unittest",
    ]
    if bundle_assets:
        command += ["--add-data", f"{assets}{os.pathsep}assets"]
    command += weather_data_args(root)
    if hidden_import:
        command += ["--hidden-import", hidden_import]
    command.append("--windowed" if windowed else "--console")
    command.append(str(main_py))
    return command


def _timestamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def check_toolchain() -> tuple[bool, str]:
    root = project_root()
    missing = []
    if not (root / "main.py").exists():
        missing.append("main.py")
    if not (root / "assets").is_dir():
        missing.append("assets/")
    if importlib.util.find_spec("PyInstaller") is None and not shutil.which("pyinstaller"):
        missing.append("PyInstaller (python -m pip install pyinstaller)")
    if importlib.util.find_spec("pygame") is None:
        missing.append("pygame (python -m pip install -r requirements.txt)")
    if missing:
        return False, "Hiányzik: " + ", ".join(missing)
    return True, f"Minden kész. Projekt: {root}"


def run_build(*, onefile: bool = True, windowed: bool = True,
              name: str = APP_NAME, entry: str = "main.py",
              bundle_assets: bool = True,
              hidden_import: str = "helper.seed_map_viewer", log=print) -> int:
    """Run PyInstaller with live logging.  Returns the process exit code."""
    root = project_root()
    log_suffix = "" if name == APP_NAME else f"_{name}"
    build_log = root / f"build{log_suffix}.log"
    error_log = root / f"error{log_suffix}.log"
    try:
        command = pyinstaller_command(onefile=onefile, windowed=windowed, name=name,
                                      entry=entry, bundle_assets=bundle_assets,
                                      hidden_import=hidden_import)
    except Exception as exc:
        _write_error(error_log, "A build előkészítése sikertelen", str(exc) + "\n" +
                     traceback.format_exc())
        log(f"HIBA: {exc}")
        return 2

    log(f"[{_timestamp()}] Build indul: {name}")
    log("Parancs: " + " ".join(command))
    with build_log.open("w", encoding="utf-8") as fh:
        fh.write(f"[{_timestamp()}] Build indul: {name}\n")
        fh.write("Parancs: " + " ".join(command) + "\n\n")
        fh.flush()
        try:
            process = subprocess.Popen(
                command, cwd=str(root), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, bufsize=1,
                creationflags=(subprocess.CREATE_NO_WINDOW
                               if os.name == "nt" else 0),
            )
        except Exception as exc:
            message = str(exc) + "\n" + traceback.format_exc()
            fh.write(message)
            _write_error(error_log, "A PyInstaller nem indult el", message)
            log(f"HIBA: {exc}")
            return 2

        tail: list[str] = []
        assert process.stdout is not None
        for line in process.stdout:
            fh.write(line)
            fh.flush()
            tail.append(line.rstrip())
            if len(tail) > 60:
                del tail[:-60]
            log(line.rstrip())
        code = process.wait()
        fh.write(f"\n[{_timestamp()}] Kilépési kód: {code}\n")

    if code != 0:
        _write_error(error_log, f"A build {code} kóddal leállt",
                     "Utolsó kimenet:\n" + "\n".join(tail))
        log(f"HIBA: a build {code} kóddal leállt. Részletek: {error_log}")
        return code

    artifact = root / (name + (".exe" if os.name == "nt" else ""))
    if not artifact.exists():
        # A onedir build leaves the executable inside a folder; try that too.
        candidate = root / name / (name + (".exe" if os.name == "nt" else ""))
        if candidate.exists():
            artifact = candidate
    if artifact.exists() and artifact.parent == root:
        log(f"Kész: {artifact} ({artifact.stat().st_size / (1024 * 1024):.1f} MB)")
    else:
        log(f"Kész, de a futtatható fájl nem a gyökérben van: {artifact}")
    if error_log.exists():
        # A successful run must not leave a stale failure report behind.
        error_log.unlink()
    return 0


def _write_error(path: Path, title: str, detail: str) -> None:
    try:
        with path.open("w", encoding="utf-8") as fh:
            fh.write(f"[{_timestamp()}] {title}\n\n{detail}\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Tkinter GUI
# ---------------------------------------------------------------------------
class BuildGUI:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.root = tk.Tk()
        self.root.title("Shattered Baldurs' Dungeon - .exe builder")
        self.root.geometry("900x640")
        self.root.minsize(760, 520)
        self.queue: queue.Queue[str] = queue.Queue()
        self.building = False

        header = ttk.Frame(self.root, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Natív .exe fordító", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(header, text=f"Projekt: {project_root()}").pack(anchor="w")

        form = ttk.Frame(self.root, padding=(12, 0))
        form.pack(fill="x")
        self.name_var = tk.StringVar(value=APP_NAME)
        self.onefile_var = tk.BooleanVar(value=True)
        self.windowed_var = tk.BooleanVar(value=True)
        ttk.Label(form, text="Fájlnév:").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.name_var, width=32).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Checkbutton(form, text="Egyfájlos (.exe a gyökérben)",
                        variable=self.onefile_var).grid(row=0, column=2, sticky="w", padx=8)
        ttk.Checkbutton(form, text="Konzol nélkül", variable=self.windowed_var).grid(
            row=0, column=3, sticky="w", padx=8)

        buttons = ttk.Frame(self.root, padding=(12, 8))
        buttons.pack(fill="x")
        self.build_button = ttk.Button(buttons, text="Build indítása", command=self.start_build)
        self.build_button.pack(side="left")
        ttk.Button(buttons, text="Mappa megnyitása", command=self.open_folder).pack(side="left", padx=6)
        ttk.Button(buttons, text="Log törlése", command=self.clear_log).pack(side="left", padx=6)
        self.status_var = tk.StringVar(value="")
        ttk.Label(buttons, textvariable=self.status_var).pack(side="right")

        log_frame = ttk.Frame(self.root, padding=(12, 0))
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(log_frame, wrap="none", bg="#14110f", fg="#e6ddcb",
                           insertbackground="#e6ddcb", font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.root.after(100, self._drain)
        ok, message = check_toolchain()
        self.append(message if ok else "FIGYELEM: " + message)
        self.append("A build a projekt gyökerébe írja a futtatható fájlt, "
                    "a build.log és az error.log mellé. Parancssorból: "
                    "--build --target new_floor (ShatteredNewFloorViewer); "
                    "--target all minden célt épít, a new_floor-t is.")

    def append(self, text: str) -> None:
        self.log.insert("end", text + "\n")
        self.log.see("end")

    def clear_log(self) -> None:
        self.log.delete("1.0", "end")

    def start_build(self) -> None:
        if self.building:
            return
        ok, message = check_toolchain()
        if not ok:
            self.append("HIBA: " + message)
            self.status_var.set("Hiányzó eszköz")
            return
        self.building = True
        self.build_button.configure(state="disabled")
        self.status_var.set("Build fut…")
        self.append("\n" + "=" * 60)
        name = self.name_var.get().strip() or APP_NAME
        onefile = bool(self.onefile_var.get())
        windowed = bool(self.windowed_var.get())

        def worker() -> None:
            try:
                code = run_build(onefile=onefile, windowed=windowed, name=name,
                                 log=lambda line: self.queue.put(line))
            except Exception:
                self.queue.put("HIBA:\n" + traceback.format_exc())
                code = 1
            self.queue.put(f"__DONE__{code}")

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self) -> None:
        while True:
            try:
                line = self.queue.get_nowait()
            except queue.Empty:
                break
            if line.startswith("__DONE__"):
                code = int(line.replace("__DONE__", ""))
                self.building = False
                self.build_button.configure(state="normal")
                self.status_var.set("Sikeres build" if code == 0 else f"Build hiba ({code})")
                continue
            self.append(line)
        self.root.after(120, self._drain)

    def open_folder(self) -> None:
        root = project_root()
        try:
            if os.name == "nt":
                os.startfile(str(root))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(root)])
            else:
                subprocess.Popen(["xdg-open", str(root)])
        except Exception as exc:
            self.append(f"A mappa nem nyitható meg: {exc}")

    def run(self) -> None:
        self.root.mainloop()


def build_targets(targets: list[str], *, onefile: bool = True,
                  windowed: bool = True, log=print) -> int:
    """Build one or more executables; stops at the first failure."""
    for target in targets:
        entry, name, bundle_assets, hidden = BUILD_TARGETS[target]
        log(f"\n=== Cél: {target} -> {name} ===")
        target_windowed = windowed and target not in CONSOLE_TARGETS
        code = run_build(onefile=onefile, windowed=target_windowed, name=name,
                         entry=entry, bundle_assets=bundle_assets,
                         hidden_import=hidden, log=log)
        if code != 0:
            return code
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Native .exe builder")
    parser.add_argument("--build", action="store_true", help="headless build")
    parser.add_argument("--check", action="store_true", help="check the toolchain")
    parser.add_argument("--no-gui", action="store_true", help="never open the GUI")
    parser.add_argument("--name", default=None)
    parser.add_argument("--target",
                        choices=("game", "floor", "new_floor", "item", "entity",
                                 "icon", "editor", "weapon_fit", "spawn_audit",
                                 "dojo", "all"),
                        default="game",
                        help="which executable to build: game, floor, new_floor "
                             "(ShatteredNewFloorViewer), item, entity, icon, "
                             "editor, weapon_fit (weapon_fit_harness), "
                             "spawn_audit (SBD_SpawnAudit.exe), dojo "
                             "(SBD_Dojo.exe), or all (includes new_floor, "
                             "weapon_fit, spawn_audit and dojo)")
    parser.add_argument("--console", action="store_true",
                        help="keep a console window in the built game")
    parser.add_argument("--onedir", action="store_true",
                        help="folder build instead of a single file")
    args = parser.parse_args(argv)
    if args.check:
        ok, message = check_toolchain()
        print(message)
        return 0 if ok else 1
    if args.build or args.no_gui:
        targets = (["game", "floor", "new_floor", "item", "entity", "icon",
                    "weapon_fit", "editor", "spawn_audit", "dojo"]
                   if args.target == "all" else [args.target])
        if args.name:
            # A custom name only makes sense for a single game build.
            entry, _name, bundle, hidden = BUILD_TARGETS[targets[0]]
            windowed = (not args.console) and targets[0] not in CONSOLE_TARGETS
            return run_build(onefile=not args.onedir, windowed=windowed,
                             name=args.name, entry=entry, bundle_assets=bundle,
                             hidden_import=hidden)
        return build_targets(targets, onefile=not args.onedir,
                             windowed=not args.console)
    gui = BuildGUI()
    gui.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
