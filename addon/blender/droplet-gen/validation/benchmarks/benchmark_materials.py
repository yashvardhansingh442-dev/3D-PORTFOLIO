"""Benchmark material creation and datablock reuse in Blender."""
import time
import bpy
from benchmark_generation import _ensure_addon, setup_scene


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    _, p = setup_scene(dg, target_count)

    mats_before = len(bpy.data.materials)
    ngs_before = len(bpy.data.node_groups)
    t0 = time.perf_counter()
    for preset in ("WATER", "DEW", "OIL", "SYRUP", "WATER"):
        p.preset = preset
        dg.build_material(p)
    dt = time.perf_counter() - t0

    return {
        "target_count": target_count,
        "builds": 5,
        "time_sec": round(dt, 4),
        "materials_created": len(bpy.data.materials) - mats_before,
        "node_groups_created": len(bpy.data.node_groups) - ngs_before,
    }
