"""Scene-level properties for the SnapMotion clean UI."""

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    StringProperty,
)


CATEGORY_ITEMS = [
    ("MAGIC", "Magic", "One-click procedural FX & viral motion setups", "SHADERFX", 0),
    ("ENTRANCE", "In", "One-click entrance & reveal animations", "IMPORT", 1),
    ("EXIT", "Out", "One-click exit & outro animations", "EXPORT", 2),
    ("LOOP", "Loop", "Seamless continuous product loops", "LOOP_FORWARDS", 3),
    ("PATH", "Flow", "Paths, rolling, waves & radial motion", "CURVE_PATH", 4),
    ("EMPHASIS", "Pop", "Attention hits, jumps & shakes", "SOLO_ON", 5),
    ("CAMERA", "Cam", "One-click commercial camera moves", "CAMERA_DATA", 6),
]

EASING_ITEMS = [
    ("SMOOTH", "Smooth", "Balanced ease in & out Bezier curve"),
    ("EASE_OUT", "Ease Out", "Fast start, soft smooth landing"),
    ("EASE_IN", "Ease In", "Slow buildup, fast finish"),
    ("EXPO_OUT", "Snappy Expo", "Ultra-crisp commercial deceleration"),
    ("BACK_OUT", "Overshoot", "Clean slight overshoot & settle"),
    ("BOUNCE_OUT", "Bounce", "Playful bouncing settle"),
    ("ELASTIC_OUT", "Elastic", "Springy elastic overshoot"),
    ("LINEAR", "Linear", "Constant speed motion"),
]

DIRECTION_ITEMS = [
    ("UP", "Up", "Move upward (+Z)"),
    ("DOWN", "Down", "Move downward (-Z)"),
    ("LEFT", "Left", "Move left (-X)"),
    ("RIGHT", "Right", "Move right (+X)"),
    ("FRONT", "Front", "Move forward (-Y)"),
    ("BACK", "Back", "Move back (+Y)"),
]

STAGGER_ORDER_ITEMS = [
    ("SELECTION", "Selection", "Order objects were selected"),
    ("X_ASC", "Left → Right", "Sort along +X axis"),
    ("X_DESC", "Right → Left", "Sort along -X axis"),
    ("Y_ASC", "Front → Back", "Sort along +Y axis"),
    ("Z_ASC", "Bottom → Top", "Sort along +Z axis"),
    ("Z_DESC", "Top → Bottom", "Sort along -Z axis"),
    ("CURSOR_DIST", "From 3D Cursor", "Nearest to 3D cursor first"),
    ("CENTER_OUT", "Center Out", "Radiate outward from group center"),
    ("RANDOM", "Random", "Deterministic randomized order"),
]


class SnapMotionSettings(bpy.types.PropertyGroup):
    category: EnumProperty(
        name="Category",
        description="Animation preset category",
        items=CATEGORY_ITEMS,
        default="MAGIC",
    )

    # Core one-click feel controls
    duration: IntProperty(
        name="Duration",
        description="Animation length in frames (scaled naturally for loops & camera moves)",
        default=24,
        min=4,
        max=600,
        subtype="TIME",
    )

    intensity: FloatProperty(
        name="Intensity",
        description="Strength of travel distance, overshoot, bounce height, or rotation amount",
        default=1.0,
        min=0.1,
        max=3.0,
        soft_max=2.0,
        precision=2,
    )

    easing: EnumProperty(
        name="Easing",
        description="Motion curve easing style",
        items=EASING_ITEMS,
        default="SMOOTH",
    )

    direction: EnumProperty(
        name="Direction",
        description="Primary travel, flip, or spin direction",
        items=DIRECTION_ITEMS,
        default="RIGHT",
    )

    # Workflow toggles
    use_current_frame: BoolProperty(
        name="At Playhead",
        description="Start animation at the current playhead frame (otherwise uses scene Start Frame)",
        default=True,
    )

    use_rig: BoolProperty(
        name="Safe Rig",
        description="Animate a clean non-destructive Empty wrapper so original transforms stay untouched",
        default=True,
    )

    stack_layer: BoolProperty(
        name="Stack",
        description="Layer this animation on top of an existing SnapMotion rig (e.g. Pop In + Levitate)",
        default=False,
    )

    auto_loop: BoolProperty(
        name="Seamless Loop",
        description="Automatically add Cycles modifier to looping presets",
        default=True,
    )

    auto_play: BoolProperty(
        name="Auto-Play",
        description="Jump to start and immediately play viewport preview after one-click generation",
        default=True,
    )

    # Multi-object stagger choreography
    stagger_frames: IntProperty(
        name="Stagger",
        description="Frame delay between each selected object (0 = all together)",
        default=4,
        min=0,
        max=120,
    )

    stagger_order: EnumProperty(
        name="Order",
        description="Sort order for staggered multi-object animations",
        items=STAGGER_ORDER_ITEMS,
        default="X_ASC",
    )

    random_seed: IntProperty(
        name="Seed",
        description="Seed for random stagger order",
        default=1,
        min=0,
        max=9999,
    )

    # Collapsible clean UI state
    show_timing: BoolProperty(
        name="Timing & Feel",
        default=True,
    )

    show_stagger: BoolProperty(
        name="Stagger",
        default=False,
    )

    last_preset_name: StringProperty(
        name="Last Preset",
        default="",
    )

    last_preset_id: StringProperty(
        name="Last Preset ID",
        default="",
    )


classes = (SnapMotionSettings,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.snap_motion = bpy.props.PointerProperty(type=SnapMotionSettings)


def unregister():
    if hasattr(bpy.types.Scene, "snap_motion"):
        del bpy.types.Scene.snap_motion
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
