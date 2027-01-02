"""Core animation utilities compatible with Blender 4.2 through 5.2+."""

import json
import bpy
from mathutils import Vector, Matrix, Euler, Quaternion

from ..scene import compatibility as compat

REST_PROP = "_sm_rest_state"
ACTION_TAG = "_sm_action"
RIG_TAG = "_sm_is_rig"
RIG_TARGET_PROP = "_sm_target_name"
ORIG_PARENT_PROP = "_sm_orig_parent"
ORIG_PARENT_INV_PROP = "_sm_orig_parent_inv"
ORIG_WORLD_PROP = "_sm_orig_world"
PRESET_TAG = "_sm_last_preset"
DIR_TAG = "_sm_direction"

DIRECTION_VECTORS = {
    "UP": Vector((0.0, 0.0, 1.0)),
    "DOWN": Vector((0.0, 0.0, -1.0)),
    "LEFT": Vector((-1.0, 0.0, 0.0)),
    "RIGHT": Vector((1.0, 0.0, 0.0)),
    "FRONT": Vector((0.0, -1.0, 0.0)),
    "BACK": Vector((0.0, 1.0, 0.0)),
}

EASING_INTERPOLATION_MAP = {
    "SMOOTH": ("BEZIER", "EASE_IN_OUT"),
    "EASE_OUT": ("CUBIC", "EASE_OUT"),
    "EASE_IN": ("CUBIC", "EASE_IN"),
    "EXPO_OUT": ("EXPO", "EASE_OUT"),
    "BACK_OUT": ("BACK", "EASE_OUT"),
    "BOUNCE_OUT": ("BOUNCE", "EASE_OUT"),
    "ELASTIC_OUT": ("ELASTIC", "EASE_OUT"),
    "LINEAR": ("LINEAR", "AUTO"),
}


# ---------------------------------------------------------------------------
# Blender 4.2 - 5.2+ F-Curve Compatibility (delegated to core.scene.compatibility)
# ---------------------------------------------------------------------------

get_action_fcurves = compat.get_action_fcurves
find_fcurve = compat.find_fcurve


def get_anim_targets(obj):
    """Return datablocks holding animation for obj (includes cam.data when keyed)."""
    if not obj:
        return []
    targets = [obj]
    if obj.type == "CAMERA" and getattr(obj, "data", None):
        if get_action_fcurves(obj.data):
            targets.append(obj.data)
    return targets


def tag_sm_action(obj):
    """Tag the active action on obj (and cam.data) as created by SnapMotion + store fingerprint."""
    from ..scene import ownership

    for target in get_anim_targets(obj):
        ad = getattr(target, "animation_data", None)
        if ad and ad.action:
            ownership.record_action_ownership(target, legacy_sm=True)


def _is_sm_action(action):
    return bool(action and action.get(ACTION_TAG))


def has_user_animation(obj):
    """True if obj (or its camera data) has an action with F-curves not created by SnapMotion."""
    if not obj:
        return False
    for target in get_anim_targets(obj):
        fcs = get_action_fcurves(target)
        if fcs:
            ad = getattr(target, "animation_data", None)
            action = ad.action if ad else None
            if not _is_sm_action(action):
                return True
    return False


def clear_object_animation(obj):
    """Safely detach active SM action (NEVER detaches USER_OWNED actions) & SM constraints."""
    from ..scene import ownership

    if not obj:
        return "NONE"
    status = "NONE"
    if obj.animation_data and obj.animation_data.action:
        status = ownership.detach_and_keep_or_remove_action(obj, legacy_sm=True)
    if obj.type == "CAMERA" and getattr(obj, "data", None) and obj.data.animation_data and obj.data.animation_data.action:
        d_status = ownership.detach_and_keep_or_remove_action(obj.data, legacy_sm=True)
        if status == "NONE":
            status = d_status
    for con in list(getattr(obj, "constraints", ())):
        if con.name.startswith("SM_"):
            obj.constraints.remove(con)
    return status


# ---------------------------------------------------------------------------
# Serialization & Rest-State Protection
# ---------------------------------------------------------------------------

