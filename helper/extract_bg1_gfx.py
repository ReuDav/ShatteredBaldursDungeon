"""Read-only Baldur's Gate 1 / Enhanced Edition asset extraction pipeline.

Parses ``chitin.key`` and every BIF archive in the installed BG1:EE folder,
extracts the selected Infinity Engine resources into ``extracted_bg1_ee_gfx/``
and writes ``BG1_GFX_MANIFEST.md``.  The source installation is opened
read-only and is never modified.

Usage:
    python helper/extract_bg1_gfx.py                 # full extraction
    python helper/extract_bg1_gfx.py --dry-run       # parse and report only
    python helper/extract_bg1_gfx.py --source "C:/Program Files (x86)/Beamdog/Baldur's Gate - Enhanced Edition"
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_SOURCE = Path(
    r"C:\Program Files (x86)\Beamdog\Baldur's Gate - Enhanced Edition")

# Infinity Engine resource type IDs (IESDP / general.htm).
TYPE_BY_ID = {
    0x0001: "bmp", 0x0002: "mve", 0x0004: "wav", 0x0005: "wfx",
    0x0006: "plt", 0x0007: "bam?", 0x03E8: "bam", 0x03E9: "wed",
    0x03EA: "chu", 0x03EB: "tis", 0x03EC: "mos", 0x03ED: "itm",
    0x03EE: "spl", 0x03EF: "bcs", 0x03F0: "ids", 0x03F1: "cre",
    0x03F2: "are", 0x03F3: "dlg", 0x03F4: "2da", 0x03F5: "game",
    0x03F6: "stor", 0x03F7: "wmap", 0x03F8: "eff", 0x03F9: "vvc",
    0x03FA: "pro", 0x0400: "mus", 0x0C0C: "mus",
}
# Signatures for types that are stored under a non-standard numeric id.
MAGIC_TYPE = (
    (b"BAM ", "bam"), (b"BAMC", "bam"), (b"WED ", "wed"),
    (b"TIS ", "tis"), (b"TIS2", "tis"), (b"TISV", "tis"),
    (b"MOS ", "mos"), (b"MOSC", "mos"), (b"AREA", "are"),
    (b"2DA ", "2da"), (b"PVRZ", "pvrz"), (b"PLT ", "plt"),
    (b"RIFF", "wav"), (b"MUS ", "mus"), (b"CHUI", "chu"),
    (b"ITM ", "itm"), (b"SPL ", "spl"), (b"CRE ", "cre"),
    (b"DLG ", "dlg"), (b"STOR", "stor"), (b"WMAP", "wmap"),
    (b"GAME", "game"),
)
# Types we extract into the output folder (bounded, art + data + audio).
EXTRACT_TYPES = ("bam", "wed", "tis", "mos", "are", "2da", "plt", "pvrz",
                 "wav", "mus")
CAPTURE_TYPES = set(TYPE_BY_ID.values()) | {ext for _magic, ext in MAGIC_TYPE}


def parse_key(path: Path):
    """Parse chitin.key → (bif_entries, resources)."""
    data = path.read_bytes()
    if data[:4] != b"KEY ":
        raise ValueError(f"Not a chitin.key file: {path}")
    sig, ver, bif_count, res_count, bif_off, res_off = struct.unpack_from(
        "<4s4sIIII", data, 0)
    bifs = []
    for index in range(bif_count):
        length, name_off, name_len, location = struct.unpack_from(
            "<IIHH", data, bif_off + index * 12)
        raw_name = data[name_off:name_off + name_len]
        name = raw_name.split(b"\x00", 1)[0].decode("utf-8", "replace")
        bifs.append({"index": index, "name": name, "size": length,
                     "location": location})
    resources = []
    for index in range(res_count):
        raw_name, rtype, locator = struct.unpack_from(
            "<8sHI", data, res_off + index * 14)
        name = raw_name.split(b"\x00", 1)[0].decode("latin-1").lower()
        source = locator >> 20
        nonbif = bool(locator & 0x8000000)
        resources.append({
            "index": index, "name": name, "type_id": rtype,
            "type": TYPE_BY_ID.get(rtype, f"type_{rtype:04x}"),
            "locator": locator, "source": source,
            "bif_index": None if nonbif else source,
            "bif_locator": locator & 0x3FFF,
            "tileset_index": (locator >> 14) & 0x3F,
            "nonbif": nonbif,
        })
    return {"version": ver.decode("latin-1"), "bifs": bifs,
            "resources": resources}


def parse_bif(path: Path):
    """Parse a BIF V1 archive → {locator_low14: (offset, size, type_id)}."""
    with path.open("rb") as fh:
        head = fh.read(20)
        if head[:4] != b"BIFF":
            return {}
        sig, ver, file_count, tileset_count, entry_offset = struct.unpack(
            "<4s4sIII", head)
        entries = {}
        fh.seek(entry_offset)
        for _ in range(file_count):
            raw = fh.read(16)
            if len(raw) < 16:
                break
            locator, offset, size, rtype, _unknown = struct.unpack(
                "<IIIHH", raw)
            entries[locator & 0x3FFF] = (offset, size, rtype)
    return entries


def _bam_info(data: bytes) -> dict:
    info = {"format": data[:4].decode("latin-1", "replace")}
    if data[:4] in (b"BAM ", b"BAMC") and len(data) >= 20:
        if data[4:8] == b"V1  ":
            frames, cycles = struct.unpack_from("<HH", data, 8)
            info.update(frames=frames, cycles=cycles, version="V1")
        else:
            frames, cycles = struct.unpack_from("<II", data, 8)
            info.update(frames=frames, cycles=cycles,
                        version=data[4:8].decode("latin-1", "replace"))
    return info


def _tis_info(data: bytes) -> dict:
    info = {"format": data[:8].decode("latin-1", "replace").strip()}
    if data[:4] in (b"TIS ", b"TIS2") and len(data) >= 16:
        count, tile_size = struct.unpack_from("<II", data, 8)
        info.update(tiles=int(count), tile_size=int(tile_size))
        if len(data) >= 20:
            info["dimension"] = int(struct.unpack_from("<I", data, 16)[0])
    return info


def _mos_info(data: bytes) -> dict:
    info = {"format": data[:4].decode("latin-1", "replace").strip()}
    fields = struct.unpack_from("<4s4sII", data, 0) if len(data) >= 16 else None
    if fields and fields[0] in (b"MOS ", b"MOSC"):
        info.update(version=fields[1].decode("latin-1", "replace"),
                    blocks=int(fields[2]), data_offset=int(fields[3]))
    return info


def _wed_info(data: bytes) -> dict:
    if len(data) < 20:
        return {}
    sig, ver = struct.unpack_from("<4s4s", data, 0)
    info = {"format": sig.decode("latin-1", "replace"),
            "version": ver.decode("latin-1", "replace")}
    # WED V1.3 header (best effort, bounded to known fields).
    if sig == b"WED " and len(data) >= 0x24:
        try:
            info["doors"], info["regions"], info["tiles"] = struct.unpack_from(
                "<III", data, 0x0C)
        except struct.error:
            pass
    return info


def _are_info(data: bytes) -> dict:
    if len(data) < 16:
        return {}
    sig, ver = struct.unpack_from("<4s4s", data, 0)
    return {"format": sig.decode("latin-1", "replace"),
            "version": ver.decode("latin-1", "replace")}


def _pvrz_info(data: bytes) -> dict:
    info = {"format": "PVRZ"}
    if len(data) >= 12:
        try:
            info["version"] = hex(struct.unpack_from("<I", data, 4)[0])
        except struct.error:
            pass
    return info


def _2da_info(data: bytes) -> dict:
    text = data[:65536].decode("latin-1", "replace")
    lines = text.splitlines()
    header = lines[0].strip() if lines else ""
    columns = lines[1].split() if len(lines) > 1 else []
    rows = max(0, len(lines) - 2)
    return {"format": "2DA", "header": header[:80],
            "columns": len(columns), "rows": rows}


def _wav_info(data: bytes) -> dict:
    info = {"format": "WAV"}
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        info["bytes"] = len(data)
    return info


def parse_header(ext: str, data: bytes) -> dict:
    if ext == "bam":
        return _bam_info(data)
    if ext == "tis":
        return _tis_info(data)
    if ext == "mos":
        return _mos_info(data)
    if ext == "wed":
        return _wed_info(data)
    if ext == "are":
        return _are_info(data)
    if ext == "pvrz":
        return _pvrz_info(data)
    if ext == "2da":
        return _2da_info(data)
    if ext == "wav":
        return _wav_info(data)
    if ext == "plt":
        return {"format": data[:8].decode("latin-1", "replace").strip()}
    return {"format": data[:4].decode("latin-1", "replace")}


def parse_tlk(path: Path, out_dir: Path, limit: int | None = None) -> dict:
    """Parse dialog.tlk, write a UTF-8 string dump, return summary metadata."""
    data = path.read_bytes()
    if data[:4] != b"TLK ":
        raise ValueError(f"Not a TLK file: {path}")
    sig, ver, lang_id, count, str_off = struct.unpack_from("<4s4sHII", data, 0)
    out_strings = []
    parsed = 0
    total_chars = 0
    spoken = 0
    for index in range(count):
        if limit is not None and index >= limit:
            break
        base = 0x12 + index * 26
        if base + 26 > len(data):
            break
        flags, _sound, _vol, _pitch, offset, length = struct.unpack_from(
            "<H8sIIII", data, base)
        if offset + length <= len(data) and length < 4_000_000:
            text = data[offset:offset + length].decode("utf-8", "replace")
            text = text.replace("\r", " ").replace("\n", " ").strip()
            parsed += 1
            total_chars += len(text)
            if flags & 1:
                spoken += 1
            out_strings.append([index, text])
    out_dir.mkdir(parents=True, exist_ok=True)
    dump = out_dir / "strings_en_US.json"
    dump.write_text(json.dumps(out_strings, ensure_ascii=False),
                    encoding="utf-8")
    return {"file": str(path), "version": ver.decode("latin-1", "replace"),
            "language_id": int(lang_id), "entry_count": int(count),
            "parsed": parsed, "characters": total_chars,
            "spoken": spoken, "strings_json": str(dump.relative_to(
                dump.parents[2])) if len(dump.parents) >= 3 else dump.name}


def _fmt_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{size} B"


def run(source: Path, root: Path, dry_run: bool = False) -> dict:
    started = time.time()
    out_root = root / "extracted_bg1_ee_gfx"
    key_info = parse_key(source / "chitin.key")
    resources = key_info["resources"]
    bifs = key_info["bifs"]
    type_counts = Counter()
    type_bytes = Counter()
    for res in resources:
        type_counts[res["type"]] += 1
    # Open BIF indexes lazily: only BIFs that hold resources.
    bif_cache: dict[int, dict] = {}
    extracted_records = []
    extracted_bytes_by_type = Counter()
    extracted_counts = Counter()
    parse_errors = []
    skipped_types = Counter()
    header_stats = defaultdict(list)
    seen_paths: set[tuple[str, str]] = set()
    bif_dir = source / "data"
    by_bif = defaultdict(list)
    for res in resources:
        if res["nonbif"]:
            skipped_types["nonbif"] += 1
            continue
        by_bif[res["bif_index"]].append(res)

    def bif_path_for(index: int) -> Path:
        return source / bifs[index]["name"]

    def bif_entries(index: int):
        if index not in bif_cache:
            if index >= len(bifs):
                return {}
            path = bif_path_for(index)
            try:
                bif_cache[index] = parse_bif(path) if path.exists() else {}
            except Exception as exc:  # pragma: no cover - corrupt archive
                parse_errors.append(f"{path.name}: {exc}")
                bif_cache[index] = {}
        return bif_cache[index]

    for bif_index in sorted(by_bif):
        res_list = by_bif[bif_index]
        entries = bif_entries(bif_index)
        if not entries:
            continue
        bif_path = bif_path_for(bif_index)
        if not bif_path.exists():
            continue
        with bif_path.open("rb") as fh:
            for res in res_list:
                entry = entries.get(res["bif_locator"])
                if entry is None:
                    # Tileset entries use a different locator mask.
                    entry = entries.get(res["locator"] & 0x3FFF)
                if entry is None:
                    continue
                offset, size, rtype = entry
                res["bif_offset"] = offset
                res["size"] = size
                res["type_id"] = rtype
                res["type"] = TYPE_BY_ID.get(rtype, res["type"])
                type_bytes[res["type"]] += size
                if res["type"] not in EXTRACT_TYPES:
                    skipped_types[res["type"]] += 1
                    continue
                key = (res["type"], res["name"])
                if key in seen_paths:
                    skipped_types["duplicate"] += 1
                    continue
                seen_paths.add(key)
                fh.seek(offset)
                data = fh.read(size)
                ext = res["type"]
                # Magic fallback for odd resource IDs (PVRZ etc.).
                detected = ext
                for magic, magic_ext in MAGIC_TYPE:
                    if data.startswith(magic):
                        detected = magic_ext
                        break
                if detected != ext and detected in EXTRACT_TYPES:
                    res["type"] = detected
                    ext = detected
                    key = (ext, res["name"])
                    if key in seen_paths:
                        skipped_types["duplicate"] += 1
                        continue
                    seen_paths.add(key)
                res["extracted_type"] = ext
                header = {}
                try:
                    header = parse_header(ext, data[:65536])
                except Exception:  # pragma: no cover - defensive
                    header = {"format": "unknown"}
                rel = Path("extracted_bg1_ee_gfx") / ext / f"{res['name']}.{ext}"
                res["extracted_path"] = str(rel).replace("\\", "/")
                if not dry_run:
                    target = root / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                extracted_counts[ext] += 1
                extracted_bytes_by_type[ext] += size
                extracted_records.append({
                    "name": res["name"], "type": ext,
                    "type_id": rtype, "bif": bifs[bif_index]["name"],
                    "offset": offset, "size": size,
                    "path": str(rel).replace("\\", "/"),
                    **header,
                })
                if len(header_stats[ext]) < 3:
                    header_stats[ext].append({"name": res["name"], **header})
    # Loose PVRZ files in data/ are part of the EE tileset pipeline too.
    loose_pvrz = sorted(bif_dir.glob("*.PVRZ")) + sorted(bif_dir.glob("*.pvrz"))
    loose_records = []
    for path in loose_pvrz:
        rel = Path("extracted_bg1_ee_gfx") / "pvrz" / path.name
        if not dry_run:
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        loose_records.append({"name": path.stem.lower(), "type": "pvrz",
                              "size": path.stat().st_size,
                              "path": str(rel).replace("\\", "/"),
                              "source": "data/" + path.name})
        extracted_counts["pvrz"] += 1
        extracted_bytes_by_type["pvrz"] += path.stat().st_size

    # Language-specific dialog.tlk (read-only source, parsed to UTF-8 JSON).
    lang_dir = source / "lang" / "en_US"
    tlk_meta = None
    tlk_path = lang_dir / "dialog.tlk"
    tlk_out = out_root / "tlk"
    if tlk_path.exists():
        if dry_run:
            raw = tlk_path.read_bytes()
            sig, ver, lang_id, count, _off = struct.unpack_from(
                "<4s4sHII", raw, 0)
            tlk_meta = {"file": str(tlk_path),
                        "version": ver.decode("latin-1", "replace"),
                        "language_id": int(lang_id),
                        "entry_count": int(count), "parsed": None}
        else:
            tlk_meta = parse_tlk(tlk_path, tlk_out)

    # Audio: copy .mus and .ogg music files; index sound folders.
    audio_dir = out_root / "audio"
    music_files = []
    music_src = source / "music"
    copied_audio = 0
    copied_audio_bytes = 0
    if music_src.exists():
        for path in sorted(music_src.iterdir()):
            if path.is_file() and path.suffix.lower() in (".mus", ".ogg"):
                music_files.append(path.name)
                target = audio_dir / "music" / path.name
                if not dry_run:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
                    copied_audio += 1
                    copied_audio_bytes += path.stat().st_size
    sound_info = {}
    for sub in (lang_dir / "sounds", source / "lang" / "hu_HU" / "sounds"):
        if sub.exists():
            suffix = "en_US" if "en_US" in str(sub) else "hu_HU"
            files = [p for p in sub.rglob("*") if p.is_file()]
            sound_info[suffix] = {
                "files": len(files),
                "bytes": sum(p.stat().st_size for p in files),
                "extensions": dict(Counter(p.suffix.lower() or "(none)"
                                           for p in files)),
            }
    # Copy small .mus files are indexed; OGG narrated audio stays in compact
    # per-extension counts and is not duplicated unless present in music/.
    counts_by_ext = Counter()
    for record in extracted_records:
        counts_by_ext[record["type"]] += 1

    manifest = root / "BG1_GFX_MANIFEST.md"
    lines = [
        "# BG1:EE read-only graphics/audio extraction manifest",
        "",
        f"- Source (read-only): `{source}`",
        f"- Output: `extracted_bg1_ee_gfx/`",
        f"- Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Key version: `{key_info['version']}` · BIF archives: **{len(bifs)}** "
        f"· KEY resources: **{len(resources)}**",
        f"- Extraction mode: {'dry-run (index only)' if dry_run else 'full'}",
        "",
        "## Extracted resource types",
        "",
        "| Type | Files | Size | Notes |",
        "|---|---:|---:|---|",
    ]
    notes = {
        "bam": "Animation frames (BAM/BAMC header parsed)",
        "wed": "Area region/tile placement (WED header parsed)",
        "tis": "Tileset geometry (TIS header parsed)",
        "mos": "Minimap/GUI mosaic (MOS/MOSC header parsed)",
        "are": "Area/actor/container definitions (AREA header parsed)",
        "2da": "Data tables (columns/rows parsed)",
        "plt": "Paperdoll palettes",
        "pvrz": "EE tileset texture pages (BIF + loose data/*.PVRZ)",
        "wav": "Wave audio resources (RIFF/WAV)",
        "mus": "Music sequence files",
    }
    for ext in EXTRACT_TYPES:
        lines.append(
            f"| `{ext}` | {extracted_counts.get(ext, 0)} | "
            f"{_fmt_bytes(extracted_bytes_by_type.get(ext, 0))} | {notes.get(ext, '')} |")
    if tlk_meta:
        parsed_txt = (f"{tlk_meta['parsed']} parsed"
                      if tlk_meta.get("parsed") is not None else "dry-run")
        lines += [
            "", "## Dialog strings (`dialog.tlk`)", "",
            f"- File: `{tlk_meta['file']}` · version `{tlk_meta['version']}` "
            f"· language id {tlk_meta['language_id']}",
            f"- Entries: **{tlk_meta['entry_count']}** ({parsed_txt})",
        ]
        if tlk_meta.get("characters") is not None:
            lines.append(
                f"- Characters: {tlk_meta['characters']:,} · spoken entries: "
                f"{tlk_meta['spoken']} · dump: `{tlk_meta['strings_json']}`")
        else:
            lines.append("- Dump: `extracted_bg1_ee_gfx/tlk/strings_en_US.json`")
    lines += [
        "", "## Audio", "",
        f"- Music files copied (`music/*.mus`, `music/*.ogg`): "
        f"**{len(music_files) if dry_run else copied_audio}** "
        f"({_fmt_bytes(copied_audio_bytes if not dry_run else sum((music_src / n).stat().st_size for n in music_files))})",
    ]
    for suffix, info in sound_info.items():
        ext_txt = ", ".join(f"{k}: {v}" for k, v in sorted(
            info["extensions"].items()))
        lines.append(
            f"- `lang/{suffix}/sounds`: {info['files']} files, "
            f"{_fmt_bytes(info['bytes'])} ({ext_txt})")
    lines += [
        "- Loose `data/*.PVRZ` files extracted: "
        f"**{len(loose_records)}**",
        "", "## Key resource census (all types in chitin.key)", "",
        "| Type | Resources | Extracted |", "|---|---:|---:|",
    ]
    type_totals = Counter(r["type"] for r in resources)
    for rtype, count in sorted(type_totals.items(),
                               key=lambda row: (-row[1], row[0])):
        lines.append(f"| `{rtype}` | {count} | {counts_by_ext.get(rtype, 0)} |")
    lines += [
        "", "## Parser coverage",
        "",
        "- `chitin.key`: header, BIF table, filename table, 14-byte resource "
        "entries (resref, type, locator, BIF/locator/tileset masks).",
        "- BIF V1: header + 16-byte file entries (locator, offset, size, type).",
        "- `dialog.tlk`: header + 26-byte string table; strings decoded to "
        "`extracted_bg1_ee_gfx/tlk/strings_en_US.json`.",
        "- Header metadata parsed for BAM/BAMC, WED, TIS/TIS2, MOS/MOSC, ARE, "
        "2DA, PVRZ, WAV, PLT.",
        "- Audio: music `.mus`/`.ogg` copied; `lang/*/sounds` indexed by "
        "extension (WAV/OGG/ACM); WAV resources extracted from BIFs.",
    ]
    if header_stats:
        lines += ["", "## Sample parsed headers", ""]
        for ext in EXTRACT_TYPES:
            for sample in header_stats.get(ext, [])[:1]:
                lines.append(f"- `{ext}` `{sample['name']}`: `{sample}`")
    excluded = [f"`{k}`: {v}" for k, v in sorted(skipped_types.items())]
    lines += [
        "", "## Skipped / not extracted",
        "",
        "- Non-art/audio resource types (scripts, creatures, items, spells, "
        "dialogs, ids, etc.) stay referenced by KEY index only.",
        "- Uncompressed and compressed BAM/MOS raw bytes are extracted as-is; "
        "no fallback art is substituted.",
        ("- Skip counters: " + ", ".join(excluded) + ".") if excluded
        else "- Skip counters: none.",
    ]
    if parse_errors:
        lines += [f"- Parse warnings: {', '.join(parse_errors[:10])}"]
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not dry_run:
        out_root.mkdir(parents=True, exist_ok=True)
        index_path = out_root / "manifest_index.json"
        index_path.write_text(json.dumps({
            "source": str(source), "key_version": key_info["version"],
            "bifs": bifs, "extracted": extracted_records,
            "loose_pvrz": loose_records, "tlk": tlk_meta,
        }, ensure_ascii=False), encoding="utf-8")
    report = {
        "ok": True, "dry_run": dry_run, "resources": len(resources),
        "extracted_counts": dict(extracted_counts),
        "extracted_bytes": {k: int(v) for k, v in
                            extracted_bytes_by_type.items()},
        "type_totals": dict(type_totals), "tlk": tlk_meta,
        "loose_pvrz": len(loose_records), "manifest": str(manifest),
        "seconds": round(time.time() - started, 1),
    }
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    source = Path(args.source)
    if not (source / "chitin.key").exists():
        print(f"BG1:EE source not found: {source}")
        return 2
    report = run(source, root, dry_run=args.dry_run)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
