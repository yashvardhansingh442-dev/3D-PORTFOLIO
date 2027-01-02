"""Pro library filter & custom preset management properties."""

from bpy.props import EnumProperty, StringProperty

PRO_CATEGORY_ITEMS = [
    ("ALL", "All (56)", "All 56 Pro motion behaviours", 0),
    ("POSITION", "A. Position", "Position & translation", 1),
    ("ROTATION", "B. Rotation", "Rotation & orientation", 2),
    ("SCALE", "C. Scale", "Scale & transform", 3),
    ("ADVANCED", "D. Advanced", "Physics, waves, spring & jitter", 4),
    ("PRODUCT", "E. Product", "Commercial product reveals & showcases", 5),
    ("CREATIVE", "F. Creative", "Stagger, offset, sync & technical", 6),
]


class PresetPropertiesMixin:
    pro_category: EnumProperty(
        name="Pro Category",
        items=PRO_CATEGORY_ITEMS,
        default="PRODUCT",
    )
    pro_search: StringProperty(
        name="Search",
        default="",
        description="Filter the 56 Pro motion behaviours by name or keyword",
    )
    preset_name_input: StringProperty(name="Preset Name", default="MySnapPreset")
