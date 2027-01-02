"""56-behaviour procedural motion library for Cleverpoly Lazy Motion 3.0.0.

Every behaviour is genuinely implemented using appropriate mathematical models:
- Analytic damped harmonic oscillators & spring response curves
- Parabolic ballistic trajectories & arc kinematics
- Volume-preserving squash & stretch (sx = sy = sz ** -0.5)
- Helical, circular, orbital & Lissajous parametric paths
- Seeded deterministic pseudo-random variation & procedural jitter
- Camera-oriented tracking math & multi-object stagger/synchronization

All functions operate on a controller layer (or safe target) with signature:
    func(target, start_frame, duration_frames, cfg, ctx)
where `cfg` is a plain dict or PropertyGroup exposing motion parameters.
"""

import math
import random

from mathutils import Euler, Vector

from ..core import compat, physics

CATEGORIES = [
    ("POSITION", "A. Position & Translation", "Directional, slide, elastic, magnetic, orbit & spiral motions", "CON_LOCLIKE", 1),
    ("ROTATION", "B. Rotation & Orientation", "Smooth, multi-axis, spin, overshoot, pivot & mechanical rotations", "CON_ROTLIKE", 2),
    ("SCALE", "C. Scale & Transform", "Scale entries, pop, elastic, pulse, breathing & squash-stretch", "CON_SIZELIKE", 3),
    ("ADVANCED", "D. Advanced Motion", "Parabolic, arc, pendulum, spring, damped, wave & jitter physics", "PHYSICS", 4),
    ("PRODUCT", "E. Product Presentation", "Luxury reveals, turntable, drop-settle, orbit & hero showcases", "OUTLINER_OB_MESH", 5),
    ("CREATIVE", "F. Creative & Technical", "Follow-through, secondary, stagger, offset, sync & camera-oriented", "MOD_ARRAY", 6),
]

AXIS_INDEX = {"X": 0, "Y": 1, "Z": 2}
DIRECTION_VECS = {
    "UP": Vector((0.0, 0.0, 1.0)),
    "DOWN": Vector((0.0, 0.0, -1.0)),
    "LEFT": Vector((-1.0, 0.0, 0.0)),
    "RIGHT": Vector((1.0, 0.0, 0.0)),
    "FRONT": Vector((0.0, -1.0, 0.0)),
    "BACK": Vector((0.0, 1.0, 0.0)),
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _g(cfg, key, default):
    if isinstance(cfg, dict):
        return cfg.get(key, default)
    return getattr(cfg, key, default)


def _dir_vec(cfg, fallback="RIGHT"):
    from ..core.animation import anim_utils as au
    return au.get_direction_vector(_g(cfg, "direction", fallback))


def _axis_idx(cfg, fallback="Z"):
    return AXIS_INDEX.get(_g(cfg, "axis", fallback), 2)


def _axis_unit(cfg, fallback="Z"):
    v = Vector((0.0, 0.0, 0.0))
    v[_axis_idx(cfg, fallback)] = 1.0
    return v


def _safe_scale(vec, eps=0.001):
    from ..core.animation import anim_utils as au
    return au.safe_nonzero_scale(vec, eps=eps)


def _mul_vec(a, b):
    from ..core.animation import anim_utils as au
    return au.scale_vec(a, b)


def _key(obj, path, value, frame):
    from ..core.animation import anim_utils as au
    au.insert_key(obj, path, value, frame)


def _apply_easing(obj, f0, f1, easing_key="SMOOTH", data_paths=None):
    from ..core.animation import anim_utils as au
    au.apply_easing_to_range(obj, f0, f1, easing_key, data_paths=data_paths)


def _maybe_loop(obj, cfg, mode="REPEAT", data_paths=None, offset_paths=None):
    if not _g(cfg, "loop", False):
        return
    for fc in compat.get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        m = next((mod for mod in fc.modifiers if mod.type == "CYCLES"), None)
        if m is None:
            m = fc.modifiers.new(type="CYCLES")
        if offset_paths and (fc.data_path, fc.array_index) in offset_paths:
            m.mode_before = "REPEAT_OFFSET"
            m.mode_after = "REPEAT_OFFSET"
        else:
            m.mode_before = mode
            m.mode_after = mode


def _spring_response(t, stiffness=14.0, damping=0.45):
    return physics.spring(t, stiffness, damping)


def _damped_sine(t, frequency=3.0, damping=0.35, phase=0.0):
    return physics.ring(t, frequency, damping, phase)


def _cycles(cfg, default=1.0):
    """Wave count. Loops need a whole number or the seam jumps."""
    freq = max(0.25, float(_g(cfg, "frequency", default)))
    return max(1, int(freq + 0.5)) if _g(cfg, "loop", False) else max(1.0, freq)


def _reverse_if_requested(obj, cfg, f0, f1):
    if not _g(cfg, "reverse", False):
        return
    for fc in compat.get_action_fcurves(obj):
        kps = sorted(list(fc.keyframe_points), key=lambda k: k.co.x)
        if len(kps) < 2:
            continue
        mirror = f0 + f1
        snap = [(k.co.x, k.co.y, k.interpolation, k.easing) for k in kps]
        snap.reverse()
        for kp, (ox, oy, interp, ease) in zip(kps, snap):
            kp.co = (mirror - ox, oy)
            kp.interpolation = interp
            if interp not in {"LINEAR", "CONSTANT"}:
                kp.easing = ease
        fc.update()


def _base_pose(ctx):
    return ctx["rest_loc"].copy(), ctx["rest_rot"].copy(), ctx["rest_scale"].copy()


def _dist(ctx, mult=1.0):
    sz = max(0.5, float(ctx.get("obj_size", 2.0)))
    amp = max(0.05, float(_g(ctx["cfg"], "amplitude", 1.0)))
    return sz * float(_g(ctx["cfg"], "intensity", 1.0)) * amp * mult


def _sample_steps(f0, f1, steps, sample_fn):
    # Key every frame: `steps` is only a floor, sparse keys facet fast motion.
    span = max(1, f1 - f0)
    for i in range(span + 1):
        sample_fn(i / span, f0 + i)


# ---------------------------------------------------------------------------
# CATEGORY A — Position & Translation (1–10)
# ---------------------------------------------------------------------------

def _m01_smooth_dir_entry(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    d = _dir_vec(cfg) * _dist(ctx, 2.2)
    _key(obj, "location", loc - d, f0)
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "EASE_OUT"), {"location"})


def _m02_dir_exit(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    d = _dir_vec(cfg) * _dist(ctx, 2.4)
    _key(obj, "location", loc, f0)
    _key(obj, "location", loc + d, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "EASE_IN"), {"location"})


