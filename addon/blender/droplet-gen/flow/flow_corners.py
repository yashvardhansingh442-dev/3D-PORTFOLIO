"""Exhaustive corner scan of build_flowing_droplet's random parameters.
Lateral ratio (t,b plane) of every ring point to the nearest footprint sphere,
using the builder's own formulas vectorised in numpy (validated vs the real builder)."""
import itertools, math, os, sys, random
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "validation"))
from enclosure_audit import NEW, P, Vector, bs, normal

def axes(rings, segs):
    """Ring parameters s = i/(rings+1) (i = 1..rings) and angles j/segs, exactly like the builder."""
    return np.arange(1, rings + 1) / (rings + 1), 2 * np.pi * np.arange(segs) / segs

def worst_lateral(r, slope_deg, streak, grid, rings=40, segs=36, chunk=1500):
    s_ = math.sin(math.radians(slope_deg)); slope = s_
    chain = NEW.flowing_chain(r, slope, 0.05, streak)
    xc = np.array([c[0] for c in chain]); rad = np.array([c[1] for c in chain])
    size_factor = r / 0.05
    elong = max(1.35, streak) * (0.65 + 0.35 * size_factor) * (0.25 + 0.75 * slope)
    S, TH = axes(rings, segs)
    best_k, best_g = -1.0, None
    for c0 in range(0, len(grid), chunk):
        sub = grid[c0:c0 + chunk]
        k, g = _eval(r, slope, chunk_params(sub), sub, xc, rad, elong, S, TH)
        if k > best_k: best_k, best_g = k, g
    return best_k, best_g

def chunk_params(sub):
    return [np.array(v)[:, None, None] for v in zip(*sub)]

def _eval(r, slope, params, sub, xc, rad, elong, S, TH):
    Lf, ws, m1, m2, ra, rp, aa, ap = params
    L = r * (2.0 + 1.4 * elong * Lf)
    s = S[None, :, None]; th = TH[None, None, :]
    cx = (-0.68 + s) * L
    cy = (m1 * r * (0.3 + 0.7 * slope)) * np.sin(np.pi * s) + (m2 * r * (0.3 + 0.7 * slope)) * np.sin(2*np.pi*s)
    ucap = np.sin(np.pi * s) ** 0.55
    st = s * s * (3 - 2 * s)
    w = r * ws * ucap * (0.28 + 0.78 * st ** 1.15) * (1 + ra * np.sin(3*np.pi*s + rp))
    y = cy + w * (1 + aa * np.cos(th + ap)) * np.cos(th)
    x = cx + 0 * y
    best = np.full(x.shape, np.inf)
    for xcj, rj in zip(xc, rad):
        best = np.minimum(best, np.hypot(x - xcj, y) / rj)
    k = best.reshape(best.shape[0], -1).max(axis=1)
    # pole vertices: on the axis at x = -0.68 L and +0.32 L (cy = 0 there)
    for sp in (0.0, 1.0):
        xp = (-0.68 + sp) * L[:, 0, 0]
        pr = np.full(xp.shape, np.inf)
        for xcj, rj in zip(xc, rad):
            pr = np.minimum(pr, np.abs(xp - xcj) / rj)
        k = np.maximum(k, pr)
    i = int(k.argmax())
    return float(k[i]), sub[i]

def corner_grid():
    ph = np.linspace(0, 2*np.pi, 12, endpoint=False)
    return list(itertools.product((0.75, 1.0, 1.25), (0.88, 1.0, 1.12), (-0.18, 0, 0.18), (-0.08, 0, 0.08),
                                  (-0.10, 0.0, 0.10), ph, (0.02, 0.07), ph))

if __name__ == "__main__":
    if not hasattr(NEW, "build_flowing_droplet") or not hasattr(NEW, "flowing_chain"):
        print("flow_corners.py: legacy build_flowing_droplet/flowing_chain not present in current droplet_generator.py (replaced by FlowJob/build_rivulet); skipping legacy corner scan.")
        sys.exit(0)
    grid = corner_grid()
    print("grid size", len(grid))
    # ---- validate evaluator against the real builder for a few random draws
    class Fixed:
        def __init__(self, vals): self.v = list(vals)
        def uniform(self, a, b): return self.v.pop(0)
        def random(self): return 0.5
    worst_dev = 0
    for slope, streak, r in ((90, 2.0, 0.05), (45, 3.0, 0.02), (20, 1.0, 0.01)):
        g = random.Random(1).choice(grid)
        p = P(behaviour_mode="FLOWING", streak=streak, segments=79)   # s_rings = 79 -> s = i/80
        n = normal(slope, 0); pos = Vector((0, 0, 0))
        fp = NEW.make_footprint(pos, n, r, p, random.Random(0))
        t, b = NEW.flow_basis(n, None, 0.0, angle=0.0)        # orthonormal (t, b, n), t downhill
        # builder only uses n.z for slope: pass a normal with that slope, but build in own basis via t,b given
        bm = bs.FakeBM()
        # draw order in builder: length, width, height, m1, m2, ripple_amp, ripple_phase, asym_amp, asym_phase
        Lf, ws, m1, m2, ra, rp, aa, ap = g
        NEW.build_flowing_droplet(bm, pos, t, b, n, r, p, Fixed([Lf, ws, 1.0, m1, m2, ra, rp, aa, ap]))
        chain = NEW.flowing_chain(r, math.sin(math.radians(slope)), 0.05, streak)
        mx = 0
        for v in bm.verts:
            d = v.co - pos
            u, w = d.dot(t), d.dot(b)
            mx = max(mx, min(math.hypot(u - c[0], w) / c[1] for c in chain))
        vec, _ = worst_lateral(r, slope, streak, [g], rings=79, segs=79)
        worst_dev = max(worst_dev, abs(mx - vec) / mx)
        assert abs(mx - vec) < 1e-9 * max(1.0, mx), "vectorised evaluator disagrees with the real builder"
        print("validate slope=%s streak=%s r=%s: builder %.9f vs vectorised %.9f" % (slope, streak, r, mx, vec))
    print()
    res = []
    for slope in (0, 20, 45, 90):
        for streak in (1.0, 3.0):
            for r in (0.01, 0.05):
                k, g = worst_lateral(r, slope, streak, grid, rings=30, segs=24)
                res.append((k, slope, streak, r, g))
                print("  coarse slope=%s streak=%s r=%s -> %.4f" % (slope, streak, r, k), flush=True)
    res.sort(key=lambda x: -x[0])
    print("FLOWING exhaustive-corner lateral worst (coarse): %.3f" % res[0][0])
    # refine the 3 worst configs at high resolution with only their worst parameter set
    for k, slope, streak, r, g in res[:3]:
        kf, _ = worst_lateral(r, slope, streak, [g], rings=200, segs=180)
        print("  refined: slope=%s streak=%s r=%s params(L,ws,m1,m2,ripA,ripPh,asymA,asymPh)=%s -> %.4f" % (
            slope, streak, r, tuple(round(float(x), 2) for x in g), kf), flush=True)
    print("  configs > 1.0: %d/%d, > 1.07: %d, > 1.2: %d" % (sum(x[0] > 1 for x in res), len(res), sum(x[0] > 1.07 for x in res), sum(x[0] > 1.2 for x in res)))
