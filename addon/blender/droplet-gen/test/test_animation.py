"""Pure-Python unit tests for Chunk 4 Geometry Nodes animation in droplet_generator.py."""
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in ("stubs", "validation", "main-file"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import blender_stubs as bs  # noqa: E402
bs.install()
import animation_fakes as af  # noqa: E402
import droplet_generator as dg  # noqa: E402


def _anim_props(**kw):
    d = {}
    for name, (_kind, info) in dg.DropletProps.__annotations__.items():
        if "default" in info:
            d[name] = info["default"]
    d.update(kw)
    return types.SimpleNamespace(**d)


def test_resolve_animation_settings_defaults_and_clamping():
    p = _anim_props()
    s, w = dg.resolve_animation_settings(p)
    assert s.mode == dg.ANIM_SEQUENTIAL
    assert s.style == dg.FORM_SCALE_UP
    assert s.start == 1
    assert s.frames_per_droplet == 12
    assert s.interval == 2.0
    assert w == []

    bad = _anim_props(
        anim_mode="UNKNOWN",
        anim_style="BOGUS",
        anim_start_frame=-5,
        anim_frames_per_droplet=999999,
        anim_interval=0.0,
        anim_randomness=float("nan"),
        anim_batch_size=0,
        anim_duration=-10,
    )
    s2, w2 = dg.resolve_animation_settings(bad)
    assert s2.mode == dg.ANIM_SEQUENTIAL
    assert s2.style == dg.FORM_SCALE_UP
    assert s2.start == 0
    assert s2.frames_per_droplet == 10000
    assert s2.batch_size == 1
    assert s2.duration == 0
    assert len(w2) >= 5


def test_plan_animation_modes_and_determinism():
    positions = [(float(i), 0.0, 0.0) for i in range(10)]
    for mode in dg.ANIM_MODES:
        for style in dg.FORM_STYLES:
            p = _anim_props(anim_mode=mode, anim_style=style, anim_seed=42)
            s, _ = dg.resolve_animation_settings(p)
            plan_a = dg.plan_animation(positions, s)
            plan_b = dg.plan_animation(positions, s)
            assert plan_a.starts == plan_b.starts
            assert plan_a.durations == plan_b.durations
            assert plan_a.end_frame == plan_b.end_frame
            assert len(plan_a.starts) == 10
            assert all(d >= dg.ANIM_EPS for d in plan_a.durations)


def test_formation_progress_curves():
    for style in dg.FORM_STYLES:
        assert dg.formation_progress(0.0, 10.0, 10.0, style) == 0.0
        assert dg.formation_progress(20.0, 10.0, 10.0, style) == 1.0
        mid = dg.formation_progress(15.0, 10.0, 10.0, style)
        assert 0.0 < mid < 1.0
    assert math.isclose(dg.formation_progress(15.0, 10.0, 10.0, dg.FORM_SCALE_UP), 0.75)
    assert math.isclose(dg.formation_progress(15.0, 10.0, 10.0, dg.FORM_GRADUAL), 0.5)


def test_droplet_vertex_attributes_and_errors():
    recs = [dg.DropletRecord((1.0, 2.0, 3.0), 0, 3), dg.DropletRecord((4.0, 5.0, 6.0), 3, 2)]
    p = _anim_props(anim_style=dg.FORM_GRADUAL, anim_random_timing=False)
    s, _ = dg.resolve_animation_settings(p)
    plan = dg.plan_animation([r.center for r in recs], s)
    attrs = dg.droplet_vertex_attributes(recs, plan, 7)
    assert attrs[dg.ATTR_START][0] == "FLOAT"
    assert attrs[dg.ATTR_START][1][5:] == [dg.NOT_ANIMATED_START, dg.NOT_ANIMATED_START]
    assert attrs[dg.ATTR_CENTER][1][:9] == [1.0, 2.0, 3.0] * 3

    try:
        dg.droplet_vertex_attributes(recs[:1], plan, 7)
        raise AssertionError("expected ValueError on count mismatch")
    except ValueError:
        pass

    bad_rec = [dg.DropletRecord((0.0, 0.0, 0.0), 0, 10)]
    plan1 = dg.plan_animation([(0.0, 0.0, 0.0)], s)
    try:
        dg.droplet_vertex_attributes(bad_rec, plan1, 5)
        raise AssertionError("expected ValueError on vertex out of range")
    except ValueError:
        pass


def test_node_group_matches_formation_progress_3x_and_4x():
    for new_api in (True, False):
        data = af.Data(new_api=new_api)
        old_data = dg.bpy.data
        dg.bpy.data = data
        try:
            for style in dg.FORM_STYLES:
                ng = dg.build_formation_node_group(style)
                pos = (1.5, -0.5, 0.25)
                center = (1.0, 0.0, 0.0)
                start, dur = 10.0, 12.0
                for frame in (5.0, 10.0, 13.0, 16.0, 22.0, 30.0):
                    got = af.evaluate_position(ng, pos, center, start, dur, frame)
                    k = max(dg.ANIM_MIN_SCALE,
                            dg.formation_progress(frame, start, dur, style))
                    exp = tuple(c + (p - c) * k for p, c in zip(pos, center))
                    assert all(math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
                               for a, b in zip(got, exp)), (style, frame, got, exp)
        finally:
            dg.bpy.data = old_data


def test_frame_warnings():
    plan = dg.AnimationPlan([0.0, 5.0], [10.0, 10.0], dg.FORM_SCALE_UP, 250.0)
    scene = types.SimpleNamespace(frame_start=1, frame_end=120)
    w = dg.frame_warnings(plan, scene)
    assert len(w) == 2


def test_generate_animation_and_failure_cleanup():
    p = _anim_props(enable_animation=True, count=20, seed=3, add_material=False)
    old_data = dg.bpy.data
    old_bm_new = dg.bmesh.new
    try:
        dg.bpy.data = af.Data(new_api=True)
        dg.bmesh.new = af.BM
        coll = af.Collection()
        ctx = types.SimpleNamespace(
            scene=types.SimpleNamespace(droplet_props=p, frame_start=1, frame_end=250),
            active_object=None,
            collection=coll,
            selected_objects=[],
            view_layer=types.SimpleNamespace(objects=types.SimpleNamespace(active=None)),
        )
        op = dg.DROPLETS_OT_generate_animation()
        op.report = lambda *a: None
        res = op.execute(ctx)
        assert res == {'FINISHED'}
        assert p.diag_placed_count > 0
        assert len(dg.bpy.data.objects) == 1
        assert len(dg.bpy.data.meshes) == 1
        assert len(dg.bpy.data.node_groups) == 1

        # Failure mid-way must clean up all created data blocks
        dg.bpy.data = af.Data(new_api=True, fail_group_on="GeometryNodeSetPosition")
        try:
            op2 = dg.DROPLETS_OT_generate_animation()
            op2.report = lambda *a: None
            op2.execute(ctx)
            raise AssertionError("expected RuntimeError")
        except RuntimeError:
            pass
        assert len(dg.bpy.data.objects) == 0
        assert len(dg.bpy.data.meshes) == 0
        assert len(dg.bpy.data.node_groups) == 0
    finally:
        dg.bpy.data = old_data
        dg.bmesh.new = old_bm_new
