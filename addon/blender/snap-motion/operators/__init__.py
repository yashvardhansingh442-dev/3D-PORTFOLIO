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
    registered = []
    try:
        for cls in classes:
            bpy.utils.register_class(cls)
            registered.append(cls)
    except Exception:
        for cls in reversed(registered):
            try:
                bpy.utils.unregister_class(cls)
            except Exception:
                pass
        raise


def unregister():
    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
