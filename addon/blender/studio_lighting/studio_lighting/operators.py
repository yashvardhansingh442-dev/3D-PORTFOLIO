"""Blender operators for Smart Studio Lighting."""

import logging

logger = logging.getLogger(__name__)

import json
import os
from typing import Any, List, Tuple

import bpy
from bpy.props import BoolProperty, StringProperty

from .analysis import (
    _is_helper_object,
    _store_report,
    adjust_light_for_scene,
    analyze_individual_products,
    analyze_scene,
    build_summary_text,
    format_watts,
)
from .presets import (
    CAMERA_ANGLE_ITEMS,
    PRESETS,
    SUPPORTED_HERO_TYPES,
    TAG_EXPOSURE_STOPS,
    TAG_HELPER,
    TAG_PRE_SOLO_MUTED,
    TAG_PRODUCT_KEY,
    TAG_ROLE,
    _apply_custom_preset_data,
    _capture_current_preset_data,
    deserialize_custom_preset,
    get_custom_preset_dir,
    resolve_unique_preset_path,
    slugify_preset_name,
)
from .rig import (
    _apply_product_exposure_stops,
    _capture_render_state,
    _clear_preview_collection,
    _clear_rig_objects,
    _collect_managed_lights,
    _create_area_light,
    _create_cyclorama,
    _create_or_update_auto_camera,
    _create_target_empty,
    _get_preview_collection,
    _get_or_create_rig_collection,
    _get_rig_backdrop_mat,
    _get_rig_collection,
    _get_rig_target,
    _measure_auto_exposure,
    _mute_existing_lights,
    _restore_muted_lights,
    _restore_original_camera,
    _restore_pre_solo_states,
    _restore_render_state,
    _set_fast_preview_samples,
    stitch_contact_sheet_rgba,
)
from .presets import get_preview_dir
from .world import (
    _build_world_shader,
    _configure_color_management,
    _restore_original_color_mgmt,
    _restore_original_world,
    _save_original_color_mgmt,
    _save_original_world,
)

