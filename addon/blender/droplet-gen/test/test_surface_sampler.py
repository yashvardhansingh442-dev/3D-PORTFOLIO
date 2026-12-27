"""Chunk 3 tests: SurfaceSampler / geometry cache.

Runs WITHOUT Blender (stubs + surface_fakes).  Proves logic, equivalence with
the old sampler and cleanup order only - not compatibility with real Blender.
"""
import math
import os
import random
import unittest

import numpy as np

import blender_stubs as bs
from blender_stubs import Vector
import surface_fakes as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_c3_new")
SS = NEW.SurfaceSampler


def sampler_for(obj, build_bvh=False):
    return SS.from_object(sf.FakeContext(obj), obj, build_bvh=build_bvh)


def tri_areas(s):
    return np.diff(np.concatenate(([0.0], s.cum_areas)))


def tri_obj(a, b, c, matrix=None):
    return sf.FakeObject([a, b, c], [(0, 1, 2)], matrix)


class P:
    count = 60; seed = 7; min_radius = 0.01; max_radius = 0.05
    size_bias = 2.0; behaviour_mode = "AUTO"; auto_slope_threshold = 35.0
    height = 1.0; embed = 0.5; spacing = 0.9; streak = 2.0
    streak_jitter = 0.3; segments = 8; plane_size = 2.0


class TestGeometry(unittest.TestCase):
    def test_1_area(self):
        s = sampler_for(tri_obj((0, 0, 0), (3, 0, 0), (0, 4, 0)))
        self.assertAlmostEqual(float(tri_areas(s)[0]), 6.0)
        self.assertAlmostEqual(s.total_area, 6.0)

    def test_2_normal_and_centroid(self):
        s = sampler_for(tri_obj((0, 0, 0), (1, 0, 0), (0, 1, 0)))
        pos, nrm = s.candidates(random.Random(1), 1)[0]
        self.assertEqual([round(c, 6) for c in nrm], [0.0, 0.0, 1.0])
        self.assertAlmostEqual(pos.z, 0.0)

    def test_3_cumulative(self):
        v, t = sf.merge(sf.quad(size=1.0), sf.quad(x0=5, size=2.0))
        s = sampler_for(sf.FakeObject(v, t))
        self.assertEqual(len(s.cum_areas), 4)
        self.assertEqual(list(s.cum_areas), sorted(s.cum_areas))
        self.assertAlmostEqual(float(s.cum_areas[-1]), 5.0)
        self.assertAlmostEqual(s.total_area, 5.0)

    def test_7_empty_meshes(self):
        for obj in (sf.FakeObject([], []), sf.FakeObject([(0, 0, 0)], [])):
            s = sampler_for(obj)
            self.assertFalse(s.usable)
            self.assertEqual(s.total_area, 0.0)
            self.assertEqual(s.candidates(random.Random(1), 10), [])
            self.assertEqual(obj.clear_calls, 1)

    def test_6_degenerate(self):
        nan = float("nan")
        v, t = sf.merge(sf.quad(), ([(0, 0, 0), (1, 1, 1), (2, 2, 2),
                                     (nan, 0, 0), (1, 0, 0), (0, 1, 0)],
                                    [(0, 1, 2), (3, 4, 5)]))
        s = sampler_for(sf.FakeObject(v, t))
        self.assertEqual(list(tri_areas(s)[2:]), [0.0, 0.0])     # collinear, NaN
        got = s.candidates(random.Random(3), 500)
        self.assertEqual(len(got), 500)
        self.assertTrue(all(abs(pos.z) < 1e-6 and abs(nrm.z - 1.0) < 1e-6 for pos, nrm in got))
        only_bad = sf.FakeObject([(0, 0, 0), (1, 1, 1), (2, 2, 2)],
                                 [(0, 1, 2)])
        self.assertEqual(sampler_for(only_bad).candidates(random.Random(3), 5), [])


