"""lambda = smallest scale about the sample point so the lambda-scaled footprint (offsets AND radii)
contains every lateral geometry point.  Legacy round droplet: lambda_max = 1.12*1.175 = 1.316."""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "validation"))
from enclosure_audit import NEW, P, Vector, bs, normal
from stag_corners import Fixed, grid as stag_grid
import numpy as np

def lam_points(pts, chain):
    """pts: lateral (u,w) points.  Per point: smallest lam s.t. exists sphere with |p/lam - c| <= rad."""
    P_ = np.array(pts); out = np.full(len(P_), np.inf)
    lams = np.linspace(0.6, 3.0, 2401)
    for c, rad in chain:
        # inside_i(lam) = |p/lam - c| <= rad ; first lam where true
        d = np.hypot(P_[:, 0][:, None] / lams[None, :] - c, P_[:, 1][:, None] / lams[None, :])
        ok = d <= rad
        first = np.where(ok.any(axis=1), lams[ok.argmax(axis=1)], np.inf)
        out = np.minimum(out, first)
    return out.max()

def build_stag(r, slope, streak, h, g, segs=48):
    p = P(behaviour_mode="STAGNANT", streak=streak, height=h, segments=segs)
    n = normal(slope, 0); pos = Vector((0, 0, 0)); t, b = NEW.flow_basis(n, None, 0.0, angle=0.0)
    co, _ = NEW.build_stagnant_droplet(None, pos, t, b, n, r, p, Fixed(list(g)))
    return [(Vector(row).dot(t), Vector(row).dot(b)) for row in co], NEW.stagnant_chain(r, 0.05, h, streak)

def build_flow(r, slope, streak, g, segs=60):
    if not hasattr(NEW, "build_flowing_droplet") or not hasattr(NEW, "flowing_chain"):
        return None, None
    p = P(behaviour_mode="FLOWING", streak=streak, segments=segs)
    n = normal(slope, 0); pos = Vector((0, 0, 0)); t, b = NEW.flow_basis(n, None, 0.0, angle=0.0)
    Lf, ws, m1, m2, ra, rp, aa, ap = g
    co, _ = NEW.build_flowing_droplet(None, pos, t, b, n, r, p, Fixed([Lf, ws, 1.0, m1, m2, ra, rp, aa, ap]))
    return [(Vector(row).dot(t), Vector(row).dot(b)) for row in co], NEW.flowing_chain(r, math.sin(math.radians(slope)), 0.05, streak)

if __name__ == "__main__":
    # stagnant: worst over the corner grid, per (streak, h) at r = max_radius
    for streak, h in ((1.0, 1.0), (2.0, 1.0), (3.0, 1.0), (3.0, 1.25), (2.0, 0.5)):
        w = 0
        for g in stag_grid[::7]:           # thinned for speed
            pts, ch = build_stag(0.05, 0, streak, h, g)
            w = max(w, lam_points(pts, ch))
        print("STAGNANT streak=%s h=%s  lambda_worst=%.3f" % (streak, h, w), flush=True)
    if not hasattr(NEW, "build_flowing_droplet") or not hasattr(NEW, "flowing_chain"):
        print("lambda_metric.py: legacy build_flowing_droplet/flowing_chain not present; skipping FLOWING section.")
        sys.exit(0)
    for slope, streak, r, g in ((90, 1.0, 0.05, (1.25, 1.12, -0.18, 0.08, -0.1, 4.19, 0.07, 3.14)),
                                (45, 3.0, 0.02, (1.25, 1.12, -0.18, 0.08, -0.1, 4.71, 0.07, 3.14)),
                                (90, 3.0, 0.05, (1.25, 1.12, -0.18, 0.08, -0.1, 5.76, 0.07, 3.14))):
        pts, ch = build_flow(r, slope, streak, g)
        print("FLOWING slope=%s streak=%s r=%s lambda=%.3f" % (slope, streak, r, lam_points(pts, ch)), flush=True)
