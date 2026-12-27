"""Validation for CollisionGrid in droplet_generator.py.
Run with a Python that has the `bpy` module (pip install bpy==4.5.0 on Python 3.11):
    python test_collision_grid.py
Expects droplet_generator.py next to this file (edit the sys.path line if not).
"""
import sys, math, random, itertools
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))), "main-file"))
try:
    import bpy
    if getattr(bpy, "_is_stub", False):
        raise ImportError("stub bpy")
except (ImportError, ModuleNotFoundError):
    import pytest
    pytest.skip("Requires real Blender bpy module", allow_module_level=True)
from mathutils import Vector
import droplet_generator as dg

def brute(pos, r, pts, s):
    return any((pos - q).length < (r + rq) * s for q, rq in pts)

class OldGrid:   # the original 27-cell code, for comparison only
    def __init__(self, R, s):
        self.cell, self.s, self.g = R * 2.0, s, {}
    def key(self, v):
        c = self.cell; return (int(v.x // c), int(v.y // c), int(v.z // c))
    def add(self, pos, r): self.g.setdefault(self.key(pos), []).append((pos, r))
    def collides(self, pos, r):
        kx, ky, kz = self.key(pos)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for dz in (-1,0,1):
                    for q, rq in self.g.get((kx+dx,ky+dy,kz+dz), ()):
                        if (pos-q).length < (r+rq)*self.s: return True
        return False

SPACINGS = [0.0, 0.01, 0.5, 0.9, 1.0, 1.25, 1.4999, 1.5]
RADII = [(0.01, 0.05), (0.05, 0.05), (0.0001, 0.0001), (0.0001, 0.07), (3.0, 12.0)]

total = {"checks": 0, "new_miss": 0, "old_miss": 0, "false_pos": 0}

def compare(label, grid_cls_pairs, steps):
    pass

# ---------- 1. randomised stress, checked against brute force at every step
def stress(R, rmin, s, seed, n_steps=700, mode="cluster"):
    rng = random.Random(seed)
    new, old = dg.CollisionGrid(R, s), OldGrid(R, s)
    cell = new.cell if new.enabled else R
    pts = []; nm = om = fp = checks = 0
    span = 14 * R  # tight box so collisions are frequent
    for _ in range(n_steps):
        if mode == "lattice":      # sit candidates right on cell boundaries
            q = lambda: rng.randint(-8, 8) * cell + rng.choice([0, 1, -1]) * rng.choice([0, 1e-12, 1e-9, 1e-6]) * cell
            pos = Vector((q(), q(), q()))
        else:
            pos = Vector((rng.uniform(-span, span), rng.uniform(-span, span), rng.uniform(-span, span)))
        r = rng.choice([rmin, R, rng.uniform(rmin, R)])   # extremes + random
        ref = brute(pos, r, pts, s)
        a, b = new.collides(pos, r), old.collides(pos, r)
        checks += 1
        if ref and not a: nm += 1
        if a and not ref: fp += 1
        if ref and not b: om += 1
        if not ref:
            pts.append((pos, r)); new.add(pos, r); old.add(pos, r)
    return checks, nm, om, fp, len(pts)

print("== randomised stress vs brute force ==")
print(f"{'spacing':>8} {'radii':>16} {'checks':>7} {'NEW miss':>9} {'false+':>7} {'OLD miss':>9}")
for s in SPACINGS:
    for rmin, R in RADII:
        c = nm = om = fp = 0
        for seed in range(6):
            for mode in ("cluster", "lattice"):
                a = stress(R, rmin, s, seed, mode=mode)
                c += a[0]; nm += a[1]; om += a[2]; fp += a[3]
        total["checks"] += c; total["new_miss"] += nm; total["old_miss"] += om; total["false_pos"] += fp
        print(f"{s:8.4f} {str((rmin,R)):>16} {c:7d} {nm:9d} {fp:7d} {om:9d}")

# ---------- 2. deterministic boundary / axis / size-pair tests
print("\n== deterministic boundary tests ==")
fails = 0; ntests = 0
dirs = {"X": Vector((1,0,0)), "Y": Vector((0,1,0)), "Z": Vector((0,0,1)),
        "-X": Vector((-1,0,0)), "-Y": Vector((0,-1,0)), "-Z": Vector((0,0,-1)),
        "diag": Vector((1,1,1)).normalized(), "-diag": Vector((-1,-1,-1)).normalized()}
for s in [0.5, 0.9, 1.0, 1.5]:
    for rmin, R in [(0.0001, 0.07), (0.01, 0.05), (3.0, 12.0)]:
        for (r1, r2, tag) in [(R, R, "big-big"), (rmin, rmin, "small-small"), (R, rmin, "big-small"), (rmin, R, "small-big")]:
            for dn, d in dirs.items():
                for frac in (1 - 1e-9, 1 - 1e-6, 0.999, 0.5, 1.0 + 1e-9, 1.01):   # <1 collides, >=1 must not
                    g = dg.CollisionGrid(R, s)
                    cell = g.cell if g.enabled else R
                    # existing droplet sits just past a cell boundary on every axis
                    base = Vector((3 * cell + 1e-12 * cell, -2 * cell + 1e-12 * cell, 5 * cell + 1e-12 * cell))
                    dist = (r1 + r2) * s * frac
                    cand = base + d * dist
                    pts = [(base, r1)]; g.add(base, r1)
                    ref = brute(cand, r2, pts, s)
                    got = g.collides(cand, r2)
                    ntests += 1
                    if ref != got:
                        fails += 1
                        print("MISMATCH", s, (rmin, R), tag, dn, frac, "ref", ref, "grid", got)
print(f"{ntests} boundary cases, {fails} mismatches")

# ---------- 3. reach / cell table
print("\n== derived grid parameters ==")
for s in SPACINGS:
    g = dg.CollisionGrid(0.05, s)
    if g.enabled:
        print(f"spacing {s:6.4f}: max_dist {g.max_dist:.5f}  reach {g.reach}  cell {g.cell:.5f}  lookups/query {(2*g.reach+1)**3}")
    else:
        print(f"spacing {s:6.4f}: collision test skipped (no pair can collide)")

print("\nTOTAL stress checks:", total["checks"], "| new misses:", total["new_miss"],
      "| false positives:", total["false_pos"], "| OLD misses:", total["old_miss"])



print("== reproduce the earlier failing case: spacing 1.4999, radii (0.0001, 0.07) ==")
for m in (1e-9, 1e-7, 1e-6, 1e-5):
    dg.CELL_MARGIN = m
    nm = 0
    for seed in range(6):
        for mode in ("cluster", "lattice"):
            nm += stress(0.07, 0.0001, 1.4999, seed, mode=mode)[1]
    print(f"CELL_MARGIN {m:g}: new misses = {nm}")

print("\n== axis-aligned worst case (existing droplet just past a cell boundary, candidate straight along an axis) ==")
rng = random.Random(11)
axes = [Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))]
for m in (1e-9, 1e-7, 1e-5):
    dg.CELL_MARGIN = m
    n = miss = 0
    for s in (0.5, 0.9, 1.0, 1.25, 1.4999, 1.5):
        for R in (0.0001, 0.05, 0.07, 12.0):
            for _ in range(3000):
                g = dg.CollisionGrid(R, s); c = g.cell
                k = rng.randint(-30, 30)
                base = Vector([k * c + rng.choice([0.0, 1e-9, 1e-7, 1e-6]) * c * rng.random() for _ in range(3)])
                ax = rng.choice(axes) * rng.choice([-1, 1])
                delta = rng.choice([-3e-7, -1.5e-7, -6e-8, 0.0, 6e-8, 1.5e-7, 3e-7, 6e-7])
                cand = base + ax * (2 * R * s * (1 + delta))
                g.add(base, R); n += 1
                if brute(cand, R, [(base, R)], s) and not g.collides(cand, R):
                    miss += 1
    print(f"CELL_MARGIN {m:g}: {n} cases, {miss} missed collisions")
dg.CELL_MARGIN = 1e-5

import os; os._exit(0)
