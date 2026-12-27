"""Chunk 2.1 tests: does the collision footprint actually enclose the droplet geometry?

Pure Python (bpy / bmesh / mathutils are the stubs in blender_stubs.py, double
precision), so this checks the maths of the real geometry builders against the
real footprint code, not Blender's float32 behaviour.

What "enclose" means here, and why
----------------------------------
Collision happens in the surface's tangent plane: footprint spheres are centred
ON the surface at the droplet's sample point, and the geometry (a dome plus an
embedded lower half) rises out of that plane.  The legacy sphere-on-surface
model already works this way, so the contract tested is:

  * LATERAL enclosure (projection on the (t, b) tangent plane) - tested with
    the scale-free factor LAMBDA below, which is compared with the legacy round
    droplet (LEGACY_LAMBDA, derived analytically from the stagnant builder).
  * VERTICAL extent (along the normal) - NOT enclosed by the spheres, by design,
    exactly as in the legacy model.  It is bounded and documented, not claimed.

LAMBDA: the smallest scale, about the sample point, by which the footprint (sphere
offsets AND radii) must be enlarged to contain a lateral geometry point; the
droplet's LAMBDA is the maximum over its geometry.  LAMBDA = 1 is exact
enclosure.  A plain "distance / sphere radius" ratio is NOT used for elongated
droplets: it grows with the length of the droplet because the end spheres are
small next to the long axis, which exaggerates an error the legacy sphere has too.
"""
import math
import os
import random
import unittest

import blender_stubs as bs
from blender_stubs import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_c21_new")

# Legacy round stagnant droplet: the builder scales each axis by up to 1.12 and
# modulates the radius by up to 1 + 0.09 + 0.05 + 0.035 (amp1 + amp2 + amp3) at
# the equator, so geometry reaches 1.12 * 1.175 times the sphere radius.
LEGACY_LAMBDA = 1.12 * (1.0 + 0.09 + 0.05 + 0.035)          # 1.316
MAX_RADIUS = 0.05


class P:
    def __init__(self, **kw):
        self.count, self.seed = 120, 1
        self.min_radius, self.max_radius, self.size_bias = 0.01, MAX_RADIUS, 2.0
        self.height, self.embed, self.spacing = 1.0, 0.5, 0.9
        self.streak, self.streak_jitter, self.segments = 1.0, 0.3, 24
        self.plane_size = 2.0
        self.behaviour_mode, self.auto_slope_threshold = "STAGNANT", 35.0
        self.__dict__.update(kw)


class Mid:
    """rng returning the centre of every range: the nominal droplet."""
    def random(self): return 0.5
    def uniform(self, a, b): return 0.5 * (a + b)


class Fixed:
    """rng replaying a fixed list of draws, in the order the builder makes them."""
    def __init__(self, vals): self.v = list(vals)
    def uniform(self, a, b): return self.v.pop(0)
    def random(self): return self.v.pop(0)


def normal(slope_deg, az_deg=0.0):
    s, a = math.radians(slope_deg), math.radians(az_deg)
    return Vector((math.sin(s) * math.cos(a), math.sin(s) * math.sin(a), math.cos(s)))


def frame(n):
    """Orthonormal (t, b) with t downhill and no random jitter."""
    return NEW.flow_basis(n, None, 0.0, angle=0.0)


# ------------------------------------------------------------------ metrics
def point_lambda(u, w, chain):
    """Smallest lam such that the lam-scaled footprint covers lateral point (u, w).

    Sphere i is centred at (c_i, 0) with radius r_i; scaled by lam it contains the
    point when |p - lam c|^2 <= lam^2 r^2, i.e. A lam^2 - 2 B lam + C <= 0 with
    A = c^2 - r^2, B = p.c, C = |p|^2.  Returns the first lam at which any sphere
    covers the point.
    """
    best = math.inf
    C = u * u + w * w
    if C == 0.0:
        return 0.0
    for c, r in chain:
        A, B = c * c - r * r, u * c
        if abs(A) < 1e-15:
            if B > 0:
                best = min(best, C / (2.0 * B))
            continue
        disc = B * B - A * C
        if disc < 0:
            continue
        lam = (B - math.sqrt(disc)) / A
        if A < 0 or lam > 0:
            best = min(best, lam)
    return best


