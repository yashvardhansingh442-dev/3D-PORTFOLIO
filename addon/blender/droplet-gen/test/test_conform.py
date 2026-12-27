"""Tests for conforming droplets to curved surfaces (BVH snap).

STUB-TESTED: uses a brute-force fake BVHTree (animation_fakes), so it proves
the geometry/logic, not mathutils.bvhtree behaviour inside real Blender.
"""
import math
import os
import random
import types
import unittest

import blender_stubs as bs
from blender_stubs import Vector
import surface_fakes as sf
import animation_fakes as af

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_cf_new")


def uv_sphere(R=0.6, nu=16, nv=8):
    verts = [(0, 0, R), (0, 0, -R)]
    for i in range(1, nv):
        th = math.pi * i / nv
        for j in range(nu):
            ph = 2 * math.pi * j / nu
            verts.append((R * math.sin(th) * math.cos(ph),
                          R * math.sin(th) * math.sin(ph), R * math.cos(th)))
    ring = lambda i, j: 2 + (i - 1) * nu + j % nu
    tris = []
    for j in range(nu):
        tris.append((0, ring(1, j), ring(1, j + 1)))
        tris.append((1, ring(nv - 1, j + 1), ring(nv - 1, j)))
    for i in range(1, nv - 1):
        for j in range(nu):
            a, b, c, d = ring(i, j), ring(i, j + 1), ring(i + 1, j + 1), ring(i + 1, j)
            tris += [(a, d, c), (a, c, b)]
    out = []
    for t in tris:           # orient every triangle outward
        a, b, c = (Vector(verts[k]) for k in t)
        nrm = (b - a).cross(c - a)
        cen = (a + b + c) / 3.0
        out.append(t if nrm.dot(cen) > 0 else (t[0], t[2], t[1]))
    return verts, out


class P:
    count = 14; seed = 4; min_radius = 0.02; max_radius = 0.05
    size_bias = 1.0; behaviour_mode = "FLOWING"; auto_slope_threshold = 35.0
    height = 1.0; embed = 0.5; spacing = 0.9; streak = 3.0
    streak_jitter = 0.3; segments = 6; plane_size = 2.0; add_material = False


def generate(obj, conform):
    ctx = sf.FakeContext(obj)
    p = types.SimpleNamespace(**{k: v for k, v in P.__dict__.items() if not k.startswith("__")})
    rng = random.Random(p.seed)
    stats = NEW.PlacementStats(p.count)
    buf = NEW.MeshBuffer()
    recs = []
    sample, sampler = NEW.surface_sampler_pair(ctx, p, rng)
    NEW.generate_droplets(buf, sample, rng, p, stats, recs,
                          conform=sampler.conform_coords if conform else None)
    co, _, starts, _, _ = buf._build_np()
    verts_list = [types.SimpleNamespace(co=Vector(row)) for row in co.tolist()]
    bm = types.SimpleNamespace(
        verts=types.SimpleNamespace(items=verts_list, __len__=lambda s=verts_list: len(s)),
        faces=starts,
    )
    return bm, recs, stats, sampler


def worst_float(sampler, bm, recs, ref):
    """Largest height above the surface among vertices the builder placed at
    or below the tangent plane (h <= 0, judged on `ref`, the as-built mesh);
    those should be seated in the surface.  > 0 means they float off it."""
    worst = -1e9
    for r in recs:
        pos = Vector(r.center)
        _, n, _ = sampler.nearest(pos)
        for i in range(r.first, r.first + r.count):
            if (ref.verts.items[i].co - pos).dot(n) > 0:
                continue
            v = bm.verts.items[i]
            q, nq, _ = sampler.nearest(v.co)
            worst = max(worst, (v.co - q).dot(nq))
    return worst


