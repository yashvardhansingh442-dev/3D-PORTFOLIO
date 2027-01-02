"""Timing & Feel sub-panel (FIX #1: PRO56 exposes Direction & Ease contextually!)."""

import bpy

from ..presets import (
    get_category_controls,
    get_preset,
    get_preset_category,
    get_preset_controls,
    pro_library as pl,
)


def _resolve_timing_controls(props):
    """Return (available_controls, active_controls) accurately for both classic AND Pro presets."""
    if props.category == "PRO56":
        cat_controls = {"duration", "intensity", "direction", "easing"}
        meta = pl.get_motion(props.last_preset_id)
        if meta is not None:
            active = {"duration", "intensity"} | (set(meta["controls"]) & {"direction", "easing"})
            return cat_controls, active
        return cat_controls, cat_controls

    cat_controls = get_category_controls(props.category)
    active_controls = cat_controls
    if props.last_preset_id:
        meta = pl.get_motion(props.last_preset_id)
        if meta is not None:
            active_controls = {"duration", "intensity"} | (set(meta["controls"]) & {"direction", "easing"})
        elif get_preset_category(props.last_preset_id) == props.category:
            active_controls = set(get_preset_controls(props.last_preset_id))
    return cat_controls, active_controls


class SNAPMOTION_PT_timing(bpy.types.Panel):
    bl_label = "Timing"
    bl_idname = "SNAPMOTION_PT_timing"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"
    bl_parent_id = "SNAPMOTION_PT_main"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        props = context.scene.snap_motion
        cat_controls, active_controls = _resolve_timing_controls(props)

        col = layout.column(align=True)
        row = col.row(align=True)
        if "duration" in cat_controls:
            sub = row.row(align=True)
            sub.enabled = "duration" in active_controls
            sub.prop(props, "duration", text="Length")
            if props.last_preset_id and not pl.get_motion(props.last_preset_id):
                if get_preset_category(props.last_preset_id) == props.category:
                    p_meta = get_preset(props.last_preset_id)
                    rec_dur = p_meta.get("default_duration") if p_meta else None
                    if rec_dur is not None and props.duration != rec_dur:
                        chip = sub.operator("snap_motion.set_duration", text=f"{rec_dur}f")
                        chip.frames = rec_dur
        if "intensity" in cat_controls:
            sub = row.row(align=True)
            sub.enabled = "intensity" in active_controls
            sub.prop(props, "intensity", text="Strength", slider=True)

        if "direction" in cat_controls:
            col.separator(factor=0.3)
            sub = col.row(align=True)
            sub.enabled = "direction" in active_controls
            sub.prop(props, "direction", text="Direction")

        if "easing" in cat_controls:
            sub = col.row(align=True)
            sub.enabled = "easing" in active_controls
            sub.prop(props, "easing", text="Easing")

        col.separator(factor=0.35)
        toggles = col.row(align=True)
        toggles.prop(props, "use_current_frame", text="Start at Playhead", toggle=True)
        toggles.prop(props, "auto_play", text="Auto-Play", toggle=True)

        if props.category != "CAMERA":
            toggles2 = col.row(align=True)
            toggles2.prop(props, "use_rig", text="Keep Original", toggle=True)
            toggles2.prop(props, "stack_layer", text="Add on Top", toggle=True)
            if props.category in {"LOOP", "PATH"}:
                toggles2.prop(props, "auto_loop", text="Auto-Loop", toggle=True)


classes = (SNAPMOTION_PT_timing,)
