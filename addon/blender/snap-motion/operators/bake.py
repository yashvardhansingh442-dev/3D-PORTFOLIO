"""Safe Bake operator — new Action, constraint & shear preflight protection."""

import bpy

from ..core.animation import anim_utils as au
from ..core.scene import ownership


class SNAPMOTION_OT_bake_rigs(bpy.types.Operator):
    """Bake SnapMotion rig animation directly onto selected objects into a new Action"""

    bl_idname = "snap_motion.bake_rigs"
    bl_label = "Bake"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected = list(context.selected_objects)
        rigged = [o for o in selected if au.find_sm_rig(o) is not None and not au.is_sm_rig(o)]
        if not rigged:
            self.report({"WARNING"}, "No SnapMotion rigs found on selection.")
            return {"CANCELLED"}

        f_start = None
        f_end = None
        for obj in rigged:
            for rig in au.find_all_sm_rigs(obj):
                b = au.get_keyframe_bounds(rig)
                if b:
                    f_start = b[0] if f_start is None else min(f_start, b[0])
                    f_end = b[1] if f_end is None else max(f_end, b[1])

        if f_start is None or f_end is None:
            self.report({"WARNING"}, "No keyframes found to bake.")
            return {"CANCELLED"}

        f_start_i = int(round(f_start))
        f_end_i = int(round(f_end))
        # Ensure clean Undo & predictable frame state before sampling
        orig_frame = context.scene.frame_current

        # Preflight BEFORE any datablock mutation (zero side-effects on cancelled bake!)
        for obj in rigged:
            live_cons = [c for c in obj.constraints if not c.mute and not c.name.startswith("SM_")]
            for rig in au.find_all_sm_rigs(obj):
                live_cons.extend(c for c in rig.constraints if not c.mute and not c.name.startswith("SM_"))
            if live_cons:
                self.report(
                    {"WARNING"},
                    f"'{obj.name}' has active constraint(s) ({', '.join(c.name for c in live_cons)}). Mute or apply constraints before baking.",
                )
                return {"CANCELLED"}
            p = obj.parent
            while p is not None:
                if not au.is_sm_rig(p):
                    sx, sy, sz = (abs(v) for v in p.scale)
                    if max(sx, sy, sz) - min(sx, sy, sz) > 1e-3:
                        rigs_between = au.find_all_sm_rigs(obj)
                        if any(abs(r.rotation_euler.x) + abs(r.rotation_euler.y) + abs(r.rotation_euler.z) > 1e-4 for r in rigs_between):
                            self.report(
                                {"WARNING"},
                                f"'{obj.name}' sits under non-uniformly scaled parent '{p.name}' with rotated animation; baking would lose shear.",
                            )
                            return {"CANCELLED"}
                p = p.parent

        # Pause active viewport playback cleanly before mutating/sampling frames
        screen = getattr(context, "screen", None)
        if screen is not None and getattr(screen, "is_animation_playing", False):
            try:
                bpy.ops.screen.animation_cancel(restore_frame=False)
            except Exception:
                pass

        # Preflight passed — protect pre-existing user Actions now
        orig_actions = {}
        for obj in rigged:
            ad = getattr(obj, "animation_data", None)
            if ad and ad.action:
                orig_actions[obj.name] = ad.action
                ad.action.use_fake_user = True

        samples = {obj.name: [] for obj in rigged}
        lens_samples = {obj.name: [] for obj in rigged if obj.type == "CAMERA" and obj.data}
        for f in range(f_start_i, f_end_i + 1):
            context.scene.frame_set(f)
            for obj in rigged:
                samples[obj.name].append((f, obj.matrix_world.copy()))
                if obj.name in lens_samples:
                    lens_samples[obj.name].append((f, float(obj.data.lens)))

        for obj in rigged:
            au.clear_all_sm_motion(obj, context)
            ad = obj.animation_data_create()
            bake_act = bpy.data.actions.new(name=f"LM_Bake_{obj.name}")
            ad.action = bake_act
            prev_mode = obj.rotation_mode

            if prev_mode == "QUATERNION":
                # Preserve QUATERNION natively with hemisphere sign continuity
                prev_q = None
                for f, mat in samples[obj.name]:
                    context.scene.frame_set(f)
                    obj.matrix_world = mat
                    q = obj.matrix_basis.to_quaternion()
                    if prev_q is not None and q.dot(prev_q) < 0.0:
                        q = -q
                    prev_q = q.copy()
                    obj.rotation_quaternion = q
                    obj.keyframe_insert(data_path="location", frame=f)
                    obj.keyframe_insert(data_path="rotation_quaternion", frame=f)
                    obj.keyframe_insert(data_path="scale", frame=f)
            elif prev_mode == "AXIS_ANGLE":
                # Preserve AXIS_ANGLE natively with sign continuity
                prev_q = None
                for f, mat in samples[obj.name]:
                    context.scene.frame_set(f)
                    obj.matrix_world = mat
                    q = obj.matrix_basis.to_quaternion()
                    if prev_q is not None and q.dot(prev_q) < 0.0:
                        q = -q
                    prev_q = q.copy()
                    axis, angle = q.to_axis_angle()
                    obj.rotation_axis_angle = (angle, axis.x, axis.y, axis.z)
                    obj.keyframe_insert(data_path="location", frame=f)
                    obj.keyframe_insert(data_path="rotation_axis_angle", frame=f)
                    obj.keyframe_insert(data_path="scale", frame=f)
            else:
                au.ensure_euler_mode(obj)
                prev = None
                for f, mat in samples[obj.name]:
                    context.scene.frame_set(f)
                    obj.matrix_world = mat
                    basis_rot = (
                        obj.matrix_basis.to_euler(obj.rotation_mode)
                        if prev is None
                        else obj.matrix_basis.to_euler(obj.rotation_mode, prev)
                    )
                    prev = basis_rot.copy()
                    obj.rotation_euler = basis_rot
                    obj.keyframe_insert(data_path="location", frame=f)
                    obj.keyframe_insert(data_path="rotation_euler", frame=f)
                    obj.keyframe_insert(data_path="scale", frame=f)

            if obj.name in lens_samples:
                for f, lens_val in lens_samples[obj.name]:
                    obj.data.lens = lens_val
                    obj.data.keyframe_insert(data_path="lens", frame=f)
                au.set_all_curves_interpolation(obj.data, "BEZIER", "AUTO")
                ownership.record_action_ownership(obj.data, legacy_sm=True)

            au.set_all_curves_interpolation(obj, "BEZIER", "AUTO")
            ownership.record_action_ownership(obj, legacy_sm=True)
            if obj.name in orig_actions:
                obj["_lm_orig_action_name"] = orig_actions[obj.name].name

        context.scene.frame_set(orig_frame)
        self.report({"INFO"}, f"Baked {len(rigged)} object(s) to new Action ({f_start_i}–{f_end_i}f)")
        return {"FINISHED"}


classes = (SNAPMOTION_OT_bake_rigs,)
