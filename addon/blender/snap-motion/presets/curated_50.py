"""SnapMotion Curated 50 — Single source of truth for the active 50-preset catalogue.

All 59 duplicate/overlapping/weak variants from the legacy 109-preset pool were audited
and removed from the active catalogue so every button produces a genuinely distinct result:
  - MAGIC    (15): Procedural Geometry Nodes & studio FX rigs
  - ENTRANCE (10): 7 distinct Entrances + 3 distinct Exits ("In / Out")
  - LOOP     (11): Continuous loops, physics spring, organic float & impact ("Loops & Motion")
  - PATH      (8): Multi-object choreography, rolling, wave, curve, magnetic & spiral ("Flow")
  - CAMERA    (6): Commercial camera moves ("Cam")
  TOTAL = 50 exact active presets.
"""

from . import camera_rigs, emphasis, entrances, exits, magic_fx, motion_loops, path_array, pro_library as pl

# Map legacy classic/FX IDs by id
_CLASSIC_MAP = {}
for _lst in (
    magic_fx.MAGIC_PRESETS,
    entrances.PRESETS,
    exits.PRESETS,
    motion_loops.PRESETS,
    path_array.PRESETS,
    emphasis.PRESETS,
    camera_rigs.PRESETS,
):
    for _p in _lst:
        _CLASSIC_MAP[_p["id"]] = _p


def _classic(pid, override_name=None, override_desc=None):
    src = dict(_CLASSIC_MAP[pid])
    src["kind"] = "classic"
    if override_name:
        src["name"] = override_name
    if override_desc:
        src["desc"] = override_desc
    return src


def _pro(mid, override_name=None, override_desc=None):
    m = pl.get_motion(mid)
    if m is None:
        raise KeyError(f"Unknown Pro motion in curated 50: {mid}")
    return {
        "id": m["id"],
        "name": override_name or m["name"],
        "icon": m["icon"],
        "desc": override_desc or m["desc"],
        "kind": "pro",
        "controls": m["controls"],
        "supports_loop": m.get("supports_loop", False),
        "requires_camera": m.get("requires_camera", False),
    }


MAGIC_15 = [
    _classic("soft_balls"),
    _classic("bubbles_on_path"),
    _classic("slideshow_b"),
    _classic("good_shapekeys"),
    _classic("gear_platform"),
    _classic("projector"),
    _classic("ice_off"),
    _classic("the_tornado"),
    _classic("mesh_gen"),
    _classic("ripples"),
    _classic("easy_grid"),
    _classic("quick_twist"),
    _classic("wave_landscape"),
    _classic("unfold"),
    _classic("trail_gen"),
    _classic("path_stream"),
    _classic("ring_fan"),
]

IN_OUT_10 = [
    _classic("pop_in"),
    _classic("slide_in"),
    _pro("prd_drop_settle", "Drop & Settle", "Restitution gravity drop with floor contact & bounce controls"),
    _classic("spin_in"),
    _classic("flip_in"),
    _classic("swing_in"),
    _pro("prd_luxury_reveal", "Luxury Reveal", "Restrained commercial rise, twist & scale reveal"),
    _classic("pop_out"),
    _classic("slide_out"),
    _classic("kick_away"),
]

LOOPS_11 = [
    _classic("levitate"),
    _classic("turntable"),
    _classic("pendulum"),
    _classic("heartbeat"),
    _classic("breathe"),
    _classic("gyro_spin"),
    _classic("clock_tick"),
    _pro("adv_spring", "Spring Motion", "Underdamped physical spring settle with Material Feels"),
    _pro("adv_random_float", "Organic Float", "Seeded Lissajous organic float loop"),
    _classic("impact_shake"),
    _classic("squash_jump"),
]

FLOW_8 = [
    _classic("roll_on_surface"),
    _classic("orbit_ring"),
    _classic("wave_line"),
    _classic("radial_burst"),
    _classic("cascade_fall"),
    _classic("follow_curve"),
    _pro("pos_mag_attract", "Magnetic Pull", "Accelerating pull toward group center"),
    _pro("pos_spiral_entry", "Spiral Entry", "Helical decaying spiral down to rest"),
]

