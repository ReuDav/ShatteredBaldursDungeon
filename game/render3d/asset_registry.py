"""Runtime registry for imported 3D Stack assets.

The importer (``tools/import_3dstack.py``) writes renderer-native meshes to
``assets/models/<category>/<asset_id>.json`` and lists them in
``assets/models/index.json``.  ``assets/models/registry.json`` maps existing
game sprite keys (and ``item_3dstack_*`` aliases) to imported ``asset_id``s.

Resolution order for an asset directory:
  1. ``sys._MEIPASS/assets/models`` (PyInstaller build)
  2. ``<exe dir>/assets/models`` (side-by-side install)
  3. ``<cwd>/assets/models``
  4. the source tree ``<project>/assets/models``

Every lookup is cached and never raises: a missing/corrupt/failed-validation
asset returns ``None`` so ``models.build_model`` can fall back to the
procedural builder.  Validation enforces ``yaw == 0`` and a zero ground pivot
so a bad import cannot make Goo or another creature sink into water/floor.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path

from game.render3d.geometry import Face, Mesh

FORMAT = "sbd-mesh-v1"
REGISTRY_FORMAT = "sbd-asset-registry-v1"

_STATE: dict | None = None
_MESH_CACHE: dict[str, Mesh | None] = {}
_ERRORS: dict[str, str] = {}


def _source_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _models_dir_candidates() -> list[Path]:
    bases: list[Path] = []
    packaged = getattr(sys, "_MEIPASS", None)
    if packaged:
        bases.append(Path(packaged))
    executable = getattr(sys, "executable", "") or ""
    if executable:
        bases.append(Path(os.path.abspath(executable)).parent)
    try:
        bases.append(Path(os.getcwd()))
    except OSError:
        pass
    bases.append(_source_root())
    seen = set()
    candidates: list[Path] = []
    for base in bases:
        candidate = base / "assets" / "models"
        key = str(candidate).lower()
        if key in seen:
            continue
        seen.add(key)
        candidates.append(candidate)
    return candidates


def models_dir() -> Path | None:
    """First candidate directory that contains ``index.json``."""
    candidates = _models_dir_candidates()
    for candidate in candidates:
        if (candidate / "index.json").is_file():
            return candidate
    return None


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _load_state() -> dict:
    global _STATE
    if _STATE is not None:
        return _STATE
    state = {"root": None, "index": {}, "bindings": {}, "registry": {}}
    root = models_dir()
    if root is not None:
        state["root"] = root
        try:
            index = _read_json(root / "index.json")
            if isinstance(index, dict) and index.get("format") == FORMAT:
                assets = index.get("assets")
                if isinstance(assets, dict):
                    state["index"] = assets
        except Exception as exc:
            _ERRORS["index.json"] = f"{type(exc).__name__}: {exc}"
        try:
            registry_path = root / "registry.json"
            if registry_path.is_file():
                registry = _read_json(registry_path)
                if isinstance(registry, dict):
                    state["registry"] = registry
                    bindings = registry.get("sprite_bindings")
                    if isinstance(bindings, dict):
                        state["bindings"] = {
                            str(sprite): str(asset_id)
                            for sprite, asset_id in bindings.items()
                            if isinstance(sprite, str) and isinstance(asset_id, str)
                        }
        except Exception as exc:
            _ERRORS["registry.json"] = f"{type(exc).__name__}: {exc}"
    _STATE = state
    return state


def clear_cache() -> None:
    """Drop all parsed indexes, bindings and meshes (tests / hot reload)."""
    global _STATE
    _STATE = None
    _MESH_CACHE.clear()
    _ERRORS.clear()


def load_index() -> dict:
    return dict(_load_state()["index"])


def load_bindings() -> dict[str, str]:
    return dict(_load_state()["bindings"])


def load_registry() -> dict:
    return dict(_load_state()["registry"])


def last_errors() -> dict[str, str]:
    return dict(_ERRORS)


def resolve_asset_id(sprite: str) -> str | None:
    """Return the imported asset_id bound to ``sprite``, or None."""
    state = _load_state()
    bound = state["bindings"].get(sprite)
    if bound and bound in state["index"]:
        return bound
    # Explicit alias fallback: a sprite named exactly like an imported asset.
    if sprite in state["index"]:
        return sprite
    return None


def has_asset(sprite: str) -> bool:
    """True when ``sprite`` resolves to a valid, loadable imported mesh."""
    return asset_mesh(sprite) is not None


def _validate_and_build(data: dict, expected_asset_id: str) -> Mesh:
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unknown runtime format")
    if data.get("asset_id") != expected_asset_id:
        raise ValueError("asset_id mismatch")
    verts = data.get("vertices")
    faces = data.get("faces")
    if not isinstance(verts, list) or not isinstance(faces, list) or not verts or not faces:
        raise ValueError("empty mesh")
    parsed_verts = []
    for vertex in verts:
        if not isinstance(vertex, (list, tuple)) or len(vertex) != 3:
            raise ValueError("malformed vertex")
        x, y, z = vertex
        if not all(isinstance(c, (int, float)) and math.isfinite(c) for c in (x, y, z)):
            raise ValueError("non-finite vertex")
        parsed_verts.append((float(x), float(y), float(z)))
    norm = data.get("normalization") or {}
    if abs(float(norm.get("yaw_deg", 1.0))) > 1e-9:
        raise ValueError("yaw is not 0")
    if abs(min(v[2] for v in parsed_verts)) > 1e-4:
        raise ValueError("ground anchor is not 0")
    parsed_faces = []
    for face in faces:
        if not isinstance(face, dict):
            raise ValueError("malformed face")
        idx = face.get("indices")
        color = face.get("color")
        if not isinstance(idx, (list, tuple)) or len(idx) < 3:
            raise ValueError("face needs at least 3 indices")
        if any(not isinstance(i, int) or i < 0 or i >= len(parsed_verts) for i in idx):
            raise ValueError("face index out of range")
        if not isinstance(color, (list, tuple)) or len(color) != 3:
            raise ValueError("malformed color")
        rgb = tuple(max(0, min(255, int(c))) for c in color)
        glow = float(face.get("glow", 0.0) or 0.0)
        parsed_faces.append(Face(tuple(idx), rgb, glow))  # type: ignore[arg-type]
    return Mesh(parsed_verts, parsed_faces)


def _load_asset(asset_id: str) -> Mesh | None:
    state = _load_state()
    root = state["root"]
    entry = state["index"].get(asset_id)
    if root is None or not isinstance(entry, dict):
        return None
    rel = entry.get("file")
    if not isinstance(rel, str) or not rel:
        _ERRORS[asset_id] = "index entry has no file"
        return None
    # Keep the lookup inside the models directory.
    path = (root / rel).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        _ERRORS[asset_id] = "asset path escapes models directory"
        return None
    if not path.is_file():
        _ERRORS[asset_id] = f"missing file: {rel}"
        return None
    try:
        # Git may check the text out with Windows line ends; the sum is over LF.
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        expected_sha = entry.get("sha256")
        if expected_sha and hashlib.sha256(raw).hexdigest() != expected_sha:
            _ERRORS[asset_id] = "sha256 differs from index.json"
            return None
        data = json.loads(raw.decode("utf-8"))
        mesh = _validate_and_build(data, asset_id)
    except Exception as exc:
        _ERRORS[asset_id] = f"{type(exc).__name__}: {exc}"
        return None
    return mesh


def asset_mesh(sprite: str) -> Mesh | None:
    """Cached ``Mesh`` for a sprite bound to an imported asset, else None."""
    asset_id = resolve_asset_id(sprite)
    if asset_id is None:
        return None
    if asset_id in _MESH_CACHE:
        return _MESH_CACHE[asset_id]
    mesh = _load_asset(asset_id)
    _MESH_CACHE[asset_id] = mesh
    return mesh


def asset_mesh_by_id(asset_id: str) -> Mesh | None:
    """Cached ``Mesh`` for an explicit ``asset_id``, else None."""
    state = _load_state()
    if asset_id not in state["index"]:
        return None
    if asset_id in _MESH_CACHE:
        return _MESH_CACHE[asset_id]
    mesh = _load_asset(asset_id)
    _MESH_CACHE[asset_id] = mesh
    return mesh


def asset_info(asset_id: str) -> dict | None:
    """Index metadata for an imported asset (copy), or None."""
    entry = _load_state()["index"].get(asset_id)
    return dict(entry) if isinstance(entry, dict) else None
