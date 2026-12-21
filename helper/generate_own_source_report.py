#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shattered Baldurs' Dungeon - sajat forraskod-riport generator.

Bejarja a projekt teljes Python forrasat (game/, helper/, tests/, main.py),
a konfiguracios/szoveges/adat fajlokat, es egyetlen nagy .md riportot ir a
docs/ mappaba.  A projekt fajljait NEM modositja, git muveletet NEM vegez.

Hasznalat:
    python helper/generate_own_source_report.py
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import hashlib
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "docs" / "SBD_TELJES_FORRASKOD_RIPORT.md"
CHAPTERS_DIR = ROOT / "docs" / "sbd_report_chapters"

PY_GROUPS = ("main.py", "game", "helper", "tests")
TEXT_EXTRA = [
    "README.md",
    "SHATTERED_MODEL_RENDERER_HANDOFF.md",
    "build.spec",
    "requirements.txt",
    "run.bat",
    "run.sh",
    "assets/weapons/manifest.json",
    "docs/piranha_manual_check.md",
    "docs/weapon_motion_check/README.md",
    "docs/weapon_motion_check/frame_time.md",
    "docs/weapon_tilt_check/README.md",
    "docs/shield_depth_baseline/README.md",
    "docs/shield_depth_baseline/settings.json",
]
EXCLUDED_TOP = {"build", "dist", ".git", "__pycache__", ".freebuff", ".cloud-attachments", "saves"}
EXCLUDED_PREFIXES = (
    "docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md",
    "docs/spd_3.3.8_report_chapters/",
    "docs/sbd_report_chapters/",
    "docs/SBD_TELJES_FORRASKOD_RIPORT.md",
    "docs/horned_helmet_check/",
    "docs/subclass_check/",
    "docs/weapon_tilt_check/frames",
    "docs/weapon_motion_check/",
    "docs/shield_depth_baseline/captures",
)

RNG_RE = re.compile(
    r"\brandom\b|\bRandom\b|randint|randrange|\buniform\b|\bchoice\b|\bchoices\b|"
    r"\bshuffle\b|\bchance\b|\bCHANCE\b|\bprob\b|\bprobs\b|\bprobability\b|"
    r"\bweight\b|\bweights\b|\bWEIGHTS\b|\broll\b|\bROLL\b|\brng\b|\bRNG\b|"
    r"\bdice\b|\bDice\b|\bd20\b|\bcrit\b|\bcrit_|\bdrop_|\bspawn_|\bSPAWN"
)

NUM_RE = re.compile(r"\d")

TEXT_EXTS = {
    ".py", ".md", ".txt", ".json", ".spec", ".bat", ".sh", ".toml", ".cfg", ".ini",
    ".yml", ".yaml", ".html", ".css", ".js",
}


# ---------------------------------------------------------------------------
# helpers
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
    return s.replace("\r", " ").replace("\n", "<br>")


def trunc(s: str, n: int) -> str:
    s = str(s)
    if len(s) <= n:
        return s
    return s[: n - 1] + "…"


def slugify(title: str) -> str:
    t = title.strip().lower()
    t = re.sub(r"[^\w\s\-]", "", t, flags=re.UNICODE)
    t = re.sub(r"\s+", "-", t)
    t = re.sub(r"-+", "-", t).strip("-")
    return t or "section"


# ---------------------------------------------------------------------------
# Python AST model
# ---------------------------------------------------------------------------

def format_args(args: ast.arguments) -> str:
    parts: list[str] = []
    if args.posonlyargs:
        prefix = [a for a in args.posonlyargs]
        for a in args.posonlyargs:
            s = a.arg
            if a.annotation is not None:
                s += ": " + trunc(ast.unparse(a.annotation), 40)
            parts.append(s)
        parts.append("/")
    defaults = list(args.defaults)
    pos = list(args.posonlyargs) + list(args.args)
    for i, a in enumerate(pos):
        s = a.arg
        if a.annotation is not None:
            s += ": " + trunc(ast.unparse(a.annotation), 40)
        di = i - (len(pos) - len(defaults))
        if di >= 0:
            try:
                s += "=" + trunc(ast.unparse(defaults[di]), 60)
            except Exception:
                pass
        parts.append(s)
    if args.vararg is not None:
        s = "*" + args.vararg.arg
        if args.vararg.annotation is not None:
            s += ": " + trunc(ast.unparse(args.vararg.annotation), 40)
        parts.append(s)
    elif args.kwonlyargs:
        parts.append("*")
    for a, d in zip(args.kwonlyargs, args.kw_defaults):
        s = a.arg
        if a.annotation is not None:
            s += ": " + trunc(ast.unparse(a.annotation), 40)
        if d is not None:
            try:
                s += "=" + trunc(ast.unparse(d), 60)
            except Exception:
                pass
        parts.append(s)
    if args.kwarg is not None:
        s = "**" + args.kwarg.arg
        if args.kwarg.annotation is not None:
            s += ": " + trunc(ast.unparse(args.kwarg.annotation), 40)
        parts.append(s)
    return "(" + ", ".join(parts) + ")"