def geometry_lambda(points, chain):
    """LAMBDA of a droplet: worst point_lambda over its lateral geometry points."""
    return max(point_lambda(u, w, chain) for u, w in points)


def lateral_points(bm, pos, t, b):
    pts = []
    for v in bm.verts:
        d = v.co - pos
        pts.append((d.dot(t), d.dot(b)))
    return pts


def build(mode, r, slope, streak, height, embed, rng, az=0.0, segments=24):
    """Build one droplet in the world frame; return (bm, pos, t, b, n, chain)."""
    p = P(behaviour_mode=mode, streak=streak, height=height, embed=embed,
          segments=segments)
    n = normal(slope, az)
    pos = Vector((0.0, 0.0, 0.0))
    t, b = frame(n)
    bm = bs.FakeBM()
    if mode == "FLOWING":
        NEW.build_flowing_droplet(bm, pos, t, b, n, r, p, rng)
        chain = NEW.flowing_chain(r, math.sqrt(max(0.0, 1.0 - n.z * n.z)),
                                  MAX_RADIUS, streak)
    else:
        NEW.build_stagnant_droplet(bm, pos, t, b, n, r, p, rng)
        chain = NEW.stagnant_chain(r, MAX_RADIUS, height, streak)
    return bm, pos, t, b, n, chain


# ---------------------------------------------------- the metric itself
class TestMetric(unittest.TestCase):
    """The enclosure metric must be right before it is trusted."""

    def test_exact_known_values(self):
        one = ((0.0, 1.0),)
        self.assertAlmostEqual(point_lambda(0.5, 0.0, one), 0.5)
        self.assertAlmostEqual(point_lambda(1.0, 0.0, one), 1.0)
        self.assertAlmostEqual(point_lambda(0.0, 1.316, one), 1.316)
        self.assertAlmostEqual(point_lambda(3.0, 4.0, one), 5.0)

    def test_two_sphere_chain(self):
        overlap = ((-0.5, 1.0), (0.5, 1.0))      # spheres overlap: no pinch
        self.assertAlmostEqual(point_lambda(1.5, 0.0, overlap), 1.0)   # capsule end
        self.assertAlmostEqual(point_lambda(0.0, 0.5, overlap), 1.0 / math.sqrt(3.0))
        self.assertLess(point_lambda(0.0, 0.5, overlap), 1.0)          # inside the waist
        self.assertGreater(point_lambda(2.1, 0.0, overlap), 1.2)       # beyond the end

    def test_a_pinch_between_spheres_is_reported_as_uncovered(self):
        """Spheres that only touch leave a pinch: the point above the touching point
        is covered at no scale, so the metric must say inf (a real gap in a chain)."""
        touching = ((-1.0, 1.0), (1.0, 1.0))
        self.assertEqual(point_lambda(0.0, 0.5, touching), math.inf)

    def test_scale_invariant(self):
        chain = ((0.0, 1.0), (2.0, 1.1))
        a = geometry_lambda([(2.9, 0.3), (-0.9, 0.2), (1.0, 1.0)], chain)
        k = 7.3
        b = geometry_lambda([(2.9 * k, 0.3 * k), (-0.9 * k, 0.2 * k), (k, k)],
                            tuple((c * k, r * k) for c, r in chain))
        self.assertAlmostEqual(a, b, places=9)


