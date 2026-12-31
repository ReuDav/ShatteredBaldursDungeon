"""Focused regression tests for the sixteen weapons added with the wiki pass.

The tests cover exactly what those weapons promise:
* each hurled weapon leaves the pack, flies as its own model, lands where it
  was aimed and can be picked up again,
* every landed hit spends one point of durability and the last hit breaks the
  weapon instead of dropping it,
* the four new melee weapons are never treated as throwing weapons,
* every sprite taken from the wiki has a weapon key and a real 3D mesh,
* the choice between a sprite relief and a hand-built model is pinned to the
  documented list, so a key cannot move group without anyone noticing.
"""

import math
import os
import pathlib
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.data.items import (  # noqa: E402
    THROWN_WEAPONS, WEAPONS, is_thrown_weapon, item_visual, ranged_ammo_model)
from game.render3d.models import build_model, generic_item_mesh  # noqa: E402
from game.render3d.sprite_meshes import (  # noqa: E402
    FLAT_WEAPONS, SPRITE_WEAPONS, _asset_path, sprite_height)
from tests.test_throwing_and_consumables import (  # noqa: E402
    advance_until_landed, fresh_engine, stationary_dummy)

NEW_MELEE = frozenset({
    "sickle", "sai", "assassins_blade", "stone_gauntlet",
})
NEW_THROWN = frozenset({
    "throwing_knife", "throwing_stone", "fishing_spear", "throwing_club",
    "tipped_dart", "throwing_spear", "kunai", "bolas", "heavy_boomerang",
    "trident", "throwing_hammer", "force_cube",
})
NEW_WEAPONS = NEW_MELEE | NEW_THROWN

SPRITE_DIR = pathlib.Path(__file__).resolve().parent.parent / "assets" / "weapons"
# The two shields were downloaded with the weapons but are off-hand armour.
SHIELD_SPRITES = {"melee/round_shield.png", "melee/greatshield.png"}

# The Shattered PD missile page, tier for tier.  Every picture on it is here,
# and the loot tier has to agree with the table the page prints.  The page also
# lists "Dart with Crossbow" and "Throwing Spike", but has no image for either:
# the first is a dart state, the second only a row in the table.
WIKI_MISSILES = {
    "throwing_knife": 1, "throwing_stone": 1, "dart": 1,
    "fishing_spear": 2, "throwing_club": 2, "shuriken": 2, "tipped_dart": 2,
    "throwing_spear": 3, "kunai": 3, "bolas": 3,
    "javelin": 4, "tomahawk": 4, "heavy_boomerang": 4,
    "trident": 5, "throwing_hammer": 5, "force_cube": 5,
}


def sprite_files() -> set[str]:
    return {path.relative_to(SPRITE_DIR).as_posix()
            for path in SPRITE_DIR.rglob("*")
            if path.suffix.lower() in {".png", ".gif"}}


def mesh_signature(mesh) -> tuple:
    xs = [vertex[0] for vertex in mesh.vertices]
    ys = [vertex[1] for vertex in mesh.vertices]
    zs = [vertex[2] for vertex in mesh.vertices]
    return (len(mesh.faces), round(max(xs) - min(xs), 3),
            round(max(ys) - min(ys), 3), round(max(zs) - min(zs), 3))


