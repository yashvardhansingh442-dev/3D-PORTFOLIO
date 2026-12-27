"""Benchmark CollisionGrid and place_droplets in Blender."""
import random
import time
import bpy
from benchmark_generation import _ensure_addon, setup_scene


def run_benchmark(root, target_count):
    dg = _ensure_addon(root)
    sphere, p = setup_scene(dg, target_count)
    sampler = dg.SurfaceSampler.from_object(bpy.context, sphere, build_bvh=False)
    rng = random.Random(p.seed)
    grid = dg.CollisionGrid(p.max_radius, p.spacing, dg.footprint_bound(p))
    stats = dg.PlacementStats(target_count)

    checks = 0
    real_collides = grid.collides

    def spy_collides(pos, r):
        nonlocal checks
        checks += 1
        return real_collides(pos, r)

    grid.collides = spy_collides
    shape = lambda pos, n, r, g: dg.make_footprint(pos, n, r, p, g)

    t0 = time.perf_counter()
    placed = list(dg.place_droplets(lambda n: sampler.candidates(rng, n),
                                    rng, p, grid, stats, shape))
    dt = time.perf_counter() - t0

    return {
        "target_count": target_count,
        "placed_count": len(placed),
        "attempts": int(stats.attempts),
        "collision_checks": checks,
        "time_sec": round(dt, 4),
        "checks_per_sec": round(checks / dt, 2) if dt > 0 else 0.0,
    }
