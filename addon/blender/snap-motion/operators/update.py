"""Update operator — reapplies the last motion while PRESERVING its original start frame!"""

import bpy

from ..core.animation import anim_utils as au


class SNAPMOTION_OT_reapply(bpy.types.Operator):
    """Apply the last motion again with the current settings (keeps original start frame)"""

    bl_idname = "snap_motion.reapply"
    bl_label = "Update Motion"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        p = context.scene.snap_motion
        return bool(p.last_preset_id) and not p.stack_layer

    def execute(self, context):
        from ..presets import pro_library as pl

        props = context.scene.snap_motion
        pid = props.last_preset_id

        # Preserve original start frame (prefer stored last_start_frame, else active rig's min_frame)
        orig_use_current = props.use_current_frame
        orig_frame = context.scene.frame_current
        target_start = None
        if props.has_last_start_frame:
            target_start = int(props.last_start_frame)
        else:
            for obj in context.selected_objects:
                r = au.find_sm_rig(obj) or obj
                b = au.get_keyframe_bounds(r, include_data=True)
                if b:
                    target_start = int(round(b[0])) if target_start is None else min(target_start, int(round(b[0])))

        try:
            if target_start is not None:
                props.use_current_frame = True
                context.scene.frame_set(target_start)
            if pl.get_motion(pid):
                return bpy.ops.snap_motion.apply_pro_motion(motion_id=pid)
            return bpy.ops.snap_motion.apply_preset(preset_id=pid)
        finally:
            props.use_current_frame = orig_use_current
            if target_start is not None and not props.auto_play:
                context.scene.frame_set(orig_frame)


classes = (SNAPMOTION_OT_reapply,)
