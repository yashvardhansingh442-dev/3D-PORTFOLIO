"""General animation & workflow properties (mixin for SnapMotionSettings)."""

from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from ..core.animation.live_procedural import schedule_live_update

CATEGORY_ITEMS = [
    ("MAGIC", "Effects", "17 procedural effects & studio setups", "SHADERFX", 0),
    ("PRO56", "Pro (Legacy)", "Legacy category redirect", "ACTION", 7),
    ("ENTRANCE", "In / Out", "7 entrances & 3 exits", "IMPORT", 1),
    ("EXIT", "Out (Legacy)", "Legacy category redirect", "EXPORT", 2),
    ("LOOP", "Loops", "11 continuous loops, spring, float & emphasis", "LOOP_FORWARDS", 3),
    ("PATH", "Paths", "8 rolling, orbit, wave, curve, magnetic & spiral flows", "CURVE_PATH", 4),
    ("EMPHASIS", "Pop (Legacy)", "Legacy category redirect", "SOLO_ON", 5),
    ("CAMERA", "Camera", "6 commercial camera moves", "CAMERA_DATA", 6),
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


class AnimationPropertiesMixin:
    category: EnumProperty(
        name="Category",
        description="Animation preset category",
        items=CATEGORY_ITEMS,
        default="MAGIC",
    )
    duration: IntProperty(
        name="Duration",
        description="Animation length in frames (scaled naturally for loops & camera moves)",
        default=24,
        min=4,
        max=600,
        subtype="TIME",
        update=schedule_live_update,
    )
    intensity: FloatProperty(
        name="Intensity",
        description="Strength of travel distance, overshoot, bounce height, or rotation amount",
        default=1.0,
        min=0.1,
        max=3.0,
        soft_max=2.0,
        precision=2,
        update=schedule_live_update,
    )
    easing: EnumProperty(
        name="Easing",
        description="Motion curve easing style",
        items=EASING_ITEMS,
        default="SMOOTH",
        update=schedule_live_update,
    )
    direction: EnumProperty(
        name="Direction",
        description="Primary travel, flip, or spin direction",
        items=DIRECTION_ITEMS,
        default="RIGHT",
        update=schedule_live_update,
    )
    use_current_frame: BoolProperty(
        name="Start at Playhead",
        description="Start animation at the current playhead frame (otherwise uses scene Start Frame)",
        default=True,
    )
    use_rig: BoolProperty(
        name="Keep Original",
        description="Animate a clean non-destructive Empty wrapper so original transforms stay untouched",
        default=True,
    )
    stack_layer: BoolProperty(
        name="Add on Top",
        description="Layer this animation on top of an existing SnapMotion rig (e.g. Pop In + Levitate)",
        default=False,
    )
    auto_loop: BoolProperty(
        name="Auto-Loop",
        description="Automatically add Cycles modifier to looping presets",
        default=True,
    )
    auto_play: BoolProperty(
        name="Auto-Play",
        description="Jump to start and immediately play viewport preview after one-click generation",
        default=True,
    )
    live_procedural: BoolProperty(
        name="Live Update",
        description="Automatically update the active motion in place as you tweak sliders (procedural workflow)",
        default=True,
    )
