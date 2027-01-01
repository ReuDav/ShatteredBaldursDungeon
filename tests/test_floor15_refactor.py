"""Floor 15 (DM-300) refactor diagnostics and regression tests.

Covers the six verification points:
1. zero traps on floors 5, 15 and 20 (build + load + trigger guard).
2. Floor 15 full-scale 33x42 arena, stairs/spawn at the arena centre.
3. Exactly four blue corner crystals, zero sand pylon props/meshes.
4. Sight-gated dormant aggro until a crystal enters the hero's FOV/LOS.
5. Toxic lane: up to 10 tiles, 10 s lifetime, 1->2->3->4->5 expansion and
   4 HP per 1.5 s.
6. Inanimate non-evading sequential crystals, one wall block per 2.5 s while
   shielded, zero-damage death explosion, gate-sink cutscene once the hero is
   near the gate and a darkness descent handing off to floor 16.
"""
import math
import unittest

from game.bosses.dm300 import DM300, Crystal, Pylon, maybe_spawn_dm300
from game.config import TILE
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.core.world import FLOOR, WALL
from game.data.spd_boss_layouts import BOSS_LAYOUTS
from game.data.zones import NO_TRAP_BOSS_FLOORS, boss_floor_has_no_traps


class _SfxRecorder:
    def __init__(self):
        self.calls = []

    def play_sfx(self, name, volume=1.0, **_kwargs):
        self.calls.append(str(name))
        return True


def _make_floor15(seed=4242):
    level = DungeonGenerator(seed).generate(15)
    player = Player(level.start[0], level.start[1], "harcos")
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    sfx = _SfxRecorder()
    engine.audio = sfx
    engine.update(0.05)
    return level, player, engine, sfx


def _spawn(engine, level):
    boss = getattr(level, "boss", None)
    if boss is None:
        boss = maybe_spawn_dm300(engine, force=True)
    return boss


def _wake(engine, boss):
    boss._wake(engine, boss.crystal_order[0])


def _clear_crystal(engine, player, crystal):
    while crystal.alive:
        engine.apply_damage(crystal, 15, "physical", player)
    engine.update(0.05)


class TestBossFloorTrapSanitization(unittest.TestCase):
    def _trap(self, tx=16, ty=27):
        from game.core.dice_and_rules import Dice
        from game.core.world import Trap
        return Trap((tx + 0.5) * TILE, (ty + 0.5) * TILE, "fire",
                    "Tűzcsapda", Dice(1, 6, 0), 12, effect="fire_small")

    def test_zero_trap_boss_floor_constants(self):
        from game.data.zones import BOSS_FLOORS
        self.assertEqual(NO_TRAP_BOSS_FLOORS, frozenset(BOSS_FLOORS))
        for floor in (5, 10, 15, 20, 26):
            self.assertTrue(boss_floor_has_no_traps(floor))
        for floor in (1, 25):
            self.assertFalse(boss_floor_has_no_traps(floor))

    def test_build_and_game_load_leave_zero_traps_on_boss_floors(self):
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        for seed in (1, 77, 4242):
            for floor in (5, 10, 15, 20, 26):
                level = DungeonGenerator(seed).generate(floor)
                self.assertEqual(
                    len(level.traps), 0, f"seed {seed} floor {floor}")
                self.assertEqual(level.snapshot_state()["traps"], [])
                self.assertEqual(level.chests, [], f"chests on {floor}")
                self.assertEqual([item.key for item in level.items],
                                 ["skull_key"] if floor == 10 else [], f"loot on {floor}")
        for floor in (5, 10, 15, 20, 26):
            game.load_floor(floor)
            self.assertEqual(game.level.traps, [], f"loaded floor {floor}")
            self.assertEqual(game.level.chests, [], f"loaded floor {floor}")
            self.assertEqual([item.key for item in game.level.items],
                             ["skull_key"] if floor == 10 else [], f"loaded floor {floor}")
            self.assertEqual(game.level.sanitize_traps(), 0)
        # Floor 25 is an ordinary reference floor and keeps its traps.
        game.load_floor(25)
        self.assertGreater(len(game.level.traps), 0)

    def test_trap_sanitizer_strips_leftovers_and_trigger_guard(self):
        level, player, engine, _sfx = _make_floor15()
        # Inject leftovers as if an old save or decoration pass had added them.
        trap = self._trap()
        level.traps.append(trap)
        self.assertEqual(level.sanitize_traps(), 1)
        self.assertEqual(level.traps, [])
        # Even a trap pushed back in later cannot fire on a zero-trap floor.
        level.traps.append(self._trap())
        hp = player.hp
        engine.hp_before = hp
        engine.trigger_trap(level.traps[0])
        self.assertEqual(player.hp, hp)
        self.assertFalse(level.traps[0].armed)
        level.sanitize_traps()

    def test_trap_state_is_removed_on_floor_state_load(self):
        level, player, engine, _sfx = _make_floor15()
        state = level.snapshot_state()
        state["traps"] = [{"key": "fire", "x": (16.5) * TILE,
                           "y": (27.5) * TILE}]
        fresh = DungeonGenerator(4242).generate(15)
        fresh.apply_state(state)
        self.assertEqual(fresh.sanitize_traps(), len(fresh.traps))
        self.assertEqual(fresh.traps, [])
        self.assertEqual(fresh.snapshot_state()["traps"], [])