class TestThrownItemModels(unittest.TestCase):
    """The item models must not collapse into the generic weapon silhouette."""

    def test_no_thrown_item_falls_back_to_the_generic_model(self):
        generic = mesh_signature(generic_item_mesh())
        for key in THROWN_WEAPONS:
            with self.subTest(weapon=key):
                mesh = build_model(item_visual(key), tuple(WEAPONS[key].color))
                self.assertNotEqual(mesh_signature(mesh), generic)

    def test_thrown_models_are_distinct_where_the_sprites_are(self):
        # The three extra dart variants are drawn with the dart picture on
        # purpose; everything else has to be its own shape.
        shared = {"dart", "incendiary_dart", "curare_dart"}
        signatures = {}
        for key in THROWN_WEAPONS:
            if key in shared:
                continue
            mesh = build_model(item_visual(key), tuple(WEAPONS[key].color))
            signatures.setdefault(mesh_signature(mesh), []).append(key)
        clashes = {sig: keys for sig, keys in signatures.items() if len(keys) > 1}
        self.assertEqual(clashes, {})

    def test_the_hero_holds_the_same_model_the_viewer_shows(self):
        # The viewer, the ground drop and the hand all come from one registry,
        # so a fixed model cannot stay behind in only one of them.
        from game.render3d.models import build_weapon_in_hand

        for key in THROWN_WEAPONS:
            with self.subTest(weapon=key):
                shown = build_model(item_visual(key), WEAPONS[key].color)
                held = build_weapon_in_hand(key, WEAPONS[key].color)
                self.assertEqual(len(held.faces), len(shown.faces), key)

    def test_sprites_resolve_even_when_a_packed_build_bundles_no_assets(self):
        # The packed item viewer sets sys._MEIPASS but shipped no assets; the
        # lookup has to fall back to the copy beside the executable or in the
        # working directory instead of giving every weapon the generic model.
        saved = getattr(sys, "_MEIPASS", None)
        sys._MEIPASS = str(pathlib.Path(tempfile.gettempdir()) / "sb-no-assets-here")
        try:
            for key in THROWN_WEAPONS:
                with self.subTest(weapon=key):
                    self.assertTrue(os.path.isfile(_asset_path(SPRITE_WEAPONS[key])))
        finally:
            if saved is None:
                del sys._MEIPASS
            else:
                sys._MEIPASS = saved


class TestNewWeaponData(unittest.TestCase):
    def test_the_sixteen_new_weapons_are_complete(self):
        self.assertEqual(len(NEW_WEAPONS), 16)
        for key in NEW_WEAPONS:
            with self.subTest(weapon=key):
                weapon = WEAPONS[key]
                self.assertTrue(weapon.name)
                self.assertTrue(weapon.description)
                self.assertIn(weapon.tier, (1, 2, 3, 4, 5))

    def test_every_new_weapon_is_known_to_the_loot_system(self):
        # A weapon missing from the zone pools can never actually drop.
        from game.data.items import GEAR_POOLS

        pooled = {key for pool in GEAR_POOLS.values() for key in pool}
        for key in NEW_WEAPONS:
            self.assertIn(key, pooled, key)

    def test_hurled_weapons_are_ranged_and_carry_a_hit_budget(self):
        for key in NEW_THROWN:
            with self.subTest(weapon=key):
                weapon = WEAPONS[key]
                self.assertIn(key, THROWN_WEAPONS)
                self.assertTrue(is_thrown_weapon(key))
                self.assertTrue(weapon.ranged, key)
                self.assertGreater(weapon.projectile_speed, 0.0, key)
                self.assertGreaterEqual(weapon.durability, 2, key)

    def test_the_wiki_missile_ladder_is_complete_and_tiered(self):
        self.assertEqual(len(WIKI_MISSILES), 16)
        files = sprite_files()
        for key, tier in WIKI_MISSILES.items():
            with self.subTest(weapon=key):
                self.assertIn(key, THROWN_WEAPONS)
                self.assertEqual(WEAPONS[key].tier, tier)
                self.assertIn(SPRITE_WEAPONS[key], files)

    def test_new_melee_weapons_are_never_hurled(self):
        for key in NEW_MELEE:
            with self.subTest(weapon=key):
                weapon = WEAPONS[key]
                self.assertNotIn(key, THROWN_WEAPONS)
                self.assertFalse(is_thrown_weapon(key))
                self.assertFalse(weapon.ranged, key)
                self.assertEqual(weapon.durability, 0, key)


