#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Teljes forraskod-jelentes generator a Shattered Pixel Dungeon 3.3.8 forrasbol.

Hasznalat:
    python helper/generate_spd_source_report.py
    python helper/generate_spd_source_report.py --src "C:/.../shattered-pixel-dungeon-3.3.8 masolata" --out docs/...

A script NEM modosit semmit a forrasmappaban, csak olvassa, es egyetlen .md fajlt ir.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = Path(r"C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata")
DEFAULT_OUT = ROOT / "docs" / "SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md"
CHAPTERS_DIR = ROOT / "docs" / "spd_3.3.8_report_chapters"

JAVA_ROOTS = [
    "core/src/main/java",
    "SPD-classes/src/main/java",
    "services",
    "android",
    "desktop",
    "ios",
]

CORE_PKG_PREFIX = "core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/"

LANG_SUFFIX_RE = re.compile(r"_([a-z]{2}(?:-[a-z]+)?)\.properties$", re.IGNORECASE)

RNG_RE = re.compile(
    r"Random\.|Math\.random|\bchance\b|\bChance\b|\bchances\b|\bprobability\b|"
    r"\bprobabilities\b|\bprob\b|\bprobs\b|\bprobabilistic\b|\bweights?\b|"
    r"\bWeighted\b|\bweighted\b|\bspawnWeight\b|\bmobSpawnWeight\b|\brobabilistic\b"
)

FACT_PATTERNS = {
    "mobs": re.compile(
        r"\bHT\b|\bHP\b|\bXP\b|minDamage|maxDamage|damageRoll|damage\s*\(|loot\s*\(|"
        r"\bstate\s*=|\balignment\s*=|\bresist\b|\bimmun\w*|spawn\w*|maxLvl|"
        r"attackSkill|defenseSkill|\brange\b|\bspeed\b|\bflying\b|\bBOSS\b|\bMINIBOSS\b|"
        r"properties\(\)|createMob|MobSpawner|bestiary|spawningWeight"
    ),
    "rooms": re.compile(
        r"minWidth|maxWidth|minHeight|maxHeight|sizeFactor|setSizeCat|Random\.|"
        r"chance|prob\b|probs\b|chances\b|spawn\w*|place\w*|\.set\(|paint\(|"
        r"createItems|createMobs|createEntrance|createExit|secret|connect\w*|"
        r"minConnections|maxConnections|maxPrefabSize|SIZE|WIDTH|HEIGHT|"
        r"min\w+\s*=|max\w+\s*="
    ),
    "levels": re.compile(
        r"WIDTH|HEIGHT|width|height|Random\.|chance|prob|spawn|trap|seed|feeling|"
        r"Feeling|createMobs|createItems|mobLimit|respawn|transition|painter|builder|"
        r"new .*Room|roomEntrance|roomExit|shopOnLevel|bossLevel|depth"
    ),
    "items": re.compile(
        r"\btier\b|\bmin\b|\bmax\b|\bDLY\b|\bAC\b|\bSTR\b|\bbase\b|damage|upgrade|"
        r"charges|uses|duration|\blevel\b|\bspan\b|price|value|weight|Random\.|"
        r"chance|prob|curse|cursed|quantity|effect|TXT_"
    ),
    "hero": re.compile(
        r"attackSkill|defenseSkill|damageRoll|\bHT\b|\bHP\b|Talent|subClass|"
        r"HeroClass|HeroSubClass|ability|Ability|level|lvl|exp\b|XP\b|Random\."
    ),
}

TEXT_EXTS = {
    ".java", ".properties", ".md", ".txt", ".json", ".xml", ".gradle", ".fxml",
    ".gradle.kts", ".html", ".css", ".js", ".yml", ".yaml", ".sh", ".bat",
}


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_lines(path: Path) -> list[str]:
    return read_text(path).split("\n")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def esc_cell(value) -> str:
    s = str(value)
    s = s.replace("\\", "\\\\").replace("|", "\\|")
    s = s.replace("\r", " ").replace("\n", "<br>")
    return s


def slugify(title: str) -> str:
    t = title.strip().lower()
    t = re.sub(r"[^\w\s\-]", "", t, flags=re.UNICODE)
    t = re.sub(r"\s+", "-", t)
    t = re.sub(r"-+", "-", t).strip("-")
    return t or "section"


def strip_java(lines: list[str]) -> list[str]:
    """Remove comments and string/char literal contents (keeps line count)."""
    out: list[str] = []
    in_block = False
    for line in lines:
        res: list[str] = []
        i = 0
        n = len(line)
        instr = None
        while i < n:
            c = line[i]
            if in_block:
                if c == "*" and i + 1 < n and line[i + 1] == "/":
                    in_block = False
                    i += 2
                else:
                    i += 1
                continue
            if instr:
                if c == "\\":
                    i += 2
                    continue
                if c == instr:
                    instr = None
                    res.append(c)
                i += 1
                continue
            if c == '"':
                instr = '"'
                res.append('"')
                i += 1
                continue
            if c == "'":
                instr = "'"
                res.append("'")
                i += 1
                continue
            if c == "/" and i + 1 < n and line[i + 1] == "/":
                break
            if c == "/" and i + 1 < n and line[i + 1] == "*":
                in_block = True
                i += 2
                continue
            res.append(c)
            i += 1
        out.append("".join(res))
    return out


# ---------------------------------------------------------------------------
# Java light-weight structural parser
# ---------------------------------------------------------------------------

MOD_WORDS = (
    "public", "protected", "private", "static", "final", "abstract", "synchronized",
    "native", "default", "strictfp", "transient", "volatile", "sealed",
)
MODS = r"(?:(?:" + "|".join(MOD_WORDS) + r")\s+)*"

TYPE_RE = re.compile(
    r"^\s*(?P<anns>(?:@\w+(?:\([^)]*\))?\s*)*)"
    r"(?P<mods>(?:(?:" + "|".join(MOD_WORDS) + r")\s+)*)"
    r"(?P<kind>class|interface|enum|record|@interface)\s+"
    r"(?P<name>[A-Za-z_]\w*)"
    r"(?P<tail>[^{;]*)"
)

METHOD_RE = re.compile(
    r"^\s*" + MODS +
    r"(?:<[^>]+>\s*)?"
    r"(?P<ret>[A-Za-z_][\w.$]*(?:<[^;{}()]*>)?(?:\[\])*(?:\s*\.\s*[A-Za-z_][\w.$]*)*)\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*"
    r"\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)\s*"
    r"(?:throws\s+[\w.,\s]+)?\s*(?P<end>[{;])\s*$"
)

CTOR_RE = re.compile(
    r"^\s*" + MODS +
    r"(?P<name>[A-Z]\w*)\s*"
    r"\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)\s*"
    r"(?:throws\s+[\w.,\s]+)?\s*(?P<end>[{;])\s*$"
)

