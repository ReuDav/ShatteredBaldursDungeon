"""Generate the procedural SFX library under assets/audio/sfx.

Every sound is a short mono 16-bit WAV synthesised from sine sweeps, filtered
noise and envelopes.  The output is deterministic: running the script again
rewrites the same files.  Weapon families and every bestiary template get
their own files; the game also has a synthetic fallback when a file is missing.
"""

from __future__ import annotations

import math
import random
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RATE = 22050
OUT = ROOT / "assets" / "audio" / "sfx"

WEAPON_FAMILIES = (
    "whip", "dagger", "sword", "two_handed_sword", "axe", "blunt", "fist",
    "polearm", "sweep_polearm", "staff", "thrown", "bow", "crossbow", "unarmed",
)

BOSS_KEYS = ("goo", "tengu", "dm300", "dwarf_king", "yog_dzewa")


def _env(t: float, attack: float, decay: float) -> float:
    if t < 0.0:
        return 0.0
    if t < attack:
        return t / max(1e-5, attack)
    return math.exp(-(t - attack) / max(1e-4, decay))


def _tone(freq0: float, freq1: float, dur: float, wave_kind: str = "sine",
          attack: float = 0.006, decay: float = 0.10, noise: float = 0.0,
          rng: random.Random | None = None, volume: float = 0.55):
    count = max(1, int(RATE * dur))
    rng = rng or random.Random(0)
    phase = 0.0
    data = []
    for i in range(count):
        t = i / RATE
        u = i / count
        freq = freq0 + (freq1 - freq0) * u
        phase += math.tau * freq / RATE
        if wave_kind == "square":
            sample = 1.0 if math.sin(phase) >= 0 else -1.0
        elif wave_kind == "saw":
            sample = 2.0 * ((phase / math.tau) % 1.0) - 1.0
        else:
            sample = math.sin(phase)
        if noise:
            sample = sample * (1.0 - noise) + rng.uniform(-1.0, 1.0) * noise
        data.append(sample * volume * _env(t, attack, decay))
    return data


def _mix(*tracks):
    length = max(len(track) for track in tracks)
    out = [0.0] * length
    for track in tracks:
        for i, value in enumerate(track):
            out[i] += value
    return [max(-1.0, min(1.0, value)) for value in out]


def _silence(dur: float):
    return [0.0] * max(1, int(RATE * dur))


def _write(name: str, samples) -> None:
    path = OUT / f"{name}.wav"
    frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 30000))
                      for s in samples)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(frames)


def weapon_sounds(family: str):
    rng = random.Random(f"weapon:{family}")
    base = {"whip": 2400, "dagger": 1500, "sword": 900, "two_handed_sword": 620,
            "axe": 700, "blunt": 260, "fist": 180, "polearm": 1100,
            "sweep_polearm": 780, "staff": 520, "thrown": 1700, "bow": 420,
            "crossbow": 330, "unarmed": 150}.get(family, 700)
    if family == "whip":
        attack = _mix(_tone(2600, 900, 0.22, "saw", 0.01, 0.09, 0.55, rng),
                      _tone(3900, 1400, 0.22, "sine", 0.008, 0.07, 0.3, rng))
        hit = _tone(1200, 180, 0.18, "square", 0.003, 0.05, 0.65, rng)
    elif family in ("bow", "crossbow"):
        twang = 150 if family == "crossbow" else 260
        attack = _mix(_tone(twang, twang * 0.45, 0.16, "saw", 0.002, 0.05, 0.25, rng),
                      _silence(0.03), _tone(1600, 500, 0.12, "sine", 0.004, 0.04, 0.5, rng))
        hit = _tone(420, 80, 0.14, "square", 0.002, 0.04, 0.45, rng)
    elif family in ("thrown", "dagger"):
        attack = _tone(1900 if family == "thrown" else 1300, 500, 0.13, "sine", 0.004, 0.05, 0.4, rng, 0.48)
        hit = _tone(360, 120, 0.11, "square", 0.002, 0.03, 0.5, rng)
    elif family in ("fist", "unarmed"):
        attack = _tone(220, 90, 0.10, "sine", 0.005, 0.04, 0.35, rng, 0.42)
        hit = _tone(170, 55, 0.15, "sine", 0.003, 0.05, 0.55, rng)
    elif family in ("blunt",):
        attack = _tone(240, 110, 0.18, "saw", 0.006, 0.07, 0.35, rng, 0.48)
        hit = _mix(_tone(140, 45, 0.20, "sine", 0.002, 0.06, 0.5, rng),
                   _tone(620, 180, 0.12, "square", 0.002, 0.03, 0.4, rng, 0.35))
    elif family in ("axe", "two_handed_sword"):
        attack = _tone(base * 1.3, base * 0.45, 0.20, "saw", 0.01, 0.08, 0.45, rng, 0.48)
        hit = _mix(_tone(base * 0.9, 120, 0.20, "square", 0.002, 0.05, 0.5, rng),
                   _tone(2100, 600, 0.10, "sine", 0.002, 0.03, 0.2, rng, 0.3))
    elif family == "staff":
        attack = _mix(_tone(520, 900, 0.18, "sine", 0.01, 0.08, 0.1, rng, 0.42),
                      _tone(1200, 1700, 0.18, "sine", 0.01, 0.07, 0.05, rng, 0.2))
        hit = _tone(760, 220, 0.14, "sine", 0.003, 0.05, 0.3, rng, 0.45)
    else:
        attack = _tone(base, base * 0.5, 0.15, "saw", 0.006, 0.06, 0.4, rng, 0.46)
        hit = _tone(base * 0.7, 110, 0.16, "square", 0.002, 0.05, 0.45, rng, 0.48)
    return attack, hit