class STUDIO_LIGHT_OT_setup(bpy.types.Operator):
    """Analyze the scene and build a calibrated studio lighting rig + HDRI in one click"""

    bl_idname = "studio_light.setup"
    bl_label = "One-Click Studio Light"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props

        # Persist live reference to original world & color management once
        _save_original_world(scene, props)
        if props.configure_color_mgmt:
            _save_original_color_mgmt(scene, props)

        per_product = bool(getattr(props, "per_product_mode", False))
        product_entries = []
        if per_product:
            report, product_entries = analyze_individual_products(context, use_selected=props.use_selected)
        else:
            report = analyze_scene(context, use_selected=props.use_selected)
        preset_key = report.recommended_preset if props.preset == "AUTO" else props.preset
        preset = PRESETS.get(preset_key, PRESETS["SOFT_PRODUCT"])

        # Handle existing lights
        if props.mute_existing_lights:
            _mute_existing_lights(scene)
        else:
            _restore_muted_lights(scene)

        # Build / rebuild this scene's rig collection cleanly (keeps user objects & auto camera!)
        col = _get_or_create_rig_collection(scene)
        preserved_transforms = {}
        if bool(getattr(props, "keep_light_positions", False)):
            for lobj in _collect_managed_lights(scene):
                role = str(lobj.get(TAG_ROLE, ""))
                pkey_prev = str(lobj.get(TAG_PRODUCT_KEY, ""))
                if role:
                    preserved_transforms[(pkey_prev, role)] = {
                        "location": tuple(lobj.location),
                        "rotation_mode": str(lobj.rotation_mode),
                        "rotation_euler": tuple(lobj.rotation_euler),
                        "rotation_quaternion": tuple(lobj.rotation_quaternion),
                        "scale": tuple(lobj.scale),
                    }

        _clear_rig_objects(col, scene=scene, keep_camera=True)

        props.last_intensity_applied = float(props.intensity_mult)
        props.last_contrast_applied = float(props.contrast)
        props.last_warmth_applied = float(props.warmth)

        key_power = 0.0
        if per_product and product_entries:
            # Preserve existing per-product stop offsets across rebuilds
            existing_by_obj = {
                item.obj.name: (float(item.exposure_stops), float(item.key_exposure_stops))
                for item in props.product_items
                if item.obj is not None
            }
            existing_by_key = {
                str(item.product_key): (float(item.exposure_stops), float(item.key_exposure_stops))
                for item in props.product_items
            }
            props.product_items.clear()
            seen_keys = set()
            first_target = None

            for prod_obj, prod_report in product_entries:
                pkey = slugify_preset_name(prod_obj.name)
                base_key = pkey
                idx = 2
                while pkey in seen_keys:
                    pkey = f"{base_key}_{idx}"
                    idx += 1
                seen_keys.add(pkey)

                item = props.product_items.add()
                item.obj = prod_obj
                item.product_key = pkey
                item.label = prod_obj.name
                saved = existing_by_obj.get(prod_obj.name) or existing_by_key.get(pkey)
                if saved is not None:
                    item.exposure_stops = saved[0]
                    item.key_exposure_stops = saved[1]

                t_obj = _create_target_empty(
                    col,
                    prod_report.center,
                    prod_report.radius,
                    name=f"SL_{pkey}_Target",
                    product_key=pkey,
                )
                if first_target is None:
                    first_target = t_obj

                for spec in preset.lights:
                    adapted = adjust_light_for_scene(spec, prod_report, props.contrast)
                    lobj, power = _create_area_light(
                        col,
                        t_obj,
                        adapted,
                        prod_report,
                        prod_report.exposure_comp,
                        props,
                        product_key=pkey,
                        name_prefix=f"SL_{pkey}",
                    )
                    lobj["sl_product_label"] = prod_obj.name
                    tr = preserved_transforms.get((pkey, spec.role))
                    if tr is not None:
                        lobj.location = tr["location"]
                        lobj.rotation_mode = tr["rotation_mode"]
                        lobj.rotation_euler = tr["rotation_euler"]
                        lobj.rotation_quaternion = tr["rotation_quaternion"]
                        lobj.scale = tr["scale"]
                    if spec.role == "KEY" and key_power == 0.0:
                        key_power = power

            props.rig_target = first_target
        else:
            target_obj = _create_target_empty(col, report.center, report.radius)
            props.rig_target = target_obj

            for spec in preset.lights:
                adapted = adjust_light_for_scene(spec, report, props.contrast)
                lobj, power = _create_area_light(col, target_obj, adapted, report, report.exposure_comp, props)
                tr = preserved_transforms.get(("", spec.role))
                if tr is not None:
                    lobj.location = tr["location"]
                    lobj.rotation_mode = tr["rotation_mode"]
                    lobj.rotation_euler = tr["rotation_euler"]
                    lobj.rotation_quaternion = tr["rotation_quaternion"]
                    lobj.scale = tr["scale"]
                if spec.role == "KEY":
                    key_power = power

        report.estimated_key_watts = key_power
        report.summary_text = build_summary_text(report, preset.label)

        hdri_used, warning = _build_world_shader(scene, props, preset, report)

        if props.add_backdrop:
            _create_cyclorama(col, report, preset, props)

        if props.configure_color_mgmt:
            _configure_color_management(scene, preset)
        else:
            _restore_original_color_mgmt(scene, props)

        props.solo_light_name = ""
        props.active_preset_key = preset.key

        # Reapply any per-product stop offsets non-compoundingly after rebuilding
        _apply_product_exposure_stops(scene, props)

        if props.auto_exposure_on_setup and getattr(scene, "camera", None) is not None:
            _save_original_color_mgmt(scene, props)
            try:
                delta_ev, measured, p98 = _measure_auto_exposure(scene, target_luma=props.auto_exposure_target)
            except Exception as exc:
                props.last_exposure_info = ""
                note = f"Auto Exposure skipped: {exc}"
                warning = f"{warning}; {note}" if warning else note
            else:
                scene.view_settings.exposure = float(delta_ev)
                props.last_exposure_info = (
                    f"{delta_ev:+.2f} EV (luma {measured:.3f}, p98 {p98:.2f})"
                )

        _store_report(props, report, preset, hdri_used=hdri_used, user_override=(props.preset != "AUTO"))

        msg = f"Studio Light ready: {preset.label} ({props.last_reason}) · Key {format_watts(key_power)} · HDRI {hdri_used}"
        if warning:
            self.report({"WARNING"}, f"{msg} ({warning})")
        else:
            self.report({"INFO"}, msg)
        return {"FINISHED"}


