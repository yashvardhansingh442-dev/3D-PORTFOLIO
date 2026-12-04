import math, os, random, sys
sys.path.insert(0, os.path.dirname(__file__))
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from lambda_metric import *
LEG = 1.12 * 1.175
def run(n_seeds):
    out = {}
    for slope, streak, r in ((90, 1.0, 0.05), (45, 2.0, 0.03), (20, 3.0, 0.05)):
        vals = []
        for seed in range(n_seeds):
            g = random.Random(seed)
            # same draw distribution as the builder (uniform over each range)
            prm = (g.uniform(.75, 1.25), g.uniform(.88, 1.12), g.uniform(-.18, .18), g.uniform(-.08, .08),
                   g.uniform(-.10, .10), g.uniform(0, 2*math.pi), g.uniform(.02, .07), g.uniform(0, 2*math.pi))
            pts, ch = build_flow(r, slope, streak, prm, segs=24)
            vals.append(lam_points(pts, ch))
        vals = np.array(vals)
        out[(slope, streak, r)] = (np.median(vals), np.percentile(vals, 99), vals.max(), (vals > LEG).mean())
    return out
for k, (med, p99, mx, frac) in run(300).items():
    print("FLOWING random draws slope=%s streak=%s r=%s: median %.3f  p99 %.3f  max %.3f  > legacy(1.316): %.1f%%" % (*k, med, p99, mx, 100*frac), flush=True)
