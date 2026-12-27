"""Chunk 2 tests: shape-aware collision.

Pure-Python wherever possible.  bpy/bmesh/mathutils are stubs (blender_stubs.py,
double precision), so these check the maths, the grid, the placement flow and
the real geometry builders' extents, not Blender's float32 vectors or UI.
"""
import math
import os
import random
import unittest

import blender_stubs as bs
from blender_stubs import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_c2_new")
BASE = bs.load(os.path.join(ROOT, "archive", "droplet_generator.chunk1.py"), "dg_c2_base")


class P:
    def __init__(self, **kw):
        self.count, self.seed = 120, 1
        self.min_radius, self.max_radius, self.size_bias = 0.01, 0.05, 2.0
        self.height, self.embed, self.spacing = 1.0, 0.5, 0.9
        self.streak, self.streak_jitter, self.segments = 1.0, 0.3, 16
        self.plane_size = 2.0
        self.behaviour_mode, self.auto_slope_threshold = "STAGNANT", 35.0
        self.__dict__.update(kw)


class Mid:
    """rng that returns the centre of every range: the 'nominal' droplet."""
    def random(self): return 0.5
    def uniform(self, a, b): return 0.5 * (a + b)


class Boom:
    def __getattr__(self, name):
        raise AssertionError("rng touched: " + name)


class Counting:
    def __init__(self, seed=0):
        self.r, self.calls = random.Random(seed), 0
    def uniform(self, a, b):
        self.calls += 1
        return self.r.uniform(a, b)
    def random(self):
        self.calls += 1
        return self.r.random()


def capsule(pos, ang, half, w, step=None, elev=0.0):
    """Dense sphere chain along an in-plane axis at angle `ang` (radians)."""
    step = step or 0.25 * w
    m = max(1, math.ceil(half / step))
    t = (math.cos(ang), math.sin(ang), 0.0)
    sph = tuple((pos[0] + t[0] * o, pos[1] + t[1] * o, pos[2] + elev, w, abs(o))
                for o in [i * half / m for i in range(-m, m + 1)])
    return NEW.Footprint(pos[0], pos[1], pos[2], sph)


def seg_dist(p1, d1, h1, p2, d2, h2):
    """Distance between two 2D segments centre p, unit dir d, half-length h."""
    best = 1e9
    for i in range(-40, 41):
        a = h1 * i / 40
        ax, ay = p1[0] + d1[0] * a, p1[1] + d1[1] * a
        for j in range(-40, 41):
            b = h2 * j / 40
            bx, by = p2[0] + d2[0] * b, p2[1] + d2[1] * b
            best = min(best, math.hypot(ax - bx, ay - by))
    return best


# --------------------------------------------------------------------- 1, 11
class TestRoundDropletsMatchLegacy(unittest.TestCase):
    def test_1_two_spheres(self):
        a = NEW.sphere_footprint((0, 0, 0), 0.05)
        for d, expect in ((0.0899, True), (0.0901, False)):
            b = NEW.sphere_footprint((d, 0, 0), 0.05)
            self.assertEqual(NEW.footprints_collide(a, b, 0.9), expect)
        g = NEW.CollisionGrid(0.05, 0.9)
        g.add(Vector((0, 0, 0)), 0.05)
        self.assertTrue(g.collides(Vector((0.0899, 0, 0)), 0.05))
        self.assertFalse(g.collides(Vector((0.0901, 0, 0)), 0.05))
        self.assertTrue(g.collides(Vector((0.04, 0, 0)), 0.01))   # mixed radii
        self.assertFalse(g.collides(Vector((0.056, 0, 0)), 0.01))

    def test_11_grid_matches_legacy_grid(self):
        for spacing in (0.0, 0.5, 0.9, 1.0, 1.5, 2.3):
            rnd = random.Random(7)
            old = BASE.CollisionGrid(0.05, spacing)
            new = NEW.CollisionGrid(0.05, spacing)
            for attr in ("enabled", "cell", "reach", "max_dist"):
                self.assertEqual(getattr(old, attr, None),
                                 getattr(new, attr, None), attr)
            hits = 0
            for _ in range(1500):
                pos = Vector((rnd.uniform(0, 0.8), rnd.uniform(0, 0.8),
                              rnd.uniform(0, 0.2)))
                r = 0.01 + 0.04 * rnd.random()
                a, b = old.collides(pos, r), new.collides(pos, r)
                self.assertEqual(a, b)
                hits += a
                if not a:
                    old.add(pos, r); new.add(pos, r)
            if spacing > 0:
                self.assertGreater(hits, 100)

    def test_spacing_zero_never_collides(self):
        g = NEW.CollisionGrid(0.05, 0.0)
        g.add(Vector((0, 0, 0)), 0.05)
        self.assertFalse(g.collides(Vector((0, 0, 0)), 0.05))
        fp = NEW.make_footprint(Vector((0, 0, 0)), Vector((1, 0, 0)), 0.05,
                                P(behaviour_mode="FLOWING", spacing=0.0),
                                random.Random(1))
        g.add_footprint(fp)
        self.assertFalse(g.collides_footprint(fp))


