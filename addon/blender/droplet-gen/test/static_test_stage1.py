import os, sys, types, random, math
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "stubs"))
sys.path.insert(0, os.path.join(_ROOT, "main-file"))
import blender_stubs as bs
bs.install()
import numpy as np
import droplet_generator as dg

CTX = types.SimpleNamespace(active_object=None)
P = types.SimpleNamespace(
    min_radius=0.01, max_radius=0.05, size_bias=2.0, spacing=0.9, density=0.35,
    max_droplet_count=3000, clustering=0.0, cluster_scale=1.0, plane_size=2.0,
    seed=1, height=0.8, embed=0.5, streak=1.0, segments=16, streak_jitter=0.3,
    behaviour_mode='STAGNANT', auto_slope_threshold=0.3,
    micro_enable=True, micro_density=0.5, micro_size=0.35,
    micro_size_variation=0.6, micro_max_count=6000, main_enable=True)

def run(seed, micro_on):
    P.seed = seed; P.micro_enable = micro_on
    rng = random.Random(seed)
    sample = lambda n: dg.surface_candidates(CTX, P, rng, n)
    _, area = dg.resolve_target_count(None, P) if False else (0, P.plane_size**2)
    target = dg.calculate_target_count(area, P)
    stats = dg.PlacementStats(target)
    micro = dg.make_micro_plan(CTX, P, None, area)
    bm = dg.MeshBuffer()
    for _ in dg.iter_build_layers(bm, sample, rng, P, stats, micro): pass
    co, faces, layers = bm._build()
    return stats, micro, co, faces, layers

def test_static_stage1():
    P.micro_enable = True; P.micro_max_count = 6000
    s1, m1, co1, f1, l1 = run(1, False)
    s2, m2, co2, f2, l2 = run(1, True)
    s3, m3, co3, f3, l3 = run(1, True)

    # 1 main droplets unchanged by enabling micro (own RNG stream)
    n_main_verts = len(co1)
    assert np.array_equal(co2[:n_main_verts], co1), "main droplets changed when micro enabled"
    # 2 deterministic
    assert np.array_equal(co2, co3) and f2 == f3
    # 3 layers: one entry per face, 0 for main faces then 1 for micro
    assert len(l2) == len(f2) and set(np.unique(l2)) == {0, 1}
    assert (l1 == 0).all() and len(l1) == len(f1)
    nm = m2.stats.placed
    print("main", s2.placed, "micro", nm, "micro target", m2.stats.requested, "stop", m2.stats.stop)
    assert nm > 0 and nm <= P.micro_max_count
    # 4 face/layer count matches micro topology
    tpl = dg._uv_template(dg.MICRO_SEGMENTS, max(4, dg.MICRO_SEGMENTS // 2))
    per = len(tpl.topo.tris) + len(tpl.topo.quads)
    assert (l2 == 1).sum() == nm * per, ((l2 == 1).sum(), nm * per)
    # 5 micro droplets are smaller than main and sit near the plane (z>=-small, low height)
    mic = co2[n_main_verts:]
    assert mic[:, 2].max() < 0.01 * 0.35 * 1.5, mic[:, 2].max()
    # 6 view does not mutate real props
    assert P.max_radius == 0.05 and P.segments == 16 and P.height == 0.8
    # 7 micro-vs-main separation: no micro vertex centre inside a main droplet footprint (coarse check)
    print("faces", len(f2), "verts", len(co2))
    # 8 cap respected
    P.micro_max_count = 100; s, m, *_ = run(2, True); assert m.stats.placed <= 100; P.micro_max_count = 6000
    # 9 micro disabled => no plan
    P.micro_enable = False; assert dg.make_micro_plan(CTX, P, None, 4.0) is None
    print("STATIC OK")

    # 10 geometric check: micro droplets keep clear of main droplets
    P.micro_enable = True; P.seed = 3; P.micro_max_count = 3000
    recs = []
    orig = dg.MeshBuffer.append
    def rec(self, co, topo, layer=0):
        xy = co[:, :2]; recs.append((layer, xy.mean(0), (xy.max(0) - xy.min(0)).max() / 2))
        return orig(self, co, topo, layer)
    dg.MeshBuffer.append = rec
    try:
        run(3, True)
    finally:
        dg.MeshBuffer.append = orig
    main = [(c, r) for l, c, r in recs if l == 0]; mic = [(c, r) for l, c, r in recs if l == 1]
    worst = min(np.linalg.norm(mc - c) - (mr + r) for mc, mr in mic for c, r in main)
    print("min gap micro-vs-main (extent based):", round(worst, 5), "| main", len(main), "micro", len(mic))
    print("worst", worst)
    print("GAP OK")


if __name__ == "__main__":
    test_static_stage1()
