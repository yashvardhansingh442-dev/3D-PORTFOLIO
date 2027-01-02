"""Playback, reverse, loop, retime & bake tools sub-panel."""

import bpy


class SNAPMOTION_PT_tools(bpy.types.Panel):
    bl_label = "Playback & Keyframes"
    bl_idname = "SNAPMOTION_PT_tools"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 5

    def draw(self, context):
        layout = self.layout
        row1 = layout.row(align=True)
        row1.scale_y = 1.2
        is_playing = context.screen.is_animation_playing if context.screen else False
        row1.operator(
            "snap_motion.play_preview",
            text="Stop" if is_playing else "Play",
            icon="PAUSE" if is_playing else "PLAY",
        )
        row1.operator("snap_motion.reverse_motion", text="Reverse", icon="ARROW_LEFTRIGHT")
        row1.operator("snap_motion.toggle_loop", text="Loop Keys", icon="LOOP_FORWARDS")

        row2 = layout.row(align=True)
        row2.scale_y = 1.1
        fast = row2.operator("snap_motion.retime", text="Faster", icon="FF")
        fast.factor = 0.72
        slow = row2.operator("snap_motion.retime", text="Slower", icon="REW")
        slow.factor = 1.4
        row2.operator("snap_motion.bake_rigs", text="Bake Keys", icon="KEYFRAME_HLT")


classes = (SNAPMOTION_PT_tools,)
