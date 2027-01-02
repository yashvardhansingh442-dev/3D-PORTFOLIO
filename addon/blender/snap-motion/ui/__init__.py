"""Central UI registration preserving all SnapMotion panel IDs."""

import bpy

from . import catalogue_panel, main_panel, physics_panel, playback_panel, preset_panel, stagger_panel, timing_panel

classes = (
    *main_panel.classes,
    *timing_panel.classes,
    *physics_panel.classes,
    *stagger_panel.classes,
    *preset_panel.classes,
    *playback_panel.classes,
    *catalogue_panel.classes,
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