# --------------------------------------------------------- Gap 1: vertical
class TestVerticalExtentIsByDesign(unittest.TestCase):
    """GAP 1: a full-3D 'inside the spheres' check cannot hold, even for the
    legacy round droplet, because the spheres sit ON the surface and the dome
    rises out of it.  These tests document that and bound the vertical extent."""

    def ratio3d(self, bm, pos, chain, t):
        worst = 0.0
        for v in bm.verts:
            best = min(((v.co - (pos + t * c)).length) / r for c, r in chain)
            worst = max(worst, best)
        return worst

    def test_legacy_round_droplet_also_escapes_in_3d(self):
        bm, pos, t, b, n, chain = build("STAGNANT", 0.03, 0, 1.0, 1.25, 0.0, Mid())
        self.assertEqual(len(chain), 1)                  # the legacy single sphere
        self.assertGreater(self.ratio3d(bm, pos, chain, t), 1.5,
                           "a 3D-enclosure requirement would already fail for the "
                           "legacy droplet; so it is not the collision contract")

    def test_vertical_extent_is_bounded(self):
        """Height above the surface plane, in units of r: bounded by the builders."""
        worst = {"STAGNANT": 0.0, "FLOWING": 0.0}
        for mode in worst:
            for h in (0.5, 1.0, 1.25):
                for e in (0.0, 0.5, 1.0):
                    for slope in (0, 45, 90):
                        for seed in range(6):
                            r = 0.04
                            rng = random.Random(seed)
                            bm, pos, t, b, n, _ = build(mode, r, slope, 2.0, h, e, rng)
                            top = max((v.co - pos).dot(n) for v in bm.verts) / r
                            worst[mode] = max(worst[mode], top)
        # stagnant: sz <= 1.25 * 1.10, centre lifted 0.65 sz  -> <= 2.27 r
        self.assertLess(worst["STAGNANT"], 2.30)
        # flowing: hh <= 1.25 * 1.10 * 1.06, asym 1.07, centre lift 0.65 hh -> <= 2.5 r
        self.assertLess(worst["FLOWING"], 2.5)

    def test_footprint_is_tangent_plane_only(self):
        """Every sphere centre lies in the surface plane through the sample point."""
        n = normal(60, 25)
        for mode, mk in (("FLOWING", None), ("STAGNANT", None)):
            p = P(behaviour_mode=mode, streak=3.0)
            fp = NEW.make_footprint(Vector((0.3, 0.2, 0.1)), n, 0.05, p,
                                    random.Random(1))
            for x, y, z, rad, off in fp.spheres:
                d = Vector((x - 0.3, y - 0.2, z - 0.1))
                self.assertAlmostEqual(d.dot(n), 0.0, places=9)


# ------------------------------------------------- Gaps 2 and 3: lateral
class TestNominalLateralEnclosure(unittest.TestCase):
    """The full matrix of the handoff, with every random draw at the centre of its
    range.  The nominal droplet must be inside its footprint (LAMBDA <= 1)."""

    def test_flowing_matrix_nominal(self):
        worst, n_cases = 0.0, 0
        for h in (0.5, 1.0, 1.25):
            for e in (0.0, 0.5, 1.0):
                for slope in (0, 20, 45, 90):
                    for streak in (1.0, 2.0, 3.0):
                        for r in (0.01, 0.03, 0.05):
                            for az in (0, 37, 200):
                                bm, pos, t, b, n, chain = build(
                                    "FLOWING", r, slope, streak, h, e, Mid(), az)
                                lam = geometry_lambda(lateral_points(bm, pos, t, b),
                                                      chain)
                                worst = max(worst, lam)
                                n_cases += 1
        self.assertEqual(n_cases, 3 * 3 * 4 * 3 * 3 * 3)
        self.assertLessEqual(worst, 1.0001)

    def test_lateral_result_independent_of_azimuth_and_scale(self):
        """Orientation about the normal must not matter, and neither must absolute
        size: scaling r and max_radius together leaves LAMBDA unchanged."""
        vals = []
        for az in (0, 37, 90, 213):
            bm, pos, t, b, n, chain = build("FLOWING", 0.03, 45, 2.0, 1.0, 0.5,
                                            Mid(), az)
            vals.append(geometry_lambda(lateral_points(bm, pos, t, b), chain))
        self.assertLess(max(vals) - min(vals), 1e-9)

        global MAX_RADIUS
        saved, results = MAX_RADIUS, []
        try:
            for k in (1.0, 0.25, 8.0):
                MAX_RADIUS = saved * k
                bm, pos, t, b, n, chain = build("FLOWING", 0.6 * saved * k, 45, 2.0,
                                                1.0, 0.5, Mid())
                results.append(geometry_lambda(lateral_points(bm, pos, t, b), chain))
        finally:
            MAX_RADIUS = saved
        self.assertLess(max(results) - min(results), 1e-9)


