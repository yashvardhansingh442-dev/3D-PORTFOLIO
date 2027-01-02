"""Pure Exit & Outro animation presets."""

import math
from mathutils import Vector, Euler
from ..core import anim_utils as au


def _apply_pop_out(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    amt = props.intensity
    f0 = start
    f1 = start + max(1, round(dur * 0.3))
    f2 = start + max(2, dur)

    au.insert_key(target, "scale", rest_scale, f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (1.0 + 0.16 * amt,) * 3), f1)
    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001))), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"scale"})
    au.set_keyframe_interpolation(target, f1, interp="CUBIC", ease="EASE_IN", data_paths={"scale"})


def _apply_slide_out(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dir_vec = au.get_direction_vector(props.direction)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=2.6)
    f0 = start
    f1 = start + max(1, round(dur * 0.22))
    f2 = start + max(2, dur)

    tilt_amt = math.radians(10.0 * props.intensity)
    tilt_axis = Vector((-dir_vec.y, dir_vec.x, 0.0))
    tilt_euler = Euler((rest_rot.x + tilt_axis.x * tilt_amt, rest_rot.y + tilt_axis.y * tilt_amt, rest_rot.z), "XYZ")

    au.insert_key(target, "location", rest_loc, f0)
    au.insert_key(target, "location", rest_loc - dir_vec * (dist * 0.08), f1)
    au.insert_key(target, "location", rest_loc + dir_vec * dist, f2)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", tilt_euler, f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"location", "rotation_euler"})
    au.set_keyframe_interpolation(target, f1, interp="CUBIC", ease="EASE_IN", data_paths={"location"})


def _apply_drop_out(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=2.8)
    f0 = start
    f1 = start + max(1, round(dur * 0.24))
    f2 = start + max(2, dur)

    au.insert_key(target, "location", rest_loc, f0)
    au.insert_key(target, "location", rest_loc + Vector((0, 0, dist * 0.14)), f1)
    au.insert_key(target, "location", rest_loc - Vector((0, 0, dist)), f2)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x + math.radians(16 * props.intensity), rest_rot.y, rest_rot.z), "XYZ"), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"location", "rotation_euler"})
    au.set_keyframe_interpolation(target, f1, interp="QUAD", ease="EASE_IN", data_paths={"location"})


def _apply_fly_up(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=3.0)
    f0 = start
    f1 = start + max(1, round(dur * 0.22))
    f2 = start + max(2, dur)

    au.insert_key(target, "location", rest_loc, f0)
    au.insert_key(target, "location", rest_loc - Vector((0, 0, dist * 0.06)), f1)
    au.insert_key(target, "location", rest_loc + Vector((0, 0, dist)), f2)

    au.insert_key(target, "scale", rest_scale, f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (1.12, 1.12, 0.86)), f1)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (0.8, 0.8, 1.32)), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"location", "scale"})
    au.set_keyframe_interpolation(target, f1, interp="EXPO", ease="EASE_IN", data_paths={"location"})


def _apply_spin_out(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    turns = math.tau * max(0.5, props.intensity)
    f0 = start
    f1 = start + max(1, round(dur * 0.2))
    f2 = start + max(2, dur)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z - math.radians(18)), "XYZ"), f1)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + turns), "XYZ"), f2)

    au.insert_key(target, "scale", rest_scale, f0)
    au.insert_key(target, "scale", au.scale_vec(rest_scale, (1.08, 1.08, 1.08)), f1)
    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.001, 0.001, 0.001))), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"rotation_euler", "scale"})
    au.set_keyframe_interpolation(target, f1, interp="CUBIC", ease="EASE_IN", data_paths={"rotation_euler", "scale"})


def _apply_flip_out(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    f0 = start
    f1 = start + max(1, round(dur * 0.22))
    f2 = start + max(2, dur)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x - math.radians(12), rest_rot.y, rest_rot.z), "XYZ"), f1)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x + math.radians(95), rest_rot.y, rest_rot.z), "XYZ"), f2)

    au.insert_key(target, "scale", rest_scale, f1)
    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.05, 0.05, 0.05))), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"rotation_euler", "scale"})


