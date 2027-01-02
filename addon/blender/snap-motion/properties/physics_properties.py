"""Physics, wave, bounce & loop properties (mixin for SnapMotionSettings)."""

from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from ..core.animation.live_procedural import schedule_live_update

AXIS_ITEMS = [
    ("Z", "Z Axis", "Primary Z axis", 1),
    ("X", "X Axis", "Primary X axis", 2),
    ("Y", "Y Axis", "Primary Y axis", 3),
]


class PhysicsPropertiesMixin:
    axis: EnumProperty(name="Axis", items=AXIS_ITEMS, default="Z", update=schedule_live_update)
    amplitude: FloatProperty(name="Amplitude", description="Travel distance multiplier", default=1.0, min=0.05, max=4.0, precision=2, update=schedule_live_update)
    overshoot: FloatProperty(name="Overshoot", description="How far it passes the target before settling", default=0.16, min=0.0, max=0.6, precision=2, update=schedule_live_update)
    stiffness: FloatProperty(name="Stiffness", description="Spring speed: higher swings faster", default=16.0, min=2.0, max=60.0, precision=1, update=schedule_live_update)
    damping: FloatProperty(name="Damping", description="How quickly swings die out: low is wobbly, 1 is no overshoot", default=0.35, min=0.05, max=6.0, precision=2, update=schedule_live_update)
    frequency: FloatProperty(name="Frequency", description="Wave count (rounded to whole numbers when looping)", default=1.5, min=0.25, max=10.0, precision=2, update=schedule_live_update)
    phase: FloatProperty(name="Phase", description="Starting point within the wave", default=0.0, min=-6.28, max=6.28, precision=2, update=schedule_live_update)
    reverse: BoolProperty(name="Reverse", default=False, description="Play the motion backwards (where supported)", update=schedule_live_update)
    bounce: FloatProperty(
        name="Bounciness",
        default=0.45,
        min=0.05,
        max=0.8,
        precision=2,
        description="Restitution: share of impact speed kept on each rebound",
        update=schedule_live_update,
    )
    bounces: IntProperty(
        name="Bounces",
        default=3,
        min=0,
        max=8,
        description="Rebounds before coming to rest",
        update=schedule_live_update,
    )
    loop: BoolProperty(name="Loop Motion", default=False, description="Repeat the Pro motion seamlessly with Cycles", update=schedule_live_update)
    gravity: FloatProperty(
        name="Gravity (m/s²)",
        description="Gravitational acceleration for ballistic drops, jumps, pendulums & rigid-body tumbles",
        default=9.81,
        min=0.1,
        max=30.0,
        precision=2,
        update=schedule_live_update,
    )
    air_drag: FloatProperty(
        name="Air Drag",
        description="Aerodynamic drag coefficient (Cd) applied during flight & rigid-body motion",
        default=0.15,
        min=0.0,
        max=3.0,
        precision=2,
        update=schedule_live_update,
    )
    friction: FloatProperty(
        name="Friction",
        description="Coulomb surface friction coefficient (mu) on ground contact & tumble bounces",
        default=0.50,
        min=0.0,
        max=1.0,
        precision=2,
        update=schedule_live_update,
    )
    physics_material: EnumProperty(
        name="Material",
        description="SI physical material preset driving density, restitution, friction & drag",
        items=[
            ("SOFT", "Soft (Silicone)", "Silicone elastomer (1150 kg/m³)", 0),
            ("SNAPPY", "Snappy (ABS)", "ABS plastic (1040 kg/m³)", 1),
            ("BOUNCY", "Bouncy (Rubber)", "Vulcanized rubber (1100 kg/m³)", 2),
            ("HEAVY", "Heavy (Iron)", "Cast iron (7200 kg/m³)", 3),
            ("JELLY", "Jelly (Gelatin)", "Gelatin (1250 kg/m³)", 4),
            ("GLASS", "Glass", "Borosilicate glass (2230 kg/m³)", 5),
            ("WOOD", "Wood (Oak)", "Oak wood (750 kg/m³)", 6),
            ("ALUMINUM", "Metal (Al)", "6061 Aluminum (2700 kg/m³)", 7),
        ],
        default="SNAPPY",
        update=schedule_live_update,
    )