class STUDIO_LIGHT_OT_analyze(bpy.types.Operator):
    """Quickly inspect the scene without modifying lights"""

    bl_idname = "studio_light.analyze"
    bl_label = "Analyze Scene"
    bl_options = {"REGISTER"}

    def execute(self, context: Any) -> set:
        props = context.scene.studio_light_props
        report = analyze_scene(context, use_selected=props.use_selected)
        preset_key = report.recommended_preset if props.preset == "AUTO" else props.preset
        preset = PRESETS.get(preset_key, PRESETS["SOFT_PRODUCT"])
        _store_report(props, report, preset, hdri_used=preset.hdri_file, user_override=(props.preset != "AUTO"))
        self.report({"INFO"}, f"{report.summary_text} ({props.last_reason})")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_reaim(bpy.types.Operator):
    """Re-center the lighting target and per-light aim offsets onto the selected object(s)"""

    bl_idname = "studio_light.reaim"
    bl_label = "Re-aim to Selection"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        target = _get_rig_target(scene)
        if target is None:
            self.report({"WARNING"}, "No Studio Light rig found. Click One-Click Studio Light first.")
            return {"CANCELLED"}
        report = analyze_scene(context, use_selected=True)
        if report.used_fallback or report.subject_count == 0:
            self.report({"WARNING"}, "No mesh object found to aim at.")
            return {"CANCELLED"}

        target.location = report.center
        col = _get_rig_collection(scene)
        if col is not None:
            for obj in col.objects:
                if obj.get(TAG_HELPER, False) and obj.get(TAG_ROLE) == "AIM_OFFSET" and obj.parent == target:
                    z_off = float(obj.get("sl_target_z_offset", 0.0))
                    obj.location = (0.0, 0.0, report.dimensions[2] * z_off)

        view_layer = getattr(context, "view_layer", None)
        if view_layer is not None and hasattr(view_layer, "update"):
            view_layer.update()

        self.report({"INFO"}, f"Aimed Studio Light rig at {report.subject_count} object(s).")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_select_rig(bpy.types.Operator):
    """Select all helper objects inside this scene's Studio Light rig collection"""

    bl_idname = "studio_light.select_rig"
    bl_label = "Select Rig"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        col = _get_rig_collection(context.scene)
        rig_objs = [o for o in col.objects if o.get(TAG_HELPER, False)] if col is not None else []
        if not rig_objs:
            self.report({"WARNING"}, "No Studio Light rig found.")
            return {"CANCELLED"}
        bpy.ops.object.select_all(action="DESELECT")
        for obj in rig_objs:
            obj.select_set(True)
        context.view_layer.objects.active = rig_objs[0]
        return {"FINISHED"}