def call_names(node: ast.AST) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            f = sub.func
            if isinstance(f, ast.Name):
                name = f.id
            elif isinstance(f, ast.Attribute):
                name = f.attr
            else:
                continue
            counts[name] = counts.get(name, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


class PyModule:
    def __init__(self, rel: str, path: Path):
        self.rel = rel
        self.path = path
        self.raw = read_lines(path)
        self.n_lines = len(self.raw)
        self.n_bytes = path.stat().st_size
        self.sha = sha256_file(path)
        self.text = "\n".join(self.raw)
        self.parse_error: str | None = None
        self.tree = None
        try:
            self.tree = ast.parse(self.text)
        except Exception as e:  # pragma: no cover
            self.parse_error = f"{type(e).__name__}: {e}"
        self.doc = ""
        self.imports: list[str] = []
        self.imports_from: list[tuple[str, str]] = []
        self.classes: list[dict] = []
        self.functions: list[dict] = []
        self.constants: list[dict] = []
        self.strings: list[tuple[int, str]] = []
        self.rng_lines: list[tuple[int, str]] = []
        self.num_lines: list[tuple[int, str]] = []
        self._extract()

    def _extract(self):
        for i, line in enumerate(self.raw):
            if RNG_RE.search(line):
                self.rng_lines.append((i + 1, line))
            if NUM_RE.search(line):
                self.num_lines.append((i + 1, line))
        tree = self.tree
        if tree is None:
            return
        self.doc = (ast.get_docstring(tree) or "").strip()
        for node in tree.body:
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.imports.append(a.name)
            elif isinstance(node, ast.ImportFrom):
                mod = ("." * node.level) + (node.module or "")
                self.imports_from.append((mod, ", ".join(a.name for a in node.names)))
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = []
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            targets.append(t.id)
                    value = node.value
                else:
                    if isinstance(node.target, ast.Name):
                        targets.append(node.target.id)
                    value = node.value
                if not targets:
                    continue
                try:
                    val = ast.unparse(value) if value is not None else ""
                except Exception:
                    val = ""
                for t in targets:
                    self.constants.append({
                        "name": t,
                        "line": node.lineno,
                        "end_line": getattr(node, "end_lineno", node.lineno),
                        "value": val,
                    })

        def visit_func(node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str = ""):
            qual = (prefix + "." if prefix else "") + node.name
            doc = (ast.get_docstring(node) or "").strip()
            ret = ""
            if node.returns is not None:
                try:
                    ret = ast.unparse(node.returns)
                except Exception:
                    ret = ""
            calls = call_names(node)
            decs = []
            for d in node.decorator_list:
                try:
                    decs.append("@" + ast.unparse(d))
                except Exception:
                    pass
            self.functions.append({
                "name": node.name,
                "qual": qual,
                "line": node.lineno,
                "end_line": getattr(node, "end_lineno", node.lineno),
                "args": format_args(node.args),
                "returns": ret,
                "async": isinstance(node, ast.AsyncFunctionDef),
                "doc": doc.split("\n")[0][:220] if doc else "",
                "decorators": decs,
                "calls": calls[:10],
                "is_method": bool(prefix),
                "n_lines": getattr(node, "end_lineno", node.lineno) - node.lineno + 1,
            })
            for child in ast.walk(node):
                pass

        def visit_class(cls: ast.ClassDef, outer: str = ""):
            qual = (outer + "." if outer else "") + cls.name
            bases = []
            for b in cls.bases:
                try:
                    bases.append(ast.unparse(b))
                except Exception:
                    pass
            doc = (ast.get_docstring(cls) or "").strip()
            fields = []
            for item in cls.body:
                if isinstance(item, (ast.Assign, ast.AnnAssign)):
                    tgt = None
                    if isinstance(item, ast.Assign) and item.targets and isinstance(item.targets[0], ast.Name):
                        tgt = item.targets[0].id
                    elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        tgt = item.target.id
                    if tgt:
                        val = ""
                        if item.value is not None:
                            try:
                                val = ast.unparse(item.value)
                            except Exception:
                                val = ""
                        fields.append({"name": tgt, "line": item.lineno, "value": trunc(val, 160)})
            self.classes.append({
                "name": cls.name,
                "qual": qual,
                "line": cls.lineno,
                "end_line": getattr(cls, "end_lineno", cls.lineno),
                "bases": bases,
                "doc": doc.split("\n")[0][:200] if doc else "",
                "fields": fields,
                "n_methods": sum(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) for x in cls.body),
            })
            for item in cls.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    visit_func(item, qual)
                elif isinstance(item, ast.ClassDef):
                    visit_class(item, qual)
                elif isinstance(item, (ast.If, ast.Try)):
                    for sub in ast.walk(item):
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if getattr(sub, "parent_class", None) is None and getattr(sub, "_seen", False) is False:
                                pass

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit_func(node)
            elif isinstance(node, ast.ClassDef):
                visit_class(node)

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                v = node.value.strip()
                if len(v) >= 2 and not v.startswith("__"):
                    self.strings.append((getattr(node, "lineno", 0), v))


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
# Generator
# ---------------------------------------------------------------------------

