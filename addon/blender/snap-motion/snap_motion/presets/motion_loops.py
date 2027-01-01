"""Seamless continuous Loop presets for product commercials."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _apply_levitate(target, start, dur, props, ctx_data):
    """Hero product commercial float: vertical sine + gentle organic dual-axis tilt."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = au.get_effective_size(target) * 0.16 * props.intensity
    tilt = math.radians(3.5 * props.intensity)
    phase = ctx_data.get("index", 0) * 0.85
    steps = 16
    period = max(24, dur * 2)

    for i in range(steps + 1):
        t = i / steps
        ang = t * math.tau + phase
        f = start + round(t * period)
        # Keep floating strictly above rest height (0 .. +2*amp) so floor objects never sink
        z = (1.0 - math.cos(ang)) * amp
        rx = math.sin(ang + 0.5) * tilt
        ry = math.cos(ang * 1.0) * tilt * 0.8
        au.insert_key(target, "location", rest_loc + Vector((0.0, 0.0, z)), f)
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x + rx, rest_rot.y + ry, rest_rot.z), "XYZ"), f)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"location", "rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location", "rotation_euler"})


def _apply_turntable(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(24, dur * 3)
    direction = -1.0 if props.direction in {"LEFT", "DOWN", "BACK"} else 1.0
    f0 = start
    f1 = start + period

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + math.tau * direction), "XYZ"), f1)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT_OFFSET", {"rotation_euler"})


def _apply_pendulum(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = math.radians(22.0 * props.intensity)
    period = max(20, dur * 2)
    f0 = start
    f1 = start + round(period * 0.25)
    f2 = start + round(period * 0.5)
    f3 = start + round(period * 0.75)
    f4 = start + period

    use_x = props.direction in {"UP", "DOWN", "FRONT", "BACK"}
    def _rot(a):
        return Euler((rest_rot.x + a, rest_rot.y, rest_rot.z), "XYZ") if use_x else Euler((rest_rot.x, rest_rot.y + a, rest_rot.z), "XYZ")

    au.insert_key(target, "rotation_euler", _rot(0.0), f0)
    au.insert_key(target, "rotation_euler", _rot(amp), f1)
    au.insert_key(target, "rotation_euler", _rot(0.0), f2)
    au.insert_key(target, "rotation_euler", _rot(-amp), f3)
    au.insert_key(target, "rotation_euler", _rot(0.0), f4)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"rotation_euler"})


def _apply_heartbeat(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(24, round(dur * 1.4))
    p1 = 1.0 + 0.14 * props.intensity
    p2 = 1.0 + 0.08 * props.intensity

    keys = [
        (0.00, 1.0),
        (0.12, p1),
        (0.24, 0.98),
        (0.36, p2),
        (0.50, 1.0),
        (1.00, 1.0),
    ]
    for t, mult in keys:
        au.insert_key(target, "scale", au.scale_vec(rest_scale, (mult, mult, mult)), start + round(t * period))

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"scale"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"scale"})


def _apply_breathe(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(30, dur * 2)
    grow = 1.0 + 0.07 * props.intensity
    squash = max(0.85, 1.0 - 0.03 * props.intensity)

    au.insert_key(target, "scale", rest_scale, start)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (squash, squash, grow)), start + round(period * 0.5))
    au.insert_key(target, "scale", rest_scale, start + period)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"scale"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"scale"})


def _apply_hover_drift(target, start, dur, props, ctx_data):
    """Smooth figure-8 Lissajous product drift loop."""
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    sz = au.get_effective_size(target)
    amp_x = sz * 0.18 * props.intensity
    amp_y = sz * 0.12 * props.intensity
    amp_z = sz * 0.14 * props.intensity
    tilt = math.radians(4.5 * props.intensity)
    period = max(48, dur * 3)
    steps = 20

    for i in range(steps + 1):
        t = i / steps
        ang = t * math.tau
        f = start + round(t * period)
        offset = Vector((
            math.sin(ang) * amp_x,
            math.sin(ang * 2.0) * amp_y * 0.5,
            math.cos(ang * 2.0) * amp_z * 0.5,
        ))
        rot = Euler((
            rest_rot.x + math.sin(ang * 2.0) * tilt * 0.6,
            rest_rot.y + math.cos(ang) * tilt,
            rest_rot.z + math.sin(ang) * tilt * 0.4,
        ), "XYZ")
        au.insert_key(target, "location", rest_loc + offset, f)
        au.insert_key(target, "rotation_euler", rot, f)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"location", "rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location", "rotation_euler"})


