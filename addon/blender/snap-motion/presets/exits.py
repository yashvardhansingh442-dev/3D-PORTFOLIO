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
    rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)
    dir_vec = (au.get_direction_vector(props.direction) + Vector((0.0, 0.0, 0.65))).normalized()
    dist = au.get_motion_distance(target, props.intensity, base_multiplier=3.2)
    f0 = start
    f1 = start + max(1, round(dur * 0.18))
    f2 = start + max(2, dur)

    au.insert_key(target, "location", rest_loc, f0)
    au.insert_key(target, "location", rest_loc - dir_vec * (dist * 0.07), f1)
    au.insert_key(target, "location", rest_loc + dir_vec * dist, f2)

    au.insert_key(target, "rotation_euler", rest_rot, f0)
    au.insert_key(target, "rotation_euler", Euler((rest_rot.x + math.tau * 0.8, rest_rot.y + math.tau * 0.4, rest_rot.z + math.tau), "XYZ"), f2)

    au.insert_key(target, "scale", rest_scale, f1)
    au.insert_key(target, "scale", au.safe_nonzero_scale(au.scale_vec(rest_scale, (0.1, 0.1, 0.1))), f2)

    au.apply_easing_to_range(target, f0, f2, "SMOOTH", {"location", "rotation_euler", "scale"})
    au.set_keyframe_interpolation(target, f1, interp="EXPO", ease="EASE_IN", data_paths={"location"})


PRESETS = [
    {"id": "pop_out", "name": "Pop Out", "icon": "REMOVE", "desc": "Anticipation bulge then pop vanish", "func": _apply_pop_out},
    {"id": "slide_out", "name": "Slide Out", "icon": "BACK", "desc": "Pullback whip slide off-screen", "func": _apply_slide_out},
    {"id": "drop_out", "name": "Drop Out", "icon": "EXPORT", "desc": "Quick hop then accelerating drop", "func": _apply_drop_out},
    {"id": "spin_out", "name": "Spin Out", "icon": "LOOP_BACK", "desc": "Fast twist shrink-out transition", "func": _apply_spin_out},
    {"id": "flip_out", "name": "Flip Out", "icon": "MOD_MIRROR", "desc": "Flip away flat and disappear", "func": _apply_flip_out},
    {"id": "kick_away", "name": "Kick Away", "icon": "OUTLINER_OB_FORCE_FIELD", "desc": "Energetic diagonal tumble exit", "func": _apply_kick_away},
]
