"""One-click operators for generating and managing pure animations."""

import bpy
from bpy.props import IntProperty, StringProperty, FloatProperty
from mathutils import Vector

from .core import anim_utils as au
from .core import gn_utils as gu
from .core import motion_tokens as mt
from .core import stagger as st
from .presets import get_preset, get_preset_category


def _resolve_camera_and_focus(context, selected_objs):
    """Find target camera and focus point for camera presets."""
    cam = next((o for o in selected_objs if o.type == "CAMERA"), None)
    if cam is None:
        cam = context.scene.camera
    subjects = [o for o in selected_objs if o.type != "CAMERA" and not au.is_sm_rig(o)]
    if subjects:
        focus = sum((au.get_world_bbox_info(o)[0] for o in subjects), Vector((0.0, 0.0, 0.0))) / len(subjects)
    else:
        focus = context.scene.cursor.location.copy()
    return cam, focus


class SNAPMOTION_OT_apply_preset(bpy.types.Operator):
    """Generate this animation with a single click"""

    bl_idname = "snap_motion.apply_preset"
    bl_label = "Apply Animation"
    bl_options = {"REGISTER", "UNDO"}

    preset_id: StringProperty(name="Preset ID")

    @classmethod
    def description(cls, context, properties):
        preset = get_preset(properties.preset_id)
        if preset:
            return f"{preset['name']} — {preset['desc']} (One Click)"
        return "Apply animation preset"

    def execute(self, context):
        props = context.scene.snap_motion
        preset = get_preset(self.preset_id)
        if preset is None:
            self.report({"ERROR"}, f"Unknown preset: {self.preset_id}")
            return {"CANCELLED"}

        cat_id = get_preset_category(self.preset_id)
        selected = list(context.selected_objects)
        base_frame = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
        dur = mt.duration_frames(props, context.scene, min_frames=4)

        # ---- Magic FX presets (one-click procedural Geometry Nodes + animation) ----
        if cat_id == "MAGIC":
            created, msg = preset["func"](context, selected, props)
            if not created:
                self.report({"WARNING"}, msg)
                return {"CANCELLED"}

            props.last_preset_name = preset["name"]
            props.last_preset_id = self.preset_id
            # Select the primary generated FX object so Live Controls appear immediately!
            if self.preset_id in {"soft_balls", "bubbles_on_path", "projector", "ice_off", "the_tornado", "ripples", "gear_platform", "easy_grid", "wave_landscape", "trail_gen"}:
                bpy.ops.object.select_all(action="DESELECT")
                for c in created:
                    if c.name in bpy.data.objects:
                        c.select_set(True)
                context.view_layer.objects.active = created[0]

            if props.auto_play:
                context.scene.frame_set(base_frame)
                if not context.screen.is_animation_playing:
                    bpy.ops.screen.animation_play()

            self.report({"INFO"}, msg)
            return {"FINISHED"}

        # ---- Camera presets ----
        if cat_id == "CAMERA":
            cam, focus = _resolve_camera_and_focus(context, selected)
            if cam is None:
                self.report({"WARNING"}, "No camera selected or set as active scene camera.")
                return {"CANCELLED"}

            # Never wipe existing user keyframes on a camera
            if au.has_user_animation(cam):
                self.report({"WARNING"}, f"'{cam.name}' already has user keyframes. Clear or duplicate it first.")
                return {"CANCELLED"}

            # Camera presets run directly on camera for exact framing & aim math
            au.clear_object_animation(cam)
            au.restore_rest_state(cam)
            au.ensure_rest_state(cam)
            au.ensure_euler_mode(cam)
            ctx_data = {
                "context": context,
                "raw_object": cam,
                "focus_point": focus,
                "index": 0,
                "total": 1,
                "group_center": focus,
            }
            preset["func"](cam, base_frame, dur, props, ctx_data)
            au.tag_sm_action(cam)
            cam[au.PRESET_TAG] = self.preset_id
            props.last_preset_name = preset["name"]
            props.last_preset_id = self.preset_id

            if props.auto_play:
                context.scene.frame_set(base_frame)
                if not context.screen.is_animation_playing:
                    bpy.ops.screen.animation_play()

            self.report({"INFO"}, f"Applied '{preset['name']}' to {cam.name}")
            return {"FINISHED"}

        # ---- Object presets ----
        if not selected:
            self.report({"WARNING"}, "Select one or more objects first.")
            return {"CANCELLED"}

        # Separate optional curve for Follow Curve preset
        curve_obj = None
        anim_objs = []
        for obj in selected:
            if self.preset_id == "follow_curve" and obj.type == "CURVE" and curve_obj is None:
                curve_obj = obj
            else:
                anim_objs.append(obj)

        if not anim_objs:
            self.report({"WARNING"}, "Select at least one object alongside your curve.")
            return {"CANCELLED"}

        # Avoid double-animating a parent rig and its child together
        selected_set = set(anim_objs)
        top_objs = [o for o in anim_objs if not (au.is_sm_rig(o.parent) and o.parent in selected_set)]
        ordered = st.sort_objects_for_stagger(top_objs, context, props.stagger_order, props.random_seed)
        starts = st.compute_start_frames(len(ordered), base_frame, props.stagger_frames, duration=dur)

        group_center = sum((o.matrix_world.translation for o in ordered), Vector((0.0, 0.0, 0.0))) / len(ordered)
        ctx_data = {
            "context": context,
            "total": len(ordered),
            "group_center": group_center,
            "curve": curve_obj,
        }

        created_targets = []
        skipped_user_anim = []
        for idx, obj in enumerate(ordered):
            # With Safe Rig off, never destroy existing user keyframes
            if not props.use_rig and au.has_user_animation(obj):
                skipped_user_anim.append(obj.name)
                continue
            target = au.get_target_for_animation(
                obj,
                context,
                use_rig=props.use_rig,
                stack_layer=props.stack_layer,
            )
            if not props.stack_layer:
                au.clear_object_animation(target)
                au.restore_rest_state(target)
            au.ensure_euler_mode(target)

            ctx_data["index"] = idx
            ctx_data["raw_object"] = obj
            preset["func"](target, starts[idx], dur, props, ctx_data)
            au.tag_sm_action(target)
            target[au.PRESET_TAG] = self.preset_id
            created_targets.append(target)

        if not created_targets:
            self.report({"WARNING"}, "Selected object(s) have user keyframes. Enable Safe Rig to animate non-destructively.")
            return {"CANCELLED"}
        if skipped_user_anim:
            self.report({"WARNING"}, f"Skipped user-keyed object(s): {', '.join(skipped_user_anim)}")

        # Keep user's original objects cleanly selected (avoid annoying rig selection swap)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in ordered:
            if obj.name in bpy.data.objects:
                obj.select_set(True)
        if ordered:
            context.view_layer.objects.active = ordered[0]

        props.last_preset_name = preset["name"]
        props.last_preset_id = self.preset_id

        # Ensure timeline end comfortably fits staggered animation
        max_end = None
        for t in created_targets:
            b = au.get_keyframe_bounds(t)
            if b is not None:
                max_end = b[1] if max_end is None else max(max_end, b[1])
        if max_end is not None and max_end > context.scene.frame_end:
            context.scene.frame_end = int(max_end) + 12

        if props.auto_play:
            context.scene.frame_set(base_frame)
            if not context.screen.is_animation_playing:
                bpy.ops.screen.animation_play()

        count = len(ordered)
        noun = "object" if count == 1 else "objects"
        self.report({"INFO"}, f"Applied '{preset['name']}' to {count} {noun}")
        return {"FINISHED"}


