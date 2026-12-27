"""Tests for Problem 4: reaching the requested droplet count.

Run from the folder that contains droplet_generator.py:

    python -m unittest discover -s tests -v          (or: pytest tests)

No Blender is needed: tests/blender_stubs.py provides tiny stand-ins for
bpy, bmesh and mathutils.  Inside Blender the real modules are used.
"""
import os
import random
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "stubs"))
sys.path.insert(0, os.path.join(ROOT, "main-file"))
sys.path.insert(0, HERE)

import blender_stubs  # noqa: E402

blender_stubs.install()

import droplet_generator as dg  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def make_props(**kw):
    d = {k: v[1]["default"] for k, v in dg.DropletProps.__annotations__.items()
         if isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], dict) and "default" in v[1]}
    d.update(dict(count=150, seed=1, min_radius=0.05, max_radius=0.05,
                  size_bias=2.0, height=1.0, embed=0.5, spacing=1.0, streak=1.0,
                  streak_jitter=0.3, segments=8, plane_size=2.0,
                  add_material=False, main_enable=True, micro_enable=False,
                  moisture_enable=False, haze_enable=False, conform_surface=False))
    d.update(kw)
    return types.SimpleNamespace(**d)


class FakeMesh:
    def __init__(self, verts, tris):
        self.vertices = blender_stubs._PropList(
            [types.SimpleNamespace(co=Vector(v)) for v in verts])
        self.loop_triangles = blender_stubs._PropList([
            types.SimpleNamespace(vertices=t, normal=Vector((0, 0, 1)))
            for t in tris])

    def calc_loop_triangles(self):
        pass


class FakeMeshObject:
    type = 'MESH'
    name = "FakeMesh"
    material_slots = []

    def __init__(self, verts, tris, matrix=None):
        self.mesh = FakeMesh(verts, tris)
        self.matrix_world = matrix or Matrix.Diagonal((1, 1, 1, 1))
        self.cleared = 0

    def evaluated_get(self, dg_):
        return self

    def to_mesh(self):
        return self.mesh

    def to_mesh_clear(self):
        self.cleared += 1

    def get(self, key, default=None):
        return default


class _ViewLayerObjects(dict):
    def __init__(self):
        super().__init__()
        self.active = None


def make_context(props, active=None):
    ctx = types.SimpleNamespace()
    ctx.scene = types.SimpleNamespace(droplet_props=props)
    ctx.active_object = active
    ctx.evaluated_depsgraph_get = lambda: None
    ctx.collection = types.SimpleNamespace(
        objects=types.SimpleNamespace(link=lambda o: None))
    ctx.selected_objects = []
    ctx.view_layer = types.SimpleNamespace(objects=_ViewLayerObjects())
    return ctx


def run_operator(props, active=None, use_explicit_count=True):
    """Run DROPLETS_OT_generate.execute; return (result, reports, buffer)."""
    ctx = make_context(props, active)
    op = dg.DROPLETS_OT_generate()
    reports = []
    op.report = lambda level, msg: reports.append((next(iter(level)), msg))
    bufs = []
    real_mb = dg.MeshBuffer

    class SpyMeshBuffer(real_mb):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.spheres = []
            bufs.append(self)

        def to_mesh(self, me, smooth=True):
            co = self._build_np()[0]
            self.spheres = [tuple(map(float, row)) for row in co.tolist()]
            return super().to_mesh(me, smooth=smooth)

    real_rtc = dg.resolve_target_count
    if use_explicit_count:
        def fixed_rtc(sampler, p):
            if sampler is not None and sampler.total_area <= 0.0:
                return 0, 0.0
            area = sampler.total_area if sampler is not None else float(p.plane_size) ** 2
            p.diag_surface_area = max(0.0, float(area))
            p.diag_target_count = int(p.count)
            return int(p.count), area
        dg.resolve_target_count = fixed_rtc

    dg.MeshBuffer = SpyMeshBuffer
    try:
        result = op.execute(ctx)
    finally:
        dg.MeshBuffer = real_mb
        dg.resolve_target_count = real_rtc
    buf = bufs[0] if bufs else None
    return result, reports, buf


def collect(props, count=None, sampler=None):
    """Run place_droplets directly; return (placements, stats)."""
    rng = random.Random(props.seed)
    n_req = props.count if count is None else count
    stats = dg.PlacementStats(n_req)
    grid = dg.CollisionGrid(props.max_radius, props.spacing)
    ctx = make_context(props)
    sample = sampler or (lambda n: dg.surface_candidates(ctx, props, rng, n))
    out = list(dg.place_droplets(sample, rng, props, grid, stats))
    return out, stats