# ------------------------------------------------------------------- 2, 3, 4
class TestElongatedPairs(unittest.TestCase):
    HALF, W = 0.12, 0.03   # capsule: tip to tip 2*(0.12+0.03)

    def test_2_parallel_side_by_side(self):
        a = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        for gap, expect in ((2 * self.W * 0.97, True), (2 * self.W * 1.03, False)):
            b = capsule((0, gap, 0), 0.0, self.HALF, self.W)
            self.assertEqual(NEW.footprints_collide(a, b, 1.0), expect, gap)

    def test_2_parallel_end_to_end(self):
        a = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        tip = 2 * (self.HALF + self.W)
        for d, expect in ((tip * 0.98, True), (tip * 1.02, False)):
            b = capsule((d, 0, 0), 0.0, self.HALF, self.W)
            self.assertEqual(NEW.footprints_collide(a, b, 1.0), expect, d)

    def test_3_perpendicular_T(self):
        a = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        # B stands on A's side with its tip towards A.
        lim = self.HALF + 2 * self.W
        for y, expect in ((lim * 0.95, True), (lim * 1.05, False)):
            b = capsule((0.0, y, 0), math.pi / 2, self.HALF, self.W)
            self.assertEqual(NEW.footprints_collide(a, b, 1.0), expect, y)
        # Same centre distance, parallel instead: no contact.
        b = capsule((0.0, lim * 1.05, 0), 0.0, self.HALF, self.W)
        self.assertFalse(NEW.footprints_collide(a, b, 1.0))

    def test_4_random_orientations_match_exact_capsule_distance(self):
        rnd = random.Random(3)
        checked = 0
        for _ in range(250):
            pa = (0.0, 0.0, 0.0)
            pb = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), 0.0)
            ta, tb = rnd.uniform(0, math.pi), rnd.uniform(0, math.pi)
            w1, w2 = rnd.uniform(0.01, 0.04), rnd.uniform(0.01, 0.04)
            h1, h2 = rnd.uniform(0.0, 0.15), rnd.uniform(0.0, 0.15)
            sp = rnd.choice((0.7, 0.9, 1.0))
            a, b = capsule(pa, ta, h1, w1), capsule(pb, tb, h2, w2)
            d = seg_dist(pa, (math.cos(ta), math.sin(ta)), h1,
                         pb, (math.cos(tb), math.sin(tb)), h2)
            lim = (w1 + w2) * sp
            if abs(d - lim) < 0.03 * lim:
                continue      # too close to the boundary for a 40-step check
            self.assertEqual(NEW.footprints_collide(a, b, sp), d < lim)
            checked += 1
        self.assertGreater(checked, 150)

    def test_perpendicular_and_parallel_differ(self):
        # Same distance between centres; the answer depends on orientation.
        a = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        dist = 0.10
        end_on = capsule((dist, 0, 0), 0.0, self.HALF, self.W)         # overlapping tips
        side = capsule((0, dist, 0), 0.0, self.HALF, self.W)           # 0.10 apart
        self.assertTrue(NEW.footprints_collide(a, end_on, 1.0))
        self.assertFalse(NEW.footprints_collide(a, side, 1.0))

    def test_6_stagnant_vs_flowing(self):
        flow = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        ball = NEW.sphere_footprint((self.HALF + self.W, 0.0, 0.0), 0.02)
        self.assertTrue(NEW.footprints_collide(flow, ball, 1.0))   # at its tip
        ball2 = NEW.sphere_footprint((self.HALF + self.W + 0.1, 0.0, 0.0), 0.02)
        self.assertFalse(NEW.footprints_collide(flow, ball2, 1.0))
        # A sphere sized only by the flowing droplet's *width* would miss it.
        narrow = NEW.sphere_footprint((0, 0, 0), self.W)
        self.assertFalse(NEW.footprints_collide(narrow, ball, 1.0))
        g = NEW.CollisionGrid(0.05, 1.0, 0.2)
        g.add_footprint(flow)
        self.assertTrue(g.collides(Vector((self.HALF + self.W, 0, 0)), 0.02))
        self.assertFalse(g.collides(Vector((self.HALF + self.W + 0.1, 0, 0)),
                                    0.02))

    def test_8_no_false_rejection(self):
        a = capsule((0, 0, 0), 0.0, self.HALF, self.W)
        # Bounding spheres overlap, shapes do not (diagonal pair).
        b = capsule((0.2, 0.12, 0), math.pi / 2, self.HALF, self.W)
        bound = self.HALF + self.W
        self.assertLess(math.hypot(0.2, 0.12), 2 * bound)   # sphere test: reject
        self.assertFalse(NEW.footprints_collide(a, b, 1.0))  # shapes: accept
        g = NEW.CollisionGrid(0.05, 1.0, 0.2)
        g.add_footprint(a)
        self.assertFalse(g.collides_footprint(b))
        # Parallel lanes just apart.
        c = capsule((0.0, 2 * self.W * 1.05, 0), 0.0, self.HALF, self.W)
        self.assertFalse(g.collides_footprint(c))


