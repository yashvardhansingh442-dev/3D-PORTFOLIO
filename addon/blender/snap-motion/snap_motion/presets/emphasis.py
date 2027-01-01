"""Pure Emphasis / Commercial Hit-Beat animation presets."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _apply_impact_shake(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = au.get_effective_size(target) * 0.14 * props.intensity
    tilt = math.radians(5.5 * props.intensity)
    steps = 10
    for i in range(steps + 1):
        t = i / steps
        decay = (1.0 - t) ** 1.7
        sign = 1.0 if i % 2 == 0 else -1.0
        if i in {0, steps}:
            decay = 0.0
        f = start + round(t * max(10, dur))
        offset = Vector((sign * amp * decay, sign * amp * 0.4 * decay, (amp * 0.5 * decay if i % 3 == 0 else -amp * 0.3 * decay)))
        rot = Euler((rest_rot.x + sign * tilt * 0.6 * decay, rest_rot.y - sign * tilt * decay, rest_rot.z), "XYZ")
        au.insert_key(target, "location", rest_loc + offset, f)
        au.insert_key(target, "rotation_euler", rot, f)

    au.apply_easing_to_range(target, start, start + max(10, dur), "SMOOTH", {"location", "rotation_euler"})


def _apply_squash_jump(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    jump_h = au.get_effective_size(target) * 1.45 * props.intensity
    sq = min(0.28, 0.2 * props.intensity)

    keys = [
        (0.00, 0.0, (1.0, 1.0, 1.0)),
        (0.18, 0.0, (1.0 + sq, 1.0 + sq, 1.0 - sq)),
        (0.32, jump_h * 0.4, (1.0 - sq * 0.45, 1.0 - sq * 0.45, 1.0 + sq * 0.7)),
        (0.54, jump_h, (1.0, 1.0, 1.0)),
        (0.76, jump_h * 0.35, (1.0 - sq * 0.4, 1.0 - sq * 0.4, 1.0 + sq * 0.6)),
        (0.86, 0.0, (1.0 + sq * 0.9, 1.0 + sq * 0.9, 1.0 - sq * 0.85)),
        (1.00, 0.0, (1.0, 1.0, 1.0)),
    ]
    for t, z, sc in keys:
        f = start + round(t * max(16, dur))
        au.insert_key(target, "location", rest_loc + Vector((0, 0, z)), f)
        au.insert_key(target, "scale", au.scale_vec(rest_scale, sc), f)

    au.apply_easing_to_range(target, start, start + max(16, dur), "SMOOTH", {"location", "scale"})


def _apply_double_bounce(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    h1 = au.get_effective_size(target) * 0.7 * props.intensity
    h2 = h1 * 0.5
    keys = [(0.0, 0.0), (0.22, h1), (0.45, 0.0), (0.68, h2), (0.88, 0.0), (1.0, 0.0)]
    for t, z in keys:
        au.insert_key(target, "location", rest_loc + Vector((0, 0, z)), start + round(t * max(14, dur)))
    au.apply_easing_to_range(target, start, start + max(14, dur), "SMOOTH", {"location"})


def _apply_wiggle_hit(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = math.radians(18.0 * props.intensity)
    keys = [
        (0.00, 0.0),
        (0.16, amp),
        (0.34, -amp * 0.72),
        (0.52, amp * 0.45),
        (0.70, -amp * 0.22),
        (0.86, amp * 0.08),
        (1.00, 0.0),
    ]
    for t, ang in keys:
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y + ang, rest_rot.z), "XYZ"), start + round(t * max(14, dur)))
    au.apply_easing_to_range(target, start, start + max(14, dur), "SMOOTH", {"rotation_euler"})


def _apply_snap_spin(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    f0 = start
    f1 = start + max(1, round(dur * 0.18))
    f2 = start + max(2, round(dur * 0.8))
    f3 = start + max(3, dur)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z - math.radians(18)), "XYZ"), f1)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + math.tau + math.radians(12)), "XYZ"), f2)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + math.tau), "XYZ"), f3)

    au.apply_easing_to_range(target, f0, f3, "SMOOTH", {"rotation_euler"})


def _apply_flash_pulse(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    big = 1.0 + 0.24 * props.intensity
    small = max(0.85, 1.0 - 0.05 * props.intensity)
    keys = [(0.0, 1.0), (0.28, big), (0.62, small), (1.0, 1.0)]
    for t, m in keys:
        au.insert_key(target, "scale", au.scale_vec(rest_scale, (m, m, m)), start + round(t * max(10, dur)))
    au.apply_easing_to_range(target, start, start + max(10, dur), "SMOOTH", {"scale"})


def _apply_kick_tilt(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    tilt = math.radians(24.0 * props.intensity)
    keys = [(0.0, 0.0), (0.28, tilt), (0.68, tilt * 0.9), (1.0, 0.0)]
    for t, ang in keys:
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x + ang, rest_rot.y, rest_rot.z), "XYZ"), start + round(t * max(14, dur)))
    au.apply_easing_to_range(target, start, start + max(14, dur), "SMOOTH", {"rotation_euler"})


def _apply_twist_shake(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = math.radians(22.0 * props.intensity)
    steps = 9
    for i in range(steps + 1):
        t = i / steps
        decay = (1.0 - t) ** 1.5
        if i in {0, steps}:
            decay = 0.0
        sign = 1.0 if i % 2 == 1 else -1.0
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + sign * amp * decay), "XYZ"), start + round(t * max(12, dur)))
    au.apply_easing_to_range(target, start, start + max(12, dur), "SMOOTH", {"rotation_euler"})


PRESETS = [
    {"id": "impact_shake", "name": "Impact Shake", "icon": "ERROR", "desc": "Damped hit vibration accent", "func": _apply_impact_shake},
    {"id": "squash_jump", "name": "Squash Jump", "icon": "SORT_DESC", "desc": "Anticipate, stretch-jump & squash land", "func": _apply_squash_jump},
    {"id": "wiggle_hit", "name": "Wiggle Hit", "icon": "MOD_ARMATURE", "desc": "Playful damped side-to-side wobble", "func": _apply_wiggle_hit},
    {"id": "snap_spin", "name": "Quick 360", "icon": "FILE_REFRESH", "desc": "Whipped 360° spin with settle", "func": _apply_snap_spin},
    {"id": "kick_tilt", "name": "Tilt Peek", "icon": "VIEW_PERSPECTIVE", "desc": "Smooth lean-in hold and snap back", "func": _apply_kick_tilt},
]