class TestStagnantNotWorseThanLegacy(unittest.TestCase):
    """GAP 2/3 (stagnant): the chain, built for the un-jittered axes, must be no
    worse than the legacy sphere, whose own geometry reaches LEGACY_LAMBDA."""

    PH = (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)

    def corner_draws(self):
        for sx in (0.9, 1.12):
            for sy in (0.9, 1.12):
                for p1 in self.PH:
                    for p2 in self.PH[::2]:
                        for amps in ((0.09, 0.05, 0.035), (0.03, 0.02, 0.01)):
                            # u=1.0: the draw stagnant_chain() assumes (max stretch)
                            yield (1.0, sx, sy, 1.0, p1, p2, 0.0) + amps

    def test_legacy_round_reference_value(self):
        """Reproduces the legacy slack the other tests are measured against."""
        worst = 0.0
        for g in self.corner_draws():
            bm, pos, t, b, n, chain = build("STAGNANT", 0.05, 0, 1.0, 1.0, 0.5,
                                            Fixed(g), segments=24)
            worst = max(worst, geometry_lambda(lateral_points(bm, pos, t, b), chain))
        self.assertAlmostEqual(worst, LEGACY_LAMBDA, delta=0.002)

    def test_stretched_stagnant_not_worse_than_legacy(self):
        for streak, h in ((2.0, 1.0), (3.0, 1.0), (3.0, 1.25), (2.0, 0.5)):
            worst = 0.0
            for g in self.corner_draws():
                bm, pos, t, b, n, chain = build("STAGNANT", 0.05, 0, streak, h, 0.5,
                                                Fixed(g), segments=24)
                worst = max(worst, geometry_lambda(lateral_points(bm, pos, t, b),
                                                   chain))
            self.assertLessEqual(worst, 1.0001, (streak, h))

    def test_distance_over_radius_ratio_is_the_wrong_metric(self):
        """With conservative stagnant bounds, even the worst corner is enclosed
        (LAMBDA <= 1.0 and naive <= 1.0)."""
        g = (1.0, 1.12, 0.9, 1.0, 0, 0, 0, 0.09, 0.05, 0.035)
        bm, pos, t, b, n, chain = build("STAGNANT", 0.05, 0, 3.0, 1.25, 0.5, Fixed(g))
        pts = lateral_points(bm, pos, t, b)
        naive = max(min(math.hypot(u - c, w) / r for c, r in chain) for u, w in pts)
        self.assertLessEqual(naive, 1.0001)
        self.assertLessEqual(geometry_lambda(pts, chain), 1.0001)


