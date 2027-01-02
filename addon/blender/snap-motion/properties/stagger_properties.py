"""Multi-object stagger choreography properties (mixin for SnapMotionSettings)."""

from bpy.props import EnumProperty, FloatProperty, IntProperty

STAGGER_MODE_ITEMS = [
    ("FIXED", "Fixed (f)", "Fixed frame delay between objects", 1),
    ("OVERLAP", "Overlap", "Fractional overlap relative to duration", 2),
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


class StaggerPropertiesMixin:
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
    stagger_mode: EnumProperty(name="Mode", items=STAGGER_MODE_ITEMS, default="FIXED")
    stagger_overlap: FloatProperty(name="Overlap", default=0.35, min=0.05, max=1.0, precision=2)
