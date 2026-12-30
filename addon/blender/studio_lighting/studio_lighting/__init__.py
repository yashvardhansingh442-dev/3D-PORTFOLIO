"""Smart Studio Lighting — One-click scene-aware studio lighting add-on for Blender.

Analyzes scene geometry scale, subject proportions, camera framing, and material
properties (metallic, glass/transmissive, roughness, albedo luminance) to place
physically calibrated studio lights, balanced HDRI / procedural world lighting,
optional cyclorama backdrop, and color management in a single click.
"""

bl_info = {
    "name": "Smart Studio Lighting",
    "author": "AVU",
    "version": (1, 0, 1),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar (N) > Studio Light",
    "description": "One-click scene-aware studio lighting setup with smart HDRI and automatic exposure",
    "category": "Lighting",
}


import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)

from . import analysis, operators, presets, rig, ui, world

# Re-export public symbols so tests & scripts can use `import studio_lighting as sl`
from .analysis import (
    _eval_math_op,
    _eval_mix_color,
    _sample_image_rgba,
    _store_report,
    adjust_light_for_scene,
    aggregate_weighted_materials,
    analyze_individual_products,
    analyze_scene,
    apply_warmth_and_tint,
    build_summary_text,
    classify_scale,
    classify_shape,
    classify_surface,
    compute_exposure_stops,
    compute_light_position,
    compute_light_power,
    compute_stop_scaled_power,
    detect_floor_indices,
    explain_preset_choice,
    format_size,
    format_watts,
    is_srgb_colorspace_name,
    is_supported_hero_object,
    kelvin_to_linear_rgb,
    linear_rgb_luminance,
    normalize_xy,
    recommend_preset_and_exposure,
    srgb_to_linear_channel,
)
from .operators import (
    STUDIO_LIGHT_OT_analyze,
    STUDIO_LIGHT_OT_apply_look,
    STUDIO_LIGHT_OT_auto_exposure,
    STUDIO_LIGHT_OT_delete_preset,
    STUDIO_LIGHT_OT_frame_camera,
    STUDIO_LIGHT_OT_load_preset,
    STUDIO_LIGHT_OT_reaim,
    STUDIO_LIGHT_OT_remove,
    STUDIO_LIGHT_OT_reset_product_stops,
    STUDIO_LIGHT_OT_reset_solo,
    STUDIO_LIGHT_OT_save_preset,
    STUDIO_LIGHT_OT_select_rig,
    STUDIO_LIGHT_OT_setup,
    STUDIO_LIGHT_OT_solo_light,
    STUDIO_LIGHT_OT_sync_products,
    STUDIO_LIGHT_OT_toggle_light,
    STUDIO_LIGHT_OT_try_all_looks,
)
from .presets import (
    BACKDROP_MAT_NAME,
    BACKDROP_NAME,
    BUILTIN_HDRI_ENUM_ITEMS,
    BUILTIN_HDRI_FILES,
    CAMERA_ANGLE_ITEMS,
    CAMERA_ANGLE_SPECS,
    CAMERA_NAME,
    CUSTOM_PRESET_DIR_NAME,
    CUSTOM_PRESET_SCHEMA,
    HDRI_MODE_ITEMS,
    PRESET_ENUM_ITEMS,
    PRESETS,
    PREVIEW_DIR_NAME,
    RIG_COLLECTION_NAME,
    SUPPORTED_HERO_TYPES,
    TAG_BASE_COLOR,
    TAG_BASE_SIZE_X,
    TAG_BASE_SIZE_Y,
    TAG_EXPOSURE_STOPS,
    TAG_HELPER,
    TAG_KEY_RATIO,
    TAG_MANAGED_LIGHT,
    TAG_ORIGINAL_HIDE_RN,
    TAG_ORIGINAL_HIDE_VP,
    TAG_PRE_SOLO_MUTED,
    TAG_PRODUCT_KEY,
    TAG_RIG,
    TAG_ROLE,
    TARGET_NAME,
    WORLD_NAME,
    LightSpec,
    MaterialStats,
    PresetSpec,
    SceneReport,
    _apply_custom_preset_data,
    _capture_current_preset_data,
    _custom_preset_enum_items,
    deserialize_custom_preset,
    get_custom_preset_dir,
    get_preview_dir,
    list_custom_presets,
    resolve_unique_preset_path,
    serialize_custom_preset,
    slugify_preset_name,
)
from .rig import (
    _apply_product_exposure_stops,
    _clear_preview_collection,
    _collect_managed_lights,
    _update_light_exposure_stops,
    _update_product_exposure_stops,
    _update_rig_live,
    compute_auto_camera_pose,
    stitch_contact_sheet_rgba,
)
from .ui import (
    STUDIO_LIGHT_PT_advanced,
    STUDIO_LIGHT_PT_camera,
    STUDIO_LIGHT_PT_compare,
    STUDIO_LIGHT_PT_lights,
    STUDIO_LIGHT_PT_main,
    STUDIO_LIGHT_PT_presets,
    STUDIO_LIGHT_PT_world,
)
from .world import (
    _configure_color_management,
    _restore_original_color_mgmt,
    _restore_original_world,
    _save_original_color_mgmt,
    _save_original_world,
)