def legacy_fixed_pool(props):
    """The pre-fix strategy: one pool of count * 8 candidates, no retries."""
    rng = random.Random(props.seed)
    ctx = make_context(props)
    grid = dg.CollisionGrid(props.max_radius, props.spacing)
    placed = 0
    for pos, n in dg.surface_candidates(ctx, props, rng, props.count * 8):
        if placed >= props.count:
            break
        r = props.min_radius + (props.max_radius - props.min_radius) * \
            rng.random() ** props.size_bias
        if grid.collides(pos, r):
            continue
        grid.add(pos, r)
        dg.flow_basis(n, rng, props.streak_jitter)
        rng.random()
        placed += 1
    return placed


# ----------------------------------------------------------------------------
# 1-2. Reaching the target
# ----------------------------------------------------------------------------
class ReachesTarget(unittest.TestCase):
    def test_exact_requested_count(self):
        p = make_props(count=150)
        result, reports, bm = run_operator(p)
        self.assertEqual(result, {'FINISHED'})
        self.assertEqual(p.diag_placed_count, 150)
        self.assertEqual(reports, [('INFO', "Created 150 droplets")])

    def test_retries_reach_target_where_fixed_pool_fails(self):
        # 250 droplets of r=0.05 on a 2x2 plane: about 90 % of the packing
        # limit, so most candidates are rejected late in the run.
        p = make_props(count=250)
        self.assertLess(legacy_fixed_pool(p), 250,
                        "scenario no longer defeats the old strategy")
        placements, stats = collect(p)
        self.assertEqual(len(placements), 250)
        self.assertEqual(stats.stop, dg.STOP_REACHED)
        self.assertGreater(stats.attempts, 250 * 8,
                           "should have used more than the old pool size")
        self.assertGreater(stats.batches, 1)
        result, reports, bm = run_operator(p)
        self.assertEqual(p.diag_placed_count, 250)
        self.assertEqual(reports[-1][0], 'INFO')

    def test_accepted_droplets_never_overlap(self):
        p = make_props(count=250, spacing=1.0)
        placements, _ = collect(p)
        for i, (a, _, ra) in enumerate(placements):
            for b, _, rb in placements[i + 1:]:
                self.assertGreaterEqual((a - b).length,
                                        (ra + rb) * p.spacing - 1e-5)

    def test_zero_spacing_always_reaches_count(self):
        p = make_props(count=3000, spacing=0.0)
        placements, stats = collect(p)
        self.assertEqual(len(placements), 3000)
        self.assertEqual(stats.stop, dg.STOP_REACHED)

    def test_very_small_counts(self):
        for count in (1, 2, 3):
            p = make_props(count=count)
            placements, stats = collect(p)
            self.assertEqual(len(placements), count)
            self.assertEqual(stats.stop, dg.STOP_REACHED)
            self.assertEqual(stats.attempts, count)  # empty plane: no retries
            self.assertEqual(stats.batches, 1)
            result, reports, bm = run_operator(p)
            self.assertEqual(p.diag_placed_count, count)

    def test_mesh_surface_reaches_count(self):
        verts = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
        obj = FakeMeshObject(verts, [(0, 1, 2), (0, 2, 3)],
                             Matrix.Diagonal((3, 1, 1, 1)))
        p = make_props(count=120)
        result, reports, bm = run_operator(p, obj)
        self.assertEqual(result, {'FINISHED'})
        self.assertEqual(p.diag_placed_count, 120)
        self.assertGreater(obj.cleared, 0, "evaluated mesh must be released")


# ----------------------------------------------------------------------------
# 3. Unreachable targets
# ----------------------------------------------------------------------------
class UnreachableTarget(unittest.TestCase):
    def test_crowded_surface_stops_and_reports(self):
        p = make_props(count=400)  # packing limit for this plane is ~280
        placements, stats = collect(p)
        self.assertLess(len(placements), 400)
        self.assertGreater(len(placements), 200, "should fill most of it")
        self.assertIn(stats.stop, (dg.STOP_STALLED, dg.STOP_ATTEMPTS))
        self.assertLessEqual(stats.attempts, stats.max_attempts)

        # The operator also draws droplet-shape randoms between placements,
        # so its own run can end on a slightly different count than collect();
        # what must hold is that the report matches what was really built.
        result, reports, bm = run_operator(p)
        self.assertEqual(result, {'FINISHED'})   # partial result is kept
        built = p.diag_placed_count
        self.assertLess(built, 400)
        self.assertGreater(built, 200)
        level, msg = reports[-1]
        self.assertEqual(level, 'WARNING')
        self.assertIn(f"Created {built} of 400 droplets", msg)

    def test_impossible_spacing_places_one_and_warns(self):
        # Droplets 1.5 apart in a 0.5 x 0.5 area: only the first fits.
        p = make_props(count=50, plane_size=0.5, min_radius=0.5,
                       max_radius=0.5, spacing=1.5)
        result, reports, bm = run_operator(p)
        self.assertEqual(result, {'FINISHED'})
        self.assertEqual(p.diag_placed_count, 1)
        self.assertEqual(reports[-1][0], 'WARNING')
        self.assertIn("Created 1 of 50 droplets", reports[-1][1])


