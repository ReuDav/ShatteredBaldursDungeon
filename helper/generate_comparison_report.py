#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shattered Baldurs' Dungeon vs Shattered Pixel Dungeon 3.3.8 - kulonbseg-riport
(fokuszban az RNG / veletlenszeruseg).

Beolvassa a sajat projekt Python forrasat es az SPD 3.3.8 Java forrasat,
majd egyetlen .md osszehasonlito riportot ir a docs/ mappaba.

Hasznalat:
    python helper/generate_comparison_report.py
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPD_SRC = Path(r"C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata")
DEFAULT_OUT = ROOT / "docs" / "SBD_VS_SPD_3.3.8_KULONBSEGEK_RNG_RIPORT.md"
CHAPTERS_DIR = ROOT / "docs" / "compare_report_chapters"

sys.path.insert(0, str(ROOT / "helper"))
import generate_own_source_report as own_mod  # noqa: E402
import generate_spd_source_report as spd_mod  # noqa: E402

SPD_JAVA_ROOTS = (
    "core/src/main/java/com/shatteredpixel/shatteredpixeldungeon",
    "SPD-classes/src/main/java/com/watabou",
)

OWN_PY_ROOTS = ("main.py", "game", "helper", "tests")


def read_lines(path: Path) -> list[str]:
    return own_mod.read_lines(path)


def read_text(path: Path) -> str:
    return own_mod.read_text(path)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def short_rel(rel: str) -> str:
    if rel.startswith(spd_mod.CORE_PKG_PREFIX):
        return rel[len(spd_mod.CORE_PKG_PREFIX):]
    return rel