class Generator:
    def __init__(self, root: Path, out: Path):
        self.root = root
        self.out = out
        self.rep = Report(out)
        self.py_mods: dict[str, PyModule] = {}
        self.text_files: list[dict] = []
        self.all_files: list[dict] = []
        self.assets_summary: dict = {}

    # -- scanning -----------------------------------------------------------
    def scan(self):
        py_paths: list[Path] = []
        main_py = self.root / "main.py"
        if main_py.exists():
            py_paths.append(main_py)
        for grp in ("game", "helper", "tests"):
            base = self.root / grp
            if base.exists():
                for p in sorted(base.rglob("*.py")):
                    if "__pycache__" in p.parts:
                        continue
                    py_paths.append(p)
        for p in py_paths:
            rel = p.relative_to(self.root).as_posix()
            try:
                self.py_mods[rel] = PyModule(rel, p)
            except Exception as e:
                print(f"[warn] python parse failed {rel}: {e}", file=sys.stderr)
        for rel in TEXT_EXTRA:
            p = self.root / rel
            if p.exists():
                data = p.read_bytes()
                text = read_text(p)
                self.text_files.append({
                    "rel": rel,
                    "bytes": len(data),
                    "lines": text.count("\n") + 1,
                    "sha": hashlib.sha256(data).hexdigest(),
                    "text": text,
                })

    def scan_project_inventory(self):
        """All project files excluding build/dist/.git/caches and generated report dirs."""
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            rel_dir = Path(dirpath).relative_to(self.root).as_posix()
            if rel_dir == ".":
                dirnames[:] = [d for d in dirnames if d not in EXCLUDED_TOP and d != "docs_built"]
                rel_dir = ""
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            for fn in sorted(filenames):
                p = Path(dirpath) / fn
                rel = p.relative_to(self.root).as_posix()
                if any(rel.startswith(px) for px in EXCLUDED_PREFIXES):
                    continue
                if rel.endswith(".pyc"):
                    continue
                try:
                    size = p.stat().st_size
                except OSError:
                    continue
                out.append({"rel": rel, "size": size, "path": p})
        out.sort(key=lambda x: x["rel"])
        self.all_files = out

    # -- helpers ------------------------------------------------------------
    def py_files(self, prefix: str | None = None) -> list[PyModule]:
        mods = [self.py_mods[k] for k in sorted(self.py_mods)]
        if prefix is None:
            return mods
        return [m for m in mods if m.rel == prefix or m.rel.startswith(prefix + "/")]

    def group_of(self, rel: str) -> str:
        if rel == "main.py":
            return "main.py"
        parts = rel.split("/")
        if parts[0] == "game" and len(parts) > 2:
            return "game/" + parts[1]
        if parts[0] in ("helper", "tests"):
            return parts[0]
        return parts[0]

    def quote_lines(self, rel: str, start: int, end: int, title: str | None = None, lang: str = "python"):
        r = self.rep
        p = self.root / rel
        if not p.exists():
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        lines = read_lines(p)
        start = max(1, start)
        end = min(len(lines), end)
        if title:
            r.ln(f"*{title}* — `{rel}` {start}–{end}. sor")
            r.ln()
        self.rep.fence("\n".join(f"{i:4d}| {lines[i-1]}" for i in range(start, end + 1)), lang)

    def quote_function(self, rel: str, name: str, occurrence: int = 0, heading: str | None = None):
        r = self.rep
        m = self.py_mods.get(rel)
        if m is None:
            p = self.root / rel
            if p.exists():
                m = PyModule(rel, p)
                self.py_mods[rel] = m
            else:
                r.ln(f"> *Hiányzó fájl: `{rel}`*")
                r.ln()
                return
        hits = [f for f in m.functions if f["name"] == name]
        if not hits:
            hits = [f for f in m.functions if f["qual"].endswith("." + name) or f["qual"] == name]
        if not hits:
            r.ln(f"> *Nem található függvény: `{rel}` → `{name}`*")
            r.ln()
            return
        f = hits[min(occurrence, len(hits) - 1)]
        sig = f"{'async ' if f['async'] else ''}{f['name']}{f['args']}"
        if f["returns"]:
            sig += " -> " + f["returns"]
        if heading:
            r.ln(f"**{heading}** — `{rel}` {f['line']}–{f['end_line']}. sor")
            r.ln()
        r.ln(f"`{trunc(sig, 300)}`")
        r.ln()
        self.quote_lines(rel, f["line"], f["end_line"])

    def quote_class(self, rel: str, name: str):
        r = self.rep
        m = self.py_mods.get(rel)
        if m is None:
            r.ln(f"> *Hiányzó fájl: `{rel}`*")
            r.ln()
            return
        hits = [c for c in m.classes if c["name"] == name]
        if not hits:
            r.ln(f"> *Nem található osztály: `{rel}` → `{name}`*")
            r.ln()
            return
        c = hits[0]
        self.quote_lines(rel, c["line"], c["end_line"])

    def grep_lines(self, rel: str, pattern: str, heading: str | None = None, max_hits: int = 400):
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

    # -- data catalog helpers ------------------------------------------------
    def _data_module(self, name: str):
        if str(self.root) not in sys.path:
            sys.path.insert(0, str(self.root))
        import importlib
        mod_name = f"game.data.{name}"
        if mod_name in sys.modules:
            return sys.modules[mod_name]
        return importlib.import_module(mod_name)

    def table_from_dataclasses(self, mapping: dict, title_note: str):
        r = self.rep
        if not mapping:
            r.ln("*Az adattábla üres.*")
            r.ln()
            return
        first = next(iter(mapping.values()))
        if dataclasses.is_dataclass(first):
            fields = [f.name for f in dataclasses.fields(first)]
            rows = []
            for key, obj in mapping.items():
                rows.append([str(key)] + [str(getattr(obj, f, "")) for f in fields])
            r.table(["Kulcs"] + fields, rows)
        else:
            rows = [[str(k), str(v)] for k, v in mapping.items()]
            r.table(["Kulcs", "Érték"], rows)

    def ph_inventory_summary(self) -> str:
        r = self.rep
        mods = list(self.py_mods.values())
        rows = [
            ["Python-fájl összesen", str(len(mods))],
            ["Python sorok összesen", f"{sum(m.n_lines for m in mods):,}"],
            ["Python bájtok összesen", f"{sum(m.n_bytes for m in mods):,}"],
            ["Ebből game/", f"{sum(m.n_bytes for m in mods if m.rel.startswith('game/')):,} bájt, {sum(m.n_lines for m in mods if m.rel.startswith('game/')):,} sor"],
            ["Ebből helper/", f"{sum(m.n_bytes for m in mods if m.rel.startswith('helper/')):,} bájt, {sum(m.n_lines for m in mods if m.rel.startswith('helper/')):,} sor"],
            ["Ebből tests/", f"{sum(m.n_bytes for m in mods if m.rel.startswith('tests/')):,} bájt, {sum(m.n_lines for m in mods if m.rel.startswith('tests/')):,} sor"],
            ["Projektfájlok (build/dist nélkül)", f"{len(self.all_files):,}"],
            ["Projektfájlok összmérete", f"{sum(f['size'] for f in self.all_files):,} bájt"],
        ]
        r.table(["Mutató", "Érték"], rows)

        # executables
        exe_rows = []
        for p in sorted(self.root.glob("*.exe")):
            exe_rows.append([p.name, f"{p.stat().st_size:,} bájt", time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))])
        if exe_rows:
            r.ln("A projekt gyökerében található futtatható fájlok:")
            r.ln()
            r.table(["Fájl", "Méret", "Módosítva"], exe_rows)

        groups: dict[str, list[int]] = {}
        for m in mods:
            g = self.group_of(m.rel)
            c = groups.setdefault(g, [0, 0, 0])
            c[0] += 1
            c[1] += m.n_lines
            c[2] += m.n_bytes
        r.ln("Python-modulok csoportonként:")
        r.ln()
        r.table(["Csoport", "Fájl", "Sor", "Bájt"],
                [[k, str(v[0]), f"{v[1]:,}", f"{v[2]:,}"] for k, v in sorted(groups.items())])
        return ""

    def ph_python_catalog(self):
        r = self.rep
        rows = []
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            rows.append([
                self.group_of(rel), rel, str(m.n_lines), f"{m.n_bytes:,}",
                str(len(m.classes)), str(len(m.functions)),
                str(len(m.rng_lines)), str(len(m.num_lines)),
                trunc(m.doc.split("\n")[0], 110) if m.doc else "–",
            ])
        r.table(["Csoport", "Fájl", "Sor", "Bájt", "Osztály", "Függvény", "RNG-sor", "Számos sor", "Modul-docstring"], rows)

    def ph_zone_table(self):
        r = self.rep
        zones = self._data_module("zones")
        rows = []
        for z in zones.ZONES:
            rows.append([
                z.key, z.name, f"{z.start_floor}–{z.end_floor}", str(z.room_count),
                ", ".join(f"{k} ({w})" for k, w in z.monsters),
                ", ".join(z.traps),
                "víz" if z.has_water else ("láva" if z.has_lava else "–"),
                "igen" if z.pillars else "nem",
            ])
        r.table(["Kulcs", "Zóna", "Szintek", "Szobaszám", "Szörnyek (súly)", "Csapdák", "Különleges terep", "Oszlopok"], rows)
        r.ln("Főnökszintek (`BOSS_FLOORS`):")
        r.ln()
        r.table(["Szint", "Főnök kulcs"], [[str(k), str(v)] for k, v in zones.BOSS_FLOORS.items()])

    def ph_class_tables(self):
        r = self.rep
        cls = self._data_module("classes")
        rows = []
        for k in cls.CLASS_ORDER:
            c = cls.HERO_CLASSES[k]
            rows.append([
                c.key, c.name, c.title, f"{c.stats['STR']}/{c.stats['DEX']}/{c.stats['CON']}/{c.stats['INT']}/{c.stats['WIS']}/{c.stats['CHA']}",
                str(c.max_hp), str(c.thac0), c.weapon, c.armor, c.shield or "–", c.helm or "–",
                ", ".join(c.weapons), ", ".join(c.abilities),
                ", ".join(f"{ik}×{iv}" for ik, iv in c.inventory.items()),
            ])
        r.table(["Kulcs", "Név", "Cím", "STR/DEX/CON/INT/WIS/CHA", "HP", "THAC0", "Fegyver", "Páncél", "Pajzs", "Sisak", "Fegyverek", "Képességek", "Kezdő italok"], rows)
        r.ln("Alkasztok (`SUBCLASSES`, Tengu-maszkból):")
        r.ln()
        rows = []
        for k, c in cls.SUBCLASSES.items():
            rows.append([
                c.key, c.name, c.title, c.parent or "–", str(c.max_hp), str(c.thac0),
                c.weapon, c.armor or "–", c.shield or "–", c.helm or "–", ", ".join(c.abilities),
            ])
        r.table(["Kulcs", "Név", "Cím", "Szülő kaszt", "HP", "THAC0", "Fegyver", "Páncél", "Pajzs", "Sisak", "Képességek"], rows)

    def ph_ability_table(self):
        r = self.rep
        ab = self._data_module("abilities")
        rows = []
        for key, a in ab.ABILITIES.items():
            if dataclasses.is_dataclass(a):
                fields = [f.name for f in dataclasses.fields(a)]
                rows.append([key] + [str(getattr(a, f, "")) for f in fields])
            elif isinstance(a, dict):
                rows.append([key] + [str(v) for v in a.values()])
            else:
                rows.append([key, str(a)])
        if rows:
            headers = ["Kulcs"] + ([f.name for f in dataclasses.fields(next(iter(ab.ABILITIES.values())))] if dataclasses.is_dataclass(next(iter(ab.ABILITIES.values()))) else ["Adat"])
            r.table(headers, rows)
        r.ln("Kaszt → képesség-hozzárendelés (`CLASS_ABILITIES`):")
        r.ln()
        r.table(["Kaszt", "Képességek"], [[str(k), ", ".join(v) if isinstance(v, (list, tuple)) else str(v)] for k, v in ab.CLASS_ABILITIES.items()])

    def ph_weapon_table(self):
        r = self.rep
        items = self._data_module("items")
        weapons = items.WEAPONS
        first = next(iter(weapons.values()))
        fields = [f.name for f in dataclasses.fields(first)]
        rows = []
        for k, w in weapons.items():
            rows.append([k] + [str(getattr(w, f, "")) for f in fields] + [items.WEAPON_PROFICIENCY.get(k, items.WEAPON_PROFICIENCY.get(getattr(w, 'key', k), "other"))])
        r.table(["Kulcs"] + fields + ["Kategória (proficiency)"], rows)

    def ph_gear_tables(self):
        r = self.rep
        items = self._data_module("items")
        r.ln(f"**Páncélok (`ARMORS`) + `NO_ARMOR`** — MAX_UPGRADE={items.MAX_UPGRADE}, MAX_CURSE={items.MAX_CURSE}, CURSE_CHANCE={items.CURSE_CHANCE}")
        r.ln()
        arm = dict(items.ARMORS)
        arm["(nincs páncél) " + items.NO_ARMOR.key] = items.NO_ARMOR
        first = next(iter(items.ARMORS.values()))
        fields = [f.name for f in dataclasses.fields(first)]
        r.table(["Kulcs"] + fields, [[k] + [str(getattr(v, f, "")) for f in fields] for k, v in arm.items()])

        r.ln("**Pajzsok (`SHIELDS`)**")
        r.ln()
        first = next(iter(items.SHIELDS.values()))
        fields = [f.name for f in dataclasses.fields(first)]
        r.table(["Kulcs"] + fields, [[k] + [str(getattr(v, f, "")) for f in fields] for k, v in items.SHIELDS.items()])

        r.ln("**Fogyóeszközök (`CONSUMABLES`) és ital-/tekercs-kulcsok**")
        r.ln()
        first = next(iter(items.CONSUMABLES.values()))
        if dataclasses.is_dataclass(first):
            fields = [f.name for f in dataclasses.fields(first)]
            r.table(["Kulcs"] + fields, [[k] + [str(getattr(v, f, "")) for f in fields] for k, v in items.CONSUMABLES.items()])
        else:
            r.table(["Kulcs", "Érték"], [[k, str(v)] for k, v in items.CONSUMABLES.items()])
        simple = [
            ("POTION_KEYS", getattr(items, "POTION_KEYS", None)),
            ("SCROLL_KEYS", getattr(items, "SCROLL_KEYS", None)),
            ("FOOD_KEYS", getattr(items, "FOOD_KEYS", None)),
            ("KEYS", getattr(items, "KEYS", None)),
            ("STARTER_WEAPONS", getattr(items, "STARTER_WEAPONS", None)),
            ("POTION_SPAWN_WEIGHTS", getattr(items, "POTION_SPAWN_WEIGHTS", None)),
            ("POTION_COLOR_NAMES", getattr(items, "POTION_COLOR_NAMES", None)),
            ("THROWABLE_POTIONS", getattr(items, "THROWABLE_POTIONS", None)),
            ("UPGRADE_CHANCES", getattr(items, "UPGRADE_CHANCES", None)),
            ("THROWN_WEAPONS", getattr(items, "THROWN_WEAPONS", None)),
            ("RANGED_AMMO_MODELS", getattr(items, "RANGED_AMMO_MODELS", None)),
            ("PROFICIENCY_CATEGORIES", getattr(items, "PROFICIENCY_CATEGORIES", None)),
            ("PROFICIENCY_RANKS", getattr(items, "PROFICIENCY_RANKS", None)),
            ("PROFICIENCY_LEVEL_STEPS", getattr(items, "PROFICIENCY_LEVEL_STEPS", None)),
            ("PROFICIENCY_MAX", getattr(items, "PROFICIENCY_MAX", None)),
            ("STARTER_INVENTORY", getattr(items, "STARTER_INVENTORY", None)),
            ("ZONE_LOOT", getattr(items, "ZONE_LOOT", None)),
            ("GEAR_POOLS", getattr(items, "GEAR_POOLS", None)),
            ("GEAR_SYNERGIES", getattr(items, "GEAR_SYNERGIES", None)),
            ("ENCHANTMENTS", getattr(items, "ENCHANTMENTS", None)),
        ]
        r.ln("**További tárgy-konstansok és táblák**")
        r.ln()
        for name, val in simple:
            if val is None:
                continue
            r.ln(f"- **`{name}`**: `{trunc(repr(val), 1400)}`")
        r.ln()

    def ph_bestiary_table(self):
        r = self.rep
        b = self._data_module("bestiary")
        first = next(iter(b.TEMPLATES.values()))
        fields = [f.name for f in dataclasses.fields(first)]
        rows = []
        for k, t in b.TEMPLATES.items():
            rows.append([k] + [str(getattr(t, f, "")) for f in fields])
        r.table(["Kulcs"] + fields, rows)
        r.ln("**Ellenség XP értékek (`ENEMY_XP`)**")
        r.ln()
        r.table(["Kulcs", "XP"], [[str(k), str(v)] for k, v in b.ENEMY_XP.items()])
        if getattr(b, "RARE_VARIANTS", None):
            r.ln("**Ritka változatok (`RARE_VARIANTS`)**")
            r.ln()
            rv = b.RARE_VARIANTS
            firstv = next(iter(rv.values()))
            if dataclasses.is_dataclass(firstv):
                fields = [f.name for f in dataclasses.fields(firstv)]
                r.table(["Kulcs"] + fields, [[k] + [str(getattr(v, f, "")) for f in fields] for k, v in rv.items()])
            else:
                r.table(["Kulcs", "Érték"], [[k, str(v)] for k, v in rv.items()])

    def ph_traps_table(self):
        r = self.rep
        tr = self._data_module("traps")
        types = tr.TRAP_TYPES
        first = next(iter(types.values()))
        if dataclasses.is_dataclass(first):
            fields = [f.name for f in dataclasses.fields(first)]
            rows = [[k] + [str(getattr(v, f, "")) for f in fields] for k, v in types.items()]
            r.table(["Kulcs"] + fields, rows)
        else:
            r.table(["Kulcs", "Érték"], [[k, str(v)] for k, v in types.items()])
        r.ln(f"- `TRAP_ORDER`: `{tr.TRAP_ORDER}`")
        r.ln(f"- `TRAP_KEYS`: `{tr.TRAP_KEYS}`")
        r.ln(f"- `TRAP_COUNT`: `{tr.TRAP_COUNT}`")
        r.ln(f"- `LEGACY_TRAP_COLORS`: `{tr.LEGACY_TRAP_COLORS}`")
        r.ln(f"- `TRAP_YAW`: `{tr.TRAP_YAW}`")
        r.ln()

    def ph_rng_top_files(self):
        r = self.rep
        mods = list(self.py_mods.values())
        total = sum(len(m.rng_lines) for m in mods)
        r.ln(f"Összes RNG-jellegű sor a Python-forrásban: **{total:,}** ({len(mods)} fájl).")
        r.ln()
        rows = []
        for m in sorted(mods, key=lambda m: -len(m.rng_lines))[:70]:
            rows.append([m.rel, str(len(m.rng_lines)), str(m.n_lines), f"{m.rel.count('/')}"])
        r.table(["Fájl", "RNG-sor", "Összes sor", "Mélység"], rows)

    def ph_function_index(self, groups=("game", "helper")):
        r = self.rep
        rows = []
        for rel in sorted(self.py_mods):
            if not any(rel == g or rel.startswith(g + "/") for g in groups) and rel != "main.py":
                continue
            m = self.py_mods[rel]
            for f in m.functions:
                rows.append([
                    f["qual"], rel, f"{f['line']}–{f['end_line']}", str(f["n_lines"]),
                    ("async " if f["async"] else "") + f["name"] + f["args"] + ((" -> " + f["returns"]) if f["returns"] else ""),
                    trunc(f["doc"], 140) if f["doc"] else "–",
                ])
        r.ln(f"Függvények és metódusok: **{len(rows)}** (game/, helper/ és main.py).")
        r.ln()
        r.table(["Minősített név", "Fájl", "Sorok", "Hossz", "Szignatúra", "Docstring (első sor)"], rows)

    def ph_class_index(self, groups=("game", "helper")):
        r = self.rep
        rows = []
        for rel in sorted(self.py_mods):
            if not any(rel == g or rel.startswith(g + "/") for g in groups) and rel != "main.py":
                continue
            m = self.py_mods[rel]
            for c in m.classes:
                rows.append([c["qual"], rel, f"{c['line']}–{c['end_line']}", ", ".join(c["bases"]) or "–",
                             str(c["n_methods"]), trunc(c["doc"], 160) if c["doc"] else "–"])
        r.ln(f"Osztályok: **{len(rows)}** (game/, helper/ és main.py).")
        r.ln()
        r.table(["Osztály", "Fájl", "Sorok", "Bázisok", "Metódusok", "Docstring (első sor)"], rows)

    def ph_constants_index(self):
        r = self.rep
        rows = []
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            for c in m.constants:
                rows.append([c["name"], rel, str(c["line"]), trunc(c["value"], 200)])
        r.ln(f"Modulszintű konstansok és változók: **{len(rows)}**.")
        r.ln()
        r.table(["Név", "Fájl", "Sor", "Érték (forrásból)"], rows)

    def ph_string_catalog(self):
        r = self.rep
        rows = []
        seen = set()
        for rel in sorted(self.py_mods):
            if not rel.startswith("game/"):
                continue
            m = self.py_mods[rel]
            for line_no, s in m.strings:
                if not any(ch.isalpha() for ch in s):
                    continue
                if len(s) > 160:
                    s = trunc(s, 160)
                key = (rel, line_no, s)
                if key in seen:
                    continue
                seen.add(key)
                rows.append([rel, str(line_no), s])
        r.ln(f"Kivonatolt szöveges literálok (game/, legalább egy betűt tartalmazó, legalább 2 karakteres stringek): **{len(rows):,}**.")
        r.ln()
        r.table(["Fájl", "Sor", "Szöveg"], rows)

    def ph_test_catalog(self):
        r = self.rep
        rows = []
        for rel in sorted(self.py_mods):
            if not rel.startswith("tests/test_"):
                continue
            m = self.py_mods[rel]
            test_funcs = [f for f in m.functions if f["name"].startswith("test_")]
            cls_names = [c["name"] for c in m.classes]
            rows.append([rel, str(m.n_lines), str(len(test_funcs)), ", ".join(cls_names) or "–",
                         trunc(m.doc.split("\n")[0], 120) if m.doc else "–"])
        r.ln(f"Tesztfájlok: **{len(rows)}**.")
        r.ln()
        r.table(["Tesztfájl", "Sor", "test_* metódus", "Tesztosztályok", "Modul-docstring"], rows)
        r.ln("Testmetódusok részletes listája:")
        r.ln()
        rows2 = []
        for rel in sorted(self.py_mods):
            if not rel.startswith("tests/test_"):
                continue
            m = self.py_mods[rel]
            for f in m.functions:
                if f["name"].startswith("test_"):
                    rows2.append([f["qual"], rel, str(f["line"]), str(f["n_lines"])])
        r.table(["Teszt neve", "Fájl", "Sor", "Hossz"], rows2)

    def ph_asset_summary(self):
        r = self.rep
        assets = self.root / "assets"
        rows = []
        if assets.exists():
            for p in sorted(assets.rglob("*")):
                if p.is_file():
                    rows.append([p.relative_to(self.root).as_posix(), f"{p.stat().st_size:,}"])
        r.ln(f"Az `assets/` mappa fájljai: **{len(rows)}**.")
        r.ln()
        r.table(["Fájl", "Bájt"], rows)

    def ph_xp_table(self):
        r = self.rep
        if str(self.root) not in sys.path:
            sys.path.insert(0, str(self.root))
        from game.core import dice_and_rules as dr
        rows = []
        for lvl in range(1, dr.MAX_LEVEL + 1):
            step = dr.xp_for_next_level(lvl)
            rows.append([str(lvl), str(dr.LEVEL_XP[lvl - 1]), "–" if step is None else str(step)])
        r.ln(f"`MAX_LEVEL = {dr.MAX_LEVEL}`, `LEVEL_XP_PER_LEVEL = {dr.LEVEL_XP_PER_LEVEL}`.")
        r.ln()
        r.table(["Szint", "Kumulált XP-küszöb (LEVEL_XP[L-1])", "Következő szinthez szükséges XP"], rows)

    # -- placeholders --------------------------------------------------------
    def get_placeholder(self, name: str) -> str:
        n = name.strip()
        if n == "inventory_summary":
            return self.ph_inventory_summary()
        if n == "python_catalog":
            self.ph_python_catalog()
            return ""
        if n == "zone_table":
            self.ph_zone_table()
            return ""
        if n == "class_tables":
            self.ph_class_tables()
            return ""
        if n == "ability_table":
            self.ph_ability_table()
            return ""
        if n == "weapon_table":
            self.ph_weapon_table()
            return ""
        if n == "gear_tables":
            self.ph_gear_tables()
            return ""
        if n == "bestiary_table":
            self.ph_bestiary_table()
            return ""
        if n == "traps_table":
            self.ph_traps_table()
            return ""
        if n == "rng_top_files":
            self.ph_rng_top_files()
            return ""
        if n == "function_index":
            self.ph_function_index()
            return ""
        if n == "class_index":
            self.ph_class_index()
            return ""
        if n == "constants_index":
            self.ph_constants_index()
            return ""
        if n == "string_catalog":
            self.ph_string_catalog()
            return ""
        if n == "test_catalog":
            self.ph_test_catalog()
            return ""
        if n == "asset_summary":
            self.ph_asset_summary()
            return ""
        if n == "xp_table":
            self.ph_xp_table()
            return ""
        if n == "text_files":
            self.write_text_files()
            return ""
        return f"<!-- ismeretlen placeholder: {n} -->"

    # -- Volume III: Python file docs & text files ---------------------------
    def write_py_file_doc(self, m: PyModule):
        r = self.rep
        r.heading(4, f"Fájl: `{m.rel}`", toc=False)
        r.ln(f"- **Fájl:** `{m.rel}`")
        r.ln(f"- **Méret:** {m.n_bytes:,} bájt, {m.n_lines:,} sor")
        r.ln(f"- **SHA-256:** `{m.sha}`")
        r.ln(f"- **Csoport:** `{self.group_of(m.rel)}`")
        r.ln(f"- **Osztályok:** {len(m.classes)}; **függvények/metódusok:** {len(m.functions)}; **konstansok:** {len(m.constants)}; **RNG-sorok:** {len(m.rng_lines)}; **számos sorok:** {len(m.num_lines)}")
        if m.parse_error:
            r.ln(f"- **AST-hiba:** `{m.parse_error}`")
        r.ln()
        if m.doc:
            r.ln("**Modul-docstring:**")
            r.ln()
            self.rep.fence(m.doc, "text")
        if m.imports or m.imports_from:
            r.ln("**Importok**")
            r.ln()
            imp_rows = [["import " + i] for i in m.imports] + [[f"from {a} import {b}"] for a, b in m.imports_from]
            r.table(["Import"], imp_rows)

        if m.constants:
            r.ln("**Modulszintű konstansok / változók**")
            r.ln()
            r.table(["Sor", "Név", "Érték (forrásból)"],
                    [[str(c["line"]), c["name"], trunc(c["value"], 260)] for c in m.constants])

        if m.classes:
            r.ln("**Osztályok**")
            r.ln()
            r.table(["Sorok", "Osztály", "Bázisok", "Mezők", "Metódusok", "Docstring"],
                    [[f"{c['line']}–{c['end_line']}", c["name"], ", ".join(c["bases"]) or "–",
                      ", ".join(f"{f['name']}={f['value']}" for f in c["fields"][:12]) or "–",
                      str(c["n_methods"]), trunc(c["doc"], 140) if c["doc"] else "–"]
                     for c in m.classes])

        if m.functions:
            r.ln("**Függvények és metódusok**")
            r.ln()
            rows = []
            for f in m.functions:
                sig = ("async " if f["async"] else "") + f["name"] + f["args"]
                if f["returns"]:
                    sig += " -> " + f["returns"]
                calls = ", ".join(f"{name}×{cnt}" for name, cnt in f["calls"][:8]) or "–"
                rows.append([f"{f['line']}–{f['end_line']}", f["qual"], trunc(sig, 180) if False else sig, trunc(f["doc"], 140) if f["doc"] else "–", trunc(calls, 160)])
            r.table(["Sorok", "Név", "Szignatúra", "Docstring", "Hívott nevek (top)"], rows)

        if m.rng_lines:
            r.ln("**RNG-jellegű sorok ebben a fájlban**")
            r.ln()
            r.fence("\n".join(f"{no:5d}| {line.rstrip()}" for no, line in m.rng_lines), "python")

        r.ln("**Teljes forráskód (sorszámozva)**")
        r.ln()
        r.fence("\n".join(f"{i:4d}| {line}" for i, line in enumerate(m.raw, 1)), "python")

    def write_text_files(self):
        r = self.rep
        r.heading(3, f"III.B Konfiguráció, dokumentáció és adatfájlok ({len(self.text_files)} fájl)")
        r.ln("A projekt szöveges konfigurációs, dokumentációs és adatfájljai teljes tartalommal. "
             "(A korábban legenerált SPD-jelentés és a riport-fejlesztési fejezetfájlok itt nem szerepelnek.)")
        r.ln()
        for tf in self.text_files:
            rel = tf["rel"]
            r.heading(4, f"Fájl: `{rel}`", toc=False)
            r.ln(f"- **Fájl:** `{rel}`")
            r.ln(f"- **Méret:** {tf['bytes']:,} bájt, {tf['lines']:,} sor")
            r.ln(f"- **SHA-256:** `{tf['sha']}`")
            r.ln()
            lang = "json" if rel.endswith(".json") else ("markdown" if rel.endswith(".md") else ("ini" if rel.endswith((".spec", ".bat", ".sh", ".txt")) else "text"))
            body = tf["text"]
            if rel.endswith(".md"):
                self.rep.ln("**Teljes tartalom:**")
                self.rep.ln()
                self.rep.fence(body)
            else:
                self.rep.fence(body, lang)

    def write_volume3(self):
        r = self.rep
        r.mark("III. kötet: teljes forráskód-dokumentáció")
        r.heading(2, "III. kötet — Teljes fájlonkénti forráskód-dokumentáció")
        r.ln("Ez a kötet a projekt **minden Python-fájlját** (game/, helper/, tests/, main.py) külön alfejezetben "
             "dokumentálja: AST-alapú szerkezet (osztályok, mezők, függvények szignatúrákkal, docstringek, hívott "
             "nevek), modulszintű konstansok, RNG-sorok, valamint a **teljes, sorszámozott forráskód**. "
             "Utána következnek a szöveges konfigurációs/dokumentációs/adatfájlok teljes tartalommal.")
        r.ln()
        group_order = [
            ("main.py", lambda rel: rel == "main.py"),
            ("game (gyökér)", lambda rel: rel.startswith("game/") and rel.count("/") == 1),
            ("game/data", lambda rel: rel.startswith("game/data/")),
            ("game/core", lambda rel: rel.startswith("game/core/")),
            ("game/bosses", lambda rel: rel.startswith("game/bosses/")),
            ("game/render3d", lambda rel: rel.startswith("game/render3d/")),
            ("game/ui", lambda rel: rel.startswith("game/ui/")),
            ("helper", lambda rel: rel.startswith("helper/")),
            ("tests", lambda rel: rel.startswith("tests/")),
        ]
        done: set[str] = set()
        idx = 0
        for gname, pred in group_order:
            files = [self.py_mods[rel] for rel in sorted(self.py_mods) if rel not in done and pred(rel)]
            if not files:
                continue
            done.update(m.rel for m in files)
            idx += 1
            r.mark(f"III/A.{idx} {gname}")
            r.heading(3, f"III.A.{idx} Python csoport: {gname} ({len(files)} fájl)")
            for m in files:
                self.write_py_file_doc(m)
        rest = [self.py_mods[rel] for rel in sorted(self.py_mods) if rel not in done]
        if rest:
            idx += 1
            r.mark(f"III/A.{idx} egyéb Python")
            r.heading(3, f"III.A.{idx} Python csoport: egyéb ({len(rest)} fájl)")
            for m in rest:
                self.write_py_file_doc(m)
        self.write_text_files()

    # -- Volume IV appendices ------------------------------------------------
    def write_appendix_rng(self):
        r = self.rep
        r.mark("IV/A függelék: RNG-audit")
        r.heading(2, "IV/A függelék — Teljes RNG-audit (minden véletlenhívás, esély és súly)")
        r.ln("Minden Python-fájl minden olyan sora, amely véletlenhívásra (`random`, `rng`, `randint`, `uniform`, "
             "`choice`, `shuffle`, `chance`, `roll`, `dice`, `crit`, `drop`, `spawn`, `weight`/`WEIGHTS` stb.) utal. "
             "A találatokat `>>` jelöli, a környezet 2 sor előtte és 2 sor utána. A szakaszok fájlonként következnek.")
        r.ln()
        total_files = 0
        total_hits = 0
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            if not m.rng_lines:
                continue
            total_files += 1
            total_hits += len(m.rng_lines)
            r.ln(f"#### RNG-audit: `{rel}` ({len(m.rng_lines)} találat)")
            r.ln()
            raw = m.raw
            hit_lines = {no for no, _ in m.rng_lines}
            intervals: list[tuple[int, int]] = []
            for no, _ in m.rng_lines:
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
            r.fence("\n".join(out), "python")
        r.ln(f"**RNG-audit összesítés:** {total_files} fájl, {total_hits:,} találat.")
        r.ln()

    def write_appendix_numeric(self):
        r = self.rep
        r.mark("IV/B függelék: numerikus konstans- és egyensúly-audit")
        r.heading(2, "IV/B függelék — Teljes numerikus konstans- és egyensúly-audit")
        r.ln("Minden Python-fájl minden olyan sora, amely számjegyet tartalmaz (koordináták, méretek, sebzésértékek, "
             "esélyek, időzítők, képesség-számok, költségek, tesztelvárások stb.), 1 sor előzetes és 1 sor utólagos "
             "kontextussal. A találatokat `>>` jelöli. Ez a függelék a játék összes számszerű paraméterének "
             "ellenőrizhető forráslistája.")
        r.ln()
        total_files = 0
        total_hits = 0
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            if not m.num_lines:
                continue
            total_files += 1
            total_hits += len(m.num_lines)
            r.ln(f"#### Numerikus audit: `{rel}` ({len(m.num_lines)} találat, {m.n_lines} sor)")
            r.ln()
            raw = m.raw
            hit_lines = {no for no, _ in m.num_lines}
            intervals: list[tuple[int, int]] = []
            for no, _ in m.num_lines:
                a = max(1, no - 1)
                b = min(len(raw), no + 1)
                if intervals and a <= intervals[-1][1] + 1:
                    intervals[-1] = (intervals[-1][0], max(intervals[-1][1], b))
                else:
                    intervals.append((a, b))
            out = []
            for a, b in intervals:
                for no in range(a, b + 1):
                    marker = ">>" if no in hit_lines else "  "
                    out.append(f"{no:5d} {marker} {raw[no - 1].rstrip()}")
            r.fence("\n".join(out), "python")
        r.ln(f"**Numerikus audit összesítés:** {total_files} fájl, {total_hits:,} találat.")
        r.ln()

    def write_appendix_numeric_tokens(self):
        r = self.rep
        r.mark("IV/E függelék: numerikus token-tár")
        r.heading(2, "IV/E függelék — Numerikus token-tár (minden számérték előfordulása fájlonként)")
        r.ln("Minden Python-fájl minden olyan számszerű literálja (egész és tizedes érték, pl. `32`, `0.12`, `7.5`), "
             "amely a forrásban előfordul, a hozzá tartozó sorral és az őt tartalmazó függvénnyel/osztállyal. "
             "A táblázat a játék minden egyensúlyi, méret-, időzítés-, ár- és teszt-értékének egy helyen "
             "áttekinthető jegyzéke.")
        r.ln()
        tok_re = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")
        total = 0
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            lines = m.raw
            func_ranges = sorted(
                [(f["line"], f["end_line"], f["qual"]) for f in m.functions],
                key=lambda x: (x[1] - x[0]),
            )

            def owner(line_no: int) -> str:
                for a, b, q in func_ranges:
                    if a <= line_no <= b:
                        return q
                return "(modulszint)"

            rows = []
            for idx, line in enumerate(lines, 1):
                tokens = tok_re.findall(line)
                if not tokens:
                    continue
                own = owner(idx)
                code = line.strip()
                for tok in tokens:
                    rows.append([str(idx), own, tok, trunc(code, 150)])
            if not rows:
                continue
            total += len(rows)
            r.ln(f"#### Numerikus tokenek: `{rel}` ({len(rows)} token, {m.n_lines} sor)")
            r.ln()
            r.table(["Sor", "Függvény / osztály", "Érték", "Sor tartalma"], rows)
        r.ln(f"**Numerikus tokenek összesen:** {total:,}.")
        r.ln()

    def write_appendix_inventory(self):
        r = self.rep
        r.mark("IV/C függelék: projektfájl-jegyzék")
        r.heading(2, "IV/C függelék — Teljes projektfájl-jegyzék SHA-256 hash-ekkel")
        r.ln("A projekt minden fájlja a build/, dist/, .git/ és a generált riport-könyvtárak nélkül.")
        r.ln()
        rows = []
        total = 0
        for i, fi in enumerate(self.all_files, 1):
            p: Path = fi["path"]
            total += fi["size"]
            sha = sha256_file(p)
            ext = p.suffix.lower()
            ls = "–"
            if ext in TEXT_EXTS or p.name in ("LICENSE", "gradlew"):
                try:
                    ls = str(len(read_lines(p)))
                except Exception:
                    ls = "–"
            rows.append([str(i), fi["rel"], str(fi["size"]), ls, sha])
        r.table(["#", "Útvonal", "Bájt", "Sor", "SHA-256"], rows)
        r.ln(f"**Összes bájt:** {total:,} ({total / 1048576:.2f} MiB), fájlok: {len(self.all_files):,}")
        r.ln()

    def write_appendix_calls(self):
        r = self.rep
        r.mark("IV/D függelék: hívási és import-gráf")
        r.heading(2, "IV/D függelék — Import- és hívásgráf, teszt- és szövegkatalógus")
        r.heading(3, "Modulok importjai")
        rows = []
        for rel in sorted(self.py_mods):
            m = self.py_mods[rel]
            local = [i for i in m.imports if i.startswith("game")]
            local += [f"{a}.{b}" for a, b in m.imports_from if a.startswith("game")]
            ext = [i for i in m.imports if not i.startswith("game")]
            rows.append([rel, ", ".join(local) or "–", ", ".join(ext) or "–"])
        r.table(["Modul", "Projekt-belső importok", "Külső/stdlib importok"], rows)
        r.heading(3, "Tesztkatalógus")
        self.ph_test_catalog()
        r.heading(3, "Szöveges literálok a játék kódjában")
        self.ph_string_catalog()

    # -- chapters ------------------------------------------------------------
    def write_chapters(self):
        r = self.rep
        if not CHAPTERS_DIR.exists():
            print(f"[warn] chapters dir missing: {CHAPTERS_DIR}", file=sys.stderr)
            return
        for p in sorted(CHAPTERS_DIR.glob("*.md")):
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
                m = re.match(r"^\s*\{\{(GEN|METHOD|LINES|GREP|CLASS):(.+?)\}\}\s*$", line)
                if not m:
                    buf.append(line)
                    continue
                if buf:
                    r.ln("\n".join(buf))
                    buf = []
                kind, arg = m.group(1), m.group(2)
                try:
                    if kind == "GEN":
                        out = self.get_placeholder(arg)
                        if out:
                            r.ln(out)
                    elif kind == "METHOD":
                        parts = arg.split(":")
                        rel, name = parts[0].strip(), parts[1].strip()
                        occ = int(parts[2]) if len(parts) > 2 else 0
                        self.quote_function(rel, name, occ)
                    elif kind == "LINES":
                        parts = arg.split(":")
                        self.quote_lines(parts[0].strip(), int(parts[1]), int(parts[2]))
                    elif kind == "GREP":
                        parts = arg.split(":", 1)
                        self.grep_lines(parts[0].strip(), parts[1])
                    elif kind == "CLASS":
                        parts = arg.split(":")
                        self.quote_class(parts[0].strip(), parts[1].strip())
                except Exception as e:
                    print(f"[warn] placeholder failed {line.strip()}: {e}", file=sys.stderr)
                    r.ln(f"> *Hiba a(z) `{line.strip()}` feldolgozásakor: {e}*")
                    r.ln()
            if buf:
                r.ln("\n".join(buf))

    # -- main ----------------------------------------------------------------
    def build(self):
        t0 = time.time()
        print(f"[1/4] Projekt bejarasa: {self.root}")
        self.scan()
        self.scan_project_inventory()
        print(f"      {len(self.py_mods)} python fajl, {len(self.text_files)} szoveges fajl, {len(self.all_files)} projektfajl")
        r = self.rep
        r.mark("Kezdet (fejléc + TOC)")
        self.write_chapters()
        self.write_volume3()
        self.write_appendix_rng()
        self.write_appendix_numeric()
        self.write_appendix_inventory()
        self.write_appendix_calls()
        self.write_appendix_numeric_tokens()
        r.mark("IV/F függelék: konstansok, osztályok, eszközök")
        r.heading(2, "IV/F függelék — Konstansok, osztályok és eszközkatalógus")
        r.heading(3, "Modulszintű konstansok és változók teljes jegyzéke")
        self.ph_constants_index()
        r.heading(3, "Osztályjegyzék (game/, helper/, main.py)")
        self.ph_class_index()
        r.heading(3, "Eszköz- és adatfájl-katalógus (assets/)")
        self.ph_asset_summary()
        body_end = r.size
        r.mark("Vége")
        r.close()

        print("[2/4] Fejléc es tartalomjegyzek")
        header_path = self.out.with_suffix(".head.tmp")
        body_path = self.out
        tmp_path = self.out.with_suffix(".body.tmp")
        with header_path.open("w", encoding="utf-8", newline="\n") as hf:
            def hw(s=""):
                hf.write(s + "\n")

            hw("# Shattered Baldurs' Dungeon — Teljes forráskód-riport")
            hw()
            hw("**Készült:** 2026-12-15  ")
            hw(f"**Projekt gyökere:** `{self.root}`  ")
            hw(f"**Kimeneti fájl:** `{self.out}`  ")
            hw("**Repository:** `https://github.com/ReuDav/ShatteredBaldursDungeon`  ")
            hw("**Jelleg:** statikus forráselemző referencia-riport a saját játék teljes forrásából (futás nélkül)")
            hw()
            hw("> Ez a riport a Shattered Baldurs' Dungeon Pygame-projekt teljes Python-forrását (game/, helper/, tests/, main.py), ")
            hw("> szöveges konfigurációit, dokumentációját és adatfájljait dolgozza fel. Minden állítás a fájlokból, ")
            hw("> az AST-elemzésből és az adatmodulokból származik. A III. kötet minden Python-fájl teljes, sorszámozott ")
            hw("> forrását és AST-szerkezetét tartalmazza; a IV. függelékek az RNG-hívásokat, a numerikus paramétereket, ")
            hw("> a fájl-hash-eket és a hívásgráfot gyűjtik össze. A generátor: `helper/generate_own_source_report.py`. ")
            hw("> A projekt forrásfájljaiban semmilyen módosítás nem történt, és nem készült git commit.")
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
        print(f"      Futasido: {time.time() - t0:.1f} s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    gen = Generator(ROOT, out)
    gen.build()


if __name__ == "__main__":
    main()
