import itertools, math, random, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from enclosure_audit import *

class Adv:
    """uniform()/random() return a range end, the middle or a random value."""
    def __init__(self, seed):
        self.pick = random.Random(seed * 7919 + 1)   # separate stream for the choices
        self.free = random.Random(seed)
    def uniform(self, a, b):
        return (a, b, 0.5 * (a + b), a + (b - a) * self.free.random())[self.pick.randrange(4)]
    def random(self):
        return (0.0, 0.999999, 0.5, self.free.random())[self.pick.randrange(4)]

def measure_adv(mode, r, slope, az, seed, **kw):
    p = P(behaviour_mode=mode, **kw)
    n = normal(slope, az); pos = Vector((0.3, 0.2, 0.1))
    rng = Adv(seed)
    fp = NEW.make_footprint(pos, n, r, p, rng)
    t, b = fp.basis if fp.basis else NEW.flow_basis(n, rng, p.streak_jitter)
    bm = bs.FakeBM()
    NEW.build_droplet(bm, pos, t, b, n, r, p, rng, behaviour=fp.behaviour)
    sph = [(Vector(s[:3]), s[3]) for s in fp.spheres]
    worst = 0.0; where = None
    for q in sample_points(bm):
        d = q - pos; u, w, z = d.dot(t), d.dot(b), d.dot(n)
        bl = min(math.sqrt((u-(c-pos).dot(t))**2 + w*w)/rr for c, rr in sph)
        if bl > worst: worst, where = bl, (round(u/r,2), round(w/r,2), round(z/r,2))
    return worst, where

if __name__ == "__main__":
    mode = sys.argv[1]; N = int(sys.argv[2])
    best = []
    slopes = (0, 20, 45, 90) if mode == "FLOWING" else (0, 45)
    for h, e, sl, st, r in itertools.product((0.5, 1.0, 1.25), (0.0, 1.0), slopes, (1.0, 2.0, 3.0), (0.01, 0.05)):
        w_, wh, bs_ = 0, None, None
        for seed in range(N):
            x, where = measure_adv(mode, r, sl, 0, seed, height=h, embed=e, streak=st)
            if x > w_: w_, wh, bs_ = x, where, seed
        best.append((w_, h, e, sl, st, r, bs_, wh))
    best.sort(key=lambda x: -x[0])
    print(mode, "adversarial lateral worst per config, top 6:")
    for x in best[:6]: print("  %.3f  h=%s e=%s slope=%s streak=%s r=%s seed=%s at(u,w,z)/r=%s" % x)
    print("  overall worst %.3f; configs > 1.07: %d / %d; > 1.2: %d" % (best[0][0], sum(x[0] > 1.07 for x in best), len(best), sum(x[0] > 1.2 for x in best)))
