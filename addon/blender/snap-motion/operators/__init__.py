"""Central operator registration preserving all public `snap_motion.*` IDs."""

import bpy

from . import apply, bake, clear, physics_controls, preset_management, preview, retime, update

classes = (
    *physics_controls.classes,
    *update.classes,
    *apply.classes,
    *clear.classes,
    *preview.classes,
    *retime.classes,
    *bake.classes,
    *preset_management.classes,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