class STUDIO_LIGHT_OT_remove(bpy.types.Operator):
    """Remove this scene's Studio Light rig and restore its previous world, camera, and lights"""

    bl_idname = "studio_light.remove"
    bl_label = "Remove Rig"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props

        col = _get_rig_collection(scene)
        if col is not None:
            _clear_rig_objects(col, scene=scene)
            if len(col.objects) == 0:
                bpy.data.collections.remove(col)
        props.rig_collection = None
        props.rig_target = None

        _restore_muted_lights(scene)

        _restore_original_world(scene, props)
        _restore_original_color_mgmt(scene, props)
        _restore_original_camera(scene, props)

        # Clean up this scene's managed backdrop material if unused
        backdrop_mat = _get_rig_backdrop_mat(scene)
        props.rig_backdrop_mat = None
        if backdrop_mat is not None and backdrop_mat.users == 0:
            bpy.data.materials.remove(backdrop_mat)

        props.active_preset_key = ""
        props.solo_light_name = ""
        props.last_exposure_info = ""
        props.last_reason = ""
        props.has_analysis = False
        props.last_summary = ""
        props.has_look_previews = False
        props.last_contact_sheet_path = ""
        _clear_preview_collection()
        self.report({"INFO"}, "Studio Light rig removed and scene restored.")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_toggle_light(bpy.types.Operator):
    """Toggle a single studio rig light on or off"""

    bl_idname = "studio_light.toggle_light"
    bl_label = "Toggle Light"
    bl_options = {"REGISTER", "UNDO"}

    light_name: StringProperty(default="")

    def execute(self, context: Any) -> set:
        lights = {o.name: o for o in _collect_managed_lights(context.scene)}
        lobj = lights.get(self.light_name)
        if lobj is None:
            return {"CANCELLED"}
        props = context.scene.studio_light_props
        new_muted = not bool(lobj.hide_render)
        lobj.hide_viewport = new_muted
        lobj.hide_render = new_muted
        if props.solo_light_name == lobj.name and new_muted:
            props.solo_light_name = ""
        return {"FINISHED"}


class STUDIO_LIGHT_OT_solo_light(bpy.types.Operator):
    """Solo one studio rig light (click again to restore previous on/off states)"""

    bl_idname = "studio_light.solo_light"
    bl_label = "Solo Light"
    bl_options = {"REGISTER", "UNDO"}

    light_name: StringProperty(default="")

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        lights = _collect_managed_lights(scene)
        target = next((o for o in lights if o.name == self.light_name), None)
        if target is None or not lights:
            return {"CANCELLED"}

        # Clicking Solo on the already-soloed light restores everyone cleanly
        if props.solo_light_name == target.name:
            _restore_pre_solo_states(props, scene)
            return {"FINISHED"}

        # Save original mute states only when entering Solo from non-solo
        if not props.solo_light_name:
            for lobj in lights:
                lobj[TAG_PRE_SOLO_MUTED] = bool(lobj.hide_render)

        for lobj in lights:
            muted = lobj.name != target.name
            lobj.hide_viewport = muted
            lobj.hide_render = muted
        props.solo_light_name = target.name
        return {"FINISHED"}


class STUDIO_LIGHT_OT_reset_solo(bpy.types.Operator):
    """Exit solo mode and restore every light's previous on/off state"""

    bl_idname = "studio_light.reset_solo"
    bl_label = "Exit Solo"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        _restore_pre_solo_states(context.scene.studio_light_props, context.scene)
        return {"FINISHED"}