def _apply_shrink_vanish(target, start, dur, props, ctx_data):
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    f0 = start
    f1 = start + max(2, dur)

    au.insert_key(target, "scale", rest_scale, f0)
    au.insert_key(target, "scale", au.safe_nonzero_scale((0.001, 0.001, 0.001)), f1)
    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x, rest_rot.y, rest_rot.z + math.radians(120 * props.intensity)), "XYZ"), f1)

    au.apply_easing_to_range(target, f0, f1, "EASE_IN", {"scale", "rotation_euler"})


def _apply_kick_away(target, start, dur, props, ctx_data):
    """Real 3D Euler rigid-body tumble exit with inertia tensor, drag & floor bounce."""
    from mathutils import Quaternion
    from ..core import physics

    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    raw = ctx_data.get("raw_object", target)
    _, size_w, _, max_dim = au.get_hierarchy_world_bbox_info(raw)
    dir_vec = au.get_direction_vector(props.direction)
    strength = max(0.3, float(props.intensity))
    mass = physics.estimate_mass((size_w.x, size_w.y, size_w.z), getattr(props, "physics_material", "SNAPPY"))
    inertia = physics.estimate_inertia_tensor((size_w.x, size_w.y, size_w.z), mass)
    area = max(0.01, size_w.x * size_w.y * 0.75)

    # Initial kick impulse velocity & coupled spin angular velocity
    speed = max(2.0, max_dim * 3.8 * strength)
    lin_vel = (dir_vec.x * speed, dir_vec.y * speed, max(2.2, max_dim * 2.8 * strength))
    spin = 6.5 * strength
    ang_vel = (
        -dir_vec.y * spin + 1.8 * strength,
        dir_vec.x * spin + 1.1 * strength,
        2.6 * strength,
    )
    length = max(12, dur)
    samples = physics.solve_rigid_kick(
        lin_vel=lin_vel,
        ang_vel=ang_vel,
        inertia=inertia,
        gravity=float(getattr(props, "gravity", 9.81)),
        drag_coeff=float(getattr(props, "air_drag", 0.15)),
        mass=mass,
        area=area,
        restitution=float(getattr(props, "bounce", 0.42)),
        friction=float(getattr(props, "friction", 0.50)),
        floor_z=-max(0.0, size_w.z * 0.5),
        half_height=max(0.0, size_w.z * 0.5),
        total_time=max(0.8, length / 24.0),
        steps=length,
        substeps=8,
    )
    rest_q = rest_rot.to_quaternion()
    prev_e = rest_rot.copy()
    for i, (t, pos, qwxyz, _, _) in enumerate(samples):
        q_world = rest_q @ Quaternion(qwxyz)
        e_rot = q_world.to_euler("XYZ", prev_e)
        prev_e = e_rot.copy()
        au.insert_key(target, "location", rest_loc + Vector(pos), start + i)
        au.insert_key(target, "rotation_euler", e_rot, start + i)
        # Keep full scale until final vanish tail
        if t < 0.75:
            sc = rest_scale
        else:
            u = (t - 0.75) / 0.25
            sc = au.safe_nonzero_scale(au.scale_vec(rest_scale, (max(0.05, 1.0 - u * u),) * 3))
        au.insert_key(target, "scale", sc, start + i)
    au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "rotation_euler", "scale"}, preserve_custom_handles=False)


PRESETS = [
    {"id": "pop_out", "name": "Pop Out", "icon": "REMOVE", "desc": "Anticipation bulge then pop vanish", "func": _apply_pop_out},
    {"id": "slide_out", "name": "Slide Out", "icon": "BACK", "desc": "Pullback whip slide off-screen", "func": _apply_slide_out},
    {"id": "drop_out", "name": "Drop Out", "icon": "EXPORT", "desc": "Quick hop then accelerating drop", "func": _apply_drop_out},
    {"id": "spin_out", "name": "Spin Out", "icon": "LOOP_BACK", "desc": "Fast twist shrink-out transition", "func": _apply_spin_out},
    {"id": "flip_out", "name": "Flip Out", "icon": "MOD_MIRROR", "desc": "Flip away flat and disappear", "func": _apply_flip_out},
    {"id": "kick_away", "name": "Kick Away", "icon": "OUTLINER_OB_FORCE_FIELD", "desc": "Energetic diagonal tumble exit", "func": _apply_kick_away},
]