# ----------------------------------------------------------------------- 5, 9
def random_fp(rnd, box):
    pos = (rnd.uniform(0, box), rnd.uniform(0, box), rnd.uniform(0, box / 4))
    r = rnd.uniform(0.01, 0.05)
    if rnd.random() < 0.4:
        return NEW.sphere_footprint(pos, r)
    ang = rnd.uniform(0, math.pi)
    half = rnd.uniform(0.03, 0.2)
    tz = rnd.uniform(-0.5, 0.5)
    n = math.sqrt(1 - tz * tz)
    t = (math.cos(ang) * n, math.sin(ang) * n, tz)       # axis tilted in 3D
    m = max(1, math.ceil(half / (0.8 * r)))
    sph = tuple((pos[0] + t[0] * o, pos[1] + t[1] * o, pos[2] + t[2] * o, r,
                 abs(o)) for o in [i * half / m for i in range(-m, m + 1)])
    return NEW.Footprint(pos[0], pos[1], pos[2], sph)


class CountingDict(dict):
    scanned = 0
    def get(self, k, default=None):
        v = dict.get(self, k, default)
        if v:
            CountingDict.scanned += len(v)
        return v


class TestSpatialHash(unittest.TestCase):
    def test_5_long_droplet_spans_many_cells(self):
        # cell = 2 * 0.01 = 0.02, footprint half-length 0.3: ~15 cells wide.
        g = NEW.CollisionGrid(0.01, 1.0)
        long_fp = capsule((0, 0, 0), 0.0, 0.3, 0.01, step=0.01)
        g.add_footprint(long_fp)
        self.assertGreater(0.3 / g.cell, 10)
        for x in (-0.3, -0.15, 0.0, 0.15, 0.3):
            self.assertTrue(g.collides(Vector((x, 0.015, 0)), 0.01), x)
        self.assertFalse(g.collides(Vector((0.0, 0.03, 0)), 0.01))
        self.assertFalse(g.collides(Vector((0.35, 0.0, 0)), 0.01))
        # And the other way round: long candidate, short stored droplets.
        h = NEW.CollisionGrid(0.01, 1.0)
        h.add(Vector((0.29, 0.0, 0.0)), 0.01)
        self.assertTrue(h.collides_footprint(long_fp))

    def test_9_neighbour_coverage_vs_brute_force(self):
        for spacing in (0.5, 0.9, 1.0, 1.5):
            for bound in (None, 0.0, 0.05, 0.5):       # None/0/small = too small
                rnd = random.Random(11)
                grid = NEW.CollisionGrid(0.05, spacing, bound)
                stored, hit, miss = [], 0, 0
                for _ in range(350):
                    fp = random_fp(rnd, 1.0)
                    want = any(NEW.footprints_collide(fp, o, spacing)
                               for o in stored)
                    self.assertEqual(grid.collides_footprint(fp), want)
                    if want:
                        hit += 1
                    else:
                        miss += 1
                        grid.add_footprint(fp)
                        stored.append(fp)
                self.assertGreater(hit, 20)
                self.assertGreater(miss, 20)

    def test_9_hashing_is_not_all_pairs(self):
        rnd = random.Random(5)
        grid = NEW.CollisionGrid(0.05, 0.9, 0.2)
        grid.cells = CountingDict()
        n = 3000
        fps = []
        for _ in range(n):
            pos = (rnd.uniform(0, 30), rnd.uniform(0, 30), 0.0)
            fp = capsule(pos, rnd.uniform(0, 3), 0.08, 0.03, step=0.03) \
                if rnd.random() < 0.5 else NEW.sphere_footprint(pos, 0.04)
            fps.append(fp)
            grid.add_footprint(fp)
        CountingDict.scanned = 0
        for fp in fps[:300]:
            grid.collides_footprint(fp)
        avg = CountingDict.scanned / 300
        self.assertLess(avg, 0.02 * n, "scanned %.0f of %d" % (avg, n))

    def test_cell_key_and_reach_deterministic(self):
        a = NEW.CollisionGrid(0.05, 0.9, 0.3)
        b = NEW.CollisionGrid(0.05, 0.9, 0.3)
        self.assertEqual((a.cell, a.reach, a.max_dist),
                         (b.cell, b.reach, b.max_dist))


