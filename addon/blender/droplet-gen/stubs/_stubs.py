"""Helper stub utilities for droplet shape tests."""
import math
import types
import blender_stubs as bs


CUBE_V = [
    (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
    (-1, -1,  1), (1, -1,  1), (1, 1,  1), (-1, 1,  1),
]


def cube_faces():
    return [
        (0, 3, 2), (0, 2, 1),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (1, 2, 6), (1, 6, 5),
        (3, 0, 4), (3, 4, 7),
    ]


def trs(scale=(1, 1, 1), rot=(0, 0, 0), loc=(0, 0, 0)):
    rx, ry, rz = rot
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]

    def mm(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)]
                for i in range(3)]

    R = mm(Rz, mm(Ry, Rx))
    rows = [[R[i][j] * scale[j] for j in range(3)] + [loc[i]] for i in range(3)]
    rows.append([0.0, 0.0, 0.0, 1.0])
    return bs.Matrix(rows)


class MeshObject:
    type = 'MESH'
    name = "StubMesh"
    material_slots = []

    def __init__(self, verts, tris, matrix=None):
        self.mesh = types.SimpleNamespace(
            vertices=bs._PropList([types.SimpleNamespace(co=bs.Vector(v)) for v in verts]),
            loop_triangles=bs._PropList([types.SimpleNamespace(vertices=t, normal=bs.Vector((0, 0, 1))) for t in tris]),
            calc_loop_triangles=lambda: None,
        )
        self.matrix_world = matrix or bs.Matrix.Diagonal((1, 1, 1, 1))
        self.cleared = 0

    def evaluated_get(self, dg_):
        return self

    def to_mesh(self):
        return self.mesh

    def to_mesh_clear(self):
        self.cleared += 1

    def get(self, key, default=None):
        return default


def default_props(mod, **overrides):
    """Build a SimpleNamespace populated with DropletProps defaults."""
    d = {}
    for name, (_kind, info) in mod.DropletProps.__annotations__.items():
        if "default" in info:
            d[name] = info["default"]
    d.update(overrides)
    return types.SimpleNamespace(**d)


def make_context(props, active=None):
    """Build a minimal fake Blender context for operator execution."""
    vl_objs = type("_VL", (dict,), {"active": None})()
    return types.SimpleNamespace(
        scene=types.SimpleNamespace(droplet_props=props),
        active_object=active,
        evaluated_depsgraph_get=lambda: None,
        collection=types.SimpleNamespace(objects=types.SimpleNamespace(link=lambda o: None)),
        selected_objects=[],
        view_layer=types.SimpleNamespace(objects=vl_objs),
    )