FIELD_RE = re.compile(
    r"^\s*(?P<mods>(?:(?:" + "|".join(MOD_WORDS) + r")\s+)*)"
    r"(?P<type>[A-Za-z_][\w.$]*(?:\s*<.*>)?(?:\[\])*)\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*"
    r"(?:=\s*(?P<value>.*?))?\s*;\s*$"
)

RESERVED_NAMES = {
    "if", "else", "for", "while", "switch", "case", "catch", "try", "do", "return",
    "new", "throw", "throws", "synchronized", "assert", "break", "continue", "import",
    "package", "class", "interface", "enum", "record", "instanceof", "super", "this",
}

ENUM_HEAD_RE = re.compile(
    r"^\s*(?:(?:" + "|".join(MOD_WORDS) + r")\s+)*enum\s+([A-Za-z_]\w*)"
)


def find_block_end(stripped: list[str], start: int) -> int:
    depth = 0
    started = False
    for i in range(start, len(stripped)):
        line = stripped[i]
        for ch in line:
            if ch == "{":
                depth += 1
                started = True
            elif ch == "}":
                depth -= 1
        if started and depth <= 0:
            return i
        if not started and ";" in line:
            return i
    return len(stripped) - 1


class JavaFile:
    def __init__(self, rel: str, path: Path):
        self.rel = rel
        self.path = path
        self.raw = read_lines(path)
        self.text = "\n".join(self.raw)
        self.stripped = strip_java(self.raw)
        self.n_lines = len(self.raw)
        self.n_bytes = path.stat().st_size
        self.sha = sha256_file(path)
        self.package = ""
        self.imports: list[str] = []
        self.types: list[dict] = []
        self.methods: list[dict] = []
        self.fields: list[dict] = []
        self.enums: dict[str, list[str]] = {}
        self.rng_lines: list[tuple[int, str]] = []
        self._parse()

    def _parse(self):
        raw = self.raw
        st = self.stripped
        for idx, line in enumerate(st):
            m = re.match(r"^\s*package\s+([\w.]+)\s*;", line)
            if m:
                self.package = m.group(1)
            m = re.match(r"^\s*import\s+(?:static\s+)?([\w.*]+)\s*;", line)
            if m:
                self.imports.append(m.group(1))

        for idx, line in enumerate(st):
            m = TYPE_RE.match(line)
            if not m:
                continue
            name = m.group("name")
            if name in RESERVED_NAMES:
                continue
            kind = m.group("kind")
            tail = (m.group("tail") or "").strip()
            tail = tail.split("{")[0].strip()
            ann = (m.group("anns") or "").strip()
            if not ann and idx > 0 and raw[idx - 1].strip().startswith("@"):
                ann = raw[idx - 1].strip()
            self.types.append({
                "line": idx + 1,
                "kind": kind,
                "name": name,
                "mods": (m.group("mods") or "").strip(),
                "tail": tail,
                "ann": ann,
            })

        type_names = {t["name"] for t in self.types}
        method_ranges: list[tuple[int, int]] = []
        for idx, line in enumerate(st):
            s = line.strip()
            if not s or s.startswith("@") or "(" not in s:
                continue
            if not (s.endswith("{") or s.endswith(";")):
                continue
            first = re.match(r"^([A-Za-z_]\w*)", s)
            if first and first.group(1) in RESERVED_NAMES:
                continue
            if s.startswith("new ") or "->" in s or s.startswith("return "):
                continue
            m = METHOD_RE.match(line)
            if m and m.group("name") not in RESERVED_NAMES and m.group("ret") not in RESERVED_NAMES:
                end_line = find_block_end(st, idx)
                self.methods.append({
                    "line": idx + 1,
                    "end_line": end_line + 1,
                    "ret": m.group("ret").strip(),
                    "name": m.group("name"),
                    "params": m.group("params").strip(),
                    "mods": "",
                    "kind": "method",
                    "abstract": s.endswith(";"),
                })
                method_ranges.append((idx, end_line))
                continue
            m = CTOR_RE.match(line)
            if m and m.group("name") in type_names:
                end_line = find_block_end(st, idx)
                self.methods.append({
                    "line": idx + 1,
                    "end_line": end_line + 1,
                    "ret": "",
                    "name": m.group("name"),
                    "params": m.group("params").strip(),
                    "mods": "",
                    "kind": "constructor",
                    "abstract": s.endswith(";"),
                })
                method_ranges.append((idx, end_line))

        def inside_method(idx: int) -> bool:
            for a, b in method_ranges:
                if a <= idx <= b:
                    return True
            return False

        for idx, line in enumerate(st):
            if inside_method(idx):
                continue
            s = line.strip()
            if not s or s.startswith("@") or s.startswith("import ") or s.startswith("package "):
                continue
            m = FIELD_RE.match(line)
            if not m:
                continue
            name = m.group("name")
            if name in RESERVED_NAMES:
                continue
            mods = (m.group("mods") or "").strip()
            value = (m.group("value") or "").strip()
            if "(" in mods or "(" in m.group("type"):
                continue
            self.fields.append({
                "line": idx + 1,
                "mods": mods,
                "type": m.group("type").strip(),
                "name": name,
                "value": value,
            })

        # enum constants
        i = 0
        while i < len(st):
            m = ENUM_HEAD_RE.match(st[i])
            if not m:
                i += 1
                continue
            ename = m.group(1)
            constants: list[str] = []
            buf = ""
            j = i
            while j < len(st):
                seg = st[j]
                if j == i:
                    pos = seg.find("{")
                    seg = seg[pos + 1:] if pos != -1 else ""
                if ";" in seg:
                    buf += " " + seg.split(";")[0]
                    break
                buf += " " + seg
                j += 1
            depth = 0
            cur = ""
            for ch in buf:
                if ch in "([<":
                    depth += 1
                elif ch in ")]>":
                    depth -= 1
                if ch == "," and depth <= 0:
                    constants.append(cur.strip())
                    cur = ""
                else:
                    cur += ch
            if cur.strip():
                constants.append(cur.strip())
            cleaned = []
            for c in constants:
                c = re.sub(r"\s+", " ", c).strip()
                if c and re.match(r"^[A-Za-z_]\w*", c):
                    cleaned.append(c)
            if cleaned:
                self.enums[ename] = cleaned
            i = max(j, i + 1)

        for idx, line in enumerate(raw):
            if RNG_RE.search(line):
                self.rng_lines.append((idx + 1, line))


# ---------------------------------------------------------------------------
# Properties parser
# ---------------------------------------------------------------------------

