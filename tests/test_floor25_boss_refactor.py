"""Floors 19-20 / 25-26, God Mode breakpoints, gate cutscene and Boss Slain.

Covers the six verification points of the refactor:
1. Floor 25 has zero Yog-Dzewa (boss, entity, trigger, lock); floor 26 is the
   sole Yog-Dzewa floor.
2. Floor 20 restores the depth_20 bookshelves, chasm drops land only around
   the entrance stairs, the shielded king stays locked on his throne and a
   dead king spawns zero minions.
3. God Mode walks DM-300, the Dwarf King and Yog-Dzewa through every phase
   breakpoint (Goo and Tengu stay exempt).
4. The gate cutscene uses a half-side angled camera, walks the hero to 3-5
   tiles from the gate and sinks all gates together, then returns control.
5. DM-300 explodes at the end of the encounter; Boss Slain plays only after
   the explosion and exactly once per boss kill.
"""

from __future__ import annotations

import math
import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.bosses.dm300 import DM300, maybe_spawn_dm300  # noqa: E402
from game.bosses.dwarf_king import DwarfKing  # noqa: E402
from game.bosses.goo import Goo  # noqa: E402
from game.bosses.tengu import Tengu  # noqa: E402
from game.bosses.yog_dzewa import YogDzewa, YogFist  # noqa: E402
from game.config import TILE  # noqa: E402
from game.core import boss_diag  # noqa: E402
from game.core import tengu_fight
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.world import CHASM, FLOOR, WALL  # noqa: E402
from game.data.spd_boss_layouts import BOSS_LAYOUTS  # noqa: E402
from game.data.zones import BOSS_FLOORS, boss_for  # noqa: E402


class _SfxRecorder:
    def __init__(self):
        self.calls = []

    def play_sfx(self, name, volume=1.0, **_kwargs):
        self.calls.append(str(name))
        return True


def _engine(floor, seed=4242, godmode=False):
    level = DungeonGenerator(seed).generate(floor)
    player = Player(level.start[0], level.start[1], "harcos")
    player.max_hp = 100000
    player.hp = 100000
    player.godmode = godmode
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    sfx = _SfxRecorder()
    engine.audio = sfx
    engine.update(0.02)
    if floor == 15 and getattr(level, "boss", None) is None:
        maybe_spawn_dm300(engine, force=True)
    if getattr(level, "boss", None) is not None:
        level.boss.reset_boss_slain_guard()
    return level, player, engine, sfx


def _meet_tengu(level, player, engine):
    """Walk into Tengu's cell; he only shows himself there."""
    if level.tengu_fight is not None:
        player.x, player.y = tengu_fight.middle((10, 24))
        engine.update(0.05)


def _wake_dm300(engine, boss):
    boss._wake(engine, boss.crystal_order[0])


def _kill_dm300(engine, player, boss):
    _wake_dm300(engine, boss)
    for threshold in boss.thresholds:
        boss.hp = threshold
        engine.update(0.05)
        crystal = boss.active_crystal
        while crystal is not None and crystal.alive:
            engine.apply_damage(crystal, 15, "physical", player)
        engine.update(0.05)
    engine.apply_damage(boss, 9999, "physical", player)


