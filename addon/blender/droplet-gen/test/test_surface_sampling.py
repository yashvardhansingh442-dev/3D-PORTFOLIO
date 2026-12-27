"""Validation for surface sampling in droplet_generator.py.

Needs a Python that has the `bpy` module (e.g. Python 3.11 + `pip install bpy==4.5.0 numpy`).
Run it next to droplet_generator.py:

    python test_surface_sampling.py

It samples points on transformed meshes with the NEW sampler (the add-on's
surface_candidates) and with the OLD one (local-space areas, copied below for
comparison only), then checks that:
  * the chance of picking a triangle is proportional to its WORLD-space area,
  * zero-area triangles are never picked,
  * every sample lies on the transformed triangle it came from,
  * every normal is unit length, perpendicular to that triangle and (for the
    convex cube cases) points outward.
Exit code is 0 when the new sampler passes everything.
"""
import itertools
import math
import os
import random
import sys
import types

try:
    import bpy
    if getattr(bpy, "_is_stub", False):
        raise ImportError("stub bpy")
except (ImportError, ModuleNotFoundError):
    import pytest
    pytest.skip("Requires real Blender bpy module", allow_module_level=True)
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main-file"))
import droplet_generator as dg  # noqa: E402

N = 80000
TOL_SURFACE = 1e-3     # world units; coordinates are float32
TOL_BARY = 1e-3
Z_LIMIT = 4.5


# ---------------------------------------------------------------------------
# OLD sampler (local-space areas) - kept only to show the difference
# ---------------------------------------------------------------------------
def old_surface_candidates(context, props, rng, n):
    obj = context.active_object
    out = []
    dgraph = context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dgraph)
    me = ev.to_mesh()
    try:
        me.calc_loop_triangles()
        tris = list(me.loop_triangles)
        cum = list(itertools.accumulate(t.area for t in tris))
        mw = obj.matrix_world
        nmat = mw.to_3x3().inverted_safe().transposed()
        verts = me.vertices
        for t in rng.choices(tris, cum_weights=cum, k=n):
            a, b, c = (verts[i].co for i in t.vertices)
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1.0:
                r1, r2 = 1.0 - r1, 1.0 - r2
            p = a + r1 * (b - a) + r2 * (c - a)
            out.append((mw @ p, (nmat @ t.normal).normalized()))
    finally:
        ev.to_mesh_clear()
    return out


# ---------------------------------------------------------------------------
# Scene helpers
# ---------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def activate(obj):
    bpy.context.view_layer.update()          # make a freshly linked object visible
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def make_cube(scale=(1, 1, 1), rot=(0, 0, 0), mesh_rot=None):
    clear_scene()
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.active_object
    if mesh_rot is not None:  # rotation baked into the mesh -> shear in world space
        obj.data.transform(Euler(mesh_rot).to_matrix().to_4x4())
    obj.scale = scale
    obj.rotation_euler = rot
    activate(obj)
    return obj


def add_modifiers(obj, kind):
    if kind == "subsurf":
        m = obj.modifiers.new("sub", 'SUBSURF')
        m.levels = 2
        m.render_levels = 2
    elif kind == "array":
        m = obj.modifiers.new("arr", 'ARRAY')
        m.count = 3
        m.relative_offset_displace = (1.6, 0.0, 0.0)
    activate(obj)
    return obj


def make_mixed_mesh(scale=(3, 1, 0.2), rot=(0.3, 0.2, 0.5)):
    """Triangles with very different areas/orientations plus degenerate ones."""
    clear_scene()
    tris = [
        [(0, 0, 0), (10, 0, 0), (0, 20, 0)],               # big, XY plane
        [(20, 0, 0), (26, 0, 0), (20, 0, 10)],             # medium, XZ plane
        [(40, 0, 0), (40, 8, 0), (40, 0, 2)],              # small, YZ plane
        [(60, 0, 0), (60.5, 0, 0), (60, 0.5, 0)],          # tiny, XY plane
        [(70, 0, 0), (71, 0, 0), (70, 0.00002, 0)],        # valid sliver
        [(80, 0, 0), (81, 0, 0), (82, 0, 0)],              # collinear (area 0)
        [(90, 0, 0), (90, 0, 0), (90, 0, 0)],              # three coincident verts (area 0)
    ]
    verts, faces = [], []
    for t in tris:
        faces.append(tuple(range(len(verts), len(verts) + 3)))
        verts.extend(t)
    me = bpy.data.meshes.new("mixed")
    me.from_pydata(verts, [], faces)
    me.update()
    obj = bpy.data.objects.new("mixed", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.scale = scale
    obj.rotation_euler = rot
    activate(obj)
    return obj


# ---------------------------------------------------------------------------
# Independent reference (numpy, not the add-on's code path)
# ---------------------------------------------------------------------------
def reference_triangles(obj):
    """Independent numpy reference built from the evaluated mesh (modifiers included)."""
    dgraph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dgraph)
    me = ev.to_mesh()
    try:
        me.calc_loop_triangles()
        mw = np.array([list(r) for r in obj.matrix_world])
        co = np.array([[v.co.x, v.co.y, v.co.z, 1.0] for v in me.vertices])
        world = (mw @ co.T).T[:, :3]
        idx = np.array([list(t.vertices) for t in me.loop_triangles])
    finally:
        ev.to_mesh_clear()
    corners = world[idx]                                   # (K, 3, 3)
    e1 = corners[:, 1] - corners[:, 0]
    e2 = corners[:, 2] - corners[:, 0]
    nvec = np.cross(e1, e2)
    area = 0.5 * np.linalg.norm(nvec, axis=1)
    return corners, e1, e2, nvec, area


