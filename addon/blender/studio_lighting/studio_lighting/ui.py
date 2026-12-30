"""3D Viewport sidebar panels for Smart Studio Lighting."""

import textwrap
from typing import Any

import bpy

from .analysis import format_watts
from .presets import PRESETS, TAG_ROLE
from .rig import (
    _collect_managed_lights,
    _get_preview_collection,
    _has_active_rig,
)

def _draw_wrapped_text(
    layout: Any,
    text: str,
    width: int = 34,
    icon: str = "NONE",
    alert: bool = False,
) -> None:
    """Wrap long helper text cleanly inside Blender's narrow N-panel."""
    lines = textwrap.wrap(text or "", width=width) or [""]
    col = layout.column(align=True)
    col.alert = alert
    for idx, line in enumerate(lines):
        col.label(text=line, icon=icon if idx == 0 else "BLANK1")


class _StudioLightSubPanel:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Studio Light"
    bl_parent_id = "STUDIO_LIGHT_PT_main"


class STUDIO_LIGHT_PT_main(bpy.types.Panel):
    bl_label = "Smart Studio Lighting"
    bl_idname = "STUDIO_LIGHT_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Studio Light"

    def draw(self, context: Any) -> None:
        layout = self.layout
        scene = context.scene
        props = scene.studio_light_props
        has_rig = _has_active_rig(scene, props)

        # Primary One-Click Hero CTA + Quick Remove
        hero = layout.row(align=True)
        hero.scale_y = 1.65
        hero.operator("studio_light.setup", text="One-Click Studio Light", icon="LIGHT_AREA")
        rm = hero.row(align=True)
        rm.enabled = has_rig
        rm.operator("studio_light.remove", text="", icon="TRASH")

        # Featured Showreel Rig (one-click favorite for product animation)
        fav = layout.row(align=True)
        fav.scale_y = 1.25
        op_master = fav.operator(
            "studio_light.apply_look",
            text="Showreel Master",
            icon="FUND",
            depress=(props.active_preset_key == "SHOWREEL_MASTER"),
        )
        op_master.preset_key = "SHOWREEL_MASTER"

        # Compact Quick Actions Strip
        actions = layout.row(align=True)
        actions.scale_y = 1.1
        actions.operator("studio_light.auto_exposure", text="Auto Expose", icon="SEQ_HISTOGRAM")
        actions.operator("studio_light.try_all_looks", text="Compare", icon="RENDER_RESULT")
        actions.operator("studio_light.frame_camera", text="Frame Cam", icon="VIEW_CAMERA")

        layout.separator(factor=0.4)

        # Mood & Live Sliders Card
        mood_box = layout.box()
        mood_col = mood_box.column(align=True)
        mood_col.use_property_split = True
        mood_col.use_property_decorate = False
        mood_col.prop(props, "preset", text="Look")
        mood_box.separator(factor=0.25)
        sliders = mood_box.column(align=True)
        sliders.use_property_split = True
        sliders.use_property_decorate = False
        sliders.prop(props, "intensity_mult", slider=True)
        sliders.prop(props, "warmth", slider=True)
        sliders.prop(props, "contrast", slider=True)
        if has_rig:
            mood_box.prop(props, "keep_light_positions")
        mood_box.prop(props, "per_product_mode")

        # Friendly Scene Sense Readout Card
        sense_box = layout.box()
        hdr = sense_box.row(align=True)
        hdr.label(text="Scene Sense", icon="VIEWZOOM")
        hdr.operator("studio_light.analyze", text="", icon="FILE_REFRESH")

        if props.has_analysis:
            info = sense_box.column(align=True)
            split = info.split(factor=0.28, align=True)
            kcol = split.column(align=True)
            vcol = split.column(align=True)
            kcol.enabled = False
            kcol.label(text="Scale")
            vcol.label(text=props.last_scale_info)
            kcol.label(text="Surface")
            vcol.label(text=props.last_surface_info)
            kcol.label(text="Look")
            vcol.label(text=f"{props.last_preset_label} · {format_watts(props.last_key_watts)}")
            kcol.label(text="HDRI")
            vcol.label(text=props.last_hdri_used)
            if props.last_exposure_info:
                kcol.label(text="Exposure")
                vcol.label(text=props.last_exposure_info)

            if props.last_reason:
                sense_box.separator(factor=0.2)
                why_box = sense_box.row()
                _draw_wrapped_text(why_box, f"Why: {props.last_reason}", width=34, icon="LIGHT")
        else:
            guide = sense_box.column(align=True)
            guide.label(text="Ready to light your scene", icon="SOLO_ON")
            sub = guide.column(align=True)
            sub.enabled = False
            sub.label(text="1. Select your hero object (optional)")
            sub.label(text="2. Click One-Click Studio Light")