def enemy_profile(key: str, template) -> str:
    traits = set(getattr(template, "traits", ()) or ())
    sprite = getattr(template, "sprite", "")
    if "construct" in traits or sprite in ("dm100", "dm200", "dm201", "dm300", "golem"):
        return "metal"
    if "undead" in traits or sprite in ("skeleton", "wraith", "necromancer", "ghoul", "ghoul_dwarf"):
        return "undead"
    if "demon" in traits or sprite in ("demon", "ripper", "succubus", "blood_demon", "tengu"):
        return "demon"
    if key in ("goo", "slime", "caustic_slime", "mimic") or sprite in ("goo", "slime", "mimic"):
        return "ooze"
    if key in ("dwarf_king", "yog_dzewa", "yog_spawn") or sprite in ("dwarf_king", "yog"):
        return "boss"
    if sprite in ("rat", "bat", "spider", "scorpio", "crab", "piranha", "crawler"):
        return "small"
    if "beast" in traits or sprite in ("gnoll", "hellhound", "gnoll_brute"):
        return "beast"
    return "humanoid"


def enemy_sounds(key: str, template=None):
    rng = random.Random(f"enemy:{key}")
    profile = enemy_profile(key, template)
    pitch = 1.0 + (hash(key) % 200 - 100) / 500.0
    if profile == "undead":
        detect = _mix(_tone(180 * pitch, 130 * pitch, 0.28, "saw", 0.03, 0.12, 0.35, rng, 0.35),
                      _tone(340, 220, 0.20, "sine", 0.03, 0.08, 0.0, rng, 0.16))
        attack = _tone(260 * pitch, 420 * pitch, 0.20, "saw", 0.02, 0.08, 0.5, rng, 0.46)
        hurt = _tone(300 * pitch, 160 * pitch, 0.15, "square", 0.004, 0.05, 0.35, rng, 0.42)
        death = _mix(_tone(210 * pitch, 70, 0.36, "saw", 0.01, 0.15, 0.4, rng, 0.44),
                     _tone(90, 55, 0.36, "sine", 0.02, 0.18, 0.25, rng, 0.35))
    elif profile == "metal":
        detect = _mix(_tone(640 * pitch, 500, 0.16, "square", 0.004, 0.06, 0.15, rng, 0.3),
                      _tone(1280, 980, 0.12, "sine", 0.004, 0.05, 0.0, rng, 0.2))
        attack = _mix(_tone(420, 260, 0.18, "square", 0.005, 0.06, 0.3, rng, 0.4),
                      _tone(860, 520, 0.14, "saw", 0.004, 0.05, 0.2, rng, 0.25))
        hurt = _mix(_tone(520, 300, 0.14, "square", 0.002, 0.04, 0.35, rng, 0.42),
                    _tone(900, 600, 0.10, "saw", 0.002, 0.03, 0.2, rng, 0.25))
        death = _mix(_tone(330, 80, 0.34, "saw", 0.004, 0.12, 0.5, rng, 0.44),
                     _tone(700, 140, 0.28, "square", 0.006, 0.1, 0.3, rng, 0.3))
    elif profile == "demon":
        detect = _tone(140 * pitch, 230 * pitch, 0.30, "saw", 0.03, 0.12, 0.4, rng, 0.4)
        attack = _tone(240 * pitch, 110, 0.26, "saw", 0.01, 0.09, 0.5, rng, 0.5)
        hurt = _tone(280 * pitch, 130, 0.18, "square", 0.004, 0.06, 0.45, rng, 0.42)
        death = _mix(_tone(230 * pitch, 50, 0.42, "saw", 0.006, 0.16, 0.55, rng, 0.48),
                     _tone(110, 40, 0.42, "sine", 0.01, 0.18, 0.3, rng, 0.32))
    elif profile == "ooze":
        detect = _tone(260 * pitch, 180, 0.20, "sine", 0.02, 0.08, 0.55, rng, 0.36)
        attack = _tone(320 * pitch, 90, 0.24, "sine", 0.015, 0.09, 0.6, rng, 0.46)
        hurt = _tone(300, 140, 0.14, "sine", 0.004, 0.05, 0.65, rng, 0.4)
        death = _tone(280, 50, 0.34, "sine", 0.01, 0.13, 0.65, rng, 0.46)
    elif profile == "small":
        hi = 1300 * pitch
        detect = _tone(hi, hi * 1.35, 0.10, "square", 0.006, 0.04, 0.2, rng, 0.32)
        attack = _tone(hi * 1.2, hi * 0.65, 0.12, "saw", 0.006, 0.05, 0.35, rng, 0.42)
        hurt = _tone(hi * 1.1, hi * 0.5, 0.09, "square", 0.002, 0.03, 0.3, rng, 0.4)
        death = _tone(hi, 240, 0.20, "sine", 0.004, 0.08, 0.3, rng, 0.4)
    elif profile == "beast":
        detect = _tone(190 * pitch, 280 * pitch, 0.24, "saw", 0.03, 0.1, 0.45, rng, 0.38)
        attack = _tone(270 * pitch, 140, 0.20, "saw", 0.01, 0.07, 0.5, rng, 0.48)
        hurt = _tone(360 * pitch, 170, 0.14, "square", 0.004, 0.05, 0.4, rng, 0.42)
        death = _tone(300 * pitch, 80, 0.34, "saw", 0.008, 0.13, 0.5, rng, 0.44)
    elif profile == "boss":
        detect = _mix(_tone(85, 130, 0.42, "saw", 0.05, 0.18, 0.35, rng, 0.5),
                      _tone(170, 240, 0.42, "sine", 0.05, 0.16, 0.1, rng, 0.25))
        attack = _mix(_tone(160, 55, 0.36, "saw", 0.02, 0.14, 0.5, rng, 0.52),
                      _tone(70, 40, 0.36, "sine", 0.02, 0.16, 0.2, rng, 0.35))
        hurt = _tone(220, 90, 0.24, "square", 0.008, 0.09, 0.45, rng, 0.45)
        death = _mix(_tone(150, 35, 0.55, "saw", 0.02, 0.24, 0.5, rng, 0.5),
                     _tone(80, 30, 0.55, "sine", 0.03, 0.25, 0.25, rng, 0.35))
    else:
        detect = _tone(420 * pitch, 560 * pitch, 0.16, "square", 0.02, 0.07, 0.25, rng, 0.34)
        attack = _tone(520 * pitch, 240, 0.18, "saw", 0.01, 0.07, 0.35, rng, 0.44)
        hurt = _tone(460 * pitch, 220, 0.14, "square", 0.004, 0.05, 0.35, rng, 0.4)
        death = _tone(380 * pitch, 100, 0.30, "saw", 0.01, 0.12, 0.4, rng, 0.42)
    return detect, attack, hurt, death


