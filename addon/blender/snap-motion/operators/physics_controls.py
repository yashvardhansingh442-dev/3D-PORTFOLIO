"""Physics Material Feel & control reset operators."""

import bpy
from bpy.props import StringProperty

from ..core.physics import FEELS, get_material_props
from ..core.presets import preset_store as ps


class SNAPMOTION_OT_physics_feel(bpy.types.Operator):
    """Set spring, bounce, friction & drag controls to a real SI material preset"""

    bl_idname = "snap_motion.physics_feel"
    bl_label = "Physics Feel"
    bl_options = {"REGISTER", "UNDO"}

    feel: StringProperty(name="Feel")

    def execute(self, context):
        if self.feel not in FEELS:
            return {"CANCELLED"}
        p = context.scene.snap_motion
        mat = get_material_props(self.feel)
        p.stiffness = mat["stiffness"]
        p.damping = mat["damping"]
        p.bounce = mat["restitution"]
        p.bounces = mat["bounces"]
        p.friction = mat["friction"]
        p.air_drag = mat["drag_coeff"]
        p.physics_material = self.feel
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