def _approach_gate(engine):
    """Bring the hero within ten tiles of the DM-300 gate."""
    level, player = engine.level, engine.player
    gx, gy = level.boss_gate_tiles[len(level.boss_gate_tiles) // 2]
    player.x, player.y = level.snap_to_floor(
        (gx + 0.5) * TILE, (gy + 6.5) * TILE, player.radius)


def _gather_court(engine):
    """Let the shielded king call his four guards, one omen after another."""
    king = engine.level.boss
    engine.update(0.05)
    king.court_called = True
    for _ in range(400):
        if king.guards_summoned >= king.GUARD_COUNT:
            break
        king.update_boss(0.05, engine)
    return king


def _run_sequence(engine, steps=300):
    for _ in range(steps):
        engine.update(0.05)
        seq = engine.boss_death_sequence
        if seq is not None and seq.get("done"):
            return seq
    return engine.boss_death_sequence


class TestFloor25And26YogAssignment(unittest.TestCase):
    def test_floor25_has_zero_yog_and_floor26_is_the_sole_yog_floor(self):
        self.assertEqual(BOSS_FLOORS[26], "yog_dzewa")
        self.assertNotIn(25, BOSS_FLOORS)
        self.assertIsNone(boss_for(25))
        for seed in (1, 77, 4242):
            gen = DungeonGenerator(seed)
            level25 = gen.generate(25)
            engine25 = CombatEngine(level25, Player(*level25.start, "harcos"),
                                    CombatLog(), seed=seed)
            info = boss_diag.verify_floor25_has_no_yog(level25, engine25)
            self.assertTrue(info["ok"], info)
            self.assertIsNone(level25.boss)
            self.assertFalse(level25.exit_locked)
            self.assertFalse(level25.boss_floor)
            self.assertFalse(any(getattr(e, "is_boss", False)
                                 for e in level25.entities))
            self.assertFalse(any(isinstance(e, (YogDzewa, YogFist))
                                 for e in level25.entities))
            self.assertTrue(gen._connected(level25, level25.start, level25.stairs))
            # Normal Halls progression floor: many rooms + real population.
            self.assertGreater(len(level25.rooms), 15)
            self.assertGreater(len(level25.entities), 0)
            # Floor 26: the one and only Yog-Dzewa encounter.
            level26 = gen.generate(26)
            engine26 = CombatEngine(level26, Player(*level26.start, "harcos"),
                                    CombatLog(), seed=seed)
            info26 = boss_diag.verify_yog_sole_floor(level26, engine26)
            self.assertTrue(info26["ok"], info26)
            self.assertIsInstance(level26.boss, YogDzewa)
            self.assertTrue(level26.boss.final_boss)

    def test_floor25_no_boss_music_or_trigger_during_update(self):
        level, player, engine, sfx = _engine(25)
        for _ in range(60):
            engine.update(0.05)
        self.assertFalse(engine.boss_encounter_started)
        self.assertFalse(level.boss_encounter_started)
        self.assertNotIn("boss_aggro", sfx.calls)
        self.assertIsNone(level.boss)


class TestFloor20ArenaRefactor(unittest.TestCase):
    def test_depth20_reference_bookshelves_restored(self):
        spec = BOSS_LAYOUTS[20]
        ref_count = sum(row.count("B") for row in spec.rows)
        level, player, engine, _sfx = _engine(20)
        info = boss_diag.verify_floor20_has_bookshelves(level, engine)
        self.assertTrue(info["ok"], info)
        self.assertEqual(len(level.bookshelves), ref_count)
        self.assertGreaterEqual(ref_count, 40)
        for shelf in level.bookshelves:
            self.assertEqual(level.tile(shelf.tx, shelf.ty), WALL)
            self.assertTrue(level.blocks_sight(shelf.tx, shelf.ty))
            self.assertEqual(level.prop_grid.get((shelf.tx, shelf.ty)),
                             "BOOKSHELF")
            self.assertAlmostEqual(math.hypot(shelf.ox, shelf.oy), 1.0, places=5)

    def test_shielded_king_stays_locked_on_throne(self):
        level, player, engine, _sfx = _engine(20)
        boss = level.boss
        self.assertIsInstance(boss, DwarfKing)
        self.assertEqual(level.throne, BOSS_LAYOUTS[20].boss_tile)
        self.assertEqual(boss.throne_tile, BOSS_LAYOUTS[20].boss_tile)
        home = (boss.x, boss.y)
        # Stand right next to the king so he would normally chase/charge.
        player.x, player.y = home[0], home[1] + TILE
        level.update_fov(player.x, player.y, force=True)
        for _ in range(120):
            engine.update(0.05)
            self.assertTrue(boss.throne_shielded)
            self.assertEqual((boss.x, boss.y), home)
        # A direct move request is refused while the shield is active.
        self.assertFalse(boss.move(level, 64.0, 0.0, 0.05))
        boss._royal_charge(engine)
        self.assertEqual((boss.x, boss.y), home)
        info = boss_diag.verify_throne_lock(boss, engine)
        self.assertTrue(info["ok"], info)
        self.assertEqual(info["violations"], 0)

    def test_dead_king_spawns_zero_minions(self):
        level, player, engine, sfx = _engine(20)
        boss = level.boss
        player.invulnerable_timer = 99999.0
        # Break the throne shield by killing the four royal guards.
        _gather_court(engine)
        for guard in list(boss.guards):
            while guard.alive:
                engine.apply_damage(guard, 999, "physical", player,
                                    show=False)
        boss.update_boss(0.02, engine)
        self.assertFalse(boss.throne_shielded)
        # Kill the king (he bleeds faster here, so that it does not take minutes).
        boss.BLEED_PER_SECOND = 40
        for _ in range(400):
            if not boss.alive:
                break
            engine.apply_damage(boss, 9999, "physical", player, show=False)
            engine.update(0.05)
        self.assertFalse(boss.alive)
        self.assertTrue(boss.summons_locked)
        self.assertEqual(boss.summon_timer, math.inf)
        ghouls_after_death = {id(e) for e in level.entities
                              if getattr(e, "sprite", "") in
                              ("royal_ghoul", "ghoul_dwarf")
                              and getattr(e, "alive", False)}
        # Every post-death summon entry point is hard-blocked.
        self.assertIsNone(engine.spawn_near("royal_ghoul", boss.x, boss.y, 3.0))
        self.assertIsNone(engine.spawn_monster("royal_ghoul", boss.x, boss.y))
        self.assertIsNone(boss._begin_summon(engine, "royal_ghoul"))
        boss.summon_timer = 0.0
        for _ in range(200):
            engine.update(0.05)
        new_ghouls = {id(e) for e in level.entities
                      if getattr(e, "sprite", "") in
                      ("royal_ghoul", "ghoul_dwarf")
                      and getattr(e, "alive", False)} - ghouls_after_death
        self.assertEqual(new_ghouls, set())
        info = boss_diag.verify_dead_king_zero_minions(
            boss, engine, spawned_after_death=len(new_ghouls))
        self.assertTrue(info["ok"], info)
        self.assertGreaterEqual(boss.minion_spawns_blocked, 3)
        # Strict one-shot Boss Slain for the king.
        self.assertEqual(engine.boss_slain_counts.get("dwarf_king"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)

    def test_chasm_drop_from_19_lands_only_around_entrance_stairs(self):
        from game.game import Game
        for seed in (1, 77, 4242):
            game = Game(seed=seed)
            game.start_new_game("harcos", seed=seed)
            game.load_floor(19)
            level19 = game.level
            chasm_tiles = [(x, y) for y in range(level19.h)
                           for x in range(level19.w)
                           if level19.tile(x, y) == CHASM]
            self.assertTrue(chasm_tiles)
            # Force the 90% branch: never the diamond vault drop.
            game.engine.rng.random = lambda: 0.9
            game.player.hp = game.player.max_hp
            self.assertTrue(game._jump_into_chasm())
            self.assertEqual(game.floor, 20)
            level = game.level
            info = game.chasm_landing_info
            diag = boss_diag.verify_chasm_landing(level, info, game.engine)
            self.assertTrue(diag["ok"], (seed, diag))
            entrance = (int(level.stairs_up[0] // TILE),
                        int(level.stairs_up[1] // TILE))
            dx = abs(info["spot_tile"][0] - entrance[0])
            dy = abs(info["spot_tile"][1] - entrance[1])
            self.assertLessEqual(dx, 2)
            self.assertLessEqual(dy, 2)
            # Never in the king's lap/aggro range.
            boss = level.boss
            gap = math.hypot(game.player.x - boss.x,
                             game.player.y - boss.y) / TILE
            self.assertGreaterEqual(gap, 6.0)
            # Not at the exit stairs: the boss still blocks the way past him.
            exit_gap = math.hypot(game.player.x - level.stairs[0],
                                  game.player.y - level.stairs[1]) / TILE
            self.assertGreater(exit_gap, 5.0)
            self.assertTrue(level.exit_locked)
            self.assertFalse(boss.throne_shielded is False)


class TestGodmodePhaseBreakpoints(unittest.TestCase):
    def test_gate_table_exempts_only_goo_and_tengu(self):
        info = boss_diag.verify_godmode_gate_table()
        self.assertTrue(info["ok"], info)
        self.assertFalse(Goo.godmode_phase_gated)
        self.assertFalse(Tengu.godmode_phase_gated)
        self.assertTrue(DM300.godmode_phase_gated)
        self.assertTrue(DwarfKing.godmode_phase_gated)
        self.assertTrue(YogDzewa.godmode_phase_gated)

    def test_godmode_dwarf_king_steps_every_phase_breakpoint(self):
        level, player, engine, _sfx = _engine(20, godmode=True)
        boss = level.boss
        player.invulnerable_timer = 99999.0
        _gather_court(engine)
        # No source: Life Link would already wound the king.
        for guard in list(boss.guards):
            while guard.alive:
                engine.apply_damage(guard, 999, "physical", None, show=False)
        engine.update(0.05)
        self.assertFalse(boss.throne_shielded)
        engine.apply_damage(boss, 999, "physical", player, show=False)
        self.assertEqual((boss.hp, boss.owed), (400, 400))  # Viscosity: nothing at once
        boss.BLEED_PER_SECOND = 20
        phases = []
        for _ in range(460):
            if not boss.alive:
                break
            engine.update(0.05)
            if not phases or phases[-1][0] != boss.phase:
                phases.append((boss.phase, boss.hp))
        self.assertFalse(boss.alive)
        # No hit ever skipped a phase.
        self.assertEqual([phase for phase, _hp in phases], [1, 2, 3, 4])
        self.assertEqual([hp for _phase, hp in phases[1:]], [300, 200, 100])
        self.assertEqual(boss.phase, 4)
        self.assertIsNotNone(engine.last_godmode_breakpoint)

    def test_what_the_king_owes_survives_a_save(self):
        from game.core.save_txt import _decode_floor_state, _encode_floor_state
        level = _engine(20)[0]
        level.boss.hp, level.boss.owed = 260, 77
        fresh = _engine(20)[0]
        fresh.apply_state(_decode_floor_state(_encode_floor_state(level.snapshot_state())[12:]))
        self.assertEqual((fresh.boss.hp, fresh.boss.owed), (260, 77))

    def test_godmode_dm300_never_one_shots(self):
        level, player, engine, _sfx = _engine(15, godmode=True)
        boss = level.boss
        _wake_dm300(engine, boss)
        stops = []
        for _ in range(40):
            if not boss.alive:
                break
            engine.apply_damage(boss, 999, "physical", player, show=False)
            stops.append(boss.hp)
            engine.update(0.05)
            crystal = boss.active_crystal
            if crystal is not None and crystal.alive and boss.supercharged:
                while crystal.alive:
                    engine.apply_damage(crystal, 15, "physical", player,
                                        show=False)
                engine.update(0.05)
            self.assertGreaterEqual(len(stops), 1)
            if len(stops) == 1:
                self.assertTrue(boss.alive, "Godmode one-shot DM-300")
        self.assertFalse(boss.alive)
        for threshold in boss.thresholds:
            self.assertIn(threshold, stops)
        self.assertGreater(len(stops), 4)

    def test_godmode_yog_dzewa_steps_every_fist_breakpoint(self):
        _level, player, engine, _sfx = _engine(26, godmode=True)
        boss = _level.boss
        player.x, player.y = boss.x + 5 * 32, boss.y
        for threshold in boss.thresholds:
            for _ in range(5):
                engine.apply_damage(boss, 999, "physical", player, show=False)
            self.assertEqual(boss.hp, threshold)
            engine.update(0.05)
            self.assertEqual(len(boss.fists), 1)
            fist = boss.fists[0]
            engine.apply_damage(boss, 999, "physical", player, show=False)
            self.assertEqual(boss.hp, threshold)
            engine.apply_damage(fist, 999, "physical", player, show=False)
            self.assertFalse(fist.alive)
            engine.update(0.05)
        engine.apply_damage(boss, 999, "physical", player, show=False)
        self.assertFalse(boss.alive)
        self.assertEqual(len(boss.spawned), 3)

    def test_goo_and_tengu_keep_one_shot_godmode(self):
        for floor, key, cls in ((5, "goo", Goo), (10, "tengu", Tengu)):
            level, player, engine, _sfx = _engine(floor)
            boss = level.boss
            self.assertIsInstance(boss, cls)
            player.godmode = True
            _meet_tengu(level, player, engine)
            engine.apply_damage(boss, 1, "physical", player, show=False)
            self.assertFalse(boss.alive, f"{key} must stay one-shot exempt")


class TestGateCutsceneAndBossSlain(unittest.TestCase):
    def test_dm300_debug_console_commands_walk_the_full_ending(self):
        from game.core.dev_console import run_command
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(15)
        game.engine.update(0.05)
        game.load_floor(1)
        self.assertIn("csak a 15. szinten", run_command(game, "dm300 kill"))
        game.load_floor(15)
        game.engine.update(0.05)
        boss = game.level.boss or maybe_spawn_dm300(game.engine, force=True)
        out = run_command(game, "dm300 phase")
        self.assertIn("túltöltött=True", out)
        self.assertTrue(boss.supercharged)
        self.assertEqual(boss.hp, boss.thresholds[0])
        out = run_command(game, "dm300 crystal")
        self.assertIn("elpusztítva", out)
        self.assertIsNone(boss.active_crystal)
        # The kill hook walks every remaining phase and starts the ending.
        out = run_command(game, "dm300 kill")
        self.assertIn("legyőzve", out)
        self.assertFalse(boss.alive)
        self.assertIsNotNone(game.engine.boss_death_sequence)
        _approach_gate(game.engine)
        for _ in range(600):
            game.update(0.05)
            if game.engine.boss_death_sequence.get("done"):
                break
        self.assertTrue(game.engine.boss_death_sequence["done"])
        self.assertTrue(game.engine.boss_death_sequence["boss_slain"])
        self.assertEqual(game.engine.boss_death_order,
                         ["explosion", "boss_slain"])
        self.assertEqual(game.engine.boss_slain_counts.get("dm300"), 1)
        self.assertTrue(boss_diag.verify_gate_cutscene(
            game.last_cutscene_info, game.engine)["ok"])

    def test_gate_cutscene_half_side_camera_walks_and_sinks_all_gates(self):
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(15)
        game.engine.update(0.05)
        level, player = game.level, game.player
        boss = level.boss or maybe_spawn_dm300(game.engine, force=True)
        player.hp = player.max_hp
        cam = game.renderer.camera
        yaw_before = float(cam.desired_yaw)
        pitch_before = float(cam.base_pitch)
        _kill_dm300(game.engine, player, boss)
        _approach_gate(game.engine)
        gate_count = len(level.boss_gate_tiles)
        self.assertGreaterEqual(gate_count, 3)
        sink_samples = []
        seen_cutscene = False
        for _ in range(600):
            game.update(0.05)
            sink_samples.append(level.gate_sink)
            if game.cutscene is not None:
                seen_cutscene = True
                info = game.last_cutscene_info
                self.assertEqual(game.cutscene["kind"], "gate_sink")
                # Hero target strictly inside the 3-5 tile ring of the gate.
                self.assertGreaterEqual(info["distance_tiles"], 3.0 - 0.06)
                self.assertLessEqual(info["distance_tiles"], 5.0 + 0.06)
                gate = info["gate"]
                spot = info["hero_target"]
                dx, dy = gate[0] - spot[0], gate[1] - spot[1]
                length = math.hypot(dx, dy) or 1.0
                ux, uy = dx / length, dy / length
                off_x = math.sin(info["camera_yaw"])
                off_y = math.cos(info["camera_yaw"])
                side_dot = abs(off_x * ux + off_y * uy)
                # Half-side view: the camera sits mostly to the side of the
                # hero->gate line, not straight behind the hero.
                self.assertLessEqual(side_dot, 0.70)
                self.assertGreaterEqual(side_dot, 0.05)
                self.assertGreaterEqual(info["camera_pitch"], 15.0)
            elif seen_cutscene:
                break
        self.assertTrue(seen_cutscene)
        self.assertIsNone(game.cutscene)
        info = game.last_cutscene_info
        self.assertTrue(info["finished"])
        self.assertEqual(level.gate_cutscene["sunk"], gate_count)
        self.assertEqual(level.gate_cutscene["gates"], gate_count)
        self.assertTrue(level.gate_cutscene["simultaneous"])
        self.assertEqual(level.gate_sink, 1.0)
        self.assertEqual(info["gate_count"], gate_count)
        self.assertTrue(info["all_sunk_together"])
        # Hero stopped cleanly 3-5 tiles from the gate.
        hx, hy = info["hero_final"]
        gate = info["gate"]
        final_dist = math.hypot(hx - gate[0], hy - gate[1]) / TILE
        self.assertGreaterEqual(final_dist, 3.0 - 0.06)
        self.assertLessEqual(final_dist, 5.0 + 0.06)
        self.assertEqual((hx, hy), tuple(info["hero_target"]))
        self.assertFalse(player.moving)
        # Camera restored to the pre-cutscene follow settings.
        self.assertAlmostEqual(float(cam.desired_yaw), yaw_before, places=2)
        self.assertAlmostEqual(float(cam.base_pitch), pitch_before, places=2)
        diag = boss_diag.verify_gate_cutscene(info, game.engine)
        self.assertTrue(diag["ok"], diag)
        self.assertTrue(diag["sink_monotonic"])
        self.assertEqual(diag["gates_sunk"], gate_count)
        self.assertGreaterEqual(diag["gate_sink_final"], 0.999)
        self.assertIsNotNone(diag["side_dot"])
        self.assertLessEqual(diag["side_dot"], 0.70)
        self.assertGreaterEqual(diag["side_dot"], 0.05)
        # All gates gone (walkable, open sight) and control returned.
        self.assertEqual(len(level.boss_gate_tiles), 0)
        self.assertEqual(len(level.removed_gate_tiles), gate_count)
        self.assertEqual(level.gate_cutscene_explosions, 0)
        self.assertEqual(level.gate_remnants, 0)
        for gx, gy in level.removed_gate_tiles:
            self.assertTrue(level.can_stand((gx + 0.5) * TILE,
                                            (gy + 0.5) * TILE, 10))
            self.assertFalse(level.blocks_sight(gx, gy))
        self.assertFalse(level.exit_locked)
        self.assertIsNone(game.cutscene)
        # Sink trace is monotonic and shows progressive simultaneous sinking.
        self.assertEqual(sink_samples, sorted(sink_samples))

    def test_dm300_explosion_before_boss_slain_and_exactly_once(self):
        level, player, engine, sfx = _engine(15)
        boss = level.boss
        _kill_dm300(engine, player, boss)
        self.assertIsNotNone(engine.boss_death_explosion)
        self.assertNotIn("boss_slain", sfx.calls)
        _approach_gate(engine)
        seq = _run_sequence(engine)
        self.assertTrue(seq["done"])
        info = boss_diag.verify_dm300_explosion_before_boss_slain(engine)
        self.assertTrue(info["ok"], info)
        self.assertEqual(engine.boss_death_order, ["explosion", "boss_slain"])
        self.assertEqual(sfx.calls.count("boss_explosion"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)
        self.assertLess(sfx.calls.index("boss_explosion"),
                        sfx.calls.index("boss_slain"))
        # Guard blocks any duplicate/retriggered Boss Slain.
        self.assertFalse(engine.play_boss_slain(boss))
        self.assertFalse(engine.play_boss_slain(boss))
        self.assertEqual(engine.boss_slain_counts.get("dm300"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)
        once = boss_diag.verify_boss_slain_once(engine, "dm300")
        self.assertTrue(once["ok"], once)
        # A fresh boss instance / reload resets the guard.
        boss.reset_boss_slain_guard()
        self.assertFalse(boss.bossSlainPlayed)

    def test_boss_slain_plays_once_for_every_boss(self):
        # Goo (one hit), Tengu (via damage), Yog-Dzewa (thresholds).
        level, player, engine, sfx = _engine(5)
        boss = level.boss
        engine.apply_damage(boss, 999, "physical", player, show=False)
        self.assertFalse(boss.alive)
        self.assertEqual(engine.boss_slain_counts.get("goo"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)
        self.assertFalse(engine.play_boss_slain(boss))

        level, player, engine, sfx = _engine(10)
        boss = level.boss
        _meet_tengu(level, player, engine)
        for _ in range(400):
            if not boss.alive:
                break
            engine.apply_damage(boss, 9999, "physical", player, show=False)
            engine.update(0.05)
            if level.tengu_fight.state == "pause" and not level.tengu_fight.scene_running:
                player.x, player.y = tengu_fight.middle(tengu_fight.CORRIDOR_DOOR)
        self.assertFalse(boss.alive)
        self.assertEqual(engine.boss_slain_counts.get("tengu"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)

        level, player, engine, sfx = _engine(26)
        boss = level.boss
        player.invulnerable_timer = 99999.0
        for _ in range(300):
            if not boss.alive:
                break
            engine.apply_damage(boss, 9999, "physical", player, show=False)
            for fist in list(boss.fists):       # no eye without its fists
                fist.hp, fist.alive = 0, False
                engine._on_death(fist, player)
            engine.update(0.05)
        self.assertFalse(boss.alive)
        self.assertEqual(engine.boss_slain_counts.get("yog_dzewa"), 1)
        self.assertEqual(sfx.calls.count("boss_slain"), 1)
        self.assertFalse(engine.play_boss_slain(boss))
        self.assertTrue(boss_diag.verify_boss_slain_once(
            engine, "yog_dzewa")["ok"])

    def test_dwarf_king_death_runs_angled_half_side_gate_sink_cutscene(self):
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(20)
        game.engine.update(0.05)
        level, player, engine = game.level, game.player, game.engine
        self.assertIsNotNone(getattr(level, "dwarf_gate_tile", None))
        player.godmode = True
        king = _gather_court(engine)
        for guard in list(king.guards):
            while guard.alive:
                engine.apply_damage(guard, 999, "physical", player, show=False)
        engine.update(0.05)
        self.assertFalse(king.throne_shielded)
        king.BLEED_PER_SECOND = 100
        for _ in range(120):
            if not king.alive:
                break
            engine.apply_damage(king, 999, "physical", player, show=False)
            game.update(0.05)
        self.assertFalse(king.alive)
        self.assertEqual(game.cutscene["kind"], "gate_sink")
        info = None
        for _ in range(700):
            game.update(0.05)
            if game.cutscene is not None:
                info = game.last_cutscene_info
                self.assertEqual(game.cutscene["kind"], "gate_sink")
            elif info is not None:
                break
        self.assertIsNotNone(info)
        self.assertTrue(info["finished"])
        self.assertEqual(level.gate_sink, 1.0)
        self.assertEqual(level.boss_gate_tiles, [])
        self.assertEqual(len(level.removed_gate_tiles), 1)
        self.assertFalse(level.exit_locked)
        dx = info["gate"][0] - info["hero_target"][0]
        dy = info["gate"][1] - info["hero_target"][1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        side_dot = abs(math.sin(info["camera_yaw"]) * ux
                       + math.cos(info["camera_yaw"]) * uy)
        self.assertGreaterEqual(side_dot, 0.05)
        self.assertLessEqual(side_dot, 0.70)
        self.assertGreaterEqual(info["distance_tiles"], 3.0 - 0.06)
        self.assertLessEqual(info["distance_tiles"], 5.0 + 0.06)
        self.assertGreaterEqual(info["camera_pitch"], 15.0)


if __name__ == "__main__":
    unittest.main()
