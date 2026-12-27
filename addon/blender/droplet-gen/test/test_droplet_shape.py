"""Validation for droplet SHAPE in droplet_generator.py.

Plain Python + numpy; no Blender needed. Works both under pytest and directly:

    pytest test/test_droplet_shape.py
    python test/test_droplet_shape.py
"""
import math
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in ("stubs", "validation", "main-file"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import _stubs as S  # noqa: E402
import blender_stubs as bs  # noqa: E402

mod = bs.load(os.path.join(ROOT, "main-file", "droplet_generator.py"), "dg_shape_test")


def generate(active_object=None, **over):
    """Run the real operator; return (props, per-droplet vertex arrays, u, v)."""
    built = []

    p = S.default_props(mod, main_enable=True, micro_enable=False,
                          moisture_enable=False, haze_enable=False,
                          add_material=False, conform_surface=False, **over)
    op = mod.DROPLETS_OT_generate()
    op.report = lambda *a: None
    real_mb = mod.MeshBuffer
    real_rtc = mod.resolve_target_count
    real_iter = mod.iter_build_droplets

    class RecordingMB(real_mb):
        def to_mesh(self, me, smooth=True):
            co = self._build_np()[0]
            built.append(np.array(co, dtype=np.float64))
            return super().to_mesh(me, smooth=smooth)

    recs_box = []
    def spy_iter(bm, sample, rng, props, stats, records=None, conform=None, **kw):
        recs = [] if records is None else records
        recs_box.append(recs)
        return real_iter(bm, sample, rng, props, stats, records=recs, conform=conform, **kw)

    if "count" in over:
        def fixed_rtc(sampler, props):
            if sampler is not None and sampler.total_area <= 0.0:
                return 0, 0.0
            area = sampler.total_area if sampler is not None else float(props.plane_size) ** 2
            props.diag_surface_area = max(0.0, float(area))
            props.diag_target_count = int(props.count)
            return int(props.count), area
        mod.resolve_target_count = fixed_rtc

    mod.MeshBuffer = RecordingMB
    mod.iter_build_droplets = spy_iter
    try:
        res = op.execute(S.make_context(p, active_object))
    finally:
        mod.MeshBuffer = real_mb
        mod.resolve_target_count = real_rtc
        mod.iter_build_droplets = real_iter
    assert res == {'FINISHED'}, (res, getattr(op, "reports", None))
    V = built[-1]
    drops = [V[r.first:r.first + r.count] for r in recs_box[-1]]
    return p, drops, p.segments, max(4, p.segments // 2)


def measure(P, u=None, v=None):
    """Centre, semi-axes and axis directions of one droplet from its vertices."""
    nv = len(P) - 2
    # nv = u_i * (v_i - 1) where v_i = max(4, u_i // 2)
    u_i, v_i = u, v
    if u_i is None or nv != u_i * (v_i - 1):
        for cand_u in range(4, 129):
            cand_v = max(4, cand_u // 2)
            if cand_u * (cand_v - 1) == nv:
                u_i, v_i = cand_u, cand_v
                break
    j = v_i // 2
    ring = lambda i: P[1 + (j - 1) * u_i + (i % u_i)]
    centre = (P[0] + P[-1]) / 2
    ez, ex, ey = P[0] - P[-1], ring(0) - ring(u_i // 2), ring(u_i // 4) - ring(3 * u_i // 4)
    axes = np.array([np.linalg.norm(ex), np.linalg.norm(ey), np.linalg.norm(ez)]) / 2
    dirs = np.array([ex, ey, ez]) / (2 * axes[:, None])
    return centre, axes, dirs


def all_axes(drops, u, v):
    return np.array([measure(P, u, v)[1] for P in drops])


def test_defaults_and_organic_stagnant_bounds():
    for seg in (16, 32):
        p, drops, u, v = generate(count=200, segments=seg)
        assert len(drops) == 200, f"segments {seg}: expected 200 droplets, got {len(drops)}"
        A = all_axes(drops, u, v)
        spread = (A.max(1) - A.min(1)) / A.max(1)
        # Organic stagnant beads have bounded axis jitter (0.88..1.12) and harmonics
        assert spread.max() < 0.35, f"segments {seg}: excessive spread {spread.max():.4f}"
        assert A.min() >= p.min_radius * 0.70 and A.max() <= p.max_radius * 1.35, (
            f"segments {seg}: radii out of expected organic bounds [{A.min()}, {A.max()}]"
        )
    assert mod.DropletProps.__annotations__["height"][1]["default"] == 1.0
    assert mod.DropletProps.__annotations__["streak"][1]["default"] == 1.0


def test_target_transform_does_not_distort_droplets():
    cases = {
        "uniform":       S.trs(scale=(1, 1, 1)),
        "non-uniform":   S.trs(scale=(2, 1, 0.5)),
        "rotated+scale": S.trs(scale=(2, 1, 0.5), rot=(0.7, 0.4, 1.1), loc=(3, -2, 1)),
        "negative":      S.trs(scale=(-2, 1, 0.5), rot=(0.2, 0.1, 0.4)),
    }
    for name, mw in cases.items():
        obj = S.MeshObject([tuple(c) for c in S.CUBE_V], S.cube_faces(), mw)
        p, drops, u, v = generate(obj, count=120, min_radius=0.01, max_radius=0.04)
        assert len(drops) > 20, f"{name}: too few droplets placed ({len(drops)})"
        A = all_axes(drops, u, v)
        spread = ((A.max(1) - A.min(1)) / A.max(1)).max()
        assert spread < 0.35, f"{name}: droplets distorted by target transform (spread {spread:.4f})"

        M = np.array(mw.m, dtype=np.float64)[:3, :3]
        N = np.linalg.inv(M).T
        cube_n = np.array([s * np.eye(3)[a] for a in range(3) for s in (-1, 1)])
        wn = cube_n @ N.T
        wn /= np.linalg.norm(wn, axis=1, keepdims=True)
        worst_orth, worst_axis = 0.0, 1.0
        for P in drops:
            _c, _ax, dirs = measure(P, u, v)
            G = dirs @ dirs.T
            worst_orth = max(worst_orth, np.abs(G - np.eye(3)).max())
            worst_axis = min(worst_axis, np.abs(wn @ dirs[2]).max())
        assert worst_orth < 0.40, f"{name}: droplet axes excessively sheared, {worst_orth:.2e}"
        assert worst_axis > 0.94, f"{name}: pole axis not aligned to surface normal ({worst_axis:.4f})"

    # plane target (no active mesh): pole axis is +Z
    _p, drops, u, v = generate(count=60)
    _, _, dirs = measure(drops[0], u, v)
    assert dirs[2][2] > 0.94, f"plane: pole axis should be near +Z ({dirs[2][2]:.4f})"


def test_extreme_settings_within_shape_limits():
    heights = [0.1, 0.3, mod.HEIGHT_MIN, 0.6, 0.8, 1.0, mod.HEIGHT_MAX, 1.5, 3.0]
    streaks = [1.0, 1.5, 2.0, mod.MAX_ASPECT, 4.0, 10.0]
    for h in heights:
        for st in streaks:
            for bias in (1.0, 6.0):
                p, drops, u, v = generate(
                    count=40, seed=1, height=h, streak=st,
                    size_bias=bias, streak_jitter=3.14,
                    min_radius=0.0001, max_radius=0.07,
                )
                A = all_axes(drops, u, v)
                assert np.isfinite(A).all(), f"h={h} streak={st}: non-finite axis"
                assert (A > 0).all(), f"h={h} streak={st}: zero-size axis"
                ratio = (A.max(1) / A.min(1)).max()
                assert ratio <= mod.MAX_ASPECT * 1.5, (
                    f"h={h} streak={st}: aspect {ratio:.2f}"
                )

    for r in (0.0001, 0.01, 0.07):
        for u_ in (0.0, 0.5, 0.999999):
            for h in (-1.0, 0.0, 0.1, 0.5, 1.0, 1.25, 9.0):
                for st in (0.2, 1.0, 2.0, 3.0, 50.0):
                    ax = mod.droplet_axes(r, 0.07, h, st, u_)
                    assert all(a > 0 and math.isfinite(a) for a in ax), f"droplet_axes zero/NaN {ax}"
                    assert max(ax) / min(ax) <= mod.MAX_ASPECT + 1e-9, f"droplet_axes aspect {ax}"
    assert mod.droplet_axes(0.03, 0.05, 1.0, 1.0, 0.77) == (0.03, 0.03, 0.03)

    p, drops, u, v = generate(count=200, streak=2.0, size_bias=1.0, max_radius=0.05)
    A = all_axes(drops, u, v)
    assert A[:, 0].max() / A[:, 1].max() > 1.3, "streak=2 no longer stretches droplets"


def test_properties_and_placement_preserved():
    ann = mod.DropletProps.__annotations__
    for name in ("count", "seed", "min_radius", "max_radius", "size_bias", "height", "embed",
                 "spacing", "streak", "streak_jitter", "segments", "plane_size", "add_material",
                 "preset", "surface_color", "absorption_color", "ior", "roughness",
                 "transmission", "absorption", "eevee_setup"):
        assert name in ann, f"property {name} missing"
    assert ann["height"][1]["min"] == mod.HEIGHT_MIN
    assert ann["height"][1]["max"] == mod.HEIGHT_MAX

    # embed=1 with streak=1.0 puts every centre near the sampled surface point,
    # independent of height (shape-aware collision only changes when streak > 1).
    obj = S.MeshObject([tuple(c) for c in S.CUBE_V], S.cube_faces(), S.trs((2, 1, .5), (.3, .2, .5)))
    ref = None
    for h in (1.0, 0.6, 0.5, 1.25):
        _p, drops, u, v = generate(obj, count=100, embed=1.0, height=h, streak=1.0)
        C = np.array([measure(P, u, v)[0] for P in drops])
        if ref is None:
            ref = C
        assert C.shape == ref.shape and np.allclose(C, ref, atol=1e-3), (
            f"height={h} changed droplet placement"
        )

    # no overlap violations for round droplets
    _p, drops, u, v = generate(count=300, spacing=1.0, size_bias=1.0, seed=3)
    C = np.array([measure(P, u, v)[0] for P in drops])
    R = all_axes(drops, u, v)[:, 0]
    D = np.linalg.norm(C[:, None] - C[None], axis=2) - (R[:, None] + R[None]) * 1.0
    np.fill_diagonal(D, 1)
    assert D.min() > -0.02, f"overlap with spacing=1: {D.min():.2e}"


if __name__ == "__main__":
    test_defaults_and_organic_stagnant_bounds()
    test_target_transform_does_not_distort_droplets()
    test_extreme_settings_within_shape_limits()
    test_properties_and_placement_preserved()
    print("ALL SHAPE TESTS PASSED")