class TestTransforms(unittest.TestCase):
    def test_8_nonuniform_scale_area(self):
        m = sf.make_matrix(scale=(2, 3, 1))
        s = sampler_for(tri_obj((0, 0, 0), (1, 0, 0), (0, 1, 0), m))
        self.assertAlmostEqual(s.total_area, 3.0)   # 0.5 * 2 * 3, not 0.5

    def test_9_normal_under_nonuniform_scale(self):
        # tilted plane x + y = 0 ... surface through (0,0,0),(1,-1,0),(0,0,1)
        m = sf.make_matrix(scale=(1, 4, 1))
        o = tri_obj((0, 0, 0), (1, -1, 0), (0, 0, 1), m)
        s = sampler_for(o)
        _, n = s.candidates(random.Random(1), 1)[0]
        a = m @ Vector((0, 0, 0))
        b = m @ Vector((1, -1, 0))
        c = m @ Vector((0, 0, 1))
        for e in (b - a, c - a):
            self.assertAlmostEqual(n.dot(e), 0.0, places=6)  # perpendicular
        self.assertAlmostEqual(n.length, 1.0)
        # naive transform of the local normal would NOT be perpendicular:
        naive = (m.to_3x3() @ Vector((1, 1, 0)).normalized()).normalized()
        self.assertGreater(abs(naive.dot(b - a)), 0.1)

    def test_14_world_space(self):
        m = sf.make_matrix(scale=(2, 1, 1), rot_z=math.pi / 2, loc=(5, 6, 7))
        s = sampler_for(tri_obj((0, 0, 0), (1, 0, 0), (0, 1, 0), m))
        got = s.candidates(random.Random(5), 200)
        for pos, nrm in got:
            self.assertAlmostEqual(pos.z, 7.0, places=6)
            self.assertAlmostEqual(nrm.z, 1.0, places=6)
            self.assertGreaterEqual(pos.x, 3.0 - 1e-6)
            self.assertLessEqual(pos.x, 5.0 + 1e-6)
            self.assertGreaterEqual(pos.y, 6.0 - 1e-6)
            self.assertLessEqual(pos.y, 8.0 + 1e-6)


class TestSampling(unittest.TestCase):
    def test_4_and_13_area_weighted_disconnected(self):
        v, t = sf.merge(sf.quad(size=1.0), sf.quad(x0=10, size=3.0))
        s = sampler_for(sf.FakeObject(v, t))
        got = s.candidates(random.Random(11), 20000)
        big = sum(1 for pos, _ in got if pos.x >= 10)
        # area 9 vs 1 -> 90 %, even though 2 of 4 triangle indices are small
        self.assertAlmostEqual(big / len(got), 0.9, delta=0.01)

    def test_5_uniform_barycentric(self):
        s = sampler_for(tri_obj((0, 0, 0), (1, 0, 0), (0, 1, 0)))
        got = s.candidates(random.Random(2), 30000)
        xs = [pos.x for pos, _ in got]
        ys = [pos.y for pos, _ in got]
        self.assertAlmostEqual(sum(xs) / len(xs), 1 / 3, delta=0.01)
        self.assertAlmostEqual(sum(ys) / len(ys), 1 / 3, delta=0.01)
        # uniform: P(x > 0.5) = (1 - 0.5)^2 = 0.25
        frac = sum(1 for x in xs if x > 0.5) / len(xs)
        self.assertAlmostEqual(frac, 0.25, delta=0.01)

    def test_12_deterministic_and_global_state_untouched(self):
        s = sampler_for(sf.FakeObject(*sf.quad()))
        random.seed(123)
        before = random.getstate()
        a = s.candidates(random.Random(9), 50)
        b = s.candidates(random.Random(9), 50)
        self.assertEqual([(list(p), list(n)) for p, n in a],
                         [(list(p), list(n)) for p, n in b])
        self.assertEqual(before, random.getstate())
        c = s.candidates(random.Random(10), 50)
        self.assertNotEqual([list(p) for p, _ in a], [list(p) for p, _ in c])

    def test_sampling_does_not_touch_the_mesh_again(self):
        o = sf.FakeObject(*sf.quad())
        s = sampler_for(o)
        for _ in range(5):
            s.candidates(random.Random(1), 10)
        self.assertEqual(o.to_mesh_calls, 1)