class TestThrownWeaponPath(unittest.TestCase):
    def test_every_new_throwing_weapon_flies_as_its_own_model(self):
        for key in sorted(NEW_THROWN):
            with self.subTest(weapon=key):
                level, player, engine = fresh_engine(seed=5)
                weapon = WEAPONS[key]
                player.add_item(key, 1)
                target = (player.x + 3 * TILE, player.y)
                self.assertTrue(engine.throw_weapon(key, target), key)

                self.assertEqual(player.item_count(key), 0, key)
                projectile = engine.projectiles[-1]
                self.assertEqual(projectile.model_key, key, key)
                # It stops at the aim point, never past the weapon's reach.
                reach = max(1.5, weapon.reach) * TILE
                self.assertAlmostEqual(projectile.limit, min(3 * TILE, reach),
                                       delta=1.0)

                self.assertTrue(advance_until_landed(engine), key)
                landed = [item for item in level.items if item.key == key]
                self.assertEqual(len(landed), 1, key)
                self.assertTrue(landed[0].dropped, key)
                self.assertLessEqual(
                    math.hypot(landed[0].x - target[0], landed[0].y - target[1]),
                    TILE, key)
                # A clean floor throw costs no durability.
                self.assertEqual(player.thrown_uses.get(key), weapon.durability)

    def test_every_new_throwing_weapon_lands_inside_its_reach(self):
        for key in sorted(NEW_THROWN):
            with self.subTest(weapon=key):
                level, player, engine = fresh_engine(seed=6)
                player.add_item(key, 1)
                weapon = WEAPONS[key]
                # Aim far past the limit: the projectile must stop at reach.
                target = (player.x + 40 * TILE, player.y)
                self.assertTrue(engine.throw_weapon(key, target), key)
                self.assertTrue(advance_until_landed(engine), key)
                landed = [item for item in level.items if item.key == key][0]
                travelled = math.hypot(landed.x - player.x, landed.y - player.y)
                self.assertLessEqual(travelled,
                                     max(1.5, weapon.reach) * TILE + TILE, key)


class TestThrownWeaponDurability(unittest.TestCase):
    def test_a_hit_wears_every_new_throwing_weapon_down(self):
        for key in sorted(NEW_THROWN):
            with self.subTest(weapon=key):
                _level, player, engine = fresh_engine(seed=11)
                dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
                player.stats["STR"] = 18        # nothing here is too heavy
                player.add_item(key, 1)
                self.assertTrue(engine.throw_weapon(key, (dummy.x, dummy.y)))
                self.assertTrue(advance_until_landed(engine))

                self.assertLess(dummy.hp, dummy.max_hp, key)
                self.assertEqual(player.thrown_uses.get(key),
                                 WEAPONS[key].durability - 1, key)

    def test_every_new_throwing_weapon_breaks_on_its_last_hit(self):
        for key in sorted(NEW_THROWN):
            with self.subTest(weapon=key):
                level, player, engine = fresh_engine(seed=13)
                dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
                start = (player.x, player.y)
                durability = WEAPONS[key].durability

                for _ in range(durability):
                    player.x, player.y = start
                    player.add_item(key, 1)
                    self.assertTrue(engine.throw_weapon(key, (dummy.x, dummy.y)),
                                    key)
                    self.assertTrue(advance_until_landed(engine), key)

                self.assertIsNone(player.thrown_uses.get(key), key)
                # Every surviving throw is lying on the floor; the breaking
                # hit left nothing behind.
                floor = [item for item in level.items if item.key == key]
                self.assertEqual(len(floor), durability - 1, key)
                self.assertIn("eltört", " ".join(entry.text.lower()
                                                for entry in engine.log.entries))


class TestNewMeleeWeaponsAreNotThrown(unittest.TestCase):
    def test_throwing_a_melee_weapon_is_refused(self):
        for key in sorted(NEW_MELEE):
            with self.subTest(weapon=key):
                _level, player, engine = fresh_engine(seed=17)
                player.add_item(key, 1)
                self.assertFalse(engine.throw_weapon(
                    key, (player.x + 2 * TILE, player.y)))
                self.assertEqual(player.item_count(key), 1)


