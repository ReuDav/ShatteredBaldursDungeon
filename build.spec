# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build for Shattered Baldurs' Dungeon (Windows + Linux).

Usage:
    pip install pyinstaller
    pyinstaller --noconfirm --clean build.spec

The whole ``assets/`` folder (class portraits and the main-menu MP3) is
bundled, and the game resolves it through ``sys._MEIPASS`` at runtime.
Build on the OS you target: PyInstaller does not cross-compile.
"""

from pathlib import Path

project_dir = Path(SPECPATH)
assets = project_dir / "assets"

a = Analysis(
    [str(project_dir / "main.py")],
    pathex=[str(project_dir)],
    binaries=[],
    datas=[
        (str(assets), "assets"),
        (str(project_dir / "game" / "data" / "mainmenu_weather.json"),
         "game/data"),
        (str(project_dir / "extracted_bg1_ee_gfx" / "mainmenu_weather_manifest.json"),
         "extracted_bg1_ee_gfx"),
        (str(project_dir / "extracted_bg1_ee_gfx" / "mainmenu_weather"),
         "extracted_bg1_ee_gfx/mainmenu_weather"),
    ],
    hiddenimports=["helper.seed_map_viewer"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc_data"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ShatteredBaldursDungeon",
    debug=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="ShatteredBaldursDungeon",
)

# One-file build (slower start, single executable):
# replace the EXE/COLLECT pair above with
#   exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name=...,
#             console=False, upx=True)