class Comparator:
    def __init__(self, src_root: Path, spd_root: Path, out: Path):
        self.root = src_root
        self.spd = spd_root
        self.out = out
        self.rep = own_mod.Report(out)
        self.own_py: dict[str, own_mod.PyModule] = {}
        self.spd_java: dict[str, spd_mod.JavaFile] = {}
        self.chapters_text: list[str] = []

    # -- scanning -----------------------------------------------------------
    def scan(self):
        paths: list[Path] = []
        main_py = self.root / "main.py"
        if main_py.exists():
            paths.append(main_py)
        for grp in ("game", "helper", "tests"):
            base = self.root / grp
            if base.exists():
                for p in sorted(base.rglob("*.py")):
                    if "__pycache__" not in p.parts:
                        paths.append(p)
        for p in paths:
            rel = p.relative_to(self.root).as_posix()
            self.own_py[rel] = own_mod.PyModule(rel, p)

        for root_rel in SPD_JAVA_ROOTS:
            base = self.spd / root_rel
            if not base.exists():
                continue
            for p in sorted(base.rglob("*.java")):
                rel = p.relative_to(self.spd).as_posix()
                try:
                    self.spd_java[rel] = spd_mod.JavaFile(rel, p)
                except Exception as e:
                    print(f"[warn] java parse {rel}: {e}", file=sys.stderr)

    # -- quote helpers ------------------------------------------------------
    def quote_own_lines(self, rel: str, a: int, b: int, title: str | None = None):
        r = self.rep
        p = self.root / rel
        if not p.exists():
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        lines = read_lines(p)
        a = max(1, a)
        b = min(len(lines), b)
        if title:
            r.ln(f"*{title}* — `{rel}` {a}–{b}. sor")
            r.ln()
        r.fence("\n".join(f"{i:4d}| {lines[i-1]}" for i in range(a, b + 1)), "python")

    def quote_own_fn(self, rel: str, name: str, occ: int = 0, heading: str | None = None):
        r = self.rep
        m = self.own_py.get(rel)
        if m is None:
            p = self.root / rel
            if p.exists():
                m = own_mod.PyModule(rel, p)
                self.own_py[rel] = m
            else:
                r.ln(f"> *Hiányzó fájl: `{rel}`*")
                r.ln()
                return
        hits = [f for f in m.functions if f["name"] == name]
        if not hits:
            hits = [f for f in m.functions if f["qual"].endswith("." + name) or f["qual"] == name]
        if not hits:
            print(f"[warn] own fn not found: {rel} :: {name}", file=sys.stderr)
            r.ln(f"> *Nem található függvény: `{rel}` → `{name}`*")
            r.ln()
            return
        f = hits[min(occ, len(hits) - 1)]
        if heading:
            r.ln(f"**{heading}** — `{rel}` {f['line']}–{f['end_line']}. sor")
            r.ln()
        sig = ("async " if f["async"] else "") + f["name"] + f["args"]
        if f["returns"]:
            sig += " -> " + f["returns"]
        r.ln(f"`{own_mod.trunc(sig, 280)}`")
        r.ln()
        self.quote_own_lines(rel, f["line"], f["end_line"])

    def quote_spd_lines(self, rel: str, a: int, b: int, title: str | None = None):
        r = self.rep
        p = self.spd / rel
        if not p.exists():
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        lines = read_lines(p)
        a = max(1, a)
        b = min(len(lines), b)
        if title:
            r.ln(f"*{title}* — `{rel}` {a}–{b}. sor")
            r.ln()
        r.fence("\n".join(f"{i:4d}| {lines[i-1]}" for i in range(a, b + 1)), "java")

    def quote_spd_method(self, rel: str, name: str, occ: int = 0, heading: str | None = None):
        r = self.rep
        jf = self.spd_java.get(rel)
        if jf is None:
            p = self.spd / rel
            if p.exists():
                jf = spd_mod.JavaFile(rel, p)
                self.spd_java[rel] = jf
            else:
                r.ln(f"> *Hiányzó fájl: `{rel}`*")
                r.ln()
                return
        hits = [m for m in jf.methods if m["name"] == name]
        if not hits:
            print(f"[warn] spd method not found: {rel} :: {name}", file=sys.stderr)
            r.ln(f"> *Nem található metódus: `{rel}` → `{name}`*")
            r.ln()
            return
        m = hits[min(occ, len(hits) - 1)]
        if heading:
            r.ln(f"**{heading}** — `{rel}` {m['line']}–{m['end_line']}. sor")
            r.ln()
        sig = (m["ret"] + " " if m["ret"] else "") + f"{m['name']}({m['params']})"
        r.ln(f"`{re.sub(r'\\s+', ' ', sig).strip()}`")
        r.ln()
        self.quote_spd_lines(rel, m["line"], m["end_line"])

    def grep_own(self, rel: str, pattern: str, heading: str | None = None, max_hits: int = 300):
        r = self.rep
        p = self.root / rel
        if not p.exists():
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        rx = re.compile(pattern)
        lines = read_lines(p)
        hits = [(i + 1, l) for i, l in enumerate(lines) if rx.search(l)]
        if heading:
            r.ln(f"**{heading}** — `{rel}` ({len(hits)} találat)")
            r.ln()
        out = [f"{no:5d}| {l}" for no, l in hits[:max_hits]]
        if len(hits) > max_hits:
            out.append(f"... további {len(hits) - max_hits} találat elhagyva ...")
        r.fence("\n".join(out), "python")

    def grep_spd(self, rel: str, pattern: str, heading: str | None = None, max_hits: int = 300):
        r = self.rep
        p = self.spd / rel
        if not p.exists():
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        rx = re.compile(pattern)
        lines = read_lines(p)
        hits = [(i + 1, l) for i, l in enumerate(lines) if rx.search(l)]
        if heading:
            r.ln(f"**{heading}** — `{rel}` ({len(hits)} találat)")
            r.ln()
        out = [f"{no:5d}| {l}" for no, l in hits[:max_hits]]
        if len(hits) > max_hits:
            out.append(f"... további {len(hits) - max_hits} találat elhagyva ...")
        r.fence("\n".join(out), "java")

    # -- generated data ------------------------------------------------------
    def _own_data(self, name: str):
        if str(self.root) not in sys.path:
            sys.path.insert(0, str(self.root))
        import importlib
        return importlib.import_module(f"game.data.{name}")

    def ph_stats(self):
        r = self.rep
        own_mods = list(self.own_py.values())
        spd_java = list(self.spd_java.values())
        rows = [
            ["Python fájl", f"{len(own_mods)}", "–"],
            ["Python sor", f"{sum(m.n_lines for m in own_mods):,}", "–"],
            ["Python bájt", f"{sum(m.n_bytes for m in own_mods):,}", "–"],
            ["Java fájl", "–", f"{len(spd_java)}"],
            ["Java sor", "–", f"{sum(j.n_lines for j in spd_java):,}"],
            ["Java bájt", "–", f"{sum(j.n_bytes for j in spd_java):,}"],
            ["RNG-jellegű sor", f"{sum(len(m.rng_lines) for m in own_mods):,}", f"{sum(len(j.rng_lines) for j in spd_java):,}"],
        ]
        r.table(["Mutató", "Shattered Baldurs' Dungeon", "SPD 3.3.8 (core + SPD-classes)"], rows)
        prior = [
            ("docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md", "SPD 3.3.8 teljes forráskód-riport"),
            ("docs/SBD_TELJES_FORRASKOD_RIPORT.md", "Saját játék teljes forráskód-riport"),
        ]
        prows = []
        for rel, label in prior:
            p = self.root / rel
            if p.exists():
                prows.append([label, rel, f"{p.stat().st_size:,}", sha(p)[:32] + "…"])
        r.ln("A korábban elkészült riportok (ezekre a különbségvizsgálat is támaszkodik):")
        r.ln()
        r.table(["Riport", "Útvonal", "Bájt", "SHA-256 (első 32 hex)"], prows)

    def ph_rng_top(self):
        r = self.rep
        r.ln("**Saját játék — legtöbb RNG-jellegű sort tartalmazó fájlok:**")
        r.ln()
        rows = []
        for m in sorted(self.own_py.values(), key=lambda m: -len(m.rng_lines))[:30]:
            rows.append([m.rel, str(len(m.rng_lines)), str(m.n_lines)])
        r.table(["Fájl", "RNG-sor", "Összes sor"], rows)
        r.ln("**SPD 3.3.8 — legtöbb RNG-jellegű sort tartalmazó fájlok:**")
        r.ln()
        rows = []
        for j in sorted(self.spd_java.values(), key=lambda j: -len(j.rng_lines))[:30]:
            rows.append([short_rel(j.rel), str(len(j.rng_lines)), str(j.n_lines)])
        r.table(["Fájl", "RNG-sor", "Összes sor"], rows)

    def ph_own_rules(self):
        r = self.rep
        dr = self._own_data("items")
        r.ln("**Saját játék — tárgy-gazdasági és RNG-konstansok (kódból):**")
        r.ln()
        items = [
            ("MAX_UPGRADE", dr.MAX_UPGRADE),
            ("MAX_CURSE", dr.MAX_CURSE),
            ("CURSE_CHANCE", dr.CURSE_CHANCE),
            ("UPGRADE_CHANCES", dr.UPGRADE_CHANCES),
            ("PROFICIENCY_MAX", dr.PROFICIENCY_MAX),
            ("PROFICIENCY_LEVEL_STEPS", dr.PROFICIENCY_LEVEL_STEPS),
            ("PROFICIENCY_RANKS", dr.PROFICIENCY_RANKS),
            ("PROFICIENCY_NAMES", dr.PROFICIENCY_NAMES),
            ("POTION_SPAWN_WEIGHTS", dr.POTION_SPAWN_WEIGHTS),
            ("POTION_KEYS", dr.POTION_KEYS),
            ("SCROLL_KEYS", dr.SCROLL_KEYS),
            ("FOOD_KEYS", dr.FOOD_KEYS),
            ("THROWN_WEAPONS", dr.THROWN_WEAPONS),
            ("THROWABLE_POTIONS", dr.THROWABLE_POTIONS),
            ("ZONE_LOOT", dr.ZONE_LOOT),
            ("GEAR_POOLS", dr.GEAR_POOLS),
            ("GEAR_SYNERGIES", dr.GEAR_SYNERGIES),
            ("ENCHANTMENTS", dr.ENCHANTMENTS),
            ("STARTER_INVENTORY", dr.STARTER_INVENTORY),
        ]
        rows = [[k, own_mod.trunc(repr(v), 900)] for k, v in items if v is not None]
        r.table(["Konstans / tábla", "Érték (repr)"], rows)

    def ph_own_bestiary_table(self):
        r = self.rep
        b = self._own_data("bestiary")
        first = next(iter(b.TEMPLATES.values()))
        fields = [f.name for f in dataclasses.fields(first)]
        rows = [[k] + [str(getattr(t, f, "")) for f in fields] for k, t in b.TEMPLATES.items()]
        r.table(["Kulcs"] + fields, rows)
        r.ln("**Ellenség XP (`ENEMY_XP`) — nincs szorzó, fix érték; a Yog-Dzewa nem szerepel a táblában (0 XP):**")
        r.ln()
        r.table(["Ellenség", "XP"], [[k, str(v)] for k, v in b.ENEMY_XP.items()])
        rv = getattr(b, "RARE_VARIANTS", {})
        if rv:
            firstv = next(iter(rv.values()))
            fields = [f.name for f in dataclasses.fields(firstv)]
            r.ln("**Ritka változatok (`RARE_VARIANTS`, alap esély 2% = `maybe_rare_variant(chance=0.02)`):**")
            r.ln()
            r.table(["Alap", "Név", "Szín", "HP-szorzó", "Kocka", "Fix drop"],
                    [[k, v.name, str(v.color), str(v.hp_mult), str(v.dice), v.drop] for k, v in rv.items()])

    def ph_own_zones(self):
        r = self.rep
        z = self._own_data("zones")
        rows = []
        for zc in z.ZONES:
            rows.append([zc.key, zc.name, f"{zc.start_floor}–{zc.end_floor}", str(zc.room_count),
                         ", ".join(f"{k}:{w}" for k, w in zc.monsters), ", ".join(zc.traps)])
        r.table(["Zóna", "Név", "Szintek", "Szobák", "Szörnyek (súly)", "Csapdák"], rows)
        r.ln(f"`BOSS_FLOORS = {z.BOSS_FLOORS}`")
        r.ln()

    def ph_own_traps(self):
        r = self.rep
        tr = self._own_data("traps")
        rows = []
        for k, t in tr.TRAP_TYPES.items():
            rows.append([k, getattr(t, "name", ""), getattr(t, "dice", ""), getattr(t, "save_dc", ""),
                         getattr(t, "damage_type", ""), getattr(t, "status_key", ""),
                         getattr(t, "min_depth", ""), getattr(t, "weight", ""), getattr(t, "trend", ""),
                         getattr(t, "effect", "")])
        r.table(["Kulcs", "Név", "Kocka", "DC", "Sebzéstípus", "Státusz", "min_depth", "Súly", "Trend", "Hatás"], rows)

    def ph_spd_rng_files(self):
        r = self.rep
        files = [
            ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java", "SPD szörnyforgatókönyv"),
            ("SPD-classes/src/main/java/com/watabou/utils/Random.java", "SPD RNG-mag"),
            ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Succubus.java", "SPD Succubus"),
            ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Piranha.java", "SPD Piranha"),
        ]
        r.ln("**SPD 3.3.8 — kulcsfájlok (teljes forrás a III. kötetben, itt a különbség szempontjából releváns fájlok):**")
        r.ln()
        r.table(["Fájl", "Szerep"], [[a, b] for a, b in files])

    # -- RNG audit appendices ------------------------------------------------
    def write_rng_audit(self, title: str, entries, is_spd: bool):
        r = self.rep
        r.mark(title)
        r.heading(2, title)
        r.ln("Minden fájl minden olyan sora, amely véletlenhívásra, esélyre, súlyra, kockadobásra, kritikusra, "
             "dropra vagy spawnra utal. A találatokat `>>` jelöli; 2 sor előzetes és 2 sor utólagos kontextus látszik.")
        r.ln()
        total_files = 0
        total_hits = 0
        for rel in sorted(entries):
            raw, hit_lines = entries[rel]
            if not hit_lines:
                continue
            total_files += 1
            total_hits += len(hit_lines)
            shown_rel = short_rel(rel) if is_spd else rel
            r.ln(f"#### RNG-audit: `{shown_rel}` ({len(hit_lines)} találat)")
            r.ln()
            intervals: list[tuple[int, int]] = []
            for no in hit_lines:
                a = max(1, no - 2)
                b = min(len(raw), no + 2)
                if intervals and a <= intervals[-1][1] + 1:
                    intervals[-1] = (intervals[-1][0], max(intervals[-1][1], b))
                else:
                    intervals.append((a, b))
            out = []
            for a, b in intervals:
                if len(out) > 260:
                    out.append("... további találatok elhagyva ebben a fájlban ...")
                    break
                out.append(f"--- {a}–{b}. sor ---")
                for no in range(a, b + 1):
                    marker = ">>" if no in hit_lines else "  "
                    out.append(f"{no:5d} {marker} {raw[no - 1].rstrip()}")
            r.fence("\n".join(out), "java" if is_spd else "python")
        r.ln(f"**Összesítés:** {total_files} fájl, {total_hits:,} találat.")
        r.ln()

    # -- placeholders --------------------------------------------------------
    def get_placeholder(self, name: str) -> str:
        n = name.strip()
        if n == "stats":
            self.ph_stats()
            return ""
        if n == "rng_top":
            self.ph_rng_top()
            return ""
        if n == "own_rules":
            self.ph_own_rules()
            return ""
        if n == "own_bestiary_table":
            self.ph_own_bestiary_table()
            return ""
        if n == "own_zones":
            self.ph_own_zones()
            return ""
        if n == "own_traps":
            self.ph_own_traps()
            return ""
        if n == "spd_rng_files":
            self.ph_spd_rng_files()
            return ""
        if n == "own_rng_audit":
            entries = {rel: (m.raw, [no for no, _ in m.rng_lines]) for rel, m in self.own_py.items()}
            self.write_rng_audit("Függelék A — Saját játék teljes RNG-auditja", entries, False)
            return ""
        if n == "spd_rng_audit":
            entries = {rel: (j.raw, [no for no, _ in j.rng_lines]) for rel, j in self.spd_java.items()}
            self.write_rng_audit("Függelék B — SPD 3.3.8 teljes RNG-auditja (core + SPD-classes)", entries, True)
            return ""
        return f"<!-- ismeretlen placeholder: {n} -->"

    # -- chapters ------------------------------------------------------------
    def write_chapters(self):
        r = self.rep
        if not CHAPTERS_DIR.exists():
            print(f"[warn] missing chapters dir: {CHAPTERS_DIR}", file=sys.stderr)
            return
        for p in sorted(CHAPTERS_DIR.glob("*.md")):
            text = read_text(p)
            lines = text.split("\n")
            buf: list[str] = []

            def flush():
                nonlocal buf
                if buf:
                    r.ln("\n".join(buf))
                    buf = []

            for line in lines:
                hm = re.match(r"^(#{2,3}) (.+)$", line)
                if hm:
                    flush()
                    title = hm.group(2).strip()
                    if len(hm.group(1)) == 2:
                        r.mark(title)
                    r.heading(len(hm.group(1)), title)
                    continue
                m = re.match(r"^\s*\{\{(GEN|OWN|SPD|LINES|SPDLINES|GREP|SPDGREP):(.+?)\}\}\s*$", line)
                if not m:
                    buf.append(line)
                    continue
                flush()
                kind, arg = m.group(1), m.group(2)
                try:
                    if kind == "GEN":
                        out = self.get_placeholder(arg)
                        if out:
                            r.ln(out)
                    elif kind == "OWN":
                        parts = arg.split(":")
                        self.quote_own_fn(parts[0].strip(), parts[1].strip(), int(parts[2]) if len(parts) > 2 else 0)
                    elif kind == "SPD":
                        parts = arg.split(":")
                        self.quote_spd_method(parts[0].strip(), parts[1].strip(), int(parts[2]) if len(parts) > 2 else 0)
                    elif kind == "LINES":
                        parts = arg.split(":")
                        self.quote_own_lines(parts[0].strip(), int(parts[1]), int(parts[2]))
                    elif kind == "SPDLINES":
                        parts = arg.split(":")
                        self.quote_spd_lines(parts[0].strip(), int(parts[1]), int(parts[2]))
                    elif kind == "GREP":
                        parts = arg.split(":", 1)
                        self.grep_own(parts[0].strip(), parts[1])
                    elif kind == "SPDGREP":
                        parts = arg.split(":", 1)
                        self.grep_spd(parts[0].strip(), parts[1])
                except Exception as e:
                    print(f"[warn] placeholder failed {line.strip()}: {e}", file=sys.stderr)
                    r.ln(f"> *Hiba a(z) `{line.strip()}` feldolgozásakor: {e}*")
                    r.ln()
            flush()

    # -- main ----------------------------------------------------------------
    def build(self):
        t0 = time.time()
        print("[1/4] Forrasok bejarasa...")
        self.scan()
        print(f"      sajat python: {len(self.own_py)}, SPD java: {len(self.spd_java)}")
        r = self.rep
        r.mark("Kezdet (fejléc + TOC)")
        self.write_chapters()
        # appendices are emitted by placeholders in chapters (own_rng_audit, spd_rng_audit)
        body_end = r.size
        r.mark("Vége")
        r.close()

        print("[2/4] Fejléc és tartalomjegyzék")
        header_path = self.out.with_suffix(".head.tmp")
        body_path = self.out
        tmp_path = self.out.with_suffix(".body.tmp")
        with header_path.open("w", encoding="utf-8", newline="\n") as hf:
            def hw(s=""):
                hf.write(s + "\n")

            hw("# Shattered Baldurs' Dungeon vs. Shattered Pixel Dungeon 3.3.8 — Különbségek és RNG-összehasonlító riport")
            hw()
            hw("**Készült:** 2026-12-15  ")
            hw(f"**Saját játék gyökere:** `{self.root}`  ")
            hw(f"**SPD 3.3.8 forrásmappa:** `{self.spd}`  ")
            hw(f"**Kimeneti fájl:** `{self.out}`  ")
            hw("**Repository:** `https://github.com/ReuDav/ShatteredBaldursDungeon`  ")
            hw("**Jelleg:** statikus, kódszintű összehasonlító riport, kiemelt fókusszal a véletlenszerűségre (RNG)")
            hw()
            hw("> Ez a harmadik riport a Shattered Baldurs' Dungeon és a Shattered Pixel Dungeon 3.3.8 közötti ")
            hw("> különbségeket rendszerezi. Minden állítás a két forrásfa tényleges kódjából származik ")
            hw("> (`game/**`, `helper/**`, `tests/**`, illetve `core/src/main/java/**`, `SPD-classes/src/main/java/**`), ")
            hw("> valamint a korábban elkészült két nagy forráskód-riportból. A fő hangsúly az RNG-n van: ")
            hw("> esélyek, százalékok, súlyozások, dobások, szorzók, véletlen spawn/loot/események. ")
            hw("> A forrásfájlokban semmilyen módosítás nem történt, és nem készült git commit. ")
            hw("> Generátor: `helper/generate_comparison_report.py`.")
            hw()
            hw("## Riporttérkép és méretbeli bontás")
            hw()
            sections = r.sections
            hw("| Szakasz | Körülbelüli tartalom (bájt) |")
            hw("| --- | --- |")
            for i in range(len(sections) - 1):
                name, start = sections[i]
                end = sections[i + 1][1]
                hw(f"| {name} | {end - start:,} |")
            hw(f"| **Teljes tartalom (fejléc nélkül)** | **{body_end:,}** |")
            hw()
            hw("## Tartalomjegyzék")
            hw()
            for level, title, anchor in r.toc:
                indent = "  " * max(0, level - 1)
                hw(f"{indent}- [{title}](#{anchor})")
            hw()
            hw("---")
            hw()

        print("[3/4] Végső fájl összefűzése")
        with tmp_path.open("wb") as out_f, header_path.open("rb") as hf, body_path.open("rb") as bf:
            while True:
                chunk = hf.read(1 << 20)
                if not chunk:
                    break
                out_f.write(chunk)
            while True:
                chunk = bf.read(1 << 20)
                if not chunk:
                    break
                out_f.write(chunk)
        tmp_path.replace(body_path)
        header_path.unlink(missing_ok=True)
        size = body_path.stat().st_size
        print(f"[4/4] Kész: {body_path}")
        print(f"      Méret: {size:,} bájt = {size / 1_000_000:.2f} MB = {size / 1048576:.2f} MiB, futás: {time.time() - t0:.1f} s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spd", default=str(SPD_SRC))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    spd = Path(args.spd)
    if not spd.exists():
        print(f"[error] SPD forrásmappa nem található: {spd}", file=sys.stderr)
        sys.exit(2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Comparator(ROOT, spd, out).build()


if __name__ == "__main__":
    main()
