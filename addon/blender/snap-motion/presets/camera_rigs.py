"""Pure Camera motion presets for instant commercial shots."""

import math
import bpy
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _ensure_camera_target(cam, ctx_data):
    """Return a clean subject pivot point (selected non-camera object or cursor)."""
    return ctx_data.get("focus_point", ctx_data["context"].scene.cursor.location.copy())


def _apply_cam_push_in(cam, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    forward = cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
    dist = max(1.0, (rest_loc - _ensure_camera_target(cam, ctx_data)).length * 0.35 * props.intensity)
    period = max(36, dur * 2)

    au.insert_key(cam, "location", rest_loc, start)
    au.insert_key(cam, "location", rest_loc + forward.normalized() * dist, start + period)
    au.apply_easing_to_range(cam, start, start + period, props.easing, {"location"})


def _apply_cam_pull_out(cam, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    back = cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
    dist = max(1.0, (rest_loc - _ensure_camera_target(cam, ctx_data)).length * 0.55 * props.intensity)
    period = max(36, dur * 2)

    au.insert_key(cam, "location", rest_loc, start)
    au.insert_key(cam, "location", rest_loc + back.normalized() * dist, start + period)
    au.apply_easing_to_range(cam, start, start + period, props.easing, {"location"})


def _apply_cam_orbit(cam, start, dur, props, ctx_data):
    """Orbits camera cleanly around focus point while keeping it locked onto target."""
    context = ctx_data["context"]
    cam_obj = ctx_data.get("raw_object", cam)
    focus = _ensure_camera_target(cam_obj, ctx_data)
    cam_world = cam_obj.matrix_world.translation.copy()
    offset = cam_world - focus
    radius = max(1.0, Vector((offset.x, offset.y)).length)
    base_angle = math.atan2(offset.y, offset.x)
    z_val = cam_world.z
    period = max(60, dur * 3)
    steps = 24
    sweep = math.tau * (-1.0 if props.direction in {"LEFT", "DOWN", "BACK"} else 1.0)
    prev_euler = None

    for i in range(steps + 1):
        t = i / steps
        ang = base_angle + sweep * t
        f = start + round(t * period)
        pos = Vector((
            focus.x + math.cos(ang) * radius,
            focus.y + math.sin(ang) * radius,
            z_val,
        ))
        direction = (focus - pos).normalized()
        rot_quat = direction.to_track_quat("-Z", "Y")
        rot_euler = rot_quat.to_euler("XYZ", prev_euler) if prev_euler is not None else rot_quat.to_euler("XYZ")
        prev_euler = rot_euler.copy()
        au.insert_key(cam, "location", pos, f)
        au.insert_key(cam, "rotation_euler", rot_euler, f)

    au.set_all_curves_interpolation(cam, "LINEAR", "AUTO", {"location", "rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(cam, "REPEAT", {"location"})
        for fc in au.get_action_fcurves(cam):
            if fc.data_path == "rotation_euler":
                existing = next((m for m in fc.modifiers if m.type == "CYCLES"), None)
                if existing is None:
                    existing = fc.modifiers.new(type="CYCLES")
                mode = "REPEAT_OFFSET" if fc.array_index == 2 else "REPEAT"
                existing.mode_before = mode
                existing.mode_after = mode


def _apply_cam_dolly_zoom(cam, start, dur, props, ctx_data):
    """Classic Vertigo dolly-zoom: pushes camera forward while widening lens."""
    import json
    raw_cam = ctx_data.get("raw_object", cam)
    if raw_cam.type != "CAMERA":
        _apply_cam_push_in(cam, start, dur, props, ctx_data)
        return
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    focus = _ensure_camera_target(raw_cam, ctx_data)
    to_cam = (rest_loc - focus)
    dist0 = max(1.5, to_cam.length)
    dir_vec = to_cam.normalized()
    lens0 = float(raw_cam.data.lens)
    if au.REST_PROP in raw_cam:
        try:
            lens0 = float(json.loads(raw_cam[au.REST_PROP]).get("lens", lens0))
        except Exception:
            pass
    factor = max(1.35, 1.8 * props.intensity)
    min_dist = max(0.25, float(raw_cam.data.clip_start) * 2.0)
    max_dist = max(min_dist + 1.0, float(raw_cam.data.clip_end) * 0.9)
    dist1 = max(min_dist, min(max_dist, dist0 / factor))
    lens1 = max(14.0, min(180.0, lens0 / factor))
    period = max(36, dur * 2)

    au.insert_key(cam, "location", rest_loc, start)
    au.insert_key(cam, "location", focus + dir_vec * dist1, start + period)
    au.insert_key(raw_cam, "lens", lens0, start)
    au.insert_key(raw_cam, "lens", lens1, start + period)

    au.apply_easing_to_range(cam, start, start + period, "SMOOTH", {"location"})
    au.apply_easing_to_range(raw_cam.data, start, start + period, "SMOOTH", {"lens"})


def _apply_cam_crane(cam, start, dur, props, ctx_data):
    raw_cam = ctx_data.get("raw_object", cam)
    focus = _ensure_camera_target(raw_cam, ctx_data)
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    rise = max(1.5, (rest_loc - focus).length * 0.45 * props.intensity)
    period = max(40, dur * 2)
    steps = 12
    prev_euler = None

    for i in range(steps + 1):
        t = i / steps
        f = start + round(t * period)
        pos = rest_loc + Vector((0.0, 0.0, (t - 0.35) * rise))
        direction = (focus - pos).normalized()
        rot_quat = direction.to_track_quat("-Z", "Y")
        rot = rot_quat.to_euler("XYZ", prev_euler) if prev_euler is not None else rot_quat.to_euler("XYZ")
        prev_euler = rot.copy()
        au.insert_key(cam, "location", pos, f)
        au.insert_key(cam, "rotation_euler", rot, f)

    au.apply_easing_to_range(cam, start, start + period, props.easing, {"location", "rotation_euler"})


def _apply_cam_whip_pan(cam, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    sign = -1.0 if props.direction in {"LEFT", "DOWN"} else 1.0
    pan = math.radians(48.0 * props.intensity) * sign
    f0 = start
    f1 = start + max(8, round(dur * 0.65))

    au.insert_key(cam, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z - pan), "XYZ"), f0)
    au.insert_key(cam, "rotation_euler", rest_rot, f1)
    au.apply_easing_to_range(cam, f0, f1, "EXPO_OUT", {"rotation_euler"})


def _apply_cam_tilt_up(cam, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    tilt = math.radians(22.0 * props.intensity)
    period = max(36, dur * 2)

    au.insert_key(cam, "rotation_euler", Euler((rest_rot.x - tilt, rest_rot.y, rest_rot.z), "XYZ"), start)
    au.insert_key(cam, "rotation_euler", rest_rot, start + period)
    au.apply_easing_to_range(cam, start, start + period, "SMOOTH", {"rotation_euler"})


def _apply_cam_handheld(cam, start, dur, props, ctx_data):
    """Organic procedural camera breathing using Noise F-curve modifiers."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(cam)
    end_f = start + max(48, dur * 2)
    au.insert_key(cam, "location", rest_loc, start)
    au.insert_key(cam, "rotation_euler", rest_rot, start)
    au.insert_key(cam, "location", rest_loc, end_f)
    au.insert_key(cam, "rotation_euler", rest_rot, end_f)

    pos_str = 0.06 * props.intensity
    rot_str = math.radians(1.1 * props.intensity)
    scale_val = max(8.0, 20.0 - 4.0 * min(2.0, props.intensity))

    blend = min(4.0, max(0.0, (end_f - start) * 0.1))
    for i in range(3):
        au.add_noise_modifier(
            cam,
            "location",
            i,
            strength=pos_str,
            scale=scale_val,
            phase=i * 3.7,
            frame_start=start,
            frame_end=end_f,
            blend_in=blend,
            blend_out=blend,
        )
        au.add_noise_modifier(
            cam,
            "rotation_euler",
            i,
            strength=rot_str,
            scale=scale_val * 1.15,
            phase=10.0 + i * 5.3,
            frame_start=start,
            frame_end=end_f,
            blend_in=blend,
            blend_out=blend,
        )


PRESETS = [
    {"id": "cam_push_in", "name": "Push-In", "icon": "ZOOM_IN", "desc": "Smooth hero dolly push forward", "func": _apply_cam_push_in},
    {"id": "cam_orbit", "name": "Orbit 360", "icon": "ORIENTATION_GIMBAL", "desc": "Smooth orbit locked onto subject", "func": _apply_cam_orbit},
    {"id": "cam_dolly_zoom", "name": "Dolly Zoom", "icon": "VIEW_CAMERA", "desc": "Vertigo lens & distance counter-move", "func": _apply_cam_dolly_zoom},
    {"id": "cam_crane", "name": "Crane Sweep", "icon": "TRIA_UP", "desc": "Rising arc camera reveal", "func": _apply_cam_crane},
    {"id": "cam_whip_pan", "name": "Whip Pan", "icon": "ARROW_LEFTRIGHT", "desc": "Snappy commercial transition pan", "func": _apply_cam_whip_pan},
    {"id": "cam_handheld", "name": "Handheld", "icon": "CAMERA_DATA", "desc": "Organic procedural camera drift", "func": _apply_cam_handheld},
]