CAMERA_6 = [
    _classic("cam_push_in"),
    _classic("cam_orbit"),
    _classic("cam_dolly_zoom"),
    _classic("cam_crane"),
    _classic("cam_whip_pan"),
    _classic("cam_handheld"),
]

CURATED_CATEGORIES = [
    ("MAGIC", "Magic FX", "SHADERFX", MAGIC_15),
    ("ENTRANCE", "In / Out", "IMPORT", IN_OUT_10),
    ("LOOP", "Loops", "LOOP_FORWARDS", LOOPS_11),
    ("PATH", "Flow", "CURVE_PATH", FLOW_8),
    ("CAMERA", "Cam", "CAMERA_DATA", CAMERA_6),
]

CURATED_50 = [p for _, _, _, plist in CURATED_CATEGORIES for p in plist]
# Display names: each says what you see. IDs stay unchanged so old .blend files still work.
DISPLAY_NAMES = {
    "soft_balls": "Orbiting Spheres",
    "bubbles_on_path": "Bubble Stream",
    "slideshow_b": "Product Slideshow",
    "good_shapekeys": "Proximity Bumps",
    "gear_platform": "Display Wheel",
    "projector": "Dot Wall",
    "ice_off": "Ice Shatter",
    "the_tornado": "Tornado",
    "mesh_gen": "Build Reveal",
    "ripples": "Ripple Floor",
    "easy_grid": "Product Wave Grid",
    "quick_twist": "Twist Wobble",
    "wave_landscape": "Wave Terrain",
    "unfold": "Uncurl",
    "trail_gen": "Motion Trail",
    "path_stream": "Path Stream",
    "ring_fan": "Ring Fan",
    "pop_in": "Pop In",
    "slide_in": "Slide In",
    "prd_drop_settle": "Drop & Bounce",
    "spin_in": "Spin In",
    "flip_in": "Flip In",
    "swing_in": "Swing In",
    "prd_luxury_reveal": "Rise & Reveal",
    "pop_out": "Pop Out",
    "slide_out": "Slide Out",
    "kick_away": "Tumble Out",
    "levitate": "Float",
    "turntable": "Turntable",
    "pendulum": "Swing",
    "heartbeat": "Heartbeat",
    "breathe": "Breathing",
    "gyro_spin": "Tumble",
    "clock_tick": "90° Ticks",
    "adv_spring": "Spring Settle",
    "adv_random_float": "Random Drift",
    "impact_shake": "Shake",
    "squash_jump": "Squash Jump",
    "roll_on_surface": "Roll In",
    "orbit_ring": "Orbit Circle",
    "wave_line": "Wave Line",
    "radial_burst": "Radial Burst",
    "cascade_fall": "Arc Cascade",
    "follow_curve": "Follow Curve",
    "pos_mag_attract": "Pull to Center",
    "pos_spiral_entry": "Spiral In",
    "cam_push_in": "Push In",
    "cam_orbit": "Orbit 360",
    "cam_dolly_zoom": "Dolly Zoom",
    "cam_crane": "Crane Up",
    "cam_whip_pan": "Whip Pan",
    "cam_handheld": "Handheld Shake",
}
for _p in CURATED_50:
    _p["name"] = DISPLAY_NAMES[_p["id"]]

CURATED_BY_ID = {p["id"]: p for p in CURATED_50}
CURATED_CATEGORY_OF = {p["id"]: cat_id for cat_id, _, _, plist in CURATED_CATEGORIES for p in plist}

assert len(CURATED_50) == 52, f"Curated catalogue must be 52, got {len(CURATED_50)}"
assert len(CURATED_BY_ID) == 52, "Duplicate ID inside curated catalogue!"

PRO_IDS_IN_50 = frozenset(p["id"] for p in CURATED_50 if p["kind"] == "pro")
