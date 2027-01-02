"""Pure Emphasis / Commercial Hit-Beat animation presets."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au
from ..core import physics


def _bake(target, start, length, paths, pose):
    for i in range(length + 1):
        for path, value in zip(paths, pose(i / length)):
            au.insert_key(target, path, value, start + i)
    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", set(paths), preserve_custom_handles=False)


def _apply_impact_shake(target, start, dur, props, ctx_data):
    """Damped impulse vibration using principal inertia-ratio modal frequencies."""
    loc, rot, _, _ = au.get_rest_state(target)
    raw = ctx_data.get("raw_object", target)
    _, size_w, _, max_dim = au.get_hierarchy_world_bbox_info(raw)
    amp = max(max_dim, 0.5) * 0.18 * props.intensity
    tilt = math.radians(8.0 * props.intensity)
    damp = max(0.08, min(1.5, float(getattr(props, "damping", 0.25))))
    fx, fy, fz = physics.inertia_modal_frequencies((size_w.x, size_w.y, size_w.z), base_freq=5.2)

    def pose(t):
        x = physics.ring(t, fx, damp)
        y = physics.ring(t, fy, damp * 1.1)
        z = physics.ring(t, fz, damp * 0.9)
        return (loc + Vector((x * amp, y * amp * 0.4, z * amp * 0.5)),
                Euler((rot.x + y * tilt * 0.6, rot.y - x * tilt, rot.z), "XYZ"))

    _bake(target, start, max(10, dur), ("location", "rotation_euler"), pose)


def _apply_squash_jump(target, start, dur, props, ctx_data):
    """Ballistic jump with gravity, quadratic air drag, impact squash & exact spring recovery."""
    loc, _, scale, _ = au.get_rest_state(target)
    raw = ctx_data["raw_object"]
    _, size_w, _, max_dim = au.get_hierarchy_world_bbox_info(raw)
    height = max(max_dim, 0.5) * 1.45 * props.intensity
    sq = min(0.32, 0.2 * props.intensity)
    ctx_data["context"].view_layer.update()
    foot = au.get_foot_offset(raw)
    mass = physics.estimate_mass((size_w.x, size_w.y, size_w.z), getattr(props, "physics_material", "SNAPPY"))
    area = max(0.01, size_w.x * size_w.y * 0.75)
    length = max(16, dur)
    samples = physics.solve_squash_jump(
        height=height,
        crouch=sq,
        gravity=float(getattr(props, "gravity", 9.81)),
        drag_coeff=float(getattr(props, "air_drag", 0.15)),
        mass=mass,
        area=area,
        stiffness=float(getattr(props, "stiffness", 14.0)),
        damping=float(getattr(props, "damping", 0.35)),
        samples=length,
    )
    for i, (_, z_val, sz) in enumerate(samples):
        wide = sz ** -0.5  # exact volume preservation J = wide * wide * sz = 1
        au.insert_key(target, "location", loc + Vector((0.0, 0.0, z_val - foot * (1.0 - sz))), start + i)
        au.insert_key(target, "scale", au.scale_vec(scale, (wide, wide, sz)), start + i)
    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "scale"}, preserve_custom_handles=False)


def _apply_double_bounce(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    h1 = au.get_effective_size(target) * 0.7 * props.intensity
    h2 = h1 * 0.5
    keys = [(0.0, 0.0), (0.22, h1), (0.45, 0.0), (0.68, h2), (0.88, 0.0), (1.0, 0.0)]
    for t, z in keys:
        au.insert_key(target, "location", rest_loc + Vector((0, 0, z)), start + round(t * max(14, dur)))
    au.apply_easing_to_range(target, start, start + max(14, dur), "SMOOTH", {"location"})


def _apply_wiggle_hit(target, start, dur, props, ctx_data):
    rot = au.get_rest_state(target)[1]
    amp = math.radians(22.0 * props.intensity)

    def pose(t):
        return (Euler((rot.x, rot.y + physics.ring(t, 3.0, 0.3) * amp, rot.z), "XYZ"),)

    _bake(target, start, max(14, dur), ("rotation_euler",), pose)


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
