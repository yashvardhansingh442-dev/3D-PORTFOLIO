"""Multi-Object Stagger sub-panel."""

import bpy


class SNAPMOTION_PT_stagger(bpy.types.Panel):
    bl_label = "Delay Between Objects"
    bl_idname = "SNAPMOTION_PT_stagger"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 3
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return context.scene.snap_motion.category != "CAMERA"

    def draw(self, context):
        layout = self.layout
        props = context.scene.snap_motion
        scol = layout.column(align=True)
        scol.prop(props, "stagger_mode", text="Mode")
        if props.stagger_mode == "OVERLAP":
            scol.prop(props, "stagger_overlap", text="Overlap", slider=True)
        else:
            scol.prop(props, "stagger_frames", text="Delay (f)")
        scol.prop(props, "stagger_order", text="Order")
        if props.stagger_order == "RANDOM" or (props.category == "MAGIC" and props.last_preset_id == "auto_animate"):
            scol.prop(props, "random_seed", text="Seed")


classes = (SNAPMOTION_PT_stagger,)