def _m03_advanced_slide(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    d = dv * _dist(ctx, 2.6)
    tilt = math.radians(10.0 * _g(cfg, "intensity", 1.0))
    ta = Vector((-dv.y, dv.x, 0.0))
    f_mid = f0 + max(1, round((f1 - f0) * 0.72))
    _key(obj, "location", loc - d, f0)
    _key(obj, "location", loc + d * 0.04, f_mid)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x + ta.x * tilt, rot.y + ta.y * tilt, rot.z), "XYZ"), f0)
    _key(obj, "rotation_euler", Euler((rot.x - ta.x * tilt * 0.25, rot.y - ta.y * tilt * 0.25, rot.z), "XYZ"), f_mid)
    _key(obj, "rotation_euler", rot, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "SMOOTH"), {"location", "rotation_euler"})


def _m04_overshoot_slide(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    dist = _dist(ctx, 2.4)
    ov = max(0.02, min(0.6, float(_g(cfg, "overshoot", 0.16))))
    f_over = f0 + max(1, round((f1 - f0) * 0.74))
    _key(obj, "location", loc - dv * dist, f0)
    _key(obj, "location", loc + dv * (dist * ov), f_over)
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location"})


def _m05_elastic_position(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    offset = -_dir_vec(cfg) * _dist(ctx, 2.2)
    stiff = float(_g(cfg, "stiffness", 16.0))
    damp = float(_g(cfg, "damping", 0.28))
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "location", loc + offset * (1.0 - _spring_response(t, stiff, damp)), f))
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m06_floating_entrance(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    dist = _dist(ctx, 1.5)
    phase = float(_g(cfg, "phase", 0.0))
    tilt = math.radians(5.0 * _g(cfg, "intensity", 1.0))

    def _s(t, f):
        e = 1.0 - (1.0 - t) ** 3
        drift = math.sin(t * math.pi * 2.0 + phase) * dist * 0.08 * (1.0 - t)
        _key(obj, "location", loc + Vector((drift, 0.0, -dist * (1.0 - e))), f)
        _key(obj, "rotation_euler", Euler((rot.x + tilt * (1.0 - e), rot.y + tilt * 0.6 * math.sin(t * math.pi) * (1.0 - t), rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 20, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})


def _m07_magnetic_attraction(obj, f0, f1, cfg, ctx):
    """Inverse-square Plummer-softened magnetic attraction integrated via RK4."""
    loc, _, _ = _base_pose(ctx)
    center = ctx.get("group_center", loc + Vector((0, 0, 0)))
    delta = loc - center
    if delta.length < 1e-3:
        delta = _dir_vec(cfg) * _dist(ctx, 1.8)
    offset = delta.normalized() * _dist(ctx, 2.5)
    r0_len = max(1e-4, offset.length)
    # Exact Keplerian radial collapse mu = (pi^2 * r0^3) / (8 * t_fall^2)
    t_fall = max(0.55, 0.92 / max(0.5, float(_g(cfg, "intensity", 1.0)) ** 0.5))
    mu = (math.pi ** 2 * r0_len ** 3) / (8.0 * t_fall * t_fall)
    samples = physics.solve_attractor(
        r0=(offset.x, offset.y, offset.z),
        v0=(0.0, 0.0, 0.0),
        mu=mu,
        softening=max(0.15, r0_len * 0.16),
        drag=float(_g(cfg, "air_drag", 0.15)) * 0.8,
        total_time=1.0,
        steps=max(16, int(f1 - f0)),
        substeps=8,
    )
    # Stop smoothly on first arrival near origin (no elastic shoot-through)
    arrived = False
    for t, pos, _ in samples:
        p = Vector(pos)
        if not arrived and p.dot(offset) <= 0.0:
            arrived = True
        if arrived:
            p = Vector((0.0, 0.0, 0.0))
        else:
            blend = 1.0 - physics.settle_window(t, start=0.86)
            p = p.lerp(Vector((0.0, 0.0, 0.0)), blend)
        _key(obj, "location", loc + p, f0 + round(t * (f1 - f0)))
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m08_magnetic_repulsion(obj, f0, f1, cfg, ctx):
    """Inverse-square Plummer-softened magnetic repulsion integrated via RK4."""
    loc, _, _ = _base_pose(ctx)
    center = ctx.get("group_center", loc - _dir_vec(cfg))
    delta = loc - center
    if delta.length < 1e-3:
        delta = _dir_vec(cfg)
    d_norm = delta.normalized()
    dist = _dist(ctx, 2.8)
    r0 = d_norm * max(0.15, dist * 0.18)
    mu = -max(1.0, dist ** 2 * 3.0 * float(_g(cfg, "intensity", 1.0)))
    samples = physics.solve_attractor(
        r0=(r0.x, r0.y, r0.z),
        v0=(0.0, 0.0, 0.0),
        mu=mu,
        softening=max(0.12, dist * 0.12),
        drag=float(_g(cfg, "air_drag", 0.15)) * 1.2,
        total_time=1.0,
        steps=max(16, int(f1 - f0)),
        substeps=8,
    )
    max_r = max(1e-5, (Vector(samples[-1][1]) - r0).length)
    for t, pos, _ in samples:
        disp = (Vector(pos) - r0) * (dist / max_r)
        _key(obj, "location", loc + disp, f0 + round(t * (f1 - f0)))
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m09_circular_orbit(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    radius = _dist(ctx, 1.6)
    phase = float(_g(cfg, "phase", 0.0)) + ctx.get("index", 0) * (math.tau / max(1, ctx.get("total", 1)))
    turns = _cycles(cfg, 1.5)

    def _s(t, f):
        a = phase + t * math.tau * turns
        _key(obj, "location", loc + Vector((math.cos(a) * radius, math.sin(a) * radius, 0.0)), f)
        _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z + a), "XYZ"), f)

    _sample_steps(f0, f1, 28, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"}, {("rotation_euler", 2)})


def _m10_spiral_entrance(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    radius = _dist(ctx, 1.8)
    height = _dist(ctx, 1.8)
    turns = max(1.0, float(_g(cfg, "frequency", 1.5)))

    def _s(t, f):
        decay = (1.0 - t) ** 2.0
        a = t * math.tau * turns + float(_g(cfg, "phase", 0.0))
        _key(obj, "location", loc + Vector((math.cos(a) * radius * decay, math.sin(a) * radius * decay, height * decay)), f)
        _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z - (1.0 - t) * math.tau), "XYZ"), f)
        _key(obj, "scale", _safe_scale(sc * (0.25 + 0.75 * min(1.0, t * 2.0))), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler", "scale"})


# ---------------------------------------------------------------------------
# CATEGORY B — Rotation & Orientation (11–18)
# ---------------------------------------------------------------------------

def _m11_smooth_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    ang = math.tau * float(_g(cfg, "intensity", 1.0)) * float(_g(cfg, "amplitude", 1.0)) * 0.5
    end = list(rot)
    end[idx] += ang
    _key(obj, "rotation_euler", rot, f0)
    _key(obj, "rotation_euler", end, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "SMOOTH"), {"rotation_euler"})


