"""Benchmark full droplet generation and memory/datablock cleanup in Blender."""
import os
import sys
import tempfile
import time
import tracemalloc
import bpy


def _ensure_addon(root):
    main_dir = os.path.join(root, "main-file")
    if main_dir not in sys.path:
        sys.path.insert(0, main_dir)
    import droplet_generator as dg
    if not hasattr(bpy.types.Scene, "droplet_props"):
        dg.register()
    return dg


def setup_scene(dg, target_count, seed=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not hasattr(bpy.types.Scene, "droplet_props"):
        dg.register()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=32, ring_count=16)
    sphere = bpy.context.active_object
    p = bpy.context.scene.droplet_props
    p.seed = seed
    p.min_radius = 0.005
    p.max_radius = 0.015
    p.spacing = 0.8
    p.segments = 12
    p.max_droplet_count = max(3000, target_count)
    p.micro_enable = False
    p.moisture_enable = False
    p.haze_enable = False
    p.conform_surface = True
    p.add_material = True
    p.behaviour_mode = "STAGNANT"
    return sphere, p


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    sphere, p = setup_scene(dg, target_count)

    real_rtc = dg.resolve_target_count

    def exact_rtc(sampler, props):
        area = sampler.total_area if sampler is not None else float(props.plane_size) ** 2
        props.diag_surface_area = float(area)
        props.diag_target_count = int(target_count)
        return int(target_count), area

    dg.resolve_target_count = exact_rtc
    try:
        tracemalloc.start()
        t0 = time.perf_counter()
        res = bpy.ops.droplets.generate()
        dt = time.perf_counter() - t0
        cur_mem, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    finally:
        dg.resolve_target_count = real_rtc

    placed = int(p.diag_placed_count)
    drop_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    verts = len(drop_obj.data.vertices) if drop_obj is not None else 0
    return {
        "status": next(iter(res)),
        "target_count": target_count,
        "placed_count": placed,
        "vertices": verts,
        "time_sec": round(dt, 4),
        "droplets_per_sec": round(placed / dt, 2) if dt > 0 else 0.0,
        "peak_py_mb": round(peak_mem / (1024 * 1024), 3),
    }


def run_memory_audit(root, target_count=1000, repeats=5):
    dg = _ensure_addon(root)
    sphere, p = setup_scene(dg, target_count)
    real_rtc = dg.resolve_target_count

    def exact_rtc(sampler, props):
        area = sampler.total_area if sampler is not None else float(props.plane_size) ** 2
        props.diag_surface_area = float(area)
        props.diag_target_count = int(target_count)
        return int(target_count), area

    dg.resolve_target_count = exact_rtc
    counts_per_run = []
    try:
        tracemalloc.start()
        for _ in range(repeats):
            bpy.context.view_layer.objects.active = sphere
            bpy.ops.droplets.generate()
            counts_per_run.append({
                "objects": len(bpy.data.objects),
                "meshes": len(bpy.data.meshes),
                "materials": len(bpy.data.materials),
                "node_groups": len(bpy.data.node_groups),
                "orphaned_meshes": sum(1 for m in bpy.data.meshes if m.users == 0),
                "orphaned_materials": sum(1 for m in bpy.data.materials if m.users == 0),
            })
        _, peak_repeat_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # Failed rollback check
        before_fail = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.node_groups))
        orig_fn = dg.build_formation_node_group

        def fail_fn(style):
            raise RuntimeError("Audit failure")

        dg.build_formation_node_group = fail_fn
        try:
            p.enable_animation = True
            try:
                bpy.ops.droplets.generate_animation()
            except RuntimeError:
                pass
        finally:
            dg.build_formation_node_group = orig_fn
        after_fail = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.node_groups))

        # Save and reopen check
        with tempfile.TemporaryDirectory() as td:
            blend_path = os.path.join(td, "audit.blend")
            bpy.ops.wm.save_as_mainfile(filepath=blend_path)
            bpy.ops.wm.open_mainfile(filepath=blend_path)
            after_reopen = {
                "objects": len(bpy.data.objects),
                "meshes": len(bpy.data.meshes),
                "materials": len(bpy.data.materials),
                "node_groups": len(bpy.data.node_groups),
            }
    finally:
        dg.resolve_target_count = real_rtc

    return {
        "repeats": repeats,
        "initial_run": counts_per_run[0],
        "final_run": counts_per_run[-1],
        "mesh_growth": counts_per_run[-1]["meshes"] - counts_per_run[0]["meshes"],
        "material_duplication": counts_per_run[-1]["materials"] - counts_per_run[0]["materials"],
        "node_group_duplication": counts_per_run[-1]["node_groups"] - counts_per_run[0]["node_groups"],
        "peak_repeat_py_mb": round(peak_repeat_mem / (1024 * 1024), 3),
        "rollback_clean": before_fail == after_fail,
        "after_reopen": after_reopen,
    }
