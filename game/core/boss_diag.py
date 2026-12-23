"""Boss/floor refactor diagnostics: logs and assertions.

Every check logs a ``[diag]`` line (so a normal game run records the result)
and returns a small dict with ``ok`` plus the measured values.  The tests in
``tests/test_floor25_boss_refactor.py`` assert on the ``ok`` flags.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core.world import FLOOR, STAIRS
from game.data.zones import BOSS_FLOORS, boss_for


def _log(engine, message: str) -> None:
    log = getattr(engine, "log", None)
    if log is not None:
        log.add(f"[diag] {message}", "system")


# --- 1. Floor 25 / 26 Yog-Dzewa assignment --------------------------------
def verify_floor25_has_no_yog(level, engine=None) -> dict:
    entities = list(getattr(level, "entities", ()) or ())
    yog_entities = [e for e in entities
                    if getattr(e, "boss_key", "") == "yog_dzewa"
                    or type(e).__name__ in ("YogDzewa", "YogFist")
                    or getattr(e, "fist_key", "")]
    boss = getattr(level, "boss", None)
    triggers = bool(getattr(level, "boss_encounter_started", False))
    info = {
        "floor": int(getattr(level, "floor", 25)),
        "boss_for": boss_for(25),
        "boss_present": boss is not None,
        "yog_entities": len(yog_entities),
        "exit_locked": bool(getattr(level, "exit_locked", False)),
        "boss_floor_flag": bool(getattr(level, "boss_floor", False)),
        "boss_triggered": triggers,
    }
    info["ok"] = (
        info["boss_for"] is None
        and not info["boss_present"]
        and info["yog_entities"] == 0
        and not info["exit_locked"]
        and not info["boss_floor_flag"]
        and (engine is None or not getattr(engine, "boss_encounter_started", False))
    )
    _log(engine, f"19. szint? nem: 25. szint Yog-Dzewa nélkül: "
                 f"boss={info['boss_present']}, yog entitás="
                 f"{info['yog_entities']}, zárva={info['exit_locked']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_yog_sole_floor(level, engine=None) -> dict:
    yog_floors = sorted(f for f, key in BOSS_FLOORS.items() if key == "yog_dzewa")
    boss = getattr(level, "boss", None)
    info = {
        "floor": int(getattr(level, "floor", 0)),
        "yog_floor_list": yog_floors,
        "boss_key": getattr(boss, "boss_key", None),
        "boss_for_26": boss_for(26),
    }
    info["ok"] = (
        yog_floors == [26]
        and info["floor"] == 26
        and info["boss_key"] == "yog_dzewa"
        and info["boss_for_26"] == "yog_dzewa"
    )
    _log(engine, f"26. szint az egyetlen Yog-Dzewa szint: "
                 f"list={yog_floors}, boss={info['boss_key']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


# --- 2. Floor 20 bookshelves and chasm landing ----------------------------
def verify_floor20_has_bookshelves(level, engine=None) -> dict:
    shelves = list(getattr(level, "bookshelves", ()) or ())
    wall_shelves = sum(
        1 for shelf in shelves
        if 0 <= shelf.tx < level.w and 0 <= shelf.ty < level.h
        and level.blocks_sight(shelf.tx, shelf.ty))
    info = {
        "floor": int(getattr(level, "floor", 0)),
        "bookshelves": len(shelves),
        "wall_colliders": wall_shelves,
    }
    info["ok"] = len(shelves) > 0 and wall_shelves == len(shelves)
    _log(engine, f"20. szint könyvespolcok: {len(shelves)} (fal-"
                 f"ütközés {wall_shelves}) -> {'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_chasm_landing(level, landing: dict | None, engine=None) -> dict:
    """Check a chasm drop tile is inside the entrance-stairs surround."""
    info = {"ok": False, "entrance_tile": None, "spot_tile": None,
            "distance": None, "boss_distance_tiles": None}
    if not landing:
        _log(engine, "szakadék-leszállás: nincs rögzített adat -> HIBA")
        return info
    ex, ey = landing.get("entrance_tile", (None, None))
    tx, ty = landing.get("spot_tile", (None, None))
    if None in (ex, ey, tx, ty):
        return info
    distance = max(abs(tx - ex), abs(ty - ey))
    boss = getattr(level, "boss", None)
    boss_gap = (math.hypot((tx + 0.5) * TILE - boss.x,
                           (ty + 0.5) * TILE - boss.y) / TILE
                if boss is not None else float("inf"))
    info.update({
        "entrance_tile": (ex, ey), "spot_tile": (tx, ty),
        "distance": distance, "boss_distance_tiles": boss_gap,
    })
    info["ok"] = (distance <= 2
                  and landing.get("distance_from_entrance", distance) <= 2
                  and (boss is None or boss_gap >= 6.0)
                  and level.tile(tx, ty) in (FLOOR, STAIRS))
    _log(engine, f"20. szint szakadék-leszállás: ({tx},{ty}) a bejárattól "
                 f"{distance} csempe, főnöktől {boss_gap:.1f} csempe -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_throne_lock(boss, engine=None) -> dict:
    tile = getattr(boss, "throne_tile", None)
    pos = getattr(boss, "throne_pos", None)
    on_throne = bool(
        tile is not None and pos is not None
        and (int(boss.x // TILE), int(boss.y // TILE)) == tuple(tile)
        and abs(boss.x - pos[0]) < 1e-6 and abs(boss.y - pos[1]) < 1e-6)
    info = {
        "throne_tile": tile,
        "shielded": bool(getattr(boss, "throne_shielded", False)),
        "on_throne": on_throne,
        "violations": int(getattr(boss, "throne_lock_violations", 0)),
        "immobile": bool(getattr(boss, "immobile", False)),
    }
    info["ok"] = (tile is not None and on_throne
                  and info["violations"] == 0
                  and (not info["shielded"] or info["immobile"]))
    _log(engine, f"Törp Király trónzár: trón={tile}, a trónon={on_throne}, "
                 f"sértések={info['violations']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_dead_king_zero_minions(boss, engine, spawned_after_death: int = 0) -> dict:
    corpses = 0
    level = getattr(engine, "level", None) if engine is not None else None
    if level is not None:
        corpses = sum(1 for c in getattr(level, "corpses", ())
                      if getattr(c, "monster_key", "") in ("royal_ghoul", "ghoul_dwarf"))
    info = {
        "alive": bool(getattr(boss, "alive", True)),
        "summons_locked": bool(getattr(boss, "summons_locked", False)),
        "spawned_after_death": spawned_after_death,
        "blocked_requests": int(getattr(boss, "minion_spawns_blocked", 0)),
        "ghoul_corpses": corpses,
    }
    info["ok"] = (not info["alive"] and info["summons_locked"]
                  and spawned_after_death == 0 and corpses == 0)
    _log(engine, f"Törp Király halál utáni idézés: zárolva="
                 f"{info['summons_locked']}, új ghoul={spawned_after_death}, "
                 f"blokkolt kérés={info['blocked_requests']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


# --- 3. Godmode phase breakpoints -----------------------------------------
def godmode_gate_table() -> dict:
    from game.bosses.dm300 import DM300
    from game.bosses.dwarf_king import DwarfKing
    from game.bosses.goo import Goo
    from game.bosses.tengu import Tengu
    from game.bosses.yog_dzewa import YogDzewa
    return {
        "goo": bool(Goo.godmode_phase_gated),
        "tengu": bool(Tengu.godmode_phase_gated),
        "dm300": bool(DM300.godmode_phase_gated),
        "dwarf_king": bool(DwarfKing.godmode_phase_gated),
        "yog_dzewa": bool(YogDzewa.godmode_phase_gated),
    }


def verify_godmode_gate_table(engine=None) -> dict:
    table = godmode_gate_table()
    info = {"table": table,
            "ok": (table["goo"] is False and table["tengu"] is False
                   and table["dm300"] and table["dwarf_king"]
                   and table["yog_dzewa"])}
    _log(engine, f"Godmode fázis-kapuk: {table} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


# --- 4. Gate-sinking cutscene ---------------------------------------------
def verify_gate_cutscene(info: dict | None, engine=None) -> dict:
    info = info or {}
    dist = info.get("distance_tiles")
    gates = int(info.get("gate_count", 0) or 0)
    yaw = float(info.get("camera_yaw", 0.0) or 0.0)
    pitch = float(info.get("camera_pitch", 0.0) or 0.0)
    side_dot = None
    hero_target = info.get("hero_target")
    gate_pos = info.get("gate")
    if hero_target is not None and gate_pos is not None:
        dx = float(gate_pos[0]) - float(hero_target[0])
        dy = float(gate_pos[1]) - float(hero_target[1])
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        side_dot = abs(math.sin(yaw) * ux + math.cos(yaw) * uy)
    final_sink = float(info.get("gate_sink_final", 0.0) or 0.0)
    gates_total = int(info.get("gates_total", gates) or 0)
    gates_sunk = int(info.get("gates_sunk", 0) or 0)
    monotonic = info.get("sink_monotonic", True) is True
    gate_explosions = int(info.get("gate_explosions", 0) or 0)
    gate_remnants = int(info.get("gate_remnants", 0) or 0)
    gate_blocks_left = int(info.get("gate_blocks_left", 0) or 0)
    angle_ok = (side_dot is not None and 0.05 <= side_dot <= 0.70
                and 15.0 <= pitch <= 60.0)
    sink_ok = (final_sink >= 0.999 and gates_total == gates
               and gates_sunk == gates_total and monotonic
               and gate_explosions == 0 and gate_remnants == 0
               and gate_blocks_left == 0)
    ok = (dist is not None and 3.0 - 0.05 <= float(dist) <= 5.0 + 0.05
          and gates > 0 and info.get("all_sunk_together") is True
          and info.get("finished") is True and angle_ok and sink_ok)
    out = {"ok": ok, "distance_tiles": dist, "gate_count": gates,
           "camera_yaw": yaw, "camera_pitch": pitch, "side_dot": side_dot,
           "gate_sink_final": final_sink, "gates_sunk": gates_sunk,
           "gates_total": gates_total, "sink_monotonic": monotonic,
           "gate_explosions": gate_explosions, "gate_remnants": gate_remnants,
           "gate_blocks_left": gate_blocks_left,
           "all_sunk_together": info.get("all_sunk_together")}
    _log(engine, f"Kapu-süllyedés jelenet: hős-kapu távolság={dist}, "
                 f"kapuk={gates}, süllyedés={gates_sunk}/{gates_total} "
                 f"vég={final_sink:.2f} monoton={monotonic}, kamera "
                 f"yaw={yaw:.2f} oldal-eltérés={side_dot} pitch={pitch:.1f} "
                 f"-> {'OK' if ok else 'HIBA'}")
    _log(engine, f"Kapu-eltávolítás: robbanás={gate_explosions}, "
                 f"maradék blokk={gate_blocks_left}, törmelék={gate_remnants} -> "
                 f"{'OK' if gate_explosions == 0 and gate_remnants == 0 and gate_blocks_left == 0 else 'HIBA'}")
    return out


# --- 5. DM-300 order and one-shot Boss Slain ------------------------------
def verify_dm300_explosion_before_boss_slain(engine) -> dict:
    order = list(getattr(engine, "boss_death_order", []) or [])
    explosion = getattr(engine, "boss_death_explosion", None) or {}
    calls = [t for key, t in getattr(engine, "boss_slain_calls", []) or []
             if key == "dm300"]
    seq = getattr(engine, "boss_death_sequence", None) or {}
    exploded = bool(explosion.get("exploded"))
    completed = bool(explosion.get("completed"))
    explosion_t = float(explosion.get("time", -1.0))
    slain_t = calls[-1] if calls else -1.0
    info = {
        "order": order, "exploded": exploded, "completed": completed,
        "gate_sink_done": bool(seq.get("gate_sink_done")),
        "explosion_time": explosion_t, "boss_slain_time": slain_t,
        "explosion_before_slain": explosion_t >= 0 and slain_t >= explosion_t,
    }
    info["ok"] = (order == ["explosion", "boss_slain"] and exploded
                  and completed and info["gate_sink_done"]
                  and info["explosion_before_slain"])
    _log(engine, f"DM-300 sorrend: {order}, robbanás={exploded}/"
                 f"{completed} t={explosion_t:.2f}, Boss Slain t={slain_t:.2f}"
                 f" -> {'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_boss_slain_once(engine, boss_key: str) -> dict:
    counts = dict(getattr(engine, "boss_slain_counts", {}) or {})
    calls = sum(1 for key, _t in getattr(engine, "boss_slain_calls", []) or []
                if key == boss_key)
    count = counts.get(boss_key, 0)
    info = {"key": boss_key, "count": count, "calls": calls,
            "ok": count == 1 and calls == 1}
    _log(engine, f"Boss Slain ({boss_key}): play count={count}, hívás={calls} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_dm300_spawn(info: dict | None, engine=None) -> dict:
    info = info or {}
    opposite = bool(info.get("opposite"))
    clearance = bool(info.get("clearance"))
    hero = info.get("hero")
    boss = info.get("boss")
    center = info.get("arena_center")
    dist = info.get("distance_tiles")
    opposite_quadrant = True
    if hero is not None and boss is not None and center is not None:
        opposite_quadrant = ((hero[0] - center[0]) * (boss[0] - center[0]) <= 0
                             and (hero[1] - center[1]) * (boss[1] - center[1]) <= 0)
    distance_ok = dist is not None and 7.0 <= float(dist) <= 26.0
    ok = (hero is not None and boss is not None and tuple(hero) != tuple(boss)
          and opposite and opposite_quadrant and clearance and distance_ok)
    out = {"ok": ok, "hero": hero, "boss": boss, "opposite": opposite,
           "opposite_quadrant": opposite_quadrant, "clearance": clearance,
           "distance_tiles": dist, "los": info.get("los"),
           "sight_crystal": info.get("sight_crystal")}
    _log(engine, f"DM-300 megjelenés: 4 kristály előtt boss=nincs, "
                 f"hős={hero}, főnök={boss}, ellentétes sarok={opposite}, "
                 f"ellentétes negyed={opposite_quadrant}, távolság={dist} "
                 f"csempe, LOS={info.get('los')}, szabad hely={clearance} -> "
                 f"{'OK' if ok else 'HIBA'}")
    return out


def verify_dm300_toxic_trigger(boss, engine=None) -> dict:
    threshold = float(getattr(boss, "TOXIC_UNREACHABLE_SECONDS", 0.0) or 0.0)
    triggers = int(getattr(boss, "toxic_triggers", 0) or 0)
    cloud = getattr(boss, "toxic_cloud", None) or {}
    stages = tuple(cloud.get("stages", ()) or ())
    first_width = int(cloud.get("width_tiles", 0) or 0)
    life = float(cloud.get("life", 0.0) or 0.0)
    tick_damage = int(cloud.get("tick_damage", 0) or 0)
    fired = triggers > 0 and bool(cloud)
    ok = (abs(threshold - 5.0) < 1e-6 and fired and stages == (1, 3, 4, 6)
          and first_width == 1 and abs(life - 10.0) < 1e-6 and tick_damage == 4)
    out = {"ok": ok, "threshold": threshold, "triggers": triggers,
           "fired": fired, "stages": stages, "first_width": first_width,
           "life": life, "tick_damage": tick_damage}
    _log(engine, f"DM-300 mérgező gáz: küszöb={threshold:.1f} mp elérhetetlen, "
                 f"kiváltva={fired}, szakaszok={stages}, kezdeti "
                 f"szélesség={first_width} csempe, élettartam={life:.0f} mp, "
                 f"sebzés={tick_damage} HP/mp -> {'OK' if ok else 'HIBA'}")
    return out


def verify_stone_break_sfx(engine) -> dict:
    allowed = int(getattr(engine, "stone_break_sfx_allowed", 0) or 0)
    blocked = int(getattr(engine, "stone_break_sfx_blocked", 0) or 0)
    boss = getattr(getattr(engine, "level", None), "boss", None)
    cleared = int(getattr(boss, "walls_cleared", 0) or 0)
    context = getattr(engine, "stone_break_context", "") or ""
    ok = cleared > 0 and allowed == cleared and context == "dm300_wall_clear"
    out = {"ok": ok, "allowed": allowed, "blocked": blocked,
           "walls_cleared": cleared, "context": context}
    _log(engine, f"Kőtörés SFX: csak DM-300 falbontás={allowed}, "
                 f"falrombolás={cleared}, blokkolt egyéb={blocked}, "
                 f"kontextus={context or 'nincs'} -> {'OK' if ok else 'HIBA'}")
    return out


def verify_render_visibility(info: dict | None, engine=None) -> dict:
    info = info or {}
    active_states = set(info.get("active_states", ()))
    lowres_states = set(info.get("lowres_states", ()))
    black_states = set(info.get("black_states", ()))
    unexplored_rendered = int(info.get("unexplored_rendered", 0) or 0)
    active_missing = int(info.get("active_missing", 0) or 0)
    boss_fog = bool(info.get("boss_fog_override", False))
    if boss_fog:
        # Boss floors: FOV-visible tiles full detail, non-visible pure black.
        ok = (bool(active_states) and active_states <= {"full"}
              and not lowres_states and "black" in black_states
              and info.get("background") == (0, 0, 0)
              and unexplored_rendered == 0 and active_missing == 0)
    else:
        ok = (bool(active_states) and active_states <= {"full"}
              and lowres_states <= {"lowres_muted"}
              and black_states <= {"black"}
              and info.get("background") == (0, 0, 0)
              and unexplored_rendered == 0 and active_missing == 0)
    out = {"ok": ok, "active": sorted(active_states),
           "discovered": sorted(lowres_states),
           "unexplored": sorted(black_states),
           "background": info.get("background"),
           "boss_fog_override": boss_fog,
           "nonvisible_blacked": int(info.get("nonvisible_blacked", 0) or 0),
           "unexplored_rendered": unexplored_rendered,
           "active_missing": active_missing,
           "active_tiles": int(info.get("active_tiles", 0) or 0),
           "discovered_tiles": int(info.get("discovered_tiles", 0) or 0)}
    mode = "FŐNÖK-FEKETE" if boss_fog else "normál"
    _log(engine, f"Láthatóság ({mode}): aktív szoba={sorted(active_states)} "
                 f"({out['active_tiles']} csempe), feltárt/árnyékolt="
                 f"{sorted(lowres_states)} ({out['discovered_tiles']}), "
                 f"feltáratlan={sorted(black_states)}, feltáratlan "
                 f"renderelt={unexplored_rendered}, hiányzó aktív="
                 f"{active_missing}, háttér={info.get('background')} -> "
                 f"{'OK' if ok else 'HIBA'}")
    return out


def verify_trampled_proxy(info: dict | None, engine=None) -> dict:
    """Trampled grass must never draw as tall grass outside FOV/fog."""
    info = dict(info or {})
    tall = int(info.get("tall_outside_fov", 0) or 0)
    trampled = int(info.get("trampled_tiles", 0) or 0)
    info["ok"] = tall == 0 and bool(info.get("ok", True))
    _log(engine, f"Taposott fű (látóteren kívül): letaposott={trampled}, "
                 f"magas fűként rajzolt={tall}, max z={float(info.get('max_z', 0.0)):.3f} "
                 f"-> {'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_spawn_placement(level, engine=None) -> dict:
    """Standard floor spawns must land outside the hero's active FOV."""
    diag = dict(getattr(level, "spawn_diag", None) or {})
    standard = int(diag.get("standard_spawns", 0) or 0)
    outside = int(diag.get("outside_fov", 0) or 0)
    inside = int(diag.get("in_fov", 0) or 0)
    fallback = int(diag.get("fallback", 0) or 0)
    info = {
        "standard_spawns": standard,
        "outside_fov": outside,
        "in_fov": inside,
        "rejected_in_fov": int(diag.get("rejected_in_fov", 0) or 0),
        "retries": int(diag.get("retries", 0) or 0),
        "fallback": fallback,
        "small_floor": bool(diag.get("small_floor", False)),
        "ok": inside == 0,
    }
    _log(engine, f"Szörny-spawn (látóteren kívül): összes={standard}, "
                 f"kint={outside}, bent={inside}, elutasítva={info['rejected_in_fov']}, "
                 f"tartalék={fallback}, kicsi szint={info['small_floor']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


def verify_message_style(entries=None, engine=None) -> dict:
    """Combat/status log lines must be short SPD-style single clauses."""
    from game.core.combat_log import message_style_violations
    if entries is None:
        log = getattr(engine, "log", None) if engine is not None else None
        entries = getattr(log, "entries", ()) if log is not None else ()
    bad = message_style_violations(entries)
    info = {"checked": len(entries), "violations": len(bad),
            "samples": bad[:6], "ok": not bad}
    _log(engine, f"Üzenetstílus (SPD rövid): ellenőrizve={info['checked']}, "
                 f"hibás={info['violations']} -> {'OK' if info['ok'] else 'HIBA'}")
    return info


# --- 6. Boss-floor loot/trap ban ------------------------------------------
def verify_boss_floor_sanitation(level, engine=None) -> dict:
    """Every boss floor must have 0 chests, 0 containers and 0 ground loot."""
    floor = int(getattr(level, "floor", 0))
    is_boss = boss_for(floor) is not None or bool(getattr(level, "boss_floor", False))
    info = {
        "floor": floor,
        "boss_floor": is_boss,
        "traps": len(getattr(level, "traps", ()) or ()),
        "chests": len(getattr(level, "chests", ()) or ()),
        "items": len(getattr(level, "items", ()) or ()),
        "containers": (len(getattr(level, "bone_piles", ()) or ())
                       + len(getattr(level, "backpacks", ()) or ())),
        "signs": len(getattr(level, "signs", ()) or ()),
    }
    info["ok"] = (not is_boss) or (
        info["traps"] == 0 and info["chests"] == 0 and info["items"] == 0
        and info["containers"] == 0 and info["signs"] == 0)
    _log(engine, f"{floor}. szint főnök-tisztítás: csapda={info['traps']}, "
                 f"láda={info['chests']}, talajloot={info['items']}, "
                 f"konténer={info['containers']}, tipp-tábla={info['signs']} -> "
                 f"{'OK' if info['ok'] else 'HIBA'}")
    return info


# --- 6b. DM-300 post-death cutscene visibility ---------------------------
def verify_dm300_cutscene_visibility(info: dict | None, engine=None) -> dict:
    """Zero black/fogged floor or wall tiles during the DM-300 cutscene."""
    info = info or {}
    black_states = tuple(info.get("black_states", ()) or ())
    fog_states = tuple(info.get("lowres_states", ()) or ())
    black_tiles = int(info.get("cutscene_black_tiles",
                               len(info.get("black_states", ()) or ())) or 0)
    fogged_tiles = int(info.get("cutscene_fogged_tiles", 0) or 0)
    missing = int(info.get("cutscene_missing_tiles",
                         info.get("active_missing", 0)) or 0)
    active = int(info.get("active_tiles", 0) or 0)
    bg = tuple(info.get("background", (0, 0, 0)) or (0, 0, 0))
    override = bool(info.get("cutscene_override", False))
    boss_fog = bool(info.get("boss_fog_override", False))
    ok = (override and not boss_fog and active > 0 and black_tiles == 0
          and fogged_tiles == 0 and missing == 0 and not black_states
          and not fog_states and max(bg) >= 12
          and int(info.get("unexplored_rendered", 0) or 0) == 0)
    out = {"ok": ok, "cutscene_override": override,
           "boss_fog_override": boss_fog, "active_tiles": active,
           "black_tiles": black_tiles, "fogged_tiles": fogged_tiles,
           "missing_tiles": missing, "background": bg}
    _log(engine, f"DM-300 halál-jelenet láthatóság: fekete/elfedett "
                 f"padló/fal csempe={black_tiles + fogged_tiles}, "
                 f"hiányzó={missing}, aktív={active}, háttér={bg}, "
                 f"boss-fekete felülírás={boss_fog} -> "
                 f"{'OK' if ok else 'HIBA'}")
    return out


# --- 6c. Gate floor-plane clipping ---------------------------------------
def verify_gate_floor_clipping(info: dict | None, engine=None) -> dict:
    """Descending gates stay above z=0 and leave zero blocks afterwards."""
    info = info or {}
    has_measurement = ("min_visible_z" in info and "floor_clip_z" in info)
    min_z = float(info.get("min_visible_z", 0.0) or 0.0)
    underground = int(info.get("underground_geometry_visible", 0) or 0)
    leftover = int(info.get("leftover_blocks", 0) or 0)
    clipped = int(info.get("clipped_faces", 0) or 0)
    visible_faces = int(info.get("visible_faces", 0) or 0)
    clip_z = float(info.get("floor_clip_z", 0.0) or 0.0)
    finished = bool(info.get("finished", False))
    ok = (has_measurement and clip_z == 0.0 and underground == 0
          and min_z >= -1e-6 and bool(info.get("ok", True))
          and (not finished or (leftover == 0 and visible_faces == 0)))
    out = {"ok": ok, "has_measurement": has_measurement,
           "min_visible_z": min_z,
           "underground_geometry_visible": underground,
           "clipped_faces": clipped, "visible_faces": visible_faces,
           "leftover_blocks": leftover, "floor_clip_z": clip_z,
           "finished": finished, "gate_sink": float(info.get("gate_sink", 0.0) or 0.0)}
    _log(engine, f"Kapu padlósík-levágás: z>={clip_z:g}, "
                 f"látható legalacsonyabb z={min_z:.4f}, "
                 f"levágott lap={clipped}, látható lap={visible_faces}, "
                 f"föld alatti látható geometria={underground}, "
                 f"maradék blokk={leftover} -> {'OK' if ok else 'HIBA'}")
    return out


# --- 6d. Sign star render layers ------------------------------------------
def verify_sign_star_layers(info: dict | None, engine=None) -> dict:
    """Stars draw on the world layer, behind UI, sign board and tooltips."""
    info = info or {}
    order = list(info.get("draw_order", ()) or ())
    stars = int(info.get("stars_drawn", 0) or 0)
    required_ui = ("minimap", "hud", "menus", "inventory", "shop",
                   "console", "tooltips", "sign_panel", "examiner")
    if stars > 0 and "sign_stars" in order:
        star_pos = order.index("sign_stars")
        above = order[star_pos + 1:]
        ui_ok = all(name in above for name in required_ui)
        sign_ok = ("sign_board_mask" in above)
    else:
        ui_ok = stars == 0
        sign_ok = stars == 0
    ok = ui_ok and sign_ok
    out = {"ok": ok, "stars_drawn": stars, "draw_order": order,
           "behind_ui": ui_ok, "behind_sign_mesh": sign_ok,
           "sign_mask_faces": int(info.get("sign_mask_faces", 0) or 0)}
    _log(engine, f"Tipp-tábla csillag-rétegek: sorrend={order}, "
                 f"csillagok={stars}, UI mögött={ui_ok}, "
                 f"tábla mögött={sign_ok} -> {'OK' if ok else 'HIBA'}")
    return out


# --- 7. Floor 15 performance / hang guards --------------------------------
def verify_floor15_performance(engine=None, perf: dict | None = None) -> dict:
    """Check Floor 15 steady FPS and throttling diagnostics."""
    perf = perf or {}
    fps = float(perf.get("fps", 0.0) or 0.0)
    samples = int(perf.get("samples", 0) or 0)
    max_ms = float(perf.get("max_ms", 0.0) or 0.0)
    boss = getattr(getattr(engine, "level", None), "boss", None)
    info = {
        "fps": fps,
        "samples": samples,
        "max_ms": max_ms,
        "toxic_stage_updates": int(getattr(engine, "toxic_stage_updates", 0) or 0),
        "path_queries": int(getattr(boss, "path_queries", 0) or 0),
        "wall_break_attempts": int(getattr(boss, "wall_break_attempts", 0) or 0),
        "budget_warnings": int(perf.get("budget_warnings", 0) or 0),
    }
    measured = samples > 0
    info["measured"] = measured
    info["ok"] = (not measured or
                  (50.0 <= info["fps"] <= 65.0 and max_ms <= 250.0))
    status = (("OK" if info["ok"] else "HIBA") if measured
              else "nincs minta")
    _log(engine, f"15. szint teljesítmény: FPS={info['fps']} "
                 f"({samples} minta), max={max_ms:.1f} ms, "
                 f"gáz-szakasz={info['toxic_stage_updates']}, "
                 f"útkeresés={info['path_queries']} -> {status}")
    return info


def run_floor_diagnostics(level, engine=None, landing=None) -> dict:
    """Convenience bundle used on floor load and by the test-suite."""
    out = {}
    if getattr(level, "floor", None) == 25:
        out["floor25_no_yog"] = verify_floor25_has_no_yog(level, engine)
    if getattr(level, "floor", None) == 26:
        out["yog_sole_floor"] = verify_yog_sole_floor(level, engine)
    if getattr(level, "floor", None) == 20:
        out["floor20_bookshelves"] = verify_floor20_has_bookshelves(level, engine)
        out["floor20_chasm_landing"] = verify_chasm_landing(level, landing, engine)
    if boss_for(getattr(level, "floor", 0)) is not None:
        out["boss_floor_sanitation"] = verify_boss_floor_sanitation(level, engine)
    if getattr(level, "spawn_diag", None) is not None:
        out["spawn_placement"] = verify_spawn_placement(level, engine)
    if engine is not None and getattr(engine, "log", None) is not None:
        out["message_style"] = verify_message_style(engine.log.entries, engine)
    if getattr(level, "floor", None) == 15:
        out["floor15_performance"] = verify_floor15_performance(engine)
    return out