# ------------------------------------------------------------ footprint shapes
class TestFootprintShapes(unittest.TestCase):
    def test_stagnant_default_is_exactly_the_old_sphere(self):
        for r in (0.01, 0.0317, 0.05):
            self.assertEqual(NEW.stagnant_chain(r, 0.05, 1.0, 1.0),
                             ((0.0, r),))

    def test_stagnant_streak_uses_builder_stretch_and_height_limit(self):
        for h in (0.5, 0.8, 1.0, 1.25):
            for streak in (1.5, 2.0, 3.0):
                r = 0.05
                a, w, _ = NEW.droplet_axes(r, 0.05, h, streak, 1.0)
                ax = NEW.STAG_AXIS_MAX * a * (NEW.STAG_RADIAL_MAX + NEW.STAG_SAG_MAX)
                chain = NEW.stagnant_chain(r, 0.05, h, streak)
                far = max(abs(o) + rad for o, rad in chain)
                self.assertGreaterEqual(far, ax - 1e-12)
                self.assertLess(far, ax * 1.15)
                self.assertLessEqual(a, NEW.MAX_ASPECT * min(1.0, h) * r + 1e-12)
                self.assertLessEqual(len(chain), NEW.MAX_COLLISION_SAMPLES)
        flat = NEW.stagnant_chain(0.05, 0.05, 0.5, 3.0)       # height 0.5
        tall = NEW.stagnant_chain(0.05, 0.05, 1.0, 3.0)
        self.assertLess(max(abs(o) + r for o, r in flat),
                        max(abs(o) + r for o, r in tall))

    def test_stagnant_stretch_grows_with_radius(self):
        small = NEW.stagnant_chain(0.01, 0.05, 1.0, 3.0)
        big = NEW.stagnant_chain(0.05, 0.05, 1.0, 3.0)
        self.assertLess(max(abs(o) + r for o, r in small) / 0.01,
                        max(abs(o) + r for o, r in big) / 0.05)

    def test_flowing_chain_matches_builder_span(self):
        for slope in (0.0, 0.5, 1.0):
            for streak in (1.0, 3.0):
                r = 0.04
                chain = NEW.flowing_chain(r, slope, 0.05, streak)
                elong = (max(1.35, streak) * (0.65 + 0.35 * r / 0.05)
                         * (0.25 + 0.75 * slope))
                L = r * (2 + 1.4 * elong * NEW.FLOW_LENGTH_MAX)
                tail = min(o - rad for o, rad in chain)
                head = max(o + rad for o, rad in chain)
                self.assertLessEqual(tail, -0.68 * L)          # encloses tail
                self.assertGreaterEqual(head, 0.32 * L)        # encloses head
                self.assertLess(-0.68 * L - tail, 0.5 * r)     # not far beyond
                self.assertLess(head - 0.32 * L, 1.2 * r)
                self.assertLessEqual(len(chain), NEW.MAX_COLLISION_SAMPLES)
                offs = [o for o, _ in chain]
                self.assertEqual(offs, sorted(offs))

    def test_flowing_is_longer_on_steeper_surfaces(self):
        ext = lambda s: (lambda c: max(o + r for o, r in c)
                         - min(o - r for o, r in c))(
            NEW.flowing_chain(0.05, s, 0.05, 1.0))
        self.assertLess(ext(0.0), ext(0.5))
        self.assertLess(ext(0.5), ext(1.0))

    def test_orientation_follows_downhill_direction(self):
        p = P(behaviour_mode="FLOWING", streak_jitter=0.0)
        wall = Vector((1, 0, 0))
        fp = NEW.make_footprint(Vector((0.5, 0.5, 0.5)), wall, 0.04, p,
                                random.Random(1))
        xs = [(s[0] - 0.5, s[1] - 0.5, s[2] - 0.5) for s in fp.spheres]
        for x, y, z in xs:                       # axis is vertical on a wall
            self.assertAlmostEqual(x, 0.0)
            self.assertAlmostEqual(y, 0.0)
        zs = [z for _, _, z in xs]
        self.assertTrue(all(a > b for a, b in zip(zs, zs[1:])))   # t = down
        self.assertEqual(fp.behaviour, "FLOWING")
        self.assertIsNotNone(fp.basis)
        self.assertAlmostEqual(fp.basis[0].z, -1.0)

    def test_7_auto_uses_resolved_behaviour(self):
        p = P(behaviour_mode="AUTO", auto_slope_threshold=35.0, streak=1.0)
        flat = NEW.make_footprint(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.04,
                                  p, Boom())             # no rng needed
        self.assertEqual(flat.behaviour, "STAGNANT")
        self.assertEqual(len(flat.spheres), 1)
        self.assertIsNone(flat.basis)
        self.assertEqual(flat.spheres[0][3], 0.04)
        wall = NEW.make_footprint(Vector((0, 0, 0)), Vector((1, 0, 0)), 0.04, p,
                                  random.Random(1))
        self.assertEqual(wall.behaviour, "FLOWING")
        self.assertGreater(len(wall.spheres), 1)
        a = math.radians(40)
        steep = NEW.make_footprint(Vector((0, 0, 0)),
                                   Vector((math.sin(a), 0, math.cos(a))), 0.04,
                                   p, random.Random(1))
        self.assertEqual(steep.behaviour, "FLOWING")
        b = math.radians(30)
        gentle = NEW.make_footprint(Vector((0, 0, 0)),
                                    Vector((math.sin(b), 0, math.cos(b))), 0.04,
                                    p, Boom())
        self.assertEqual(gentle.behaviour, "STAGNANT")
        # configured AUTO is never what the footprint reports
        self.assertNotEqual(steep.behaviour, "AUTO")

    def test_stagnant_and_flowing_modes_ignore_slope(self):
        wall = Vector((1, 0, 0))
        s = NEW.make_footprint(Vector((0, 0, 0)), wall, 0.04,
                               P(behaviour_mode="STAGNANT"), Boom())
        self.assertEqual((s.behaviour, len(s.spheres)), ("STAGNANT", 1))
        f = NEW.make_footprint(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.04,
                               P(behaviour_mode="FLOWING"), random.Random(1))
        self.assertEqual(f.behaviour, "FLOWING")
        self.assertGreater(len(f.spheres), 1)    # flat floor still elongated

    def test_rng_use(self):
        n = Vector((1, 0, 0))
        c = Counting()
        NEW.make_footprint(Vector((0, 0, 0)), n, 0.04,
                           P(behaviour_mode="FLOWING"), c)
        self.assertEqual(c.calls, 1)             # exactly the jitter angle
        c = Counting()
        NEW.make_footprint(Vector((0, 0, 0)), n, 0.04,
                           P(behaviour_mode="FLOWING", streak_jitter=0.0), c)
        self.assertEqual(c.calls, 0)
        NEW.make_footprint(Vector((0, 0, 0)), n, 0.04, P(), Boom())  # round

    def test_flow_basis_unchanged_when_angle_not_given(self):
        n = Vector((0.0, 0.6, 0.8))
        for seed in range(5):
            a = BASE.flow_basis(n, random.Random(seed), 0.3)
            b = NEW.flow_basis(n, random.Random(seed), 0.3)
            for u, v in zip(a, b):
                self.assertEqual(list(u), list(v))
        r = random.Random(4); NEW.flow_basis(n, r, 0.0)
        self.assertEqual(r.random(), random.Random(4).random())  # no draw

    def test_footprint_bound_covers_every_footprint(self):
        rnd = random.Random(2)
        for mode in ("STAGNANT", "FLOWING", "AUTO"):
            for streak in (1.0, 2.0, 3.0):
                for h in (0.5, 1.0, 1.25):
                    p = P(behaviour_mode=mode, streak=streak, height=h)
                    bound = NEW.footprint_bound(p)
                    for _ in range(60):
                        a = rnd.uniform(0, math.pi / 2)
                        n = Vector((math.sin(a), 0, math.cos(a)))
                        r = rnd.uniform(p.min_radius, p.max_radius)
                        fp = NEW.make_footprint(Vector((0, 0, 0)), n, r, p,
                                                random.Random(1))
                        self.assertLessEqual(fp.extent(p.spacing),
                                             bound * (1 + 1e-9))


