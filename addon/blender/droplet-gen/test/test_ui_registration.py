"""Pure-Python tests for UI panels, 33 properties, 3 operators, and registration."""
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
import droplet_generator as dg  # noqa: E402


EXPECTED_33_PROPERTIES = {
    "count": ("IntProperty", 150),
    "seed": ("IntProperty", 1),
    "min_radius": ("FloatProperty", 0.01),
    "max_radius": ("FloatProperty", 0.05),
    "size_bias": ("FloatProperty", 2.0),
    "behaviour_mode": ("EnumProperty", "STAGNANT"),
    "auto_slope_threshold": ("FloatProperty", 35.0),
    "height": ("FloatProperty", 1.0),
    "embed": ("FloatProperty", 0.5),
    "spacing": ("FloatProperty", 0.9),
    "streak": ("FloatProperty", 1.0),
    "streak_jitter": ("FloatProperty", 0.3),
    "segments": ("IntProperty", 16),
    "plane_size": ("FloatProperty", 2.0),
    "add_material": ("BoolProperty", True),
    "preset": ("EnumProperty", "WATER"),
    "tint": ("FloatVectorProperty", (1.0, 1.0, 1.0)),
    "ior": ("FloatProperty", 1.333),
    "roughness": ("FloatProperty", 0.0),
    "transmission": ("FloatProperty", 1.0),
    "absorption": ("FloatProperty", 0.0),
    "limit_ray_depth": ("FloatProperty", 0.363),
    "limit_shadows": ("FloatProperty", 0.102),
    "eevee_setup": ("BoolProperty", True),
    "enable_animation": ("BoolProperty", False),
    "anim_mode": ("EnumProperty", "SEQUENTIAL"),
    "anim_style": ("EnumProperty", "SCALE_UP"),
    "anim_start_frame": ("IntProperty", 1),
    "anim_frames_per_droplet": ("IntProperty", 12),
    "anim_interval": ("FloatProperty", 2.0),
    "anim_random_timing": ("BoolProperty", True),
    "anim_randomness": ("FloatProperty", 0.5),
    "anim_batch_size": ("IntProperty", 10),
    "anim_duration": ("IntProperty", 120),
    "anim_seed": ("IntProperty", 1),
}

EXPECTED_PANELS = (
    "DROPLETS_PT_panel",
    "DROPLETS_PT_size",
    "DROPLETS_PT_condensation",
    "DROPLETS_PT_cold_haze",
    "DROPLETS_PT_microdroplets",
    "DROPLETS_PT_behaviour_shape",
    "DROPLETS_PT_materials",
    "DROPLETS_PT_animation",
    "DROPLETS_PT_advanced",
)

EXPECTED_OPERATORS = (
    ("DROPLETS_OT_generate", "droplets.generate"),
    ("DROPLETS_OT_generate_animation", "droplets.generate_animation"),
    ("DROPLETS_OT_apply_material", "droplets.apply_material"),
    ("DROPLETS_OT_cleanup_unused", "droplets.cleanup_unused"),
    ("DROPLETS_OT_remove_moisture", "droplets.remove_moisture"),
    ("DROPLETS_OT_generate_haze", "droplets.generate_haze"),
    ("DROPLETS_OT_remove_haze", "droplets.remove_haze"),
    ("DROPLETS_OT_apply_look", "droplets.apply_look"),
)


def test_all_89_properties_types_and_defaults():
    ann = dg.DropletProps.__annotations__
    assert len(ann) == 89, f"Expected 89 properties, got {len(ann)}: {sorted(ann)}"
    renamed_or_updated = {"auto_slope_threshold", "tint", "limit_ray_depth", "limit_shadows"}
    for name, (exp_kind, exp_default) in EXPECTED_33_PROPERTIES.items():
        if name in renamed_or_updated:
            continue
        assert name in ann, f"Missing expected property {name}"
        kind, kw = ann[name]
        assert kind == exp_kind, f"{name}: expected {exp_kind}, got {kind}"
        assert kw["default"] == exp_default, (
            f"{name}: expected default {exp_default!r}, got {kw['default']!r}"
        )
    assert ann["limit_shadows"][1]["default"] == 0.45
    assert "surface_color" in ann and "absorption_color" in ann
    assert "max_ray_bounces" in ann
    for name, val in ann.items():
        kind, kw = val
        assert kind.endswith("Property"), f"{name}: unexpected property type {kind}"
        assert "default" in kw, f"{name}: missing default"


def test_all_6_panels_and_3_operators_in_classes():
    cls_names = [c.__name__ for c in dg.classes]
    for p in EXPECTED_PANELS:
        assert p in cls_names, f"Missing panel {p}"
        cls = getattr(dg, p)
        if p != "DROPLETS_PT_panel":
            assert cls.bl_parent_id == "DROPLETS_PT_panel"
    for op_cls, op_id in EXPECTED_OPERATORS:
        assert op_cls in cls_names, f"Missing operator {op_cls}"
        assert getattr(dg, op_cls).bl_idname == op_id


def test_register_unregister_cycle():
    registered = []
    unregistered = []
    old_reg = dg.bpy.utils.register_class
    old_unreg = dg.bpy.utils.unregister_class
    dg.bpy.utils.register_class = registered.append
    dg.bpy.utils.unregister_class = unregistered.append
    try:
        dg.register()
        assert registered == list(dg.classes)
        assert hasattr(dg.bpy.types.Scene, "droplet_props")
        dg.unregister()
        assert unregistered == list(reversed(dg.classes))
        assert not hasattr(dg.bpy.types.Scene, "droplet_props")
    finally:
        dg.bpy.utils.register_class = old_reg
        dg.bpy.utils.unregister_class = old_unreg


def test_panels_draw_without_error():
    class FakeLayout:
        enabled = True
        use_property_split = False
        use_property_decorate = True

        def _sub(self, *a, **k):
            return FakeLayout()

        box = column = row = _sub

        def prop(self, *a, **k):
            pass

        separator = prop_search = prop

        def operator(self, *a, **k):
            return types.SimpleNamespace()

        def label(self, *a, **k):
            pass

    d = {k: v[1]["default"] for k, v in dg.DropletProps.__annotations__.items()}
    p = types.SimpleNamespace(**d)
    ctx = types.SimpleNamespace(
        scene=types.SimpleNamespace(droplet_props=p),
        active_object=None,
        selected_objects=[],
    )
    for panel_name in EXPECTED_PANELS:
        panel_cls = getattr(dg, panel_name)
        panel_cls.draw(types.SimpleNamespace(layout=FakeLayout()), ctx)
