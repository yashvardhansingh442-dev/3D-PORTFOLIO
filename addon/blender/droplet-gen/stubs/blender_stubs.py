"""Minimal stand-ins for bpy, bmesh and mathutils so the add-on can be
imported and exercised outside Blender.

Only what droplet_generator.py touches is implemented.  mathutils.Vector
rounds its components to float32 like the real one, because CollisionGrid's
margin exists precisely for that behaviour.
"""
import importlib.util
import math
import os
import struct
import sys
import types


def _f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


class Vector:
    __slots__ = ("x", "y", "z")

    def __init__(self, seq=(0.0, 0.0, 0.0)):
        x, y, z = seq
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __len__(self):
        return 3

    def __iter__(self):
        return iter((self.x, self.y, self.z))

    def __getitem__(self, i):
        return (self.x, self.y, self.z)[i]

    def __add__(self, o):
        return Vector((self.x + o.x, self.y + o.y, self.z + o.z))

    def __sub__(self, o):
        return Vector((self.x - o.x, self.y - o.y, self.z - o.z))

    def __mul__(self, k):
        return Vector((self.x * k, self.y * k, self.z * k))

    __rmul__ = __mul__

    def __truediv__(self, k):
        return Vector((self.x / k, self.y / k, self.z / k))

    def __neg__(self):
        return Vector((-self.x, -self.y, -self.z))

    def __repr__(self):
        return f"Vector(({self.x:.6g}, {self.y:.6g}, {self.z:.6g}))"

    @property
    def length(self):
        return math.sqrt(self.x ** 2 + self.y ** 2 + self.z ** 2)

    def dot(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z

    def cross(self, o):
        return Vector((self.y * o.z - self.z * o.y,
                       self.z * o.x - self.x * o.z,
                       self.x * o.y - self.y * o.x))

    def normalize(self):
        ln = self.length
        if ln > 0:
            self.x, self.y, self.z = (self.x / ln, self.y / ln,
                                      self.z / ln)

    def normalized(self):
        v = Vector(self)
        v.normalize()
        return v

    def __matmul__(self, o):  # pragma: no cover - Vector @ Vector unused
        raise TypeError


class Matrix:
    def __init__(self, rows):
        self.m = [list(map(float, r)) for r in rows]

    @property
    def rows(self):
        return self.m

    @staticmethod
    def Diagonal(d):
        n = len(d)
        return Matrix([[d[i] if i == j else 0.0 for j in range(n)]
                       for i in range(n)])

    @staticmethod
    def Translation(v):
        m = Matrix.Diagonal((1.0, 1.0, 1.0, 1.0))
        m.rows[0][3], m.rows[1][3], m.rows[2][3] = v.x, v.y, v.z
        return m

    @property
    def translation(self):
        return Vector((self.rows[0][3], self.rows[1][3], self.rows[2][3]))

    def copy(self):
        return Matrix([list(r) for r in self.rows])

    def transposed(self):
        return Matrix(list(map(list, zip(*self.rows))))

    def to_4x4(self):
        m = Matrix.Diagonal((1.0, 1.0, 1.0, 1.0))
        for i, r in enumerate(self.rows):
            for j, v in enumerate(r):
                m.rows[i][j] = v
        return m

    def to_3x3(self):
        return Matrix([r[:3] for r in self.rows[:3]])

    def determinant(self):
        a = self.rows
        return (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1])
                - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
                + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))

    def inverted_safe(self):
        a = self.rows
        det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1])
               - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
               + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
        if abs(det) < 1e-12:
            return Matrix.Diagonal((1.0, 1.0, 1.0))
        c = [[0.0] * 3 for _ in range(3)]
        for i in range(3):
            for j in range(3):
                mi = [[a[r][s] for s in range(3) if s != j]
                      for r in range(3) if r != i]
                c[j][i] = ((-1) ** (i + j)) * (mi[0][0] * mi[1][1]
                                               - mi[0][1] * mi[1][0]) / det
        return Matrix(c)

    def __matmul__(self, o):
        if isinstance(o, Vector):
            n = len(self.rows)
            v = [o.x, o.y, o.z] + ([1.0] if n == 4 else [])
            r = [sum(self.rows[i][k] * v[k] for k in range(n))
                 for i in range(n)]
            return Vector(r[:3])
        return Matrix([[sum(self.rows[i][k] * o.rows[k][j]
                            for k in range(len(o.rows)))
                        for j in range(len(o.rows[0]))]
                       for i in range(len(self.rows))])

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, idx):
        return self.rows[idx]

    def __len__(self):
        return 3

    def __iter__(self):
        return iter(self.rows)