class STUDIO_LIGHT_PT_compare(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "Compare Looks"
    bl_idname = "STUDIO_LIGHT_PT_compare"
    bl_options = set()

    @classmethod
    def poll(cls, context: Any) -> bool:
        props = getattr(context.scene, "studio_light_props", None)
        return bool(props and props.has_look_previews)

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="RENDERLAYERS")

    def draw(self, context: Any) -> None:
        layout = self.layout
        props = context.scene.studio_light_props
        pcol = _get_preview_collection()

        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for key, spec in PRESETS.items():
            cell = grid.box()
            cell.alignment = "CENTER"
            if pcol is not None and key in pcol:
                cell.template_icon(icon_value=pcol[key].icon_id, scale=4.2)
            op = cell.operator(
                "studio_light.apply_look",
                text=spec.label,
                depress=(props.active_preset_key == key),
            )
            op.preset_key = key


class STUDIO_LIGHT_PT_lights(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "Rig Lights"
    bl_idname = "STUDIO_LIGHT_PT_lights"
    bl_options = set()

    @classmethod
    def poll(cls, context: Any) -> bool:
        return bool(_collect_managed_lights(context.scene))

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="OUTLINER_OB_LIGHT")

    def draw(self, context: Any) -> None:
        layout = self.layout
        props = context.scene.studio_light_props
        lights = _collect_managed_lights(context.scene)

        if props.solo_light_name:
            bar = layout.row(align=True)
            bar.alert = True
            bar.operator("studio_light.reset_solo", text="Exit Solo Mode", icon="LOOP_BACK")

        col = layout.column(align=True)
        for lobj in sorted(lights, key=lambda o: (str(o.get("sl_product_label", "")), str(o.get(TAG_ROLE, o.name)))):
            role_raw = str(lobj.get(TAG_ROLE, lobj.name)).replace("_", " ").title()
            prod_lbl = str(lobj.get("sl_product_label", "")).strip()
            role = f"{prod_lbl} · {role_raw}" if prod_lbl else role_raw
            is_muted = bool(lobj.hide_render)
            is_solo = (props.solo_light_name == lobj.name)

            card = col.box()
            card_col = card.column(align=True)

            row1 = card_col.row(align=True)
            tog = row1.operator(
                "studio_light.toggle_light",
                text="",
                icon="HIDE_ON" if is_muted else "LIGHT_DATA",
                depress=not is_muted,
            )
            tog.light_name = lobj.name
            sol = row1.operator("studio_light.solo_light", text="S", depress=is_solo)
            sol.light_name = lobj.name
            lbl = row1.row()
            lbl.enabled = not is_muted
            lbl.label(text=role)
            swatch = row1.row(align=True)
            swatch.enabled = not is_muted
            swatch.prop(lobj.data, "color", text="")

            row2 = card_col.row(align=True)
            row2.enabled = not is_muted
            row2.prop(lobj.data, "energy", text="W")
            row2.prop(lobj, "sl_exposure_stops", text="EV", slider=True)

        # Per-product exposure offsets (non-compounding: base * 2^stops)
        layout.separator(factor=0.35)
        prod_box = layout.box()
        hdr = prod_box.row(align=True)
        hdr.label(text="Product Exposure (Stops)", icon="SEQ_HISTOGRAM")
        hdr.operator("studio_light.sync_products", text="", icon="FILE_REFRESH")
        hdr.operator("studio_light.reset_product_stops", text="", icon="LOOP_BACK")

        if len(props.product_items) > 0:
            pcol = prod_box.column(align=True)
            for item in props.product_items:
                pcol.label(text=item.label or item.product_key)
                prow = pcol.row(align=True)
                prow.prop(item, "exposure_stops", text="All", slider=True)
                prow.prop(item, "key_exposure_stops", text="Key", slider=True)
        else:
            hint = prod_box.row()
            hint.enabled = False
            hint.label(text="Select products & click Sync for stop offsets")


class STUDIO_LIGHT_PT_camera(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "Auto Camera"
    bl_idname = "STUDIO_LIGHT_PT_camera"
    bl_options = {"DEFAULT_CLOSED"}

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="CAMERA_DATA")

    def draw(self, context: Any) -> None:
        layout = self.layout
        props = context.scene.studio_light_props
        layout.use_property_decorate = False

        # Segmented angle buttons — instant visual clarity for beginners
        layout.row(align=True).prop(props, "camera_angle", expand=True)

        col = layout.column(align=True)
        col.use_property_split = True
        col.prop(props, "camera_lens_mm", slider=True)
        col.prop(props, "camera_margin", slider=True)

        btn = layout.row(align=True)
        btn.scale_y = 1.2
        btn.operator("studio_light.frame_camera", text="Frame Camera", icon="VIEW_CAMERA")