def _m12_multi_axis_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    amt = math.radians(180.0 * float(_g(cfg, "intensity", 1.0)))
    end = Euler((rot.x + amt * 0.75, rot.y + amt * 0.5, rot.z + amt), "XYZ")
    _key(obj, "rotation_euler", rot, f0)
    _key(obj, "rotation_euler", end, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "SMOOTH"), {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT_OFFSET", {"rotation_euler"})


def _m13_controlled_spin(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    turns = max(0.5, round(float(_g(cfg, "frequency", 1.0)) * 2.0) / 2.0)
    end = list(rot)
    end[idx] += math.tau * turns
    _key(obj, "rotation_euler", rot, f0)
    _key(obj, "rotation_euler", end, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT_OFFSET", {"rotation_euler"})


def _m14_overshoot_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    ang = math.radians(90.0 * float(_g(cfg, "intensity", 1.0)))
    ov = max(0.05, float(_g(cfg, "overshoot", 0.18)))
    f_mid = f0 + max(1, round((f1 - f0) * 0.72))
    start, peak = list(rot), list(rot)
    start[idx] -= ang
    peak[idx] += ang * ov
    _key(obj, "rotation_euler", start, f0)
    _key(obj, "rotation_euler", peak, f_mid)
    _key(obj, "rotation_euler", rot, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"rotation_euler"})


def _m15_elastic_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    ang = math.radians(120.0 * float(_g(cfg, "intensity", 1.0)))
    stiff = float(_g(cfg, "stiffness", 16.0))
    damp = float(_g(cfg, "damping", 0.25))

    def _s(t, f):
        cur = list(rot)
        cur[idx] -= ang * (1.0 - _spring_response(t, stiff, damp))
        _key(obj, "rotation_euler", cur, f)

    _sample_steps(f0, f1, 24, _s)
    _key(obj, "rotation_euler", rot, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})


def _m16_pivot_rotation(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "X")
    radius = max(0.5, float(ctx.get("obj_size", 2.0)) * 0.5)
    sweep = math.radians(65.0 * float(_g(cfg, "intensity", 1.0)))

    def _s(t, f):
        e = 0.5 - 0.5 * math.cos(t * math.pi)
        ang = sweep * math.sin(e * math.pi)
        cur_r = list(rot)
        cur_r[idx] += ang
        # Arc around base edge at -radius Z
        off = Vector((0.0, math.sin(ang) * radius if idx == 0 else 0.0, (1.0 - math.cos(ang)) * -radius * 0.4))
        if idx == 1:
            off.x = -math.sin(ang) * radius
        _key(obj, "location", loc + off, f)
        _key(obj, "rotation_euler", cur_r, f)

    _sample_steps(f0, f1, 20, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})


def _m17_orbital_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    tilt = math.radians(22.0 * float(_g(cfg, "intensity", 1.0)))
    freq = _cycles(cfg)
    phase = float(_g(cfg, "phase", 0.0))

    def _s(t, f):
        a = t * math.tau * freq + phase
        _key(obj, "rotation_euler", Euler((rot.x + math.sin(a) * tilt, rot.y + math.cos(a) * tilt, rot.z + a), "XYZ"), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"rotation_euler"}, {("rotation_euler", 2)})


def _m18_mechanical_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    steps = 4
    step_ang = math.tau / steps
    seg = (f1 - f0) / steps
    cur = list(rot)
    for i in range(steps):
        fa = f0 + round(i * seg)
        fh = f0 + round((i + 0.58) * seg)
        fb = f0 + round((i + 1.0) * seg)
        _key(obj, "rotation_euler", cur, fa)
        _key(obj, "rotation_euler", cur, fh)
        cur = list(cur)
        cur[idx] += step_ang
        _key(obj, "rotation_euler", cur, fb)
    _apply_easing(obj, f0, f1, "BACK_OUT", {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT_OFFSET", {"rotation_euler"})


# ---------------------------------------------------------------------------
# CATEGORY C — Scale & Transform (19–26)
# ---------------------------------------------------------------------------

def _m19_smooth_scale_entry(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    _key(obj, "scale", _safe_scale(sc * 0.001), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "EXPO_OUT"), {"scale"})


def _m20_pop_entrance(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    ov = 1.0 + max(0.04, float(_g(cfg, "overshoot", 0.14)))
    fm = f0 + max(1, round((f1 - f0) * 0.62))
    _key(obj, "scale", _safe_scale(sc * 0.001), f0)
    _key(obj, "scale", sc * ov, fm)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"scale"})


def _m21_overshoot_scale(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    ov = 1.0 + max(0.08, float(_g(cfg, "overshoot", 0.25)) * float(_g(cfg, "intensity", 1.0)))
    f1a = f0 + max(1, round((f1 - f0) * 0.56))
    f2a = f0 + max(2, round((f1 - f0) * 0.80))
    _key(obj, "scale", _safe_scale(sc * 0.05), f0)
    _key(obj, "scale", sc * ov, f1a)
    _key(obj, "scale", sc * (1.0 - (ov - 1.0) * 0.22), f2a)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"scale"})


def _m22_elastic_scale(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    stiff = float(_g(cfg, "stiffness", 16.0))
    damp = float(_g(cfg, "damping", 0.24))
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "scale", _safe_scale(sc * max(0.001, _spring_response(t, stiff, damp))), f))
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"scale"})


def _m23_pulse(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    amp = 0.16 * float(_g(cfg, "intensity", 1.0)) * float(_g(cfg, "amplitude", 1.0))
    freq = _cycles(cfg)
    phase = float(_g(cfg, "phase", 0.0))
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "scale", sc * (1.0 + amp * (0.5 - 0.5 * math.cos(t * math.tau * freq + phase))), f))
    _apply_easing(obj, f0, f1, "LINEAR", {"scale"})
    _maybe_loop(obj, cfg, "REPEAT", {"scale"})


def _m24_breathing(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    g = 0.08 * float(_g(cfg, "intensity", 1.0))
    phase = float(_g(cfg, "phase", 0.0))

    def _s(t, f):
        w = 0.5 - 0.5 * math.cos(t * math.tau + phase)
        sz = 1.0 + g * w
        xy = sz ** -0.5
        _key(obj, "scale", _mul_vec(sc, (xy, xy, sz)), f)

    _sample_steps(f0, f1, 20, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"scale"})
    _maybe_loop(obj, cfg, "REPEAT", {"scale"})


def _m25_squash_and_stretch(obj, f0, f1, cfg, ctx):
    _, _, sc = _base_pose(ctx)
    amt = min(0.45, 0.28 * float(_g(cfg, "intensity", 1.0)))
    keys = [(0.0, 1.0), (0.22, 1.0 - amt), (0.50, 1.0 + amt * 1.1), (0.78, 1.0 - amt * 0.45), (1.0, 1.0)]
    for t, sz in keys:
        xy = max(0.3, sz) ** -0.5
        _key(obj, "scale", _mul_vec(sc, (xy, xy, sz)), f0 + round(t * (f1 - f0)))
    _apply_easing(obj, f0, f1, "SMOOTH", {"scale"})
    _maybe_loop(obj, cfg, "REPEAT", {"scale"})


