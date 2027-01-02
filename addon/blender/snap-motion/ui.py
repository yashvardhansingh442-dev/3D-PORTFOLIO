"""Clean, minimal, one-click sidebar UI for SnapMotion."""

import bpy
from .core import gn_utils as gu
from .presets import (
    get_category_controls,
    get_preset,
    get_preset_category,
    get_preset_controls,
    get_presets_for_category,
)


class SNAPMOTION_PT_main(bpy.types.Panel):
    bl_label = "SnapMotion"
    bl_idname = "SNAPMOTION_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SnapMotion"

    def draw_header(self, context):
        self.layout.label(text="", icon="ACTION")

    def draw(self, context):
        layout = self.layout
        props = context.scene.snap_motion
        selected = context.selected_objects
        count = len(selected)

        # ---- Status Bar ----
        status_row = layout.row(align=True)
        if props.category == "CAMERA":
            cam = next((o for o in selected if o.type == "CAMERA"), context.scene.camera)
            label = f"Camera: {cam.name}" if cam else "No active camera"
            icon = "CAMERA_DATA" if cam else "ERROR"
        elif count == 0:
            label = "Select object(s) to animate"
            icon = "INFO"
        elif count == 1:
            label = f"{selected[0].name}"
            icon = "OBJECT_DATA"
        else:
            label = f"{count} objects selected"
            icon = "OUTLINER_OB_GROUP_INSTANCE"
        status_row.label(text=label, icon=icon)
        status_row.operator("snap_motion.clear_motion", text="", icon="TRASH")

        # ---- Category Tabs (Prominent Magic tab + clean 6-tab row) ----
        magic_row = layout.row(align=True)
        magic_row.scale_y = 1.35
        magic_row.prop_enum(props, "category", "MAGIC", text="Magic FX — One-Click Woosh", icon="SHADERFX")

        tab_row = layout.row(align=True)
        tab_row.scale_y = 1.15
        for cat_id, cat_label in (
            ("ENTRANCE", "In"),
            ("EXIT", "Out"),
            ("LOOP", "Loop"),
            ("PATH", "Flow"),
            ("EMPHASIS", "Pop"),
            ("CAMERA", "Cam"),
        ):
            tab_row.prop_enum(props, "category", cat_id, text=cat_label)

        # ---- One-Click Preset Grid (2 columns, crisp tall buttons) ----
        presets = get_presets_for_category(props.category)
        grid_box = layout.box()
        grid = grid_box.grid_flow(
            row_major=True,
            columns=2,
            even_columns=True,
            even_rows=True,
            align=True,
        )
        for p in presets:
            cell = grid.row(align=True)
            cell.scale_y = 1.45
            op = cell.operator(
                "snap_motion.apply_preset",
                text=p["name"],
                icon=p["icon"],
            )
            op.preset_id = p["id"]

        # ---- Live Magic FX Sliders (auto-shown when FX object or its owner is selected!) ----
        active_obj = context.active_object
        fx_targets = []
        if active_obj:
            fx_targets.extend(gu.get_fx_modifier_inputs(active_obj))
            if not fx_targets:
                for rel in gu.find_related_fx_objects(active_obj):
                    fx_targets.extend(gu.get_fx_modifier_inputs(rel))

        if fx_targets:
            fx_box = layout.box()
            fx_box.label(text="Live Controls", icon="PREFERENCES")
            for mod, items in fx_targets:
                col = fx_box.column(align=True)
                col.label(text=mod.name.replace(gu.FX_MOD_PREFIX, ""), icon="MODIFIER")
                for sock_name, ident, sock_type, sock_obj in items:
                    if sock_obj is not None:
                        col.prop(sock_obj, "value", text=sock_name)
                    else:
                        col.prop(mod, f'["{ident}"]', text=sock_name)

        # ---- Collapsible Timing & Feel ----
        layout.separator(factor=0.35)
        timing_box = layout.box()
        hdr = timing_box.row(align=True)
        hdr.prop(
            props,
            "show_timing",
            text="Timing & Feel",
            icon="TRIA_DOWN" if props.show_timing else "TRIA_RIGHT",
            emboss=False,
        )
        if props.show_timing:
            cat_controls = get_category_controls(props.category)
            # If the user just applied a preset in this tab, dim controls it ignores
            active_controls = cat_controls
            if props.last_preset_id and get_preset_category(props.last_preset_id) == props.category:
                active_controls = set(get_preset_controls(props.last_preset_id))

            col = timing_box.column(align=True)
            row = col.row(align=True)
            if "duration" in cat_controls:
                sub = row.row(align=True)
                sub.enabled = "duration" in active_controls
                sub.prop(props, "duration", text="Frames")
                if props.last_preset_id and get_preset_category(props.last_preset_id) == props.category:
                    p_meta = get_preset(props.last_preset_id)
                    rec_dur = p_meta.get("default_duration") if p_meta else None
                    if rec_dur is not None and props.duration != rec_dur:
                        chip = sub.operator("snap_motion.set_duration", text=f"{rec_dur}f")
                        chip.frames = rec_dur
            if "intensity" in cat_controls:
                sub = row.row(align=True)
                sub.enabled = "intensity" in active_controls
                sub.prop(props, "intensity", text="Power", slider=True)

            if "direction" in cat_controls:
                col.separator(factor=0.3)
                sub = col.row(align=True)
                sub.enabled = "direction" in active_controls
                sub.prop(props, "direction", text="Dir")

            if "easing" in cat_controls:
                sub = col.row(align=True)
                sub.enabled = "easing" in active_controls
                sub.prop(props, "easing", text="Ease")

            col.separator(factor=0.35)
            toggles = col.row(align=True)
            toggles.prop(props, "use_current_frame", text="Playhead", toggle=True)
            toggles.prop(props, "auto_play", text="Auto-Play", toggle=True)

            if props.category != "CAMERA":
                toggles2 = col.row(align=True)
                toggles2.prop(props, "use_rig", text="Safe Rig", toggle=True)
                toggles2.prop(props, "stack_layer", text="Stack", toggle=True)
                if props.category in {"LOOP", "PATH"}:
                    toggles2.prop(props, "auto_loop", text="Loop", toggle=True)

        # ---- Collapsible Multi-Object Stagger ----
        if props.category != "CAMERA":
            stag_box = layout.box()
            shdr = stag_box.row(align=True)
            shdr.prop(
                props,
                "show_stagger",
                text="Multi-Object Stagger" + (f" ({props.stagger_frames}f)" if props.stagger_frames > 0 and count > 1 else ""),
                icon="TRIA_DOWN" if props.show_stagger else "TRIA_RIGHT",
                emboss=False,
            )
            if props.show_stagger:
                scol = stag_box.column(align=True)
                scol.prop(props, "stagger_frames", text="Delay (f)")
                scol.prop(props, "stagger_order", text="Order")
                if props.stagger_order == "RANDOM":
                    scol.prop(props, "random_seed", text="Seed")

        # ---- Quick Utility Bar ----
        layout.separator(factor=0.35)
        util_box = layout.box()
        row1 = util_box.row(align=True)
        row1.scale_y = 1.2
        is_playing = context.screen.is_animation_playing if context.screen else False
        row1.operator(
            "snap_motion.play_preview",
            text="Stop" if is_playing else "Play",
            icon="PAUSE" if is_playing else "PLAY",
        )
        row1.operator("snap_motion.reverse_motion", text="Rev", icon="ARROW_LEFTRIGHT")
        row1.operator("snap_motion.toggle_loop", text="Loop", icon="LOOP_FORWARDS")

        row2 = util_box.row(align=True)
        row2.scale_y = 1.1
        fast = row2.operator("snap_motion.retime", text="Fast ×1.4", icon="FF")
        fast.factor = 0.72
        slow = row2.operator("snap_motion.retime", text="Slow ×0.7", icon="REW")
        slow.factor = 1.4
        row2.operator("snap_motion.bake_rigs", text="Bake", icon="KEYFRAME_HLT")


classes = (SNAPMOTION_PT_main,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