class STUDIO_LIGHT_PT_world(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "HDRI & Backdrop"
    bl_idname = "STUDIO_LIGHT_PT_world"
    bl_options = {"DEFAULT_CLOSED"}

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="WORLD")

    def draw(self, context: Any) -> None:
        layout = self.layout
        props = context.scene.studio_light_props
        layout.use_property_split = True
        layout.use_property_decorate = False

        col = layout.column(align=True)
        col.prop(props, "hdri_mode", text="Source")
        if props.hdri_mode == "BUILTIN":
            col.prop(props, "builtin_hdri", text="HDRI")
        elif props.hdri_mode == "CUSTOM":
            col.prop(props, "custom_hdri_path", text="File")
        if props.hdri_mode != "NONE":
            col.separator(factor=0.3)
            col.prop(props, "hdri_strength_mult", slider=True, text="Strength")
            col.prop(props, "hdri_rotation", slider=True, text="Rotation")

        layout.separator(factor=0.4)

        # Clean Camera Background card
        bg_box = layout.box()
        bg_box.use_property_split = False
        bg_box.prop(props, "use_camera_bg_override", text="Clean Camera Background")
        if props.use_camera_bg_override and props.hdri_mode != "NONE":
            row = bg_box.row(align=True)
            row.prop(props, "camera_bg_color_manual", text="Custom Color")
            sw = row.row()
            sw.enabled = props.camera_bg_color_manual
            sw.prop(props, "camera_bg_color", text="")

        # Cyclorama card
        cyc_box = layout.box()
        cyc_box.use_property_split = False
        cyc_box.prop(props, "add_backdrop", text="Studio Cyclorama Backdrop")
        if props.add_backdrop:
            row = cyc_box.row(align=True)
            row.prop(props, "backdrop_color_manual", text="Custom Color")
            sw = row.row()
            sw.enabled = props.backdrop_color_manual
            sw.prop(props, "backdrop_color", text="")


class STUDIO_LIGHT_PT_presets(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "Saved Presets"
    bl_idname = "STUDIO_LIGHT_PT_presets"
    bl_options = {"DEFAULT_CLOSED"}

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="PRESET")

    def draw(self, context: Any) -> None:
        layout = self.layout
        props = context.scene.studio_light_props
        layout.use_property_decorate = False

        col = layout.column(align=True)
        row = col.row(align=True)
        row.prop(props, "custom_preset_name", text="")
        row.operator("studio_light.save_preset", text="Save", icon="FILE_TICK")

        col.separator(factor=0.35)
        row = col.row(align=True)
        row.prop(props, "saved_preset_enum", text="")
        row.operator("studio_light.load_preset", text="", icon="IMPORT")
        row.operator("studio_light.delete_preset", text="", icon="TRASH")


class STUDIO_LIGHT_PT_advanced(_StudioLightSubPanel, bpy.types.Panel):
    bl_label = "Settings & Cleanup"
    bl_idname = "STUDIO_LIGHT_PT_advanced"
    bl_options = {"DEFAULT_CLOSED"}

    def draw_header(self, context: Any) -> None:
        self.layout.label(text="", icon="PREFERENCES")

    def draw(self, context: Any) -> None:
        layout = self.layout
        scene = context.scene
        props = scene.studio_light_props
        layout.use_property_split = True
        layout.use_property_decorate = False

        col = layout.column(align=True)
        col.prop(props, "use_selected")
        col.prop(props, "mute_existing_lights")
        col.prop(props, "configure_color_mgmt")
        col.prop(props, "auto_exposure_on_setup")
        if props.auto_exposure_on_setup:
            col.prop(props, "auto_exposure_target", slider=True)

        layout.separator(factor=0.3)
        pcol = layout.column(align=True)
        pcol.prop(props, "preview_resolution")
        pcol.prop(props, "preview_samples")

        layout.separator(factor=0.4)
        util = layout.column(align=True)
        row = util.row(align=True)
        row.operator("studio_light.reaim", text="Re-aim", icon="TRACKER")
        row.operator("studio_light.select_rig", text="Select Rig", icon="RESTRICT_SELECT_OFF")

        rm = util.row(align=True)
        rm.enabled = _has_active_rig(scene, props)
        rm.alert = _has_active_rig(scene, props)
        rm.operator("studio_light.remove", text="Remove All Studio Lights", icon="TRASH")

