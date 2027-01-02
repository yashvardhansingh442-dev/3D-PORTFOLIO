"""Apply operators for Classic, Magic FX, Camera, and Pro 56 motions."""

import bpy
from bpy.props import StringProperty
from mathutils import Vector

from ..core.animation import anim_utils as au
from ..core.animation import motion_tokens as mt
from ..core.composition import stagger as st
from ..core.scene import compatibility as compat
from ..core.scene import ownership
from ..presets import get_preset, get_preset_category
from ..presets.curated_50 import DISPLAY_NAMES

SM_PRESET_KEYS = (
    "duration",
    "intensity",
    "easing",
    "direction",
    "axis",
    "amplitude",
    "overshoot",
    "stiffness",
    "damping",
    "frequency",
    "phase",
    "loop",
    "reverse",
    "bounce",
    "bounces",
    "gravity",
    "air_drag",
    "friction",
    "physics_material",
    "stagger_frames",
    "stagger_mode",
    "stagger_overlap",
    "stagger_order",
    "random_seed",
)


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

        # ---- Magic FX presets ----
        if cat_id == "MAGIC":
            created, msg = preset["func"](context, selected, props)
            if not created:
                self.report({"WARNING"}, msg)
                return {"CANCELLED"}

            props.last_preset_name = preset["name"]
            props.last_preset_id = self.preset_id
            props.last_start_frame = int(base_frame)
            props.has_last_start_frame = True

            if self.preset_id in {
                "soft_balls",
                "bubbles_on_path",
                "projector",
                "ice_off",
                "the_tornado",
                "ripples",
                "gear_platform",
                "easy_grid",
                "wave_landscape",
                "trail_gen",
                "path_stream",
                "ring_fan",
            }:
                bpy.ops.object.select_all(action="DESELECT")
                for c in created:
                    if c.name in bpy.data.objects:
                        c.select_set(True)
                context.view_layer.objects.active = created[0]

            if props.auto_play:
                compat.play_animation_safe(context, start_frame=base_frame)

            self.report({"INFO"}, msg)
            return {"FINISHED"}

        # ---- Camera presets ----
        if cat_id == "CAMERA":
            cam, focus = _resolve_camera_and_focus(context, selected)
            if cam is None:
                self.report({"WARNING"}, "No camera selected or set as active scene camera.")
                return {"CANCELLED"}

            if au.has_user_animation(cam):
                self.report({"WARNING"}, f"'{cam.name}' already has user keyframes. Clear or duplicate it first.")
                return {"CANCELLED"}

            au.clear_object_animation(cam)
            au.restore_rest_state(cam)
            au.ensure_rest_state(cam)
            au.ensure_euler_mode(cam)
            context.view_layer.update()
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
            props.last_start_frame = int(base_frame)
            props.has_last_start_frame = True

            if props.auto_play:
                compat.play_animation_safe(context, start_frame=base_frame)

            self.report({"INFO"}, f"Applied '{preset['name']}' to {cam.name}")
            return {"FINISHED"}

        # ---- Object presets ----
        if not selected:
            self.report({"WARNING"}, "Select one or more objects first.")
            return {"CANCELLED"}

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

        selected_set = set(anim_objs)
        top_objs = [o for o in anim_objs if not (au.is_sm_rig(o.parent) and o.parent in selected_set)]
        ordered = st.sort_objects_for_stagger(top_objs, context, props.stagger_order, props.random_seed)
        stag_val = props.stagger_overlap if props.stagger_mode == "OVERLAP" else props.stagger_frames
        starts = st.compute_start_frames(len(ordered), base_frame, stag_val, mode=props.stagger_mode, duration=dur)

        group_center = sum((o.matrix_world.translation for o in ordered), Vector((0.0, 0.0, 0.0))) / len(ordered)
        ctx_data = {
            "context": context,
            "total": len(ordered),
            "group_center": group_center,
            "curve": curve_obj,
        }

        created_targets = []
        skipped_user_anim = []
        tx_uid = ownership.new_uid()
        with ownership.Transaction(tx_uid, context=context) as tx:
            for idx, obj in enumerate(ordered):
                if not props.use_rig and au.has_user_animation(obj):
                    skipped_user_anim.append(obj.name)
                    continue
                tx.record_parent(obj)
                target = au.get_target_for_animation(
                    obj,
                    context,
                    use_rig=props.use_rig,
                    stack_layer=props.stack_layer,
                    stage="DETAIL",
                    uid=tx_uid if props.use_rig else "",
                    system_id=self.preset_id,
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
            tx.commit()

        if not created_targets:
            self.report({"WARNING"}, "Selected object(s) have user keyframes. Enable Keep Original to animate non-destructively.")
            return {"CANCELLED"}
        if skipped_user_anim:
            self.report({"WARNING"}, f"Skipped user-keyed object(s): {', '.join(skipped_user_anim)}")

        bpy.ops.object.select_all(action="DESELECT")
        for obj in ordered:
            if obj.name in bpy.data.objects:
                obj.select_set(True)
        if ordered:
            context.view_layer.objects.active = ordered[0]

        props.last_preset_name = preset["name"]
        props.last_preset_id = self.preset_id
        props.last_start_frame = int(base_frame)
        props.has_last_start_frame = True

        max_end = None
        for t in created_targets:
            b = au.get_keyframe_bounds(t)
            if b is not None:
                max_end = b[1] if max_end is None else max(max_end, b[1])
        if max_end is not None and max_end > context.scene.frame_end:
            context.scene.frame_end = int(max_end) + 12

        if props.auto_play:
            compat.play_animation_safe(context, start_frame=base_frame)

        count = len(ordered)
        noun = "object" if count == 1 else "objects"
        self.report({"INFO"}, f"Applied '{preset['name']}' to {count} {noun}")
        return {"FINISHED"}


class SNAPMOTION_OT_apply_pro_motion(bpy.types.Operator):
    """Apply one of the 56 Pro motion behaviours using SnapMotion's one-click rig"""

    bl_idname = "snap_motion.apply_pro_motion"
    bl_label = "Apply Pro Motion"
    bl_options = {"REGISTER", "UNDO"}

    motion_id: StringProperty(name="Motion ID")

    @classmethod
    def description(cls, context, properties):
        from ..presets import pro_library as pl
        meta = pl.get_motion(properties.motion_id)
        if meta:
            return f"{meta['number']:02d}. {DISPLAY_NAMES.get(meta['id'], meta['name'])} — {meta['desc']}"
        return "Apply Pro motion behaviour"

    def execute(self, context):
        from ..presets import pro_library as pl

        props = context.scene.snap_motion
        meta = pl.get_motion(self.motion_id)
        if meta is None:
            self.report({"ERROR"}, f"Unknown Pro motion: {self.motion_id}")
            return {"CANCELLED"}
        if meta.get("requires_camera") and context.scene.camera is None:
            self.report({"WARNING"}, f"'{DISPLAY_NAMES.get(meta['id'], meta['name'])}' requires an active scene camera.")
            return {"CANCELLED"}

        selected = list(context.selected_objects)
        if not selected:
            self.report({"WARNING"}, "Select one or more objects first.")
            return {"CANCELLED"}

        base_frame = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
        dur = mt.duration_frames(props, context.scene, min_frames=4)
        selected_set = set(selected)
        top_objs = [o for o in selected if not (au.is_sm_rig(o.parent) and o.parent in selected_set)]
        ordered = st.sort_objects_for_stagger(top_objs, context, props.stagger_order, props.random_seed)
        stag_val = props.stagger_overlap if props.stagger_mode == "OVERLAP" else props.stagger_frames
        starts = st.compute_start_frames(len(ordered), base_frame, stag_val, mode=props.stagger_mode, duration=dur)
        group_center = sum((o.matrix_world.translation for o in ordered), Vector((0.0, 0.0, 0.0))) / len(ordered)

        cfg = {k: getattr(props, k) for k in SM_PRESET_KEYS if hasattr(props, k)}
        # PRO56 loop is controlled exclusively by props.loop (auto_loop toggle is hidden on PRO56)
        cfg["loop"] = bool(props.loop)

        created_targets = []
        skipped_user_anim = []
        tx_uid = ownership.new_uid()
        with ownership.Transaction(tx_uid, context=context) as tx:
            for idx, obj in enumerate(ordered):
                if not props.use_rig and au.has_user_animation(obj):
                    skipped_user_anim.append(obj.name)
                    continue
                tx.record_parent(obj)
                target = au.get_target_for_animation(
                    obj,
                    context,
                    use_rig=props.use_rig,
                    stack_layer=props.stack_layer,
                    stage="DETAIL",
                    uid=tx_uid if props.use_rig else "",
                    system_id=self.motion_id,
                )
                if not props.stack_layer:
                    au.clear_object_animation(target)
                    au.restore_rest_state(target)
                au.ensure_euler_mode(target)
                rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
                context.view_layer.update()
                foot = au.get_foot_offset(obj)
                ctx = {
                    "context": context,
                    "rest_loc": rest_loc,
                    "rest_rot": rest_rot,
                    "rest_scale": rest_scale,
                    "obj_size": au.get_effective_size(target),
                    "index": idx,
                    "total": len(ordered),
                    "group_center": group_center,
                    "base_start": base_frame,
                    "cfg": cfg,
                    "foot": foot,
                }
                pl.execute_motion(self.motion_id, target, starts[idx], dur, cfg, ctx)
                au.tag_sm_action(target)
                target[au.PRESET_TAG] = self.motion_id
                created_targets.append(target)
            tx.commit()

        if not created_targets:
            self.report({"WARNING"}, "Selected object(s) have user keyframes. Enable Keep Original to animate non-destructively.")
            return {"CANCELLED"}
        if skipped_user_anim:
            self.report({"WARNING"}, f"Skipped user-keyed object(s): {', '.join(skipped_user_anim)}")

        max_end = max((au.get_keyframe_bounds(t)[1] for t in created_targets if au.get_keyframe_bounds(t)), default=None)
        if max_end is not None and max_end > context.scene.frame_end:
            context.scene.frame_end = int(max_end) + 12

        props.last_preset_name = DISPLAY_NAMES.get(meta["id"], meta["name"])
        props.last_preset_id = self.motion_id
        props.last_start_frame = int(base_frame)
        props.has_last_start_frame = True

        if props.auto_play:
            compat.play_animation_safe(context, start_frame=base_frame)
        self.report({"INFO"}, f"Applied '{DISPLAY_NAMES.get(meta['id'], meta['name'])}' to {len(created_targets)} object(s)")
        return {"FINISHED"}


classes = (
    SNAPMOTION_OT_apply_preset,
    SNAPMOTION_OT_apply_pro_motion,
)