# ------------------------------------------- real geometry vs the footprints
def geometry_ratio(rng, mode, r, slope_deg, streak, height=1.0, seed=0):
    """Worst (distance / radius) of any generated vertex to the footprint."""
    p = P(streak=streak, behaviour_mode=mode, height=height)
    a = math.radians(slope_deg)
    n = Vector((math.sin(a) * 0.6, math.sin(a) * 0.8, math.cos(a)))
    pos = Vector((0.3, 0.2, 0.1))
    fp = NEW.make_footprint(pos, n, r, p, random.Random(seed))
    t, b = fp.basis if fp.basis else NEW.flow_basis(n, random.Random(seed), 0.3)
    bm = bs.FakeBM()
    NEW.build_droplet(bm, pos, t, b, n, r, p, rng, behaviour=fp.behaviour)
    worst = 0.0
    for v in bm.verts:
        d = v.co - pos
        u, w = d.dot(t), d.dot(b)     # position in the surface plane
        best = min(math.sqrt((u - (Vector(s[:3]) - pos).dot(t)) ** 2 + w * w)
                   / s[3] for s in fp.spheres)
        worst = max(worst, best)
    return worst


class TestFootprintEnclosesGeometry(unittest.TestCase):
    def test_flowing_nominal_geometry_is_inside(self):
        for slope in (0, 20, 45, 90):
            for streak in (1.0, 2.0, 3.0):
                for r in (0.012, 0.03, 0.05):
                    ratio = geometry_ratio(Mid(), "FLOWING", r, slope, streak)
                    self.assertLessEqual(ratio, 1.0001, (slope, streak, r))

    def test_flowing_random_geometry_stays_close(self):
        worst = 0.0
        for seed in range(40):
            rnd = random.Random(seed)
            worst = max(worst, geometry_ratio(
                random.Random(seed + 100), "FLOWING", rnd.uniform(0.01, 0.05),
                rnd.uniform(0, 90), rnd.choice((1.0, 2.0, 3.0)), seed=seed))
        self.assertLess(worst, 1.2)     # width/ripple/meander jitter only

    def test_stretched_stagnant_geometry_is_near_footprint(self):
        for streak in (2.0, 3.0):
            for h in (0.5, 1.0):
                ratio = geometry_ratio(Mid(), "STAGNANT", 0.05, 0, streak, h)
                self.assertLess(ratio, 1.25, (streak, h))