class TestSpriteCoverage(unittest.TestCase):
    def test_every_wiki_sprite_has_a_weapon_key(self):
        files = sprite_files()
        mapped = set(SPRITE_WEAPONS.values())
        # Nothing points at a file that is not there...
        self.assertEqual(mapped - files, set())
        # ...and every downloaded sprite is used, apart from the two shields.
        self.assertEqual(files - mapped, SHIELD_SPRITES)
        self.assertTrue(SHIELD_SPRITES <= files)

    def test_every_sprite_key_has_a_real_mesh(self):
        for key, relative in sorted(SPRITE_WEAPONS.items()):
            with self.subTest(weapon=key, sprite=relative):
                self.assertIn(key, WEAPONS, relative)
                mesh = build_model(item_visual(key), WEAPONS[key].color)
                self.assertTrue(mesh.faces, key)
                xs = [vertex[0] for vertex in mesh.vertices]
                ys = [vertex[1] for vertex in mesh.vertices]
                zs = [vertex[2] for vertex in mesh.vertices]
                # Rests on the floor at the length the weapon really has: a
                # hafted weapon stands it up, a haftless one lies flat, so
                # for those the length is the footprint.
                self.assertAlmostEqual(min(zs), 0.0, delta=0.01)
                if key in FLAT_WEAPONS:
                    footprint = max(max(xs) - min(xs), max(ys) - min(ys))
                    self.assertAlmostEqual(footprint, sprite_height(key), delta=0.03)
                else:
                    self.assertAlmostEqual(max(zs), sprite_height(key), delta=0.03)

    def test_the_sixteen_new_weapons_all_have_a_sprite_and_a_mesh(self):
        for key in NEW_WEAPONS:
            with self.subTest(weapon=key):
                self.assertIn(key, SPRITE_WEAPONS, key)
                mesh = build_model(item_visual(key), WEAPONS[key].color)
                self.assertGreater(len(mesh.faces), 20, key)