def _mat_to_list(mat):
    return [list(row) for row in mat]


def _list_to_mat(data):
    return Matrix(data)


def ensure_rest_state(obj):
    """Store the object's original rest transform (all rotation modes & camera lens)."""
    if REST_PROP not in obj:
        state = {
            "location": list(obj.location),
            "rotation_euler": list(obj.rotation_euler),
            "rotation_quaternion": list(obj.rotation_quaternion),
            "rotation_axis_angle": list(obj.rotation_axis_angle),
            "rotation_mode": obj.rotation_mode,
            "scale": list(obj.scale),
        }
        if obj.type == "CAMERA" and getattr(obj, "data", None):
            state["lens"] = float(obj.data.lens)
        obj[REST_PROP] = json.dumps(state)


def get_rest_state(obj):
    """Retrieve stored rest transform (location, rotation_euler, scale, rotation_mode)."""
    if REST_PROP in obj:
        try:
            data = json.loads(obj[REST_PROP])
            rot_mode = data.get("rotation_mode", "XYZ")
            order = rot_mode if rot_mode in {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"} else "XYZ"
            return (
                Vector(data["location"]),
                Euler(data["rotation_euler"], order),
                Vector(data["scale"]),
                rot_mode,
            )
        except Exception:
            pass
    return (
        obj.location.copy(),
        obj.rotation_euler.copy(),
        obj.scale.copy(),
        obj.rotation_mode,
    )


def restore_rest_state(obj, clear_prop=False):
    """Restore object to its saved rest transform across all rotation representations."""
    if REST_PROP in obj:
        raw = obj[REST_PROP]
        try:
            data = json.loads(raw)
        except Exception:
            data = {}
        loc, rot, scale, rot_mode = get_rest_state(obj)
        obj.location = loc
        obj.rotation_mode = rot_mode
        if rot_mode == "QUATERNION":
            if "rotation_quaternion" in data:
                obj.rotation_quaternion = data["rotation_quaternion"]
            else:
                obj.rotation_quaternion = rot.to_quaternion()
        elif rot_mode == "AXIS_ANGLE":
            if "rotation_axis_angle" in data:
                obj.rotation_axis_angle = data["rotation_axis_angle"]
            else:
                axis, angle = rot.to_quaternion().to_axis_angle()
                obj.rotation_axis_angle = (angle, axis.x, axis.y, axis.z)
        else:
            obj.rotation_euler = rot
        obj.scale = scale
        if obj.type == "CAMERA" and getattr(obj, "data", None):
            if "lens" in data:
                obj.data.lens = float(data["lens"])
        if clear_prop:
            del obj[REST_PROP]


def ensure_euler_mode(obj):
    """Ensure object uses Euler rotation, losslessly converting QUATERNION and AXIS_ANGLE."""
    mode = obj.rotation_mode
    if mode in {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"}:
        return
    q = None
    if mode == "QUATERNION":
        q = obj.rotation_quaternion.copy()
    elif mode == "AXIS_ANGLE":
        angle, ax, ay, az = obj.rotation_axis_angle
        axis = Vector((ax, ay, az))
        if axis.length > 1e-8:
            q = Quaternion(axis.normalized(), angle)
        else:
            q = Quaternion((1.0, 0.0, 0.0, 0.0))
    obj.rotation_mode = "XYZ"
    if q is not None:
        obj.rotation_euler = q.to_euler("XYZ")


# ---------------------------------------------------------------------------
# Geometry & Bounding Box Helpers
# ---------------------------------------------------------------------------

def get_world_bbox_info(obj):
    """Return (center_world, size_world, min_z_world, max_dim) for an object."""
    if hasattr(obj, "bound_box") and obj.bound_box:
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        min_v = Vector((min(xs), min(ys), min(zs)))
        max_v = Vector((max(xs), max(ys), max(zs)))
        size = max_v - min_v
        center = (min_v + max_v) * 0.5
        max_dim = max(size.x, size.y, size.z, 0.5)
        return center, size, min_v.z, max_dim
    loc = obj.matrix_world.translation.copy()
    return loc, Vector((1.0, 1.0, 1.0)), loc.z - 0.5, 1.0


def get_hierarchy_world_bbox_info(obj):
    """Return (center_world, size_world, min_z_world, max_dim) aggregating child meshes.

    Skips generated SM_FX_ helper objects so effects do not distort product bounds.
    """
    pts = []
    stack = [obj]
    seen = set()
    while stack:
        curr = stack.pop()
        if curr is None or curr.name in seen:
            continue
        seen.add(curr.name)
        if curr is not obj and curr.name.startswith("SM_FX_"):
            continue
        if curr.type in {"MESH", "CURVE", "FONT"} and hasattr(curr, "bound_box") and curr.bound_box:
            pts.extend(curr.matrix_world @ Vector(c) for c in curr.bound_box)
        for ch in getattr(curr, "children", ()):
            stack.append(ch)
    if not pts:
        return get_world_bbox_info(obj)
    xs = [c.x for c in pts]
    ys = [c.y for c in pts]
    zs = [c.z for c in pts]
    min_v = Vector((min(xs), min(ys), min(zs)))
    max_v = Vector((max(xs), max(ys), max(zs)))
    size = max_v - min_v
    center = (min_v + max_v) * 0.5
    max_dim = max(size.x, size.y, size.z, 0.5)
    return center, size, min_v.z, max_dim


def get_foot_offset(obj):
    """Return distance from object's world origin down to the lowest point of its mesh hierarchy."""
    _, _, min_z, _ = get_hierarchy_world_bbox_info(obj)
    return obj.matrix_world.translation.z - min_z


def get_effective_size(obj):
    """Return a sensible scale-normalized motion distance unit (unwraps nested rigs)."""
    from ..composition import layers

    curr = obj
    seen = set()
    while curr is not None and (curr.get(RIG_TAG) or layers.is_layer(curr)) and curr.children and curr.name not in seen:
        seen.add(curr.name)
        curr = curr.children[0]
    if curr is None:
        return 1.0
    _, _, _, max_dim = get_world_bbox_info(curr)
    return max(max_dim, 0.5)


def get_motion_distance(obj, intensity=1.0, base_multiplier=2.2):
    """Scale travel distance intuitively relative to object dimensions."""
    return get_effective_size(obj) * base_multiplier * intensity


def get_direction_vector(direction, custom_axis=None):
    """Convert UI direction key into a normalized Vector."""
    if custom_axis is not None:
        return custom_axis.normalized()
    return DIRECTION_VECTORS.get(direction, Vector((0.0, 0.0, 1.0))).copy()


# ---------------------------------------------------------------------------
# Non-Destructive Motion Rig Wrapper
# ---------------------------------------------------------------------------

def is_sm_rig(obj):
    return bool(obj and obj.type == "EMPTY" and obj.get(RIG_TAG))


def find_all_sm_rigs(obj):
    """Return every SnapMotion rig empty in obj's parent chain (innermost to outermost)."""
    rigs = []
    if is_sm_rig(obj):
        rigs.append(obj)
    parent = obj.parent
    while parent is not None:
        if is_sm_rig(parent):
            rigs.append(parent)
        parent = parent.parent
    return rigs


def find_sm_rig(obj):
    """Return the SnapMotion rig empty controlling obj, if any."""
    if is_sm_rig(obj):
        return obj
    parent = obj.parent
    while parent is not None:
        if is_sm_rig(parent):
            return parent
        parent = parent.parent
    return None


def get_target_for_animation(obj, context, use_rig=True, stack_layer=False, stage="DETAIL", uid="", system_id=""):
    """Return the object that will receive animation keyframes.

    When use_rig=True, wraps the object in a clean world-aligned Empty rig so
    the user's original transforms stay untouched and can be cleared instantly.
    When stack_layer=True, delegates insertion ordering to core.composition.layers
    so stage ordering (PRESENTATION > FORMATION > PARTS > DETAIL > subject) holds.
    """
    from ..composition import layers

    if not use_rig:
        ensure_rest_state(obj)
        ensure_euler_mode(obj)
        return obj

    # Reuse existing rig unless stacking a new layer
    existing_rig = obj if is_sm_rig(obj) else (obj.parent if is_sm_rig(obj.parent) else None)
    if existing_rig and not stack_layer:
        ensure_euler_mode(existing_rig)
        return existing_rig

    # Determine wrap target obeying stage ordering when stacking
    wrap_target = layers.get_stage_insertion_target(obj, stage=stage) if stack_layer else obj
    pivot_world = wrap_target.matrix_world.translation.copy()
    rig = layers.insert_layer(
        wrap_target,
        pivot_world=pivot_world,
        name=f"SM_Rig_{obj.name}",
        stage=stage,
        uid=uid,
        system_id=system_id,
        context=context,
    )

    # Maintain full legacy _sm_* compatibility alongside _lm_* layer metadata
    rig[RIG_TAG] = True
    rig[RIG_TARGET_PROP] = obj.name
    rig[ORIG_PARENT_PROP] = rig.parent.name if rig.parent else ""
    rig[ORIG_PARENT_INV_PROP] = json.dumps(_mat_to_list(rig.matrix_parent_inverse))
    rig[ORIG_WORLD_PROP] = json.dumps(_mat_to_list(wrap_target.matrix_world))
    ensure_rest_state(rig)
    return rig


def unwrap_and_remove_rig(rig, context):
    """Splice out an SM rig cleanly, preserving duplicates and static user edits on every child."""
    if not is_sm_rig(rig):
        return False

    from ..composition import layers

    # Capture rig rest transform & any static unkeyed edits BEFORE clearing prop
    rest_loc, _, _, _ = get_rest_state(rig)
    rest_mat = layers.get_rest_matrix(rig) if layers.LAYER_REST_TAG in rig else Matrix.Translation(rest_loc)
    static_delta = layers._static_edit_delta(rig, rest_mat)
    effective = (rest_mat @ static_delta) if static_delta is not None else rest_mat

    # Clear rig's own action safely (keep if user customized/shared)
    clear_object_animation(rig)
    restore_rest_state(rig, clear_prop=True)
    context.view_layer.update()

    parent = rig.parent
    rig_mpi = rig.matrix_parent_inverse.copy()

    # Splice each child directly via parent-inverse (preserves duplicates & static edits!)
    for child in list(rig.children):
        if parent is not None:
            new_mpi = rig_mpi @ effective @ child.matrix_parent_inverse
            child.parent = parent
            child.matrix_parent_inverse = new_mpi
        else:
            if static_delta is not None:
                ch_world = effective @ child.matrix_parent_inverse @ child.matrix_basis
                child.parent = None
                child.matrix_parent_inverse = Matrix.Identity(4)
                child.matrix_basis = ch_world
            else:
                live_world = child.matrix_world.copy()
                child.parent = None
                child.matrix_parent_inverse = Matrix.Identity(4)
                child.matrix_world = live_world

    bpy.data.objects.remove(rig, do_unlink=True)
    context.view_layer.update()
    return True


def clear_all_sm_motion(obj, context):
    """Clear SnapMotion animation (preserving customized Actions) and unwrap SM rig empties."""
    from ..scene import ownership

    rigs_to_remove = []
    curr = obj
    if is_sm_rig(curr):
        rigs_to_remove.append(curr)
    parent = curr.parent
    while parent is not None and is_sm_rig(parent):
        rigs_to_remove.append(parent)
        parent = parent.parent

    if rigs_to_remove:
        for rig in rigs_to_remove:
            unwrap_and_remove_rig(rig, context)
        # Also clean any SM_ constraints or SM-owned camera lens action on obj itself
        for con in list(getattr(obj, "constraints", ())):
            if con.name.startswith("SM_"):
                obj.constraints.remove(con)
        if obj.type == "CAMERA" and getattr(obj, "data", None) and getattr(obj.data, "animation_data", None):
            if obj.data.animation_data.action:
                ownership.detach_and_keep_or_remove_action(obj.data, legacy_sm=True)
        return True

    if has_user_animation(obj):
        return False  # current action is user-created: leave the user's keys alone
    if REST_PROP not in obj and PRESET_TAG not in obj:
        return False  # never touched by SnapMotion: leave the user's keys alone

    res = ownership.detach_and_keep_or_remove_action(obj, legacy_sm=True)
    # Bug 2 fix: also detach/remove SnapMotion-owned camera data Action (e.g. Dolly Zoom lens keys)
    if obj.type == "CAMERA" and getattr(obj, "data", None) and getattr(obj.data, "animation_data", None):
        if obj.data.animation_data.action:
            d_res = ownership.detach_and_keep_or_remove_action(obj.data, legacy_sm=True)
            if res == "NONE":
                res = d_res
    if res == "KEPT_CUSTOMIZED":
        # User edited keys inside our tagged Action: leave Action attached & intact!
        if REST_PROP in obj:
            del obj[REST_PROP]
        if PRESET_TAG in obj:
            del obj[PRESET_TAG]
        return True

    for con in list(getattr(obj, "constraints", ())):
        if con.name.startswith("SM_"):
            obj.constraints.remove(con)

    restore_rest_state(obj, clear_prop=True)
    if PRESET_TAG in obj:
        del obj[PRESET_TAG]
    return True


# ---------------------------------------------------------------------------
# Keyframing & F-Curve Polish
# ---------------------------------------------------------------------------

def insert_key(obj, data_path, value, frame, index=-1):
    """Set property value and insert a keyframe cleanly."""
    if data_path == "location":
        obj.location = Vector(value)
    elif data_path == "rotation_euler":
        obj.rotation_euler = Euler(value, "XYZ")
    elif data_path == "scale":
        obj.scale = Vector(value)
    elif data_path == "lens" and obj.type == "CAMERA":
        obj.data.lens = value
        obj.data.keyframe_insert(data_path="lens", frame=frame)
        return
    else:
        setattr(obj, data_path, value)
    obj.keyframe_insert(data_path=data_path, index=index, frame=frame)


_CUSTOM_HANDLE_TYPES = {"FREE", "ALIGNED", "VECTOR"}


def _apply_kp_easing(kp, interp, ease, handle_type="AUTO_CLAMPED", preserve_custom_handles=True):
    """Apply interpolation/easing to a keyframe point without clobbering custom Bezier handles."""
    if preserve_custom_handles and kp.interpolation == "BEZIER":
        left_custom = kp.handle_left_type in _CUSTOM_HANDLE_TYPES
        right_custom = kp.handle_right_type in _CUSTOM_HANDLE_TYPES
        if left_custom or right_custom:
            if interp == "BEZIER":
                kp.easing = ease
                if not left_custom:
                    kp.handle_left_type = handle_type
                if not right_custom:
                    kp.handle_right_type = handle_type
                return
            # Preserve custom Bezier keys when a range helper asks for a generic override
            return

    kp.interpolation = interp
    if interp not in {"LINEAR", "CONSTANT"}:
        kp.easing = ease
    if interp == "BEZIER":
        kp.handle_left_type = handle_type
        kp.handle_right_type = handle_type


def apply_easing_to_range(
    obj,
    frame_start,
    frame_end,
    easing_key="SMOOTH",
    data_paths=None,
    preserve_custom_handles=True,
):
    """Apply crisp interpolation & easing across keyframes inside a frame window.

    When preserve_custom_handles=True (default), existing FREE/ALIGNED/VECTOR
    Bezier handles are kept intact instead of being reset to AUTO_CLAMPED.
    """
    interp, ease = EASING_INTERPOLATION_MAP.get(easing_key, ("BEZIER", "EASE_IN_OUT"))
    for fc in get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        for kp in fc.keyframe_points:
            fx = kp.co.x
            if frame_start - 0.01 <= fx <= frame_end + 0.01:
                _apply_kp_easing(kp, interp, ease, "AUTO_CLAMPED", preserve_custom_handles)
        try:
            fc.update()
        except Exception:
            pass


def set_keyframe_interpolation(
    obj,
    frame,
    interp="BEZIER",
    ease="EASE_IN_OUT",
    handle_type="AUTO_CLAMPED",
    data_paths=None,
    preserve_custom_handles=True,
):
    """Configure a single frame's keyframe interpolation and handle style."""
    for fc in get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        for kp in fc.keyframe_points:
            if abs(kp.co.x - frame) < 0.05:
                _apply_kp_easing(kp, interp, ease, handle_type, preserve_custom_handles)
        try:
            fc.update()
        except Exception:
            pass


def set_all_curves_interpolation(
    obj,
    interp="BEZIER",
    ease="EASE_IN_OUT",
    data_paths=None,
    preserve_custom_handles=True,
):
    """Set interpolation across all keyframes of the target object."""
    for fc in get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        for kp in fc.keyframe_points:
            _apply_kp_easing(kp, interp, ease, "AUTO_CLAMPED", preserve_custom_handles)
        try:
            fc.update()
        except Exception:
            pass


def add_cycles_modifier(obj, mode="REPEAT", data_paths=None):
    """Add or update a Cycles modifier for seamless infinite loops."""
    count = 0
    for fc in get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        existing = next((m for m in fc.modifiers if m.type == "CYCLES"), None)
        if existing is None:
            existing = fc.modifiers.new(type="CYCLES")
        existing.mode_before = mode
        existing.mode_after = mode
        count += 1
    return count


def remove_cycles_modifiers(obj):
    """Remove all Cycles modifiers from an object's action."""
    removed = 0
    for fc in get_action_fcurves(obj):
        for mod in list(fc.modifiers):
            if mod.type == "CYCLES":
                fc.modifiers.remove(mod)
                removed += 1
    return removed


def has_cycles_modifier(obj):
    """Check if any F-curve on the object currently has a Cycles modifier."""
    for fc in get_action_fcurves(obj):
        if any(m.type == "CYCLES" for m in fc.modifiers):
            return True
    return False


def add_noise_modifier(
    obj,
    data_path,
    index,
    strength=0.05,
    scale=12.0,
    phase=0.0,
    blend_type="ADD",
    frame_start=None,
    frame_end=None,
    blend_in=0.0,
    blend_out=0.0,
):
    """Attach a procedural Noise F-curve modifier (optionally range-bounded)."""
    fc = find_fcurve(obj, data_path, index)
    if fc is None:
        return None
    mod = fc.modifiers.new(type="NOISE")
    mod.strength = strength
    mod.scale = max(scale, 0.5)
    mod.phase = phase
    mod.blend_type = blend_type
    if frame_start is not None and frame_end is not None:
        mod.use_restricted_range = True
        mod.frame_start = float(frame_start)
        mod.frame_end = float(frame_end)
        if hasattr(mod, "blend_in"):
            mod.blend_in = float(blend_in)
        if hasattr(mod, "blend_out"):
            mod.blend_out = float(blend_out)
    return mod


def scale_vec(a, b):
    """Component-wise multiplication of two 3-element Vectors/tuples."""
    return Vector((a[0] * b[0], a[1] * b[1], a[2] * b[2]))


def safe_nonzero_scale(vec, eps=0.001):
    """Prevent exact zero scale issues with normals/matrices."""
    return Vector((
        vec[0] if abs(vec[0]) > eps else eps,
        vec[1] if abs(vec[1]) > eps else eps,
        vec[2] if abs(vec[2]) > eps else eps,
    ))


def get_keyframe_bounds(obj, include_data=False):
    """Return (min_frame, max_frame) across all F-curves of obj (and optionally cam.data)."""
    targets = get_anim_targets(obj) if include_data else [obj]
    mins = []
    maxs = []
    for t in targets:
        for fc in get_action_fcurves(t):
            if len(fc.keyframe_points) > 0:
                mins.append(fc.keyframe_points[0].co.x)
                maxs.append(fc.keyframe_points[-1].co.x)
    if not mins:
        return None
    return min(mins), max(maxs)