class STUDIO_LIGHT_OT_sync_products(bpy.types.Operator):
    """Sync the per-product exposure list from selected hero objects (preserves existing stops)"""

    bl_idname = "studio_light.sync_products"
    bl_label = "Sync Products"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        candidates = [
            o for o in getattr(context, "selected_objects", [])
            if not _is_helper_object(o) and o.type in SUPPORTED_HERO_TYPES
        ]
        if not candidates:
            candidates = [
                o for o in scene.objects
                if not _is_helper_object(o) and o.type in SUPPORTED_HERO_TYPES and not o.hide_render
            ]
        if not candidates:
            self.report({"WARNING"}, "No product objects found to sync.")
            return {"CANCELLED"}

        existing_by_key = {
            str(item.product_key): (float(item.exposure_stops), float(item.key_exposure_stops))
            for item in props.product_items
        }
        existing_by_obj = {
            item.obj.name: (float(item.exposure_stops), float(item.key_exposure_stops))
            for item in props.product_items
            if item.obj is not None
        }

        props.product_items.clear()
        seen_keys = set()
        for obj in candidates:
            pkey = slugify_preset_name(obj.name)
            base_key = pkey
            idx = 2
            while pkey in seen_keys:
                pkey = f"{base_key}_{idx}"
                idx += 1
            seen_keys.add(pkey)

            item = props.product_items.add()
            item.obj = obj
            item.product_key = pkey
            item.label = obj.name
            saved = existing_by_obj.get(obj.name) or existing_by_key.get(pkey)
            if saved is not None:
                item.exposure_stops = saved[0]
                item.key_exposure_stops = saved[1]

        self.report({"INFO"}, f"Synced {len(props.product_items)} product(s) for exposure offsets.")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_reset_product_stops(bpy.types.Operator):
    """Reset all per-product and per-light exposure offsets back to 0.0 stops"""

    bl_idname = "studio_light.reset_product_stops"
    bl_label = "Reset Stops"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        for item in props.product_items:
            item.exposure_stops = 0.0
            item.key_exposure_stops = 0.0
        for lobj in _collect_managed_lights(scene):
            if hasattr(lobj, "sl_exposure_stops"):
                lobj.sl_exposure_stops = 0.0
            lobj[TAG_EXPOSURE_STOPS] = 0.0
        _apply_product_exposure_stops(scene, props)
        self.report({"INFO"}, "Reset all exposure offsets to 0.00 stops.")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_save_preset(bpy.types.Operator):
    """Save the current studio lighting rig and tweaks as a custom JSON preset"""

    bl_idname = "studio_light.save_preset"
    bl_label = "Save Preset"
    bl_options = {"REGISTER"}

    preset_name: StringProperty(default="")
    filepath: StringProperty(default="")
    overwrite: BoolProperty(default=False)

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        name = (self.preset_name or props.custom_preset_name or "My Studio Look").strip()
        data = _capture_current_preset_data(scene, props, name)

        if self.filepath:
            out_path = self.filepath
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        else:
            pdir = get_custom_preset_dir(create=True)
            _, out_path = resolve_unique_preset_path(pdir, name, overwrite=bool(self.overwrite))

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        self.report({"INFO"}, f"Saved custom preset '{name}' → {os.path.basename(out_path)}")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_load_preset(bpy.types.Operator):
    """Load a saved custom studio lighting preset from JSON"""

    bl_idname = "studio_light.load_preset"
    bl_label = "Load Preset"
    bl_options = {"REGISTER", "UNDO"}

    preset_id: StringProperty(default="")
    filepath: StringProperty(default="")

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props

        target_path = self.filepath
        if not target_path:
            slug = self.preset_id or props.saved_preset_enum
            if not slug or slug == "__NONE__":
                self.report({"WARNING"}, "No saved custom preset selected.")
                return {"CANCELLED"}
            target_path = os.path.join(get_custom_preset_dir(create=False), f"{slug}.json")

        if not os.path.isfile(target_path):
            self.report({"WARNING"}, f"Preset file not found: {target_path}")
            return {"CANCELLED"}

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = deserialize_custom_preset(f.read())
        except Exception as exc:
            self.report({"ERROR"}, f"Invalid custom preset: {exc}")
            return {"CANCELLED"}

        _apply_custom_preset_data(scene, props, data)
        props.custom_preset_name = data["name"]
        self.report({"INFO"}, f"Loaded custom preset '{data['name']}'.")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_delete_preset(bpy.types.Operator):
    """Delete the selected saved custom preset"""

    bl_idname = "studio_light.delete_preset"
    bl_label = "Delete Preset"
    bl_options = {"REGISTER"}

    preset_id: StringProperty(default="")

    def execute(self, context: Any) -> set:
        props = context.scene.studio_light_props
        slug = self.preset_id or props.saved_preset_enum
        if not slug or slug == "__NONE__":
            return {"CANCELLED"}
        target_path = os.path.join(get_custom_preset_dir(create=False), f"{slug}.json")
        if os.path.isfile(target_path):
            os.remove(target_path)
            self.report({"INFO"}, f"Deleted custom preset '{slug}'.")
            return {"FINISHED"}
        return {"CANCELLED"}


