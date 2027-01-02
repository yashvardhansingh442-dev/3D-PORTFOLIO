"""UI state & internal Update-tracking properties."""

from bpy.props import BoolProperty, IntProperty, StringProperty


class ScenePropertiesMixin:
    show_timing: BoolProperty(name="Timing & Feel", default=True)
    show_stagger: BoolProperty(name="Stagger", default=False)
    show_advanced: BoolProperty(name="Advanced Physics", default=False)
    last_preset_name: StringProperty(name="Last Preset", default="")
    last_preset_id: StringProperty(name="Last Preset ID", default="")
    last_start_frame: IntProperty(
        name="Last Start Frame",
        description="Remembers the start frame of the last applied motion so Update preserves timing",
        default=1,
    )
    has_last_start_frame: BoolProperty(
        name="Has Last Start Frame",
        default=False,
    )
