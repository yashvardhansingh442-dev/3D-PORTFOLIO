"""Pure Entrance & Reveal animation presets."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au
from ..core import motion_tokens as mt
from ..core import physics


def _apply_pop_in(target, start, dur, props, ctx_data):
    """Confident single-crest scale reveal using explicit FREE Bezier handles."""
    _, _, rest_scale, _ = au.get_rest_state(target)
    amt = props.intensity
    total = max(3, dur)
    f0 = start
    f_peak = start + max(2, round(total * 0.50))
    if f_peak >= start + total:
        f_peak = start + total - 1
    f_end = start + total

    over_s = 1.0 + min(0.08, 0.035 * amt)
    # Scale proportionally from 0.001 so non-uniform / mirrored rest_scale stays distortion-free
    start_scale = au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001)))
    peak_scale = au.scale_vec(rest_scale, (over_s, over_s, over_s))

    au.insert_key(target, "scale", start_scale, f0)
    au.insert_key(target, "scale", peak_scale, f_peak)
    au.insert_key(target, "scale", rest_scale, f_end)

    mt.apply_bezier_curve(target, {"scale"}, f0, f_peak, "pop_attack")
    mt.apply_bezier_curve(target, {"scale"}, f_peak, f_end, "soft_settle")


def _apply_slide_in(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dir_vec = au.get_direction_vector(props.direction)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=2.4)
    offset = -dir_vec * dist
    f0 = start
    f1 = start + max(1, round(dur * 0.76))
    f2 = start + max(2, dur)

    # Subtle banking tilt during slide for commercial polish
    tilt_amt = math.radians(10.0 * props.intensity)
    tilt_axis = Vector((-dir_vec.y, dir_vec.x, 0.0))
    tilt_euler = Euler((rest_rot.x + tilt_axis.x * tilt_amt, rest_rot.y + tilt_axis.y * tilt_amt, rest_rot.z), "XYZ")
    counter_euler = Euler((rest_rot.x - tilt_axis.x * tilt_amt * 0.3, rest_rot.y - tilt_axis.y * tilt_amt * 0.3, rest_rot.z), "XYZ")

    au.insert_key(target, "location", rest_loc + offset, f0)
    au.insert_key(target, "location", rest_loc + dir_vec * (dist * 0.04), f1)
    au.insert_key(target, "location", rest_loc, f2)

    au.insert_key(target, "rotation_euler", tilt_euler, f0)
    au.insert_key(target, "rotation_euler", counter_euler, f1)
    au.insert_key(target, "rotation_euler", rest_rot, f2)

    au.apply_easing_to_range(target, f0, f2, props.easing, {"location", "rotation_euler"})


def _apply_drop_bounce(target, start, dur, props, ctx_data):
    """Ballistic drop: gravity arcs, volume-preserving squash, feet planted on the floor."""
    rest_loc, _, rest_scale, _ = au.get_rest_state(target)
    ctx_data["context"].view_layer.update()
    obj = ctx_data["raw_object"]
    # Distance from pivot down to lowest point across mesh hierarchy (rotation & child-safe).
    foot = au.get_foot_offset(obj)
    drop = au.get_motion_distance(target, props.intensity, base_multiplier=2.8)
    squash = min(0.35, 0.22 * props.intensity)

    # Timing on a 24-frame sheet: fall 8, hit 2, hop 7, hit 2, hop 4, settle 1.
    # Hop height follows from air time (h ~ t^2), so every arc obeys the same gravity.
    h1, h2 = drop * (7 / 16) ** 2, drop * (4 / 16) ** 2
    s0, s1, s2 = squash * 0.6, squash * 0.6 * 7 / 16, squash * 0.6 * 4 / 16

    def hop(p, height, stretch):
        return height * 4 * p * (1 - p), 1 + stretch * (1 - 2 * p) ** 2

    def hit(p, into, depth, out):
        a, b, k = (1 + into, 1 - depth, p * 2) if p < 0.5 else (1 - depth, 1 + out, p * 2 - 1)
        return 0.0, a + (b - a) * k

    def pose(u):
        if u < 8:
            p = u / 8
            return drop * (1 - p * p), 1 + s0 * p ** 3
        if u < 10:
            return hit((u - 8) / 2, s0, squash, s1)
        if u < 17:
            return hop((u - 10) / 7, h1, s1)
        if u < 19:
            return hit((u - 17) / 2, s1, squash * 0.45, s2)
        if u < 23:
            return hop((u - 19) / 4, h2, s2)
        k = min(1.0, u - 23)
        return 0.0, 1 + (s2 if k == 0 else 0.0)

    length = max(12, dur)
    for i in range(length + 1):
        height, sz = pose(24 * i / length)
        wide = sz ** -0.5
        au.insert_key(target, "location", rest_loc + Vector((0, 0, height - foot * (1 - sz))), start + i)
        au.insert_key(target, "scale", au.scale_vec(rest_scale, (wide, wide, sz)), start + i)

    au.set_all_curves_interpolation(target, "LINEAR", data_paths={"location", "scale"})


def _apply_rise_reveal(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=1.4)
    f0 = start
    f1 = start + max(1, round(dur * 0.68))
    f2 = start + max(2, dur)

    au.insert_key(target, "location", rest_loc - Vector((0, 0, dist)), f0)
    au.insert_key(target, "location", rest_loc + Vector((0, 0, dist * 0.06)), f1)
    au.insert_key(target, "location", rest_loc, f2)

    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.6, 0.6, 0.01))), f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (0.98, 0.98, 1.07)), f1)
    au.insert_key(target, "scale", rest_scale, f2)

    au.apply_easing_to_range(target, f0, f2, "EXPO_OUT", {"location", "scale"})


def _apply_spin_in(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    turns = math.tau * max(0.5, props.intensity)
    f0 = start
    f1 = start + max(1, round(dur * 0.55))
    f2 = start + max(2, dur)

    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z - turns), "XYZ"), f0)
    au.insert_key(target, "rotation_euler", rest_rot, f2)

    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001))), f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (1.1, 1.1, 1.1)), f1)
    au.insert_key(target, "scale", rest_scale, f2)

    au.apply_easing_to_range(target, f0, f2, "EXPO_OUT", {"rotation_euler"})
    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"scale"})


def _apply_flip_in(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    axis = props.direction
    rx, ry = rest_rot.x, rest_rot.y
    flip_angle = math.radians(95.0)
    if axis in {"LEFT", "RIGHT"}:
        start_rot = Euler((rx, ry + (flip_angle if axis == "RIGHT" else -flip_angle), rest_rot.z), "XYZ")
        over_rot = Euler((rx, ry + (-math.radians(8.0) if axis == "RIGHT" else math.radians(8.0)), rest_rot.z), "XYZ")
    else:
        start_rot = Euler((rx + flip_angle, ry, rest_rot.z), "XYZ")
        over_rot = Euler((rx - math.radians(8.0), ry, rest_rot.z), "XYZ")

    f0 = start
    f1 = start + max(1, round(dur * 0.7))
    f2 = start + max(2, dur)

    au.insert_key(target, "rotation_euler", start_rot, f0)
    au.insert_key(target, "rotation_euler", over_rot, f1)
    au.insert_key(target, "rotation_euler", rest_rot, f2)

    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.2, 0.2, 0.2))), f0)
    au.insert_key(target, "scale", rest_scale, f1)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"rotation_euler", "scale"})


def _apply_swing_in(target, start, dur, props, ctx_data):
    """Released from an angle, swings down under true nonlinear damped pendulum ODE."""
    _, rot, scale, _ = au.get_rest_state(target)
    swing = math.radians(65.0 * min(1.5, props.intensity))
    length = max(8, dur)
    gravity = float(getattr(props, "gravity", 9.81))
    damping_ratio = min(0.85, max(0.08, float(getattr(props, "damping", 0.22))))
    arm_len = max(0.2, au.get_effective_size(target) * 0.5)
    pend_samples, _ = physics.solve_pendulum(
        theta0=-swing,
        omega0=0.0,
        length=arm_len,
        gravity=gravity,
        damping_ratio=damping_ratio,
        duration=max(1.2, 2.2 * math.sqrt(arm_len / max(0.1, gravity)) * 1.4),
        steps=length,
        substeps=8,
    )
    for i, (t, theta, _) in enumerate(pend_samples):
        # Smooth C2 tail settle guarantees exact rest angle at final key
        angle = rot.x + theta * physics.settle_window(t, start=0.72)
        grow = 0.15 + 0.85 * physics.spring(min(1.0, t * 2.5), 10.0, 0.95)
        au.insert_key(target, "rotation_euler", Euler((angle, rot.y, rot.z), "XYZ"), start + i)
        au.insert_key(target, "scale", au.scale_vec(scale, (grow,) * 3), start + i)
    au.set_all_curves_interpolation(target, "LINEAR", data_paths={"rotation_euler", "scale"}, preserve_custom_handles=False)


def _apply_elastic_pop(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    f0 = start
    f1 = start + max(2, dur)

    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001))), f0)
    au.insert_key(target, "scale", rest_scale, f1)
    au.set_keyframe_interpolation(target, f0, interp="ELASTIC", ease="EASE_OUT", data_paths={"scale"})
    au.set_keyframe_interpolation(target, f1, interp="ELASTIC", ease="EASE_OUT", data_paths={"scale"})


def _apply_spiral_drop(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    radius = au.get_effective_size(target) * 1.4 * props.intensity
    height = au.get_motion_distance(target, props.intensity, base_multiplier=2.4)
    steps = 12
    for i in range(steps + 1):
        t = i / steps
        # Smooth cubic ease-out decay
        decay = (1.0 - t) ** 2.0
        angle = t * math.tau * 1.5
        f = start + round(t * dur)
        pos = rest_loc + Vector((
            math.cos(angle) * radius * decay,
            math.sin(angle) * radius * decay,
            height * decay,
        ))
        rot = Euler((rest_rot.x, rest_rot.y, rest_rot.z - (1.0 - t) * math.tau), "XYZ")
        sc = rest_scale * (0.2 + 0.8 * min(1.0, t * 2.2))
        au.insert_key(target, "location", pos, f)
        au.insert_key(target, "rotation_euler", rot, f)
        au.insert_key(target, "scale", au.safe_nonzero_scale(sc), f)

    au.apply_easing_to_range(target, start, start + dur, "SMOOTH", {"location", "rotation_euler", "scale"})


def _apply_zoom_snap(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    big = 1.0 + 1.5 * props.intensity
    f0 = start
    f1 = start + max(1, round(dur * 0.65))
    f2 = start + max(2, dur)

    au.insert_key(target, "scale", au.scale_vec(rest_scale, (big, big, big)), f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (0.93, 0.93, 0.93)), f1)
    au.insert_key(target, "scale", rest_scale, f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"scale"})
    au.set_keyframe_interpolation(target, f0, interp="EXPO", ease="EASE_OUT", data_paths={"scale"})


PRESETS = [
    {"id": "pop_in", "name": "Pop In", "icon": "PLUS", "desc": "Weighted scale pop with one soft settle", "default_duration": 14, "func": _apply_pop_in},
    {"id": "slide_in", "name": "Slide In", "icon": "FORWARD", "desc": "Directional slide with banking tilt", "func": _apply_slide_in},
    {"id": "drop_bounce", "name": "Drop Bounce", "icon": "IMPORT", "desc": "Gravity drop with squash & rebounds", "func": _apply_drop_bounce},
    {"id": "spin_in", "name": "Spin In", "icon": "FILE_REFRESH", "desc": "360° twist scale entrance", "func": _apply_spin_in},
    {"id": "flip_in", "name": "Flip In", "icon": "MOD_MIRROR", "desc": "Crisp packaging-style flip reveal", "func": _apply_flip_in},
    {"id": "swing_in", "name": "Swing In", "icon": "CON_ROTLIKE", "desc": "Hinged pendulum settle entrance", "func": _apply_swing_in},
    {"id": "zoom_snap", "name": "Zoom Snap", "icon": "FULLSCREEN_EXIT", "desc": "Oversized slam-down snap reveal", "func": _apply_zoom_snap},
]