class Quaternion:
    def __init__(self, axis, angle=None):
        if angle is None:
            # Allow Quaternion((w, x, y, z))
            self.w, self.x, self.y, self.z = map(float, axis)
        else:
            a = axis.normalized()
            s = math.sin(angle / 2.0)
            self.w, self.x, self.y, self.z = (math.cos(angle / 2.0),
                                              a.x * s, a.y * s, a.z * s)

    def __matmul__(self, v):
        qv = Vector((self.x, self.y, self.z))
        t = qv.cross(v) * 2.0
        return v + t * self.w + qv.cross(t)


class Euler:
    def __init__(self, angles=(0.0, 0.0, 0.0), order="XYZ"):
        self.x, self.y, self.z = map(float, angles)
        self.order = order

    def to_matrix(self):
        cx, sx = math.cos(self.x), math.sin(self.x)
        cy, sy = math.cos(self.y), math.sin(self.y)
        cz, sz = math.cos(self.z), math.sin(self.z)
        rx = Matrix([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
        ry = Matrix([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rz = Matrix([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
        mats = {"X": rx, "Y": ry, "Z": rz}
        m = Matrix.Diagonal((1.0, 1.0, 1.0))
        for axis in reversed(self.order):
            m = m @ mats[axis]
        return m


class _NoiseModule:
    @staticmethod
    def noise(position):
        x, y, z = position.x, position.y, position.z
        val = (
            math.sin(x * 1.7 + y * 2.3 + z * 3.1) * 0.5
            + math.cos(x * 3.7 - y * 1.9 + z * 2.7) * 0.3
            + math.sin(x * 5.3 + y * 4.1 - z * 1.3) * 0.2
        )
        return max(-1.0, min(1.0, val))


# ---------------------------------------------------------------- bpy / bmesh
class _Coll:
    def __init__(self, kind="item"):
        self.kind = kind
        self.items = []

    def __len__(self):
        return 3

    def __iter__(self):
        return iter(self.items)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        return self.items[idx]


class _Vert:
    __slots__ = ("co",)

    def __init__(self, co):
        self.co = Vector(co)


class _VertColl(_Coll):
    def __init__(self):
        super().__init__("v")

    def new(self, co):
        v = _Vert(co)
        self.items.append(v)
        return v


class _Face:
    __slots__ = ("verts", "smooth")

    def __init__(self, verts):
        self.verts = tuple(verts)
        self.smooth = False

    def __len__(self):
        return 3

    def __iter__(self):
        return iter(self.verts)

    def __len__(self):
        return len(self.verts)


class _FaceColl(_Coll):
    def __init__(self):
        super().__init__("f")

    def new(self, verts):
        f = _Face(verts)
        self.items.append(f)
        return f


class FakeBM:
    """In-memory bmesh stand-in storing actual vertices and faces."""

    def __init__(self):
        self.verts = _VertColl()
        self.faces = _FaceColl()
        self.freed = False

    def free(self):
        self.freed = True

    def to_mesh(self, me):
        me.vertices = [tuple(v.co) for v in self.verts]


class _FakeBMesh:
    def __init__(self):
        self.spheres = []   # one entry (the 4x4 matrix) per created droplet
        self.faces = []
        self.freed = False

    def free(self):
        self.freed = True

    def to_mesh(self, me):
        me.droplet_count = len(self.spheres)


class _PropList(list):
    def foreach_get(self, attr, seq):
        idx = 0
        for item in self:
            val = getattr(item, attr)
            if isinstance(val, (Vector, tuple, list)):
                for c in val:
                    seq[idx] = c
                    idx += 1
            else:
                seq[idx] = val
                idx += 1

    def foreach_set(self, attr, seq):
        pass


class _BlenderObj(types.SimpleNamespace):
    def __init__(self, **kw):
        super().__init__(**kw)
        self._id_props = {}

    def __setitem__(self, k, v):
        self._id_props[k] = v

    def __getitem__(self, k):
        return self._id_props[k]

    def get(self, k, default=None):
        return self._id_props.get(k, default)


class _Collection(list):
    def link(self, o):
        self.append(o)

    def new(self, *a, **k):
        base = a[0] if a else ""
        name = base
        if base and self.get(name) is not None:
            idx = 1
            while self.get(f"{base}.{idx:03d}") is not None:
                idx += 1
            name = f"{base}.{idx:03d}"
        data = a[1] if len(a) > 1 else None
        o = _BlenderObj(name=name, data=data, args=a)
        o.materials = []
        o.polygons = []
        o.modifiers = _Collection()
        o.attributes = types.SimpleNamespace(
            new=lambda **kw: types.SimpleNamespace(
                data=types.SimpleNamespace(foreach_set=lambda *a: None)))
        o.users_collection = ()
        o.users = 0
        o.select_set = lambda state: None
        o.from_pydata = lambda verts, edges, faces: None
        o.update = lambda: None
        if data is not None and hasattr(data, "users"):
            data.users += 1
        self.append(o)
        return o

    def remove(self, o, **k):
        if o in self:
            data = getattr(o, "data", None)
            if data is not None and hasattr(data, "users") and data.users > 0:
                data.users -= 1
            super().remove(o)

    def get(self, name, default=None):
        for o in self:
            if getattr(o, "name", None) == name:
                return o
        return default


def _closest_point_on_triangle(p, a, b, c):
    """Exact closest point on triangle (a, b, c) to point p (Ericson)."""
    ab = b - a
    ac = c - a
    ap = p - a
    d1 = ab.dot(ap)
    d2 = ac.dot(ap)
    if d1 <= 0.0 and d2 <= 0.0:
        return a

    bp = p - b
    d3 = ab.dot(bp)
    d4 = ac.dot(bp)
    if d3 >= 0.0 and d4 <= d3:
        return b

    vc = d1 * d4 - d3 * d2
    if vc <= 0.0 and d1 >= 0.0 and d3 <= 0.0:
        v = d1 / (d1 - d3)
        return a + ab * v

    cp = p - c
    d5 = ab.dot(cp)
    d6 = ac.dot(cp)
    if d6 >= 0.0 and d5 <= d6:
        return c

    vb = d5 * d2 - d1 * d6
    if vb <= 0.0 and d2 >= 0.0 and d6 <= 0.0:
        w = d2 / (d2 - d6)
        return a + ac * w

    va = d3 * d6 - d5 * d4
    if va <= 0.0 and (d4 - d3) >= 0.0 and (d5 - d6) >= 0.0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return b + (c - b) * w

    denom = 1.0 / (va + vb + vc)
    v = vb * denom
    w = vc * denom
    return a + ab * v + ac * w


class FakeBVHTree:
    """Brute-force stand-in for mathutils.bvhtree.BVHTree."""
    builds = 0

    def __init__(self, tris):
        self._tris = tris  # [(a, b, c, normal, idx)]

    @classmethod
    def FromObject(cls, ev, dg=None):
        me = getattr(ev, "mesh", None) or getattr(ev, "data", None)
        if me is None:
            me = ev.to_mesh()
        verts = [tuple(v.co) for v in me.vertices]
        if hasattr(me, "polygons") and me.polygons:
            polys = [tuple(p.vertices) for p in me.polygons]
        else:
            if hasattr(me, "calc_loop_triangles"):
                me.calc_loop_triangles()
            polys = [tuple(t.vertices) for t in getattr(me, "loop_triangles", [])]
        return cls.FromPolygons(verts, polys)

    @classmethod
    def FromPolygons(cls, vertices, polygons, all_triangles=False):
        cls.builds += 1
        tris = []
        for idx, poly in enumerate(polygons):
            if len(poly) < 3:
                continue
            a = Vector(vertices[poly[0]])
            b = Vector(vertices[poly[1]])
            c = Vector(vertices[poly[2]])
            nrm = (b - a).cross(c - a)
            if nrm.length <= 1e-12:
                continue
            tris.append((a, b, c, nrm.normalized(), idx))
        return cls(tris)

    def find_nearest(self, co):
        p = Vector(co)
        best_q = best_n = best_i = None
        best_d2 = math.inf
        for a, b, c, nrm, idx in self._tris:
            q = _closest_point_on_triangle(p, a, b, c)
            diff = q - p
            d2 = diff.dot(diff)
            if d2 < best_d2:
                best_d2 = d2
                best_q = q
                best_n = nrm
                best_i = idx
        if best_q is None:
            return None, None, None, None
        return best_q, best_n, best_i, math.sqrt(best_d2)


def install():
    """Register the stub modules (idempotent)."""
    if "bpy" in sys.modules and getattr(sys.modules["bpy"], "_is_stub", False):
        return

    bpy = types.ModuleType("bpy")
    bpy._is_stub = True
    bpy.types = types.SimpleNamespace(
        Operator=type("Operator", (), {}),
        PropertyGroup=type("PropertyGroup", (), {}),
        Panel=type("Panel", (), {}),
        Scene=type("Scene", (), {}))
    bpy.data = types.SimpleNamespace(materials=_Collection(),
                                     meshes=_Collection(),
                                     objects=_Collection())
    bpy.utils = types.SimpleNamespace(register_class=lambda c: None,
                                      unregister_class=lambda c: None)
    props = types.ModuleType("bpy.props")
    for n in ("BoolProperty", "CollectionProperty", "EnumProperty",
              "FloatProperty", "FloatVectorProperty", "IntProperty",
              "PointerProperty", "StringProperty"):
        setattr(props, n, lambda *a, _n=n, **k: (_n, k))
    bpy.props = props

    bmesh = types.ModuleType("bmesh")
    bmesh.new = _FakeBMesh

    def create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0, matrix=None):
        if hasattr(bm, "spheres"):
            bm.spheres.append(matrix)
        if not hasattr(bm, "verts"):
            return {"verts": []}
        xform = matrix if matrix is not None else Matrix.Diagonal((1.0, 1.0, 1.0, 1.0))
        created = []
        top = bm.verts.new(xform @ Vector((0.0, 0.0, radius)))
        created.append(top)
        rings = []
        for i in range(1, v_segments):
            th = math.pi * i / v_segments
            st, ct = math.sin(th), math.cos(th)
            ring = []
            for j in range(u_segments):
                ph = 2.0 * math.pi * j / u_segments
                v = bm.verts.new(xform @ Vector((
                    radius * st * math.cos(ph),
                    radius * st * math.sin(ph),
                    radius * ct,
                )))
                ring.append(v)
                created.append(v)
            rings.append(ring)
        bot = bm.verts.new(xform @ Vector((0.0, 0.0, -radius)))
        created.append(bot)
        if hasattr(bm, "faces") and rings:
            for j in range(u_segments):
                jn = (j + 1) % u_segments
                bm.faces.new((top, rings[0][j], rings[0][jn]))
            for i in range(len(rings) - 1):
                r0, r1 = rings[i], rings[i + 1]
                for j in range(u_segments):
                    jn = (j + 1) % u_segments
                    bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            last = rings[-1]
            for j in range(u_segments):
                jn = (j + 1) % u_segments
                bm.faces.new((bot, last[jn], last[j]))
        return {"verts": created}

    bmesh.ops = types.SimpleNamespace(create_uvsphere=create_uvsphere)

    mathutils = types.ModuleType("mathutils")
    mathutils.Vector, mathutils.Matrix = Vector, Matrix
    mathutils.Quaternion = Quaternion
    mathutils.Euler = Euler
    mathutils.noise = _NoiseModule

    bvhtree = types.ModuleType("mathutils.bvhtree")
    bvhtree.BVHTree = FakeBVHTree
    mathutils.bvhtree = bvhtree

    sys.modules.update({"bpy": bpy, "bpy.props": props, "bmesh": bmesh,
                        "mathutils": mathutils, "mathutils.bvhtree": bvhtree})


def _resolve_module_path(path):
    if os.path.exists(path):
        return path
    base = os.path.basename(path)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for sub in ("main-file", "archive"):
        candidate = os.path.join(root, sub, base)
        if os.path.exists(candidate):
            return candidate
    return path


def load(path, name=None):
    """Install stubs and load a Python module from `path` under `name`."""
    install()
    resolved = _resolve_module_path(path)
    mod_name = name or os.path.splitext(os.path.basename(resolved))[0]
    spec = importlib.util.spec_from_file_location(mod_name, resolved)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod
