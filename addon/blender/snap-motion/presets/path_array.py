"""Flow, Path & Multi-Object Choreography presets (Lazy Motion inspired)."""

import math
import bpy
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _apply_roll_on_surface(target, start, dur, props, ctx_data):
    """True mathematical rolling without slipping using object bounding size."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dir_vec = au.get_direction_vector(props.direction)
    # Keep rolling planar along X or Y
    if abs(dir_vec.z) > 0.5:
        dir_vec = Vector((1.0, 0.0, 0.0))

    radius = max(0.1, au.get_effective_size(target) * 0.5)
    distance = au.get_motion_distance(target, props.intensity, base_multiplier=3.2)
    angle = distance / radius

    # Determine roll rotation axis perpendicular to travel & world Z
    # Moving +X -> roll around +Y; moving +Y -> roll around -X
    rot_axis = Vector((-dir_vec.y, dir_vec.x, 0.0))
    f0 = start
    f1 = start + max(2, dur)

    start_pos = rest_loc - dir_vec * distance
    start_rot = Euler((
        rest_rot.x - rot_axis.x * angle,
        rest_rot.y - rot_axis.y * angle,
        rest_rot.z,
    ), "XYZ")

    au.insert_key(target, "location", start_pos, f0)
    au.insert_key(target, "location", rest_loc, f1)
    au.insert_key(target, "rotation_euler", start_rot, f0)
    au.insert_key(target, "rotation_euler", rest_rot, f1)

    au.apply_easing_to_range(target, f0, f1, props.easing, {"location", "rotation_euler"})


def _apply_orbit_ring(target, start, dur, props, ctx_data):
    """Arranges selected object(s) onto a circular orbit around center/cursor."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    idx = ctx_data.get("index", 0)
    total = max(1, ctx_data.get("total", 1))
    center = ctx_data.get("group_center", Vector((0.0, 0.0, 0.0)))
    radius = max(au.get_effective_size(target) * 1.8 * props.intensity, 1.5)
    if total > 1:
        radius = max(radius, (total * au.get_effective_size(target) * 0.45) * props.intensity)

    base_angle = (idx / total) * math.tau
    sign = -1.0 if props.direction in {"LEFT", "DOWN", "BACK"} else 1.0
    period = max(48, dur * 3)
    steps = 24

    for i in range(steps + 1):
        t = i / steps
        delta_ang = sign * t * math.tau
        ang = base_angle + delta_ang
        f = start + round(t * period)
        pos = Vector((
            center.x + math.cos(ang) * radius,
            center.y + math.sin(ang) * radius,
            rest_loc.z,
        ))
        rot = Euler((rest_rot.x, rest_rot.y, rest_rot.z + delta_ang), "XYZ")
        au.insert_key(target, "location", pos, f)
        au.insert_key(target, "rotation_euler", rot, f)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location"})
        au.add_cycles_modifier(target, "REPEAT_OFFSET", {"rotation_euler"})


def _apply_wave_line(target, start, dur, props, ctx_data):
    """Traveling sine wave with coordinated tilt across multiple objects."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    idx = ctx_data.get("index", 0)
    total = max(1, ctx_data.get("total", 1))
    amp = au.get_effective_size(target) * 0.65 * props.intensity
    tilt = math.radians(14.0 * props.intensity)
    period = max(24, round(dur * 1.8))
    phase = (idx / max(1, total)) * math.tau

    for i in range(period + 1):
        t = i / period
        ang = t * math.tau - phase
        f = start + i
        z = math.sin(ang) * amp
        ry = math.cos(ang) * tilt
        au.insert_key(target, "location", rest_loc + Vector((0, 0, z)), f)
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y + ry, rest_rot.z), "XYZ"), f)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "rotation_euler"}, preserve_custom_handles=False)
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location", "rotation_euler"})


def _apply_radial_burst(target, start, dur, props, ctx_data):
    """Pop-Up Pro inspired: bursts objects radially out from center/cursor with pop scale."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    idx = ctx_data.get("index", 0)
    total = max(1, ctx_data.get("total", 1))
    center = ctx_data.get("group_center", rest_loc.copy())
    radius = max(au.get_effective_size(target) * 2.1 * props.intensity, 1.5)
    angle = (idx / total) * math.tau
    target_pos = Vector((
        center.x + math.cos(angle) * radius,
        center.y + math.sin(angle) * radius,
        rest_loc.z,
    ))
    over_pos = center.lerp(target_pos, 1.12)
    f0 = start
    f1 = start + max(1, round(dur * 0.65))
    f2 = start + max(2, dur)

    au.insert_key(target, "location", center, f0)
    au.insert_key(target, "location", over_pos, f1)
    au.insert_key(target, "location", target_pos, f2)

    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001))), f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (1.14, 1.14, 1.14)), f1)
    au.insert_key(target, "scale", rest_scale, f2)

    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z - math.pi * 0.5), "XYZ"), f0)
    au.insert_key(target, "rotation_euler", rest_rot, f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"location", "scale", "rotation_euler"})


def _apply_spiral_rise(target, start, dur, props, ctx_data):
    """Helical ascending path with smooth tangential rotation."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    radius = au.get_effective_size(target) * 1.3 * props.intensity
    height = au.get_motion_distance(target, props.intensity, base_multiplier=2.5)
    period = max(36, dur * 2)
    steps = 20

    for i in range(steps + 1):
        t = i / steps
        ang = t * math.tau * 2.0
        f = start + round(t * period)
        pos = rest_loc + Vector((
            math.cos(ang) * radius * (1.0 - 0.35 * t),
            math.sin(ang) * radius * (1.0 - 0.35 * t),
            (t - 0.5) * height,
        ))
        rot = Euler((rest_rot.x, rest_rot.y, rest_rot.z + ang), "XYZ")
        au.insert_key(target, "location", pos, f)
        au.insert_key(target, "rotation_euler", rot, f)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"location", "rotation_euler"})


def _apply_cascade_fall(target, start, dur, props, ctx_data):
    """Crisp arc leap-and-settle domino cascade across selected objects."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=1.9)
    arc_h = au.get_effective_size(target) * 1.25 * props.intensity
    dir_vec = au.get_direction_vector(props.direction)
    if abs(dir_vec.z) > 0.5:
        dir_vec = Vector((1.0, 0.0, 0.0))

    f0 = start
    f1 = start + max(1, round(dur * 0.45))
    f2 = start + max(2, round(dur * 0.8))
    f3 = start + max(3, dur)

    au.insert_key(target, "location", rest_loc - dir_vec * dist, f0)
    au.insert_key(target, "location", rest_loc - dir_vec * (dist * 0.35) + Vector((0, 0, arc_h)), f1)
    au.insert_key(target, "location", rest_loc, f2)
    au.insert_key(target, "location", rest_loc, f3)

    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y - math.radians(25), rest_rot.z), "XYZ"), f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y + math.radians(12), rest_rot.z), "XYZ"), f1)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y - math.radians(5), rest_rot.z), "XYZ"), f2)
    au.insert_key(target, "rotation_euler", rest_rot, f3)

    au.apply_easing_to_range(target, f0, f3, "SMOOTH", {"location", "rotation_euler"})


def _apply_conveyor_flow(target, start, dur, props, ctx_data):
    """Smooth looped linear march across screen, ideal for multi-item reels."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dir_vec = au.get_direction_vector(props.direction)
    if abs(dir_vec.z) > 0.5:
        dir_vec = Vector((1.0, 0.0, 0.0))
    span = au.get_motion_distance(target, props.intensity, base_multiplier=3.5)
    period = max(48, dur * 3)

    au.insert_key(target, "location", rest_loc - dir_vec * (span * 0.5), start)
    au.insert_key(target, "location", rest_loc + dir_vec * (span * 0.5), start + period)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location"})


def _create_default_motion_curve(context, center, size, owner_name=""):
    from ..core.scene import ownership

    uid = ownership.new_uid()
    curve_data = bpy.data.curves.new("SM_FX_MotionPath", type="CURVE")
    ownership.mark_owned_data(curve_data, uid, system_id="follow_curve")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 24
    spline = curve_data.splines.new("BEZIER")
    pts = [
        (center + Vector((-size * 2.5, -size * 0.8, 0.0))),
        (center + Vector((-size * 0.8, size * 1.1, size * 0.5))),
        (center + Vector((size * 0.9, -size * 0.9, size * 0.8))),
        (center + Vector((size * 2.5, size * 0.5, 0.0))),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    curve_obj = bpy.data.objects.new("SM_FX_MotionPath", curve_data)
    ownership.stamp(curve_obj, uid, system_id="follow_curve", role="helper")
    curve_obj["_sm_fx_id"] = "follow_curve"
    if owner_name:
        curve_obj["_sm_fx_owner"] = owner_name
    context.scene.collection.objects.link(curve_obj)
    return curve_obj


def _apply_follow_curve(target, start, dur, props, ctx_data):
    """Attaches object cleanly to a curve path with smooth offset animation."""
    from ..core.scene import ownership

    context = ctx_data["context"]
    owner_name = ctx_data.get("raw_object", target).name
    curve = ctx_data.get("curve")
    if curve is None:
        # Remove previous auto-generated motion path & its owned curve datablock safely
        old_curves = []
        for o in [o for o in bpy.data.objects if o.get("_sm_fx_id") == "follow_curve" and o.get("_sm_fx_owner") == owner_name and ownership.is_local(o)]:
            if o.data is not None and (o.data.get(ownership.DATA_TAG) or o.data.get(ownership.UID_TAG)):
                old_curves.append(o.data.name)
            bpy.data.objects.remove(o, do_unlink=True)
        for cname in old_curves:
            cd = bpy.data.curves.get(cname)
            if cd is not None:
                tag = ownership.DATA_TAG if cd.get(ownership.DATA_TAG) else ownership.UID_TAG
                ownership.safe_remove_datablock(bpy.data.curves, cd, required_tag=tag)
        curve = _create_default_motion_curve(
            context,
            ctx_data.get("group_center", Vector((0, 0, 0))),
            au.get_effective_size(target),
            owner_name=owner_name,
        )
        ctx_data["curve"] = curve

    curve.data.use_path = True
    curve.data.path_duration = max(24, dur * 2)

    # Remove previous SM follow-path constraint if any
    for c in list(target.constraints):
        if c.name == "SM_FollowCurve":
            target.constraints.remove(c)

    target.location = (0.0, 0.0, 0.0)
    con = target.constraints.new(type="FOLLOW_PATH")
    con.name = "SM_FollowCurve"
    con.target = curve
    con.use_fixed_location = True
    con.use_curve_follow = True
    con.forward_axis = "FORWARD_Y"
    con.up_axis = "UP_Z"

    period = max(40, dur * 3)
    con.offset_factor = 0.0
    con.keyframe_insert(data_path="offset_factor", frame=start)
    con.offset_factor = 1.0
    con.keyframe_insert(data_path="offset_factor", frame=start + period)

    # Apply smooth easing to constraint fcurve
    dp = f'constraints["{con.name}"].offset_factor'
    fc = au.find_fcurve(target, dp)
    if fc:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"
        if props.auto_loop:
            mod = fc.modifiers.new(type="CYCLES")
            mod.mode_before = "REPEAT"
            mod.mode_after = "REPEAT"


PRESETS = [
    {"id": "roll_on_surface", "name": "Roll In", "icon": "MESH_CIRCLE", "desc": "True radius-matched rolling without slip", "func": _apply_roll_on_surface},
    {"id": "orbit_ring", "name": "Orbit Ring", "icon": "CON_FOLLOWPATH", "desc": "Circular carousel orbit for 1+ objects", "func": _apply_orbit_ring},
    {"id": "wave_line", "name": "Wave Line", "icon": "MOD_WAVE", "desc": "Traveling sine wave choreography", "func": _apply_wave_line},
    {"id": "radial_burst", "name": "Pop-Up Radial", "icon": "LIGHT_SUN", "desc": "Radial ring burst from center/cursor", "func": _apply_radial_burst},
    {"id": "cascade_fall", "name": "Cascade Arc", "icon": "CURVE_BEZCURVE", "desc": "Arc leap domino cascade settle", "func": _apply_cascade_fall},
    {"id": "follow_curve", "name": "On Curve", "icon": "OUTLINER_OB_CURVE", "desc": "Animate along selected (or auto) S-curve", "func": _apply_follow_curve},
]
