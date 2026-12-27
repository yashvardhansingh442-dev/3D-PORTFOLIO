"""Chunk 1 tests (kept passing through Chunk 2): behaviour_mode property, AUTO slope classification, dispatch.

Runs WITHOUT Blender: bpy / bmesh / mathutils are replaced by minimal stubs, so
this checks logic, dispatch and source preservation only.  It does not register
the add-on in a real Blender; run the Blender background check separately.
"""
import importlib.util
import inspect
import math
import os
import struct
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


# ---------------------------------------------------------------- stubs
import blender_stubs as bs
from blender_stubs import Vector

NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_c1_new")
OLD = bs.load(os.path.join(ROOT, "archive", "droplet_generator.orig.py"), "dg_c1_old")


def f32(vals):
    return tuple(struct.unpack("f", struct.pack("f", c))[0] for c in vals)


def tilted(deg):
    """Unit normal whose surface slope is `deg` degrees."""
    a = math.radians(deg)
    return (math.sin(a), 0.0, math.cos(a))


class FakeProps:
    def __init__(self, mode="STAGNANT", thr=35.0):
        self.behaviour_mode = mode
        self.auto_slope_threshold = thr


class Recorder:
    def __init__(self):
        self.calls = []
        self.orig = {}
    def __enter__(self):
        for fn, tag in (("build_stagnant_droplet", "S"),
                        ("build_flowing_droplet", "F")):
            self.orig[fn] = getattr(NEW, fn)
            setattr(NEW, fn, (lambda t: lambda *a, **k:
                              self.calls.append(t) or [])(tag))
        return self
    def __exit__(self, *exc):
        for fn, f in self.orig.items():
            setattr(NEW, fn, f)


def build(mode, normal, thr=35.0, behaviour=None):
    with Recorder() as rec:
        NEW.build_droplet(None, None, None, None, Vector(normal), 0.01,
                          FakeProps(mode, thr), None, behaviour=behaviour)
    return rec.calls


# ---------------------------------------------------------------- tests
class TestProperty(unittest.TestCase):
    def test_1_property_exists(self):
        self.assertIn("behaviour_mode", NEW.DropletProps.__annotations__)
        self.assertIn("auto_slope_threshold", NEW.DropletProps.__annotations__)

    def test_2_default_is_stagnant_and_items(self):
        kind, kw = NEW.DropletProps.__annotations__["behaviour_mode"]
        self.assertEqual(kind, "EnumProperty")
        self.assertEqual(kw["default"], "STAGNANT")
        self.assertEqual([i[0] for i in kw["items"]],
                         ["STAGNANT", "FLOWING", "AUTO"])
        self.assertTrue(all(i[2] for i in kw["items"]))  # tooltips present
        _, th = NEW.DropletProps.__annotations__["auto_slope_threshold"]
        self.assertEqual(th["default"], 35.0)

    def test_existing_defaults_unchanged(self):
        for name, (kind, kw) in OLD.DropletProps.__annotations__.items():
            new_kind, new_kw = NEW.DropletProps.__annotations__[name]
            self.assertEqual((kind, kw.get("default")),
                             (new_kind, new_kw.get("default")), name)


class TestDispatch(unittest.TestCase):
    def test_3_stagnant(self):
        for n in (tilted(0), tilted(90), tilted(60)):
            self.assertEqual(build("STAGNANT", n), ["S"])

    def test_4_flowing(self):
        for n in (tilted(0), tilted(90), (0, 0, -1)):
            self.assertEqual(build("FLOWING", n), ["F"])

    def test_5_auto_below(self):
        self.assertEqual(build("AUTO", tilted(34.0)), ["S"])
        self.assertEqual(build("AUTO", tilted(0)), ["S"])

    def test_6_auto_above(self):
        self.assertEqual(build("AUTO", tilted(36.0)), ["F"])
        self.assertEqual(build("AUTO", tilted(90)), ["F"])

    def test_7_auto_exactly_at_threshold(self):
        self.assertEqual(build("AUTO", tilted(35.0)), ["F"])
        self.assertEqual(build("AUTO", f32(tilted(35.0))), ["F"])  # float32
        self.assertEqual(build("AUTO", tilted(50.0), thr=50.0), ["F"])
        self.assertEqual(build("AUTO", f32(tilted(50.0)), thr=50.0), ["F"])

    def test_threshold_is_configurable(self):
        self.assertEqual(build("AUTO", tilted(45), thr=60.0), ["S"])
        self.assertEqual(build("AUTO", tilted(45), thr=30.0), ["F"])

    def test_missing_property_falls_back_to_stagnant(self):
        with Recorder() as rec:
            NEW.build_droplet(None, None, None, None, Vector((1, 0, 0)),
                              0.01, object(), None)
        self.assertEqual(rec.calls, ["S"])

    def test_explicit_behaviour_overrides_props(self):
        self.assertEqual(build("STAGNANT", tilted(90), behaviour="FLOWING"),
                         ["F"])
        self.assertEqual(build("FLOWING", tilted(0), behaviour="AUTO"), ["S"])
        self.assertEqual(build("STAGNANT", tilted(90), behaviour="AUTO"), ["F"])

    def test_unknown_mode_is_stagnant(self):
        self.assertEqual(build("BOGUS", tilted(90)), ["S"])


