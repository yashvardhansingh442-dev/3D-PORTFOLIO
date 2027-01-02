bl_info = {
    "name": "SnapMotion",
    "author": "SnapMotion",
    "version": (3, 8, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > SnapMotion",
    "description": "52 curated procedural motion presets for Blender (Effects, In/Out, Loops, Paths & Camera)",
    "category": "Animation",
}

from . import catalogue, core, operators, presets, properties, ui


def register():
    properties.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":
    register()
