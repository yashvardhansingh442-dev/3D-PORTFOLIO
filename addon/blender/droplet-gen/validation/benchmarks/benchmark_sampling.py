"""Benchmark SurfaceSampler extraction and candidate generation in Blender."""
import random
import time
import bpy
from benchmark_generation import _ensure_addon, setup_scene


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    sphere, p = setup_scene(dg, target_count)
    n_candidates = target_count * 4

    t0 = time.perf_counter()
    sampler = dg.SurfaceSampler.from_object(bpy.context, sphere, build_bvh=True)
    t_extract = time.perf_counter() - t0

    rng = random.Random(p.seed)
    t1 = time.perf_counter()
    cands = sampler.candidates(rng, n_candidates)
    t_sample = time.perf_counter() - t1

    return {
        "target_count": target_count,
        "requested_candidates": n_candidates,
        "returned_candidates": len(cands),
        "surface_area": round(float(sampler.total_area), 4),
        "extract_time_sec": round(t_extract, 4),
        "sample_time_sec": round(t_sample, 4),
        "total_time_sec": round(t_extract + t_sample, 4),
        "candidates_per_sec": round(len(cands) / t_sample, 2) if t_sample > 0 else 0.0,
    }