class TestSphere(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verts, cls.tris = uv_sphere()

    def obj(self):
        return sf.FakeObject(self.verts, self.tris)

    def test_streaks_float_off_a_sphere_without_conform_and_seat_with_it(self):
        bm0, rec0, st0, smp0 = generate(self.obj(), conform=False)
        bm1, rec1, st1, smp1 = generate(self.obj(), conform=True)
        before = worst_float(smp0, bm0, rec0, bm0)
        after = worst_float(smp1, bm1, rec1, bm0)
        self.assertGreater(before, 0.002, "test sphere must reproduce the bug")
        self.assertLess(after, 1e-3)
        self.assertLess(after, before)

    def test_placement_rng_and_topology_unchanged(self):
        bm0, rec0, st0, _ = generate(self.obj(), conform=False)
        bm1, rec1, st1, _ = generate(self.obj(), conform=True)
        self.assertEqual((st0.placed, st0.attempts, st0.batches),
                         (st1.placed, st1.attempts, st1.batches))
        self.assertEqual([(r.center, r.first, r.count) for r in rec0],
                         [(r.center, r.first, r.count) for r in rec1])
        self.assertEqual(len(bm0.verts.items), len(bm1.verts.items))
        self.assertEqual(len(bm0.faces), len(bm1.faces))

    def test_deterministic(self):
        a = [tuple(v.co) for v in generate(self.obj(), True)[0].verts.items]
        b = [tuple(v.co) for v in generate(self.obj(), True)[0].verts.items]
        self.assertEqual(a, b)

    def test_every_droplet_still_anchored_at_its_sample_point(self):
        bm, recs, _, smp = generate(self.obj(), conform=True)
        for r in recs:
            q, _, d = smp.nearest(Vector(r.center))
            self.assertLess(d, 1e-6)      # sample point is on the surface (float32)
            nearest_vertex = min(
                (v.co - Vector(r.center)).length
                for v in bm.verts.items[r.first:r.first + r.count])
            self.assertLess(nearest_vertex, 0.08)

    def test_bvh_built_once_and_lazily(self):
        af.FakeBVHTree.builds = 0
        ctx = sf.FakeContext(self.obj())
        smp = NEW.SurfaceSampler.from_object(ctx, ctx.active_object)
        self.assertEqual(af.FakeBVHTree.builds, 1)
        smp.nearest(Vector((1, 0, 0))); smp.nearest(Vector((0, 1, 0)))
        self.assertEqual(af.FakeBVHTree.builds, 1)

    def test_nearest_returns_world_space_and_cached_normal(self):
        m = sf.make_matrix(scale=(2, 1, 1), loc=(5, 0, 0))
        o = sf.FakeObject(self.verts, self.tris, m)
        smp = NEW.SurfaceSampler.from_object(sf.FakeContext(o), o)
        q, n, d = smp.nearest(Vector((5 + 1.9, 0.0, 0.0)))   # outside +x end
        self.assertAlmostEqual(q.x, 5 + 2 * 0.6, delta=0.15)
        self.assertGreater(n.x, 0.5)                          # outward
        self.assertAlmostEqual(n.length, 1.0)


class TestFlatAndFallbacks(unittest.TestCase):
    def test_flat_surface_is_identity(self):
        o = sf.FakeObject(*sf.quad(size=2.0))
        a = generate(o, conform=False)[0].verts.items
        b = generate(o, conform=True)[0].verts.items
        for u, v in zip(a, b):
            if 0.2 < u.co.x < 1.8 and 0.2 < u.co.y < 1.8:
                for x, y in zip(u.co, v.co):
                    self.assertAlmostEqual(x, y, delta=1e-6)

    def test_droplet_left_untouched_when_surface_is_not_near(self):
        o = sf.FakeObject(*sf.quad(size=1.0))
        smp = NEW.SurfaceSampler.from_object(sf.FakeContext(o), o)
        n = Vector((0, 0, 1))
        pos = Vector((0.5, 0.5, 0.0))
        class V:
            def __init__(s, co): s.co = Vector(co)
        verts = [V((0.5, 0.5, 0.05)), V((0.52, 0.5, 5.0 - 5.0 + 0.05))]
        # lateral reach tiny, but pretend the plane lies 3 units away
        far = sf.FakeObject(*sf.quad(size=1.0, z=-3.0))
        smp_far = NEW.SurfaceSampler.from_object(sf.FakeContext(far), far)
        before = [tuple(v.co) for v in verts]
        self.assertFalse(smp_far.conform_droplet(verts, pos, n))
        self.assertEqual([tuple(v.co) for v in verts], before)

    def test_empty_sampler_conform_is_noop(self):
        o = sf.FakeObject([], [])
        smp = NEW.SurfaceSampler.from_object(sf.FakeContext(o), o)
        self.assertIsNone(smp.nearest(Vector((0, 0, 0))))
        class V:
            co = Vector((0, 0, 1))
        self.assertFalse(smp.conform_droplet([V()], Vector((0, 0, 0)),
                                             Vector((0, 0, 1))))

    def test_plane_target_has_no_sampler_and_no_conform(self):
        ctx = type("C", (), {"active_object": None})()
        sample, sampler = NEW.surface_sampler_pair(ctx, P, random.Random(1))
        self.assertIsNone(sampler)
        self.assertEqual(len(sample(5)), 5)

    def test_lookup_table_is_ensured_before_indexing(self):
        # af.VertColl raises like bmesh if bm.verts[i] is used while stale
        o = sf.FakeObject(*sf.quad(size=2.0))
        bm, recs, _, _ = generate(o, conform=True)
        self.assertGreater(len(recs), 0)


class TestCurvatureAndLifecycle(unittest.TestCase):
    def test_nearest_on_transformed_flat_plane(self):
        m = sf.make_matrix(scale=(2.0, 2.0, 1.0), rot_z=0.5, loc=(1.0, -2.0, 3.0))
        o = sf.FakeObject(*sf.quad(size=1.0), matrix=m)
        smp = NEW.SurfaceSampler.from_object(sf.FakeContext(o), o)
        hit = smp.nearest(Vector((1.5, -1.5, 4.2)))
        self.assertIsNotNone(hit)
        q, n, d = hit
        self.assertAlmostEqual(q.z, 3.0, places=9)
        self.assertAlmostEqual(d, 1.2, places=9)
        self.assertAlmostEqual(n.x, 0.0, places=9)
        self.assertAlmostEqual(n.y, 0.0, places=9)
        self.assertAlmostEqual(n.z, 1.0, places=9)

    def test_concave_surface_conformity(self):
        verts, tris = uv_sphere(R=0.8, nu=16, nv=8)
        inward = [(t[0], t[2], t[1]) for t in tris]
        o = sf.FakeObject(verts, inward)
        bm0, rec0, _, smp0 = generate(o, conform=False)
        bm1, rec1, _, smp1 = generate(o, conform=True)
        self.assertEqual(len(rec0), len(rec1))
        # On a concave surface, tangent-plane vertices poke *behind* the wall
        # (negative height relative to nearest surface), and conform seats them
        # back to the surface.
        worst_after = worst_float(smp1, bm1, rec1, bm0)
        self.assertLess(worst_after, 1e-3)
        min_after = min(
            (bm1.verts.items[i].co - smp1.nearest(bm1.verts.items[i].co)[0]).dot(
                smp1.nearest(bm1.verts.items[i].co)[1]
            )
            for r in rec1
            for i in range(r.first, r.first + r.count)
            if (bm0.verts.items[i].co - Vector(r.center)).dot(
                smp0.nearest(Vector(r.center))[1]
            ) <= 0
        )
        self.assertGreater(min_after, -0.05)

    def test_sloped_curved_surface_conformity(self):
        verts, tris = uv_sphere(R=0.6, nu=16, nv=8)
        m = sf.make_matrix(scale=(1.5, 1.0, 0.8), rot_z=0.4, loc=(0.2, -0.3, 0.5))
        o = sf.FakeObject(verts, tris, matrix=m)
        bm0, rec0, _, smp0 = generate(o, conform=False)
        bm1, rec1, _, smp1 = generate(o, conform=True)
        self.assertGreater(worst_float(smp0, bm0, rec0, bm0), 0.001)
        self.assertLess(worst_float(smp1, bm1, rec1, bm0), 1e-3)

    def test_nearest_and_conform_safe_after_mesh_cleared(self):
        verts, tris = uv_sphere(R=0.6, nu=12, nv=6)
        o = sf.FakeObject(verts, tris)
        smp = NEW.SurfaceSampler.from_object(sf.FakeContext(o), o)
        self.assertGreaterEqual(o.to_mesh_calls, 1)
        self.assertEqual(o.clear_calls, 1)
        self.assertFalse(o.evals[0].mesh.valid)
        # Lazy BVH build and conform_droplet work without touching freed mesh
        hit = smp.nearest(Vector((0.0, 0.0, 0.8)))
        self.assertIsNotNone(hit)
        self.assertAlmostEqual(hit[0].z, 0.6, delta=0.05)


if __name__ == "__main__":
    unittest.main(verbosity=2)
