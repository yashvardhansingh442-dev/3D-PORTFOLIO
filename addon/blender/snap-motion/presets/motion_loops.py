"""Seamless continuous Loop presets for product commercials."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _bake_loop(target, start, period, props, paths, pose):
    """Key pose(t) on every frame of one period, then cycle it seamlessly."""
    period = max(2, int(period))
    for i in range(period + 1):
        for path, value in zip(paths, pose(i / period)):
            au.insert_key(target, path, value, start + i)
    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", set(paths), preserve_custom_handles=False)
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT", set(paths))


def _apply_levitate(target, start, dur, props, ctx_data):
    """Hero float: vertical sine + gentle dual-axis tilt."""
    loc, rot, _, _ = au.get_rest_state(target)
    amp = au.get_effective_size(target) * 0.16 * props.intensity
    tilt = math.radians(3.5 * props.intensity)
    phase = ctx_data.get("index", 0) * 0.85

    def pose(t):
        a = t * math.tau + phase
        # stays at or above rest height, so floor objects never sink
        return (loc + Vector((0.0, 0.0, (1.0 - math.cos(a)) * amp)),
                Euler((rot.x + math.sin(a + 0.5) * tilt, rot.y + math.cos(a) * tilt * 0.8, rot.z), "XYZ"))

    _bake_loop(target, start, max(24, dur * 2), props, ("location", "rotation_euler"), pose)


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
    """True nonlinear large-angle pendulum ODE with exact AGM elliptic period."""
    from ..core import physics

    _, rot, _, _ = au.get_rest_state(target)
    amp = min(math.radians(115.0), math.radians(32.0 * props.intensity))
    axis = 0 if props.direction in {"UP", "DOWN", "FRONT", "BACK"} else 1
    period = max(20, dur * 2)
    gravity = float(getattr(props, "gravity", 9.81))
    samples, _ = physics.solve_pendulum(
        theta0=amp,
        omega0=0.0,
        length=max(0.25, au.get_effective_size(target) * 0.5),
        gravity=gravity,
        damping_ratio=0.0,
        duration=None,  # exact AGM nonlinear period for seamless loop
        steps=period,
        substeps=8,
    )
    # Shift phase by 1/4 period so loop starts smoothly at zero angle with max velocity
    quarter = len(samples) // 4
    thetas = [s[1] for s in samples[:-1]]
    n = len(thetas)
    for i in range(n + 1):
        angle = list(rot)
        angle[axis] += thetas[(i + quarter) % n]
        au.insert_key(target, "rotation_euler", Euler(angle, "XYZ"), start + i)
    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"rotation_euler"}, preserve_custom_handles=False)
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
    """Figure-8 Lissajous product drift."""
    loc, rot, _, _ = au.get_rest_state(target)
    sz = au.get_effective_size(target) * props.intensity
    tilt = math.radians(4.5 * props.intensity)

    def pose(t):
        a = t * math.tau
        return (loc + Vector((math.sin(a) * sz * 0.18, math.sin(a * 2) * sz * 0.06, math.cos(a * 2) * sz * 0.07)),
                Euler((rot.x + math.sin(a * 2) * tilt * 0.6, rot.y + math.cos(a) * tilt, rot.z + math.sin(a) * tilt * 0.4), "XYZ"))

    _bake_loop(target, start, max(48, dur * 3), props, ("location", "rotation_euler"), pose)


def _apply_wobble_loop(target, start, dur, props, ctx_data):
    _, rot, _, _ = au.get_rest_state(target)
    tilt = math.radians(10.0 * props.intensity)

    def pose(t):
        a = t * math.tau
        return (Euler((rot.x + math.sin(a) * tilt, rot.y + math.cos(a) * tilt, rot.z), "XYZ"),)

    _bake_loop(target, start, max(20, round(dur * 1.4)), props, ("rotation_euler",), pose)


def _apply_gyro_spin(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    period = max(40, dur * 3)
    au.insert_key(target, "rotation_euler", rest_rot, start)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x + math.tau, rest_rot.y + math.tau * 2.0, rest_rot.z + math.tau), "XYZ"), start + period)

    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"rotation_euler"})
    if props.auto_loop:
        au.add_cycles_modifier(target, "REPEAT_OFFSET", {"rotation_euler"})


def _apply_bob_wave(target, start, dur, props, ctx_data):
    loc = au.get_rest_state(target)[0]
    amp = au.get_effective_size(target) * 0.25 * props.intensity
    phase = ctx_data.get("index", 0) * 0.65

    def pose(t):
        return (loc + Vector((0.0, 0.0, math.sin(t * math.tau + phase) * amp)),)

    _bake_loop(target, start, max(20, round(dur * 1.5)), props, ("location",), pose)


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