def _apply_wobble_loop(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(20, round(dur * 1.4))
    tilt = math.radians(10.0 * props.intensity)
    steps = 12
    for i in range(steps + 1):
        t = i / steps
        ang = t * math.tau
        f = start + round(t * period)
        rot = Euler((
            rest_rot.x + math.sin(ang) * tilt,
            rest_rot.y + math.cos(ang) * tilt,
            rest_rot.z,
        ), "XYZ")
        au.insert_key(target, "rotation_euler", rot, f)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"rotation_euler"})


def _apply_gyro_spin(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(40, dur * 3)
    au.insert_key(target, "rotation_euler", rest_rot, start)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x + math.tau, rest_rot.y + math.tau * 2.0, rest_rot.z + math.tau), "XYZ"), start + period)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT_OFFSET", {"rotation_euler"})


def _apply_bob_wave(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amp = au.get_effective_size(target) * 0.25 * props.intensity
    period = max(20, round(dur * 1.5))
    idx = ctx_data.get("index", 0)
    phase = idx * 0.65
    steps = 12

    for i in range(steps + 1):
        t = i / steps
        ang = t * math.tau + phase
        f = start + round(t * period)
        au.insert_key(target, "location", rest_loc + Vector((0, 0, math.sin(ang) * amp)), f)

    au.set_all_curves_interpolation(target, "BEZIER", "EASE_IN_OUT", {"location"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", {"location"})


def _apply_clock_tick(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    step_angle = math.radians(90.0)
    step_period = dur * 0.85  # float: 0.60 hold + 0.25 snap per quarter-turn (no cumulative drift)
    current_z = rest_rot.z

    for step in range(4):
        f_base = start + round(step * step_period)
        f_hold = start + round((step + 0.6 / 0.85) * step_period)
        f_next = start + round((step + 1) * step_period)
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, current_z), "XYZ"), f_base)
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, current_z), "XYZ"), f_hold)
        current_z += step_angle
        au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, current_z), "XYZ"), f_next)

    au.set_all_curves_interpolation(target, "BACK", "EASE_OUT", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT_OFFSET", {"rotation_euler"})


PRESETS = [
    {"id": "levitate", "name": "Levitate", "icon": "EMPTY_SINGLE_ARROW", "desc": "Seamless float & gentle product tilt", "func": _apply_levitate},
    {"id": "turntable", "name": "Turntable 360", "icon": "ORIENTATION_GIMBAL", "desc": "Continuous smooth Z-axis showcase spin", "func": _apply_turntable},
    {"id": "pendulum", "name": "Pendulum", "icon": "DRIVER_ROTATIONAL_DIFFERENCE", "desc": "Seamless swinging arc loop", "func": _apply_pendulum},
    {"id": "heartbeat", "name": "Heartbeat", "icon": "HEART", "desc": "Double-beat rhythmic scale pulse", "func": _apply_heartbeat},
    {"id": "breathe", "name": "Breathe", "icon": "FORCE_HARMONIC", "desc": "Gentle organic squash/stretch wave", "func": _apply_breathe},
    {"id": "gyro_spin", "name": "Gyro Spin", "icon": "PHYSICS", "desc": "Synced multi-axis tumbling loop", "func": _apply_gyro_spin},
    {"id": "clock_tick", "name": "Clock Tick", "icon": "TIME", "desc": "Snappy stepped 90° mechanical tick", "func": _apply_clock_tick},
]
