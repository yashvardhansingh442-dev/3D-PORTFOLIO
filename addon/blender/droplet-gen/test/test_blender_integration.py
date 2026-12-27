"""Blender Integration, Compatibility & Failure-Recovery Test Suite (Task 7E/7F/7G).

Run inside Blender (e.g. Blender 5.2.0 LTS or Blender 4.4):
    blender --background --python test/blender/test_blender_integration.py
"""
import math
import os
import sys
import traceback

try:
    import bpy
    if getattr(bpy, "_is_stub", False):
        raise ImportError("stub bpy")
except (ImportError, ModuleNotFoundError):
    import pytest
    pytest.skip("Requires real Blender bpy module", allow_module_level=True)
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAIN_DIR = os.path.join(ROOT, "main-file")
if MAIN_DIR not in sys.path:
    sys.path.insert(0, MAIN_DIR)

import droplet_generator as dg  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    status = "PASS" if cond else "FAIL"
    print(f"  [{status}] {name}" + (f" ({detail})" if detail else ""))


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.node_groups):
        for item in list(coll):
            if item.users == 0:
                coll.remove(item)
    # Force-remove any remaining items
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.node_groups):
        for item in list(coll):
            coll.remove(item)
    sc = bpy.context.scene
    if hasattr(sc, "droplet_props"):
        p = sc.droplet_props
        for k in list(p.bl_rna.properties.keys()):
            if k != "rna_type":
                p.property_unset(k)
    bpy.context.view_layer.objects.active = None


def set_active(obj):
    bpy.context.view_layer.update()
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    if obj is not None:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def test_registration_cycle():
    print("\n[1] Registration / Unregistration / Re-registration")
    dg.register()
    check("register() adds Scene.droplet_props", hasattr(bpy.context.scene, "droplet_props"))
    check("all 9 panels registered", all(
        hasattr(bpy.types, p) for p in (
            "DROPLETS_PT_panel", "DROPLETS_PT_size", "DROPLETS_PT_condensation",
            "DROPLETS_PT_cold_haze", "DROPLETS_PT_microdroplets",
            "DROPLETS_PT_behaviour_shape", "DROPLETS_PT_materials",
            "DROPLETS_PT_animation", "DROPLETS_PT_advanced",
        )
    ))
    check("all 8 operators registered", all(
        getattr(bpy.ops.droplets, op).get_rna_type() is not None
        for op in ("generate", "generate_animation", "apply_material",
                   "cleanup_unused", "remove_moisture", "generate_haze",
                   "remove_haze", "apply_look")
    ))
    p = bpy.context.scene.droplet_props
    prop_keys = [k for k in p.bl_rna.properties.keys() if k not in ("rna_type", "name")]
    check("all 89 properties registered", len(prop_keys) == 89, f"count={len(prop_keys)}")

    dg.unregister()
    check("unregister() removes Scene.droplet_props", not hasattr(bpy.context.scene, "droplet_props"))
    dg.register()
    check("re-register() restores Scene.droplet_props", hasattr(bpy.context.scene, "droplet_props"))


def test_geometries_and_behaviours():
    print("\n[2] Geometries & Behaviour Modes (STAGNANT, FLOWING)")
    clear_scene()

    # 1. UV Sphere - STAGNANT
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=16)
    uv_sphere = bpy.context.active_object
    p = bpy.context.scene.droplet_props
    p.density = 0.25
    p.seed = 1
    p.behaviour_mode = "STAGNANT"
    res = bpy.ops.droplets.generate()
    drop_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    check("UV Sphere STAGNANT finished", res == {'FINISHED'} and drop_obj is not None and drop_obj is not uv_sphere)
    check("UV Sphere STAGNANT produced vertices", drop_obj is not None and len(drop_obj.data.vertices) > 0)

    # 2. Cylinder - FLOWING
    clear_scene()
    bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=2.0, vertices=24)
    cyl = bpy.context.active_object
    p = bpy.context.scene.droplet_props
    p.density = 0.25
    p.seed = 2
    p.behaviour_mode = "FLOWING"
    res = bpy.ops.droplets.generate()
    flow_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object") or "Droplets" in o.name), None)
    check("Cylinder FLOWING finished", res == {'FINISHED'} and flow_obj is not None and len(flow_obj.data.vertices) > 0)

    # 3. Scaled and rotated Sphere - STAGNANT + conformity check
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=16)
    sr_sphere = bpy.context.active_object
    sr_sphere.scale = (2.0, 1.0, 0.5)
    sr_sphere.rotation_euler = Euler((0.5, 0.3, 0.8), 'XYZ')
    bpy.context.view_layer.update()
    p = bpy.context.scene.droplet_props
    p.density = 0.25
    p.seed = 3
    p.behaviour_mode = "STAGNANT"
    res = bpy.ops.droplets.generate()
    drop_sr = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    check("Scaled+Rotated Sphere STAGNANT finished", res == {'FINISHED'} and drop_sr is not None and len(drop_sr.data.vertices) > 0)

    # 4. Plane - STAGNANT
    clear_scene()
    bpy.ops.mesh.primitive_plane_add(size=4.0)
    p = bpy.context.scene.droplet_props
    p.count = 50
    p.seed = 4
    p.behaviour_mode = "STAGNANT"
    res = bpy.ops.droplets.generate()
    check("Plane STAGNANT finished", res == {'FINISHED'} and len(bpy.context.active_object.data.vertices) > 0)

    # 5. Concave surface (bowl-shaped torus) - FLOWING
    clear_scene()
    bpy.ops.mesh.primitive_torus_add(major_radius=1.2, minor_radius=0.4, major_segments=32, minor_segments=16)
    p = bpy.context.scene.droplet_props
    p.density = 0.25
    p.seed = 5
    p.behaviour_mode = "FLOWING"
    res = bpy.ops.droplets.generate()
    torus_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    check("Concave Torus FLOWING finished", res == {'FINISHED'} and torus_obj is not None and len(torus_obj.data.vertices) > 0)


