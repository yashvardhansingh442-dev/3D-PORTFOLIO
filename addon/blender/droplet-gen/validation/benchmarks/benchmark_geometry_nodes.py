"""Benchmark Geometry Nodes formation construction, animation, and frame eval in Blender."""
import time
import bpy
from benchmark_generation import _ensure_addon, setup_scene


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    _, p = setup_scene(dg, target_count)
    p.enable_animation = True
    p.anim_mode = "SEQUENTIAL"
    p.anim_style = "SCALE_UP"

    t_ng0 = time.perf_counter()
    ng = dg.build_formation_node_group(p.anim_style)
    t_ng = time.perf_counter() - t_ng0
    bpy.data.node_groups.remove(ng)

    real_rtc = dg.resolve_target_count

    def exact_rtc(sampler, props):
        area = sampler.total_area if sampler is not None else float(props.plane_size) ** 2
        props.diag_surface_area = float(area)
        props.diag_target_count = int(target_count)
        return int(target_count), area

    dg.resolve_target_count = exact_rtc
    try:
        t_anim0 = time.perf_counter()
        res = bpy.ops.droplets.generate_animation()
        t_anim = time.perf_counter() - t_anim0
    finally:
        dg.resolve_target_count = real_rtc

    anim_obj = next((o for o in bpy.context.selected_objects if o.get("is_droplets_object")), None)
    eval_frames = (1, 10, 50, 100, 150)
    t_eval0 = time.perf_counter()
    for f in eval_frames:
        bpy.context.scene.frame_set(f)
        ev = anim_obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        _ = len(me.vertices)
        ev.to_mesh_clear()
    t_eval = time.perf_counter() - t_eval0

    return {
        "status": next(iter(res)),
        "target_count": target_count,
        "placed_count": int(p.diag_placed_count),
        "node_group_build_sec": round(t_ng, 4),
        "animation_gen_sec": round(t_anim, 4),
        "frame_eval_5frames_sec": round(t_eval, 4),
        "avg_frame_eval_ms": round((t_eval / len(eval_frames)) * 1000.0, 2),
    }
