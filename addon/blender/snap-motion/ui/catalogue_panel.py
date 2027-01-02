"""Catalogue readiness panel (surfaces future Product/Object/Camera/Dynamic entries)."""

import bpy

from ..catalogue import registry


class SNAPMOTION_PT_catalogue(bpy.types.Panel):
    bl_label = "Catalogue"
    bl_idname = "SNAPMOTION_PT_catalogue"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 6
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        # Hide when empty so artists see zero placeholder clutter
        return len(registry.list_all()) > 0

    def draw(self, context):
        layout = self.layout
        for entry in registry.list_all():
            layout.label(text=f"{entry.name} ({entry.category})", icon=entry.icon)


classes = (SNAPMOTION_PT_catalogue,)
