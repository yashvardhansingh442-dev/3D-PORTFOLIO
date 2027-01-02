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
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