def parse_properties(text: str) -> tuple[list[tuple[str, str, int]], int]:
    entries: list[tuple[str, str, int]] = []
    lines = text.split("\n")
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        start_line = i + 1
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("!"):
            i += 1
            continue
        buf = line
        while buf.endswith("\\") and i + 1 < n:
            buf = buf[:-1]
            i += 1
            buf += lines[i].lstrip()
        i += 1
        key = ""
        value = ""
        j = 0
        while j < len(buf):
            c = buf[j]
            if c == "\\" and j + 1 < len(buf):
                key += buf[j:j + 2]
                j += 2
                continue
            if c in "=:":
                value = buf[j + 1:]
                break
            if c in " \t":
                rest = buf[j:].lstrip()
                if rest.startswith("=") or rest.startswith(":"):
                    value = rest[1:]
                else:
                    value = rest
                break
            key += c
            j += 1
        entries.append((key.strip(), value.strip(), start_line))
    return entries, len(lines)


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------

class Report:
    def __init__(self, path: Path):
        self.path = path
        self.f = path.open("w", encoding="utf-8", newline="\n")
        self.size = 0
        self.anchors: set[str] = set()
        self.toc: list[tuple[int, str, str]] = []
        self.sections: list[tuple[str, int]] = []

    def w(self, s: str = ""):
        self.f.write(s)
        self.size += len(s)

    def ln(self, s: str = ""):
        self.w(s + "\n")

    def mark(self, name: str):
        self.sections.append((name, self.size))

    def heading(self, level: int, title: str, toc: bool = True):
        a = slugify(title)
        base = a
        k = 1
        while a in self.anchors:
            a = f"{base}-{k}"
            k += 1
        self.anchors.add(a)
        self.ln("#" * level + " " + title)
        self.ln()
        if toc and level <= 3:
            self.toc.append((level, title, a))

    def fence(self, text: str, lang: str = ""):
        runs = re.findall(r"`+", text)
        longest = max((len(r) for r in runs), default=0)
        f = "`" * max(3, longest + 1)
        self.ln(f + lang)
        self.ln(text.rstrip("\n"))
        self.ln(f)
        self.ln()

    def table(self, headers: list[str], rows: list[list[str]]):
        self.ln("| " + " | ".join(headers) + " |")
        self.ln("| " + " | ".join(["---"] * len(headers)) + " |")
        for row in rows:
            self.ln("| " + " | ".join(esc_cell(c) for c in row) + " |")
        self.ln()

    def close(self):
        self.f.close()


# ---------------------------------------------------------------------------
# Generator class
# ---------------------------------------------------------------------------