class TestModelChoiceRule(unittest.TestCase):
    """Pin the model-choice rule so it cannot drift silently.

    Every weapon is hand-built geometry now, thrown weapons included: a spear
    is a shaft with a point, a star is four arms, a boomerang is a bent blade.
    Nothing falls back to a picture traced into voxels.  These tests fail if a
    key changes registry without the move being made here on purpose.
    """

    HAND_BUILT = {
        "dagger", "poisoned_dagger", "dirk", "sai", "assassins_blade",
        "worn_shortsword", "shortsword", "sword", "longsword", "broadsword",
        "greatsword", "scimitar", "rapier", "katana", "runic_blade",
        "hand_axe", "battle_axe", "greataxe",
        "mace", "flail",
        "mage_staff", "spear", "quarterstaff", "sickle", "whip",
        "war_hammer", "glaive", "war_scythe",
        "knuckleduster", "stone_gauntlet", "crossbow", "light_crossbow",
        "heavy_crossbow", "pickaxe",
        # BG1 base weapons: bastard sword, club, morning star and the bows
        "bastard_sword", "club", "morning_star", "light_hammer", "wakizashi", "ninjato",
        "shortbow", "longbow", "composite_longbow", "sling",
        # the hurled family
        "dart", "incendiary_dart", "shuriken", "curare_dart", "javelin",
        "tomahawk", "boomerang", "throwing_knife", "poisoned_throwing_knife",
        "throwing_stone",
        "fishing_spear", "throwing_club", "tipped_dart", "throwing_spear",
        "kunai", "bolas", "heavy_boomerang", "trident", "throwing_hammer",
        "force_cube",
    }

    def test_the_four_compact_icons_stay_hand_built(self):
        from game.render3d.models import COMPACT_HAND_MODELS

        self.assertEqual(COMPACT_HAND_MODELS,
                         ("knuckleduster", "stone_gauntlet", "crossbow",
                          "light_crossbow", "heavy_crossbow", "pickaxe"))
        for key in COMPACT_HAND_MODELS:
            with self.subTest(weapon=key):
                # A 24-cell relief of these icons reads as noise, so they must
                # keep real geometry rather than lose it to a refactor.
                self.assertGreaterEqual(len(build_model(f"item_{key}").faces), 40, key)

    def test_only_the_documented_weapons_use_hand_geometry(self):
        from game.render3d.models import (BLADE_MODELS, BOW_MODELS,
                                          COMPACT_HAND_MODELS, HAFTED_MODELS,
                                          POLE_MODELS, RELIEF_WEAPONS,
                                          THROWN_MODELS, _BUILDERS,
                                          _CRAFTED_WEAPONS)

        listed = (set(BLADE_MODELS) | set(HAFTED_MODELS) | set(POLE_MODELS)
                  | set(COMPACT_HAND_MODELS) | set(THROWN_MODELS)
                  | set(BOW_MODELS))
        self.assertEqual(listed, self.HAND_BUILT)
        self.assertEqual(set(_CRAFTED_WEAPONS), listed)
        # Every hurled weapon is hand-built too, like the melee ones.
        self.assertEqual(set(THROWN_MODELS), set(THROWN_WEAPONS))
        self.assertEqual(RELIEF_WEAPONS, frozenset())
        self.assertEqual(set(SPRITE_WEAPONS) - listed, set())
        for key in sorted(listed):
            with self.subTest(weapon=key):
                # The hand-built builder is the one that ends up registered.
                self.assertIs(_BUILDERS[f"item_{key}"], _CRAFTED_WEAPONS[key], key)


class TestKatanaAndPoisonBlade(unittest.TestCase):
    """The katana grew a long slender blade; venom only coats a dagger's tip."""

    @staticmethod
    def _mesh(key: str):
        return build_model(item_visual(key), WEAPONS[key].color)

    @staticmethod
    def _centre_z(mesh, face) -> float:
        return sum(mesh.vertices[index][2] for index in face.indices) / len(face.indices)

    @staticmethod
    def _span_x(mesh, z0: float, z1: float) -> float:
        xs = [vertex[0] for vertex in mesh.vertices if z0 <= vertex[2] <= z1]
        return max(xs) - min(xs)

    def test_katana_blade_is_longer_and_slimmer_than_the_guard(self):
        mesh = self._mesh("katana")
        zs = [vertex[2] for vertex in mesh.vertices]
        height = max(zs) - min(zs)
        # Longer than the old 0.72 shortsword-scale katana, at the sprite length.
        self.assertGreater(height, 0.82)
        self.assertAlmostEqual(height, sprite_height("katana"), delta=0.02)
        blade = self._span_x(mesh, 0.55, 0.75)
        guard = self._span_x(mesh, 0.23, 0.26)
        self.assertLess(blade, 0.09)
        self.assertGreater(guard, 0.13)

    def test_poisoned_dagger_keeps_steel_and_only_the_tip_is_green(self):
        mesh = self._mesh("poisoned_dagger")
        zs = [vertex[2] for vertex in mesh.vertices]
        top, bottom = max(zs), min(zs)
        span = top - bottom

        def green(color) -> bool:
            red, green_channel, blue = color[:3]
            return (green_channel > red + 20 and green_channel > blue + 20)

        for face in mesh.faces:
            z = self._centre_z(mesh, face)
            with self.subTest(z=round(z, 3), color=face.color):
                if z < bottom + span * 0.60:
                    self.assertFalse(green(face.color),
                                     f"venom below the tip: {face.color}")

        tip_colours = [face.color for face in mesh.faces
                       if self._centre_z(mesh, face) > bottom + span * 0.85]
        self.assertTrue(any(green(color) for color in tip_colours), tip_colours)
        # The blade body between the guard and the coating is still steel.
        steel = [face.color for face in mesh.faces
                 if bottom + span * 0.35 < self._centre_z(mesh, face)
                 < bottom + span * 0.70]
        self.assertTrue(any(max(color[:3]) - min(color[:3]) < 12 and
                            min(color[:3]) > 150 for color in steel), steel)


