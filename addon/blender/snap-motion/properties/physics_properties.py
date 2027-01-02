"""Physics, wave, bounce & loop properties (mixin for SnapMotionSettings)."""

from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

AXIS_ITEMS = [
    ("Z", "Z Axis", "Primary Z axis", 1),
    ("X", "X Axis", "Primary X axis", 2),
    ("Y", "Y Axis", "Primary Y axis", 3),
]


class PhysicsPropertiesMixin:
    axis: EnumProperty(name="Axis", items=AXIS_ITEMS, default="Z")
    amplitude: FloatProperty(name="Amplitude", description="Travel distance multiplier", default=1.0, min=0.05, max=4.0, precision=2)
    overshoot: FloatProperty(name="Overshoot", description="How far it passes the target before settling", default=0.16, min=0.0, max=0.6, precision=2)
    stiffness: FloatProperty(name="Stiffness", description="Spring speed: higher swings faster", default=16.0, min=2.0, max=60.0, precision=1)
    damping: FloatProperty(name="Damping", description="How quickly swings die out: low is wobbly, 1 is no overshoot", default=0.35, min=0.05, max=6.0, precision=2)
    frequency: FloatProperty(name="Frequency", description="Wave count (rounded to whole numbers when looping)", default=1.5, min=0.25, max=10.0, precision=2)
    phase: FloatProperty(name="Phase", description="Starting point within the wave", default=0.0, min=-6.28, max=6.28, precision=2)
    reverse: BoolProperty(name="Reverse", default=False, description="Play the Pro motion backwards")
    bounce: FloatProperty(
        name="Bounciness",
        default=0.45,
        min=0.05,
        max=0.8,
        precision=2,
        description="Restitution: share of impact speed kept on each rebound",
    )
    bounces: IntProperty(
        name="Bounces",
        default=3,
        min=0,
        max=8,
        description="Rebounds before coming to rest",
    )
    loop: BoolProperty(name="Loop", default=False)
