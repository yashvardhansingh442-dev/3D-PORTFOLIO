"""Tests for Problem 1 (regeneration replacement) and Problem 4 (modal nav pass-through)."""
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in ("stubs", "validation", "main-file"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import blender_stubs as bs  # noqa: E402
bs.install()
import droplet_generator as dg  # noqa: E402


def _props(**kw):
    d = {k: v[1]["default"] for k, v in dg.DropletProps.__annotations__.items()
         if isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], dict) and "default" in v[1]}
    d.update(dict(
        min_radius=0.02, max_radius=0.04, density=0.15, max_droplet_count=60,
        plane_size=1.0, add_material=False, conform_surface=False,
        micro_enable=False, moisture_enable=False, haze_enable=False,
        behaviour_mode="STAGNANT",
    ))
    d.update(kw)
    return types.SimpleNamespace(**d)


def _mesh_obj(name, vertical=False):
    if vertical:
        verts = [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)]
        nrm = (0, -1, 0)
    else:
        verts = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
        nrm = (0, 0, 1)
    tris = [(0, 1, 2), (0, 2, 3)]
    mesh = types.SimpleNamespace(
        vertices=bs._PropList([types.SimpleNamespace(co=bs.Vector(v)) for v in verts]),
        loop_triangles=bs._PropList([types.SimpleNamespace(vertices=t, normal=bs.Vector(nrm)) for t in tris]),
        calc_loop_triangles=lambda: None,
    )
    o = bs._BlenderObj(
        name=name, type='MESH', material_slots=[],
        matrix_world=bs.Matrix.Diagonal((1, 1, 1, 1)),
        bound_box=[(-1, -1, -1), (1, 1, 1)],
        dimensions=(2.0, 2.0, 2.0),
    )
    o.evaluated_get = lambda dg_: o
    o.to_mesh = lambda: mesh
    o.to_mesh_clear = lambda: None
    return o


def _ctx(props, active=None):
    vl_objs = type("_VL", (dict,), {"active": active})()
    if active is not None:
        vl_objs[active.name] = active
    return types.SimpleNamespace(
        scene=types.SimpleNamespace(droplet_props=props, frame_start=1, frame_end=250),
        active_object=active,
        evaluated_depsgraph_get=lambda: None,
        collection=types.SimpleNamespace(objects=types.SimpleNamespace(link=lambda o: None)),
        selected_objects=[],
        view_layer=types.SimpleNamespace(objects=vl_objs),
    )


def _clear_data():
    dg.bpy.data.objects.clear()
    dg.bpy.data.meshes.clear()
    dg.bpy.data.materials.clear()


