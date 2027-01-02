"""Main SnapMotion sidebar panel: selection status, category nav, preset grid, live FX & Update."""

import bpy

from ..core.geometry_nodes import gn_utils as gu
from ..presets import get_presets_for_category
from ..presets.curated_50 import DISPLAY_NAMES

TABS = (
    (("MAGIC", "Effects", "SHADERFX"), ("ENTRANCE", "In / Out", "IMPORT"), ("LOOP", "Loops", "LOOP_FORWARDS")),
    (("PATH", "Paths", "CURVE_PATH"), ("CAMERA", "Camera", "CAMERA_DATA")),
)

SECTIONS = {
    "MAGIC": (
        ("Around the Object", ("soft_balls", "the_tornado", "bubbles_on_path", "trail_gen", "projector")),
        ("Reshape the Mesh", ("good_shapekeys", "ice_off", "mesh_gen", "unfold", "quick_twist")),
        ("Stage & Showcase", ("gear_platform", "slideshow_b", "easy_grid", "ripples", "wave_landscape", "path_stream", "ring_fan")),
    ),
    "ENTRANCE": (
        ("Enter", ("pop_in", "slide_in", "prd_drop_settle", "spin_in", "flip_in", "swing_in", "prd_luxury_reveal")),
        ("Exit", ("pop_out", "slide_out", "kick_away")),
    ),
}

# Modifier names are internal ("SM_FX_IceOff"); show the button name instead.
FX_LABELS = {k.replace("_", "").lower(): v for k, v in DISPLAY_NAMES.items()}


def _fx_display_label(mod_name):
    raw = mod_name.replace(gu.FX_MOD_PREFIX, "")
    base = raw.split(".", 1)[0]
    return FX_LABELS.get(base.lower(), base)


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
            label = "Select an object to animate"
            icon = "INFO"
        elif count == 1:
            label = f"{selected[0].name}"
            icon = "OBJECT_DATA"
        else:
            label = f"{count} objects selected"
            icon = "OUTLINER_OB_GROUP_INSTANCE"
        status_row.label(text=label, icon=icon)
        status_row.operator("snap_motion.clear_motion", text="", icon="TRASH")

        # ---- Category Tabs ----
        tabs = layout.column(align=True)
        for tab_ids in TABS:
            row = tabs.row(align=True)
            row.scale_y = 1.2
            for cat_id, text, tab_icon in tab_ids:
                row.prop_enum(props, "category", cat_id, text=text, icon=tab_icon)

        # ---- Preset Grid, grouped by what the buttons do ----
        presets = get_presets_for_category(props.category)
        by_id = {p["id"]: p for p in presets if isinstance(p, dict) and "id" in p}
        sections = SECTIONS.get(props.category, ((None, tuple(by_id)),))
        if not by_id:
            layout.label(text="No presets available for this category", icon="INFO")
        else:
            for title, ids in sections:
                valid_items = [by_id[pid] for pid in ids if pid in by_id]
                if not valid_items:
                    continue
                box = layout.box()
                if title:
                    box.label(text=title)
                grid = box.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=True, align=True)
                for p in valid_items:
                    cell = grid.row(align=True)
                    cell.scale_y = 1.4
                    if p.get("kind") == "pro":
                        op = cell.operator("snap_motion.apply_pro_motion", text=p.get("name", p["id"]), icon=p.get("icon", "ACTION"))
                        op.motion_id = p["id"]
                    else:
                        op = cell.operator("snap_motion.apply_preset", text=p.get("name", p["id"]), icon=p.get("icon", "ACTION"))
                        op.preset_id = p["id"]

        # ---- Live Magic FX Sliders (cached lookup avoids full-scene scan per redraw) ----
        active_obj = context.active_object
        fx_targets = []
        if active_obj:
            fx_targets.extend(gu.get_fx_modifier_inputs(active_obj))
            if not fx_targets:
                for rel in gu.find_related_fx_objects_cached(active_obj):
                    fx_targets.extend(gu.get_fx_modifier_inputs(rel))

        if fx_targets:
            fx_box = layout.box()
            fx_box.label(text="Effect Settings", icon="PREFERENCES")
            for mod, items in fx_targets:
                col = fx_box.column(align=True)
                col.label(text=_fx_display_label(mod.name), icon="MODIFIER")
                for sock_name, ident, sock_type, sock_obj in items:
                    if sock_obj is not None:
                        col.prop(sock_obj, "value", text=sock_name)
                    else:
                        col.prop(mod, f'["{ident}"]', text=sock_name)

        # ---- Update last motion (preserves start frame!) ----
        if props.last_preset_id:
            row = layout.row()
            row.scale_y = 1.5
            row.enabled = not props.stack_layer
            label_name = props.last_preset_name or props.last_preset_id
            row.operator("snap_motion.reapply", text=f"Re-apply {label_name}", icon="FILE_REFRESH")


classes = (SNAPMOTION_PT_main,)
