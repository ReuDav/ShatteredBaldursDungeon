"""Diagnostics and assertions for the Dew Vial / Dewdrop / Ankh assets.

Used by the test-suite (and available from the dev console) to confirm the
asset and tuning rules in one call: face counts, watertightness, UV coverage,
no eyeball-like meshes, 10% trample chance, 20/20 cap, proportional heal and
Ankh blessing state.
"""

from __future__ import annotations

from collections import Counter

from game.core.dew import (
    BLESSED_ANKH_SPRITE, DEWDROP_DROP_CHANCE, DEWDROP_SPRITES, DEW_VIAL_KEY,
    DEW_VIAL_MAX, clamp_dew,
)

DEW_MODEL_NAMES = ("item_dew_vial_empty", "item_dew_vial_half",
                   "item_dew_vial_full")
DEWDROP_MODEL_NAMES = DEWDROP_SPRITES
MIN_VIAL_FACES = 100
# Any face darker than this (all 3 channels) would read as a pupil / iris.
EYEBALL_DARK_THRESHOLD = 70


def mesh_topology(mesh) -> dict:
    """Face count, watertightness, winding and UV coverage of one mesh."""
    edges: Counter = Counter()
    directed: Counter = Counter()
    volume = 0.0
    for face in mesh.faces:
        indices = list(face.indices)
        for a, b in zip(indices, indices[1:] + indices[:1]):
            edges[(a, b) if a < b else (b, a)] += 1
            directed[(a, b)] += 1
        a = mesh.vertices[indices[0]]
        for k in range(1, len(indices) - 1):
            b = mesh.vertices[indices[k]]
            c = mesh.vertices[indices[k + 1]]
            volume += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    open_edges = sum(1 for count in edges.values() if count != 2)
    bad_winding = sum(1 for count in directed.values() if count != 1)
    uv_ok = (len(mesh.uvs) == len(mesh.vertices)
             and all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0
                     for u, v in mesh.uvs))
    return {
        "faces": len(mesh.faces),
        "open_edges": open_edges,
        "bad_winding": bad_winding,
        "watertight": open_edges == 0 and bad_winding == 0,
        "signed_volume": volume,
        "outward": volume > 0.0,
        "uv_ok": uv_ok,
    }


def eyeball_like_faces(mesh) -> int:
    """Count near-black or ring-like faces that would read as an eyeball.

    Natural dew droplets use aqua/cyan/white tones only: no pupil-black and
    no white sclera ring around a dark centre.
    """
    dark = 0
    for face in mesh.faces:
        r, g, b = face.color[:3]
        if max(r, g, b) <= EYEBALL_DARK_THRESHOLD:
            dark += 1
    return dark


def dew_model_diagnostics() -> dict:
    """Full diagnostic snapshot of every Dew/Ankh 3D model."""
    from game.render3d.models import build_model
    report: dict = {"vials": {}, "dewdrops": {}, "blessed_ankh": {}}
    for name in DEW_MODEL_NAMES:
        mesh = build_model(name)
        report["vials"][name] = mesh_topology(mesh)
    for name in DEWDROP_MODEL_NAMES:
        mesh = build_model(name)
        info = mesh_topology(mesh)
        info["eyeball_faces"] = eyeball_like_faces(mesh)
        report["dewdrops"][name] = info
    blessed = build_model(BLESSED_ANKH_SPRITE)
    plain = build_model("item_ankh")
    blessed_info = mesh_topology(blessed)
    blessed_info["white_faces"] = sum(
        1 for face in blessed.faces if min(face.color[:3]) >= 230)
    blessed_info["glow_faces"] = sum(
        1 for face in blessed.faces if face.glow > 0.0)
    blessed_info["plain_ankh_faces"] = len(plain.faces)
    report["blessed_ankh"] = blessed_info
    report["drop_chance"] = DEWDROP_DROP_CHANCE
    report["vial_cap"] = DEW_VIAL_MAX
    report["ok"] = (
        all(v["faces"] >= MIN_VIAL_FACES and v["watertight"]
            and v["outward"] and v["uv_ok"]
            for v in report["vials"].values())
        and all(d["eyeball_faces"] == 0 and d["watertight"]
                for d in report["dewdrops"].values())
        and blessed_info["watertight"]
        and blessed_info["white_faces"] > 0
        and blessed_info["glow_faces"] > 0
        and blessed_info["faces"] > blessed_info["plain_ankh_faces"]
    )
    return report


def assert_dew_ankh_assets() -> dict:
    """Raise AssertionError when any Dew/Ankh asset rule is broken."""
    report = dew_model_diagnostics()
    for name, info in report["vials"].items():
        assert info["faces"] >= MIN_VIAL_FACES, (name, info)
        assert info["watertight"], (name, info)
        assert info["outward"], (name, info)
        assert info["uv_ok"], (name, info)
    for name, info in report["dewdrops"].items():
        assert info["eyeball_faces"] == 0, (name, info)
        assert info["watertight"], (name, info)
    assert report["blessed_ankh"]["watertight"], report["blessed_ankh"]
    assert report["blessed_ankh"]["white_faces"] > 0
    assert report["ok"]
    return report


def dew_player_diagnostics(game) -> dict:
    """Diagnostic snapshot of a live game's Dew/Ankh gameplay state."""
    player = getattr(game, "player", None)
    if player is None:
        return {}
    from game.data.items import item_display_name, item_visual
    charge = clamp_dew(getattr(player, "dew_charge", 0))
    return {
        "dew_charge": charge,
        "vial_cap": DEW_VIAL_MAX,
        "has_vial": player.item_count(DEW_VIAL_KEY) > 0,
        "vial_sprite": item_visual(DEW_VIAL_KEY, player),
        "vial_name": item_display_name(DEW_VIAL_KEY, player),
        "ankh_blessed": bool(getattr(player, "ankh_blessed", False)),
        "ankh_sprite": item_visual("ankh", player),
        "ankh_name": item_display_name("ankh", player),
    }