class TestLifecycle(unittest.TestCase):
    def test_10_cleanup_always_called(self):
        o = sf.FakeObject(*sf.quad())
        sampler_for(o)
        self.assertEqual((o.to_mesh_calls, o.clear_calls), (1, 1))
        self.assertFalse(o.evals[0].mesh.valid)

    def test_10b_cleanup_on_error(self):
        o = sf.FakeObject([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 5)])
        with self.assertRaises(IndexError):
            sampler_for(o)
        self.assertEqual((o.to_mesh_calls, o.clear_calls), (1, 1))

    def test_10c_no_reference_to_freed_mesh(self):
        o = sf.FakeObject(*sf.quad())
        s = sampler_for(o)
        mesh = o.evals[0].mesh
        mesh.valid = False
        # sampler works on its own copies after the mesh is freed
        self.assertEqual(len(s.candidates(random.Random(1), 5)), 5)

    def test_11_from_object_reflects_new_transform(self):
        o = sf.FakeObject(*sf.quad())
        s1 = sampler_for(o)
        o.matrix_world = sf.make_matrix(loc=(10, 0, 0))
        s2 = sampler_for(o)
        self.assertLess(s1.candidates(random.Random(1), 1)[0][0].x, 5.0)
        self.assertGreaterEqual(s2.candidates(random.Random(1), 1)[0][0].x, 10.0)


# ------------------------------------------------- equivalence + integration
def as_lists(cands):
    return [(list(p), list(n)) for p, n in cands]


class TestMatchesOldSampler(unittest.TestCase):
    def objs(self):
        v, t = sf.merge(sf.quad(size=1.0), sf.quad(x0=4, size=2.5, z=1.0),
                        ([(0, 0, 0), (1, 1, 1), (2, 2, 2)], [(0, 1, 2)]))
        return [sf.FakeObject(v, t),
                sf.FakeObject(v, t, sf.make_matrix((2, 0.5, 3), 0.7,
                                                   (1, -2, 3))),
                sf.FakeObject(v, t, sf.make_matrix((-1, 1, 1)))]  # mirrored

    def test_candidates_identical_to_surface_candidates(self):
        for o in self.objs():
            for seed in (1, 2, 99):
                ctx = sf.FakeContext(o)
                old = NEW.surface_candidates(ctx, P, random.Random(seed), 300)
                new = SS.from_object(ctx, o).candidates(random.Random(seed),
                                                        300)
                self.assertEqual(as_lists(old), as_lists(new), seed)

    def test_rng_state_identical_after_sampling(self):
        o = self.objs()[1]
        ctx = sf.FakeContext(o)
        r1, r2 = random.Random(4), random.Random(4)
        NEW.surface_candidates(ctx, P, r1, 123)
        SS.from_object(ctx, o).candidates(r2, 123)
        self.assertEqual(r1.getstate(), r2.getstate())

    def test_full_generation_identical_and_single_evaluation(self):
        for o in self.objs():
            runs = []
            for use_new in (False, True):
                ctx = sf.FakeContext(o)
                o.to_mesh_calls = o.clear_calls = 0
                rng = random.Random(P.seed)
                stats = NEW.PlacementStats(P.count)
                bm = NEW.MeshBuffer()
                if use_new:
                    smp = NEW.surface_sampler_fn(ctx, P, rng)
                else:
                    smp = lambda n: NEW.surface_candidates(ctx, P, rng, n)
                NEW.generate_droplets(bm, smp, rng, P, stats)
                co = bm._build_np()[0]
                runs.append(([tuple(map(float, row)) for row in co.tolist()],
                             stats.placed, stats.attempts, stats.batches,
                             o.to_mesh_calls, o.clear_calls))
            old, new = runs
            self.assertEqual(old[:4], new[:4])
            self.assertGreater(old[1], 0)
            self.assertEqual(new[5], 1)              # single to_mesh_clear
            self.assertLessEqual(new[4], 2)          # evaluated once (+ stub BVH)
            self.assertGreaterEqual(old[4], old[3])    # old: once per batch

    def test_plane_fallback_when_no_mesh(self):
        ctx = type("C", (), {"active_object": None})()
        a = NEW.surface_sampler_fn(ctx, P, random.Random(1))(20)
        b = NEW.surface_candidates(ctx, P, random.Random(1), 20)
        self.assertEqual(as_lists(a), as_lists(b))

    def test_empty_mesh_gives_no_surface(self):
        o = sf.FakeObject([], [])
        ctx = sf.FakeContext(o)
        rng = random.Random(1)
        stats = NEW.PlacementStats(10)
        NEW.generate_droplets(bs.FakeBM(), NEW.surface_sampler_fn(ctx, P, rng),
                              rng, P, stats)
        self.assertEqual(stats.placed, 0)
        self.assertEqual(stats.stop, NEW.STOP_NO_SURFACE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