class TestBladeModelsAreDistinct(unittest.TestCase):
    """No two weapon types may collapse into the same sword model again.

    The relief pass once turned every dagger, sword, axe and staff into the
    same staircase blade.  Lengths, widths and a coarse front-view silhouette
    are pinned here so that regression cannot come back unnoticed.
    """

    GRID = 20

    def _shape(self, key: str) -> tuple[float, float, set[tuple[int, int]]]:
        """Height, width and a normalised front-view silhouette of one mesh."""
        mesh = build_model(item_visual(key), WEAPONS[key].color)
        xs = [vertex[0] for vertex in mesh.vertices]
        zs = [vertex[2] for vertex in mesh.vertices]
        height = max(zs) - min(zs)
        width = max(xs) - min(xs)
        cells: set[tuple[int, int]] = set()
        for face in mesh.faces:
            points = [mesh.vertices[index] for index in face.indices]
            centre_x = sum(point[0] for point in points) / len(points)
            centre_z = sum(point[2] for point in points) / len(points)
            cells.add((int((centre_x - min(xs)) / height * self.GRID),
                       int((centre_z - min(zs)) / height * self.GRID)))
        return height, width, cells

    @staticmethod
    def _overlap(first, second) -> float:
        return len(first & second) / max(1, len(first | second))

    def test_lengths_match_the_sprites_and_differ_between_classes(self):
        lengths = {key: self._shape(key)[0] for key in (
            "dagger", "worn_shortsword", "shortsword", "scimitar", "sword",
            "longsword", "broadsword", "greatsword", "spear", "glaive")}
        for key, length in lengths.items():
            with self.subTest(weapon=key):
                self.assertAlmostEqual(length, sprite_height(key), delta=0.03)
        for shorter, longer in (("dagger", "shortsword"),
                                ("shortsword", "sword"),
                                ("sword", "longsword"),
                                ("longsword", "greatsword"),
                                ("scimitar", "broadsword")):
            with self.subTest(shorter=shorter, longer=longer):
                self.assertLess(lengths[shorter], lengths[longer] - 0.05)
        # A shortsword must not be able to pass for a sword in a preview.
        self.assertLessEqual(lengths["shortsword"], lengths["sword"] * 0.75)
        self.assertLessEqual(lengths["worn_shortsword"],
                             lengths["sword"] * 0.75)

    def test_widths_follow_the_weapon_shape(self):
        widths = {key: self._shape(key)[1] for key in (
            "rapier", "dirk", "shortsword", "sword", "greatsword",
            "sickle", "whip", "greataxe")}
        for narrow, wide in (("rapier", "dirk"), ("dirk", "shortsword"),
                             ("shortsword", "sword"), ("sword", "greatsword"),
                             ("sword", "sickle"), ("rapier", "whip"),
                             ("sword", "greataxe")):
            with self.subTest(narrow=narrow, wide=wide):
                self.assertLess(widths[narrow], widths[wide])

    def test_different_weapon_types_do_not_share_a_silhouette(self):
        pairs = (
            ("dagger", "sword"), ("shortsword", "sword"),
            ("rapier", "sword"), ("sickle", "sword"), ("sai", "sword"),
            ("sword", "battle_axe"), ("greataxe", "battle_axe"),
            ("war_hammer", "battle_axe"), ("mage_staff", "spear"),
            ("quarterstaff", "mage_staff"), ("glaive", "spear"),
            ("war_scythe", "glaive"), ("whip", "flail"),
            ("scimitar", "katana"), ("glaive", "battle_axe"), ("light_hammer", "war_hammer"),
            ("wakizashi", "ninjato"),
        )
        shapes: dict[str, set[tuple[int, int]]] = {}
        for first, second in pairs:
            for key in (first, second):
                if key not in shapes:
                    shapes[key] = self._shape(key)[2]
            with self.subTest(first=first, second=second):
                self.assertLess(self._overlap(shapes[first], shapes[second]),
                                0.70,
                                f"{first} and {second} look like the same weapon")


