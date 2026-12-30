"""PyInstaller recipe of the Linux game: one file, run by helper/linux/Dockerfile.

The C++ runtime stays out of the bundle.  Every desktop has it, and a bundled
older copy hides the system one from the video driver: the window then dies
with "failed to load driver" on Ubuntu 22.04 / Linux Mint 21.
"""
from pathlib import Path

root = Path(SPECPATH).resolve().parents[1]
SYSTEM = ("libstdc++.so", "libgcc_s.so", "libselinux.so")

a = Analysis(
    [str(root / "main.py")], pathex=[str(root)],
    datas=[(str(root / "assets"), "assets"),
           (str(root / "game/data/mainmenu_weather.json"), "game/data"),
           (str(root / "extracted_bg1_ee_gfx/mainmenu_weather_manifest.json"),
            "extracted_bg1_ee_gfx"),
           (str(root / "extracted_bg1_ee_gfx/mainmenu_weather"),
            "extracted_bg1_ee_gfx/mainmenu_weather")],
    hiddenimports=["helper.seed_map_viewer"], excludes=["tkinter", "unittest"],
)
a.binaries = [b for b in a.binaries if not Path(b[0]).name.startswith(SYSTEM)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="ShatteredBaldursDungeon",
          console=False, upx=False, strip=False)
