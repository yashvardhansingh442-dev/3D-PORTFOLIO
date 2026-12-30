"""Minimal bpy / bmesh / mathutils stubs so Smart Studio Lighting imports and
registers cleanly in pure Python (CI without Blender)."""

import math
import sys
import types


class _FakeVector:
    def __init__(self, xyz=(0.0, 0.0, 0.0)):
        self.x, self.y, self.z = float(xyz[0]), float(xyz[1]), float(xyz[2])

    @property
    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def __sub__(self, other):
        return _FakeVector((self.x - other.x, self.y - other.y, self.z - other.z))

    def to_track_quat(self, _track, _up):
        class _Quat:
            def to_euler(self):
                return (0.0, 0.0, 0.0)
        return _Quat()


class _FakeEuler:
    def __init__(self, xyz=(0.0, 0.0, 0.0), _order="XYZ"):
        self.x, self.y, self.z = xyz


class _FakeProp:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


def _make_prop_fn():
    def _fn(**kwargs):
        return _FakeProp(**kwargs)
    return _fn


def install() -> None:
    if "bpy" in sys.modules:
        return

    bpy = types.ModuleType("bpy")

    class _Base:
        pass

    bpy_types = types.ModuleType("bpy.types")
    bpy_types.PropertyGroup = type("PropertyGroup", (_Base,), {})
    bpy_types.Operator = type("Operator", (_Base,), {})
    bpy_types.Panel = type("Panel", (_Base,), {})
    bpy_types.Scene = type("Scene", (_Base,), {})
    bpy_types.Light = type("Light", (_Base,), {})
    bpy_types.Mesh = type("Mesh", (_Base,), {})
    bpy_types.World = type("World", (_Base,), {})
    bpy_types.Camera = type("Camera", (_Base,), {})
    bpy_types.Object = type("Object", (_Base,), {})
    bpy_types.Collection = type("Collection", (_Base,), {})
    bpy_types.Material = type("Material", (_Base,), {})
    bpy.types = bpy_types

    bpy_props = types.ModuleType("bpy.props")
    for name in (
        "BoolProperty",
        "CollectionProperty",
        "EnumProperty",
        "FloatProperty",
        "FloatVectorProperty",
        "IntProperty",
        "PointerProperty",
        "StringProperty",
    ):
        setattr(bpy_props, name, _make_prop_fn())
    bpy.props = bpy_props

    bpy_utils = types.ModuleType("bpy.utils")
    bpy_utils._registered = []

    def register_class(cls):
        if cls not in bpy_utils._registered:
            bpy_utils._registered.append(cls)

    def unregister_class(cls):
        if cls in bpy_utils._registered:
            bpy_utils._registered.remove(cls)

    def system_resource(_which):
        return ""

    bpy_utils.register_class = register_class
    bpy_utils.unregister_class = unregister_class
    bpy_utils.system_resource = system_resource
    bpy.utils = bpy_utils

    bpy_path = types.ModuleType("bpy.path")
    bpy_path.abspath = lambda p: p
    bpy.path = bpy_path

    bpy.data = types.SimpleNamespace(
        collections={},
        objects={},
        lights={},
        meshes={},
        materials={},
        worlds={},
        images=[],
    )

    bmesh = types.ModuleType("bmesh")
    bmesh.new = lambda: None

    mathutils = types.ModuleType("mathutils")
    mathutils.Vector = _FakeVector
    mathutils.Euler = _FakeEuler
    mathutils.Matrix = type("Matrix", (), {"Translation": staticmethod(lambda _v: None)})

    sys.modules["bpy"] = bpy
    sys.modules["bpy.types"] = bpy_types
    sys.modules["bpy.props"] = bpy_props
    sys.modules["bpy.utils"] = bpy_utils
    sys.modules["bpy.path"] = bpy_path
    sys.modules["bmesh"] = bmesh
    sys.modules["mathutils"] = mathutils