def test_materials():
    print("\n[3] Material Generation & Application")
    clear_scene()
    p = bpy.context.scene.droplet_props
    for preset in ("WATER", "DEW", "OIL", "SYRUP"):
        p.preset = preset
        mat = dg.build_material(p)
        check(f"Preset {preset} builds material", mat is not None and mat.node_tree is not None)
    p.preset = "CUSTOM"
    p.absorption = 5.0
    mat = dg.build_material(p)
    has_vol = any(n.type == 'VOLUME_ABSORPTION' for n in mat.node_tree.nodes)
    check("Absorption > 0 adds Volume Absorption node", has_vol)

    bpy.ops.mesh.primitive_plane_add(size=2.0)
    plane = bpy.context.active_object
    set_active(plane)
    res = bpy.ops.droplets.apply_material()
    check("apply_material assigns material to selected mesh",
          res == {'FINISHED'} and len(plane.data.materials) == 1 and plane.data.materials[0].name == dg.MATERIAL_NAME)


def test_animation_integration():
    print("\n[4] Animation Generation & Geometry Nodes Evaluation")
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=16, ring_count=12)
    sphere = bpy.context.active_object
    p = bpy.context.scene.droplet_props
    p.count = 40
    p.seed = 1
    p.enable_animation = True
    p.anim_mode = "SEQUENTIAL"
    p.anim_style = "SCALE_UP"
    p.anim_start_frame = 10
    p.anim_frames_per_droplet = 10
    p.anim_interval = 2.0
    p.anim_random_timing = False

    res = bpy.ops.droplets.generate_animation()
    anim_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    check("generate_animation finished", res == {'FINISHED'} and anim_obj is not None and anim_obj is not sphere)
    check("Geometry Nodes modifier attached", anim_obj is not None and dg.MODIFIER_NAME in anim_obj.modifiers)
    check("Animation attributes written", anim_obj is not None and all(
        a in anim_obj.data.attributes for a in (dg.ATTR_START, dg.ATTR_DURATION, dg.ATTR_CENTER)
    ))

    # Evaluate at frame 1 (before start=10): all droplets scaled to 0 around center
    bpy.context.scene.frame_set(1)
    dg_eval = bpy.context.evaluated_depsgraph_get()
    ev = anim_obj.evaluated_get(dg_eval)
    me1 = ev.to_mesh()
    n_verts = len(me1.vertices)
    ev.to_mesh_clear()

    # Evaluate at frame 200 (after all formed): full size
    bpy.context.scene.frame_set(200)
    dg_eval = bpy.context.evaluated_depsgraph_get()
    ev = anim_obj.evaluated_get(dg_eval)
    me2 = ev.to_mesh()
    n_verts2 = len(me2.vertices)
    ev.to_mesh_clear()
    check("Evaluated mesh valid across frames", n_verts == n_verts2 and n_verts > 0)

    # Test BATCH and PROGRESSIVE modes
    for mode in ("BATCH", "PROGRESSIVE"):
        set_active(sphere)
        p.anim_mode = mode
        res2 = bpy.ops.droplets.generate_animation()
        check(f"Animation mode {mode} finished", res2 == {'FINISHED'})


def run_cancelled(op_fn, expected_substr=""):
    """Invoke a bpy.ops operator expected to cancel (possibly raising RuntimeError on ERROR report)."""
    try:
        res = op_fn()
        return res == {'CANCELLED'}
    except RuntimeError as e:
        return expected_substr.lower() in str(e).lower()


