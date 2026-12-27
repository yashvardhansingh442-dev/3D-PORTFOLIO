"""Test support for Chunk 3: fake evaluated-mesh objects built on blender_stubs.

Not production code.  Mimics the parts of bpy the sampler touches:
context.evaluated_depsgraph_get(), obj.evaluated_get(dg), ev.to_mesh(),
ev.to_mesh_clear(), mesh.calc_loop_triangles(), mesh.loop_triangles,
mesh.vertices, ev.matrix_world.  After to_mesh_clear() the mesh raises on use,
like Blender's freed mesh.
"""
import math
import blender_stubs as bs
from blender_stubs import Vector


class M3(bs.Matrix):
    def inverted_safe(self):
        m = self.m
        a, b, c = m[0]; d, e, f = m[1]; g, h, i = m[2]
        det = a*(e*i-f*h) - b*(d*i-f*g) + c*(d*h-e*g)
        if abs(det) < 1e-12:
            return M3([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        inv = [[e*i-f*h, c*h-b*i, b*f-c*e],
               [f*g-d*i, a*i-c*g, c*d-a*f],
               [d*h-e*g, b*g-a*h, a*e-b*d]]
        return M3([[x / det for x in row] for row in inv])


class M4(bs.Matrix):
    def to_3x3(self):
        return M3([row[:3] for row in self.m[:3]])
    def __iter__(self):
        return iter(self.m)


def make_matrix(scale=(1, 1, 1), rot_z=0.0, loc=(0, 0, 0)):
    c, s = math.cos(rot_z), math.sin(rot_z)
    R = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    rows = [[R[i][j] * scale[j] for j in range(3)] + [loc[i]]
            for i in range(3)]
    rows.append([0, 0, 0, 1])
    return M4(rows)


class FakeTri:
    def __init__(self, verts, normal):
        self.vertices, self.normal = verts, Vector(normal)


class FakeMesh:
    def __init__(self, verts, tris):
        self._verts = bs._PropList([type("V", (), {"co": Vector(v)})() for v in verts])
        self._tris = bs._PropList([FakeTri(t, local_normal(verts, t)) for t in tris])
        self.valid = True
        self.calc_calls = 0
    def _chk(self):
        if not self.valid:
            raise ReferenceError("mesh used after to_mesh_clear")
    @property
    def vertices(self): self._chk(); return self._verts
    @property
    def loop_triangles(self): self._chk(); return self._tris
    def calc_loop_triangles(self): self._chk(); self.calc_calls += 1


def local_normal(verts, t):
    try:
        a, b, c = (Vector(verts[i]) for i in t)
    except IndexError:      # bad index: fail later, inside the sampler
        return Vector((0, 0, 1))
    n = (b - a).cross(c - a)
    return n.normalized() if n.length > 0 else Vector((0, 0, 1))


class FakeEval:
    def __init__(self, obj): self.obj, self.mesh = obj, None
    @property
    def matrix_world(self): return self.obj.matrix_world
    def to_mesh(self):
        self.obj.to_mesh_calls += 1
        self.mesh = FakeMesh(self.obj.verts, self.obj.tris)
        return self.mesh
    def to_mesh_clear(self):
        self.obj.clear_calls += 1
        self.mesh.valid = False


class FakeObject:
    type = "MESH"
    def __init__(self, verts, tris, matrix=None, fail_after_verts=False):
        self.verts, self.tris = verts, tris
        self.matrix_world = matrix or make_matrix()
        self.to_mesh_calls = self.clear_calls = 0
        self.evals = []
    def evaluated_get(self, dg):
        ev = FakeEval(self); self.evals.append(ev); return ev


class FakeContext:
    def __init__(self, obj):
        self.active_object = obj
        self.dg_calls = 0
    def evaluated_depsgraph_get(self):
        self.dg_calls += 1
        return object()


def quad(x0=0.0, y0=0.0, size=1.0, z=0.0):
    v = [(x0, y0, z), (x0 + size, y0, z), (x0 + size, y0 + size, z),
         (x0, y0 + size, z)]
    return v, [(0, 1, 2), (0, 2, 3)]


def merge(*parts):
    verts, tris = [], []
    for v, t in parts:
        base = len(verts)
        verts += v
        tris += [tuple(i + base for i in tri) for tri in t]
    return verts, tris
