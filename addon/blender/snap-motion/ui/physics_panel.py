"""Physics & Material Feels sub-panel (unified classic + Pro metadata gating)."""

import bpy

from ..core.physics import FEELS
from ..presets import get_physics_controls


class SNAPMOTION_PT_physics(bpy.types.Panel):
    bl_label = "Spring & Bounce"
    bl_idname = "SNAPMOTION_PT_physics"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 2
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        p = context.scene.snap_motion
        return p.category in {"PRO56", "ENTRANCE", "LOOP", "PATH"}

    def draw(self, context):
        layout = self.layout
        props = context.scene.snap_motion

        used, is_pro, supports_loop = get_physics_controls(props.last_preset_id)
        uses_feel = bool(used & {"stiffness", "damping", "bounce", "bounces", "friction", "air_drag", "physics_material"})

        if not used:
            info = layout.box()
            info.label(text="Apply a physics preset to enable controls", icon="INFO")

        layout.label(text="Material Presets (SI)")
        mat_row = layout.row(align=True)
        mat_row.enabled = "physics_material" in used
        mat_row.prop(props, "physics_material", text="")

        feel_grid = layout.grid_flow(row_major=True, columns=4, even_columns=True, align=True)
        feel_grid.enabled = uses_feel
        for key, values in FEELS.items():
            feel_grid.operator("snap_motion.physics_feel", text=values[0]).feel = key

        def field(parent, name, **kw):
            sub = parent.row(align=True)
            sub.enabled = name in used
            sub.prop(props, name, **kw)

        col = layout.column(align=True)
        col.label(text="World Physics")
        field(col, "gravity")
        field(col, "air_drag", slider=True)
        field(col, "friction", slider=True)

        col = layout.column(align=True)
        col.label(text="Spring")
        field(col, "stiffness", slider=True)
        field(col, "damping", slider=True)
        field(col, "overshoot", slider=True)

        col = layout.column(align=True)
        col.label(text="Bounce Settings")
        field(col, "bounce", slider=True)
        field(col, "bounces")

        col = layout.column(align=True)
        col.label(text="Wave & Movement")
        field(col, "axis")
        field(col, "amplitude", slider=True)
        field(col, "frequency")
        field(col, "phase")

        row = layout.row(align=True)
        loop_row = row.row(align=True)
        loop_row.enabled = supports_loop
        loop_row.prop(props, "loop", text="Loop Motion", toggle=True)
        rev_row = row.row(align=True)
        rev_row.enabled = is_pro
        rev_row.prop(props, "reverse", toggle=True)
        row.operator("snap_motion.reset_controls", text="", icon="LOOP_BACK")


classes = (SNAPMOTION_PT_physics,)
