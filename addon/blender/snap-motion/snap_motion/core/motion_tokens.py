"""Shared motion design tokens, explicit Bezier curves, and timing helpers.

Defines timing in seconds (converted via scene fps / fps_base) so every preset
feels identical at 24, 30, 60 fps and NTSC fractional frame rates.
"""

from mathutils import Vector

# ---------------------------------------------------------------------------
# Named Timing Tokens (seconds)
# ---------------------------------------------------------------------------

TIMING_TOKENS = {
    "quick": 0.35,     # crisp exits, hit beats, micro-accents
    "standard": 0.60,  # signature entrances, reveals
    "slow": 0.85,      # stately slides, hero camera moves
}

# Reference FPS used to interpret legacy frame-based props.duration values
BASE_FPS = 24.0

# ---------------------------------------------------------------------------
# Named Easing Curves (normalized cubic Bezier control points: x1, y1, x2, y2)
# ---------------------------------------------------------------------------

BEZIER_CURVES = {
    "commercial_out": (0.16, 1.00, 0.30, 1.00),     # fast arrival, velvety settle
    "commercial_in": (0.65, 0.00, 0.84, 0.25),      # gentle start, crisp acceleration
    "commercial_in_out": (0.42, 0.00, 0.20, 1.00),  # weighted S-curve, soft landing
    "snappy_out": (0.08, 0.92, 0.22, 1.00),         # sharper launch, cushioned stop
    "pop_attack": (0.28, 0.70, 0.38, 1.00),         # weighted pop rise (<=40% jump on f1)
    "soft_settle": (0.33, 0.00, 0.25, 1.00),        # calm rebound back to rest
    "linear": (0.00, 0.00, 1.00, 1.00),             # constant velocity (loops/physics)
}

# ---------------------------------------------------------------------------
# FPS & Time Conversion Helpers
# ---------------------------------------------------------------------------

def get_scene_fps(scene):
    """Return effective scene frame rate (fps / fps_base)."""
    render = getattr(scene, "render", None)
    if render is None:
        return BASE_FPS
    fps = float(getattr(render, "fps", BASE_FPS))
    fps_base = float(getattr(render, "fps_base", 1.0)) or 1.0
    return max(1.0, fps / fps_base)


def sec_to_frames(seconds, scene, min_frames=1):
    """Convert a duration in seconds to integer frames using scene fps."""
    return max(min_frames, round(float(seconds) * get_scene_fps(scene)))


def frames_to_sec(frames, scene):
    """Convert a frame count to seconds using scene fps."""
    return float(frames) / get_scene_fps(scene)


def token_frames(token_name, scene, scale=1.0, min_frames=1):
    """Return frame count for a named timing token ('quick', 'standard', 'slow')."""
    base_sec = TIMING_TOKENS.get(token_name, TIMING_TOKENS["standard"])
    return sec_to_frames(base_sec * scale, scene, min_frames=min_frames)


def duration_frames(props, scene, min_frames=4):
    """Convert props.duration (authored at 24 fps) to equivalent frames at scene fps."""
    seconds = max(0.05, float(getattr(props, "duration", 24)) / BASE_FPS)
    return sec_to_frames(seconds, scene, min_frames=min_frames)


def secondary_delay(scene, frames_at_24=3):
    """Convert a secondary-motion lag (2-4 frames at 24 fps) to scene fps."""
    return sec_to_frames(float(frames_at_24) / BASE_FPS, scene, min_frames=1)


def phase_frames(start_frame, phase_durations_sec, scene):
    """Convert a sequence of phase durations (seconds) into cumulative frame markers.

    Returns a list of length len(phase_durations_sec) + 1 starting at start_frame.
    """
    markers = [int(round(start_frame))]
    elapsed = 0.0
    for dt in phase_durations_sec:
        elapsed += max(0.0, float(dt))
        f = int(round(start_frame)) + sec_to_frames(elapsed, scene, min_frames=1)
        if f <= markers[-1]:
            f = markers[-1] + 1
        markers.append(f)
    return markers


# ---------------------------------------------------------------------------
# Spatial & Pose Helpers
# ---------------------------------------------------------------------------

def clamped_distance(obj_size, multiplier=2.0, min_dist=0.15, max_dist=12.0):
    """Scale travel distance with object size while clamping tiny/huge extremes."""
    raw = float(obj_size) * float(multiplier)
    return max(min_dist, min(max_dist, raw))


def anticipation_value(rest, target, fraction=0.03):
    """Return a restrained anticipation pose pulling slightly opposite to travel."""
    if isinstance(rest, Vector):
        return rest - (target - rest) * fraction
    return rest - (target - rest) * fraction


def settle_overshoot(rest, from_val, overshoot=0.03):
    """Return a restrained overshoot pose past rest along the incoming direction."""
    if isinstance(rest, Vector):
        return rest + (rest - from_val) * overshoot
    return rest + (rest - from_val) * overshoot


# ---------------------------------------------------------------------------
# Explicit Bezier Handle Application
# ---------------------------------------------------------------------------

def apply_bezier_segment(fcurve, f0, f1, curve="commercial_out"):
    """Apply explicit FREE Bezier handles to the segment between keys f0 and f1.

    Uses normalized cubic Bezier control points (x1, y1, x2, y2), clamped inside
    [f0, f1] on X so time never loops backwards.
    """
    if fcurve is None:
        return False
    cp = BEZIER_CURVES.get(curve, curve) if isinstance(curve, str) else curve
    if not cp or len(cp) != 4:
        return False
    x1, y1, x2, y2 = cp
    x1 = max(0.0, min(1.0, float(x1)))
    x2 = max(0.0, min(1.0, float(x2)))

    k0 = next((kp for kp in fcurve.keyframe_points if abs(kp.co.x - f0) < 0.05), None)
    k1 = next((kp for kp in fcurve.keyframe_points if abs(kp.co.x - f1) < 0.05), None)
    if k0 is None or k1 is None:
        return False

    dx = k1.co.x - k0.co.x
    dy = k1.co.y - k0.co.y
    if abs(dx) < 1e-6:
        return False

    k0.interpolation = "BEZIER"
    k0.handle_right_type = "FREE"
    k0.handle_right = (k0.co.x + dx * x1, k0.co.y + dy * y1)

    k1.handle_left_type = "FREE"
    k1.handle_left = (k0.co.x + dx * x2, k0.co.y + dy * y2)

    try:
        fcurve.update()
    except Exception:
        pass
    return True


def apply_bezier_curve(obj, data_paths, f0, f1, curve="commercial_out", index=-1):
    """Apply an explicit named Bezier curve to all matching F-curves on obj."""
    from . import anim_utils as au

    count = 0
    for fc in au.get_action_fcurves(obj):
        if data_paths and fc.data_path not in data_paths:
            continue
        if index != -1 and fc.array_index != index:
            continue
        if apply_bezier_segment(fc, f0, f1, curve=curve):
            count += 1
    return count