class SNAPMOTION_OT_clear_motion(bpy.types.Operator):
    """Remove SnapMotion animations & rigs and restore original transforms"""

    bl_idname = "snap_motion.clear_motion"
    bl_label = "Clear"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected = list(context.selected_objects)
        if not selected:
            self.report({"WARNING"}, "Select object(s) to clear.")
            return {"CANCELLED"}

        for name in [o.name for o in selected]:
            obj = bpy.data.objects.get(name)
            if obj:
                gu.clear_fx_on_object(obj)
            obj = bpy.data.objects.get(name)
            if obj:
                au.clear_all_sm_motion(obj, context)

        self.report({"INFO"}, f"Cleared animation on {len(selected)} object(s)")
        return {"FINISHED"}


def _swap_easing(easing):
    if easing == "EASE_IN":
        return "EASE_OUT"
    if easing == "EASE_OUT":
        return "EASE_IN"
    return easing


def _reverse_fcurve(fc, f_min, f_max):
    """Reverse an F-curve while shifting segment interpolation/easing and swapping IN/OUT."""
    kps = list(fc.keyframe_points)
    n = len(kps)
    if n < 2:
        return
    # Snapshot original keys in chronological order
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

    # Old key i moves to new index j = n - 1 - i; segment after new key j
    # corresponds to reversed segment (i-1 -> i), governed by orig[i-1].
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

        reversed_count = 0
        for obj in selected:
            target = au.find_sm_rig(obj) or obj
            bounds = au.get_keyframe_bounds(target, include_data=True)
            if not bounds:
                continue
            f_min, f_max = bounds
            for anim_id in au.get_anim_targets(target):
                for fc in au.get_action_fcurves(anim_id):
                    _reverse_fcurve(fc, f_min, f_max)
            reversed_count += 1

        if reversed_count == 0:
            self.report({"WARNING"}, "No keyframes found on selection.")
            return {"CANCELLED"}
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

        added = 0
        removed = 0
        for obj in selected:
            target = au.find_sm_rig(obj) or obj
            anim_ids = au.get_anim_targets(target)
            if not any(au.get_action_fcurves(a) for a in anim_ids):
                continue
            if any(au.has_cycles_modifier(a) for a in anim_ids):
                for a in anim_ids:
                    removed += au.remove_cycles_modifiers(a)
            else:
                for a in anim_ids:
                    added += au.add_cycles_modifier(a, "REPEAT")

        if added == 0 and removed == 0:
            self.report({"WARNING"}, "No keyframes found on selection.")
            return {"CANCELLED"}
        msg = "Enabled loop" if added > 0 else "Disabled loop"
        self.report({"INFO"}, msg)
        return {"FINISHED"}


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

        count = 0
        for obj in selected:
            target = au.find_sm_rig(obj) or obj
            bounds = au.get_keyframe_bounds(target, include_data=True)
            if not bounds:
                continue
            f_min = bounds[0]
            for anim_id in au.get_anim_targets(target):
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
        self.report({"INFO"}, f"{label} {count} object(s)")
        return {"FINISHED"}