class StudioLightProductItem(bpy.types.PropertyGroup):
    """Per-product exposure offset settings (non-compounding stops from base energy)."""

    obj: PointerProperty(
        name="Product",
        description="Hero product object this exposure offset belongs to",
        type=bpy.types.Object,
    )
    product_key: StringProperty(
        name="Product Key",
        description="Stable key matching managed lights tagged with sl_product_key",
        default="",
    )
    label: StringProperty(
        name="Label",
        description="Display label for this product",
        default="",
    )
    exposure_stops: FloatProperty(
        name="Stops",
        description="Exposure offset in stops (energy = base * 2^stops, never compounds)",
        default=0.0,
        min=-4.0,
        max=4.0,
        soft_min=-2.0,
        soft_max=2.0,
        step=10,
        precision=2,
        update=_update_product_exposure_stops,
    )
    key_exposure_stops: FloatProperty(
        name="Key Stops",
        description="Extra exposure offset in stops applied only to this product's KEY light",
        default=0.0,
        min=-4.0,
        max=4.0,
        soft_min=-2.0,
        soft_max=2.0,
        step=10,
        precision=2,
        update=_update_product_exposure_stops,
    )


class StudioLightProperties(bpy.types.PropertyGroup):
    preset: EnumProperty(
        name="Preset",
        description="Studio lighting mood preset",
        items=PRESET_ENUM_ITEMS,
        default="AUTO",
    )
    use_selected: BoolProperty(
        name="Selected Objects Only",
        description="Analyze and frame selected mesh objects (falls back to all visible meshes)",
        default=True,
    )
    per_product_mode: BoolProperty(
        name="Per-Product Rigs",
        description="Build the same key/rim rig around each selected product from its own bounding box with a shared key side",
        default=False,
    )
    intensity_mult: FloatProperty(
        name="Intensity",
        description="Overall multiplier for studio rig lights",
        default=1.0,
        min=0.05,
        max=5.0,
        soft_max=3.0,
        update=_update_rig_live,
    )
    contrast: FloatProperty(
        name="Contrast",
        description="Balance between fill light and key/rim sculpting (-1 soft, +1 dramatic)",
        default=0.0,
        min=-1.0,
        max=1.0,
        update=_update_rig_live,
    )
    warmth: FloatProperty(
        name="Warmth",
        description="Shift color temperature cooler (-1) or warmer (+1)",
        default=0.0,
        min=-1.0,
        max=1.0,
        update=_update_rig_live,
    )
    hdri_mode: EnumProperty(
        name="HDRI Mode",
        description="Environment lighting source",
        items=HDRI_MODE_ITEMS,
        default="AUTO",
    )
    builtin_hdri: EnumProperty(
        name="Built-in HDRI",
        description="Choose one of Blender's bundled studio/world HDRIs",
        items=BUILTIN_HDRI_ENUM_ITEMS,
        default="studio.exr",
    )
    custom_hdri_path: StringProperty(
        name="Custom HDRI",
        description="Path to an .hdr, .exr, or equirectangular image file",
        default="",
        subtype="FILE_PATH",
    )
    hdri_strength_mult: FloatProperty(
        name="HDRI Strength",
        description="Multiplier for the HDRI environment strength",
        default=1.0,
        min=0.0,
        max=4.0,
        update=_update_rig_live,
    )
    hdri_rotation: FloatProperty(
        name="HDRI Rotation",
        description="Additional horizontal rotation of the HDRI in degrees",
        default=0.0,
        min=-180.0,
        max=180.0,
        subtype="NONE",
        update=_update_rig_live,
    )
    use_camera_bg_override: BoolProperty(
        name="Clean Camera Background",
        description="Keep HDRI reflections on objects while showing a clean solid studio color to the camera",
        default=True,
    )
    camera_bg_color_manual: BoolProperty(
        name="Custom BG Color",
        description="Override the preset's camera background color",
        default=False,
    )
    camera_bg_color: FloatVectorProperty(
        name="Camera BG Color",
        subtype="COLOR",
        size=3,
        default=(0.03, 0.032, 0.038),
        min=0.0,
        max=1.0,
        update=_update_rig_live,
    )
    add_backdrop: BoolProperty(
        name="Add Studio Cyclorama",
        description="Create a smooth curved studio sweep backdrop scaled and aligned to the subject",
        default=False,
    )
    backdrop_color_manual: BoolProperty(
        name="Custom Backdrop Color",
        description="Override the preset's cyclorama surface color",
        default=False,
    )
    backdrop_color: FloatVectorProperty(
        name="Backdrop Color",
        subtype="COLOR",
        size=3,
        default=(0.14, 0.145, 0.155),
        min=0.0,
        max=1.0,
        update=_update_rig_live,
    )
    mute_existing_lights: BoolProperty(
        name="Mute Existing Lights",
        description="Temporarily hide non-rig scene lights so they don't compete with the studio rig",
        default=True,
    )
    configure_color_mgmt: BoolProperty(
        name="Configure Color Management",
        description="Automatically set AgX (or Filmic fallback) and matching contrast look",
        default=True,
    )
    auto_exposure_on_setup: BoolProperty(
        name="Auto Exposure on Setup",
        description="Run a fast low-resolution linear test render during setup to dial in exposure",
        default=False,
    )
    auto_exposure_target: FloatProperty(
        name="Target Brightness",
        description="Target linear midtone luminance for Auto Exposure (default 0.22)",
        default=0.22,
        min=0.05,
        max=0.65,
    )
    custom_preset_name: StringProperty(
        name="Preset Name",
        description="Name for saving the current studio rig as a custom preset",
        default="My Studio Look",
    )
    saved_preset_enum: EnumProperty(
        name="Saved Presets",
        description="Custom studio presets stored on disk",
        items=_custom_preset_enum_items,
    )
    preview_resolution: bpy.props.IntProperty(
        name="Preview Size",
        description="Thumbnail resolution (px) for Try All Looks",
        default=192,
        min=64,
        max=512,
    )
    preview_samples: bpy.props.IntProperty(
        name="Preview Samples",
        description="Samples per thumbnail for Try All Looks",
        default=8,
        min=2,
        max=64,
    )
    solo_light_name: StringProperty(default="")
    has_look_previews: BoolProperty(default=False)
    last_contact_sheet_path: StringProperty(default="")
    last_exposure_info: StringProperty(default="")

    # Read-only analysis snapshot & non-destructive backup stored on the scene
    has_analysis: BoolProperty(default=False)
    rig_collection: PointerProperty(type=bpy.types.Collection)
    rig_world: PointerProperty(type=bpy.types.World)
    rig_backdrop_mat: PointerProperty(type=bpy.types.Material)
    rig_target: PointerProperty(type=bpy.types.Object)
    rig_camera: PointerProperty(type=bpy.types.Object)
    last_intensity_applied: FloatProperty(default=1.0)
    last_contrast_applied: FloatProperty(default=0.0)
    last_warmth_applied: FloatProperty(default=0.0)
    keep_light_positions: BoolProperty(
        name="Keep Light Positions",
        description="Preserve moved/rotated studio light positions when rebuilding the rig",
        default=True,
    )
    has_saved_world: BoolProperty(default=False)
    previous_world: PointerProperty(type=bpy.types.World)
    previous_world_name: StringProperty(default="")
    previous_world_had_fake_user: BoolProperty(default=False)
    has_saved_color_mgmt: BoolProperty(default=False)
    previous_view_transform: StringProperty(default="")
    previous_look: StringProperty(default="")
    previous_exposure: FloatProperty(default=0.0)
    has_saved_camera: BoolProperty(default=False)
    previous_camera: PointerProperty(type=bpy.types.Object)
    camera_angle: EnumProperty(
        name="Camera Angle",
        description="Preset camera framing angle around the subject",
        items=CAMERA_ANGLE_ITEMS,
        default="THREE_QUARTER",
    )
    camera_lens_mm: FloatProperty(
        name="Lens (mm)",
        description="Focal length for the auto-framed camera",
        default=85.0,
        min=18.0,
        max=200.0,
    )
    camera_margin: FloatProperty(
        name="Margin",
        description="Framing margin multiplier around the subject bounding box",
        default=1.22,
        min=1.05,
        max=2.0,
    )
    active_preset_key: StringProperty(default="")
    last_preset_key: StringProperty(default="")
    last_preset_label: StringProperty(default="")
    last_hdri_used: StringProperty(default="")
    last_summary: StringProperty(default="")
    last_scale_info: StringProperty(default="")
    last_surface_info: StringProperty(default="")
    last_reason: StringProperty(default="")
    last_camera_info: StringProperty(default="")
    last_key_watts: FloatProperty(default=0.0)
    product_items: CollectionProperty(type=StudioLightProductItem)


