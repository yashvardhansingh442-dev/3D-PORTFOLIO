"""Custom Presets sub-panel."""

import bpy

from ..core.presets import preset_store as ps


class SNAPMOTION_PT_presets(bpy.types.Panel):
    bl_label = "Saved Settings"
    bl_idname = "SNAPMOTION_PT_presets"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 4
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        props = context.scene.snap_motion
        saved = ps.list_presets(addon_folder="snap_motion")
        pbox = layout.column()
        pbox.label(text=f"Saved ({len(saved)})", icon="FILE_FOLDER")
        prow = pbox.row(align=True)
        prow.prop(props, "preset_name_input", text="")
        prow.operator("snap_motion.save_preset", text="Save", icon="FILE_TICK")
        for pname, _, _ in saved:
            srow_p = pbox.row(align=True)
            op_l = srow_p.operator("snap_motion.load_preset", text=pname, icon="IMPORT")
            op_l.name = pname
            op_dup = srow_p.operator("snap_motion.duplicate_preset", text="", icon="DUPLICATE")
            op_dup.name = pname
            op_del = srow_p.operator("snap_motion.delete_preset", text="", icon="TRASH")
            op_del.name = pname


classes = (SNAPMOTION_PT_presets,)
