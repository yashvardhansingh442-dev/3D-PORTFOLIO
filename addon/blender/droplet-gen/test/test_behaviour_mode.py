"""Tests for behaviour_mode property, FlowJob gating, build_droplet, and UI."""
import os
import random
import types
import unittest

import blender_stubs as bs
from blender_stubs import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_c1_new")


def _props(**kw):
    d = {k: v[1]["default"] for k, v in NEW.DropletProps.__annotations__.items()
         if isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], dict) and "default" in v[1]}
    d.update(kw)
    return types.SimpleNamespace(**d)


class TestProperty(unittest.TestCase):
    def test_1_property_exists_and_defaults(self):
        ann = NEW.DropletProps.__annotations__
        self.assertIn("behaviour_mode", ann)
        kind, kw = ann["behaviour_mode"]
        self.assertEqual(kind, "EnumProperty")
        self.assertEqual(kw["default"], "STAGNANT")
        item_ids = [it[0] for it in kw["items"]]
        self.assertEqual(item_ids, ["STAGNANT", "FLOWING"])


class TestFlowGating(unittest.TestCase):
    def test_flow_job_none_in_stagnant_or_no_mesh(self):
        ctx = types.SimpleNamespace(scene=types.SimpleNamespace(frame_start=1, frame_end=250))
        sampler = types.SimpleNamespace()
        src = types.SimpleNamespace(
            dimensions=(1.0, 1.0, 2.0),
            matrix_world=bs.Matrix.Diagonal((1.0, 1.0, 1.0, 1.0)),
            bound_box=[(0, 0, -1), (0, 0, 1)],
        )
        p_stag = _props(behaviour_mode="STAGNANT", flow_count=5)
        self.assertIsNone(NEW._flow_job_for(ctx, p_stag, sampler, src, 50))
        p_flow = _props(behaviour_mode="FLOWING", flow_count=5)
        self.assertIsNone(NEW._flow_job_for(ctx, p_flow, None, src, 50))
        self.assertIsNone(NEW._flow_job_for(ctx, p_flow, sampler, None, 50))
        self.assertIsNone(NEW._flow_job_for(ctx, p_flow, sampler, src, 0))
        job = NEW._flow_job_for(ctx, p_flow, sampler, src, 50)
        self.assertIsNotNone(job)


class TestBuildDroplet(unittest.TestCase):
    def test_build_droplet_returns_coords_and_topology(self):
        p = _props(behaviour_mode="STAGNANT", segments=12, min_radius=0.01, max_radius=0.05)
        n = Vector((0.0, 0.0, 1.0))
        t, b = NEW.flow_basis(n, random.Random(1), p.streak_jitter, angle=0.0)
        co, topo = NEW.build_droplet(None, Vector((0, 0, 0)), t, b, n, 0.03, p, random.Random(2))
        self.assertGreater(len(co), 0)
        self.assertEqual(co.shape[1], 3)
        self.assertTrue(len(topo.tris) > 0 or len(topo.quads) > 0)


class TestUI(unittest.TestCase):
    def test_flow_controls_only_drawn_in_flowing(self):
        shown = []

        class FakeLayout:
            enabled = True
            use_property_split = False
            use_property_decorate = True

            def _sub(self, *a, **k):
                return FakeLayout()

            box = column = row = _sub

            def prop(self, _obj, name, *a, **k):
                shown.append(name)

            def operator(self, *a, **k):
                return types.SimpleNamespace()

            def label(self, *a, **k):
                pass

            separator = prop_search = label

        for mode, expect_flow in (("STAGNANT", False), ("FLOWING", True)):
            shown.clear()
            p = _props(behaviour_mode=mode)
            ctx = types.SimpleNamespace(scene=types.SimpleNamespace(droplet_props=p))
            NEW.DROPLETS_PT_behaviour_shape.draw(types.SimpleNamespace(layout=FakeLayout()), ctx)
            self.assertIn("behaviour_mode", shown)
            self.assertEqual("flow_count" in shown, expect_flow)