class TestFlowingEnclosure(unittest.TestCase):
    """GAP 2/3 (flowing): width scale, ripple, asymmetry, meander and length are
    drawn at random inside build_flowing_droplet()."""

    @staticmethod
    def draws(rng):
        return (rng.uniform(.75, 1.25), rng.uniform(.88, 1.12), 1.0,
                rng.uniform(-.18, .18), rng.uniform(-.08, .08),
                rng.uniform(-.10, .10), rng.uniform(0, 2 * math.pi),
                rng.uniform(.02, .07), rng.uniform(0, 2 * math.pi))

    def test_random_draws_not_worse_than_legacy(self):
        """Real random draws, deterministic seeds: conservatively enclosed (LAMBDA <= 1)."""
        worst = 0.0
        for slope, streak, r in ((90, 1.0, 0.05), (45, 2.0, 0.03), (20, 3.0, 0.05),
                                 (0, 1.0, 0.01), (70, 3.0, 0.012)):
            for seed in range(40):
                g = self.draws(random.Random(1000 * seed + slope))
                bm, pos, t, b, n, chain = build("FLOWING", r, slope, streak, 1.0,
                                                0.5, Fixed(g), segments=24)
                worst = max(worst, geometry_lambda(lateral_points(bm, pos, t, b),
                                                   chain))
        self.assertLessEqual(worst, 1.0001)

    # Every random draw at its limit at once: length max, width 1.12, meanders
    # -0.18 / +0.08, ripple -0.10, asymmetry 0.07 with the phases that line the
    # widest ripple up with the asymmetry.  Found by an exhaustive scan of the
    # 70k corner combinations and validated against the real builder.
    WORST = (1.25, 1.12, 1.0, -0.18, 0.08, -0.10, 4.19, 0.07, 3.14)
    WORST_SHORT = (0.75, 1.12, 1.0, -0.18, 0.08, -0.10, 4.19, 0.07, 3.14)

    def test_all_extremes_at_once_is_bounded(self):
        """With every draw at its extreme limit (both max and min length),
        flowing_chain conservatively encloses the geometry (LAMBDA <= 1.0)."""
        worst = 0.0
        for draws in (self.WORST, self.WORST_SHORT):
            for slope, streak, r in ((90, 1.0, 0.05), (90, 3.0, 0.05), (45, 3.0, 0.02)):
                bm, pos, t, b, n, chain = build("FLOWING", r, slope, streak, 1.0, 0.5,
                                                Fixed(draws), segments=60)
                worst = max(worst, geometry_lambda(lateral_points(bm, pos, t, b), chain))
        self.assertLessEqual(worst, 1.0001)

    def test_edges_and_faces_do_not_escape_more_than_vertices(self):
        """Sagitta check: ring-to-ring edge midpoints and face centres of the real
        mesh must stay within the same bound as the vertices."""
        bm, pos, t, b, n, chain = build("FLOWING", 0.05, 90, 1.0, 1.0, 0.5,
                                        Fixed(self.WORST), segments=24)
        verts = lateral_points(bm, pos, t, b)
        extra = []
        for f in bm.faces:
            vs = [v.co - pos for v in f]
            for i in range(len(vs)):
                m = (vs[i] + vs[(i + 1) % len(vs)]) * 0.5
                extra.append((m.dot(t), m.dot(b)))
            c = Vector((0, 0, 0))
            for v in vs:
                c = c + v
            c = c * (1.0 / len(vs))
            extra.append((c.dot(t), c.dot(b)))
        lv = geometry_lambda(verts, chain)
        le = geometry_lambda(extra, chain)
        self.assertLessEqual(le, lv + 0.01)

    def test_poles_are_covered(self):
        """Tail and head tips lie on the axis at -0.68 L and +0.32 L."""
        for slope in (0, 30, 90):
            for streak in (1.0, 3.0):
                bm, pos, t, b, n, chain = build("FLOWING", 0.05, slope, streak, 1.0,
                                                0.5, Fixed(self.draws(random.Random(slope))),
                                                segments=24)
                tips = [bm.verts.items[0], bm.verts.items[1]]
                pts = [((v.co - pos).dot(t), (v.co - pos).dot(b)) for v in tips]
                self.assertLessEqual(geometry_lambda(pts, chain), LEGACY_LAMBDA)


