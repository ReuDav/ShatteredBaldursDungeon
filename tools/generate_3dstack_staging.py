"""Generate deterministic Stack3D-compatible trial assets into assets_raw.

The local Stack3D checkout (tools/3dmodelingstack) is used for its provider
contract: the operator-configured command from
tools/3dstack_providers.local.json receives a Stack3D brief JSON and writes a
GLB.  The configured provider is the deterministic low-poly fallback because
this machine has no NVIDIA inference runtime (no torch, weights or Blender).
It is explicit in every manifest as ``generator: stack3d-local-procedural``.

Usage::

    python tools/generate_3dstack_staging.py            # generate 3 presets
    python tools/generate_3dstack_staging.py --force    # replace existing files

Override protection: an existing staging folder is never replaced without
``--force``.  Set SOURCE_DATE_EPOCH (or --timestamp) for a fixed manifest time;
seed, prompt, preset and stack commit alone already determine the GLB bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / "tools" / "3dmodelingstack"
PROFILES = ROOT / "assets_raw" / "3dstack" / "style_profiles.json"
PROVIDER_CONFIG = ROOT / "tools" / "stack3d_providers.local.json"
RAW_ROOT = ROOT / "assets_raw" / "3dstack"
STACK_COMMIT = "d0aab3e20b3f29372ffc14d1d60ad212a010f59e"

TRIALS = (
    {
        "category": "weapon",
        "asset_id": "iron_oathblade",
        "seed": 50001,
        "target_sprite": "item_3dstack_oathblade",
        "materials": ("steel", "dark_steel", "aged_gold", "leather"),
    },
    {
        "category": "helm",
        "asset_id": "antler_guard_helm",
        "seed": 50002,
        "target_sprite": "item_3dstack_antler_helm",
        "materials": ("steel", "dark_steel", "aged_gold", "leather", "bone"),
    },
    {
        "category": "creature",
        "asset_id": "bog_ooze",
        "seed": 50003,
        "target_sprite": "creature_3dstack_bog_ooze",
        "materials": ("ooze_dark", "ooze_ridge", "charcoal", "eye_amber"),
    },
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_png(path: Path, width: int, height: int, colors: list[tuple[int, int, int]]) -> None:
    """Write a deterministic RGB PNG without third-party imaging libraries."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            if y < height // 4:
                base = colors[0]
                noise = ((x * 13 + y * 7) % 9) - 4
                pixel = tuple(max(0, min(255, c + noise)) for c in base)
            elif y < height // 2:
                idx = (x // max(1, width // max(1, len(colors)))) % len(colors)
                base = colors[idx]
                blend = 0.86 + 0.14 * ((x + y) % 5) / 4.0
                pixel = tuple(max(0, min(255, int(c * blend))) for c in base)
            else:
                idx = ((x // 8) + (y // 8) * 3) % len(colors)
                base = colors[idx]
                grain = ((x * 37 + y * 17) % 11) - 5
                pixel = tuple(max(0, min(255, c + grain)) for c in base)
            raw.extend(pixel)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def build_timestamp(cli_value: str | None) -> str:
    if cli_value:
        return cli_value
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        try:
            return datetime.fromtimestamp(int(epoch), tz=timezone.utc).replace(
                microsecond=0).isoformat()
        except ValueError:
            pass
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_stack_providers():
    """Load the local Stack3D provider module from the vendored checkout."""
    if not STACK.is_dir():
        raise FileNotFoundError(f"Local 3dmodelingstack checkout missing: {STACK}")
    if str(STACK) not in sys.path:
        sys.path.insert(0, str(STACK))
    from stack3d import providers  # type: ignore

    configured = providers.configured(PROVIDER_CONFIG)
    provider = next((p for p in configured if p.id == "proc-pixel-bg-local"), None)
    if provider is None:
        raise RuntimeError("Local procedural provider missing from provider config")
    return providers, provider


def brief_for(profiles: dict, trial: dict, cat: dict) -> dict:
    prompt = profiles["prompt"] + ", " + cat["prompt"]
    negative = profiles["negative_prompt"] + ", " + cat["negative_prompt"]
    return {
        "schema": 1,
        "description": prompt,
        "kind": cat.get("kind", "prop"),
        "stage": "generate",
        "references": [],
        "source": None,
        "notes": "Deterministic local fallback trial asset, style: " + profiles["style_id"],
        "inputs": {
            "preset": profiles["style_id"],
            "category": trial["category"],
            "asset_id": trial["asset_id"],
            "seed": trial["seed"],
            "prompt": prompt,
            "negative_prompt": negative,
            "target_sprite": trial["target_sprite"],
            "stack_commit": STACK_COMMIT,
            "max_faces": int(cat.get("max_faces", profiles["limits"]["max_faces_default"])),
            "target_height": float(cat["target_height"]),
            "max_texture": int(profiles["limits"]["max_texture"]),
        },
    }


def generate_trial(profiles: dict, trial: dict, *, force: bool,
                   timestamp: str) -> dict:
    category, asset_id = trial["category"], trial["asset_id"]
    if category not in profiles["categories"]:
        raise ValueError(f"Unknown category: {category}")
    cat = profiles["categories"][category]
    dest = RAW_ROOT / category / asset_id
    targets = [dest / name for name in
               ("brief.json", "model.glb", "albedo.png", "manifest.json")]
    if any(path.exists() for path in targets) and not force:
        raise FileExistsError(
            f"Staging asset exists: {dest} (use --force to replace it)")
    providers, provider = load_stack_providers()
    brief = brief_for(profiles, trial, cat)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="3dstack-stage-", dir=str(RAW_ROOT)) as tmp:
        tmp_dir = Path(tmp)
        brief_path = tmp_dir / "brief.json"
        brief_path.write_text(json.dumps(brief, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
        glb_path = tmp_dir / "model.glb"
        providers.run_local(provider, brief_path, glb_path, timeout=120)
        colors = [tuple(profiles["materials"][key]["color"])
                  for key in trial["materials"]]
        texture_path = tmp_dir / "albedo.png"
        write_png(texture_path, 128, 128, colors)
        source_info = {
            "brief": sha256_file(brief_path),
            "model": sha256_file(glb_path),
            "texture": sha256_file(texture_path),
        }
        manifest = {
            "schema": 1,
            "asset_id": asset_id,
            "category": category,
            "target_sprite": trial["target_sprite"],
            "kind": brief["kind"],
            "seed": trial["seed"],
            "prompt": brief["inputs"]["prompt"],
            "negative_prompt": brief["inputs"]["negative_prompt"],
            "preset": profiles["style_id"],
            "stack_commit": STACK_COMMIT,
            "stack_repo": "tools/3dmodelingstack",
            "timestamp": timestamp,
            "generator": "stack3d-local-procedural-pixel-bg-v1",
            "provider": provider.id,
            "license": provider.license,
            "notes": "Deterministic local procedural fallback provider; NOT TRELLIS.2 or TripoSR GPU inference.",
            "target_height": float(cat["target_height"]),
            "max_faces": int(cat.get("max_faces", profiles["limits"]["max_faces_default"])),
            "max_texture": int(profiles["limits"]["max_texture"]),
            "files": {
                "brief": "brief.json",
                "model": "model.glb",
                "texture": "albedo.png",
            },
            "texture": {"file": "albedo.png", "width": 128, "height": 128,
                        "format": "PNG"},
            "sha256": source_info,
        }
        (tmp_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        if dest.exists():
            if not force:
                raise FileExistsError(
                    f"Staging asset exists: {dest} (use --force to replace it)")
            shutil.rmtree(dest)
        shutil.move(str(tmp_dir), str(dest))
    return {"asset_id": asset_id, "category": category,
            "staging": str(dest.relative_to(ROOT)).replace("\\", "/"),
            "model_sha256": source_info["model"],
            "manifest": str((dest / "manifest.json").relative_to(ROOT)).replace("\\", "/")}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true",
                        help="replace existing staging files (otherwise refuse)")
    parser.add_argument("--timestamp", default=None,
                        help="fixed ISO timestamp for a reproducible manifest")
    parser.add_argument("--category", default=None,
                        help="generate only one category")
    args = parser.parse_args(argv)
    profiles = json.loads(PROFILES.read_text(encoding="utf-8"))
    if profiles.get("stack_commit") != STACK_COMMIT:
        print("ERROR: style profile stack_commit differs from vendored checkout",
              file=sys.stderr)
        return 2
    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    timestamp = build_timestamp(args.timestamp)
    results = []
    for trial in TRIALS:
        if args.category and trial["category"] != args.category:
            continue
        try:
            results.append(generate_trial(profiles, trial, force=args.force,
                                          timestamp=timestamp))
        except Exception as exc:
            print(f"ERROR: {trial['category']}/{trial['asset_id']}: {exc}",
                  file=sys.stderr)
            return 2
    print(json.dumps({"style_id": profiles["style_id"],
                      "stack_commit": STACK_COMMIT,
                      "generated": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