class STUDIO_LIGHT_OT_auto_exposure(bpy.types.Operator):
    """Render a tiny linear test frame and set optimal studio exposure automatically"""

    bl_idname = "studio_light.auto_exposure"
    bl_label = "Auto Exposure"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        if getattr(scene, "camera", None) is None:
            self.report({"WARNING"}, "Add a camera to run Auto Exposure.")
            return {"CANCELLED"}

        _save_original_color_mgmt(scene, props)
        delta_ev, measured, p98 = _measure_auto_exposure(scene, target_luma=props.auto_exposure_target)
        scene.view_settings.exposure = float(delta_ev)
        props.last_exposure_info = f"{delta_ev:+.2f} EV (luma {measured:.3f}, p98 {p98:.2f})"
        self.report({"INFO"}, f"Auto Exposure: {props.last_exposure_info}")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_frame_camera(bpy.types.Operator):
    """Create and frame a new studio camera to fit the subject (non-destructive)"""

    bl_idname = "studio_light.frame_camera"
    bl_label = "Frame Camera"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        report = analyze_scene(context, use_selected=props.use_selected)
        cam_obj = _create_or_update_auto_camera(context, scene, props, report)
        label = dict((k, v) for k, v, _ in CAMERA_ANGLE_ITEMS).get(props.camera_angle, props.camera_angle)
        self.report({"INFO"}, f"Framed {cam_obj.name}: {label} · {props.camera_lens_mm:.0f} mm")
        return {"FINISHED"}


class STUDIO_LIGHT_OT_apply_look(bpy.types.Operator):
    """Apply a specific curated preset immediately"""

    bl_idname = "studio_light.apply_look"
    bl_label = "Apply Look"
    bl_options = {"REGISTER", "UNDO"}

    preset_key: StringProperty(default="SOFT_PRODUCT")

    def execute(self, context: Any) -> set:
        if self.preset_key not in PRESETS:
            return {"CANCELLED"}
        context.scene.studio_light_props.preset = self.preset_key
        return bpy.ops.studio_light.setup()


