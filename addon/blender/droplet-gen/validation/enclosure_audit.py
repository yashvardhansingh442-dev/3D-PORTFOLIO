"""Read-only audit: how far do generated droplets escape their footprint?
ratio = min over footprint spheres of dist(point, centre)/radius.  <=1 => inside.
lateral: distance in the (t,b) surface plane only (what test_collision.py does)
full3d : true 3D Euclidean distance."""
import itertools, math, os, random, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "stubs"))
import blender_stubs as bs
from blender_stubs import Vector
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_audit")

class P:
    def __init__(self, **kw):
        self.count, self.seed = 120, 1
        self.min_radius, self.max_radius, self.size_bias = 0.01, 0.05, 2.0
        self.height, self.embed, self.spacing = 1.0, 0.5, 0.9
        self.streak, self.streak_jitter, self.segments = 1.0, 0.3, 12
        self.behaviour_mode, self.auto_slope_threshold = "STAGNANT", 35.0
        self.__dict__.update(kw)

def sample_points(co, topo):
    pts = [Vector(row) for row in co]
    for arr in (topo.tris, topo.quads):
        for face in arr:
            vs = [pts[int(k)] for k in face]
            for i in range(len(vs)):
                pts.append((vs[i] + vs[(i + 1) % len(vs)]) * 0.5)   # edge midpoints
            c = Vector((0, 0, 0))
            for v in vs:
                c = c + v
            pts.append(c * (1.0 / len(vs)))                           # face centroid
    return pts

def normal(slope_deg, az_deg):
    s, a = math.radians(slope_deg), math.radians(az_deg)
    return Vector((math.sin(s) * math.cos(a), math.sin(s) * math.sin(a), math.cos(s)))

def measure(mode, r, slope, az, seed, **kw):
    p = P(behaviour_mode=mode, **kw)
    n = normal(slope, az); pos = Vector((0.3, 0.2, 0.1))
    rng = random.Random(seed)
    fp = NEW.make_footprint(pos, n, r, p, rng)
    t, b = fp.basis if fp.basis else NEW.flow_basis(n, rng, p.streak_jitter)
    co, topo = NEW.build_droplet(None, pos, t, b, n, r, p, rng)
    sph = [(Vector(s[:3]), s[3]) for s in fp.spheres]
    lat = full = 0.0; arg_l = arg_f = None
    for q in sample_points(co, topo):
        d = q - pos
        u, w, z = d.dot(t), d.dot(b), d.dot(n)
        bl = min(math.sqrt((u - (c - pos).dot(t)) ** 2 + w * w) / rr for c, rr in sph)
        bf = min((q - c).length / rr for c, rr in sph)
        if bl > lat: lat, arg_l = bl, (u / r, w / r, z / r)
        if bf > full: full, arg_f = bf, (u / r, w / r, z / r)
    return lat, full, arg_l, arg_f, fp

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "STAGNANT"
    rows = []
    if mode == "FLOWING":
        grid = itertools.product((0.5, 1.0, 1.25), (0.0, 0.5, 1.0), (0, 20, 45, 90),
                                 (1.0, 2.0, 3.0), (0.01, 0.05), (0, 37, 90))
    else:
        grid = itertools.product((0.5, 1.0, 1.25), (0.0, 0.5, 1.0), (0, 45),
                                 (1.0, 2.0, 3.0), (0.01, 0.05), (0, 90))
    for h, e, sl, st, r, az in grid:
        for seed in range(6):
            lat, full, al, af, fp = measure(mode, r, sl, az, seed, height=h, embed=e, streak=st)
            rows.append((lat, full, h, e, sl, st, r, az, seed, al, af))
    rows.sort(key=lambda x: -x[0])
    print(mode, "cases:", len(rows))
    print("lateral  worst: %.3f  median %.3f" % (rows[0][0], rows[len(rows)//2][0]))
    print("   worst config (h,e,slope,streak,r,az,seed):", rows[0][2:9], "at (u,w,z)/r =", tuple(round(c,2) for c in rows[0][9]))
    rows.sort(key=lambda x: -x[1])
    print("full3d   worst: %.3f  median %.3f" % (rows[0][1], rows[len(rows)//2][1]))
    print("   worst config:", rows[0][2:9], "at (u,w,z)/r =", tuple(round(c,2) for c in rows[0][10]))
    for thr in (1.0, 1.07, 1.2, 1.5):
        print("  frac lateral>%.2f: %.1f%%   frac 3d>%.2f: %.1f%%" % (thr, 100*sum(x[0]>thr for x in rows)/len(rows), thr, 100*sum(x[1]>thr for x in rows)/len(rows)))
