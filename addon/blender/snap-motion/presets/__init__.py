"""Preset registry & one-click dispatcher (Magic FX + Pure Animation tabs)."""

from . import magic_fx, entrances, exits, motion_loops, path_array, emphasis, camera_rigs, pro_library, curated_50

CATEGORIES = curated_50.CURATED_CATEGORIES
CATEGORY_PRESETS = {cat_id: plist for cat_id, _, _, plist in CATEGORIES}

# Active curated 50-preset lookup + legacy fallback pool for old .blend Update calls
_LEGACY_CLASSIC = {}
for _legacy_list in (
    magic_fx.MAGIC_PRESETS,
    entrances.PRESETS,
    exits.PRESETS,
    motion_loops.PRESETS,
    path_array.PRESETS,
    emphasis.PRESETS,
    camera_rigs.PRESETS,
):
    for _p in _legacy_list:
        _LEGACY_CLASSIC[_p["id"]] = _p

ALL_PRESETS = dict(curated_50.CURATED_BY_ID)
PRESET_CATEGORY = dict(curated_50.CURATED_CATEGORY_OF)

_LEGACY_CAT_MAP = {
    "EXIT": "ENTRANCE",
    "EMPHASIS": "LOOP",
    "PRO56": "ENTRANCE",
}


# Audited control usage per preset: only controls that actually affect the preset.
# Allowed keys: "duration", "intensity", "direction", "easing"
PRESET_CONTROLS = {
    # Magic FX (16)
    "soft_balls": ("intensity",),
    "bubbles_on_path": ("intensity",),
    "slideshow_b": ("duration", "intensity"),
    "good_shapekeys": ("duration", "intensity"),
    "auto_animate": ("duration", "intensity"),
    "gear_platform": ("duration", "intensity"),
    "projector": ("intensity",),
    "ice_off": ("duration", "intensity"),
    "the_tornado": ("duration", "intensity"),
    "mesh_gen": ("duration", "intensity", "direction"),
    "ripples": ("intensity",),
    "easy_grid": ("intensity",),
    "quick_twist": ("intensity",),
    "wave_landscape": ("intensity",),
    "unfold": ("duration", "intensity"),
    "trail_gen": ("duration", "intensity"),
    "path_stream": ("intensity",),
    "ring_fan": ("duration", "intensity"),
    # In (7)
    "pop_in": ("duration", "intensity"),
    "slide_in": ("duration", "intensity", "direction", "easing"),
    "drop_bounce": ("duration", "intensity"),
    "spin_in": ("duration", "intensity"),
    "flip_in": ("duration", "direction"),
    "swing_in": ("duration", "intensity"),
    "zoom_snap": ("duration", "intensity"),
    # Out (6)
    "pop_out": ("duration", "intensity"),
    "slide_out": ("duration", "intensity", "direction"),
    "drop_out": ("duration", "intensity"),
    "spin_out": ("duration", "intensity"),
    "flip_out": ("duration",),
    "kick_away": ("duration", "intensity", "direction"),
    # Loop (7)
    "levitate": ("duration", "intensity"),
    "turntable": ("duration", "direction"),
    "pendulum": ("duration", "intensity", "direction"),
    "heartbeat": ("duration", "intensity"),
    "breathe": ("duration", "intensity"),
    "gyro_spin": ("duration",),
    "clock_tick": ("duration",),
    # Flow (6)
    "roll_on_surface": ("duration", "intensity", "direction", "easing"),
    "orbit_ring": ("duration", "intensity", "direction"),
    "wave_line": ("duration", "intensity"),
    "radial_burst": ("duration", "intensity"),
    "cascade_fall": ("duration", "intensity", "direction"),
    "follow_curve": ("duration",),
    # Pop (5)
    "impact_shake": ("duration", "intensity"),
    "squash_jump": ("duration", "intensity"),
    "wiggle_hit": ("duration", "intensity"),
    "snap_spin": ("duration",),
    "kick_tilt": ("duration", "intensity"),
    # Cam (6)
    "cam_push_in": ("duration", "intensity", "easing"),
    "cam_orbit": ("duration", "direction"),
    "cam_dolly_zoom": ("duration", "intensity"),
    "cam_crane": ("duration", "intensity", "easing"),
    "cam_whip_pan": ("duration", "intensity", "direction"),
    "cam_handheld": ("duration", "intensity"),
}