class TestSlope(unittest.TestCase):
    def test_8_up(self):
        self.assertAlmostEqual(NEW.slope_angle_degrees((0, 0, 1)), 0.0)
        self.assertEqual(NEW.classify_behaviour((0, 0, 1)), "STAGNANT")

    def test_9_vertical(self):
        for n in ((1, 0, 0), (0, -1, 0), (0.6, 0.8, 0)):
            self.assertAlmostEqual(NEW.slope_angle_degrees(n), 90.0)
            self.assertEqual(NEW.classify_behaviour(n), "FLOWING")

    def test_10_down(self):
        self.assertAlmostEqual(NEW.slope_angle_degrees((0, 0, -1)), 0.0)
        self.assertEqual(NEW.classify_behaviour((0, 0, -1)), "STAGNANT")

    def test_non_unit_normal(self):
        self.assertAlmostEqual(NEW.slope_angle_degrees((0, 0, 5)), 0.0)
        a = NEW.slope_angle_degrees((3, 0, 3))
        self.assertAlmostEqual(a, 45.0)

    def test_11_invalid(self):
        nan, inf = float("nan"), float("inf")
        for bad in ((0, 0, 0), (nan, 0, 1), (0, inf, 0), (1e200, 1e200, 0),
                    None, (1, 2), "abc", ()):
            self.assertIsNone(NEW.slope_angle_degrees(bad), bad)
            self.assertEqual(NEW.classify_behaviour(bad), "STAGNANT", bad)
            self.assertEqual(NEW.classify_behaviour(bad, 0.0), "STAGNANT", bad)
        self.assertEqual(build("AUTO", (0, 0, 0)), ["S"])

    def test_nonfinite_threshold_uses_default(self):
        self.assertEqual(NEW.classify_behaviour(tilted(60), float("nan")),
                         "FLOWING")
        self.assertEqual(NEW.classify_behaviour(tilted(10), float("nan")),
                         "STAGNANT")

    def test_12_deterministic(self):
        n = tilted(37.3)
        first = [NEW.classify_behaviour(n, 35.0) for _ in range(1000)]
        self.assertEqual(set(first), {"FLOWING"})
        self.assertEqual(len({NEW.slope_angle_degrees(n) for _ in range(100)}),
                         1)

    def test_auto_uses_no_random_numbers(self):
        class Boom:
            def __getattr__(self, name):
                raise AssertionError("rng touched: " + name)
        with Recorder():
            NEW.build_droplet(None, None, None, None, Vector(tilted(70)),
                              0.01, FakeProps("AUTO"), Boom())


class TestPreservation(unittest.TestCase):
    def test_13_existing_functions_unchanged(self):
        # CollisionGrid, place_droplets, flow_basis and execute were changed
        # on purpose in Chunk 2 (see test_collision.py); the rest must be as
        # in the pre-Chunk-1 audit version.
        for name in ("build_stagnant_droplet", "build_flowing_droplet",
                     "_create_local_uvsphere", "droplet_axes",
                     "surface_candidates",
                     "attempt_budget", "next_batch_size"):
            self.assertEqual(inspect.getsource(getattr(OLD, name)),
                             inspect.getsource(getattr(NEW, name)), name)

    def test_13b_no_property_removed(self):
        # Chunk 4 deliberately added the animation properties (and only those).
        chunk4 = {"enable_animation", "anim_mode", "anim_style",
                  "anim_start_frame", "anim_frames_per_droplet",
                  "anim_interval", "anim_random_timing", "anim_randomness",
                  "anim_batch_size", "anim_duration", "anim_seed"}
        mat_props = {"limit_ray_depth", "limit_shadows"}
        self.assertEqual(
            set(OLD.DropletProps.__annotations__) | {"behaviour_mode",
                                                   "auto_slope_threshold"}
            | chunk4 | mat_props,
            set(NEW.DropletProps.__annotations__))


class TestUI(unittest.TestCase):
    class Box:
        def __init__(self, log): self.log = log
        def label(self, **k): pass
        def prop(self, data, name, **k): self.log.append(name)
    class Layout(Box):
        def box(self): return TestUI.Box(self.log)
        def column(self, **k): return TestUI.Box(self.log)
        def operator(self, *a, **k): pass

    def draw(self, mode):
        log = []
        panel = types.SimpleNamespace(layout=self.Layout(log))
        obj = types.SimpleNamespace(type="MESH", name="Cube")
        ctx = types.SimpleNamespace(
            active_object=obj,
            scene=types.SimpleNamespace(droplet_props=FakeProps(mode)))
        NEW.DROPLETS_PT_panel.draw(panel, ctx)
        return log

    def test_threshold_only_in_auto(self):
        self.assertIn("behaviour_mode", self.draw("STAGNANT"))
        self.assertNotIn("auto_slope_threshold", self.draw("STAGNANT"))
        self.assertNotIn("auto_slope_threshold", self.draw("FLOWING"))
        self.assertIn("auto_slope_threshold", self.draw("AUTO"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
