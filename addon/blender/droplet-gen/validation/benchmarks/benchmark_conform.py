"""Benchmark SurfaceSampler.conform_coords in Blender."""
import random
import time
import bpy
from benchmark_generation import _ensure_addon, setup_scene


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    sphere, p = setup_scene(dg, target_count)
    sampler = dg.SurfaceSampler.from_object(bpy.context, sphere, build_bvh=True)
    rng = random.Random(p.seed)
    cands = sampler.candidates(rng, target_count)

    total_verts = 0
    t0 = time.perf_counter()
    for pos, n in cands:
        t, b = dg.flow_basis(n, rng, p.streak_jitter)
        co, _ = dg.build_droplet(None, pos, t, b, n, 0.01, p, rng)
        sampler.conform_coords(co, pos, n)
        total_verts += len(co)
    dt = time.perf_counter() - t0

    return {
        "target_count": target_count,
        "droplets_conformed": len(cands),
        "total_vertices": total_verts,
        "time_sec": round(dt, 4),
        "verts_per_sec": round(total_verts / dt, 2) if dt > 0 else 0.0,
    }