# Audited physics control usage for classic presets wired to core/physics.
CLASSIC_PHYSICS_CONTROLS = {
    "swing_in": ("gravity", "damping"),
    "pendulum": ("gravity",),
    "impact_shake": ("damping",),
    "squash_jump": ("gravity", "air_drag", "stiffness", "damping", "physics_material"),
    "kick_away": ("gravity", "air_drag", "friction", "bounce", "physics_material"),
}


def get_presets_for_category(cat_id):
    mapped = _LEGACY_CAT_MAP.get(cat_id, cat_id)
    return CATEGORY_PRESETS.get(mapped, ())


def get_preset(preset_id):
    if not preset_id:
        return None
    return ALL_PRESETS.get(preset_id) or _LEGACY_CLASSIC.get(preset_id)


def get_preset_category(preset_id):
    if preset_id in PRESET_CATEGORY:
        return PRESET_CATEGORY[preset_id]
    if preset_id in _LEGACY_CLASSIC:
        for cat_id, plist in (
            ("MAGIC", magic_fx.MAGIC_PRESETS),
            ("ENTRANCE", entrances.PRESETS),
            ("ENTRANCE", exits.PRESETS),
            ("LOOP", motion_loops.PRESETS),
            ("PATH", path_array.PRESETS),
            ("LOOP", emphasis.PRESETS),
            ("CAMERA", camera_rigs.PRESETS),
        ):
            if any(p["id"] == preset_id for p in plist):
                return cat_id
    return "ENTRANCE"


def get_preset_controls(preset_id):
    """Return tuple of timing controls ('duration', 'intensity', 'direction', 'easing') used by preset_id."""
    if not preset_id:
        return ("duration", "intensity")
    meta = curated_50.CURATED_BY_ID.get(preset_id)
    if meta and meta.get("kind") == "pro":
        return tuple(c for c in meta.get("controls", ()) if c in {"duration", "intensity", "direction", "easing"}) or ("duration", "intensity")
    pro_meta = pro_library.get_motion(preset_id)
    if pro_meta is not None:
        return tuple(c for c in pro_meta.get("controls", ()) if c in {"duration", "intensity", "direction", "easing"}) or ("duration", "intensity")
    return PRESET_CONTROLS.get(preset_id, ("duration", "intensity"))


def get_physics_controls(preset_id):
    """Return (used_controls_set, is_pro_motion, supports_loop) for any classic or Pro preset."""
    if not preset_id:
        return set(), False, False
    pro_meta = pro_library.get_motion(preset_id)
    if pro_meta is not None:
        used = set(pro_meta.get("controls", ()))
        # Wire real world-physics controls for Pro motions that consume them
        if preset_id == "prd_drop_settle":
            used |= {"gravity", "air_drag", "physics_material"}
        elif preset_id in {"pos_mag_attract", "pos_mag_repulse"}:
            used |= {"air_drag"}
        return used, True, bool(pro_meta.get("supports_loop", False))
    classic_phys = set(CLASSIC_PHYSICS_CONTROLS.get(preset_id, ()))
    return classic_phys, False, False


def resolve_timing_controls(category, last_preset_id):
    """Shared normalized helper returning (available_controls, active_controls) for Timing panel."""
    mapped = _LEGACY_CAT_MAP.get(category, category)
    cat_controls = get_category_controls(mapped)
    active_controls = set(cat_controls)
    if last_preset_id:
        pro_meta = pro_library.get_motion(last_preset_id)
        if pro_meta is not None:
            active_controls = set(get_preset_controls(last_preset_id))
        elif get_preset(last_preset_id) is not None and get_preset_category(last_preset_id) == mapped:
            active_controls = set(get_preset_controls(last_preset_id))
    return cat_controls, active_controls


def get_category_controls(cat_id):
    """Return set of controls used by at least one preset in cat_id."""
    mapped = _LEGACY_CAT_MAP.get(cat_id, cat_id)
    used = {"duration", "intensity"}
    for p in get_presets_for_category(mapped):
        used.update(get_preset_controls(p["id"]))
    return used
