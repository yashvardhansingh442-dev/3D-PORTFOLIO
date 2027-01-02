"""Physics & Material Feels sub-panel (shown on Pro 56 tab)."""

import bpy

from ..core.physics import FEELS
from ..presets import pro_library as pl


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

        meta = pl.get_motion(props.last_preset_id)
        used = set(meta["controls"]) if meta else set()
        uses_feel = bool(used & {"stiffness", "damping", "bounce", "bounces"})

        layout.label(text="Material Presets")
        feel_grid = layout.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
        feel_grid.enabled = uses_feel
        for key, values in FEELS.items():
            feel_grid.operator("snap_motion.physics_feel", text=values[0]).feel = key

        def field(parent, name, **kw):
            sub = parent.row(align=True)
            sub.enabled = name in used
            sub.prop(props, name, **kw)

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
        loop_row.enabled = bool(meta and meta.get("supports_loop", False))
        loop_row.prop(props, "loop", text="Loop Motion", toggle=True)
        rev_row = row.row(align=True)
        rev_row.enabled = bool(meta)
        rev_row.prop(props, "reverse", toggle=True)
        row.operator("snap_motion.reset_controls", text="", icon="LOOP_BACK")


classes = (SNAPMOTION_PT_physics,)
