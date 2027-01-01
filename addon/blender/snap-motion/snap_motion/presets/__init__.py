"""Preset registry & one-click dispatcher (Magic FX + Pure Animation tabs)."""

from . import magic_fx, entrances, exits, motion_loops, path_array, emphasis, camera_rigs

CATEGORIES = [
    ("MAGIC", "Magic", "SHADERFX", magic_fx.MAGIC_PRESETS),
    ("ENTRANCE", "In", "IMPORT", entrances.PRESETS),
    ("EXIT", "Out", "EXPORT", exits.PRESETS),
    ("LOOP", "Loop", "LOOP_FORWARDS", motion_loops.PRESETS),
    ("PATH", "Flow", "CURVE_PATH", path_array.PRESETS),
    ("EMPHASIS", "Pop", "SOLO_ON", emphasis.PRESETS),
    ("CAMERA", "Cam", "CAMERA_DATA", camera_rigs.PRESETS),
]

CATEGORY_PRESETS = {cat_id: plist for cat_id, _, _, plist in CATEGORIES}

ALL_PRESETS = {}
PRESET_CATEGORY = {}
for cat_id, _, _, plist in CATEGORIES:
    for p in plist:
        ALL_PRESETS[p["id"]] = p
        PRESET_CATEGORY[p["id"]] = cat_id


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
    "mesh_gen": ("duration", "intensity"),
    "ripples": ("intensity",),
    "easy_grid": ("intensity",),
    "quick_twist": ("intensity",),
    "wave_landscape": ("intensity",),
    "unfold": ("duration", "intensity"),
    "trail_gen": ("duration", "intensity"),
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
    "orbit_ring": ("duration", "intensity"),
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
    "cam_handheld": ("intensity",),
}


def get_presets_for_category(cat_id):
    return CATEGORY_PRESETS.get(cat_id, magic_fx.MAGIC_PRESETS)


def get_preset(preset_id):
    return ALL_PRESETS.get(preset_id)


def get_preset_category(preset_id):
    return PRESET_CATEGORY.get(preset_id, "ENTRANCE")


def get_preset_controls(preset_id):
    """Return tuple of controls ('duration', 'intensity', 'direction', 'easing') used by preset_id."""
    return PRESET_CONTROLS.get(preset_id, ("duration", "intensity"))


def get_category_controls(cat_id):
    """Return set of controls used by at least one preset in cat_id."""
    used = set()
    for p in get_presets_for_category(cat_id):
        used.update(get_preset_controls(p["id"]))
    return used
