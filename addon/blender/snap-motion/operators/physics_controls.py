"""Physics Material Feel & control reset operators."""

import bpy
from bpy.props import StringProperty

from ..core.physics import FEELS
from ..core.presets import preset_store as ps


class SNAPMOTION_OT_physics_feel(bpy.types.Operator):
    """Set spring and bounce controls to a tuned material feel"""

    bl_idname = "snap_motion.physics_feel"
    bl_label = "Physics Feel"
    bl_options = {"REGISTER", "UNDO"}

    feel: StringProperty(name="Feel")

    def execute(self, context):
        if self.feel not in FEELS:
            return {"CANCELLED"}
        p = context.scene.snap_motion
        _, p.stiffness, p.damping, p.bounce, p.bounces = FEELS[self.feel]
        return {"FINISHED"}


class SNAPMOTION_OT_reset_controls(bpy.types.Operator):
    """Reset SnapMotion timing & physics controls to defaults"""

    bl_idname = "snap_motion.reset_controls"
    bl_label = "Reset Controls"

    def execute(self, context):
        ps.reset_props(
            context.scene.snap_motion,
            exclude=("rna_type", "name", "category", "pro_category", "last_start_frame", "has_last_start_frame"),
        )
        self.report({"INFO"}, "Reset SnapMotion controls to defaults")
        return {"FINISHED"}


classes = (
    SNAPMOTION_OT_physics_feel,
    SNAPMOTION_OT_reset_controls,
)
