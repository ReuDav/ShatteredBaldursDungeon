"""The thrown-detail revision check runs in tests, not at game import.

A later model edit used to raise during ``models.py`` import, which stopped the
game from starting.  The check now reports mismatches here, and decoration
falls back to the plain original mesh.
"""
import unittest

from game.render3d import models
from game.render3d.geometry import box
from game.render3d.thrown_detail import _COUNTS, install, source_mismatches


def _box_builder(color, accent=None):
    return box(0.2, 0.2, 0.2, color)


class CurrentSourceTest(unittest.TestCase):
    def test_all_thrown_targets_match_their_fingerprint(self):
        mismatches = source_mismatches(models._BUILDERS)
        self.assertEqual(mismatches, {})

    def test_sling_stone_is_covered(self):
        self.assertIn("item_sling_stone", models._BUILDERS)


class MismatchIsReportedTest(unittest.TestCase):
    def test_changed_builder_is_reported_not_raised(self):
        builders = dict(models._BUILDERS)
        builders["item_bolas"] = _box_builder
        mismatches = source_mismatches(builders)
        self.assertEqual(sorted(mismatches), ["bolas"])

    def test_install_survives_an_unexpected_source(self):
        builders = {"item_" + key: _box_builder for key in _COUNTS}
        thrown, crafted = {}, {}
        install(builders, thrown, crafted)  # must not raise on mismatch
        plain = _box_builder((180, 160, 130))
        mesh = builders["item_dart"]((180, 160, 130))
        self.assertEqual(len(mesh.faces), len(plain.faces))
        self.assertEqual(mesh.face_parts, plain.face_parts)


if __name__ == "__main__":
    unittest.main()