CLASSES = (
    StudioLightProductItem,
    StudioLightProperties,
    STUDIO_LIGHT_OT_setup,
    STUDIO_LIGHT_OT_analyze,
    STUDIO_LIGHT_OT_reaim,
    STUDIO_LIGHT_OT_select_rig,
    STUDIO_LIGHT_OT_remove,
    STUDIO_LIGHT_OT_toggle_light,
    STUDIO_LIGHT_OT_solo_light,
    STUDIO_LIGHT_OT_reset_solo,
    STUDIO_LIGHT_OT_sync_products,
    STUDIO_LIGHT_OT_reset_product_stops,
    STUDIO_LIGHT_OT_save_preset,
    STUDIO_LIGHT_OT_load_preset,
    STUDIO_LIGHT_OT_delete_preset,
    STUDIO_LIGHT_OT_auto_exposure,
    STUDIO_LIGHT_OT_frame_camera,
    STUDIO_LIGHT_OT_apply_look,
    STUDIO_LIGHT_OT_try_all_looks,
    STUDIO_LIGHT_PT_main,
    STUDIO_LIGHT_PT_compare,
    STUDIO_LIGHT_PT_lights,
    STUDIO_LIGHT_PT_camera,
    STUDIO_LIGHT_PT_world,
    STUDIO_LIGHT_PT_presets,
    STUDIO_LIGHT_PT_advanced,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.studio_light_props = PointerProperty(type=StudioLightProperties)
    bpy.types.Object.sl_exposure_stops = FloatProperty(
        name="Stops",
        description="Per-light exposure offset in stops (energy = base * 2^stops, never compounds)",
        default=0.0,
        min=-4.0,
        max=4.0,
        soft_min=-2.0,
        soft_max=2.0,
        step=10,
        precision=2,
        update=_update_light_exposure_stops,
    )


def unregister() -> None:
    _clear_preview_collection()
    if hasattr(bpy.types.Object, "sl_exposure_stops"):
        del bpy.types.Object.sl_exposure_stops
    if hasattr(bpy.types.Scene, "studio_light_props"):
        del bpy.types.Scene.studio_light_props
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