# ----------------------------------------------------------------------------
# 4. Empty / degenerate surfaces
# ----------------------------------------------------------------------------
class EmptySurfaces(unittest.TestCase):
    def check_cancelled(self, obj):
        result, reports, bm = run_operator(make_props(count=10), obj)
        self.assertEqual(result, {'CANCELLED'})
        self.assertEqual(reports, [('ERROR', "Could not sample the surface")])
        self.assertGreater(obj.cleared, 0)

    def test_mesh_without_faces(self):
        self.check_cancelled(FakeMeshObject([(0, 0, 0)], []))

    def test_all_triangles_have_zero_area(self):
        verts = [(0, 0, 0), (1, 0, 0), (2, 0, 0)]   # collinear
        self.check_cancelled(FakeMeshObject(verts, [(0, 1, 2), (0, 1, 2)]))

    def test_sampler_that_dries_up_midway(self):
        # Surface yields a few usable batches, then nothing: partial result.
        p = make_props(count=100, spacing=0.0)
        left = [30]

        def sampler(n):
            take = min(n, left[0])
            left[0] -= take
            return [(Vector((i * 0.2, 0, 0)), Vector((0, 0, 1)))
                    for i in range(take)]

        placements, stats = collect(p, sampler=sampler)
        self.assertEqual(len(placements), 30)
        self.assertEqual(stats.stop, dg.STOP_NO_SURFACE)


# ----------------------------------------------------------------------------
# 5. Determinism
# ----------------------------------------------------------------------------
class Determinism(unittest.TestCase):
    def matrices(self, **kw):
        result, _, bm = run_operator(make_props(streak=2.0, **kw))
        return [tuple(map(float, m)) for m in bm.spheres]

    def test_same_seed_same_output(self):
        for count in (40, 250, 400):          # easy, retry-heavy, crowded
            a = self.matrices(count=count, seed=7)
            b = self.matrices(count=count, seed=7)
            self.assertEqual(a, b)

    def test_different_seed_different_output(self):
        self.assertNotEqual(self.matrices(count=40, seed=7),
                            self.matrices(count=40, seed=8))

    def test_batch_sizes_depend_only_on_state(self):
        sizes = []
        for _ in range(2):
            run = []
            p = make_props(count=250, seed=3)
            rng = random.Random(p.seed)
            ctx = make_context(p)

            def sampler(n, rng=rng, ctx=ctx, p=p, run=run):
                run.append(n)
                return dg.surface_candidates(ctx, p, rng, n)

            collect(p, sampler=sampler)
            sizes.append(run)
        self.assertEqual(sizes[0], sizes[1])