def _m26_perspective_scale(obj, f0, f1, cfg, ctx):
    loc, _, sc = _base_pose(ctx)
    big = 1.0 + 1.4 * float(_g(cfg, "intensity", 1.0))
    _key(obj, "scale", sc * big, f0)
    _key(obj, "scale", sc * 0.96, f0 + max(1, round((f1 - f0) * 0.72)))
    _key(obj, "scale", sc, f1)
    _key(obj, "location", loc + Vector((0.0, -_dist(ctx, 1.2), 0.0)), f0)
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, "EXPO_OUT", {"scale", "location"})


# ---------------------------------------------------------------------------
# CATEGORY D — Advanced Motion (27–36)
# ---------------------------------------------------------------------------

def _m27_parabolic_motion(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    if abs(dv.z) > 0.5:
        dv = Vector((1.0, 0.0, 0.0))
    span = _dist(ctx, 3.0)
    h = _dist(ctx, 1.6)
    p0 = loc - dv * span
    _sample_steps(f0, f1, 20, lambda t, f: _key(obj, "location", p0.lerp(loc, t) + Vector((0.0, 0.0, 4.0 * h * t * (1.0 - t))), f))
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m28_arc_motion(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    if abs(dv.z) > 0.5:
        dv = Vector((1.0, 0.0, 0.0))
    span = _dist(ctx, 2.6)
    h = _dist(ctx, 1.4)
    p0 = loc - dv * span
    tilt = math.radians(18.0 * float(_g(cfg, "intensity", 1.0)))

    def _s(t, f):
        e = 0.5 - 0.5 * math.cos(t * math.pi)
        _key(obj, "location", p0.lerp(loc, e) + Vector((0.0, 0.0, math.sin(t * math.pi) * h)), f)
        _key(obj, "rotation_euler", Euler((rot.x, rot.y + math.cos(t * math.pi) * tilt * (1.0 - t), rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 20, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})


def _m29_pendulum(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = 0 if _g(cfg, "axis", "X") == "X" else 1
    amp = math.radians(28.0 * float(_g(cfg, "intensity", 1.0)))
    freq = _cycles(cfg)
    phase = float(_g(cfg, "phase", 0.0))

    def _s(t, f):
        cur = list(rot)
        cur[idx] += math.sin(t * math.tau * freq + phase) * amp
        _key(obj, "rotation_euler", cur, f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"rotation_euler"})


def _m30_spring_motion(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    dv = _dir_vec(cfg) * _dist(ctx, 2.0)
    stiff = float(_g(cfg, "stiffness", 20.0))
    damp = float(_g(cfg, "damping", 0.22))
    _sample_steps(f0, f1, 28, lambda t, f: _key(obj, "location", loc - dv * (1.0 - _spring_response(t, stiff, damp)), f))
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m31_damped_oscillation(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    dv = _dir_vec(cfg) * _dist(ctx, 1.1)
    freq = float(_g(cfg, "frequency", 3.5))
    damp = float(_g(cfg, "damping", 0.35))
    phase = float(_g(cfg, "phase", 0.0))
    _sample_steps(f0, f1, 28, lambda t, f: _key(obj, "location", loc + dv * _damped_sine(t, freq, damp, phase), f))
    _key(obj, "location", loc, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})


def _m32_wave_motion(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    amp = _dist(ctx, 0.7)
    tilt = math.radians(14.0 * float(_g(cfg, "intensity", 1.0)))
    freq = _cycles(cfg)
    phase = float(_g(cfg, "phase", 0.0)) + (ctx.get("index", 0) / max(1, ctx.get("total", 1))) * math.tau

    def _s(t, f):
        a = t * math.tau * freq + phase
        _key(obj, "location", loc + Vector((0.0, 0.0, math.sin(a) * amp)), f)
        _key(obj, "rotation_euler", Euler((rot.x, rot.y + math.cos(a) * tilt, rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"})


def _m33_sine_wave_movement(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    amp = _dist(ctx, 0.9)
    freq = _cycles(cfg)
    phase = float(_g(cfg, "phase", 0.0))
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "location", loc + dv * (math.sin(t * math.tau * freq + phase) * amp), f))
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})
    _maybe_loop(obj, cfg, "REPEAT", {"location"})


def _m34_circular_floating(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    r = _dist(ctx, 0.35)
    tilt = math.radians(4.5 * float(_g(cfg, "intensity", 1.0)))
    phase = float(_g(cfg, "phase", 0.0)) + ctx.get("index", 0) * 0.8

    def _s(t, f):
        a = t * math.tau + phase
        _key(obj, "location", loc + Vector((math.cos(a) * r, math.sin(a) * r * 0.65, math.sin(a * 2.0) * r * 0.45)), f)
        _key(obj, "rotation_euler", Euler((rot.x + math.sin(a) * tilt, rot.y + math.cos(a) * tilt, rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"})


def _m35_randomized_floating(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    rng = random.Random(int(_g(cfg, "seed", 1)) + ctx.get("index", 0) * 31)
    amp = _dist(ctx, 0.25)
    tilt = math.radians(6.0 * float(_g(cfg, "intensity", 1.0)))
    px, py, pz = rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)
    kx, ky, kz = rng.choice([1, 2]), rng.choice([1, 2]), rng.choice([1, 2])

    def _s(t, f):
        a = t * math.tau
        _key(obj, "location", loc + Vector((math.sin(a * kx + px) * amp, math.sin(a * ky + py) * amp * 0.7, math.cos(a * kz + pz) * amp)), f)
        _key(obj, "rotation_euler", Euler((rot.x + math.sin(a * ky + px) * tilt, rot.y + math.cos(a * kx + pz) * tilt, rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"})


def _m36_procedural_jitter(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    rng = random.Random(int(_g(cfg, "seed", 1)) + ctx.get("index", 0) * 17)
    amp = _dist(ctx, 0.12)
    tilt = math.radians(4.0 * float(_g(cfg, "intensity", 1.0)))
    steps = max(8, min(40, int(round((f1 - f0) / 2))))
    for i in range(steps + 1):
        t = i / steps
        fade = 0.0 if i in (0, steps) else 1.0
        _key(obj, "location", loc + Vector((rng.uniform(-amp, amp) * fade, rng.uniform(-amp, amp) * fade, rng.uniform(-amp, amp) * fade)), f0 + round(t * (f1 - f0)))
        _key(obj, "rotation_euler", Euler((rot.x + rng.uniform(-tilt, tilt) * fade, rot.y + rng.uniform(-tilt, tilt) * fade, rot.z + rng.uniform(-tilt, tilt) * fade), "XYZ"), f0 + round(t * (f1 - f0)))
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})


# ---------------------------------------------------------------------------
# CATEGORY E — Product Animation & Presentation (37–46)
# ---------------------------------------------------------------------------

def _m37_luxury_product_reveal(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    dist = _dist(ctx, 0.9)
    _key(obj, "location", loc + Vector((0.0, 0.0, -dist)), f0)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x + math.radians(10.0), rot.y, rot.z - math.radians(55.0)), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", _safe_scale(sc * 0.82), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "EXPO_OUT", {"location", "rotation_euler", "scale"})


def _m38_hero_product_entrance(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    d = _dist(ctx, 1.8)
    f_peak = f0 + max(1, round((f1 - f0) * 0.72))
    _key(obj, "location", loc + Vector((0.0, -d, d * 0.25)), f0)
    _key(obj, "location", loc + Vector((0.0, d * 0.05, 0.0)), f_peak)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x - math.radians(14.0), rot.y, rot.z - math.radians(120.0)), "XYZ"), f0)
    _key(obj, "rotation_euler", Euler((rot.x + math.radians(2.0), rot.y, rot.z + math.radians(4.0)), "XYZ"), f_peak)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", _safe_scale(sc * 0.35), f0)
    _key(obj, "scale", sc * 1.05, f_peak)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location", "rotation_euler", "scale"})


def _m39_turntable_presentation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    idx = _axis_idx(cfg, "Z")
    end = list(rot)
    end[idx] += math.tau
    _key(obj, "rotation_euler", rot, f0)
    _key(obj, "rotation_euler", end, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT_OFFSET", {"rotation_euler"})


def _m40_suspended_product(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    amp = _dist(ctx, 0.16)
    tilt = math.radians(3.5 * float(_g(cfg, "intensity", 1.0)))
    phase = float(_g(cfg, "phase", 0.0)) + ctx.get("index", 0) * 0.85

    def _s(t, f):
        a = t * math.tau + phase
        _key(obj, "location", loc + Vector((0.0, 0.0, (1.0 - math.cos(a)) * amp)), f)
        _key(obj, "rotation_euler", Euler((rot.x + math.sin(a + 0.4) * tilt, rot.y + math.cos(a) * tilt * 0.7, rot.z), "XYZ"), f)

    _sample_steps(f0, f1, 20, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"})


def _m41_cinematic_product_rotation(obj, f0, f1, cfg, ctx):
    _, rot, _ = _base_pose(ctx)
    sweep = math.radians(145.0 * float(_g(cfg, "intensity", 1.0)))
    _key(obj, "rotation_euler", Euler((rot.x + math.radians(8.0), rot.y, rot.z - sweep * 0.5), "XYZ"), f0)
    _key(obj, "rotation_euler", Euler((rot.x - math.radians(4.0), rot.y, rot.z + sweep * 0.5), "XYZ"), f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"rotation_euler"})


def _m42_product_drop_settle(obj, f0, f1, cfg, ctx):
    """Newtonian ballistic drop with quadratic air drag, restitution & volume-preserving squash."""
    loc, _, sc = _base_pose(ctx)
    drop = _dist(ctx, 2.5)
    # Fall time scales with 1/sqrt(g); the chosen duration is the Earth-gravity duration
    gravity = max(0.1, float(_g(cfg, "gravity", 9.81)))
    f1 = f0 + max(2, round((f1 - f0) * math.sqrt(9.81 / gravity)))
    sz_ref = max(0.1, float(ctx.get("obj_size", 1.0)))
    squash = min(0.32, 0.18 * float(_g(cfg, "intensity", 1.0)))
    foot = float(ctx.get("foot", 0.0))
    mass = physics.estimate_mass((sz_ref, sz_ref, sz_ref), _g(cfg, "physics_material", "SNAPPY"))
    area = max(0.01, sz_ref * sz_ref * 0.75)
    steps = max(24, int(f1 - f0))
    samples, _ = physics.solve_ballistic_drop(
        height=drop,
        restitution=float(_g(cfg, "bounce", 0.45)),
        max_bounces=int(_g(cfg, "bounces", 3)),
        gravity=float(_g(cfg, "gravity", 9.81)),
        drag_coeff=float(_g(cfg, "air_drag", 0.15)),
        mass=mass,
        area=area,
        squash_max=squash,
        samples=steps,
    )
    for t, z_val, _, sz in samples:
        xy = sz ** -0.5  # exact volume preservation J = xy * xy * sz = 1
        f = f0 + round(t * (f1 - f0))
        _key(obj, "location", loc + Vector((0.0, 0.0, z_val - foot * (1.0 - sz))), f)
        _key(obj, "scale", _mul_vec(sc, (xy, xy, sz)), f)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "scale"})


def _m43_controlled_product_orbit(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    r = _dist(ctx, 1.2)
    sweep = math.radians(120.0 * float(_g(cfg, "intensity", 1.0)))
    phase = float(_g(cfg, "phase", 0.0))

    def _s(t, f):
        e = 0.5 - 0.5 * math.cos(t * math.pi)
        a = phase + (e - 0.5) * sweep
        _key(obj, "location", loc + Vector((math.sin(a) * r, (1.0 - math.cos(a)) * r * 0.5, 0.0)), f)
        _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z + a * 0.65), "XYZ"), f)

    _sample_steps(f0, f1, 24, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})


def _m44_multi_axis_product_reveal(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    d = _dist(ctx, 1.3)
    _key(obj, "location", loc + Vector((-d * 0.5, -d * 0.3, -d * 0.4)), f0)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x - math.radians(24.0), rot.y + math.radians(32.0), rot.z - math.radians(160.0)), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", _safe_scale(sc * 0.55), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "EXPO_OUT", {"location", "rotation_euler", "scale"})


def _m45_floating_product_showcase(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    amp = _dist(ctx, 0.22)
    tilt = math.radians(6.0 * float(_g(cfg, "intensity", 1.0)))

    def _s(t, f):
        a = t * math.tau
        _key(obj, "location", loc + Vector((0.0, 0.0, math.sin(a) * amp + amp)), f)
        _key(obj, "rotation_euler", Euler((rot.x + math.sin(a * 2.0) * tilt * 0.45, rot.y + math.cos(a) * tilt, rot.z + a), "XYZ"), f)

    _sample_steps(f0, f1, 28, _s)
    _apply_easing(obj, f0, f1, "LINEAR", {"location", "rotation_euler"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler"}, {("rotation_euler", 2)})


def _m46_premium_slow_reveal(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    _key(obj, "location", loc + Vector((0.0, 0.0, -_dist(ctx, 0.45))), f0)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z - math.radians(28.0)), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", sc * 0.92, f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location", "rotation_euler", "scale"})


# ---------------------------------------------------------------------------
# CATEGORY F — Advanced Creative & Technical Motion (47–56)
# ---------------------------------------------------------------------------

def _m47_follow_through(obj, f0, f1, cfg, ctx):
    loc, rot, _ = _base_pose(ctx)
    dv = _dir_vec(cfg)
    dist = _dist(ctx, 1.8)
    lag = max(2, round((f1 - f0) * 0.14))
    tilt = math.radians(14.0 * float(_g(cfg, "intensity", 1.0)))
    _key(obj, "location", loc - dv * dist, f0)
    _key(obj, "location", loc, max(f0 + 1, f1 - lag))
    _key(obj, "rotation_euler", Euler((rot.x, rot.y - tilt, rot.z), "XYZ"), f0)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y + tilt * 0.45, rot.z), "XYZ"), max(f0 + 1, f1 - lag))
    _key(obj, "rotation_euler", rot, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location", "rotation_euler"})


def _m48_secondary_motion(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    freq = float(_g(cfg, "frequency", 3.0))
    damp = float(_g(cfg, "damping", 0.35))
    amp = math.radians(12.0 * float(_g(cfg, "intensity", 1.0)))
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "rotation_euler", Euler((rot.x + _damped_sine(t, freq, damp) * amp, rot.y + _damped_sine(t, freq * 0.85, damp, 0.7) * amp, rot.z), "XYZ"), f))
    _key(obj, "rotation_euler", rot, f1)
    _apply_easing(obj, f0, f1, "LINEAR", {"rotation_euler"})


def _m49_staggered_collection_entrance(obj, f0, f1, cfg, ctx):
    loc, _, sc = _base_pose(ctx)
    dv = _dir_vec(cfg, "UP")
    _key(obj, "location", loc - dv * _dist(ctx, 1.4), f0)
    _key(obj, "location", loc, f1)
    _key(obj, "scale", _safe_scale(sc * 0.25), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "BACK_OUT", {"location", "scale"})


def _m50_sequential_object_reveal(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    _key(obj, "location", loc + Vector((0.0, 0.0, -_dist(ctx, 0.75))), f0)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x + math.radians(35.0), rot.y, rot.z), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", _safe_scale(sc * 0.01), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "EXPO_OUT", {"location", "rotation_euler", "scale"})


def _m51_procedural_motion_offset(obj, f0, f1, cfg, ctx):
    loc, _, _ = _base_pose(ctx)
    idx = ctx.get("index", 0)
    total = max(1, ctx.get("total", 1))
    phase = float(_g(cfg, "phase", 0.0)) + (idx / total) * math.tau
    amp = _dist(ctx, 0.6)
    _sample_steps(f0, f1, 24, lambda t, f: _key(obj, "location", loc + Vector((0.0, 0.0, math.sin(t * math.tau + phase) * amp)), f))
    _apply_easing(obj, f0, f1, "LINEAR", {"location"})
    _maybe_loop(obj, cfg, "REPEAT", {"location"})


def _m52_controlled_randomization(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    rng = random.Random(int(_g(cfg, "seed", 1)) + ctx.get("index", 0) * 101)
    offset = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 1))).normalized() * _dist(ctx, rng.uniform(0.8, 1.8))
    spin = Euler((math.radians(rng.uniform(-45, 45)), math.radians(rng.uniform(-45, 45)), math.radians(rng.uniform(-90, 90))), "XYZ")
    _key(obj, "location", loc + offset, f0)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", Euler((rot.x + spin.x, rot.y + spin.y, rot.z + spin.z), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, f1)
    _key(obj, "scale", _safe_scale(sc * rng.uniform(0.3, 0.7)), f0)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "EXPO_OUT", {"location", "rotation_euler", "scale"})


def _m53_multi_object_sync(obj, f0, f1, cfg, ctx):
    loc, _, sc = _base_pose(ctx)
    # Synchronized beat pulse (ignores stagger offset by design!)
    base_f0 = ctx.get("base_start", f0)
    base_f1 = base_f0 + max(4, f1 - f0)
    amp = _dist(ctx, 0.5)
    fm = (base_f0 + base_f1) // 2
    _key(obj, "location", loc, base_f0)
    _key(obj, "location", loc + Vector((0.0, 0.0, amp)), fm)
    _key(obj, "location", loc, base_f1)
    _key(obj, "scale", sc, base_f0)
    _key(obj, "scale", sc * 1.12, fm)
    _key(obj, "scale", sc, base_f1)
    _apply_easing(obj, base_f0, base_f1, "SMOOTH", {"location", "scale"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "scale"})


def _m54_layered_motion_sequence(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    dur = max(6, f1 - f0)
    p1 = f0 + round(dur * 0.45)
    p2 = f0 + round(dur * 0.75)
    # Phase 1: enter -> Phase 2: showcase turn -> Phase 3: settle pop
    _key(obj, "location", loc - _dir_vec(cfg) * _dist(ctx, 1.8), f0)
    _key(obj, "location", loc, p1)
    _key(obj, "location", loc, f1)
    _key(obj, "rotation_euler", rot, p1)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z + math.tau * 0.5), "XYZ"), p2)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z + math.tau), "XYZ"), f1)
    _key(obj, "scale", sc, p2)
    _key(obj, "scale", sc * 1.08, (p2 + f1) // 2)
    _key(obj, "scale", sc, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location", "rotation_euler", "scale"})


def _m55_camera_oriented(obj, f0, f1, cfg, ctx):
    scene = ctx["context"].scene
    cam = scene.camera
    loc, rot, _ = _base_pose(ctx)
    if cam is None:
        _key(obj, "rotation_euler", rot, f0)
        return
    to_cam = (cam.matrix_world.translation - loc).normalized()
    target_rot = to_cam.to_track_quat("Y", "Z").to_euler("XYZ")
    _key(obj, "rotation_euler", rot, f0)
    _key(obj, "rotation_euler", target_rot, f1)
    _apply_easing(obj, f0, f1, _g(cfg, "easing", "SMOOTH"), {"rotation_euler"})


def _m56_reversible_sequence(obj, f0, f1, cfg, ctx):
    loc, rot, sc = _base_pose(ctx)
    dv = _dir_vec(cfg) * _dist(ctx, 1.6)
    fm = (f0 + f1) // 2
    _key(obj, "location", loc - dv, f0)
    _key(obj, "location", loc, fm)
    _key(obj, "location", loc - dv, f1)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z - math.pi * 0.5), "XYZ"), f0)
    _key(obj, "rotation_euler", rot, fm)
    _key(obj, "rotation_euler", Euler((rot.x, rot.y, rot.z - math.pi * 0.5), "XYZ"), f1)
    _key(obj, "scale", sc * 0.75, f0)
    _key(obj, "scale", sc, fm)
    _key(obj, "scale", sc * 0.75, f1)
    _apply_easing(obj, f0, f1, "SMOOTH", {"location", "rotation_euler", "scale"})
    _maybe_loop(obj, cfg, "REPEAT", {"location", "rotation_euler", "scale"})