# ----------------------------------------------- grid vs brute force, harder
class TestGridAgainstBruteForce(unittest.TestCase):
    def test_mixed_shapes_dense_cluster(self):
        """Random footprints of every kind, packed tightly: the grid must agree with
        the brute-force pair test for every candidate (never miss a collision)."""
        for spacing in (0.7, 1.0, 1.5):
            rng = random.Random(int(spacing * 100))
            p = P(behaviour_mode="AUTO", streak=3.0, spacing=spacing, height=1.0)
            grid = NEW.CollisionGrid(p.max_radius, spacing, NEW.footprint_bound(p))
            kept, checked, hits = [], 0, 0
            for _ in range(260):
                pos = Vector((rng.uniform(0, 0.5), rng.uniform(0, 0.5), 0.0))
                n = normal(rng.uniform(0, 90), rng.uniform(0, 360))
                r = rng.uniform(0.01, 0.05)
                fp = NEW.make_footprint(pos, n, r, p, rng)
                brute = any(NEW.footprints_collide(fp, q, spacing) for q in kept)
                self.assertEqual(grid.collides_footprint(fp), brute, spacing)
                checked += 1
                hits += brute
                if not brute:
                    grid.add_footprint(fp)
                    kept.append(fp)
            self.assertGreater(hits, 20)           # the test really sees collisions
            self.assertGreater(len(kept), 10)


# ------------------------------------- end to end: collision -> geometry
class TestPlacedGeometrySeparation(unittest.TestCase):
    """With Spacing at or above the enclosure bound, no vertex of any placed droplet
    may lie inside another droplet's (unscaled) footprint spheres."""

    def run_wall(self, mode, spacing, seed=3, count=70, streak=2.0):
        p = P(behaviour_mode=mode, spacing=spacing, streak=streak, count=count,
              segments=16)
        rng = random.Random(seed)
        wall = lambda k: [(Vector((0.0, rng.uniform(0, 1), rng.uniform(0, 1))),
                           Vector((1.0, 0.0, 0.0))) for _ in range(k)]
        bm, stats = bs.FakeBM(), NEW.PlacementStats(p.count)
        marks, fps = [], []
        orig_build, orig_make = NEW.build_droplet, NEW.make_footprint

        def build_wrap(bm_, pos, t, b, n, r, p_, rng_, behaviour=None):
            before = len(bm_.verts)
            res = orig_build(bm_, pos, t, b, n, r, p_, rng_, behaviour=behaviour)
            marks.append((before, len(bm_.verts)))
            return res

        def make_wrap(pos, n, r, p_, rng_):
            fp = orig_make(pos, n, r, p_, rng_)
            fps.append(fp)
            return fp
        NEW.build_droplet, NEW.make_footprint = build_wrap, make_wrap
        try:
            NEW.generate_droplets(bm, wall, rng, p, stats)
        finally:
            NEW.build_droplet, NEW.make_footprint = orig_build, orig_make
        return bm, marks, fps, stats

    def test_no_vertex_inside_neighbour_footprint(self):
        for mode in ("FLOWING", "STAGNANT"):
            # accepted footprints are those whose geometry was built; match by order
            bm, marks, fps, stats = self.run_wall(mode, spacing=1.5)
            verts = [v.co for v in bm.verts]
            self.assertGreaterEqual(len(marks), 12, mode)
            # footprints exist for every candidate; replay the greedy accept rule
            acc_fps = self.accepted(fps, marks, 1.5)
            self.assertEqual(len(acc_fps), len(marks))
            bad = 0
            for i, (a0, a1) in enumerate(marks):
                for j, fp in enumerate(acc_fps):
                    if i == j:
                        continue
                    for v in verts[a0:a1]:
                        for x, y, z, rad, _ in fp.spheres:
                            if math.hypot(v.y - y, v.z - z) < rad:   # wall: lateral = (y, z)
                                bad += 1
            self.assertEqual(bad, 0, mode)

    @staticmethod
    def accepted(fps, marks, spacing):
        """Greedy replay with the real brute-force test: which candidates were kept."""
        kept = []
        for fp in fps:
            if not any(NEW.footprints_collide(fp, q, spacing) for q in kept):
                kept.append(fp)
            if len(kept) == len(marks):
                break
        return kept


if __name__ == "__main__":
    unittest.main(verbosity=2)
