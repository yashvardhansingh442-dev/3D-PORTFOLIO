bl_info = {
    "name": "SnapMotion",
    "author": "SnapMotion",
    "version": (2, 2, 1),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > SnapMotion",
    "description": "One-click Magic FX (Geometry Nodes) & pure animation library with clean UI",
    "category": "Animation",
}

import importlib
import sys

import bpy

from . import core, presets, properties, operators, ui

_MODULES = (
    core,
    core.anim_utils,
    core.stagger,
    core.gn_utils,
    core.motion_tokens,
    presets,
    presets.magic_fx,
    presets.entrances,
    presets.exits,
    presets.motion_loops,
    presets.path_array,
    presets.emphasis,
    presets.camera_rigs,
    properties,
    operators,
    ui,
)


def _reload_modules():
    for mod in _MODULES:
        if mod.__name__ in sys.modules:
            importlib.reload(mod)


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
