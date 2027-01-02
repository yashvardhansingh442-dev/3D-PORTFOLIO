"""Composed Scene.snap_motion PropertyGroup (100% backward-compatible property IDs)."""

import bpy

from .animation_properties import AnimationPropertiesMixin, CATEGORY_ITEMS, DIRECTION_ITEMS, EASING_ITEMS
from .physics_properties import AXIS_ITEMS, PhysicsPropertiesMixin
from .preset_properties import PRO_CATEGORY_ITEMS, PresetPropertiesMixin
from .scene_properties import ScenePropertiesMixin
from .stagger_properties import STAGGER_MODE_ITEMS, STAGGER_ORDER_ITEMS, StaggerPropertiesMixin


class SnapMotionSettings(
    AnimationPropertiesMixin,
    PhysicsPropertiesMixin,
    StaggerPropertiesMixin,
    PresetPropertiesMixin,
    ScenePropertiesMixin,
    bpy.types.PropertyGroup,
):
    pass


classes = (SnapMotionSettings,)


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
    bpy.types.Scene.snap_motion = bpy.props.PointerProperty(type=SnapMotionSettings)


def unregister():
    if hasattr(bpy.types.Scene, "snap_motion"):
        del bpy.types.Scene.snap_motion
    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass


__all__ = [
    "CATEGORY_ITEMS",
    "EASING_ITEMS",
    "DIRECTION_ITEMS",
    "PRO_CATEGORY_ITEMS",
    "AXIS_ITEMS",
    "STAGGER_MODE_ITEMS",
    "STAGGER_ORDER_ITEMS",
    "SnapMotionSettings",
    "register",
    "unregister",
]