class STUDIO_LIGHT_OT_try_all_looks(bpy.types.Operator):
    """Render small thumbnail previews of all studio looks plus a labeled contact sheet"""

    bl_idname = "studio_light.try_all_looks"
    bl_label = "Try All Looks"
    bl_options = {"REGISTER"}

    def execute(self, context: Any) -> set:
        scene = context.scene
        props = scene.studio_light_props
        if getattr(scene, "camera", None) is None:
            self.report({"WARNING"}, "Add a camera to render look previews.")
            return {"CANCELLED"}

        out_dir = get_preview_dir(create=True)
        orig_preset = props.preset
        orig_active_key = props.active_preset_key
        orig_auto_exp = props.auto_exposure_on_setup
        orig_exposure_info = props.last_exposure_info
        orig_warmth_applied = float(props.last_warmth_applied)
        orig_snapshot = {
            k: getattr(props, k)
            for k in (
                "has_analysis",
                "last_preset_key",
                "last_preset_label",
                "last_hdri_used",
                "last_summary",
                "last_scale_info",
                "last_surface_info",
                "last_reason",
                "last_camera_info",
                "last_key_watts",
            )
        }
        orig_view_settings = (
            str(scene.view_settings.view_transform),
            str(scene.view_settings.look),
            float(scene.view_settings.exposure),
        )
        orig_world = scene.world
        orig_world_fake = bool(getattr(orig_world, "use_fake_user", False)) if orig_world is not None else False
        orig_user_lights = {
            o.name: (bool(o.hide_render), bool(o.hide_viewport))
            for o in scene.objects
            if o.type == "LIGHT" and not _is_helper_object(o)
        }
        had_rig = _get_rig_collection(scene) is not None
        rig_col = _get_rig_collection(scene)
        had_lights_before = bool(_collect_managed_lights(scene))
        saved_rig = (
            _capture_current_preset_data(scene, props, "_sl_try_all_looks_restore")
            if had_rig
            else None
        )
        # Snapshot every existing rig object's transform, visibility, and light settings
        saved_rig_objects: List[Tuple[str, Any, dict]] = []
        if rig_col is not None:
            for obj in rig_col.objects:
                if not obj.get(TAG_HELPER, False):
                    continue
                snap = {
                    "role": str(obj.get(TAG_ROLE, "")),
                    "location": tuple(obj.location),
                    "rotation_mode": str(obj.rotation_mode),
                    "rotation_euler": tuple(obj.rotation_euler),
                    "rotation_quaternion": tuple(obj.rotation_quaternion),
                    "scale": tuple(obj.scale),
                    "hide_viewport": bool(obj.hide_viewport),
                    "hide_render": bool(obj.hide_render),
                }
                if obj.type == "LIGHT" and obj.data is not None:
                    ldata = obj.data
                    l_snap = {
                        "energy": float(ldata.energy),
                        "color": tuple(ldata.color),
                        "shape": str(getattr(ldata, "shape", "RECTANGLE")),
                        "size": float(getattr(ldata, "size", 1.0)),
                    }
                    if hasattr(ldata, "size_y"):
                        l_snap["size_y"] = float(ldata.size_y)
                    if hasattr(ldata, "spread"):
                        l_snap["spread"] = float(ldata.spread)
                    snap["light"] = l_snap
                saved_rig_objects.append((obj.name, snap["role"], snap))
        saved_solo = props.solo_light_name
        saved_pre_solo = {
            o.name: bool(o[TAG_PRE_SOLO_MUTED])
            for o in _collect_managed_lights(scene)
            if TAG_PRE_SOLO_MUTED in o
        }
        render_state = _capture_render_state(scene)
        pcol = _get_preview_collection()

        tiles: List[Tuple[str, int, int, List[float]]] = []
        created_sheet = ""
        res = int(props.preview_resolution)
        samples = int(props.preview_samples)

        try:
            props.auto_exposure_on_setup = False
            scene.render.resolution_x = res
            scene.render.resolution_y = res
            scene.render.resolution_percentage = 100
            ims = scene.render.image_settings
            if hasattr(ims, "media_type"):
                ims.media_type = "IMAGE"
            ims.file_format = "PNG"
            ims.color_mode = "RGBA"
            ims.color_depth = "8"
            _set_fast_preview_samples(scene, samples)

            import array
            for key, spec in PRESETS.items():
                props.preset = key
                bpy.ops.studio_light.setup()
                tile_path = os.path.join(out_dir, f"preview_{key.lower()}.png")
                scene.render.filepath = tile_path
                bpy.ops.render.render(write_still=True)

                img = bpy.data.images.load(tile_path, check_existing=False)
                try:
                    w, h = int(img.size[0]), int(img.size[1])
                    buf = array.array("f", [0.0]) * (w * h * 4)
                    img.pixels.foreach_get(buf)
                    tiles.append((spec.label, w, h, list(buf)))
                finally:
                    bpy.data.images.remove(img)

                if pcol is not None:
                    if key in pcol:
                        pcol[key].reload()
                    else:
                        pcol.load(key, tile_path, "IMAGE")

            # Build and save labeled contact sheet
            if tiles:
                sw, sh, sheet_px = stitch_contact_sheet_rgba(tiles, cols=3)
                sheet_path = os.path.join(out_dir, "all_looks_contact_sheet.png")
                sheet_img = bpy.data.images.new("_SL_ContactSheet_Tmp", width=sw, height=sh, alpha=True)
                try:
                    sheet_img.pixels.foreach_set(sheet_px)
                    sheet_img.filepath_raw = sheet_path
                    sheet_img.file_format = "PNG"
                    sheet_img.save()
                finally:
                    bpy.data.images.remove(sheet_img)
                created_sheet = sheet_path
        finally:
            if saved_rig is not None and had_lights_before:
                _apply_custom_preset_data(scene, props, saved_rig)
                # Reapply exact per-object transforms, visibility, and light settings
                restored_col = _get_rig_collection(scene)
                if restored_col is not None and saved_rig_objects:
                    by_name = {o.name: o for o in restored_col.objects if o.get(TAG_HELPER, False)}
                    by_role = {
                        str(o.get(TAG_ROLE, "")): o
                        for o in restored_col.objects
                        if o.get(TAG_HELPER, False) and o.get(TAG_ROLE, "") != "AIM_OFFSET"
                    }
                    for orig_name, role, snap in saved_rig_objects:
                        obj = by_name.get(orig_name) or (by_role.get(role) if role and role != "AIM_OFFSET" else None)
                        if obj is None:
                            continue
                        obj.location = snap["location"]
                        obj.rotation_mode = snap["rotation_mode"]
                        obj.rotation_euler = snap["rotation_euler"]
                        obj.rotation_quaternion = snap["rotation_quaternion"]
                        obj.scale = snap["scale"]
                        obj.hide_viewport = snap["hide_viewport"]
                        obj.hide_render = snap["hide_render"]
                        if "light" in snap and obj.type == "LIGHT" and obj.data is not None:
                            ls = snap["light"]
                            obj.data.energy = ls["energy"]
                            obj.data.color = ls["color"]
                            if hasattr(obj.data, "shape"):
                                obj.data.shape = ls["shape"]
                            if hasattr(obj.data, "size"):
                                obj.data.size = ls["size"]
                            if "size_y" in ls and hasattr(obj.data, "size_y"):
                                obj.data.size_y = ls["size_y"]
                            if "spread" in ls and hasattr(obj.data, "spread"):
                                obj.data.spread = ls["spread"]
                if saved_solo:
                    for lobj in _collect_managed_lights(scene):
                        if lobj.name in saved_pre_solo:
                            lobj[TAG_PRE_SOLO_MUTED] = saved_pre_solo[lobj.name]
                    props.solo_light_name = saved_solo
            elif had_rig and not had_lights_before:
                # Rig collection existed (e.g. Frame Camera only) with NO lights beforehand:
                # remove all lights/helpers created by Try All Looks, keeping the camera intact!
                cur_col = _get_rig_collection(scene)
                if cur_col is not None:
                    _clear_rig_objects(cur_col, scene=scene, keep_camera=True)
                _restore_muted_lights(scene)
                _restore_original_world(scene, props)
                _restore_original_color_mgmt(scene, props)
                scene.world = orig_world
                if orig_world is not None and hasattr(orig_world, "use_fake_user"):
                    orig_world.use_fake_user = orig_world_fake
                for lname, (hr, hv) in orig_user_lights.items():
                    lo = bpy.data.objects.get(lname)
                    if lo is not None:
                        lo.hide_render = hr
                        lo.hide_viewport = hv
            elif had_rig:
                bpy.ops.studio_light.setup()
            else:
                bpy.ops.studio_light.remove()
                # Ensure exact pre-preview world, fake_user, view settings, and user lights
                scene.world = orig_world
                if orig_world is not None and hasattr(orig_world, "use_fake_user"):
                    orig_world.use_fake_user = orig_world_fake
                for lname, (hr, hv) in orig_user_lights.items():
                    lo = bpy.data.objects.get(lname)
                    if lo is not None:
                        lo.hide_render = hr
                        lo.hide_viewport = hv

            # Restore exact pre-preview view settings and UI snapshot
            try:
                scene.view_settings.view_transform = orig_view_settings[0]
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
            try:
                scene.view_settings.look = orig_view_settings[1]
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
            scene.view_settings.exposure = orig_view_settings[2]

            props.preset = orig_preset
            props.active_preset_key = orig_active_key
            props.auto_exposure_on_setup = orig_auto_exp
            props.last_exposure_info = orig_exposure_info
            props.last_warmth_applied = orig_warmth_applied
            for k, v in orig_snapshot.items():
                setattr(props, k, v)
            if created_sheet:
                props.last_contact_sheet_path = created_sheet
                props.has_look_previews = True
            _restore_render_state(scene, render_state)

        self.report({"INFO"}, f"Rendered {len(tiles)} look previews → {props.last_contact_sheet_path}")
        return {"FINISHED"}