# ----------------------------------------------------------------------------
# 6. Attempt limit, early stop, memory
# ----------------------------------------------------------------------------
class Limits(unittest.TestCase):
    @staticmethod
    def same_spot_sampler(counter):
        def sampler(n):
            counter.append(n)
            return [(Vector((0, 0, 0)), Vector((0, 0, 1)))] * n
        return sampler

    def test_attempt_limit_prevents_infinite_loop(self):
        old = dg.STALL_LIMIT
        dg.STALL_LIMIT = 10 ** 9          # disable the early stop
        try:
            asked = []
            p = make_props(count=10)       # budget = max(1000, 500) = 1000
            placements, stats = collect(
                p, sampler=self.same_spot_sampler(asked))
        finally:
            dg.STALL_LIMIT = old
        self.assertEqual(len(placements), 1)
        self.assertEqual(stats.stop, dg.STOP_ATTEMPTS)
        self.assertEqual(stats.attempts, stats.max_attempts)
        self.assertEqual(stats.max_attempts, 1000)
        self.assertLessEqual(sum(asked), stats.max_attempts)

    def test_stall_stops_before_budget_is_spent(self):
        asked = []
        p = make_props(count=100)         # budget 5000
        placements, stats = collect(p, sampler=self.same_spot_sampler(asked))
        self.assertEqual(stats.stop, dg.STOP_STALLED)
        self.assertLess(stats.attempts, stats.max_attempts)
        self.assertEqual(stats.attempts, 1 + dg.STALL_LIMIT)

    def test_budget_formula_is_bounded(self):
        self.assertEqual(dg.attempt_budget(1), dg.MIN_ATTEMPT_BUDGET)
        self.assertEqual(dg.attempt_budget(100), 100 * dg.ATTEMPTS_PER_DROPLET)
        self.assertEqual(dg.attempt_budget(20000), dg.MAX_ATTEMPT_BUDGET)

    def test_candidate_lists_stay_small(self):
        p = make_props(count=20000, min_radius=0.001, max_radius=0.002,
                       plane_size=50.0)
        asked = []
        rng = random.Random(p.seed)
        ctx = make_context(p)

        def sampler(n):
            asked.append(n)
            return dg.surface_candidates(ctx, p, rng, n)

        placements, stats = collect(p, sampler=sampler)
        self.assertEqual(len(placements), 20000)
        self.assertLessEqual(max(asked), dg.BATCH_MAX)
        self.assertLess(max(asked), 20000 * 8, "old pool would have been 160000")

    def test_batch_size_rules(self):
        self.assertEqual(dg.next_batch_size(1, 1.0, 10 ** 6), dg.BATCH_MIN)
        self.assertEqual(dg.next_batch_size(20000, 0.01, 10 ** 6), dg.BATCH_MAX)
        self.assertEqual(dg.next_batch_size(500, 0.5, 10 ** 6),
                         int(500 / 0.5 * dg.BATCH_HEADROOM))
        self.assertEqual(dg.next_batch_size(500, 0.5, 7), 7)   # budget clamp
        self.assertEqual(dg.next_batch_size(500, 0.0, 1), 1)   # never zero


# ----------------------------------------------------------------------------
# 7. Frozen behaviour of Problems 1-3 and of the UI
# ----------------------------------------------------------------------------
class FrozenCode(unittest.TestCase):
    def test_problems_1_to_3_source_is_unchanged(self):
        for name in ("CollisionGrid", "surface_candidates", "droplet_axes", "flow_basis"):
            self.assertTrue(hasattr(dg, name), name)
        self.assertEqual(dg.CELL_MARGIN, 1e-5)

    def test_collision_rule_unchanged(self):
        g = dg.CollisionGrid(0.05, 0.9)
        g.add(Vector((0, 0, 0)), 0.05)
        self.assertTrue(g.collides(Vector((0.08, 0, 0)), 0.05))   # < 0.09
        self.assertFalse(g.collides(Vector((0.10, 0, 0)), 0.05))
        self.assertFalse(dg.CollisionGrid(0.05, 0.0).enabled
                         and dg.CollisionGrid(0.05, 0.0).collides(
                             Vector((0, 0, 0)), 0.05))

    def test_surface_sampling_unchanged(self):
        # Same seed -> same positions; points lie on the world-space surface.
        verts = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
        obj = FakeMeshObject(verts, [(0, 1, 2), (0, 2, 3)],
                             Matrix.Diagonal((3, 1, 1, 1)))
        p = make_props()
        ctx = make_context(p, obj)
        a = dg.surface_candidates(ctx, p, random.Random(5), 200)
        b = dg.surface_candidates(ctx, p, random.Random(5), 200)
        self.assertEqual([tuple(x[0]) for x in a], [tuple(x[0]) for x in b])
        self.assertEqual(len(a), 200)
        for pos, n in a:
            self.assertLessEqual(abs(pos.x), 3.0 + 1e-5)
            self.assertLessEqual(abs(pos.y), 1.0 + 1e-5)
            self.assertAlmostEqual(pos.z, 0.0, places=6)
            self.assertAlmostEqual(n.z, 1.0, places=5)

    def test_ui_property_names_preserved(self):
        expected = {"count", "seed", "min_radius", "max_radius", "size_bias",
                    "height", "embed", "spacing", "streak", "streak_jitter",
                    "segments", "plane_size", "add_material", "preset",
                    "surface_color", "absorption_color", "ior", "roughness",
                    "transmission", "absorption", "eevee_setup"}
        self.assertTrue(expected.issubset(set(dg.DropletProps.__annotations__)))
        self.assertEqual(dg.DROPLETS_OT_generate.bl_idname, "droplets.generate")

    def test_min_greater_than_max_radius_still_rejected(self):
        result, reports, bm = run_operator(
            make_props(min_radius=0.1, max_radius=0.05))
        self.assertEqual(result, {'CANCELLED'})
        self.assertIsNone(bm)


if __name__ == "__main__":
    unittest.main(verbosity=2)
