"""Custom JSON preset management operators."""

import bpy
from bpy.props import StringProperty

from ..core.presets import preset_store as ps
from .apply import SM_PRESET_KEYS


class SNAPMOTION_OT_save_preset(bpy.types.Operator):
    """Save current SnapMotion controls as a reusable custom preset"""

    bl_idname = "snap_motion.save_preset"
    bl_label = "Save Preset"

    name: StringProperty(name="Name", default="")

    def execute(self, context):
        props = context.scene.snap_motion
        raw_name = (self.name or props.preset_name_input or "").strip()
        if not raw_name:
            self.report({"WARNING"}, "Enter a preset name before saving.")
            return {"CANCELLED"}
        path = ps.save_preset(
            raw_name,
            props,
            SM_PRESET_KEYS,
            category=props.pro_category,
            addon_folder="snap_motion",
        )
        self.report({"INFO"}, f"Saved preset to {path}")
        return {"FINISHED"}


class SNAPMOTION_OT_load_preset(bpy.types.Operator):
    """Load a saved SnapMotion custom preset"""

    bl_idname = "snap_motion.load_preset"
    bl_label = "Load Preset"
    bl_options = {"REGISTER", "UNDO"}

    name: StringProperty(name="Name")

    def execute(self, context):
        ok, msg, _ = ps.load_preset(self.name, context.scene.snap_motion, addon_folder="snap_motion")
        self.report({"INFO" if ok else "WARNING"}, msg)
        return {"FINISHED" if ok else "CANCELLED"}


class SNAPMOTION_OT_duplicate_preset(bpy.types.Operator):
    """Duplicate a saved SnapMotion custom preset"""

    bl_idname = "snap_motion.duplicate_preset"
    bl_label = "Duplicate Preset"

    name: StringProperty(name="Name")

    def execute(self, context):
        ok, res = ps.duplicate_preset(self.name, addon_folder="snap_motion")
        self.report({"INFO" if ok else "WARNING"}, f"Duplicated as '{res}'" if ok else res)
        return {"FINISHED" if ok else "CANCELLED"}


class SNAPMOTION_OT_delete_preset(bpy.types.Operator):
    """Delete a saved SnapMotion custom preset"""

    bl_idname = "snap_motion.delete_preset"
    bl_label = "Delete Preset"

    name: StringProperty(name="Name")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        ok, msg = ps.delete_preset(self.name, addon_folder="snap_motion")
        self.report({"INFO" if ok else "WARNING"}, msg)
        return {"FINISHED" if ok else "CANCELLED"}


classes = (
    SNAPMOTION_OT_save_preset,
    SNAPMOTION_OT_load_preset,
    SNAPMOTION_OT_duplicate_preset,
    SNAPMOTION_OT_delete_preset,
)