def misc_sounds():
    rng = random.Random("misc")
    out = {}
    out["armor_on"] = _mix(_tone(180, 140, 0.22, "saw", 0.008, 0.08, 0.55, rng, 0.44),
                           _tone(900, 620, 0.12, "square", 0.004, 0.04, 0.25, rng, 0.3))
    out["armor_off"] = _tone(160, 100, 0.20, "saw", 0.01, 0.07, 0.58, rng, 0.4)
    out["helm_on"] = _mix(_tone(520, 640, 0.14, "square", 0.004, 0.05, 0.3, rng, 0.36),
                          _tone(1180, 840, 0.16, "sine", 0.004, 0.05, 0.1, rng, 0.26))
    out["helm_off"] = _tone(760, 420, 0.14, "square", 0.004, 0.05, 0.35, rng, 0.32)
    out["shield_on"] = _mix(_tone(360, 480, 0.15, "saw", 0.004, 0.05, 0.3, rng, 0.38),
                            _tone(840, 640, 0.12, "square", 0.003, 0.04, 0.25, rng, 0.26))
    out["shield_off"] = _tone(340, 200, 0.14, "saw", 0.004, 0.05, 0.4, rng, 0.36)
    out["item_pickup"] = _mix(_tone(520, 780, 0.12, "sine", 0.004, 0.05, 0.0, rng, 0.3),
                              _silence(0.05), _tone(780, 1040, 0.12, "sine", 0.004, 0.05, 0.0, rng, 0.26))
    out["scroll"] = _tone(1400, 800, 0.26, "sine", 0.01, 0.09, 0.65, rng, 0.32)
    out["potion"] = _mix(_tone(340, 620, 0.16, "sine", 0.006, 0.06, 0.2, rng, 0.32),
                         _tone(680, 900, 0.22, "sine", 0.01, 0.08, 0.1, rng, 0.22))
    out["key"] = _mix(_tone(1650, 1450, 0.10, "square", 0.002, 0.04, 0.1, rng, 0.3),
                      _silence(0.06), _tone(1900, 1600, 0.14, "square", 0.002, 0.05, 0.1, rng, 0.26))
    out["ankh"] = _mix(_tone(520, 780, 0.34, "sine", 0.02, 0.16, 0.0, rng, 0.3),
                       _tone(780, 1040, 0.34, "sine", 0.03, 0.18, 0.0, rng, 0.24),
                       _tone(1300, 1560, 0.28, "sine", 0.04, 0.14, 0.0, rng, 0.18))
    coin = []
    for i in range(5):
        coin.append(_tone(2200 + i * 260, 1800 + i * 160, 0.07, "square", 0.001, 0.025, 0.05, rng, 0.28))
        coin.append(_silence(0.035))
    out["gold"] = _mix(*coin)
    out["ui_click"] = _tone(900, 620, 0.055, "square", 0.001, 0.02, 0.05, rng, 0.26)
    out["ui_page"] = _mix(_tone(520, 700, 0.07, "sine", 0.003, 0.03, 0.15, rng, 0.24),
                          _silence(0.04), _tone(700, 900, 0.07, "sine", 0.003, 0.03, 0.15, rng, 0.22))
    out["door_open"] = _mix(_tone(150, 95, 0.32, "saw", 0.02, 0.12, 0.5, rng, 0.42),
                            _tone(540, 360, 0.18, "sine", 0.01, 0.07, 0.2, rng, 0.2))
    out["door_close"] = _mix(_tone(120, 70, 0.24, "saw", 0.008, 0.08, 0.5, rng, 0.42),
                             _tone(260, 140, 0.12, "square", 0.003, 0.04, 0.2, rng, 0.25))
    out["trap"] = _mix(_tone(880, 180, 0.24, "saw", 0.004, 0.08, 0.55, rng, 0.48),
                       _tone(1760, 520, 0.16, "square", 0.002, 0.05, 0.3, rng, 0.26))
    out["chest"] = _mix(_tone(170, 110, 0.26, "saw", 0.02, 0.1, 0.45, rng, 0.42),
                        _silence(0.08), _tone(880, 1120, 0.15, "sine", 0.01, 0.06, 0.0, rng, 0.22))
    out["bones"] = []
    for i in range(6):
        out["bones"].append(_tone(700 + i * 130, 500 + i * 80, 0.055, "sine", 0.002, 0.03, 0.45, rng, 0.3))
        out["bones"].append(_silence(0.045))
    out["bones"] = _mix(*out["bones"])
    out["chasm"] = _mix(_tone(360, 70, 0.65, "sine", 0.03, 0.3, 0.45, rng, 0.4),
                        _tone(180, 40, 0.65, "saw", 0.04, 0.3, 0.25, rng, 0.26))
    out["level_up"] = _mix(_tone(520, 780, 0.2, "sine", 0.01, 0.1, 0.0, rng, 0.26),
                           _silence(0.08), _tone(780, 1040, 0.24, "sine", 0.01, 0.12, 0.0, rng, 0.26),
                           _silence(0.14), _tone(1040, 1560, 0.34, "sine", 0.02, 0.16, 0.0, rng, 0.26))
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for family in WEAPON_FAMILIES:
        attack, hit = weapon_sounds(family)
        _write(f"weapon_{family}_attack", attack)
        _write(f"weapon_{family}_hit", hit)
        count += 2
    for name, samples in misc_sounds().items():
        _write(name, samples)
        count += 1
    from game.data.bestiary import TEMPLATES
    for key, template in TEMPLATES.items():
        detect, attack, hurt, death = enemy_sounds(key, template)
        for suffix, samples in (("detect", detect), ("attack", attack),
                                ("hurt", hurt), ("death", death)):
            _write(f"enemy_{key}_{suffix}", samples)
            count += 1
    for key in BOSS_KEYS:
        detect, attack, hurt, death = enemy_sounds(key, None)
        for suffix, samples in (("detect", detect), ("attack", attack),
                                ("hurt", hurt), ("death", death)):
            _write(f"enemy_{key}_{suffix}", samples)
            count += 1
    print(f"Wrote {count} SFX files to {OUT}")


if __name__ == "__main__":
    main()