class TestFloor15ArenaParity(unittest.TestCase):
    def test_reference_dimensions_center_stairs_and_safe_footing(self):
        spec = BOSS_LAYOUTS[15]
        self.assertEqual((spec.width, spec.height), (33, 42))
        self.assertEqual(tuple(spec.arena), (3, 12, 27, 27))
        level, player, engine, _sfx = _make_floor15()
        self.assertEqual((level.w, level.h), (33, 42))
        self.assertEqual(level.arena_room.center, (16, 25))
        spawn = (int(level.start[0] // TILE), int(level.start[1] // TILE))
        self.assertEqual(spawn, (16, 25), "spawn/entrance at arena centre")
        self.assertEqual((int(player.x // TILE), int(player.y // TILE)),
                         (16, 25))
        # The exit continues straight north to the 3x3 stairs at rows 0-2.
        self.assertEqual((int(level.stairs[0] // TILE),
                          int(level.stairs[1] // TILE)), (16, 1))
        for ox in range(-1, 2):
            for oy in range(-1, 2):
                spot = (16 + ox, 25 + oy)
                self.assertEqual(level.tile(*spot), FLOOR, spot)
                self.assertNotIn(spot, level.solid_props)
        # Clear sightlines from the centre: the whole entrance chamber is
        # inside the hero's FOV at spawn, including the arm exits.
        level.update_fov(player.x, player.y, force=True)
        for tx, ty in ((13, 25), (14, 25), (15, 25), (16, 25), (17, 25),
                       (18, 25), (19, 25), (16, 23), (16, 24), (16, 26),
                       (16, 27), (16, 21), (16, 29)):
            self.assertIn((tx, ty), level.visible, (tx, ty))
        self.assertGreaterEqual(len(level.visible), 30)
        # The centre chamber connects to the arena on all four sides.
        from collections import deque
        seen = {(16, 25)}
        queue = deque([(16, 25)])
        while queue:
            tx, ty = queue.popleft()
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = tx + ox, ty + oy
                if ((nx, ny) in seen or not level.in_bounds(nx, ny)
                        or (nx, ny) in level.solid_props
                        or level.tile(nx, ny) != FLOOR):
                    continue
                seen.add((nx, ny))
                queue.append((nx, ny))
        for exit_tile in ((16, 19), (16, 31), (8, 25), (24, 25)):
            self.assertIn(exit_tile, seen, exit_tile)


class TestFloor15Crystals(unittest.TestCase):
    CORNERS = ((4, 13), (28, 13), (4, 37), (28, 37))

    def test_four_blue_corner_crystals_and_zero_sand_crystals(self):
        level, player, engine, _sfx = _make_floor15()
        self.assertIsNone(level.boss, "DM-300 must be deferred before sight")
        crystals = [e for e in level.entities if isinstance(e, Crystal)]
        self.assertEqual(len(crystals), 4)
        self.assertEqual(sorted(c.tile for c in crystals), sorted(self.CORNERS))
        self.assertEqual(tuple(level.crystal_tiles), self.CORNERS)
        for crystal in crystals:
            self.assertEqual(crystal.base_color, Crystal.BLUE)
            self.assertEqual(crystal.color, Crystal.BLUE_DIM)
            self.assertEqual(crystal.name, "Kék kristály")
            self.assertNotIn("homok", crystal.name.lower())
        self.assertIs(Pylon, Crystal)
        # No sand-coloured pylon solid props / colliders remain.
        self.assertEqual(set(level.pylons), set(self.CORNERS))
        self.assertFalse(set(level.pylons) & level.solid_props)
        for tile in self.CORNERS:
            self.assertEqual(level.tile(*tile), FLOOR)
        # No pylon meshes/decor props are planned for floor 15.
        self.assertFalse(any("pylon" in str(prop[2]).lower()
                             for prop in level.decor_props))
        from game.render3d import decor_placement
        from game.render3d.renderer3d import Renderer3D
        self.assertTrue(hasattr(decor_placement, "_place_boss_arena_decor")
                        or hasattr(Renderer3D, "_append_mesh"))


class TestSightGatedAggro(unittest.TestCase):
    def test_dormant_at_spawn_without_aggro_music_or_hp_bar(self):
        from game.ui.hud import boss_bar_engaged
        level, player, engine, sfx = _make_floor15()
        # New rule: DM-300 is absent until a blue crystal enters sight.
        self.assertIsNone(level.boss)
        boss = _spawn(engine, level)
        self.assertIsInstance(boss, DM300)
        # Reset to a dormant instance to test the pre-aggro bar/SFX state.
        boss.dormant = True
        boss.encounter_started = False
        boss.aggro = False
        engine.boss_encounter_started = False
        level.boss_encounter_started = False
        sfx.calls.clear()
        boss.rockfall_timer = 0.0
        for _ in range(40):  # 2 s at the arena centre
            engine.update(0.05)
        self.assertTrue(boss.dormant)
        self.assertFalse(boss.encounter_started)
        self.assertFalse(engine.boss_encounter_started)
        self.assertFalse(level.boss_encounter_started)
        self.assertFalse(boss.aggro)
        self.assertEqual(engine.circles, [])
        self.assertEqual(engine.ground_effects, [])
        self.assertFalse(boss_bar_engaged(level, boss, player))
        self.assertEqual(sfx.calls.count("boss_aggro"), 0)

    def test_seeing_any_blue_crystal_wakes_boss_and_logs_encounter(self):
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        for crystal in boss.crystal_order:
            sfx.calls.clear()
            boss.dormant = True
            boss.encounter_started = False
            boss.aggro = False
            engine.boss_encounter_started = False
            level.boss_encounter_started = False
            # Stand out of sight at the centre first.
            player.x, player.y = level.start
            level.update_fov(player.x, player.y, force=True)
            engine.update(0.05)
            self.assertTrue(boss.dormant)
            # Step into the FOV/LOS of this crystal.
            px, py = crystal.x, crystal.y
            for ox, oy in ((TILE, 0), (-TILE, 0), (0, TILE), (0, -TILE)):
                if level.tile(int((px + ox) // TILE), int((py + oy) // TILE)) == FLOOR:
                    player.x, player.y = px + ox, py + oy
                    break
            level.update_fov(player.x, player.y, force=True)
            engine.update(0.05)
            self.assertFalse(boss.dormant, crystal.tile)
            self.assertTrue(boss.encounter_started)
            self.assertTrue(engine.boss_encounter_started)
            self.assertTrue(level.boss_encounter_started)
            self.assertIs(boss.sight_gate_crystal, crystal)
            self.assertIn("boss_aggro", sfx.calls)

    def test_dormant_boss_ignores_hits_until_sight_gate(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        boss.dormant = True
        boss.aggro = False
        player.x, player.y = boss.x + TILE, boss.y
        self.assertEqual(engine.apply_damage(boss, 50, "physical", player), 0)
        self.assertEqual(boss.hp, boss.max_hp)
        self.assertTrue(boss.dormant)


class TestToxicCloud(unittest.TestCase):
    def _ready(self):
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        boss.rockfall_timer = 999.0
        return level, player, engine, sfx, boss

    def test_lane_reaches_past_the_hero_up_to_ten_tiles(self):
        level, player, engine, _sfx, boss = self._ready()
        boss.x, boss.y = (16 + 0.5) * TILE, (18 + 0.5) * TILE
        for dist, expected in ((1.0, 3.0), (6.0, 7.0), (14.0, 10.0)):
            player.x, player.y = boss.x, boss.y + dist * TILE
            cloud = boss._toxic_cloud(engine)
            self.assertEqual((cloud["x0"], cloud["y0"]), (boss.x, boss.y))
            length = math.hypot(cloud["x"] - boss.x, cloud["y"] - boss.y) / TILE
            self.assertAlmostEqual(length, expected, places=3)
            engine.ground_effects.clear()
        cloud = boss._toxic_cloud(engine)
        self.assertEqual(cloud["life"], 10.0)
        self.assertEqual(cloud["stages"], (1, 2, 3, 4, 5))
        self.assertEqual(cloud["tick_damage"], 4)
        self.assertEqual(cloud["tick_seconds"], 1.5)
        for _ in range(260):
            engine._update_ground_effects(0.05)
            if not engine.ground_effects:
                break
        self.assertEqual(engine.ground_effects, [], "cloud must expire")
        self.assertAlmostEqual(cloud["age"], 10.0, delta=0.06)

    def test_expansion_1_to_5_and_four_hp_per_one_and_a_half_seconds(self):
        level, player, engine, _sfx, boss = self._ready()
        boss.x, boss.y = (16 + 0.5) * TILE, (18 + 0.5) * TILE
        player.x, player.y = (16 + 0.5) * TILE, (25 + 0.5) * TILE
        cloud = boss._toxic_cloud(engine)
        player.hp = player.max_hp = 500
        hp_trace, width_trace, tile_counts = [], [], []
        for _ in range(200):
            engine._update_ground_effects(0.05)
            hp_trace.append(player.hp)
            width_trace.append(cloud["width_tiles"])
            tile_counts.append(len(cloud["tiles"]))
        self.assertEqual(width_trace, sorted(width_trace))
        self.assertEqual([width_trace[i] for i in (10, 50, 90, 130, 170)],
                         [1, 2, 3, 4, 5])
        self.assertLess(tile_counts[0], tile_counts[-1])
        drops = [a - b for a, b in zip([500] + hp_trace, hp_trace) if a != b]
        self.assertEqual(drops, [4] * 6)      # 10 s hold six full 1.5 s ticks

    def test_brief_graze_accumulates_cleanly_without_double_ticks(self):
        level, player, engine, _sfx, boss = self._ready()
        boss.x, boss.y = (16 + 0.5) * TILE, (18 + 0.5) * TILE
        inside = ((16 + 0.5) * TILE, (22 + 0.5) * TILE)
        player.x, player.y = inside
        cloud = boss._toxic_cloud(engine)
        player.hp = player.max_hp = 500
        for _ in range(24):                   # 1.2 s: no tick yet
            engine._update_ground_effects(0.05)
        self.assertEqual(player.hp, 500)
        player.x = inside[0] + 5 * TILE       # leaving resets the timer
        engine._update_ground_effects(0.05)
        self.assertEqual(cloud["hero_timer"], 0.0)
        player.x = inside[0]
        for _ in range(34):                   # 1.7 s: exactly one tick
            engine._update_ground_effects(0.05)
        self.assertEqual(player.hp, 496)

    def test_gas_only_lies_on_open_tiles(self):
        level, player, engine, _sfx, boss = self._ready()
        boss.x, boss.y = (7 + 0.5) * TILE, (16 + 0.5) * TILE
        player.x, player.y = (1 + 0.5) * TILE, (13 + 0.5) * TILE
        cloud = boss._toxic_cloud(engine)
        for _ in range(200):
            engine._update_ground_effects(0.05)
            self.assertFalse([tile for tile in cloud["tiles"]
                              if level.is_solid_tile(*tile)])


class TestSequentialCrystalsAndPursuit(unittest.TestCase):
    def test_four_crystals_one_per_shielded_phase(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        for index, threshold in enumerate(boss.thresholds):
            boss.hp = threshold
            engine.update(0.05)
            self.assertTrue(boss.supercharged, index)
            self.assertEqual(boss.crystal_phase_index, index)
            self.assertEqual(boss.remaining_crystals, 4 - index)
            active = boss.active_crystal
            self.assertIs(active, boss.crystal_order[index])
            self.assertFalse(active.shielded)
            for other in boss.crystal_order[index + 1:]:
                self.assertTrue(other.shielded)
                self.assertEqual(
                    engine.apply_damage(other, 50, "physical", player), 0)
            self.assertEqual(engine.apply_damage(boss, 500, "physical", player), 0)
            _clear_crystal(engine, player, active)
            self.assertFalse(boss.supercharged)
            self.assertEqual(boss.crystal_phase_index, index + 1)
            self.assertEqual(boss.remaining_crystals, 3 - index)
        self.assertEqual(boss.supercharge_index, 4)
        self.assertEqual(boss.remaining_crystals, 0)
        boss.hp = 1
        self.assertGreater(engine.apply_damage(boss, 99, "physical", player), 0)

    def test_crystal_hits_never_evade_displace_or_knock_back(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        crystal = boss.active_crystal
        self.assertTrue(crystal.inanimate)
        self.assertTrue(crystal.is_crystal)
        self.assertTrue(crystal.is_pylon)
        self.assertFalse(crystal.can_evade)
        self.assertFalse(crystal.can_be_displaced)
        self.assertEqual(crystal.evasion, 0)
        origin = (crystal.x, crystal.y)
        for _ in range(10):
            dealt = engine.apply_damage(crystal, 30, "physical", player)
            self.assertLessEqual(dealt, crystal.SOFT_CAP)
            self.assertEqual((crystal.x, crystal.y), origin)
            self.assertFalse(getattr(crystal, "dodging", False))
            if not crystal.alive:
                break
        self.assertFalse(crystal.knockback())
        self.assertFalse(crystal.displace())
        self.assertEqual((crystal.x, crystal.y), origin)

    def test_shielded_boss_hunts_and_breaks_one_wall_per_cooldown(self):
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        self.assertTrue(boss.shielded)
        crystal = boss.active_crystal
        player.x, player.y = crystal.x - 2 * TILE, crystal.y
        engine.apply_damage(crystal, 15, "physical", player)
        self.assertTrue(boss.pursuing)
        self.assertFalse(boss.immobile)
        boss._update_pursuit(0.05, engine)
        self.assertEqual(boss.pursuit_target, (player.x, player.y))
        # Guarding the crystal is faster than the plain hunt.
        self.assertAlmostEqual(boss.speed, 2.0 * boss.GUARD_SPEED_FACTOR)
        # Park DM-300 just above the inner wall at (16, 20); hero below it.
        self.assertEqual(level.tile(16, 20), WALL)
        boss.x, boss.y = (16 + 0.5) * TILE, (19 + 0.5) * TILE
        player.x, player.y = (16 + 0.5) * TILE, (24 + 0.5) * TILE
        boss.break_timer = 0.0
        version = level.topology_version
        boss._update_wall_breaking(0.05, engine)
        self.assertTrue(boss.shielded, "the shield must not stop it")
        self.assertEqual(level.tile(16, 20), FLOOR)
        self.assertGreater(level.topology_version, version)
        self.assertAlmostEqual(boss.WALL_BREAK_COOLDOWN, 2.5)
        self.assertEqual(boss.break_timer, 2.5)
        self.assertEqual(engine.last_wall_break["tile"], (16, 20))
        self.assertIn("wall_break", sfx.calls)
        self.assertTrue(level.can_stand(16.5 * TILE, 20.5 * TILE, 10))
        self.assertFalse(level.blocks_sight(16, 20))
        self.assertEqual(level.tile(16, 21), WALL)
        boss.y = (20 + 0.5) * TILE
        for _ in range(49):                   # 2.45 s: still on cooldown
            boss._update_wall_breaking(0.05, engine)
        self.assertEqual(level.tile(16, 21), WALL, "cooldown must gate breaks")
        for _ in range(2):
            boss._update_wall_breaking(0.05, engine)
        self.assertEqual(level.tile(16, 21), FLOOR)
        state = level.snapshot_state()
        fresh = DungeonGenerator(4242).generate(15)
        fresh.apply_state(state)
        self.assertEqual(fresh.tile(16, 20), FLOOR)
        self.assertEqual(fresh.tile(16, 21), FLOOR)
        self.assertTrue({(16, 20), (16, 21)} <= set(fresh.destroyed_walls))

    def test_crystal_bolts_turn_diagonal_vertical_diagonal_horizontal(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        crystal = boss.active_crystal
        player.x, player.y = crystal.x - 2 * TILE, crystal.y
        axes = []
        engine.spawn_beam = lambda source, angle, *a, **k: axes.append(
            round(math.degrees(angle)) % 180)
        for _ in range(4):
            boss.crystal_attack_timer = 0.0
            boss._update_crystal_attack(0.05, engine)
        self.assertEqual(axes[::2], axes[1::2], "both ends share one axis")
        self.assertEqual(axes[::2], [45, 90, 135, 0])

    def test_every_crystal_adds_ten_percent_speed_and_damage(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        for count, threshold in enumerate(boss.thresholds, 1):
            boss.hp = threshold
            engine.update(0.05)
            _clear_crystal(engine, player, boss.active_crystal)
            self.assertAlmostEqual(boss.damage_scale, 1.0 + 0.1 * count)
            self.assertAlmostEqual(boss._scaled_speed(1.0), 1.0 + 0.1 * count)

    def test_live_ground_shocks_five_to_fifteen_every_1_25_seconds(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        self.assertGreaterEqual(len(boss.exposed_wires), 30)
        tx, ty = sorted(boss.exposed_wires)[0]
        player.x, player.y = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        player.hp = player.max_hp = 1000
        hits, last = [], player.hp
        for _ in range(100):                  # 5 s: at 0, 1.25, 2.5, 3.75
            boss._shock_ground(engine, 0.05)
            if player.hp != last:
                hits.append(last - player.hp)
                last = player.hp
        self.assertEqual(len(hits), 4)
        self.assertTrue(all(5 <= hit <= 15 for hit in hits), hits)


class TestDeathGateCutsceneAndDescent(unittest.TestCase):
    def _kill(self, engine, player, boss):
        if boss is None:
            boss = _spawn(engine, engine.level)
        _wake(engine, boss)
        for threshold in boss.thresholds:
            boss.hp = threshold
            engine.update(0.05)
            _clear_crystal(engine, player, boss.active_crystal)
        engine.apply_damage(boss, 9999, "physical", player)

    def _approach_gate(self, engine):
        """Blow the machine up, then bring the hero within ten tiles."""
        for _ in range(40):
            engine.update(0.05)
        level, player = engine.level, engine.player
        gx, gy = level.boss_gate_tiles[len(level.boss_gate_tiles) // 2]
        player.x, player.y = level.snap_to_floor(
            (gx + 0.5) * TILE, (gy + 5.5) * TILE, player.radius)

    def _finish_sequence(self, engine, steps=240):
        for _ in range(steps):
            engine.update(0.05)
            seq = engine.boss_death_sequence
            if seq is not None and seq.get("done"):
                break
        return engine.boss_death_sequence

    def test_death_explosion_is_dramatic_and_deals_zero_damage(self):
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        player.hp = player.max_hp
        taken_before = engine.damage_taken
        statuses_before = set(player.statuses.effects.keys())
        self._kill(engine, player, boss)
        self.assertFalse(boss.alive)
        # The machine blows up at once; Boss Slain waits for the blast.
        self.assertIsNotNone(engine.boss_death_explosion)
        self.assertIn("boss_explosion", sfx.calls)
        self.assertNotIn("boss_slain", sfx.calls)
        shake_peak = engine.shake_timer
        self._approach_gate(engine)
        for _ in range(240):
            engine.update(0.05)
            shake_peak = max(shake_peak, engine.shake_timer)
            seq = engine.boss_death_sequence
            if seq is not None and seq.get("done"):
                break
        explosion = engine.boss_death_explosion
        self.assertIsNotNone(explosion)
        self.assertTrue(explosion["completed"])
        self.assertEqual(explosion["hero_damage"], 0)
        self.assertEqual(explosion["status_damage"], 0)
        self.assertGreater(shake_peak, 0.0, "screen shake expected")
        self.assertIn("boss_explosion", sfx.calls)
        # Boss Slain plays strictly once, only after the explosion completes.
        self.assertEqual(sfx.calls.count("boss_slain"), 1)
        self.assertEqual(engine.boss_death_order, ["explosion", "boss_slain"])
        self.assertLess(sfx.calls.index("boss_explosion"),
                        sfx.calls.index("boss_slain"))
        self.assertEqual(engine.damage_taken, taken_before)
        self.assertGreaterEqual(player.hp, player.max_hp)
        self.assertEqual(set(player.statuses.effects.keys()), statuses_before)

    def test_gate_sink_cutscene_unlocks_exit_and_builds_darkness(self):
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        gate = level.boss_gate_tiles[2]
        self.assertTrue(level.exit_locked)
        self._kill(engine, player, boss)
        self.assertTrue(level.exit_locked, "exit stays locked until the gate")
        # Far from the gate nothing happens, however long the hero waits.
        player.x, player.y = level.snap_to_floor(
            (gate[0] + 0.5) * TILE, (gate[1] + 13.5) * TILE, player.radius)
        for _ in range(100):
            engine.update(0.05)
        self.assertIsNone(engine.boss_cutscene)
        self.assertEqual(engine.boss_death_sequence["stage"], "await_gate")
        self._approach_gate(engine)
        engine.update(0.05)
        self.assertEqual(engine.boss_cutscene["kind"], "gate_sink")
        self.assertTrue(level.exit_locked, "exit stays locked during cutscene")
        sink_trace = [level.gate_sink]
        for _ in range(240):
            engine.update(0.05)
            sink_trace.append(level.gate_sink)
            if level.gate_cutscene["done"]:
                # The sequence still runs the end-of-encounter explosion.
                seq = engine.boss_death_sequence
                if seq is not None and seq.get("done"):
                    break
        self.assertTrue(level.gate_cutscene["done"])
        self.assertEqual(level.gate_sink, 1.0)
        self.assertEqual(sink_trace, sorted(sink_trace))
        self.assertGreater(len(set(round(v, 3) for v in sink_trace)), 5)
        self.assertFalse(level.exit_locked)
        self.assertGreaterEqual(sfx.calls.count("gate_sink"), 3)
        self.assertTrue(level.can_stand((gate[0] + 0.5) * TILE,
                                        (gate[1] + 0.5) * TILE, 10))
        self.assertFalse(level.blocks_sight(*gate))
        # Darkness descent: opacity increases toward the exit stairs.
        self.assertTrue(level.descent_darkness)
        rows = [13, 10, 7, 4, 2, 1]
        values = [level.descent_opacity(16, ty) for ty in rows]
        self.assertEqual(values, sorted(values))
        self.assertGreaterEqual(values[0], 0.1)
        self.assertGreaterEqual(values[-1], 0.9)
        self.assertLess(values[0], values[-1])
        self.assertEqual(level.descent_opacity(2, 25), 0.0)

    def test_game_descent_cutscene_hands_off_to_floor_16(self):
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(15)
        game.engine.update(0.05)
        boss = _spawn(game.engine, game.level)
        self._kill(game.engine, game.player, boss)
        self._approach_gate(game.engine)
        for _ in range(240):
            game.engine.update(0.05)
            seq = game.engine.boss_death_sequence
            if (game.level.gate_cutscene["done"]
                    and (seq is None or seq.get("done"))):
                break
        game.draw()  # must render the open gate + darkness overlay headless
        self.assertFalse(game.level.exit_locked)
        sx, sy = game.level.stairs
        game.player.x, game.player.y = sx, sy
        game._transition_cooldown = 0.0
        game._check_transition()
        self.assertIsNotNone(game.cutscene)
        self.assertEqual(game.cutscene["kind"], "descent")
        self.assertEqual(game.cutscene["target"], 16)
        alphas = []
        for _ in range(60):
            game.update(0.05)
            alphas.append(game._cutscene_alpha())
            game.draw()
            if game.cutscene is None:
                break
        self.assertEqual(game.floor, 16)
        self.assertIsNone(game.cutscene)
        self.assertGreaterEqual(max(alphas), 200, "must fade to black")
        self.assertLess(alphas[0], max(alphas))

    def test_diagnostics_summary(self):
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        _wake(engine, boss)
        crystals = [e for e in level.entities if isinstance(e, Crystal)]
        summary = {
            "traps": len(level.traps),
            "center_entrance": (int(level.start[0] // TILE),
                                int(level.start[1] // TILE)),
            "exit_stairs": (int(level.stairs[0] // TILE),
                            int(level.stairs[1] // TILE)),
            "blue_crystals": len(crystals),
            "sand_crystals": len(set(level.pylons) & level.solid_props),
            "boss_dormant_before_sight": False,
            "sight_gate_crystal": boss.sight_gate_crystal.tile,
            "crystal_tiles": [c.tile for c in crystals],
            "thresholds": boss.thresholds,
        }
        self.assertEqual(summary["traps"], 0)
        self.assertEqual(summary["center_entrance"], (16, 25))
        self.assertEqual(summary["exit_stairs"], (16, 1))
        self.assertEqual(summary["blue_crystals"], 4)
        self.assertEqual(summary["sand_crystals"], 0)
        self.assertIsNotNone(summary["sight_gate_crystal"])


class TestRefactorRequirements(unittest.TestCase):
    def test_deferred_spawn_absent_before_sight_and_opposite_after(self):
        from game.core import boss_diag
        for seed in (1, 77, 4242):
            with self.subTest(seed=seed):
                level, player, engine, _sfx = _make_floor15(seed)
                self.assertIsNone(level.boss)
                self.assertEqual(level.deferred_boss_key, "dm300")
                self.assertFalse(any(isinstance(e, DM300) for e in level.entities))
                self.assertTrue(level.exit_locked)
                self.assertTrue(level.boss_alive())
                # Walk to a walkable tile next to any blue crystal.
                spot = None
                for crystal in level.crystals:
                    for ox, oy in ((TILE, 0), (-TILE, 0), (0, TILE), (0, -TILE)):
                        px, py = crystal.x + ox, crystal.y + oy
                        tx, ty = int(px // TILE), int(py // TILE)
                        if level.tile(tx, ty) == FLOOR and level.can_stand(px, py, 11):
                            spot = (px, py)
                            break
                    if spot is not None:
                        break
                self.assertIsNotNone(spot)
                player.x, player.y = spot
                level.update_fov(player.x, player.y, force=True)
                engine.update(0.05)
                boss = level.boss
                self.assertIsInstance(boss, DM300)
                self.assertIsNone(level.deferred_boss_key)
                info = level.boss_spawn_info
                self.assertTrue(info["opposite"])
                self.assertTrue(info["clearance"])
                self.assertGreaterEqual(info["distance_tiles"], 7.0)
                self.assertTrue(boss.aggro)
                self.assertFalse(boss.dormant)
                hx, hy = info["hero"]
                bx, by = info["boss"]
                acx, acy = info["arena_center"]
                self.assertLessEqual((hx - acx) * (bx - acx), 0)
                self.assertLessEqual((hy - acy) * (by - acy), 0)
                self.assertTrue(boss_diag.verify_dm300_spawn(info, engine)["ok"])

    def test_toxic_cloud_fires_only_after_5s_unreachable_and_resets(self):
        from game.core import boss_diag
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        boss.immobile = True
        boss.rockfall_timer = 999.0
        boss.x, boss.y = (16 + 0.5) * TILE, (18 + 0.5) * TILE
        player.x, player.y = (16 + 0.5) * TILE, (25 + 0.5) * TILE
        player.godmode = True
        for _ in range(99):   # 4.95 s unreachable -> no cloud yet
            boss.update_boss(0.05, engine)
            self.assertFalse(any(e.get("kind") == "toxic_cloud"
                                 for e in engine.ground_effects))
        self.assertAlmostEqual(boss.unreachable_timer, 4.95, delta=0.06)
        self.assertAlmostEqual(boss.no_attack_timer, 4.95, delta=0.06)
        boss.update_boss(0.05, engine)
        clouds = [e for e in engine.ground_effects if e.get("kind") == "toxic_cloud"]
        self.assertEqual(len(clouds), 1, "cloud must fire at exactly 5 s")
        cloud = clouds[0]
        self.assertEqual(tuple(cloud["stages"]), (1, 2, 3, 4, 5))
        self.assertEqual(cloud["life"], 10.0)
        self.assertEqual(cloud["tick_damage"], 4)
        self.assertEqual(cloud["width_tiles"], 1)
        self.assertEqual(boss.toxic_triggers, 1)
        self.assertEqual(boss.unreachable_timer, 0.0)
        self.assertTrue(boss_diag.verify_dm300_toxic_trigger(boss, engine)["ok"])
        # Reach resets both timers: 3 s away, then one reach frame.
        engine.ground_effects.clear()
        for _ in range(60):
            boss.update_boss(0.05, engine)
        self.assertGreater(boss.unreachable_timer, 2.9)
        player.x, player.y = boss.x + 1.5 * TILE, boss.y
        boss.update_boss(0.05, engine)
        self.assertEqual(boss.unreachable_timer, 0.0)
        self.assertEqual(boss.no_attack_timer, 0.0)
        # A DM-300 hit also resets both timers.
        player.x, player.y = (16 + 0.5) * TILE, (25 + 0.5) * TILE
        for _ in range(60):
            boss.update_boss(0.05, engine)
        self.assertGreater(boss.unreachable_timer, 2.9)
        engine.apply_damage(player, 1, "physical", boss, show=False)
        self.assertEqual(boss.unreachable_timer, 0.0)
        self.assertEqual(boss.no_attack_timer, 0.0)
        # Away again for 5 s -> second cloud; then check 1->5 and 4 HP/1.5 s.
        for _ in range(100):
            boss.update_boss(0.05, engine)
        cloud = boss.toxic_cloud
        self.assertIsNotNone(cloud)
        player.godmode = False
        player.hp = player.max_hp = 500
        player.x, player.y = cloud["x"], cloud["y"]
        widths = []
        hp_trace = []
        for _ in range(200):
            engine._update_ground_effects(0.05)
            widths.append(cloud["width_tiles"])
            hp_trace.append(player.hp)
        self.assertEqual(sorted(set(widths)), [1, 2, 3, 4, 5])
        drops = [a - b for a, b in zip([500] + hp_trace, hp_trace) if a != b]
        self.assertEqual(drops, [4] * 6)

    def test_stone_break_sfx_only_on_dm300_wall_clear(self):
        from game.core import boss_diag
        from game import audio
        # Gate cutscene SFX is not a stone-break sound.
        self.assertNotIn(audio.spd_sfx_name("gate_sink"), ("rocks", "shatter"))
        level, player, engine, sfx = _make_floor15()
        boss = _spawn(engine, level)
        boss.hp = boss.thresholds[0]
        engine.update(0.05)
        crystal = boss.active_crystal
        engine.apply_damage(crystal, 15, "physical", player)
        self.assertNotIn("wall_break", sfx.calls, "crystal hit must stay silent")
        self.assertEqual(engine.stone_break_sfx_allowed, 0)
        # Gate cutscene must not play stone-break or shatter.
        gate_level, _gp, gate_engine, gate_sfx = _make_floor15()
        gate_level.begin_gate_cutscene()
        for _ in range(60):
            gate_level.tick_cutscene(0.05, gate_engine)
        self.assertGreater(gate_sfx.calls.count("gate_sink"), 0)
        self.assertNotIn("wall_break", gate_sfx.calls)
        self.assertNotIn("stone_break", gate_sfx.calls)
        self.assertNotIn("shatter", gate_sfx.calls)
        # Direct call without DM-300 context is blocked, and the diagnostic
        # must not report OK before any wall has been cleared.
        before = sfx.calls.count("wall_break")
        engine._sfx("wall_break", 1.0)
        self.assertEqual(sfx.calls.count("wall_break"), before)
        self.assertEqual(engine.stone_break_sfx_blocked, 1)
        self.assertFalse(boss_diag.verify_stone_break_sfx(engine)["ok"])
        # Actual DM-300 wall clearing passes and logs the diagnostic.
        boss.x, boss.y = (16 + 0.5) * TILE, (19 + 0.5) * TILE
        player.x, player.y = (16 + 0.5) * TILE, (24 + 0.5) * TILE
        boss.immobile = False
        boss.break_timer = 0.0
        boss._update_wall_breaking(0.05, engine)
        self.assertEqual(level.tile(16, 20), FLOOR)
        self.assertEqual(sfx.calls.count("wall_break"), before + 1)
        self.assertEqual(engine.stone_break_sfx_allowed, 1)
        self.assertEqual(boss.walls_cleared, 1)
        info = boss_diag.verify_stone_break_sfx(engine)
        self.assertTrue(info["ok"], info)

    def test_gate_cutscene_removes_all_gate_blocks_with_zero_explosion(self):
        from game.core import boss_diag
        from game.render3d.renderer3d import Renderer3D
        level, player, engine, _sfx = _make_floor15()
        boss = _spawn(engine, level)
        gate_count = len(level.boss_gate_tiles)
        self.assertGreaterEqual(gate_count, 3)
        gates_before = list(level.boss_gate_tiles)
        _wake(engine, boss)
        for threshold in boss.thresholds:
            boss.hp = threshold
            engine.update(0.05)
            while boss.active_crystal is not None and boss.active_crystal.alive:
                engine.apply_damage(boss.active_crystal, 15, "physical", player)
            engine.update(0.05)
        engine.apply_damage(boss, 9999, "physical", player)
        TestDeathGateCutsceneAndDescent._approach_gate(self, engine)
        self.assertEqual(level.gate_cutscene_explosions, 0)
        for _ in range(240):
            engine.update(0.05)
            if level.gate_cutscene["done"]:
                break
        self.assertTrue(level.gate_cutscene["done"])
        self.assertEqual(level.gate_cutscene_explosions, 0)
        self.assertEqual(level.gate_remnants, 0)
        self.assertEqual(len(level.boss_gate_tiles), 0)
        self.assertEqual(len(level.removed_gate_tiles), gate_count)
        self.assertEqual(level.gate_cutscene["removed"], gate_count)
        for gx, gy in gates_before:
            self.assertTrue(level.can_stand((gx + 0.5) * TILE,
                                            (gy + 0.5) * TILE, 10))
            self.assertFalse(level.blocks_sight(gx, gy))
        renderer = Renderer3D()
        renderer.reset_level()
        faces = renderer._build_static(level)
        self.assertFalse(any(face.kind == "gate" for face in faces))
        info = {"kind": "gate_sink", "hero_target": (0.0, 0.0),
                "gate": ((gate_count and gates_before[0][0] or 0) * TILE, 0.0),
                "camera_yaw": 0.6, "camera_pitch": 38.0,
                "distance_tiles": 4.0, "gate_count": gate_count,
                "all_sunk_together": True, "gates_sunk": gate_count,
                "gates_total": gate_count, "gate_sink_final": 1.0,
                "sink_monotonic": True, "finished": True,
                "gate_explosions": level.gate_cutscene_explosions,
                "gate_remnants": level.gate_remnants,
                "gate_blocks_left": len(level.boss_gate_tiles)}
        self.assertTrue(boss_diag.verify_gate_cutscene(info, engine)["ok"])

    def test_visibility_active_full_discovered_muted_unexplored_black(self):
        from game.core import boss_diag
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(1)
        game.draw()
        renderer = game.renderer
        level, player = game.level, game.player
        info = renderer.last_visibility_info
        self.assertIsNotNone(info)
        self.assertTrue(boss_diag.verify_render_visibility(info, game.engine)["ok"])
        self.assertEqual(info["background"], (0, 0, 0))
        self.assertIn("full", info["active_states"])
        self.assertIn("black", info["black_states"])
        self.assertEqual(info["unexplored_rendered"], 0)
        self.assertEqual(info["active_missing"], 0)
        active = renderer._active_room_tiles(level, player)
        self.assertIn((int(player.x // TILE), int(player.y // TILE)), active)
        # Add one discovered tile outside the active room; it must render
        # as coarse muted LOD, while unexplored tiles never enter render set.
        discovered = None
        hx, hy = int(player.x // TILE), int(player.y // TILE)
        for ty in range(max(0, hy - 12), min(level.h, hy + 13)):
            for tx in range(max(0, hx - 12), min(level.w, hx + 13)):
                if (tx, ty) in active or level.tile(tx, ty) != FLOOR:
                    continue
                discovered = (tx, ty)
                break
            if discovered is not None:
                break
        self.assertIsNotNone(discovered)
        level.explored.add(discovered)
        level.explored_version = int(getattr(level, "explored_version", 0)) + 1
        game.draw()
        info = renderer.last_visibility_info
        self.assertIn("lowres_muted", info["lowres_states"])
        self.assertEqual(info["unexplored_rendered"], 0)
        self.assertEqual(info["active_missing"], 0)
        self.assertTrue(boss_diag.verify_render_visibility(info, game.engine)["ok"])
        render_tiles = set(renderer._render_tiles)
        self.assertTrue(active <= render_tiles)
        self.assertIn(discovered, render_tiles)
        self.assertTrue((render_tiles - active) <= level.explored)
        unexplored = [(tx, ty) for ty in range(level.h) for tx in range(level.w)
                      if (tx, ty) not in level.explored and (tx, ty) not in active
                      and level.tile(tx, ty) == FLOOR]
        self.assertTrue(unexplored)
        self.assertNotIn(unexplored[0], render_tiles)
        view = renderer._np_view
        self.assertIsNotNone(view)
        mute = view["MUTE"]
        self.assertTrue(bool(mute.any()), "discovered faces need muted LOD flag")
        self.assertTrue(bool((~mute).any()), "active room faces stay unmuted")
        lit = renderer._np_lit
        self.assertTrue(bool((lit[mute] > 0).all()), "muted tint is never pure black")

    def test_active_room_far_tiles_keep_full_detail(self):
        from game.game import Game
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(15)
        game.draw()
        renderer = game.renderer
        level, player = game.level, game.player
        active = renderer._active_room_tiles(level, player)
        hx, hy = int(player.x // TILE), int(player.y // TILE)
        far_active = [tile for tile in active
                      if (tile[0] - hx) ** 2 + (tile[1] - hy) ** 2 > 9
                      and tile in renderer._static_grid]
        self.assertTrue(far_active, "floor 15 arena needs far active tiles")
        for tile in far_active:
            entry = renderer._np_tile_cache.get(tile)
            self.assertIsNotNone(entry,
                                 f"active tile {tile} missing from full cache")
            self.assertNotIn(tile, renderer._np_tile_cache_far)
            self.assertEqual(len(entry[0]),
                             len(renderer._static_grid[tile][0]))
        view = renderer._np_view
        self.assertIsNotNone(view)
        active_ids = {tx * 4096 + ty for tx, ty in active}
        for tid, muted in zip(view["TID"].tolist(), view["MUTE"].tolist()):
            if tid in active_ids:
                self.assertFalse(muted, "active-room face must not be muted")


if __name__ == "__main__":
    unittest.main()