# ---------------------------------------------------------------------------
# Complete 56-Behaviour Registry
# ---------------------------------------------------------------------------

def _entry(num, mid, name, cat, icon, desc, func, controls, loop=False, req_cam=False):
    return {
        "number": num,
        "id": mid,
        "name": name,
        "category": cat,
        "icon": icon,
        "desc": desc,
        "func": func,
        "controls": controls,
        "supports_loop": loop,
        "requires_camera": req_cam,
    }


MOTIONS = [
    # A. Position & Translation (1–10)
    _entry(1,  "pos_smooth_dir_entry", "Smooth Dir Entry", "POSITION", "IMPORT", "Clean directional arrival into rest pose", _m01_smooth_dir_entry, ("direction", "easing", "amplitude")),
    _entry(2,  "pos_dir_exit", "Directional Exit", "POSITION", "EXPORT", "Smooth directional travel out of frame", _m02_dir_exit, ("direction", "easing", "amplitude")),
    _entry(3,  "pos_adv_slide", "Advanced Slide", "POSITION", "FORWARD", "Slide with banking tilt and subtle settle", _m03_advanced_slide, ("direction", "easing", "amplitude")),
    _entry(4,  "pos_overshoot_slide", "Overshoot Slide", "POSITION", "TRACKING_FORWARDS", "Directional slide with configurable overshoot", _m04_overshoot_slide, ("direction", "overshoot", "amplitude")),
    _entry(5,  "pos_elastic", "Elastic Position", "POSITION", "MOD_WAVE", "Analytic spring-damped positional settle", _m05_elastic_position, ("direction", "stiffness", "damping", "amplitude")),
    _entry(6,  "pos_float_entry", "Floating Entrance", "POSITION", "EMPTY_SINGLE_ARROW", "Soft rising float with decaying drift", _m06_floating_entrance, ("phase", "amplitude")),
    _entry(7,  "pos_mag_attract", "Magnetic Attraction", "POSITION", "FORCE_MAGNETIC", "Accelerating pull toward group center", _m07_magnetic_attraction, ("direction", "amplitude")),
    _entry(8,  "pos_mag_repel", "Magnetic Repulsion", "POSITION", "FORCE_CHARGE", "Impulse push outward from group center", _m08_magnetic_repulsion, ("direction", "amplitude")),
    _entry(9,  "pos_circular_orbit", "Circular Orbit", "POSITION", "CON_FOLLOWPATH", "Orbital path with synced facing angle", _m09_circular_orbit, ("frequency", "phase", "amplitude"), loop=True),
    _entry(10, "pos_spiral_entry", "Spiral Entrance", "POSITION", "FORCE_VORTEX", "Helical decaying spiral down to rest", _m10_spiral_entrance, ("frequency", "phase", "amplitude")),

    # B. Rotation & Orientation (11–18)
    _entry(11, "rot_smooth", "Smooth Rotation", "ROTATION", "FILE_REFRESH", "Clean eased rotation on selected axis", _m11_smooth_rotation, ("axis", "easing", "amplitude")),
    _entry(12, "rot_multi_axis", "Multi-Axis Rotation", "ROTATION", "ORIENTATION_GIMBAL", "Coordinated 3-axis showcase rotation", _m12_multi_axis_rotation, ("easing",), loop=True),
    _entry(13, "rot_controlled_spin", "Controlled Spin", "ROTATION", "LOOP_FORWARDS", "Constant-speed exact-turn spin loop", _m13_controlled_spin, ("axis", "frequency"), loop=True),
    _entry(14, "rot_overshoot", "Overshoot Rotation", "ROTATION", "DRIVER_ROTATIONAL_DIFFERENCE", "Crisp rotation with overshoot settle", _m14_overshoot_rotation, ("axis", "overshoot")),
    _entry(15, "rot_elastic", "Elastic Rotation", "ROTATION", "FORCE_HARMONIC", "Spring-driven elastic rotational settle", _m15_elastic_rotation, ("axis", "stiffness", "damping")),
    _entry(16, "rot_pivot", "Pivot Rotation", "ROTATION", "PIVOT_CURSOR", "Hinged edge-pivot rocking rotation", _m16_pivot_rotation, ("axis",)),
    _entry(17, "rot_orbital", "Orbital Rotation", "ROTATION", "PHYSICS", "Dual-axis precession + continuous spin", _m17_orbital_rotation, ("frequency", "phase"), loop=True),
    _entry(18, "rot_mechanical", "Mechanical Rotation", "ROTATION", "TIME", "Indexed 90° stepped mechanical detent", _m18_mechanical_rotation, ("axis",), loop=True),

    # C. Scale & Transform (19–26)
    _entry(19, "scl_smooth_entry", "Smooth Scale Entry", "SCALE", "FULLSCREEN_ENTER", "Silky exponential scale-up entrance", _m19_smooth_scale_entry, ("easing",)),
    _entry(20, "scl_pop_entry", "Pop Entrance", "SCALE", "PLUS", "Single-crest commercial scale pop", _m20_pop_entrance, ("overshoot",)),
    _entry(21, "scl_overshoot", "Overshoot Scale", "SCALE", "SOLO_ON", "Energetic overshoot and rebound scale", _m21_overshoot_scale, ("overshoot",)),
    _entry(22, "scl_elastic", "Elastic Scale", "SCALE", "MOD_SIMPLEDEFORM", "Analytic spring-driven scale reveal", _m22_elastic_scale, ("stiffness", "damping")),
    _entry(23, "scl_pulse", "Pulse", "SCALE", "HEART", "Rhythmic seamless scale pulse loop", _m23_pulse, ("frequency", "phase", "amplitude"), loop=True),
    _entry(24, "scl_breathing", "Breathing Motion", "SCALE", "FORCE_HARMONIC", "Volume-preserving subtle breathing loop", _m24_breathing, ("phase",), loop=True),
    _entry(25, "scl_squash_stretch", "Squash & Stretch", "SCALE", "MOD_LATTICE", "Classic volume-conserving deformation", _m25_squash_and_stretch, (), loop=True),
    _entry(26, "scl_perspective", "Perspective Scale", "SCALE", "VIEW_PERSPECTIVE", "Slam-in scale coupled with depth travel", _m26_perspective_scale, ("amplitude",)),

    # D. Advanced Motion (27–36)
    _entry(27, "adv_parabolic", "Parabolic Motion", "ADVANCED", "CURVE_BEZCURVE", "True gravity parabolic arc trajectory", _m27_parabolic_motion, ("direction", "amplitude")),
    _entry(28, "adv_arc", "Arc Motion", "ADVANCED", "RNDCURVE", "Eased curved arc with banking rotation", _m28_arc_motion, ("direction", "amplitude")),
    _entry(29, "adv_pendulum", "Pendulum Motion", "ADVANCED", "DRIVER_ROTATIONAL_DIFFERENCE", "Smooth sinusoidal swinging pendulum", _m29_pendulum, ("axis", "frequency", "phase"), loop=True),
    _entry(30, "adv_spring", "Spring Motion", "ADVANCED", "MOD_WAVE", "Underdamped physical spring settle", _m30_spring_motion, ("direction", "stiffness", "damping", "amplitude")),
    _entry(31, "adv_damped_osc", "Damped Oscillation", "ADVANCED", "FORCE_HARMONIC", "Decaying harmonic ring-down vibration", _m31_damped_oscillation, ("direction", "frequency", "damping", "phase", "amplitude")),
    _entry(32, "adv_wave", "Wave Motion", "ADVANCED", "MOD_WAVE", "Phase-shifted traveling wave with tilt", _m32_wave_motion, ("frequency", "phase", "amplitude"), loop=True),
    _entry(33, "adv_sine_move", "Sine-Wave Movement", "ADVANCED", "IPO_SINE", "Pure sinusoidal directional oscillation", _m33_sine_wave_movement, ("direction", "frequency", "phase", "amplitude"), loop=True),
    _entry(34, "adv_circular_float", "Circular Floating", "ADVANCED", "MESH_CIRCLE", "Smooth elliptical floating loop", _m34_circular_floating, ("phase", "amplitude"), loop=True),
    _entry(35, "adv_random_float", "Randomized Floating", "ADVANCED", "FORCE_TURBULENCE", "Seeded Lissajous organic float loop", _m35_randomized_floating, ("seed", "amplitude"), loop=True),
    _entry(36, "adv_jitter", "Procedural Jitter", "ADVANCED", "RNDCURVE", "Seeded high-frequency micro-vibration", _m36_procedural_jitter, ("seed", "amplitude")),

    # E. Product Animation & Presentation (37–46)
    _entry(37, "prd_luxury_reveal", "Luxury Reveal", "PRODUCT", "LIGHT_SUN", "Restrained rise, twist & scale reveal", _m37_luxury_product_reveal, ("amplitude",)),
    _entry(38, "prd_hero_entry", "Hero Entrance", "PRODUCT", "SHADERFX", "Dynamic commercial hero landing reveal", _m38_hero_product_entrance, ("amplitude",)),
    _entry(39, "prd_turntable", "Turntable Presentation", "PRODUCT", "ORIENTATION_GIMBAL", "Seamless product showcase turntable", _m39_turntable_presentation, ("axis",), loop=True),
    _entry(40, "prd_suspended", "Suspended Motion", "PRODUCT", "EMPTY_SINGLE_ARROW", "Zero-gravity subtle product levitation", _m40_suspended_product, ("phase", "amplitude"), loop=True),
    _entry(41, "prd_cinematic_rot", "Cinematic Rotation", "PRODUCT", "CAMERA_DATA", "Weighted studio yaw/pitch hero turn", _m41_cinematic_product_rotation, ()),
    _entry(42, "prd_drop_settle", "Drop & Settle", "PRODUCT", "IMPORT", "Gravity drop with true restitution rebounds", _m42_product_drop_settle, ("amplitude", "bounce", "bounces")),
    _entry(43, "prd_controlled_orbit", "Controlled Orbit", "PRODUCT", "CON_FOLLOWPATH", "Curved hero showcase sweep & settle", _m43_controlled_product_orbit, ("phase", "amplitude")),
    _entry(44, "prd_multi_axis_reveal", "Multi-Axis Reveal", "PRODUCT", "ORIENTATION_LOCAL", "3-axis twist, lift & scale reveal", _m44_multi_axis_product_reveal, ("amplitude",)),
    _entry(45, "prd_floating_showcase", "Floating Showcase", "PRODUCT", "MESH_ICOSPHERE", "Levitation + continuous 360° spin", _m45_floating_product_showcase, ("amplitude",), loop=True),
    _entry(46, "prd_slow_reveal", "Premium Slow Reveal", "PRODUCT", "TIME", "Minimalist ultra-subtle studio reveal", _m46_premium_slow_reveal, ("amplitude",)),

    # F. Advanced Creative & Technical Motion (47–56)
    _entry(47, "crt_follow_through", "Follow-Through", "CREATIVE", "MOD_DYNAMICPAINT", "Trailing rotational inertia after stop", _m47_follow_through, ("direction", "amplitude")),
    _entry(48, "crt_secondary", "Secondary Motion", "CREATIVE", "FORCE_HARMONIC", "Damped secondary wobble accent", _m48_secondary_motion, ("frequency", "damping")),
    _entry(49, "crt_stagger_col", "Staggered Entrance", "CREATIVE", "OUTLINER_COLLECTION", "Overshoot entrance scaled for groups", _m49_staggered_collection_entrance, ("direction", "stagger", "amplitude")),
    _entry(50, "crt_sequential", "Sequential Reveal", "CREATIVE", "SEQ_SEQUENCER", "Clean flip-rise reveal for sequences", _m50_sequential_object_reveal, ("stagger", "amplitude")),
    _entry(51, "crt_motion_offset", "Procedural Offset", "CREATIVE", "MOD_OFFSET", "Evenly phase-shifted group oscillation", _m51_procedural_motion_offset, ("phase", "amplitude"), loop=True),
    _entry(52, "crt_randomization", "Controlled Random", "CREATIVE", "STRANDS", "Seeded unique entry pose per object", _m52_controlled_randomization, ("seed", "amplitude")),
    _entry(53, "crt_sync", "Multi-Object Sync", "CREATIVE", "LINKED", "Unified beat-locked motion across group", _m53_multi_object_sync, ("amplitude",), loop=True),
    _entry(54, "crt_layered_seq", "Layered Sequence", "CREATIVE", "NLA", "3-phase enter → spin → pop sequence", _m54_layered_motion_sequence, ("direction", "amplitude")),
    _entry(55, "crt_camera_orient", "Camera-Oriented", "CREATIVE", "CAMERA_DATA", "Smoothly face active scene camera", _m55_camera_oriented, ("easing",), req_cam=True),
    _entry(56, "crt_reversible", "Reversible Sequence", "CREATIVE", "ARROW_LEFTRIGHT", "Symmetric boomerang in-and-out cycle", _m56_reversible_sequence, ("direction", "amplitude"), loop=True),
]

MOTION_BY_ID = {m["id"]: m for m in MOTIONS}


def get_motion(motion_id):
    return MOTION_BY_ID.get(motion_id)


def get_motions_for_category(cat_id, search=""):
    q = (search or "").strip().lower()
    out = []
    for m in MOTIONS:
        if cat_id not in ("ALL", "", None) and m["category"] != cat_id:
            continue
        if q and q not in m["name"].lower() and q not in m["desc"].lower() and q not in m["id"].lower():
            continue
        out.append(m)
    return out


def execute_motion(motion_id, target, start_frame, duration_frames, cfg, ctx):
    """Run motion_id cleanly and apply optional reversal."""
    meta = get_motion(motion_id)
    if meta is None:
        raise ValueError(f"Unknown motion behaviour: {motion_id}")
    f0 = int(round(start_frame))
    f1 = f0 + max(4, int(round(duration_frames)))
    meta["func"](target, f0, f1, cfg, ctx)
    _reverse_if_requested(target, cfg, f0, f1)
    return meta