def assign_triangles(P, corners, e1, e2, nvec):
    """For every sample find the triangle it lies on (inside + smallest plane distance)."""
    K = len(corners)
    best = np.full(len(P), -1)
    best_dist = np.full(len(P), np.inf)
    for k in range(K):
        nn = float(nvec[k] @ nvec[k])
        if nn < 1e-18:
            continue
        d = P - corners[k, 0]
        b1 = (np.cross(d, e2[k]) @ nvec[k]) / nn
        b2 = (np.cross(e1[k], d) @ nvec[k]) / nn
        dist = np.abs(d @ nvec[k]) / math.sqrt(nn)
        inside = (b1 >= -TOL_BARY) & (b2 >= -TOL_BARY) & (b1 + b2 <= 1 + TOL_BARY)
        score = np.where(inside, dist, np.inf)
        better = score < best_dist
        best[better] = k
        best_dist[better] = score[better]
    return best, best_dist


class WeightSpy:
    """Stands in for `itertools` inside droplet_generator to record the triangle weights."""
    def __init__(self):
        self.weights = None
        self.itertools = types.SimpleNamespace(accumulate=self._accumulate)

    def _accumulate(self, iterable, *args, **kwargs):
        self.weights = list(iterable)
        return itertools.accumulate(self.weights, *args, **kwargs)


def analyse(obj, sampler, convex=False):
    props = bpy.context.scene.droplet_props
    rng = random.Random(2024)
    spy = WeightSpy()
    real_itertools = dg.itertools
    if sampler is dg.surface_candidates:
        dg.itertools = spy.itertools
    try:
        samples = sampler(bpy.context, props, rng, N)
    finally:
        dg.itertools = real_itertools
    P = np.array([list(p) for p, _ in samples])
    Nrm = np.array([list(n) for _, n in samples])
    corners, e1, e2, nvec, area = reference_triangles(obj)
    best, dist = assign_triangles(P, corners, e1, e2, nvec)

    total = area.sum()
    prob = area / total

    # (a) the weights the add-on built vs the independent world-space areas
    weight_err = float("nan")
    if spy.weights is not None:
        w = np.array(spy.weights)
        if len(w) != len(area):
            weight_err = float("inf")
        else:
            big = area > 1e-6 * area.max()
            weight_err = float(np.abs(w[big] / area[big] - 1.0).max())
            if np.abs(w[~big]).max(initial=0.0) > 1e-4 * area.max():
                weight_err = float("inf")
    n_s = len(P)
    unassigned = int((best < 0).sum())
    off_surface = int((dist > TOL_SURFACE).sum())
    counts = np.bincount(best[best >= 0], minlength=len(area))

    max_z, count_fail = 0.0, 0
    for k in range(len(area)):
        exp = n_s * prob[k]
        if prob[k] == 0.0:
            if counts[k] > 0:
                count_fail += 1                     # degenerate triangle was used
        elif exp >= 5:
            z = abs(counts[k] - exp) / math.sqrt(exp * (1 - prob[k]))
            max_z = max(max_z, z)
        elif counts[k] > exp + 6 * math.sqrt(exp) + 6:
            count_fail += 1                         # tiny triangle grossly over-sampled

    # (b) overall goodness of fit: chi-square, normal (Wilson-Hilferty) approximation
    live = prob > 0
    exp_all = n_s * prob[live]
    chi2 = float((((counts[live] - exp_all) ** 2) / exp_all).sum())
    df = int(live.sum()) - 1
    chi_z = 0.0
    if df > 0:
        chi_z = ((chi2 / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))

    ok = best >= 0
    kk = best[ok]
    nlen_err = np.abs(np.linalg.norm(Nrm[ok], axis=1) - 1.0).max()
    nn_unit = nvec[kk] / np.linalg.norm(nvec[kk], axis=1, keepdims=True)
    perp_err = np.abs(np.einsum("ij,ij->i", Nrm[ok], nn_unit))     # |n . face_normal| should be 1
    bad_normals = int((np.abs(perp_err - 1.0) > 1e-3).sum())
    bad_outward = 0
    if convex:
        centre = np.array(obj.matrix_world.translation)
        bad_outward = int((np.einsum("ij,ij->i", Nrm[ok], P[ok] - centre) <= 0).sum())

    weights_ok = (spy.weights is None) or weight_err < 1e-4
    passed = (weights_ok and chi_z < 3.5 and max_z < Z_LIMIT and count_fail == 0 and unassigned == 0
              and off_surface == 0 and nlen_err < 1e-4 and bad_normals == 0
              and bad_outward == 0)
    return dict(weight_err=weight_err, chi_z=chi_z, max_z=max_z, count_fail=count_fail, off=off_surface + unassigned,
                bad_normals=bad_normals + bad_outward, passed=passed,
                prob=prob, counts=counts / n_s)


