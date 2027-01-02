"""Playback preview, reverse & loop toggle operators."""

import bpy

from ..core.animation import anim_utils as au
from ..core.scene import compatibility as compat


def _swap_easing(easing):
    if easing == "EASE_IN":
        return "EASE_OUT"
    if easing == "EASE_OUT":
        return "EASE_IN"
    return easing


def _reverse_fcurve(fc, f_min, f_max):
    kps = list(fc.keyframe_points)
    n = len(kps)
    if n < 2:
        return
    orig = [
        (
            kp.co.x,
            kp.co.y,
            kp.interpolation,
            kp.easing,
            kp.handle_left.x - kp.co.x,
            kp.handle_left.y - kp.co.y,
            kp.handle_right.x - kp.co.x,
            kp.handle_right.y - kp.co.y,
            kp.handle_left_type,
            kp.handle_right_type,
        )
        for kp in kps
    ]
    orig.sort(key=lambda item: item[0])
    mirror_sum = f_min + f_max
    reversed_data = []
    for j in range(n):
        i = n - 1 - j
        x, y, interp_i, ease_i, hlx, hly, hrx, hry, hlt, hrt = orig[i]
        new_x = mirror_sum - x
        if i > 0:
            seg_interp = orig[i - 1][2]
            seg_ease = _swap_easing(orig[i - 1][3])
        else:
            seg_interp = interp_i
            seg_ease = _swap_easing(ease_i)
        reversed_data.append((new_x, y, seg_interp, seg_ease, -hrx, hry, -hlx, hly, hrt, hlt))

    for kp, (nx, ny, interp, ease, nhlx, nhly, nhrx, nhry, nhlt, nhrt) in zip(fc.keyframe_points, reversed_data):
        kp.co = (nx, ny)
        kp.interpolation = interp
        if interp not in {"LINEAR", "CONSTANT"}:
            kp.easing = ease
        if interp == "BEZIER":
            kp.handle_left_type = nhlt
            kp.handle_right_type = nhrt
            if nhlt not in {"AUTO", "AUTO_CLAMPED"}:
                kp.handle_left = (nx + nhlx, ny + nhly)
            if nhrt not in {"AUTO", "AUTO_CLAMPED"}:
                kp.handle_right = (nx + nhrx, ny + nhry)
    fc.update()


class SNAPMOTION_OT_play_preview(bpy.types.Operator):
    """Toggle viewport animation playback from current or start frame"""

    bl_idname = "snap_motion.play_preview"
    bl_label = "Play / Stop"

    def execute(self, context):
        compat.play_animation_safe(context)
        return {"FINISHED"}


class SNAPMOTION_OT_reverse_motion(bpy.types.Operator):
    """Reverse keyframes of selected object(s) (including camera lens keys)"""

    bl_idname = "snap_motion.reverse_motion"
    bl_label = "Reverse"
    bl_options = {"REGISTER", "UNDO"}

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

        reversed_count = 0
        user_touched = []
        seen_actions = set()
        for obj in selected:
            targets = au.find_all_sm_rigs(obj) or [obj]
            for target in targets:
                bounds = au.get_keyframe_bounds(target, include_data=True)
                if not bounds:
                    continue
                f_min, f_max = bounds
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
                        _reverse_fcurve(fc, f_min, f_max)
                reversed_count += 1

        if reversed_count == 0:
            self.report({"WARNING"}, "No keyframes found on selection.")
            return {"CANCELLED"}
        if user_touched:
            self.report({"WARNING"}, f"Reversed {reversed_count} object(s) (included non-SM Action: {', '.join(user_touched)})")
        else:
            self.report({"INFO"}, f"Reversed animation on {reversed_count} object(s)")
        return {"FINISHED"}


class SNAPMOTION_OT_toggle_loop(bpy.types.Operator):
    """Toggle infinite Cycles loop modifier on selected object(s) (including camera lens)"""

    bl_idname = "snap_motion.toggle_loop"
    bl_label = "Loop"
    bl_options = {"REGISTER", "UNDO"}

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

        added = 0
        removed = 0
        user_touched = []
        seen_actions = set()
        for obj in selected:
            targets = au.find_all_sm_rigs(obj) or [obj]
            for target in targets:
                for a in au.get_anim_targets(target):
                    ad = getattr(a, "animation_data", None)
                    act = ad.action if ad else None
                    slot = getattr(ad, "action_slot", None) if ad else None
                    slot_id = getattr(slot, "identifier", "") if slot else ""
                    key = (act.name, getattr(getattr(act, "library", None), "filepath", ""), slot_id) if act else None
                    if act is None or key in seen_actions or not au.get_action_fcurves(a):
                        continue
                    seen_actions.add(key)
                    if not (act.get("_sm_action") or act.get("_lm_action_uid")):
                        user_touched.append(act.name)
                    if au.has_cycles_modifier(a):
                        removed += au.remove_cycles_modifiers(a)
                    else:
                        added += au.add_cycles_modifier(a, "REPEAT")

        if added == 0 and removed == 0:
            self.report({"WARNING"}, "No keyframes found on selection.")
            return {"CANCELLED"}
        msg = "Enabled loop" if added > 0 else "Disabled loop"
        if user_touched:
            self.report({"WARNING"}, f"{msg} (included non-SM Action: {', '.join(user_touched)})")
        else:
            self.report({"INFO"}, msg)
        return {"FINISHED"}


classes = (
    SNAPMOTION_OT_play_preview,
    SNAPMOTION_OT_reverse_motion,
    SNAPMOTION_OT_toggle_loop,
)