class TestCrossbowPair(unittest.TestCase):
    """The light and heavy crossbow keep their own reload and ammo."""

    def test_reload_times_and_damage_differ(self):
        light = WEAPONS["light_crossbow"]
        heavy = WEAPONS["heavy_crossbow"]
        self.assertAlmostEqual(light.cooldown, 1.5)
        self.assertAlmostEqual(heavy.cooldown, 2.75)
        light_max = light.dice.count * light.dice.sides + light.dice.bonus
        heavy_max = heavy.dice.count * heavy.dice.sides + heavy.dice.bonus
        self.assertLess(light_max, heavy_max)

    def test_both_fire_a_dart_and_the_sling_a_stone(self):
        for key in ("light_crossbow", "heavy_crossbow", "crossbow"):
            self.assertEqual(ranged_ammo_model(key), "item_dart", key)
            self.assertEqual(ranged_ammo_model(f"{key}+2"), "item_dart", key)
        self.assertEqual(ranged_ammo_model("sling"), "item_sling_stone")
        self.assertIsNone(ranged_ammo_model("sword"))

    @staticmethod
    def _fire(key: str, seed: int = 11):
        """Wield ``key``, fire one shot and return (reload, projectile)."""
        _level, player, engine = fresh_engine(seed=seed)
        player.add_item(key, 1)
        player.weapon_key = key
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        if not engine.player_attack(dummy):
            raise AssertionError(f"{key} did not start an attack")
        reload_time = player.attack_cooldown
        for _ in range(60):
            engine.update(0.05)
            if engine.projectiles:
                return reload_time, engine.projectiles[0]
        raise AssertionError(f"{key} fired no projectile")

    def test_firing_sets_the_crossbow_reload_time(self):
        light_reload, _light = self._fire("light_crossbow")
        heavy_reload, _heavy = self._fire("heavy_crossbow")
        self.assertAlmostEqual(light_reload, 1.5)
        self.assertAlmostEqual(heavy_reload, 2.75)

    def test_each_crossbow_fires_its_dart_with_its_own_damage(self):
        _light_reload, light = self._fire("light_crossbow")
        _heavy_reload, heavy = self._fire("heavy_crossbow")
        for projectile, key in ((light, "light_crossbow"),
                                (heavy, "heavy_crossbow")):
            with self.subTest(weapon=key):
                # Ammunition is a visible model, never a pickable thrown item.
                self.assertEqual(projectile.ammo_key, "item_dart")
                self.assertIsNone(projectile.model_key)
                self.assertEqual(projectile.dice, WEAPONS[key].dice)

    def test_the_sling_fires_a_small_white_stone(self):
        _reload, stone = self._fire("sling")
        self.assertEqual(stone.ammo_key, "item_sling_stone")
        self.assertIsNone(stone.model_key)
        self.assertEqual(stone.dice, WEAPONS["sling"].dice)
        # The stone mesh is bright and neutral overall, not a grey rock:
        # shaded faces still pull the average well above mid grey.
        mesh = build_model("item_sling_stone", (238, 236, 228))
        self.assertTrue(mesh.faces)
        brightness = [min(face.color) for face in mesh.faces]
        self.assertGreater(sum(brightness) / len(brightness), 185)
        for face in mesh.faces:
            self.assertLess(max(face.color) - min(face.color), 12, face.color)


if __name__ == "__main__":
    unittest.main()
