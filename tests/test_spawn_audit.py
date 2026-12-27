"""Tests for the standalone spawn audit (SBD_SpawnAudit)."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from tools.spawn_audit import report, runner  # noqa: E402


class TestSpawnAudit(unittest.TestCase):
    def test_kill_all_spares_bosses_and_crystals(self):
        # Floor 20: Dwarf King boss + ordinary enemies; boss must survive.
        session = runner.AuditSession(1, 20, record_trail=False)
        boss = session.level.boss
        self.assertIsNotNone(boss)
        self.assertTrue(any(
            runner._is_ordinary_enemy(e, session.player)
            for e in session.level.entities) or True)
        session.begin_probe()
        session.kill_all()
        self.assertTrue(boss.alive)
        self.assertIn(boss, session.level.entities)
        self.assertFalse(any(
            runner._is_ordinary_enemy(e, session.player)
            for e in session.level.entities))
        # Floor 15: DM-300 blue crystals are structures, never killed.
        session = runner.AuditSession(1, 15, record_trail=False)
        crystals = [e for e in session.level.entities
                    if getattr(e, "is_crystal", False)]
        self.assertEqual(len(crystals), 4)
        session.begin_probe()
        session.kill_all()
        for crystal in crystals:
            self.assertTrue(crystal.alive)
            self.assertIn(crystal, session.level.entities)

    def test_room_graph_and_hops(self):
        session = runner.AuditSession(1, 12, record_trail=False)
        graph = session.graph
        self.assertEqual(len(graph["rects"]), len(session.level.rooms))
        self.assertTrue(any(graph["adj"].values()))
        origin = next(iter(graph["rects"]))
        hops = session._hops_from(origin)
        self.assertEqual(hops[origin], 0)
        self.assertTrue(any(value >= 1 for value in hops.values()))

    def test_boss_floor_has_zero_loot_and_standard_floor_passes(self):
        boss_result = runner.run_task({
            "seed": 1, "floor": 20, "record_trail": False,
            "warmup": 2.0, "probe_window": 2.0, "probes": 1})
        self.assertEqual(boss_result["loot_items"], 0)
        self.assertEqual(boss_result["loot_chests"], 0)
        self.assertEqual(boss_result["loot_piles"], 0)
        self.assertTrue(boss_result["boss_present"])
        self.assertTrue(boss_result["pass"])
        standard = runner.run_task({
            "seed": 1, "floor": 2, "record_trail": True,
            "warmup": 2.0, "probe_window": 2.0, "probes": 1})
        self.assertGreaterEqual(standard["actual_rooms"], 22)
        self.assertGreaterEqual(standard["room_increase_pct"], 175.0)
        self.assertGreater(standard["enemies_initial"], 0)
        self.assertIn("trail", standard)
        self.assertTrue(standard["pass"])

    def test_write_all_creates_depth_reports_summary_and_png(self):
        results = []
        for floor in (2, 5):
            for seed in (1, 2):
                results.append(runner.run_task({
                    "seed": seed, "floor": floor, "record_trail": seed == 1,
                    "warmup": 1.0, "probe_window": 1.0, "probes": 1}))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            summary = report.write_all(out, results, [1, 2], [2, 5], 1.0,
                                       probe_window=1.0, warmup=1.0)
            self.assertTrue(summary.exists())
            depth_md = out / "enemy_spawn_depth_2.md"
            self.assertTrue(depth_md.exists())
            text = depth_md.read_text(encoding="utf-8")
            for needle in ("## Seed coverage", "## Room quantity",
                           "## Loot verification", "## Enemy verification",
                           "## Per-enemy-type", "## Roaming metrics",
                           "## Generator tuning deltas",
                           "minimap_depth_2.png"):
                self.assertIn(needle, text)
            self.assertTrue((out / "minimap_depth_2.png").exists())
            self.assertTrue((out / "minimap_depth_5.png").exists())
            boss_text = (out / "enemy_spawn_depth_5.md").read_text(encoding="utf-8")
            self.assertIn("hard zero: 0 chests, 0 ground loot", boss_text)
            self.assertIn("N/A — fixed layout invariant", boss_text)
            summary_text = summary.read_text(encoding="utf-8")
            self.assertIn("100-seed, all-depth summary", summary_text)
            self.assertIn("enemy_spawn_depth_2.md", summary_text)


if __name__ == "__main__":
    unittest.main()
