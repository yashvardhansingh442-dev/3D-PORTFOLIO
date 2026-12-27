import itertools, math, os, random, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "validation"))
from enclosure_audit import NEW, P, Vector, bs, normal

class Fixed:
    def __init__(self, vals): self.v = list(vals)
    def uniform(self, a, b): return self.v.pop(0)
    def random(self): return self.v.pop(0)

def worst(r, slope, streak, h, params):
    p = P(behaviour_mode="STAGNANT", streak=streak, height=h, segments=24)
    n = normal(slope, 0); pos = Vector((0, 0, 0))
    t, b = NEW.flow_basis(n, None, 0.0, angle=0.0)
    chain = NEW.stagnant_chain(r, 0.05, h, streak)
    u, sx, sy, sz, p1, p2, p3, a1, a2, a3 = params
    bm = bs.FakeBM()
    NEW.build_stagnant_droplet(bm, pos, t, b, n, r, p, Fixed([u, sx, sy, sz, p1, p2, p3, a1, a2, a3]))
    return max(min(math.hypot(v.co.dot(t) - c[0], v.co.dot(b)) / c[1] for c in chain) for v in bm.verts)

ph = [0, math.pi/2, math.pi, 3*math.pi/2]
grid = [(1.0, sx, sy, 1.0, p1, p2, p3, a1, a2, a3)
        for sx in (0.9, 1.12) for sy in (0.9, 1.12) for p1 in ph for p2 in ph for p3 in ph
        for a1, a2, a3 in ((0.09, 0.05, 0.035), (0.03, 0.02, 0.01))]
res = []
for streak in (1.0, 2.0, 3.0):
    for h in (0.5, 1.25):
        for slope in (0, 90):
            for r in (0.01, 0.05):
                w = max(worst(r, slope, streak, h, g) for g in grid)
                res.append((w, streak, h, slope, r))
res.sort(reverse=True)
print("STAGNANT corner worst lateral: %.4f  analytic 1.12*1.175 = %.4f" % (res[0][0], 1.12 * 1.175))
for x in res[:4]: print("  %.4f streak=%s h=%s slope=%s r=%s" % x)
print("  min over configs: %.4f" % res[-1][0])