# ----------------------------------------------------------------- placement
def plane_sampler(mod, p, rng):
    ctx = type("C", (), {"active_object": None})()
    return lambda n: mod.surface_candidates(ctx, p, rng, n)


def wall_sampler(rng, size):
    def sample(n):
        return [(Vector((0.0, rng.uniform(0, size), rng.uniform(0, size))),
                 Vector((1.0, 0.0, 0.0))) for _ in range(n)]
    return sample


def run_new(p, make_sampler):
    rng = random.Random(p.seed)
    stats = NEW.PlacementStats(p.count)
    bm = bs.FakeBM()
    NEW.generate_droplets(bm, make_sampler(NEW, p, rng), rng, p, stats)
    return [tuple(v.co) for v in bm.verts], stats


def run_base(p, make_sampler):
    rng = random.Random(p.seed)
    grid = BASE.CollisionGrid(p.max_radius, p.spacing)
    stats = BASE.PlacementStats(p.count)
    bm = bs.FakeBM()
    smp = make_sampler(BASE, p, rng)
    for pos, n, r in BASE.place_droplets(smp, rng, p, grid, stats):
        t, b = BASE.flow_basis(n, rng, p.streak_jitter)
        BASE.build_droplet(bm, pos, t, b, n, r, p, rng)
    return [tuple(v.co) for v in bm.verts], stats