class TestRegeneration(unittest.TestCase):
    def setUp(self):
        _clear_data()

    def _run_gen(self, p, active=None):
        op = dg.DROPLETS_OT_generate()
        op.report = lambda *a: None
        return op.execute(_ctx(p, active))

    def test_generate_twice_replaces_same_target_and_keeps_plain_name(self):
        p = _props(seed=1)
        self.assertEqual(self._run_gen(p), {'FINISHED'})
        self.assertEqual(len(dg.bpy.data.objects), 1)
        first_obj = dg.bpy.data.objects[0]
        self.assertEqual(first_obj.name, "Droplets")

        p.seed = 2
        self.assertEqual(self._run_gen(p), {'FINISHED'})
        self.assertEqual(len(dg.bpy.data.objects), 1)
        self.assertEqual(len(dg.bpy.data.meshes), 1)
        self.assertIsNot(dg.bpy.data.objects[0], first_obj)
        self.assertEqual(dg.bpy.data.objects[0].name, "Droplets")

    def test_two_different_targets_keep_each_others_droplets(self):
        a = _mesh_obj("BottleA")
        b = _mesh_obj("BottleB")
        p = _props(seed=1)
        self.assertEqual(self._run_gen(p, a), {'FINISHED'})
        self.assertEqual(self._run_gen(p, b), {'FINISHED'})
        self.assertEqual(len(dg.bpy.data.objects), 2)
        sources = sorted(o.get("droplet_source") for o in dg.bpy.data.objects)
        self.assertEqual(sources, ["BottleA", "BottleB"])

        # Regenerating BottleA replaces only BottleA's droplets
        p.seed = 3
        self.assertEqual(self._run_gen(p, a), {'FINISHED'})
        self.assertEqual(len(dg.bpy.data.objects), 2)
        self.assertEqual(len(dg.bpy.data.meshes), 2)
        sources = sorted(o.get("droplet_source") for o in dg.bpy.data.objects)
        self.assertEqual(sources, ["BottleA", "BottleB"])

    def test_failed_second_run_leaves_old_droplets_untouched(self):
        p = _props(seed=1)
        self.assertEqual(self._run_gen(p), {'FINISHED'})
        old_obj = dg.bpy.data.objects[0]
        old_mesh = dg.bpy.data.meshes[0]

        orig_link = _ctx(p).collection.objects.link
        orig_new = dg.bpy.data.objects.new

        def boom(*a, **k):
            raise RuntimeError("boom")

        dg.bpy.data.objects.new = boom
        try:
            with self.assertRaises(RuntimeError):
                self._run_gen(_props(seed=2))
        finally:
            dg.bpy.data.objects.new = orig_new

        self.assertIn(old_obj, dg.bpy.data.objects)
        self.assertIn(old_mesh, dg.bpy.data.meshes)
        self.assertEqual(len(dg.bpy.data.objects), 1)
        self.assertEqual(len(dg.bpy.data.meshes), 1)

    def test_flowing_then_static_removes_old_flow_object(self):
        a = _mesh_obj("Glass", vertical=True)
        p_flow = _props(behaviour_mode="FLOWING", flow_count=4, density=0.3, max_droplet_count=80)
        orig_fg = dg.ensure_flow_group
        dg.ensure_flow_group = lambda: types.SimpleNamespace(name="Droplet_Flow")
        try:
            self.assertEqual(self._run_gen(p_flow, a), {'FINISHED'})
        finally:
            dg.ensure_flow_group = orig_fg
        names_flow = sorted(o.name for o in dg.bpy.data.objects)
        self.assertIn("Droplets_Flow", names_flow)

        p_stag = _props(behaviour_mode="STAGNANT")
        self.assertEqual(self._run_gen(p_stag, a), {'FINISHED'})
        names_stag = [o.name for o in dg.bpy.data.objects]
        self.assertEqual(names_stag, ["Droplets"])
        self.assertEqual(len(dg.bpy.data.meshes), 1)

    def test_shells_only_keeps_existing_droplets(self):
        a = _mesh_obj("Can")
        self.assertEqual(self._run_gen(_props(), a), {'FINISHED'})
        old_obj = dg.bpy.data.objects[0]

        p_shell = _props(main_enable=False, micro_enable=False, moisture_enable=True)
        # Stub out create_moisture_shell so we only test droplet preservation
        orig_moist = dg.create_moisture_shell
        dg.create_moisture_shell = lambda ctx, props, host: types.SimpleNamespace(
            name="Moisture", select_set=lambda v: None)
        try:
            self.assertEqual(self._run_gen(p_shell, a), {'FINISHED'})
        finally:
            dg.create_moisture_shell = orig_moist

        self.assertIn(old_obj, dg.bpy.data.objects)


class TestModalNavigation(unittest.TestCase):
    def test_nav_events_pass_through_and_esc_cancels(self):
        for op_cls in (dg.DROPLETS_OT_generate, dg.DROPLETS_OT_generate_animation):
            op = op_cls()
            op._cleanup_modal = lambda ctx: None
            op.report = lambda *a: None
            ctx = types.SimpleNamespace()

            for nav in ('MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'):
                res = op.modal(ctx, types.SimpleNamespace(type=nav))
                self.assertEqual(res, {'PASS_THROUGH'}, (op_cls.__name__, nav))

            for cancel in ('ESC', 'RIGHTMOUSE'):
                res = op.modal(ctx, types.SimpleNamespace(type=cancel))
                self.assertEqual(res, {'CANCELLED'}, (op_cls.__name__, cancel))

            for blocked in ('X', 'DEL', 'TAB', 'G'):
                res = op.modal(ctx, types.SimpleNamespace(type=blocked))
                self.assertEqual(res, {'RUNNING_MODAL'}, (op_cls.__name__, blocked))