class SNAPMOTION_OT_bake_rigs(bpy.types.Operator):
    """Bake SnapMotion rig animation directly onto selected objects and delete empties"""

    bl_idname = "snap_motion.bake_rigs"
    bl_label = "Bake"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        selected = list(context.selected_objects)
        rigged = [o for o in selected if au.find_sm_rig(o) is not None and not au.is_sm_rig(o)]
        if not rigged:
            self.report({"WARNING"}, "No SnapMotion rigs found on selection.")
            return {"CANCELLED"}

        # Compute global frame range across EVERY rig in each object's parent chain (supports stacking!)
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
        orig_frame = context.scene.frame_current

        # Remember which objects already had user-created actions before baking
        had_user_keys = {obj.name: au.has_user_animation(obj) for obj in rigged}

        # Sample world transforms directly (version-proof across 4.2 - 5.2+)
        samples = {obj.name: [] for obj in rigged}
        for f in range(f_start_i, f_end_i + 1):
            context.scene.frame_set(f)
            for obj in rigged:
                samples[obj.name].append((f, obj.matrix_world.copy()))

        # Unwrap rigs & write baked basis keyframes with continuous Euler unwrapping
        for obj in rigged:
            au.clear_all_sm_motion(obj, context)
            au.ensure_euler_mode(obj)
            prev = None
            for f, mat in samples[obj.name]:
                # Evaluate animated parent transform at frame f before setting matrix_world
                context.scene.frame_set(f)
                obj.matrix_world = mat
                # Use matrix_basis (NOT matrix_local) so parent_inverse is never double-applied!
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
            au.set_all_curves_interpolation(obj, "BEZIER", "AUTO")
            # Never claim ownership of an action that contained user keys prior to baking
            if not had_user_keys.get(obj.name):
                au.tag_sm_action(obj)

        context.scene.frame_set(orig_frame)
        self.report({"INFO"}, f"Baked {len(rigged)} object(s) ({f_start_i}–{f_end_i}f)")
        return {"FINISHED"}


class SNAPMOTION_OT_play_preview(bpy.types.Operator):
    """Toggle viewport animation playback from current or start frame"""

    bl_idname = "snap_motion.play_preview"
    bl_label = "Play / Stop"

    def execute(self, context):
        bpy.ops.screen.animation_play()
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
    SNAPMOTION_OT_apply_preset,
    SNAPMOTION_OT_clear_motion,
    SNAPMOTION_OT_reverse_motion,
    SNAPMOTION_OT_toggle_loop,
    SNAPMOTION_OT_retime,
    SNAPMOTION_OT_bake_rigs,
    SNAPMOTION_OT_play_preview,
    SNAPMOTION_OT_set_duration,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