class Generator:
    def __init__(self, src: Path, out: Path):
        self.src = src
        self.out = out
        self.rep = Report(out)
        self.all_files: list[dict] = []
        self.java_files: list[JavaFile] = []
        self.java_by_rel: dict[str, JavaFile] = {}
        self.stats: dict = {}

    # -- scanning -----------------------------------------------------------
    def scan(self):
        files = []
        for dirpath, dirnames, filenames in os.walk(self.src):
            dirnames.sort()
            for fn in sorted(filenames):
                p = Path(dirpath) / fn
                rel = p.relative_to(self.src).as_posix()
                files.append({"path": p, "rel": rel, "size": p.stat().st_size})
        files.sort(key=lambda x: x["rel"])
        self.all_files = files
        for fi in files:
            rel = fi["rel"]
            if rel.endswith(".java") and any(rel.startswith(r + "/") or rel.startswith(r) for r in JAVA_ROOTS):
                try:
                    jf = JavaFile(rel, fi["path"])
                    self.java_files.append(jf)
                    self.java_by_rel[rel] = jf
                except Exception as e:  # keep going on odd files
                    print(f"[warn] java parse failed: {rel}: {e}", file=sys.stderr)

    # -- helpers for source quoting -----------------------------------------
    def file_lines(self, rel: str) -> list[str]:
        return read_lines(self.src / rel)

    def quote_lines(self, rel: str, start: int, end: int, title: str | None = None, lang: str = "java"):
        r = self.rep
        lines = self.file_lines(rel)
        start = max(1, start)
        end = min(len(lines), end)
        if title:
            r.ln(f"*{title}* — `{rel}` {start}–{end}. sor")
            r.ln()
        self.rep.fence("\n".join(lines[start - 1:end]), lang)

    def quote_method(self, rel: str, name: str, occurrence: int = 0, heading: str | None = None):
        r = self.rep
        jf = self.java_by_rel.get(rel)
        if jf is None:
            if not (self.src / rel).exists():
                r.ln(f"> *Hiányzó hivatkozás: `{rel}`*")
                r.ln()
                return
            jf = JavaFile(rel, self.src / rel)
        hits = [m for m in jf.methods if m["name"] == name]
        if not hits:
            hits = [m for m in jf.methods if m["name"].lower() == name.lower()]
        if not hits:
            r.ln(f"> *Nem található metódus: `{rel}` → `{name}`*")
            r.ln()
            return
        m = hits[min(occurrence, len(hits) - 1)]
        sig = f"{m['ret'] + ' ' if m['ret'] else ''}{m['name']}({m['params']})"
        if heading:
            r.ln(f"**{heading}** — `{rel}` {m['line']}–{m['end_line']}. sor")
            r.ln()
        sig_clean = re.sub(r"\s+", " ", sig).strip()
        r.ln(f"`{sig_clean}`")
        r.ln()
        self.quote_lines(rel, m["line"], m["end_line"])

    def grep_lines(self, rel: str, pattern: str, heading: str | None = None, max_hits: int = 400):
        r = self.rep
        p = self.src / rel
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
        out = []
        for no, l in hits[:max_hits]:
            out.append(f"{no:5d}| {l}")
        if len(hits) > max_hits:
            out.append(f"... további {len(hits) - max_hits} találat elhagyva ...")
        r.fence("\n".join(out), "java")

    # -- catalog builders ---------------------------------------------------
    def mob_files(self):
        pre = CORE_PKG_PREFIX + "actors/mobs/"
        return [j for j in self.java_files if j.rel.startswith(pre)]

    def room_files(self):
        pre = CORE_PKG_PREFIX + "levels/rooms/"
        return [j for j in self.java_files if j.rel.startswith(pre)]

    def level_files(self):
        pre = CORE_PKG_PREFIX + "levels/"
        return [j for j in self.java_files if j.rel.startswith(pre) and "/rooms/" not in j.rel]

    def item_files(self):
        pre = CORE_PKG_PREFIX + "items/"
        return [j for j in self.java_files if j.rel.startswith(pre)]

    def hero_files(self):
        pre = CORE_PKG_PREFIX + "actors/hero/"
        return [j for j in self.java_files if j.rel.startswith(pre)]

    def class_short(self, jf: JavaFile) -> str:
        if jf.types:
            return jf.types[0]["name"]
        return Path(jf.rel).stem

    def super_of(self, jf: JavaFile) -> str:
        for t in jf.types:
            tail = t.get("tail", "")
            if tail:
                return tail.strip()
        return ""

    def find_fact_lines(self, jf: JavaFile, key: str) -> list[tuple[int, str]]:
        rx = FACT_PATTERNS[key]
        out = []
        for idx, line in enumerate(jf.raw):
            if rx.search(line):
                out.append((idx + 1, line.rstrip()))
        return out

    def gen_facts(self, key: str, files: list[JavaFile], max_lines: int = 45):
        r = self.rep
        for jf in files:
            facts = self.find_fact_lines(jf, key)
            r.ln(f"##### `{jf.rel}`")
            r.ln()
            if not facts:
                r.ln("*Nincs kiemelt sora ebben a fájlban.*")
                r.ln()
                continue
            r.ln(f"Kiemelt sorok: {len(facts)} (megjelenítve legfeljebb {max_lines}).")
            r.ln()
            shown = facts[:max_lines]
            body = "\n".join(f"{no:5d}| {line}" for no, line in shown)
            if len(facts) > max_lines:
                body += f"\n... további {len(facts) - max_lines} kiemelt sor a teljes listában ..."
            r.fence(body, "java")

    def gen_catalog(self, files: list[JavaFile], base_prefix: str, extra_cols: list[tuple[str, str]]):
        r = self.rep
        rows = []
        for jf in files:
            rel_short = jf.rel[len(base_prefix):] if jf.rel.startswith(base_prefix) else jf.rel
            folder = rel_short.rsplit("/", 1)[0] if "/" in rel_short else "."
            row = [folder, self.class_short(jf), self.super_of(jf), str(jf.n_lines)]
            for _, key in extra_cols:
                facts = self.find_fact_lines(jf, key)
                snippet = "; ".join(f"L{no}: {line.strip()}" for no, line in facts[:6])
                row.append(snippet[:420])
            rows.append(row)
        headers = ["Mappa", "Osztály", "Ős / interfészek", "Sorok"] + [h for h, _ in extra_cols]
        r.table(headers, rows)

    # -- placeholders -------------------------------------------------------
    def get_placeholder(self, name: str) -> str:
        r = self.rep
        if name == "inventory_summary":
            return self.ph_inventory_summary()
        if name == "mob_catalog":
            self.gen_catalog(self.mob_files(), CORE_PKG_PREFIX + "actors/mobs/", [("HT/XP/sebzés/drop kulcsminták", "mobs")])
            return ""
        if name == "room_catalog":
            self.gen_catalog(self.room_files(), CORE_PKG_PREFIX + "levels/rooms/", [("Méret/kapcsolat kulcsminták", "rooms")])
            return ""
        if name == "level_catalog":
            self.gen_catalog(self.level_files(), CORE_PKG_PREFIX + "levels/", [("Szint kulcsminták", "levels")])
            return ""
        if name == "item_catalog":
            self.gen_catalog(self.item_files(), CORE_PKG_PREFIX + "items/", [("Tárgy-kulcsminták", "items")])
            return ""
        if name == "hero_catalog":
            self.gen_catalog(self.hero_files(), CORE_PKG_PREFIX + "actors/hero/", [("Hős-kulcsminták", "hero")])
            return ""
        if name == "mob_facts":
            self.gen_facts("mobs", self.mob_files())
            return ""
        if name == "room_facts":
            self.gen_facts("rooms", self.room_files())
            return ""
        if name == "level_facts":
            self.gen_facts("levels", self.level_files())
            return ""
        if name == "item_facts":
            self.gen_facts("items", self.item_files(), max_lines=30)
            return ""
        if name == "hero_facts":
            self.gen_facts("hero", self.hero_files(), max_lines=40)
            return ""
        if name == "rng_top_files":
            return self.ph_rng_top_files()
        if name == "spawn_rotation":
            rel = CORE_PKG_PREFIX + "actors/mobs/MobSpawner.java"
            self.grep_lines(rel, r"case |return new ArrayList|RARE_ALTS|altChance|Random\.Float|add\(|random\(\)", "MobSpawner teljes spawn-forgatókönyv")
            return ""
        if name == "generator_core":
            rel = CORE_PKG_PREFIX + "items/Generator.java"
            lines = self.file_lines(rel)
            start = next(i for i, l in enumerate(lines, 1) if "public enum Category" in l)
            end = next(i for i, l in enumerate(lines, 1) if "floorSetTierProbs" in l)
            self.quote_lines(rel, start, end - 1, "Item-kategóriák súlytáblái (Category enum és static blokk)")
            self.quote_lines(rel, end, min(len(lines), end + 10), "floorSetTierProbs tier-esély tábla")
            self.quote_method(rel, "fullReset", 0, "Deck-rendszer inicializálás")
            self.quote_method(rel, "random", 0, "Fő tárgygenerálás")
            self.quote_method(rel, "randomUsingDefaults", 0, "Alapértelmezett súlyokkal generálás")
            self.quote_method(rel, "randomArmor", 1, "Páncél generálás (floorSet)")
            self.quote_method(rel, "randomWeapon", 3, "Fegyver generálás (floorSet, useDefaults)")
            return ""
        if name == "chasm_refs":
            self.ph_chasm_refs()
            return ""
        if name == "buff_list":
            self.ph_buff_list()
            return ""
        if name == "colors_stats":
            return self.ph_source_stats()
        return f"<!-- ismeretlen placeholder: {name} -->"

    def ph_inventory_summary(self) -> str:
        r = self.rep
        rows = [
            ["Összes bejárt fájl", f"{len(self.all_files):,}"],
            ["Összes bájt (forrásfa)", f"{sum(f['size'] for f in self.all_files):,}"],
            ["Java fájl", f"{len(self.java_files):,}"],
            ["Java sorok", f"{sum(j.n_lines for j in self.java_files):,}"],
            ["Java bájtok", f"{sum(j.n_bytes for j in self.java_files):,}"],
        ]
        cats: dict[str, list[int]] = {}
        for f in self.all_files:
            top = f["rel"].split("/")[0]
            ext = f["rel"].rsplit(".", 1)[-1].lower() if "." in Path(f["rel"]).name else "(nincs)"
            k = f"{top} .{ext}"
            c = cats.setdefault(k, [0, 0])
            c[0] += 1
            c[1] += f["size"]
        r.table(["Mutató", "Érték"], rows)
        top_rows = sorted(cats.items(), key=lambda kv: -kv[1][1])[:25]
        r.ln("Legnagyobb fájltípus-csoportok (darab, bájt):")
        r.ln()
        r.table(["Csoport", "Darab", "Bájt"], [[k, str(v[0]), f"{v[1]:,}"] for k, v in top_rows])
        return ""

    def ph_source_stats(self) -> str:
        r = self.rep
        groups: dict[str, list[int]] = {}
        for j in self.java_files:
            rel = j.rel
            if rel.startswith(CORE_PKG_PREFIX):
                sub = rel[len(CORE_PKG_PREFIX):]
                g = "core/" + (sub.split("/")[0] if "/" in sub else "(gyökér)")
            else:
                g = rel.split("/")[0]
            c = groups.setdefault(g, [0, 0, 0])
            c[0] += 1
            c[1] += j.n_lines
            c[2] += j.n_bytes
        rows = sorted(groups.items(), key=lambda kv: -kv[1][2])
        r.table(["Csoport", "Java fájl", "Sor", "Bájt"],
                [[k, str(v[0]), f"{v[1]:,}", f"{v[2]:,}"] for k, v in rows])
        return ""

    def ph_rng_top_files(self) -> str:
        r = self.rep
        ranked = sorted(self.java_files, key=lambda j: -len(j.rng_lines))
        total = sum(len(j.rng_lines) for j in self.java_files)
        r.ln(f"Összes RNG-jellegű sor a Java-forrásban: **{total:,}**.")
        r.ln()
        rows = []
        for j in ranked[:60]:
            rows.append([j.rel[len(CORE_PKG_PREFIX):] if j.rel.startswith(CORE_PKG_PREFIX) else j.rel,
                         str(len(j.rng_lines)), str(j.n_lines)])
        r.table(["Fájl", "RNG-sor", "Összes sor"], rows)
        return ""

    def ph_buff_list(self):
        pre = CORE_PKG_PREFIX + "actors/buffs/"
        files = [j for j in self.java_files if j.rel.startswith(pre)]
        rows = []
        for jf in files:
            rel = jf.rel[len(pre):]
            rows.append([rel, self.class_short(jf), self.super_of(jf), str(jf.n_lines), str(len(jf.rng_lines))])
        r = self.rep
        r.ln(f"Buff- és állapotosztályok (`actors/buffs/`): **{len(files)}** fájl.")
        r.ln()
        r.table(["Fájl", "Osztály", "Ős", "Sorok", "RNG-sor"], rows)

    def ph_chasm_refs(self):
        rx = re.compile(r"CHASM|Chasm|chasm")
        rows = []
        for j in self.java_files:
            hits = [(i + 1, l.strip()) for i, l in enumerate(j.raw) if rx.search(l)]
            if hits:
                rel = j.rel[len(CORE_PKG_PREFIX):] if j.rel.startswith(CORE_PKG_PREFIX) else j.rel
                rows.append((len(hits), rel, j.rel, hits))
        rows.sort(key=lambda x: (-x[0], x[1]))
        r = self.rep
        r.ln(f"Összes fájl, amely szakadékra hivatkozik: **{len(rows)}**. Az alábbi lista fájlonként mutatja a találatokat.")
        r.ln()
        r.table(["Fájl", "Találat", "Sorok (első 8)"],
                [[rel, str(cnt), "; ".join(f"L{no}: {t[:120]}" for no, t in hits[:8])]
                 for cnt, rel, _, hits in rows])

    # -- Volume III: per-file documentation ---------------------------------
    def volume3_group_key(self, jf: JavaFile) -> str:
        rel = jf.rel
        if rel.startswith(CORE_PKG_PREFIX):
            sub = rel[len(CORE_PKG_PREFIX):]
            if "/" in sub:
                return "core/" + sub.split("/")[0]
            return "core/(gyökér csomag)"
        if rel.startswith("core/src/main/java/"):
            return "core/" + rel[len("core/src/main/java/"):].rsplit("/", 1)[0]
        if rel.startswith("SPD-classes/src/main/java/"):
            sub = rel[len("SPD-classes/src/main/java/"):]
            parts = sub.split("/")
            return "SPD-classes/" + "/".join(parts[:3])
        return rel.split("/")[0] + " (egyéb)"

    def write_file_doc(self, jf: JavaFile):
        r = self.rep
        r.heading(4, f"Fájl: `{jf.rel}`", toc=False)
        rel_short = jf.rel[len(CORE_PKG_PREFIX):] if jf.rel.startswith(CORE_PKG_PREFIX) else jf.rel
        types_txt = ", ".join(f"{t['kind']} {t['name']}" for t in jf.types) or "–"
        bullet = [
            f"- **Fájl:** `{jf.rel}`",
            f"- **Méret:** {jf.n_bytes:,} bájt, {jf.n_lines:,} sor",
            f"- **SHA-256:** `{jf.sha}`",
            f"- **Csomag:** `{jf.package or '–'}`",
            f"- **Deklarált típusok:** {types_txt}",
            f"- **Importok:** {len(jf.imports)}",
            f"- **RNG-jellegű sorok:** {len(jf.rng_lines)}",
            f"- **Mezők/konstansok:** {len(jf.fields)}",
            f"- **Metódusok/konstruktorok:** {len(jf.methods)}",
        ]
        for b in bullet:
            r.ln(b)
        r.ln()

        if jf.types:
            r.ln("**Típusdeklarációk**")
            r.ln()
            r.table(["Sor", "Típus", "Név", "Módosítók", "Ős/interfészek", "Annotációk"],
                    [[str(t["line"]), t["kind"], t["name"], t["mods"], t["tail"], t["ann"] or "–"]
                     for t in jf.types])

        if jf.enums:
            r.ln("**Enum-konstansok**")
            r.ln()
            for ename, consts in jf.enums.items():
                r.ln(f"- `{ename}` ({len(consts)}): " + "; ".join(f"`{c}`" for c in consts[:150]) +
                     (" ..." if len(consts) > 150 else ""))
            r.ln()

        if jf.fields:
            r.ln("**Mezők és konstansok**")
            r.ln()
            r.table(["Sor", "Név", "Típus", "Módosítók", "Kezdőérték"],
                    [[str(f["line"]), f["name"], f["type"], f["mods"] or "–", f["value"] or "–"]
                     for f in jf.fields])

        if jf.methods:
            r.ln("**Metódusok és konstruktorok**")
            r.ln()
            fixed = []
            for m in jf.methods:
                fixed.append([
                    f"{m['line']}–{m['end_line']}",
                    "konstruktor" if m["kind"] == "constructor" else m["ret"],
                    m["name"],
                    m["params"],
                    "absztrakt" if m["abstract"] else "implementált",
                ])
            r.table(["Sorok", "Visszatérés", "Név", "Paraméterek", "Jelleg"], fixed)

        if jf.rng_lines:
            r.ln("**RNG-jellegű sorok ebben a fájlban**")
            r.ln()
            r.fence("\n".join(f"{no:5d}| {line.rstrip()}" for no, line in jf.rng_lines), "java")

        r.ln("**Teljes forráskód (sorszámozva)**")
        r.ln()
        body = "\n".join(f"{i:4d}| {line}" for i, line in enumerate(jf.raw, 1))
        r.fence(body, "java")

    def write_volume3(self):
        r = self.rep
        r.mark("III. kötet: fájlonkénti forráskód-dokumentáció")
        r.heading(2, "III. kötet — Teljes fájlonkénti forráskód-dokumentáció")
        r.ln("Ez a kötet a forrásfa **minden** `.java` fájlját külön alfejezetben dokumentálja. "
             "Minden fájlnál megtalálható: alapmetaadatok (méret, sor, SHA-256, csomag), a deklarált típusok, "
             "az enum-konstansok, a mezők/konstansok táblázata, a metódusok és konstruktorok listája "
             "(sorintervallummal), az RNG-jellegű sorok, valamint a **teljes, sorszámozott forráskód**. "
             "A fájlok csomag/csoport szerint rendezve következnek.")
        r.ln()
        r.table(["Csoport", "Java fájl", "Sor", "Bájt"],
                self._group_rows())
        r.mark("III. kötet: fájlfejezetek")
        groups: dict[str, list[JavaFile]] = {}
        for jf in self.java_files:
            groups.setdefault(self.volume3_group_key(jf), []).append(jf)
        order = sorted(groups.keys(), key=lambda g: (0 if g.startswith("core/") else 1, g))
        idx = 0
        for g in order:
            files = sorted(groups[g], key=lambda j: j.rel)
            idx += 1
            r.heading(3, f"III.{idx} csoport: {g} ({len(files)} fájl)")
            for jf in files:
                self.write_file_doc(jf)

    def _group_rows(self):
        groups: dict[str, list[int]] = {}
        for jf in self.java_files:
            g = self.volume3_group_key(jf)
            c = groups.setdefault(g, [0, 0, 0])
            c[0] += 1
            c[1] += jf.n_lines
            c[2] += jf.n_bytes
        rows = []
        for g in sorted(groups, key=lambda g: (0 if g.startswith("core/") else 1, g)):
            c = groups[g]
            rows.append([g, str(c[0]), f"{c[1]:,}", f"{c[2]:,}"])
        return rows

    # -- Volume IV: appendices ----------------------------------------------
    def write_appendix_rng(self):
        r = self.rep
        r.mark("IV/A függelék: RNG-audit")
        r.heading(2, "IV/A függelék — Teljes RNG-audit (minden véletlenhívás és esély-kifejezés)")
        r.ln("A lista minden Java-fájlt bejár, és minden olyan sort kiír 2 sor előzetes és 2 sor utólagos "
             "kontextussal, amely `Random.*` hívást, esélyre/valószínűségre/súlyra utaló azonosítót "
             "(`chance`, `prob`, `weight`, `spawnWeight` stb.) tartalmaz. A találatokat `>>` jelöli. "
             "A sorok száma a fájl elején látható.")
        r.ln()
        total_files = 0
        total_hits = 0
        for jf in self.java_files:
            if not jf.rng_lines:
                continue
            total_files += 1
            total_hits += len(jf.rng_lines)
            rel = jf.rel
            r.ln(f"#### RNG-audit: `{rel}` ({len(jf.rng_lines)} találat)")
            r.ln()
            raw = jf.raw
            hit_lines = {no for no, _ in jf.rng_lines}
            intervals = []
            for no, _ in jf.rng_lines:
                a = max(1, no - 2)
                b = min(len(raw), no + 2)
                if intervals and a <= intervals[-1][1] + 1:
                    intervals[-1] = (intervals[-1][0], max(intervals[-1][1], b))
                else:
                    intervals.append((a, b))
            out = []
            for a, b in intervals:
                if len(out) > 220:
                    out.append(f"... további találatok elhagyva ebben a fájlban ...")
                    break
                out.append(f"--- {a}–{b}. sor ---")
                for no in range(a, b + 1):
                    marker = ">>" if no in hit_lines else "  "
                    out.append(f"{no:5d} {marker} {raw[no - 1].rstrip()}")
            r.fence("\n".join(out), "java")
        r.ln(f"**RNG-audit összesítés:** {total_files} fájl, {total_hits:,} találat.")
        r.ln()

    def write_appendix_constants(self):
        r = self.rep
        r.mark("IV/B függelék: konstans- és enum-jegyzék")
        r.heading(2, "IV/B függelék — Konstans- és enum-jegyzék")
        r.ln("Minden `static` és/vagy `final` mező (konstans), valamint az enum-konstansok fájlonként, "
             "a forrásban szereplő kezdőértékkel.")
        r.ln()
        rows_total = 0
        for jf in self.java_files:
            consts = [f for f in jf.fields if "static" in f["mods"] or "final" in f["mods"]]
            if not consts and not jf.enums:
                continue
            rel = jf.rel
            r.ln(f"#### Konstansok: `{rel}` ({len(consts)} mező, {len(jf.enums)} enum)")
            r.ln()
            if consts:
                r.table(["Sor", "Név", "Típus", "Módosítók", "Érték"],
                        [[str(f["line"]), f["name"], f["type"], f["mods"] or "–", f["value"] or "–"]
                         for f in consts])
                rows_total += len(consts)
            for ename, consts_e in jf.enums.items():
                r.ln(f"- enum `{ename}`: " + "; ".join(f"`{c}`" for c in consts_e))
                r.ln()
        r.ln(f"**Összes konstans-mező ebben a függelékben:** {rows_total:,}.")
        r.ln()

    def write_appendix_messages_en(self):
        r = self.rep
        r.mark("IV/C függelék: angol szövegkulcs-katalógus")
        r.heading(2, "IV/C függelék — Angol szövegkulcs-katalógus (minden `*_TXT` és felirat)")
        r.ln("A `core/src/main/assets/messages/**` alatti angol (nyelvi utótag nélküli) `.properties` fájlok "
             "teljes kulcs–érték katalógusa. Ezek a szövegek adják a játék minden látható szövegét "
             "(tárgyleírások, ellenségleírások, üzenetek, napló).")
        r.ln()
        base = self.src / "core/src/main/assets/messages"
        files = sorted(p for p in base.rglob("*.properties") if not LANG_SUFFIX_RE.search(p.name))
        total_keys = 0
        for p in files:
            rel = p.relative_to(self.src).as_posix()
            text = read_text(p)
            entries, nlines = parse_properties(text)
            total_keys += len(entries)
            r.heading(3, f"Angol szövegek: `{rel}` ({len(entries)} kulcs)")
            rows = []
            for k, v, _ in entries:
                rows.append([k, v])
            r.table(["Kulcs", "Érték"], rows)
        r.ln(f"**Angol kulcsok összesen:** {total_keys:,} ({len(files)} fájl).")
        r.ln()
    def write_appendix_messages_all(self):
        r = self.rep
        r.mark("IV/D függelék: teljes nyelvi erőforrás-tár (minden nyelv)")
        r.heading(2, "IV/D függelék — Teljes nyelvi erőforrás-tár (a forrás minden `.properties` szövegfájlja)")
        r.ln("Ez a függelék a forrásfa **összes** nyelvi erőforrás-fájlját betű szerint közli: az angol "
             "alapnyelvet és annak minden fordítását (nyelvi utótag szerint), minden üzenetkategóriában. "
             "A fájlok fejléce tartalmazza a nyelvet, a kulcsok számát, a sorok számát, a bájtméretet és "
             "a SHA-256 hash-t. A tartalom változtatás nélkül, `properties` kódblokkban jelenik meg.")
        r.ln()
        base = self.src / "core/src/main/assets"
        files = sorted(base.rglob("*.properties"))
        lang_stats: dict[str, list[int]] = {}
        for p in files:
            m = LANG_SUFFIX_RE.search(p.name)
            lang = m.group(1) if m else "en"
            c = lang_stats.setdefault(lang, [0, 0])
            c[0] += 1
            c[1] += p.stat().st_size
        r.heading(3, "Nyelvi áttekintő")
        r.table(["Nyelv", "Fájlok", "Bájt"], [[k, str(v[0]), f"{v[1]:,}"]
                                               for k, v in sorted(lang_stats.items(), key=lambda kv: -kv[1][1])])
        for p in files:
            rel = p.relative_to(self.src).as_posix()
            raw = p.read_bytes()
            text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
            entries, nlines = parse_properties(text)
            m = LANG_SUFFIX_RE.search(p.name)
            lang = m.group(1) if m else "en"
            r.ln(f"#### Nyelvi fájl: `{rel}`")
            r.ln()
            r.ln(f"- Nyelv: `{lang}`")
            r.ln(f"- Bájt: {len(raw):,}")
            r.ln(f"- Sor: {nlines:,}")
            r.ln(f"- Kulcs: {len(entries):,}")
            r.ln(f"- SHA-256: `{hashlib.sha256(raw).hexdigest()}`")
            r.ln()
            r.fence(text.rstrip("\n"), "properties")

    def write_appendix_assets(self):
        r = self.rep
        r.mark("IV/E függelék: eszközkatalógus")
        r.heading(2, "IV/E függelék — Eszköz- és erőforrás-katalógus")
        r.ln("A `core/src/main/assets` alatti nem szöveges erőforrások (képek, hangok, betűtípusok, atlaszok) "
             "valamint a szöveges erőforrások összesített jegyzéke.")

        base = self.src / "core/src/main/assets"
        all_assets = sorted(p for p in base.rglob("*") if p.is_file())
        by_ext: dict[str, list[int]] = {}
        rows = []
        for p in all_assets:
            rel = p.relative_to(base).as_posix()
            ext = p.suffix.lower().lstrip(".") or "(nincs)"
            c = by_ext.setdefault(ext, [0, 0])
            c[0] += 1
            c[1] += p.stat().st_size
            if ext not in ("properties",):
                rows.append([rel, ext, str(p.stat().st_size)])
        r.heading(3, "Erőforrás-összesítő kiterjesztés szerint")
        r.table(["Kiterjesztés", "Darab", "Bájt"],
                [[k, str(v[0]), f"{v[1]:,}"] for k, v in sorted(by_ext.items(), key=lambda kv: -kv[1][1])])
        r.heading(3, f"Nem szöveges erőforrások ({len(rows)} fájl)")
        r.table(["Útvonal (assets/)", "Típus", "Bájt"], rows)

    def write_appendix_inventory(self):
        r = self.rep
        r.mark("IV/F függelék: teljes fájljegyzék és hash-ek")
        r.heading(2, "IV/F függelék — Teljes fájljegyzék (minden bejárt forrásfájl, méret, sor, SHA-256)")
        r.ln(f"A bejárt forrásfa összes fájlja: **{len(self.all_files):,}**. A sorok száma csak a szöveges "
             "fájloknál értelmezett (a bináris fájloknál `–`).")
        r.ln()
        rows = []
        total_bytes = 0
        for i, fi in enumerate(self.all_files, 1):
            p: Path = fi["path"]
            total_bytes += fi["size"]
            sha = sha256_file(p)
            ext = p.suffix.lower()
            if ext in TEXT_EXTS or p.name in ("LICENSE.txt", "gradlew", "gradlew.bat", "settings.gradle", "build.gradle", "gradle.properties"):
                try:
                    nlines = len(read_lines(p))
                    ls = str(nlines)
                except Exception:
                    ls = "–"
            else:
                ls = "–"
            rows.append([str(i), fi["rel"], str(fi["size"]), ls, sha])
        r.table(["#", "Útvonal", "Bájt", "Sor", "SHA-256"], rows)
        r.ln(f"**Összes bájt:** {total_bytes:,} ({total_bytes / 1048576:.2f} MiB)")
        r.ln()

    def write_appendix_typemap(self):
        r = self.rep
        r.mark("IV/G függelék: osztálytérkép és függőségi top-lista")
        r.heading(2, "IV/G függelék — Osztálytérkép, csomagtérkép és függőségi top-lista")
        r.ln("Minden Java-fájl: teljes osztálynév (FQCN), típus(ok), ős/interfészek, fájl, sorok, importok száma.")
        r.ln()
        rows = []
        for jf in self.java_files:
            if jf.types:
                for t in jf.types:
                    fqcn = (jf.package + "." if jf.package else "") + t["name"]
                    rows.append([fqcn, t["kind"], t["tail"] or "–", jf.rel, str(jf.n_lines), str(len(jf.imports))])
            else:
                rows.append([Path(jf.rel).stem, "–", "–", jf.rel, str(jf.n_lines), str(len(jf.imports))])
        rows.sort(key=lambda x: x[0])
        r.table(["FQCN", "Típus", "Ős/interfészek", "Fájl", "Sor", "Import"], rows)

        counts: dict[str, int] = {}
        for jf in self.java_files:
            for imp in set(jf.imports):
                counts[imp] = counts.get(imp, 0) + 1
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:80]
        r.heading(3, "Legtöbbet importált típusok (top 80)")
        r.table(["Importált típus", "Hányszor importálva"], [[k, str(v)] for k, v in top])

        pkg_counts: dict[str, list[int]] = {}
        for jf in self.java_files:
            c = pkg_counts.setdefault(jf.package or "(névtelen)", [0, 0])
            c[0] += 1
            c[1] += jf.n_lines
        r.heading(3, "Csomagtérkép")
        r.table(["Csomag", "Fájl", "Sor"],
                [[k, str(v[0]), f"{v[1]:,}"] for k, v in sorted(pkg_counts.items(), key=lambda kv: -kv[1][0])])

    # -- chapter rendering --------------------------------------------------
    def write_chapters(self):
        r = self.rep
        if not CHAPTERS_DIR.exists():
            print(f"[warn] chapters dir missing: {CHAPTERS_DIR}", file=sys.stderr)
            return
        files = sorted(CHAPTERS_DIR.glob("*.md"))
        for p in files:
            text = read_text(p)
            lines = text.split("\n")
            buf: list[str] = []
            for line in lines:
                hm = re.match(r"^(#{2,3}) (.+)$", line)
                if hm:
                    if buf:
                        r.ln("\n".join(buf))
                        buf = []
                    title = hm.group(2).strip()
                    if len(hm.group(1)) == 2:
                        r.mark(title)
                    r.heading(len(hm.group(1)), title)
                    continue
                m = re.match(r"^\s*\{\{(GEN|METHOD|LINES|GREP|QUOTE):(.+?)\}\}\s*$", line)
                if not m:
                    buf.append(line)
                    continue
                if buf:
                    r.ln("\n".join(buf))
                    buf = []
                kind, arg = m.group(1), m.group(2)
                try:
                    if kind == "GEN":
                        out = self.get_placeholder(arg.strip())
                        if out:
                            r.ln(out)
                    elif kind == "METHOD":
                        parts = arg.split(":")
                        rel, name = parts[0].strip(), parts[1].strip()
                        occ = int(parts[2]) if len(parts) > 2 else 0
                        self.quote_method(rel, name, occ)
                    elif kind == "LINES":
                        parts = arg.split(":")
                        self.quote_lines(parts[0].strip(), int(parts[1]), int(parts[2]))
                    elif kind == "GREP":
                        parts = arg.split(":", 1)
                        self.grep_lines(parts[0].strip(), parts[1])
                    elif kind == "QUOTE":
                        parts = arg.split(":", 2)
                        rel = parts[0].strip()
                        rx = re.compile(parts[1])
                        lines2 = self.file_lines(rel)
                        hits = [i for i, l in enumerate(lines2) if rx.search(l)]
                        if hits:
                            self.quote_lines(rel, hits[0] + 1, min(len(lines2), hits[0] + int(parts[2]) if parts[2].isdigit() else hits[0] + 30))
                except Exception as e:
                    print(f"[warn] placeholder failed {line.strip()}: {e}", file=sys.stderr)
                    r.ln(f"> *Hiba a(z) `{line.strip()}` feldolgozásakor: {e}*")
                    r.ln()
            if buf:
                r.ln("\n".join(buf))

    # -- main ---------------------------------------------------------------
    def build(self):
        t0 = time.time()
        print(f"[1/4] Forrasfa bejarasa: {self.src}")
        self.scan()
        print(f"      {len(self.all_files)} fajl, {len(self.java_files)} java")
        r = self.rep

        r.mark("Kezdet (fejléc + TOC)")
        r.mark("I. kötet: bevezető és módszertan")
        self.write_chapters()
        self.write_volume3()
        self.write_appendix_rng()
        self.write_appendix_constants()
        self.write_appendix_messages_en()
        self.write_appendix_messages_all()
        self.write_appendix_assets()
        self.write_appendix_inventory()
        self.write_appendix_typemap()
        body_end = r.size
        r.mark("Vége")
        r.close()

        body_path = self.out
        tmp_path = self.out.with_suffix(".body.tmp")

        # The header must precede the body. Re-open body, write header + body to temp.
        print("[2/4] Fejléc es tartalomjegyzek osszeallitasa")
        header_path = self.out.with_suffix(".head.tmp")
        with header_path.open("w", encoding="utf-8", newline="\n") as hf:
            def hw(s=""):
                hf.write(s + "\n")

            hw("# Shattered Pixel Dungeon 3.3.8 — Teljes forráskód-jelentés")
            hw()
            hw("**Készült:** 2026-12-15  ")
            hw(f"**Forrásmappa:** `{self.src}`  ")
            hw(f"**Kimeneti fájl:** `{self.out}`  ")
            hw("**Célprojekt:** Shattered Baldurs' Dungeon (`https://github.com/ReuDav/ShatteredBaldursDungeon`)  ")
            hw("**Jelleg:** teljes forráselemző referencia-jelentés (statikus forráselemzés, futás nélkül)")
            hw()
            hw("> Ez a jelentés a Shattered Pixel Dungeon 3.3.8 teljes forrásfáját (Java-forrás + nyelvi erőforrások + eszközök) ")
            hw("> dolgozza fel. Minden megállapítás, képlet, esély, táblázat és kulcs a forrásfájlokból származik; ")
            hw("> a III. kötet minden Java-fájl teljes, sorszámozott forrását tartalmazza, a IV. függelékek pedig ")
            hw("> a véletlenhívások, konstansok, szövegek és eszközök teljes jegyzékét adják. A jelentés generátora: ")
            hw("> `helper/generate_spd_source_report.py`. A forrásmappában semmilyen módosítás nem történt, és nem készült git commit.")
            hw()
            # size breakdown
            hw("## Jelentéstérkép és méretbeli bontás")
            hw()
            sections = r.sections
            rows = []
            for i in range(len(sections) - 1):
                name, start = sections[i]
                end = sections[i + 1][1]
                rows.append((name, end - start))
            hw("| Szakasz | Körülbelüli méret (bájt) |")
            hw("| --- | --- |")
            for name, sz in rows:
                hw(f"| {name} | {sz:,} |")
            hw(f"| **Teljes tartalom (fejléc nélkül)** | **{body_end:,}** |")
            hw()
            hw("> A pontos végleges fájlméretet a generálás után a fájlrendszer adja; a fenti értékek a generátor ")
            hw("> írás közben számolt karakter-bájt közelítései (UTF-8 tartalomnál a tényleges méret ettől kissé eltérhet).")
            hw()
            # TOC
            hw("## Tartalomjegyzék")
            hw()
            for level, title, anchor in r.toc:
                indent = "  " * max(0, level - 1)
                hw(f"{indent}- [{title}](#{anchor})")
            hw()
            hw("---")
            hw()

        print("[3/4] Vegso fajl osszefuzese")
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
        print(f"[4/4] Kesz: {body_path}")
        print(f"      Meret: {size:,} bajt = {size / 1_000_000:.2f} MB = {size / 1048576:.2f} MiB")
        print(f"      Futasidő: {time.time() - t0:.1f} s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(DEFAULT_SRC))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    src = Path(args.src)
    if not src.exists():
        print(f"[error] Forrasmappa nem talalhato: {src}", file=sys.stderr)
        sys.exit(2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    gen = Generator(src, out)
    gen.build()


if __name__ == "__main__":
    main()