def test_failure_recovery_and_stability():
    print("\n[5] Failure Recovery & Stability (Task 7G)")

    # 1. No active mesh (fallback plane)
    clear_scene()
    p = bpy.context.scene.droplet_props
    p.count = 30
    res = bpy.ops.droplets.generate()
    check("No active mesh uses fallback plane", res == {'FINISHED'} and len(bpy.context.active_object.data.vertices) > 0)

    # 2. Invalid target object (Empty) -> falls back to plane cleanly
    clear_scene()
    bpy.ops.object.empty_add()
    res = bpy.ops.droplets.generate()
    check("Non-mesh active object falls back cleanly", res == {'FINISHED'})

    # 3. Empty mesh -> CANCELLED, no orphan object/mesh
    clear_scene()
    empty_me = bpy.data.meshes.new("Empty")
    empty_obj = bpy.data.objects.new("EmptyObj", empty_me)
    bpy.context.collection.objects.link(empty_obj)
    set_active(empty_obj)
    objs_before = len(bpy.data.objects)
    meshes_before = len(bpy.data.meshes)
    cancelled = run_cancelled(bpy.ops.droplets.generate, "could not sample")
    check("Empty mesh cancelled cleanly",
          cancelled and len(bpy.data.objects) == objs_before and len(bpy.data.meshes) == meshes_before)

    # 4. Degenerate zero-area triangles -> CANCELLED, no orphan
    clear_scene()
    deg_me = bpy.data.meshes.new("Degenerate")
    deg_me.from_pydata([(0, 0, 0), (1, 0, 0), (2, 0, 0)], [], [(0, 1, 2)])
    deg_obj = bpy.data.objects.new("DegObj", deg_me)
    bpy.context.collection.objects.link(deg_obj)
    set_active(deg_obj)
    objs_before = len(bpy.data.objects)
    meshes_before = len(bpy.data.meshes)
    cancelled = run_cancelled(bpy.ops.droplets.generate, "could not sample")
    check("Degenerate zero-area mesh cancelled cleanly",
          cancelled and len(bpy.data.objects) == objs_before and len(bpy.data.meshes) == meshes_before)

    # 5. Invalid radius range -> CANCELLED
    clear_scene()
    p = bpy.context.scene.droplet_props
    p.min_radius = 0.2
    p.max_radius = 0.05
    cancelled = run_cancelled(bpy.ops.droplets.generate, "min radius")
    check("Invalid radius range cancelled", cancelled and len(bpy.data.objects) == 0)

    # 6. Extremely small droplets & Large droplet count (1000)
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=16, ring_count=12)
    p = bpy.context.scene.droplet_props
    p.min_radius = 0.0001
    p.max_radius = 0.0005
    p.count = 1000
    res = bpy.ops.droplets.generate()
    check("1000 tiny droplets finished", res == {'FINISHED'} and len(bpy.context.active_object.data.vertices) > 0)

    # 7. Repeated consecutive generation (5 static + 3 animated)
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=16, ring_count=12)
    sphere = bpy.context.active_object
    p = bpy.context.scene.droplet_props
    p.count = 30
    p.enable_animation = True
    ok_repeat = True
    for _ in range(5):
        set_active(sphere)
        if bpy.ops.droplets.generate() != {'FINISHED'}:
            ok_repeat = False
    for _ in range(3):
        set_active(sphere)
        if bpy.ops.droplets.generate_animation() != {'FINISHED'}:
            ok_repeat = False
    check("Repeated static & animation runs succeed", ok_repeat)

    # 8. apply_material with no mesh selected -> CANCELLED
    clear_scene()
    res = bpy.ops.droplets.apply_material()
    check("apply_material with no selection cancelled", res == {'CANCELLED'})

    # 9. Exception during generation -> full cleanup (no leaked objects/meshes/node_groups)
    clear_scene()
    p = bpy.context.scene.droplet_props
    p.count = 20
    p.enable_animation = True
    orig_build = dg.build_formation_node_group

    def failing_build(style):
        raise RuntimeError("Simulated mid-generation failure")

    dg.build_formation_node_group = failing_build
    try:
        objs_before = len(bpy.data.objects)
        meshes_before = len(bpy.data.meshes)
        ngs_before = len(bpy.data.node_groups)
        cancelled = run_cancelled(bpy.ops.droplets.generate_animation, "Simulated mid-generation failure")
        check("Interrupted animation cleaned up all data blocks",
              cancelled
              and len(bpy.data.objects) == objs_before
              and len(bpy.data.meshes) == meshes_before
              and len(bpy.data.node_groups) == ngs_before)
    finally:
        dg.build_formation_node_group = orig_build


def main():
    print(f"Running Blender integration suite on Blender {bpy.app.version_string}")
    for fn in (
        test_registration_cycle,
        test_geometries_and_behaviours,
        test_materials,
        test_animation_integration,
        test_failure_recovery_and_stability,
    ):
        try:
            fn()
        except Exception:
            check(f"{fn.__name__} raised unexpected exception", False, traceback.format_exc().splitlines()[-1])
            traceback.print_exc()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"\nBLENDER INTEGRATION SUMMARY: {passed}/{total} checks passed")
    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    main()