# ---------------------------------------------------------------------------
def main():
    dg.register()
    scenarios = [
        ("scale (1,1,1)",                       lambda: make_cube((1, 1, 1)), True),
        ("scale (2,1,1)",                       lambda: make_cube((2, 1, 1)), True),
        ("scale (1,3,0.5)",                     lambda: make_cube((1, 3, 0.5)), True),
        ("scale (2,1,0.5)",                     lambda: make_cube((2, 1, 0.5)), True),
        ("rotated + scale (2,1,0.5)",           lambda: make_cube((2, 1, 0.5), rot=(0.7, 0.4, 1.1)), True),
        ("rotated mesh + scale (shear)",        lambda: make_cube((2, 1, 0.5), rot=(0.3, -0.5, 0.9), mesh_rot=(0.6, 0.9, 0.2)), True),
        ("negative scale (-2,1,0.5)",           lambda: make_cube((-2, 1, 0.5), rot=(0.2, 0.1, 0.4)), True),
        ("mixed areas + degenerate tris",       lambda: make_mixed_mesh(), False),
        ("subsurf modifier + rot + scale",      lambda: add_modifiers(make_cube((2, 1, 0.5), rot=(0.5, 0.3, 0.8)), "subsurf"), True),
        ("array modifier + scale (1,3,0.5)",    lambda: add_modifiers(make_cube((1, 3, 0.5)), "array"), False),
    ]
    all_new_pass = True
    print(f"{'scenario':<34}{'sampler':<8}{'weight err':>11}{'chi2 z':>8}{'max |z|':>9}{'off-surf':>9}{'bad nrm':>8}  result")
    details = {}
    for name, build, convex in scenarios:
        obj = build()
        for label, fn in (("NEW", dg.surface_candidates), ("OLD", old_surface_candidates)):
            r = analyse(obj, fn, convex)
            if label == "NEW":
                all_new_pass &= r["passed"]
                details[name] = r
            werr = "-" if label == "OLD" else f"{r['weight_err']:.1e}"
            print(f"{name:<34}{label:<8}{werr:>11}{r['chi_z']:8.2f}{r['max_z']:9.2f}{r['off']:9d}{r['bad_normals']:8d}  "
                  f"{'PASS' if r['passed'] else 'FAIL'}")

    # per-triangle view of the hardest case
    r = details["mixed areas + degenerate tris"]
    print("\nmixed mesh, per triangle (expected = world-area share, observed = share of samples):")
    for k, (pe, po) in enumerate(zip(r["prob"], r["counts"])):
        print(f"  tri {k}: expected {pe:10.6f}   observed {po:10.6f}")

    # unchanged behaviour for uniform transforms: same seed -> same points
    print("\nregression: NEW vs OLD with the same seed on uniformly scaled cubes")
    for sc in ((1, 1, 1), (2, 2, 2)):
        make_cube(sc)
        a = dg.surface_candidates(bpy.context, bpy.context.scene.droplet_props, random.Random(5), 5000)
        b = old_surface_candidates(bpy.context, bpy.context.scene.droplet_props, random.Random(5), 5000)
        same = sum((p - q).length < 1e-5 for (p, _), (q, _) in zip(a, b))
        print(f"  scale {sc}: {same}/{len(a)} identical points")

    # operator smoke test on a non-uniformly scaled object
    make_cube((2, 1, 0.5))
    p = bpy.context.scene.droplet_props
    p.count, p.min_radius, p.max_radius = 25, 0.02, 0.06
    result = bpy.ops.droplets.generate()
    print("\noperator on scale (2,1,0.5) cube:", result, "| droplet verts:", len(bpy.data.objects["Droplets"].data.vertices))

    print("\nNEW sampler overall:", "PASS" if all_new_pass else "FAIL")
    sys.stdout.flush()
    os._exit(0 if all_new_pass else 1)


if __name__ == "__main__":
    main()
