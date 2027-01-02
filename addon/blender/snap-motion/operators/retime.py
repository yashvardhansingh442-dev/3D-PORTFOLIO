"""Retime & recommended-duration operators."""

import bpy
from bpy.props import FloatProperty, IntProperty

from ..core.animation import anim_utils as au


class SNAPMOTION_OT_retime(bpy.types.Operator):
    """Scale animation timing faster or slower around its start frame (including camera lens)"""

    bl_idname = "snap_motion.retime"
    bl_label = "Retime"
    bl_options = {"REGISTER", "UNDO"}

    factor: FloatProperty(name="Scale Factor", default=0.75, min=0.1, max=4.0)

    def execute(self, context):
        selected = list(context.selected_objects)
        if not selected:
            self.report({"WARNING"}, "Select animated object(s) first.")
            return {"CANCELLED"}

        screen = getattr(context, "screen", None)
        if screen is not None and getattr(screen, "is_animation_playing", False):
            try:
                bpy.ops.screen.animation_cancel(restore_frame=False)
            except Exception:
                pass

        count = 0
        user_touched = []
        seen_actions = set()
        for obj in selected:
            targets = au.find_all_sm_rigs(obj) or [obj]
            for target in targets:
                bounds = au.get_keyframe_bounds(target, include_data=True)
                if not bounds:
                    continue
                f_min = bounds[0]
                for anim_id in au.get_anim_targets(target):
                    ad = getattr(anim_id, "animation_data", None)
                    act = ad.action if ad else None
                    slot = getattr(ad, "action_slot", None) if ad else None
                    slot_id = getattr(slot, "identifier", "") if slot else ""
                    key = (act.name, getattr(getattr(act, "library", None), "filepath", ""), slot_id) if act else None
                    if act is None or key in seen_actions:
                        continue
                    seen_actions.add(key)
                    if not (act.get("_sm_action") or act.get("_lm_action_uid")):
                        user_touched.append(act.name)
                    for fc in au.get_action_fcurves(anim_id):
                        for kp in fc.keyframe_points:
                            kp.co.x = f_min + (kp.co.x - f_min) * self.factor
                            kp.handle_left.x = f_min + (kp.handle_left.x - f_min) * self.factor
                            kp.handle_right.x = f_min + (kp.handle_right.x - f_min) * self.factor
                        fc.update()
                    count += 1

        if count == 0:
            self.report({"WARNING"}, "No keyframes found on selection.")
            return {"CANCELLED"}
        label = "Sped up" if self.factor < 1.0 else "Slowed down"
        if user_touched:
            self.report({"WARNING"}, f"{label} {count} object(s) (included non-SM Action: {', '.join(user_touched)})")
        else:
            self.report({"INFO"}, f"{label} {count} object(s)")
        return {"FINISHED"}


class SNAPMOTION_OT_set_duration(bpy.types.Operator):
    """Set Duration to this preset's recommended frame count (at 24 fps)"""

    bl_idname = "snap_motion.set_duration"
    bl_label = "Use Recommended Frames"
    bl_options = {"REGISTER", "UNDO"}

    frames: IntProperty(name="Frames", default=14, min=4, max=600)

    def execute(self, context):
        context.scene.snap_motion.duration = self.frames
        return {"FINISHED"}


classes = (
    SNAPMOTION_OT_retime,
    SNAPMOTION_OT_set_duration,
)
