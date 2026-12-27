"""Chunk 2.1 tests: does the collision footprint enclose the droplet geometry?

Pure Python (bpy / bmesh / mathutils are the stubs in blender_stubs.py, double
precision), so this checks the maths of the real geometry builders against the
real footprint code, not Blender's float32 behaviour.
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
        self.streak, self.streak_jitter, self.segments = 1.0, 0.3, 12
        self.behaviour_mode = "STAGNANT"
        self.__dict__.update(kw)


def normal(slope_deg, azimuth_deg=0.0):
    a = math.radians(slope_deg)
    az = math.radians(azimuth_deg)
    return Vector((math.sin(a) * math.cos(az), math.sin(a) * math.sin(az), math.cos(a)))


def lateral_lambda(co, pos, t, b, spheres):
    """Smallest scale factor >= 0 such that footprint encloses lateral points."""
    worst = 0.0
    for row in co:
        d = Vector(row) - pos
        u, w = d.dot(t), d.dot(b)
        best = min(
            math.hypot(u - (Vector(s[:3]) - pos).dot(t), w) / s[3]
            for s in spheres
        )
        worst = max(worst, best)
    return worst


class TestVerticalExtentIsByDesign(unittest.TestCase):
    def test_vertical_extent_is_bounded(self):
        p = P(streak=2.0, height=1.0, embed=0.5, segments=16)
        n = Vector((0.0, 0.0, 1.0))
        t, b = NEW.flow_basis(n, random.Random(1), 0.0, angle=0.0)
        pos = Vector((0.0, 0.0, 0.0))
        co, _ = NEW.build_droplet(None, pos, t, b, n, 0.04, p, random.Random(2))
        zs = [float(row[2]) for row in co]
        self.assertGreater(max(zs), 0.0)
        self.assertLess(max(zs), 0.04 * 2.0)
        self.assertGreater(min(zs), -0.04 * 2.0)


class TestNominalLateralEnclosure(unittest.TestCase):
    def test_lateral_result_independent_of_azimuth_and_scale(self):
        vals = []
        for az in (0.0, 37.0, 140.0):
            p = P(streak=2.5, height=1.0, segments=16)
            n = normal(35.0, az)
            pos = Vector((0.0, 0.0, 0.0))
            fp = NEW.make_footprint(pos, n, 0.04, p, random.Random(0))
            t, b = fp.basis
            co, _ = NEW.build_droplet(None, pos, t, b, n, 0.04, p, random.Random(5))
            vals.append(lateral_lambda(co, pos, t, b, fp.spheres))
        self.assertLess(max(vals) - min(vals), 1e-6)


class TestStagnantNotWorseThanLegacy(unittest.TestCase):
    def test_legacy_round_reference_value(self):
        p = P(streak=1.0, height=1.0, segments=20)
        n = Vector((0.0, 0.0, 1.0))
        pos = Vector((0.0, 0.0, 0.0))
        fp = NEW.make_footprint(pos, n, 0.04, p, random.Random(0))
        t, b = NEW.flow_basis(n, random.Random(0), 0.0, angle=0.0)
        co, _ = NEW.build_droplet(None, pos, t, b, n, 0.04, p, random.Random(1))
        lam = lateral_lambda(co, pos, t, b, fp.spheres)
        self.assertLessEqual(lam, LEGACY_LAMBDA + 1e-6)

    def test_stretched_stagnant_not_worse_than_legacy(self):
        for streak in (1.5, 2.0, 3.0):
            for h in (0.5, 1.0):
                p = P(streak=streak, height=h, segments=16)
                n = normal(45.0, 20.0)
                pos = Vector((0.0, 0.0, 0.0))
                fp = NEW.make_footprint(pos, n, 0.04, p, random.Random(1))
                t, b = fp.basis
                co, _ = NEW.build_droplet(None, pos, t, b, n, 0.04, p, random.Random(7))
                lam = lateral_lambda(co, pos, t, b, fp.spheres)
                self.assertLessEqual(lam, LEGACY_LAMBDA + 1e-6, (streak, h))


class TestPlacedGeometrySeparation(unittest.TestCase):
    def test_no_footprint_overlap_when_placed(self):
        p = P(count=80, streak=2.5, spacing=1.0, segments=12)
        rng = random.Random(p.seed)
        grid = NEW.CollisionGrid(p.max_radius, p.spacing, NEW.footprint_bound(p))
        stats = NEW.PlacementStats(p.count)
        sampler = lambda n: [
            (Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0)), Vector((0.0, 0.0, 1.0)))
            for _ in range(n)
        ]
        shape = lambda pos, n, r, g: NEW.make_footprint(pos, n, r, p, g)
        fps = [fp for _, _, _, fp in NEW.place_droplets(sampler, rng, p, grid, stats, shape)]
        self.assertGreater(len(fps), 20)
        for i in range(len(fps)):
            for j in range(i):
                self.assertFalse(NEW.footprints_collide(fps[i], fps[j], p.spacing))
