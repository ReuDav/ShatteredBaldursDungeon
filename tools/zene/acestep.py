"""Remix a folder of music with a locally running ACE-Step 1.5.

    1. start ACE-Step's ``start_api_server.bat`` (needs an NVIDIA card);
    2. python tools/zene/acestep.py --src "D:/zene/SPD OST Deluxe" \\
           --minta "D:/zene/Dwarf King remix.mp3" --out zene_ai

Every track is sent as a *cover*: the melody stays, the instruments follow the
description of its mood.  ``--minta`` is a recording whose sound should be
imitated.  The answers are cut to whole bars and closed into a loop with
``remix.make_loop``.  Only the standard library, numpy and ffmpeg are used.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import remix  # noqa: E402

COMMON = ("instrumental, dark medieval fantasy game soundtrack, orchestral, moody, "
          "lute and low strings, old stone halls, natural room reverb, seamless loop, no vocals")
PROMPTS = {
    "ambient": "slow atmospheric exploration music, sparse harp, soft cello drone, distant choir, "
               "melancholic, calm, " + COMMON,
    "tense": "suspenseful, pulsing low strings, distant frame drums, uneasy, rising tension, "
             + COMMON,
    "boss": "intense boss battle, war drums, taiko, aggressive staccato strings, low brass, "
            "dark choir, driving rhythm, " + COMMON,
    "menu": "solemn main theme, warm strings, solo flute, harp, hopeful but dark, " + COMMON,
}
SPEED = {"ambient": 0.82, "tense": 0.92, "boss": 1.0, "menu": 0.95}
SECONDS = {"ambient": 260, "tense": 240, "boss": 220, "menu": 220}


def _post_form(url: str, fields: dict, files: dict[str, Path]) -> dict:
    mark = uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        body += (f'--{mark}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
                 f"{value}\r\n").encode()
    for name, path in files.items():
        body += (f'--{mark}\r\nContent-Disposition: form-data; name="{name}"; '
                 f'filename="track{path.suffix}"\r\n'
                 "Content-Type: application/octet-stream\r\n\r\n").encode()
        body += path.read_bytes() + b"\r\n"
    body += f"--{mark}--\r\n".encode()
    request = urllib.request.Request(
        url, bytes(body), {"Content-Type": f"multipart/form-data; boundary={mark}"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return json.load(answer)


def _post_json(url: str, value: dict) -> dict:
    request = urllib.request.Request(url, json.dumps(value).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return json.load(answer)


def cover(server: str, path: Path, mood: str, bpm: float, args) -> list[Path]:
    """Send one track, wait, download every variant."""
    fields = dict(task_type="cover", prompt=PROMPTS[mood], lyrics="[inst]",
                  audio_cover_strength=args.erosseg, audio_duration=SECONDS[mood],
                  bpm=round(bpm * SPEED[mood]), batch_size=args.valtozat,
                  use_random_seed="true", audio_format="flac")
    files = {"src_audio": path}
    if args.minta:
        files["reference_audio"] = args.minta
    answer = _post_form(f"{server}/release_task", fields, files)
    task = (answer.get("data") or answer)["task_id"]
    while True:
        time.sleep(5)
        reply = _post_json(f"{server}/query_result", {"task_id_list": [task]})
        state = (reply.get("data") or [{}])[0]
        if state.get("status") == 2:
            raise RuntimeError(f"ACE-Step hiba: {state.get('result')}")
        if state.get("status") == 1:
            break
        print(".", end="", flush=True)
    results = state["result"]
    results = json.loads(results) if isinstance(results, str) else results
    out = []
    raw = args.out / "nyers"
    raw.mkdir(parents=True, exist_ok=True)
    for index, entry in enumerate(results):
        target = raw / f"{path.stem}_{chr(97 + index)}.flac"
        with urllib.request.urlopen(urllib.parse.urljoin(server + "/", entry["file"]),
                                    timeout=300) as answer:
            target.write_bytes(answer.read())
        out.append(target)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--src", type=Path, required=True, help="zenefájl vagy mappa")
    parser.add_argument("--out", type=Path, default=Path("zene_ai"))
    parser.add_argument("--minta", type=Path, help="hangzásminta, pl. a Dwarf King remix")
    parser.add_argument("--erosseg", type=float, default=0.4,
                        help="0-1: mennyire maradjon az eredeti (0.2 szabadabb, 0.6 hűbb)")
    parser.add_argument("--valtozat", type=int, default=3, help="változat számonként (1-8)")
    parser.add_argument("--style", choices=tuple(PROMPTS), help="alapból a fájlnév dönti el")
    parser.add_argument("--szerver", default="http://localhost:8001")
    args = parser.parse_args(argv)
    server = args.szerver.rstrip("/")
    files = sorted(p for p in args.src.rglob("*") if p.suffix.lower() in remix.AUDIO) \
        if args.src.is_dir() else [args.src]
    for path in files:
        mood = args.style or remix.style_for(path.stem)
        bpm, _start = remix.find_tempo(remix.load(path))
        print(f"{path.name}: {mood}, {bpm:.0f} BPM ", end="", flush=True)
        try:
            tracks = cover(server, path, mood, bpm, args)
        except urllib.error.URLError as error:
            print(f"\nAz ACE-Step nem érhető el itt: {server} ({error.reason}).\n"
                  "Indítsd el előbb a start_api_server.bat fájlt.", file=sys.stderr)
            return 1
        for track in tracks:
            looped = remix.make_loop(remix.load(track), round(bpm * SPEED[mood]))
            looped = remix.master(looped)
            remix.save(args.out / f"{track.stem}.ogg", looped, 4.0)
            print(f"\n  {track.stem}.ogg, {len(looped) / remix.SR:.0f} mp", end="")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