def plane(mod, p, rng): return plane_sampler(mod, p, rng)
def wall(mod, p, rng): return wall_sampler(rng, 1.0)


class TestPlacement(unittest.TestCase):
    def test_default_pipeline_is_bit_identical_to_chunk1(self):
        for mode in ("STAGNANT", "AUTO"):         # AUTO on a plane = round
            for seed in (1, 2, 3):
                for spacing in (0.0, 0.5, 0.9, 1.0, 1.5):
                    p = P(seed=seed, spacing=spacing, behaviour_mode=mode,
                          count=150)
                    nv, ns = run_new(p, plane)
                    ov, os_ = run_base(p, plane)
                    self.assertEqual(nv, ov, (mode, seed, spacing))
                    self.assertEqual((ns.placed, ns.attempts, ns.stop),
                                     (os_.placed, os_.attempts, os_.stop))
                    self.assertGreater(ns.placed, 20)

    def test_default_pipeline_with_crowded_surface_is_identical(self):
        p = P(count=5000, plane_size=0.6, spacing=1.0)
        nv, ns = run_new(p, plane)
        ov, os_ = run_base(p, plane)
        self.assertEqual(nv, ov)
        self.assertIn(ns.stop, (NEW.STOP_STALLED, NEW.STOP_ATTEMPTS))
        self.assertEqual(ns.stop, os_.stop)

    def test_10_deterministic(self):
        for mode in ("STAGNANT", "FLOWING", "AUTO"):
            p = P(seed=9, behaviour_mode=mode, streak=2.0, count=120)
            a, sa = run_new(p, wall)
            b, sb = run_new(p, wall)
            self.assertEqual(a, b, mode)
            self.assertEqual((sa.placed, sa.attempts), (sb.placed, sb.attempts))
            c, _ = run_new(P(seed=10, behaviour_mode=mode, streak=2.0,
                             count=120), wall)
            self.assertNotEqual(a, c)

    def test_no_accepted_pair_collides_flowing(self):
        for mode, streak in (("FLOWING", 1.0), ("FLOWING", 3.0),
                             ("AUTO", 2.0), ("STAGNANT", 3.0)):
            for spacing in (0.7, 1.0):
                p = P(seed=4, behaviour_mode=mode, streak=streak,
                      spacing=spacing, count=200)
                rng = random.Random(p.seed)
                grid = NEW.CollisionGrid(p.max_radius, p.spacing,
                                         NEW.footprint_bound(p))
                fps = []
                stats = NEW.PlacementStats(p.count)
                shape = lambda pos, n, r, g: NEW.make_footprint(pos, n, r, p, g)
                for _, _, _, fp in NEW.place_droplets(
                        wall_sampler(rng, 1.0), rng, p, grid, stats, shape):
                    fps.append(fp)
                self.assertGreater(len(fps), 30)
                for i in range(len(fps)):
                    for j in range(i):
                        self.assertFalse(NEW.footprints_collide(
                            fps[i], fps[j], spacing), (mode, streak, i, j))

    def test_old_spherical_placement_overlaps_flowing_shapes(self):
        # Before: sphere placement, flowing droplets built on top of it.
        p = P(seed=4, behaviour_mode="FLOWING", streak=2.0, spacing=1.0,
              count=200)
        rng = random.Random(p.seed)
        grid = BASE.CollisionGrid(p.max_radius, p.spacing)
        stats = BASE.PlacementStats(p.count)
        pos_n_r = list(BASE.place_droplets(wall_sampler(rng, 1.0), rng, p,
                                           grid, stats))
        g = random.Random(0)
        fps = [NEW.make_footprint(pos, n, r, p, g) for pos, n, r in pos_n_r]
        bad = sum(NEW.footprints_collide(fps[i], fps[j], 1.0)
                  for i in range(len(fps)) for j in range(i))
        self.assertGreater(bad, 5)               # the bug Chunk 2 fixes

    def test_not_overly_strict_places_most_when_room(self):
        p = P(seed=3, behaviour_mode="FLOWING", streak=2.0, count=40)
        _, stats = run_new(p, lambda m, q, r: wall_sampler(r, 4.0))
        self.assertTrue(stats.reached)

    def test_shortfall_still_reported(self):
        p = P(seed=3, behaviour_mode="FLOWING", count=5000)
        _, stats = run_new(p, lambda m, q, r: wall_sampler(r, 0.4))
        self.assertFalse(stats.reached)
        self.assertIn(stats.stop, (NEW.STOP_STALLED, NEW.STOP_ATTEMPTS))

    def test_geometry_builders_untouched(self):
        import inspect
        for name in ("build_stagnant_droplet", "build_flowing_droplet",
                     "_create_local_uvsphere", "droplet_axes",
                     "surface_candidates", "build_droplet", "slope_angle_degrees",
                     "classify_behaviour", "resolve_behaviour", "build_material",
                     "attempt_budget", "next_batch_size"):
            self.assertEqual(inspect.getsource(getattr(BASE, name)),
                             inspect.getsource(getattr(NEW, name)), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
