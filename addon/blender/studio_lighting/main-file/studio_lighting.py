"""Smart Studio Lighting — One-click scene-aware studio lighting add-on for Blender.

Analyzes scene geometry scale, subject proportions, camera framing, and material
properties (metallic, glass/transmissive, roughness, albedo luminance) to place
physically calibrated studio lights, balanced HDRI / procedural world lighting,
optional cyclorama backdrop, and color management in a single click.

NOTE: Generated from the `studio_lighting/` package by `scripts/build_main_file.py`.
Edit the package modules and re-run that script to keep this file in sync.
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

import hashlib
import json
import logging
import math
import os
import re
import tempfile
import textwrap
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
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
from mathutils import Euler, Matrix, Vector

# ---------------------------------------------------------------------------
# Module: studio_lighting/presets.py
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)



RIG_COLLECTION_NAME = "Studio_Light_Rig"
TARGET_NAME = "StudioLight_Target"
CAMERA_NAME = "StudioLight_Camera"
BACKDROP_NAME = "StudioLight_Backdrop"
BACKDROP_MAT_NAME = "StudioLight_Backdrop_Mat"
WORLD_NAME = "StudioLight_World"

TAG_RIG = "is_studio_light_rig"
TAG_HELPER = "is_studio_light_helper"
TAG_ROLE = "studio_light_role"
TAG_MANAGED_LIGHT = "is_studio_light_managed"
TAG_ORIGINAL_HIDE_VP = "sl_orig_hide_vp"
TAG_ORIGINAL_HIDE_RN = "sl_orig_hide_rn"
TAG_KEY_RATIO = "sl_base_power"
TAG_BASE_SIZE_X = "sl_base_size_x"
TAG_BASE_SIZE_Y = "sl_base_size_y"
TAG_BASE_COLOR = "sl_base_color"
TAG_PRE_SOLO_MUTED = "sl_pre_solo_muted"
TAG_PRODUCT_KEY = "sl_product_key"
TAG_EXPOSURE_STOPS = "sl_exposure_stops"

CUSTOM_PRESET_SCHEMA = 1
CUSTOM_PRESET_DIR_NAME = "studio_lighting_presets"
PREVIEW_DIR_NAME = "studio_lighting_previews"

BUILTIN_HDRI_FILES = (
    "studio.exr",
    "city.exr",
    "courtyard.exr",
    "forest.exr",
    "interior.exr",
    "night.exr",
    "sunrise.exr",
    "sunset.exr",
)


@dataclass(frozen=True)
class LightSpec:
    """Relative specification for a single studio light."""

    role: str
    azimuth_deg: float        # 0 = camera side, +right, -left, 180 = behind subject
    elevation_deg: float      # 0 = horizon, +90 = overhead
    distance_mult: float      # multiplier of subject radius R
    size_x_mult: float        # area width multiplier of R
    size_y_mult: float        # area height multiplier of R
    irradiance: float         # target on-axis irradiance (W/m^2 before comp)
    kelvin: float             # color temperature (K)
    tint: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    spread_deg: float = 110.0
    shape: str = "RECTANGLE"
    target_z_offset: float = 0.0  # fraction of subject height dz


@dataclass(frozen=True)
class PresetSpec:
    """Complete lighting mood recipe."""

    key: str
    label: str
    description: str
    lights: Tuple[LightSpec, ...]
    hdri_file: str
    hdri_strength: float
    hdri_saturation: float
    hdri_rotation_offset: float
    backdrop_color: Tuple[float, float, float]
    camera_bg_color: Tuple[float, float, float]
    use_camera_bg_override: bool
    agx_look_preference: Tuple[str, ...]
    exposure: float = 0.0


SUPPORTED_HERO_TYPES = ("MESH", "CURVE", "FONT", "SURFACE", "META")


@dataclass
class MaterialStats:
    """Aggregated surface-area-weighted optical characteristics of hero materials."""

    material_count: int = 0
    avg_metallic: float = 0.0
    avg_roughness: float = 0.5
    avg_transmission: float = 0.0
    avg_albedo_lum: float = 0.5
    metallic_ratio: float = 0.0
    glass_ratio: float = 0.0
    textured_count: int = 0
    total_area: float = 0.0
    dominant_material: str = ""
    dominant_share: float = 0.0


@dataclass
class SceneReport:
    """Summary returned by the quick scene analyzer."""

    subject_count: int = 0
    subject_names: List[str] = field(default_factory=list)
    instanced_count: int = 0
    non_mesh_count: int = 0
    used_fallback: bool = False
    used_selection: bool = False
    bbox_min: Tuple[float, float, float] = (-0.5, -0.5, 0.0)
    bbox_max: Tuple[float, float, float] = (0.5, 0.5, 1.0)
    center: Tuple[float, float, float] = (0.0, 0.0, 0.5)
    dimensions: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    radius: float = 0.866
    dominant_size: float = 1.0
    scale_class: str = "PRODUCT"       # MACRO, PRODUCT, FURNITURE, LARGE
    shape_class: str = "COMPACT"       # TALL, WIDE, COMPACT
    surface_profile: str = "BALANCED"  # GLASS_REFRACTIVE, METALLIC_GLOSSY, DARK_SUBJECT, BRIGHT_SUBJECT, BALANCED
    materials: MaterialStats = field(default_factory=MaterialStats)
    has_camera: bool = False
    camera_location: Optional[Tuple[float, float, float]] = None
    camera_distance: float = 3.0
    camera_focal_length: float = 50.0
    camera_elevation_deg: float = 12.0
    forward_xy: Tuple[float, float] = (0.0, 1.0)
    has_floor: bool = False
    floor_z: float = 0.0
    existing_light_count: int = 0
    recommended_preset: str = "SOFT_PRODUCT"
    recommended_hdri: str = "studio.exr"
    preset_reason: str = ""
    exposure_comp: float = 1.0
    estimated_key_watts: float = 0.0
    summary_text: str = ""


PRESETS: Dict[str, PresetSpec] = {
    "SHOWREEL_MASTER": PresetSpec(
        key="SHOWREEL_MASTER",
        label="Showreel Master",
        description="360° commercial product animation rig: sculpted key, dual rims, overhead sweep, and low kicker",
        lights=(
            LightSpec("KEY", 44.0, 30.0, 3.4, 1.45, 2.4, 2.55, 5200.0, spread_deg=74.0, target_z_offset=0.05),
            LightSpec("FILL", -60.0, 18.0, 4.1, 2.6, 2.4, 0.58, 6800.0, spread_deg=118.0),
            LightSpec("RIM_L", -132.0, 30.0, 3.1, 0.78, 2.9, 3.1, 7600.0, spread_deg=58.0, target_z_offset=0.10),
            LightSpec("RIM_R", 136.0, 26.0, 3.2, 0.78, 2.7, 2.35, 5000.0, spread_deg=58.0, target_z_offset=0.08),
            LightSpec("TOP", 0.0, 80.0, 3.5, 2.4, 0.95, 1.35, 5800.0, spread_deg=72.0, target_z_offset=0.20),
            LightSpec("KICK_LOW", -20.0, -8.0, 3.8, 2.8, 0.75, 0.42, 5600.0, spread_deg=95.0, target_z_offset=-0.20),
        ),
        hdri_file="studio.exr",
        hdri_strength=0.42,
        hdri_saturation=0.72,
        hdri_rotation_offset=25.0,
        backdrop_color=(0.048, 0.052, 0.062),
        camera_bg_color=(0.018, 0.020, 0.026),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - Medium High Contrast", "AgX - High Contrast", "Medium High Contrast", "AgX - Base Contrast"),
        exposure=0.0,
    ),
    "SOFT_PRODUCT": PresetSpec(
        key="SOFT_PRODUCT",
        label="Soft Product",
        description="Clean 3-point softbox setup for general products and props",
        lights=(
            LightSpec("KEY", 48.0, 34.0, 3.6, 1.9, 1.7, 1.95, 5200.0, spread_deg=82.0, target_z_offset=0.05),
            LightSpec("FILL", -62.0, 16.0, 4.4, 2.6, 2.1, 0.42, 7000.0, spread_deg=120.0),
            LightSpec("RIM", -142.0, 36.0, 3.4, 1.0, 2.5, 1.9, 7400.0, spread_deg=68.0, target_z_offset=0.12),
        ),
        hdri_file="studio.exr",
        hdri_strength=0.36,
        hdri_saturation=0.85,
        hdri_rotation_offset=20.0,
        backdrop_color=(0.14, 0.145, 0.155),
        camera_bg_color=(0.045, 0.048, 0.055),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"),
        exposure=0.0,
    ),
    "DRAMATIC_HERO": PresetSpec(
        key="DRAMATIC_HERO",
        label="Dramatic Hero",
        description="High-contrast sculpted key with crisp cool rim for hero assets and metals",
        lights=(
            LightSpec("KEY", 64.0, 28.0, 3.3, 1.0, 2.3, 3.4, 4800.0, spread_deg=55.0, target_z_offset=0.05),
            LightSpec("FILL", -72.0, 14.0, 4.8, 2.4, 2.0, 0.25, 7800.0, spread_deg=115.0),
            LightSpec("RIM", -135.0, 32.0, 3.2, 0.8, 2.8, 3.6, 7800.0, spread_deg=60.0, target_z_offset=0.1),
            LightSpec("TOP", 10.0, 78.0, 3.8, 1.9, 1.0, 0.8, 6000.0, spread_deg=65.0, target_z_offset=0.2),
        ),
        hdri_file="city.exr",
        hdri_strength=0.26,
        hdri_saturation=0.65,
        hdri_rotation_offset=45.0,
        backdrop_color=(0.035, 0.038, 0.045),
        camera_bg_color=(0.015, 0.017, 0.022),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - High Contrast", "High Contrast", "AgX - Medium High Contrast"),
        exposure=0.0,
    ),
    "RIM_GLASS": PresetSpec(
        key="RIM_GLASS",
        label="Glass & Liquid",
        description="Edge-defining strip lights and balanced backlight for refractive glass & bottles",
        lights=(
            LightSpec("BACK", 178.0, 10.0, 3.8, 3.2, 3.2, 1.35, 6200.0, spread_deg=110.0),
            LightSpec("KEY", 78.0, 14.0, 3.2, 0.85, 3.2, 3.0, 5600.0, spread_deg=78.0),
            LightSpec("RIM", -82.0, 16.0, 3.2, 0.85, 3.2, 2.8, 7200.0, spread_deg=78.0),
            LightSpec("TOP", 0.0, 82.0, 3.4, 2.0, 1.2, 1.1, 6500.0, spread_deg=85.0, target_z_offset=0.2),
        ),
        hdri_file="studio.exr",
        hdri_strength=0.78,
        hdri_saturation=0.5,
        hdri_rotation_offset=0.0,
        backdrop_color=(0.03, 0.035, 0.042),
        camera_bg_color=(0.012, 0.015, 0.02),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"),
        exposure=0.0,
    ),
    "HIGH_KEY_CLEAN": PresetSpec(
        key="HIGH_KEY_CLEAN",
        label="High-Key Clean",
        description="Bright, airy commercial studio lighting ideal for bright objects and e-commerce",
        lights=(
            LightSpec("KEY", 34.0, 40.0, 3.8, 3.0, 2.4, 1.95, 5800.0, spread_deg=118.0),
            LightSpec("FILL", -48.0, 28.0, 4.0, 3.0, 2.4, 1.25, 6200.0, spread_deg=130.0),
            LightSpec("TOP", 0.0, 84.0, 3.8, 3.2, 2.4, 1.15, 6000.0, spread_deg=125.0),
            LightSpec("RIM", 155.0, 26.0, 3.6, 2.2, 2.2, 1.4, 6500.0, spread_deg=100.0),
        ),
        hdri_file="courtyard.exr",
        hdri_strength=0.72,
        hdri_saturation=0.4,
        hdri_rotation_offset=15.0,
        backdrop_color=(0.72, 0.73, 0.75),
        camera_bg_color=(0.68, 0.70, 0.72),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - Base Contrast", "Base Contrast", "None"),
        exposure=0.0,
    ),
    "DARK_LUXE": PresetSpec(
        key="DARK_LUXE",
        label="Dark Luxe",
        description="Moody low-key lighting designed to carve dark materials and luxury finishes",
        lights=(
            LightSpec("KEY", 50.0, 34.0, 3.1, 0.95, 2.2, 2.5, 4600.0, spread_deg=50.0, target_z_offset=0.08),
            LightSpec("RIM", -130.0, 30.0, 3.0, 0.72, 2.6, 2.6, 7000.0, spread_deg=55.0, target_z_offset=0.1),
            LightSpec("RIM_R", 132.0, 24.0, 3.2, 0.62, 2.2, 1.6, 5200.0, spread_deg=52.0, target_z_offset=0.05),
            LightSpec("FILL", -48.0, 14.0, 4.4, 2.0, 1.8, 0.22, 6800.0, spread_deg=108.0),
        ),
        hdri_file="interior.exr",
        hdri_strength=0.18,
        hdri_saturation=0.6,
        hdri_rotation_offset=110.0,
        backdrop_color=(0.02, 0.022, 0.026),
        camera_bg_color=(0.008, 0.009, 0.012),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - High Contrast", "High Contrast", "AgX - Medium High Contrast"),
        exposure=0.0,
    ),
    "SPLIT_CINEMA": PresetSpec(
        key="SPLIT_CINEMA",
        label="Split Cinema",
        description="Bold warm/cool split key lighting for stylized product cinematography",
        lights=(
            LightSpec("KEY", 68.0, 24.0, 3.2, 1.2, 2.6, 4.8, 3600.0, tint=(1.0, 0.62, 0.45), spread_deg=65.0),
            LightSpec("FILL", -72.0, 20.0, 3.3, 1.4, 2.6, 3.6, 8500.0, tint=(0.45, 0.85, 1.0), spread_deg=70.0),
            LightSpec("TOP", 0.0, 76.0, 3.4, 1.6, 1.0, 2.1, 6000.0, spread_deg=65.0, target_z_offset=0.18),
            LightSpec("RIM", -155.0, 28.0, 3.3, 1.1, 2.8, 3.4, 9000.0, tint=(0.6, 0.9, 1.0), spread_deg=65.0),
        ),
        hdri_file="night.exr",
        hdri_strength=0.25,
        hdri_saturation=0.7,
        hdri_rotation_offset=35.0,
        backdrop_color=(0.022, 0.025, 0.032),
        camera_bg_color=(0.01, 0.012, 0.018),
        use_camera_bg_override=True,
        agx_look_preference=("AgX - Punchy", "AgX - High Contrast", "High Contrast"),
        exposure=0.0,
    ),
}

CAMERA_ANGLE_ITEMS = [
    ("THREE_QUARTER", "Three-Quarter", "Classic hero 3/4 product angle (35° yaw, 20° elevation)"),
    ("FRONT", "Front", "Clean straight-on front view (0° yaw, 8° elevation)"),
    ("TOP_DOWN", "Top-Down", "Flat-lay overhead shot (85° elevation)"),
]

CAMERA_ANGLE_SPECS: Dict[str, Tuple[float, float]] = {
    # (azimuth_deg from -Y front toward +X right, elevation_deg)
    "FRONT": (0.0, 8.0),
    "THREE_QUARTER": (35.0, 20.0),
    "TOP_DOWN": (0.0, 85.0),
}


PRESET_ENUM_ITEMS = [
    ("AUTO", "Auto (Sense Scene)", "Automatically choose the best lighting preset for this scene"),
    ("SHOWREEL_MASTER", "Showreel Master", PRESETS["SHOWREEL_MASTER"].description),
    ("SOFT_PRODUCT", "Soft Product", PRESETS["SOFT_PRODUCT"].description),
    ("DRAMATIC_HERO", "Dramatic Hero", PRESETS["DRAMATIC_HERO"].description),
    ("RIM_GLASS", "Glass & Liquid", PRESETS["RIM_GLASS"].description),
    ("HIGH_KEY_CLEAN", "High-Key Clean", PRESETS["HIGH_KEY_CLEAN"].description),
    ("DARK_LUXE", "Dark Luxe", PRESETS["DARK_LUXE"].description),
    ("SPLIT_CINEMA", "Split Cinema", PRESETS["SPLIT_CINEMA"].description),
]

HDRI_MODE_ITEMS = [
    ("AUTO", "Auto Built-in HDRI", "Automatically select the best built-in Blender HDRI"),
    ("BUILTIN", "Choose Built-in HDRI", "Pick from Blender's bundled studio/world HDRIs"),
    ("PROCEDURAL", "Procedural Studio Dome", "Infinite-resolution node-based softbox studio dome (no files needed)"),
    ("CUSTOM", "Custom HDRI File", "Load your own .hdr / .exr / image environment map"),
    ("NONE", "Keep Lights Only", "Disable HDRI contribution and use a clean solid world background"),
]

BUILTIN_HDRI_ENUM_ITEMS = [
    ("studio.exr", "Studio", "Neutral clean studio softboxes"),
    ("city.exr", "City", "Crisp urban specular reflections"),
    ("courtyard.exr", "Courtyard", "Balanced natural daylight"),
    ("interior.exr", "Interior", "Warm indoor architectural reflections"),
    ("forest.exr", "Forest", "Organic dappled daylight"),
    ("sunrise.exr", "Sunrise", "Soft warm low-angle sun"),
    ("sunset.exr", "Sunset", "Rich golden-hour contrast"),
    ("night.exr", "Night", "Low-key moody ambient reflections"),
]


def slugify_preset_name(name: str) -> str:
    """Convert a human preset name into a safe filename slug.

    When the name contains non-English (non-ASCII) characters, appends a short
    SHA-256 hash of the full stripped name so distinct names never collide.
    """
    clean = (name or "").strip()
    ascii_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", clean.lower()).strip("_")
    base = ascii_slug or "custom_preset"
    if any(ord(ch) > 127 for ch in clean):
        short_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:8]
        return f"{base}_{short_hash}"
    return base


def resolve_unique_preset_path(preset_dir: str, name: str, overwrite: bool = False) -> Tuple[str, str]:
    """Return a collision-safe (slug, filepath) inside `preset_dir`.

    When `overwrite=False`, distinct names that normalize to the same slug
    (e.g. 'Look A!' vs 'Look A?') or repeated saves receive numeric suffixes
    (`look_a.json`, `look_a_2.json`, ...) so no preset is silently overwritten.
    """
    base_slug = slugify_preset_name(name)
    if overwrite:
        return base_slug, os.path.join(preset_dir, f"{base_slug}.json")

    candidate = base_slug
    path = os.path.join(preset_dir, f"{candidate}.json")
    idx = 2
    while os.path.exists(path):
        candidate = f"{base_slug}_{idx}"
        path = os.path.join(preset_dir, f"{candidate}.json")
        idx += 1
    return candidate, path


def serialize_custom_preset(
    name: str,
    settings: Dict[str, Any],
    lights: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build a versioned, JSON-serializable custom preset dictionary."""
    clean_name = (name or "Custom Look").strip()
    return {
        "schema_version": CUSTOM_PRESET_SCHEMA,
        "name": clean_name,
        "settings": dict(settings),
        "lights": [dict(lt) for lt in lights],
    }


def deserialize_custom_preset(raw: Any) -> Dict[str, Any]:
    """Validate and normalize a custom preset loaded from JSON text or a dict."""
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        raise ValueError("Preset must be a JSON object.")
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Preset is missing a 'name' field.")
    settings = data.get("settings")
    if not isinstance(settings, dict):
        raise ValueError("Preset is missing a 'settings' object.")
    lights = data.get("lights", [])
    if not isinstance(lights, list):
        raise ValueError("Preset 'lights' field must be a list.")
    return {
        "schema_version": int(data.get("schema_version", CUSTOM_PRESET_SCHEMA)),
        "name": name,
        "settings": settings,
        "lights": lights,
    }



# ---------------------------------------------------------------------------
# Custom Preset Directory & Active Rig Capture / Apply
# ---------------------------------------------------------------------------

_custom_preset_enum_cache: List[Tuple[str, str, str]] = []

def get_custom_preset_dir(create: bool = False) -> str:
    """Return user directory for saved Smart Studio Lighting JSON presets."""
    try:
        res = bpy.utils.user_resource("CONFIG", path=CUSTOM_PRESET_DIR_NAME, create=create)
        if res:
            return res
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    fallback = os.path.join(tempfile.gettempdir(), CUSTOM_PRESET_DIR_NAME)
    if create:
        os.makedirs(fallback, exist_ok=True)
    return fallback


def get_preview_dir(create: bool = True) -> str:
    """Return directory for Try All Looks thumbnails and contact sheet."""
    fallback = os.path.join(tempfile.gettempdir(), PREVIEW_DIR_NAME)
    if create:
        os.makedirs(fallback, exist_ok=True)
    return fallback


def list_custom_presets() -> List[Tuple[str, str, str]]:
    """Return sorted list of (slug, display_name, filepath) for saved custom presets."""
    pdir = get_custom_preset_dir(create=False)
    if not os.path.isdir(pdir):
        return []
    found: List[Tuple[str, str, str]] = []
    for fn in sorted(os.listdir(pdir)):
        if not fn.lower().endswith(".json"):
            continue
        fp = os.path.join(pdir, fn)
        slug = os.path.splitext(fn)[0]
        label = slug.replace("_", " ").title()
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = deserialize_custom_preset(f.read())
                label = data["name"]
        except Exception:
            continue
        found.append((slug, label, fp))
    return found


def _custom_preset_enum_items(_self: Any, _context: Any) -> List[Tuple[str, str, str]]:
    global _custom_preset_enum_cache
    entries = list_custom_presets()
    if not entries:
        _custom_preset_enum_cache = [("__NONE__", "(No Saved Presets)", "Save a custom preset first")]
    else:
        seen_labels: Dict[str, int] = {}
        items: List[Tuple[str, str, str]] = []
        for slug, label, _ in entries:
            count = seen_labels.get(label, 0) + 1
            seen_labels[label] = count
            display = label if count == 1 else f"{label} ({count})"
            items.append((slug, display, f"Load custom preset '{display}' ({slug}.json)"))
        _custom_preset_enum_cache = items
    return _custom_preset_enum_cache


def _capture_current_preset_data(scene: Any, props: Any, name: str) -> Dict[str, Any]:
    """Capture settings, camera framing, and per-light overrides/transforms from the active rig."""
    target = _get_rig_target(scene)
    tgt_loc = tuple(target.location) if target is not None else (0.0, 0.0, 0.0)
    rig_cam = _get_rig_camera(scene)

    settings = {
        "preset": props.active_preset_key or props.preset,
        "intensity_mult": float(props.intensity_mult),
        "contrast": float(props.contrast),
        "warmth": float(props.warmth),
        "hdri_mode": props.hdri_mode,
        "builtin_hdri": props.builtin_hdri,
        "custom_hdri_path": props.custom_hdri_path,
        "hdri_strength_mult": float(props.hdri_strength_mult),
        "hdri_rotation": float(props.hdri_rotation),
        "use_camera_bg_override": bool(props.use_camera_bg_override),
        "camera_bg_color_manual": bool(props.camera_bg_color_manual),
        "camera_bg_color": list(props.camera_bg_color),
        "add_backdrop": bool(props.add_backdrop),
        "backdrop_color_manual": bool(props.backdrop_color_manual),
        "backdrop_color": list(props.backdrop_color),
        "camera_angle": str(props.camera_angle),
        "camera_lens_mm": float(props.camera_lens_mm),
        "camera_margin": float(props.camera_margin),
        "has_auto_camera": bool(rig_cam is not None),
        "view_transform": str(scene.view_settings.view_transform),
        "look": str(scene.view_settings.look),
        "exposure": float(scene.view_settings.exposure),
    }
    lights: List[Dict[str, Any]] = []
    for lobj in _collect_managed_lights(scene):
        ldata = lobj.data
        cur_col = [float(ldata.color[0]), float(ldata.color[1]), float(ldata.color[2])]
        last_col = lobj.get("sl_last_applied_color")
        is_manual = bool(lobj.get("sl_color_manual", False))
        if last_col is not None and not _colors_close(cur_col, last_col):
            is_manual = True
        rel_loc = [
            float(lobj.location[0]) - float(tgt_loc[0]),
            float(lobj.location[1]) - float(tgt_loc[1]),
            float(lobj.location[2]) - float(tgt_loc[2]),
        ]
        entry: Dict[str, Any] = {
            "role": str(lobj.get(TAG_ROLE, lobj.name)),
            "energy": float(ldata.energy),
            "color": cur_col,
            "color_manual": is_manual,
            "base_color": list(lobj.get(TAG_BASE_COLOR, (1.0, 1.0, 1.0))),
            "kelvin": float(lobj.get("sl_kelvin", 5500.0)),
            "muted": bool(lobj.hide_render),
            "size_x": float(ldata.size),
            "rel_location": rel_loc,
            "rotation_mode": str(lobj.rotation_mode),
            "rotation_euler": [float(v) for v in lobj.rotation_euler],
            "rotation_quaternion": [float(v) for v in lobj.rotation_quaternion],
            "scale": [float(v) for v in lobj.scale],
        }
        if hasattr(ldata, "size_y"):
            entry["size_y"] = float(ldata.size_y)
        if hasattr(ldata, "spread"):
            entry["spread_deg"] = math.degrees(float(ldata.spread))
        lights.append(entry)
    return serialize_custom_preset(name, settings, lights)


def _apply_custom_preset_data(scene: Any, props: Any, data: Dict[str, Any]) -> None:
    """Apply deserialized custom preset settings, camera framing, and per-light overrides.

    Fully backwards-compatible with older JSON presets missing transform or camera fields.
    """
    s = data["settings"]
    base_key = s.get("preset", "SOFT_PRODUCT")
    if base_key in PRESETS:
        props.preset = base_key
    elif base_key == "AUTO":
        props.preset = "AUTO"

    # Sync last_*_applied BEFORE setting sliders so live update callbacks don't clobber overrides
    if "intensity_mult" in s:
        props.last_intensity_applied = float(s["intensity_mult"])
    if "contrast" in s:
        props.last_contrast_applied = float(s["contrast"])
    if "warmth" in s:
        props.last_warmth_applied = float(s["warmth"])

    # Set scalar fields safely
    for key in (
        "intensity_mult",
        "contrast",
        "warmth",
        "hdri_strength_mult",
        "hdri_rotation",
    ):
        if key in s:
            setattr(props, key, float(s[key]))
    for key in ("hdri_mode", "builtin_hdri", "custom_hdri_path"):
        if key in s:
            setattr(props, key, str(s[key]))
    for key in (
        "use_camera_bg_override",
        "camera_bg_color_manual",
        "add_backdrop",
        "backdrop_color_manual",
    ):
        if key in s:
            setattr(props, key, bool(s[key]))
    if "camera_bg_color" in s and len(s["camera_bg_color"]) == 3:
        props.camera_bg_color = tuple(float(c) for c in s["camera_bg_color"])
    if "backdrop_color" in s and len(s["backdrop_color"]) == 3:
        props.backdrop_color = tuple(float(c) for c in s["backdrop_color"])

    # Restore camera framing settings if present in preset (backwards-compatible)
    has_cam_fields = any(k in s for k in ("camera_angle", "camera_lens_mm", "camera_margin"))
    if "camera_angle" in s and s["camera_angle"] in CAMERA_ANGLE_SPECS:
        props.camera_angle = str(s["camera_angle"])
    if "camera_lens_mm" in s:
        props.camera_lens_mm = float(s["camera_lens_mm"])
    if "camera_margin" in s:
        props.camera_margin = float(s["camera_margin"])

    # Rebuild rig first using base preset settings (ignore keep_light_positions when loading a preset)
    orig_keep = bool(getattr(props, "keep_light_positions", False))
    try:
        props.keep_light_positions = False
        bpy.ops.studio_light.setup()
    finally:
        props.keep_light_positions = orig_keep

    # Re-frame auto camera if preset saved camera settings and either had an auto camera or one exists
    if has_cam_fields and (bool(s.get("has_auto_camera", False)) or _get_rig_camera(scene) is not None):
        bpy.ops.studio_light.frame_camera()

    # Then apply exact per-light overrides and relative transforms by role
    target = _get_rig_target(scene)
    tgt_loc = tuple(target.location) if target is not None else (0.0, 0.0, 0.0)
    by_role = {str(lt.get("role", "")): lt for lt in data.get("lights", [])}
    _restore_pre_solo_states(props, scene)
    for lobj in _collect_managed_lights(scene):
        role = str(lobj.get(TAG_ROLE, ""))
        if role not in by_role:
            continue
        ov = by_role[role]
        ldata = lobj.data
        if "energy" in ov:
            ldata.energy = max(0.0, float(ov["energy"]))
            lobj[TAG_KEY_RATIO] = max(0.0, float(ov["energy"])) / max(1e-4, float(props.intensity_mult))
        if "kelvin" in ov:
            lobj["sl_kelvin"] = float(ov["kelvin"])
        if "base_color" in ov and len(ov["base_color"]) == 3:
            lobj[TAG_BASE_COLOR] = [float(c) for c in ov["base_color"]]
        if "color" in ov and len(ov["color"]) == 3:
            col_tup = tuple(max(0.0, float(c)) for c in ov["color"])
            ldata.color = col_tup
            lobj["sl_last_applied_color"] = list(col_tup)
            lobj["sl_color_manual"] = bool(ov.get("color_manual", True))
        if "size_x" in ov:
            ldata.size = max(0.01, float(ov["size_x"]))
        if "size_y" in ov and hasattr(ldata, "size_y"):
            ldata.size_y = max(0.01, float(ov["size_y"]))
        if "spread_deg" in ov and hasattr(ldata, "spread"):
            ldata.spread = math.radians(max(10.0, min(180.0, float(ov["spread_deg"]))))
        if "muted" in ov:
            muted = bool(ov["muted"])
            lobj.hide_viewport = muted
            lobj.hide_render = muted
        # Restore relative light transform if present (old JSONs without these skip cleanly)
        if "rel_location" in ov and len(ov["rel_location"]) == 3:
            rl = ov["rel_location"]
            lobj.location = (
                float(tgt_loc[0]) + float(rl[0]),
                float(tgt_loc[1]) + float(rl[1]),
                float(tgt_loc[2]) + float(rl[2]),
            )
        if "rotation_mode" in ov:
            try:
                lobj.rotation_mode = str(ov["rotation_mode"])
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        if "rotation_euler" in ov and len(ov["rotation_euler"]) == 3:
            lobj.rotation_euler = tuple(float(v) for v in ov["rotation_euler"])
        if "rotation_quaternion" in ov and len(ov["rotation_quaternion"]) == 4:
            lobj.rotation_quaternion = tuple(float(v) for v in ov["rotation_quaternion"])
        if "scale" in ov and len(ov["scale"]) == 3:
            lobj.scale = tuple(float(v) for v in ov["scale"])

    if "view_transform" in s or "look" in s or "exposure" in s:
        _save_original_color_mgmt(scene, props)
        if "view_transform" in s and s["view_transform"]:
            try:
                scene.view_settings.view_transform = str(s["view_transform"])
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        if "look" in s and s["look"]:
            try:
                scene.view_settings.look = str(s["look"])
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        if "exposure" in s:
            scene.view_settings.exposure = float(s["exposure"])

# ---------------------------------------------------------------------------
# Module: studio_lighting/analysis.py
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)




def srgb_to_linear_channel(c: float) -> float:
    """Convert a single sRGB channel in [0, 1] to linear RGB."""
    c = max(0.0, min(1.0, float(c)))
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def kelvin_to_linear_rgb(kelvin: float) -> Tuple[float, float, float]:
    """Approximate correlated color temperature (1000K-15000K) to linear RGB."""
    temp = max(1000.0, min(15000.0, float(kelvin))) / 100.0
    if temp <= 66.0:
        r = 255.0
        g = 99.4708025861 * math.log(max(temp, 1.0)) - 161.1195681661
        b = 0.0 if temp <= 19.0 else 138.5177312231 * math.log(temp - 10.0) - 305.0447927307
    else:
        r = 329.698727446 * ((temp - 60.0) ** -0.1332047592)
        g = 288.1221695283 * ((temp - 60.0) ** -0.0755148492)
        b = 255.0

    sr = max(0.0, min(255.0, r)) / 255.0
    sg = max(0.0, min(255.0, g)) / 255.0
    sb = max(0.0, min(255.0, b)) / 255.0
    return (
        srgb_to_linear_channel(sr),
        srgb_to_linear_channel(sg),
        srgb_to_linear_channel(sb),
    )


def compute_light_power(
    irradiance: float,
    distance: float,
    exposure_comp: float = 1.0,
    intensity_mult: float = 1.0,
) -> float:
    """Inverse-square calibrated power (Watts) for a Blender Area light.

    A diffuse/Lambertian emitter has on-axis irradiance E ≈ P / (pi * d^2), so
    scaling P by pi * d^2 keeps exposure consistent across macro to automotive
    scene scales.
    """
    d = max(0.01, float(distance))
    return max(0.0, float(irradiance) * math.pi * d * d * float(exposure_comp) * float(intensity_mult))


def compute_stop_scaled_power(
    base_power: float,
    stops: float,
    intensity_mult: float = 1.0,
) -> float:
    """Compute non-compounding light power from base watts and exposure offset in stops.

    Always evaluates `base_power * (2 ** stops) * intensity_mult` so adjusting
    the offset repeatedly never compounds rounding or previous values.
    """
    return max(0.0, float(base_power) * (2.0 ** float(stops)) * float(intensity_mult))


def apply_warmth_and_tint(
    kelvin: float,
    tint: Tuple[float, float, float],
    warmth_shift: float = 0.0,
) -> Tuple[float, float, float]:
    """Combine Kelvin temperature, user warmth shift (-1 cool .. +1 warm), and tint."""
    shifted_k = max(2000.0, min(12000.0, kelvin - warmth_shift * 1800.0))
    base = kelvin_to_linear_rgb(shifted_k)
    r = base[0] * tint[0]
    g = base[1] * tint[1]
    b = base[2] * tint[2]
    # Normalize peak channel to 1.0 so color shifts don't unexpectedly darken lights
    peak = max(r, g, b, 1e-6)
    return (r / peak, g / peak, b / peak)


def compute_light_position(
    center: Sequence[float],
    forward_xy: Sequence[float],
    azimuth_deg: float,
    elevation_deg: float,
    distance: float,
) -> Tuple[float, float, float]:
    """Place a light in camera-anchored spherical coordinates around `center`.

    `forward_xy` points horizontally from the camera toward the subject.
    `azimuth_deg = 0` sits on the camera side; positive swings right; 180 is behind.
    """
    fx, fy = float(forward_xy[0]), float(forward_xy[1])
    flen = math.hypot(fx, fy)
    if flen < 1e-6:
        fx, fy = 0.0, 1.0
    else:
        fx, fy = fx / flen, fy / flen

    to_cam_x, to_cam_y = -fx, -fy
    # right = forward x UP = (fy, -fx)
    right_x, right_y = fy, -fx

    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    cos_el = math.cos(el)

    hx = to_cam_x * math.cos(az) + right_x * math.sin(az)
    hy = to_cam_y * math.cos(az) + right_y * math.sin(az)

    dx = hx * cos_el * distance
    dy = hy * cos_el * distance
    dz = math.sin(el) * distance

    return (center[0] + dx, center[1] + dy, center[2] + dz)


def normalize_xy(dx: float, dy: float) -> Tuple[float, float]:
    """Return a unit 2D vector, defaulting to +Y if degenerate."""
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return (0.0, 1.0)
    return (dx / length, dy / length)


def classify_scale(dominant_size: float) -> str:
    """Classify subject scale in meters."""
    if dominant_size < 0.25:
        return "MACRO"
    if dominant_size < 2.5:
        return "PRODUCT"
    if dominant_size < 10.0:
        return "FURNITURE"
    return "LARGE"


def classify_shape(dimensions: Sequence[float]) -> str:
    """Classify subject proportions as TALL, WIDE, or COMPACT."""
    dx, dy, dz = max(1e-5, dimensions[0]), max(1e-5, dimensions[1]), max(1e-5, dimensions[2])
    horiz = max(dx, dy)
    if dz > 1.35 * horiz:
        return "TALL"
    if horiz > 1.55 * dz:
        return "WIDE"
    return "COMPACT"


def classify_surface(stats: MaterialStats) -> str:
    """Derive a surface lighting profile from aggregated material stats."""
    if stats.material_count == 0:
        return "BALANCED"
    if stats.glass_ratio >= 0.35 or stats.avg_transmission >= 0.4:
        return "GLASS_REFRACTIVE"
    if stats.metallic_ratio >= 0.4 or (stats.avg_metallic >= 0.45) or (stats.avg_roughness < 0.24):
        return "METALLIC_GLOSSY"
    if stats.avg_albedo_lum < 0.22:
        return "DARK_SUBJECT"
    if stats.avg_albedo_lum > 0.74:
        return "BRIGHT_SUBJECT"
    return "BALANCED"


def recommend_preset_and_exposure(
    surface_profile: str,
    shape_class: str,
    scale_class: str,
    avg_albedo_lum: float,
) -> Tuple[str, float]:
    """Choose best preset key and albedo/scale exposure multiplier."""
    if surface_profile == "GLASS_REFRACTIVE":
        preset = "RIM_GLASS"
    elif surface_profile == "DARK_SUBJECT":
        preset = "DARK_LUXE"
    elif surface_profile == "METALLIC_GLOSSY":
        preset = "DRAMATIC_HERO"
    elif surface_profile == "BRIGHT_SUBJECT":
        preset = "HIGH_KEY_CLEAN"
    elif shape_class == "TALL":
        preset = "SOFT_PRODUCT"
    else:
        preset = "SOFT_PRODUCT"

    # Smooth albedo exposure compensation clamped to sane bounds
    if avg_albedo_lum < 0.22:
        comp = 1.12
    elif avg_albedo_lum > 0.74:
        comp = 0.80
    else:
        # Mild nudge around neutral 0.48
        comp = 1.0 + (0.48 - avg_albedo_lum) * 0.35
        comp = max(0.85, min(1.25, comp))

    # Very large exterior-like assets benefit slightly from extra punch
    if scale_class == "LARGE":
        comp *= 1.15
    elif scale_class == "MACRO":
        comp *= 0.95

    return preset, round(comp, 3)


def adjust_light_for_scene(spec: LightSpec, report: SceneReport, contrast: float = 0.0) -> LightSpec:
    """Adapt a preset LightSpec to subject shape, camera elevation, and contrast slider.

    `contrast` ranges from -1.0 (softer / flatter) to +1.0 (punchier / higher contrast).
    """
    sx, sy = spec.size_x_mult, spec.size_y_mult
    spread = spec.spread_deg
    irr = spec.irradiance
    el = spec.elevation_deg

    # Adapt softbox aspect to tall vs wide subjects
    if report.shape_class == "TALL":
        sx *= 0.85
        sy *= 1.25
    elif report.shape_class == "WIDE":
        sx *= 1.30
        sy *= 0.85

    # Respect low/high camera angles gently so the key keeps sculpting
    if report.has_camera and spec.role == "KEY":
        el = max(12.0, min(68.0, el + (report.camera_elevation_deg - 15.0) * 0.25))

    # Contrast slider modulates fill vs key/rim ratio and beam spread
    if spec.role == "FILL":
        irr *= max(0.15, 1.0 - contrast * 0.65)
        sx *= max(0.6, 1.0 - contrast * 0.15)
    elif spec.role in ("KEY", "RIM", "RIM_R", "BACK"):
        irr *= max(0.5, 1.0 + contrast * 0.30)
        spread = max(30.0, min(160.0, spread - contrast * 28.0))

    return LightSpec(
        role=spec.role,
        azimuth_deg=spec.azimuth_deg,
        elevation_deg=el,
        distance_mult=spec.distance_mult,
        size_x_mult=max(0.2, sx),
        size_y_mult=max(0.2, sy),
        irradiance=max(0.05, irr),
        kelvin=spec.kelvin,
        tint=spec.tint,
        spread_deg=spread,
        shape=spec.shape,
        target_z_offset=spec.target_z_offset,
    )


def detect_floor_indices(
    boxes: Sequence[Tuple[Tuple[float, float, float], Tuple[float, float, float]]],
) -> List[int]:
    """Identify indices of giant flat ground planes so they don't skew hero framing."""
    if len(boxes) < 2:
        return []
    footprints: List[float] = []
    flatness: List[float] = []
    for bb_min, bb_max in boxes:
        dx = max(1e-6, bb_max[0] - bb_min[0])
        dy = max(1e-6, bb_max[1] - bb_min[1])
        dz = max(0.0, bb_max[2] - bb_min[2])
        horiz = max(dx, dy)
        footprints.append(dx * dy)
        flatness.append(dz / horiz)

    sorted_fp = sorted(footprints)
    # Use the smaller half's max or median as hero reference
    ref_fp = sorted_fp[len(sorted_fp) // 2 - 1] if len(sorted_fp) >= 2 else sorted_fp[0]
    ref_fp = max(ref_fp, 1e-6)

    floors = []
    for idx, (fp, flat) in enumerate(zip(footprints, flatness)):
        if flat < 0.04 and fp > ref_fp * 8.0:
            floors.append(idx)
    return floors


def format_size(meters: float) -> str:
    """Human-readable length in cm or m."""
    if meters < 1.0:
        return f"{meters * 100.0:.1f} cm"
    return f"{meters:.2f} m"


def format_watts(watts: float) -> str:
    """Human-readable wattage label."""
    if watts < 1.0:
        return f"{watts:.2f} W"
    if watts < 100.0:
        return f"{watts:.1f} W"
    return f"{watts:.0f} W"


def compute_exposure_stops(
    luma_samples: Sequence[float],
    target_luma: float = 0.22,
    min_ev: float = -4.0,
    max_ev: float = 4.0,
    max_p98: float = 5.0,
) -> Tuple[float, float, float]:
    """Compute recommended EV adjustment from linear scene-referred luminance samples.

    Returns (delta_ev, measured_luma, p98_luma). Filters pure-black background
    pixels when at least 15% of samples are lit, and caps boost to prevent
    severe highlight blowouts (p98 > max_p98).
    """
    finite = [max(0.0, float(v)) for v in luma_samples if math.isfinite(float(v))]
    if not finite:
        return (0.0, 0.0, 0.0)

    lit = [v for v in finite if v > 1e-4]
    working = lit if len(lit) >= max(8, int(len(finite) * 0.15)) else finite
    working.sort()
    n = len(working)
    # Robust trimmed mean (median-weighted) avoids tiny specular spikes dominating
    mid_lo = int(n * 0.2)
    mid_hi = max(mid_lo + 1, int(n * 0.85))
    measured = sum(working[mid_lo:mid_hi]) / max(1, mid_hi - mid_lo)
    p98 = working[min(n - 1, int(n * 0.98))]

    if measured <= 1e-5:
        return (max_ev, measured, p98)

    delta_ev = math.log2(max(1e-4, float(target_luma)) / measured)
    # Protect bright highlights from blowing out aggressively
    if p98 > 1e-4:
        highlight_cap_ev = math.log2(max_p98 / p98)
        delta_ev = min(delta_ev, highlight_cap_ev)

    delta_ev = max(float(min_ev), min(float(max_ev), delta_ev))
    return (round(delta_ev, 3), measured, p98)


def build_summary_text(report: SceneReport, preset_label: str) -> str:
    """Build a compact single-line summary for UI & status reporting."""
    return (
        f"{report.scale_class.title()} ({format_size(report.dominant_size)}) · "
        f"{report.shape_class.title()} · "
        f"{report.surface_profile.replace('_', ' ').title()} → "
        f"{preset_label} · Key {format_watts(report.estimated_key_watts)}"
    )


def _is_helper_object(obj: Any) -> bool:
    """Return True strictly for objects created and tagged by this add-on."""
    if obj is None:
        return True
    return bool(obj.get(TAG_HELPER, False))


def _socket_value(node: Any, names: Sequence[str], default: Any = None) -> Any:
    """Safely fetch the default_value of the first matching node input socket."""
    inputs = getattr(node, "inputs", None)
    if inputs is None:
        return default
    for name in names:
        sock = inputs.get(name)
        if sock is not None and hasattr(sock, "default_value"):
            return sock.default_value
    return default


def linear_rgb_luminance(rgb: Sequence[float]) -> float:
    """Perceptual relative luminance for a linear RGB triple."""
    return max(0.0, min(1.0, 0.2126 * float(rgb[0]) + 0.7152 * float(rgb[1]) + 0.0722 * float(rgb[2])))


def is_srgb_colorspace_name(name: str) -> bool:
    """Heuristic check for whether an image colorspace stores sRGB-encoded values."""
    low = (name or "").strip().lower()
    if not low:
        return True
    if any(tok in low for tok in ("non-color", "raw", "linear", "data", "xyz")):
        return False
    return "srgb" in low or "rec.709" in low or "rec709" in low


def _is_linked(sock: Any) -> bool:
    return sock is not None and bool(getattr(sock, "is_linked", False)) and bool(getattr(sock, "links", None))


def _upstream_socket(sock: Any) -> Any:
    if not _is_linked(sock):
        return None
    try:
        return sock.links[0].from_socket
    except Exception:
        return None


def is_supported_hero_object(
    obj_type: str,
    instance_type: str = "NONE",
    has_instance_collection: bool = False,
) -> bool:
    """Return True if an object contributes geometry to studio lighting analysis."""
    if obj_type in SUPPORTED_HERO_TYPES:
        return True
    if obj_type == "EMPTY" and instance_type == "COLLECTION" and has_instance_collection:
        return True
    return False


def aggregate_weighted_materials(
    entries: Sequence[Tuple[str, float, float, float, float, float, bool]],
) -> MaterialStats:
    """Aggregate material stats weighted by world-space surface area.

    Each entry is (name, area, metallic, roughness, transmission, luminance, is_textured).
    If all areas are zero/missing, falls back to equal weights so no data is lost.
    """
    if not entries:
        return MaterialStats()

    total_area = sum(max(0.0, float(e[1])) for e in entries)
    use_equal = total_area <= 1e-12
    weights = [1.0 if use_equal else max(0.0, float(e[1])) for e in entries]
    w_sum = sum(weights)
    if w_sum <= 1e-12:
        return MaterialStats()

    avg_m = sum(w * e[2] for w, e in zip(weights, entries)) / w_sum
    avg_r = sum(w * e[3] for w, e in zip(weights, entries)) / w_sum
    avg_t = sum(w * e[4] for w, e in zip(weights, entries)) / w_sum
    avg_l = sum(w * e[5] for w, e in zip(weights, entries)) / w_sum
    m_ratio = sum(w for w, e in zip(weights, entries) if e[2] >= 0.5) / w_sum
    g_ratio = sum(w for w, e in zip(weights, entries) if e[4] >= 0.35) / w_sum
    tex_count = sum(1 for e in entries if e[6])

    dom_entry, dom_w = max(zip(entries, weights), key=lambda pair: pair[1])
    dom_name = str(dom_entry[0])
    dom_share = dom_w / w_sum

    return MaterialStats(
        material_count=len(entries),
        avg_metallic=avg_m,
        avg_roughness=avg_r,
        avg_transmission=avg_t,
        avg_albedo_lum=_clamp01(avg_l),
        metallic_ratio=m_ratio,
        glass_ratio=g_ratio,
        textured_count=tex_count,
        total_area=total_area,
        dominant_material=dom_name,
        dominant_share=dom_share,
    )


def explain_preset_choice(
    report: SceneReport,
    chosen_preset_key: str,
    user_override: bool = False,
) -> str:
    """Produce a concise quantitative explanation for why a preset was chosen."""
    mats = report.materials
    tex_note = ""
    if mats.textured_count == 1:
        tex_note = ", 1 texture sampled"
    elif mats.textured_count > 1:
        tex_note = f", {mats.textured_count} textures sampled"

    profile = report.surface_profile
    if profile == "GLASS_REFRACTIVE":
        if mats.glass_ratio >= 0.35:
            reason = f"{round(mats.glass_ratio * 100)}% transmissive/glass surface (rough {mats.avg_roughness:.2f}{tex_note})"
        else:
            reason = f"avg transmission {mats.avg_transmission:.2f} (rough {mats.avg_roughness:.2f}{tex_note})"
    elif profile == "METALLIC_GLOSSY":
        if mats.metallic_ratio >= 0.40:
            reason = f"{round(mats.metallic_ratio * 100)}% metallic surface (rough {mats.avg_roughness:.2f}{tex_note})"
        elif mats.avg_metallic >= 0.45:
            reason = f"avg metallic {mats.avg_metallic:.2f} (rough {mats.avg_roughness:.2f}{tex_note})"
        else:
            reason = f"glossy surface (avg roughness {mats.avg_roughness:.2f}{tex_note})"
    elif profile == "DARK_SUBJECT":
        reason = f"dark albedo (lum {mats.avg_albedo_lum:.2f}{tex_note})"
    elif profile == "BRIGHT_SUBJECT":
        reason = f"bright albedo (lum {mats.avg_albedo_lum:.2f}{tex_note})"
    elif mats.material_count == 0:
        reason = "no materials assigned (balanced default)"
    elif report.shape_class == "TALL":
        reason = f"tall balanced subject (lum {mats.avg_albedo_lum:.2f}, rough {mats.avg_roughness:.2f}{tex_note})"
    else:
        reason = f"balanced surface (lum {mats.avg_albedo_lum:.2f}, rough {mats.avg_roughness:.2f}{tex_note})"

    if user_override and chosen_preset_key != report.recommended_preset:
        auto_label = PRESETS.get(report.recommended_preset, PRESETS["SOFT_PRODUCT"]).label
        return f"Manual preset (Auto suggested {auto_label}: {reason})"
    return reason


def _sample_image_rgba(
    img: Any,
    is_color: bool,
    cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]],
    max_samples: int = 4096,
) -> Optional[Tuple[float, float, float, float]]:
    """Fast 2D-grid mean RGBA sampler for a Blender Image (safe for 4K/8K maps).

    Uses 2D grid stepping (y, x) instead of a 1D linear stride to avoid aliasing
    on striped textures, decals, and atlases. For `is_color=True`, sRGB images
    are decoded to linear RGB and transparent pixels (alpha < 0.05) are skipped.
    """
    if img is None:
        return None
    key = (getattr(img, "name", str(id(img))), is_color)
    if key in cache:
        return cache[key]

    result: Optional[Tuple[float, float, float, float]] = None
    try:
        size = getattr(img, "size", (0, 0))
        w, h = int(size[0]), int(size[1])
        ch = int(getattr(img, "channels", 4))
        total_px = w * h
        if total_px <= 0 or ch <= 0:
            cache[key] = None
            return None

        # Determine if image pixels need sRGB -> linear decoding
        cs_name = ""
        cs = getattr(img, "colorspace_settings", None)
        if cs is not None:
            cs_name = str(getattr(cs, "name", ""))
        decode_srgb = is_color and is_srgb_colorspace_name(cs_name)
        is_float_buf = bool(getattr(img, "is_float", False))
        # Blender stores image.pixels as encoded sRGB for 8-bit sRGB images and linear for float/Non-Color
        if is_float_buf and not is_srgb_colorspace_name(cs_name):
            decode_srgb = False

        import array
        buf = array.array("f", [0.0]) * (total_px * ch)
        img.pixels.foreach_get(buf)

        if total_px <= max_samples:
            coords = ((x, y) for y in range(h) for x in range(w))
        else:
            # 2D R2 low-discrepancy sequence avoids aliasing on striped/checkerboard maps
            inv_phi1 = 0.7548776662466927
            inv_phi2 = 0.5698402909980532
            coords = (
                (int(((0.5 + i * inv_phi1) % 1.0) * w), int(((0.5 + i * inv_phi2) % 1.0) * h))
                for i in range(max_samples)
            )

        r_sum = g_sum = b_sum = a_sum = 0.0
        n = 0
        for x, y in coords:
            base = (y * w + x) * ch
            r = buf[base]
            g = buf[base + 1] if ch >= 2 else r
            b = buf[base + 2] if ch >= 3 else r
            a = buf[base + 3] if ch >= 4 else 1.0
            if is_color and ch >= 4 and a < 0.05:
                continue
            if decode_srgb:
                r = srgb_to_linear_channel(r)
                g = srgb_to_linear_channel(g)
                b = srgb_to_linear_channel(b)
            r_sum += max(0.0, min(1.0, r))
            g_sum += max(0.0, min(1.0, g))
            b_sum += max(0.0, min(1.0, b))
            a_sum += max(0.0, min(1.0, a))
            n += 1

        if n > 0:
            result = (r_sum / n, g_sum / n, b_sum / n, a_sum / n)
    except Exception:
        result = None

    cache[key] = result
    return result


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _eval_math_op(op: str, a: float, b: float, c: float = 0.0) -> float:
    try:
        if op == "ADD":
            return a + b
        if op == "SUBTRACT":
            return a - b
        if op == "MULTIPLY":
            return a * b
        if op == "DIVIDE":
            return a / b if abs(b) > 1e-6 else a
        if op == "MULTIPLY_ADD":
            return a * b + c
        if op == "POWER":
            return (max(0.0, a) ** b)
        if op == "SQRT":
            return math.sqrt(max(0.0, a))
        if op == "MINIMUM":
            return min(a, b)
        if op == "MAXIMUM":
            return max(a, b)
        if op == "ABSOLUTE":
            return abs(a)
        if op == "INVERSESQRT":
            return 1.0 / math.sqrt(max(1e-6, a))
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    return a


def _colorramp_mean_and_sample(node: Any, fac: Optional[float]) -> Optional[Tuple[float, float, float]]:
    cr = getattr(node, "color_ramp", None)
    if cr is None:
        return None
    elts = list(getattr(cr, "elements", []))
    if not elts:
        return None
    elts.sort(key=lambda e: float(e.position))
    if fac is not None:
        t = _clamp01(fac)
        if t <= elts[0].position:
            c = elts[0].color
            return (float(c[0]), float(c[1]), float(c[2]))
        if t >= elts[-1].position:
            c = elts[-1].color
            return (float(c[0]), float(c[1]), float(c[2]))
        for left, right in zip(elts, elts[1:]):
            if left.position <= t <= right.position:
                span = max(1e-6, right.position - left.position)
                u = (t - left.position) / span
                return (
                    float(left.color[0]) * (1.0 - u) + float(right.color[0]) * u,
                    float(left.color[1]) * (1.0 - u) + float(right.color[1]) * u,
                    float(left.color[2]) * (1.0 - u) + float(right.color[2]) * u,
                )
    # Position-weighted average across stops
    if len(elts) == 1:
        c = elts[0].color
        return (float(c[0]), float(c[1]), float(c[2]))
    r_acc = g_acc = b_acc = w_acc = 0.0
    for i, e in enumerate(elts):
        left_p = 0.0 if i == 0 else (elts[i - 1].position + e.position) * 0.5
        right_p = 1.0 if i == len(elts) - 1 else (e.position + elts[i + 1].position) * 0.5
        w = max(1e-4, right_p - left_p)
        r_acc += float(e.color[0]) * w
        g_acc += float(e.color[1]) * w
        b_acc += float(e.color[2]) * w
        w_acc += w
    return (r_acc / w_acc, g_acc / w_acc, b_acc / w_acc)


def _eval_mix_color(blend: str, fac: float, a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    t = _clamp01(fac)
    out = []
    for ca, cb in zip(a, b):
        if blend == "MULTIPLY":
            blended = ca * cb
        elif blend == "ADD":
            blended = ca + cb
        elif blend == "SCREEN":
            blended = 1.0 - (1.0 - ca) * (1.0 - cb)
        elif blend == "SUBTRACT":
            blended = ca - cb
        elif blend == "DARKEN":
            blended = min(ca, cb)
        elif blend == "LIGHTEN":
            blended = max(ca, cb)
        else:
            blended = cb
        out.append(_clamp01(ca * (1.0 - t) + blended * t))
    return (out[0], out[1], out[2])


def _get_mix_inputs(node: Any) -> Tuple[Any, Any, Any, str]:
    """Return (fac_sock, a_sock, b_sock, blend_type) for ShaderNodeMix / MixRGB."""
    blend = str(getattr(node, "blend_type", "MIX"))
    ntype = getattr(node, "type", "")
    inputs = node.inputs
    if ntype == "MIX_RGB":
        return inputs.get("Fac"), inputs.get("Color1"), inputs.get("Color2"), blend
    # Blender 3.4+/4.x/5.x ShaderNodeMix has duplicate socket names across data types
    dtype = str(getattr(node, "data_type", "FLOAT"))
    fac_sock = inputs.get("Factor")
    if dtype == "RGBA":
        # Indices 6 (A) and 7 (B) are RGBA; fallback by type match
        rgba_socks = [s for s in inputs if getattr(s, "type", "") == "RGBA"]
        if len(rgba_socks) >= 2:
            return fac_sock, rgba_socks[0], rgba_socks[1], blend
    float_socks = [s for s in inputs if getattr(s, "type", "") == "VALUE"]
    if len(float_socks) >= 3:
        return float_socks[0], float_socks[1], float_socks[2], blend
    return fac_sock, inputs.get("A"), inputs.get("B"), blend


def _eval_socket_color(
    sock: Any,
    cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]],
    state: Dict[str, Any],
    depth: int = 0,
    visited: Optional[set] = None,
) -> Tuple[float, float, float]:
    """Recursively estimate mean linear RGB color for a node input socket."""
    if sock is None:
        return (0.5, 0.5, 0.5)
    if visited is None:
        visited = set()
    if depth > 10 or not _is_linked(sock):
        val = getattr(sock, "default_value", (0.5, 0.5, 0.5))
        if isinstance(val, (int, float)):
            f = _clamp01(val)
            return (f, f, f)
        return (_clamp01(val[0]), _clamp01(val[1]), _clamp01(val[2]))

    from_sock = _upstream_socket(sock)
    if from_sock is None:
        return (0.5, 0.5, 0.5)
    node = getattr(from_sock, "node", None)
    if node is None:
        return (0.5, 0.5, 0.5)
    nid = id(node)
    if nid in visited:
        return (0.5, 0.5, 0.5)
    visited = visited | {nid}

    ntype = getattr(node, "type", "")
    if ntype == "TEX_IMAGE":
        rgba = _sample_image_rgba(getattr(node, "image", None), is_color=True, cache=cache)
        if rgba is not None:
            state["textured"] = True
            return (rgba[0], rgba[1], rgba[2])
        return (0.5, 0.5, 0.5)

    if ntype == "RGB":
        out = node.outputs[0].default_value
        return (_clamp01(out[0]), _clamp01(out[1]), _clamp01(out[2]))

    if ntype == "VALUE":
        f = _clamp01(node.outputs[0].default_value)
        return (f, f, f)

    if ntype == "VALTORGB":
        fac_sock = node.inputs.get("Fac")
        fac = _eval_socket_scalar(fac_sock, cache, state, depth + 1, visited) if _is_linked(fac_sock) else None
        col = _colorramp_mean_and_sample(node, fac)
        if col is not None:
            return col

    if ntype in ("MIX", "MIX_RGB"):
        fac_s, a_s, b_s, blend = _get_mix_inputs(node)
        fac = _eval_socket_scalar(fac_s, cache, state, depth + 1, visited) if fac_s is not None else 0.5
        ca = _eval_socket_color(a_s, cache, state, depth + 1, visited)
        cb = _eval_socket_color(b_s, cache, state, depth + 1, visited)
        return _eval_mix_color(blend, fac, ca, cb)

    if ntype == "HUE_SAT":
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        val_mult = _eval_socket_scalar(node.inputs.get("Value"), cache, state, depth + 1, visited)
        fac = _eval_socket_scalar(node.inputs.get("Fac"), cache, state, depth + 1, visited)
        mod = (_clamp01(col[0] * val_mult), _clamp01(col[1] * val_mult), _clamp01(col[2] * val_mult))
        return _eval_mix_color("MIX", fac, col, mod)

    if ntype == "BRIGHTCONTRAST":
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        bright = float(_socket_value(node, ("Bright",), 0.0))
        return (_clamp01(col[0] + bright), _clamp01(col[1] + bright), _clamp01(col[2] + bright))

    if ntype == "GAMMA":
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        g = max(0.05, float(_socket_value(node, ("Gamma",), 1.0)))
        return (_clamp01(col[0] ** g), _clamp01(col[1] ** g), _clamp01(col[2] ** g))

    if ntype == "INVERT":
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        fac = _eval_socket_scalar(node.inputs.get("Fac"), cache, state, depth + 1, visited)
        inv = (1.0 - col[0], 1.0 - col[1], 1.0 - col[2])
        return _eval_mix_color("MIX", fac, col, inv)

    if ntype in ("SEPARATE_COLOR", "SEPRGB"):
        src_col = _eval_socket_color(node.inputs.get("Color") or node.inputs.get("Image"), cache, state, depth + 1, visited)
        out_name = str(getattr(from_sock, "name", "")).lower()
        idx = 1 if out_name in ("green", "g") else 2 if out_name in ("blue", "b") else 0
        v = src_col[idx]
        return (v, v, v)

    if ntype in ("COMBINE_COLOR", "COMBRGB"):
        r = _eval_socket_scalar(node.inputs.get("Red") or node.inputs.get("R"), cache, state, depth + 1, visited)
        g = _eval_socket_scalar(node.inputs.get("Green") or node.inputs.get("G"), cache, state, depth + 1, visited)
        b = _eval_socket_scalar(node.inputs.get("Blue") or node.inputs.get("B"), cache, state, depth + 1, visited)
        return (r, g, b)

    if ntype == "TEX_CHECKER":
        c1 = _eval_socket_color(node.inputs.get("Color1"), cache, state, depth + 1, visited)
        c2 = _eval_socket_color(node.inputs.get("Color2"), cache, state, depth + 1, visited)
        return ((c1[0] + c2[0]) * 0.5, (c1[1] + c2[1]) * 0.5, (c1[2] + c2[2]) * 0.5)

    if ntype in ("TEX_NOISE", "TEX_VORONOI", "TEX_MUSGRAVE", "TEX_WAVE", "TEX_GRADIENT"):
        state["textured"] = True
        return (0.5, 0.5, 0.5)

    if ntype in ("MATH", "MAP_RANGE"):
        f = _eval_socket_scalar(sock, cache, state, depth, visited - {nid})
        return (f, f, f)

    # Generic fallback: avoid trusting an unlinked Principled BSDF default (often 0.8 white)
    return (0.5, 0.5, 0.5)


def _eval_socket_scalar(
    sock: Any,
    cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]],
    state: Dict[str, Any],
    depth: int = 0,
    visited: Optional[set] = None,
) -> float:
    """Recursively estimate mean scalar [0, 1] for Roughness/Metallic/Transmission sockets."""
    if sock is None:
        return 0.5
    if visited is None:
        visited = set()
    if depth > 10 or not _is_linked(sock):
        val = getattr(sock, "default_value", 0.5)
        if isinstance(val, (int, float)):
            return _clamp01(val)
        return linear_rgb_luminance(val)

    from_sock = _upstream_socket(sock)
    if from_sock is None:
        return 0.5
    node = getattr(from_sock, "node", None)
    if node is None:
        return 0.5
    nid = id(node)
    if nid in visited:
        return 0.5
    visited = visited | {nid}

    ntype = getattr(node, "type", "")
    if ntype == "TEX_IMAGE":
        rgba = _sample_image_rgba(getattr(node, "image", None), is_color=False, cache=cache)
        if rgba is not None:
            state["textured"] = True
            out_name = str(getattr(from_sock, "name", "")).lower()
            if out_name == "alpha":
                return rgba[3]
            return _clamp01((rgba[0] + rgba[1] + rgba[2]) / 3.0)
        return 0.5

    if ntype in ("SEPARATE_COLOR", "SEPRGB"):
        in_sock = node.inputs.get("Color") or node.inputs.get("Image")
        # Read raw linear RGB (for ORM / packed PBR maps!)
        raw_node = getattr(_upstream_socket(in_sock), "node", None)
        if raw_node is not None and getattr(raw_node, "type", "") == "TEX_IMAGE":
            rgba = _sample_image_rgba(getattr(raw_node, "image", None), is_color=False, cache=cache)
            if rgba is not None:
                state["textured"] = True
                out_name = str(getattr(from_sock, "name", "")).lower()
                if out_name in ("green", "g"):
                    return rgba[1]
                if out_name in ("blue", "b"):
                    return rgba[2]
                return rgba[0]
        src_col = _eval_socket_color(in_sock, cache, state, depth + 1, visited)
        out_name = str(getattr(from_sock, "name", "")).lower()
        return src_col[1] if out_name in ("green", "g") else src_col[2] if out_name in ("blue", "b") else src_col[0]

    if ntype == "VALUE":
        return _clamp01(node.outputs[0].default_value)

    if ntype == "RGB":
        return linear_rgb_luminance(node.outputs[0].default_value)

    if ntype == "INVERT":
        inner = _eval_socket_scalar(node.inputs.get("Color"), cache, state, depth + 1, visited)
        fac = _eval_socket_scalar(node.inputs.get("Fac"), cache, state, depth + 1, visited)
        return _clamp01(inner * (1.0 - fac) + (1.0 - inner) * fac)

    if ntype == "MAP_RANGE":
        val = _eval_socket_scalar(node.inputs.get("Value"), cache, state, depth + 1, visited)
        fmin = float(_socket_value(node, ("From Min",), 0.0))
        fmax = float(_socket_value(node, ("From Max",), 1.0))
        tmin = float(_socket_value(node, ("To Min",), 0.0))
        tmax = float(_socket_value(node, ("To Max",), 1.0))
        span = fmax - fmin
        if abs(span) < 1e-6:
            return _clamp01(tmin)
        t = (val - fmin) / span
        if bool(getattr(node, "clamp", True)):
            t = _clamp01(t)
        res = tmin + t * (tmax - tmin)
        return _clamp01(res) if bool(getattr(node, "clamp", True)) else _clamp01(res)

    if ntype == "MATH":
        op = str(getattr(node, "operation", "MULTIPLY"))
        a = _eval_socket_scalar(node.inputs[0] if len(node.inputs) > 0 else None, cache, state, depth + 1, visited)
        b = _eval_socket_scalar(node.inputs[1] if len(node.inputs) > 1 else None, cache, state, depth + 1, visited)
        c = _eval_socket_scalar(node.inputs[2] if len(node.inputs) > 2 else None, cache, state, depth + 1, visited)
        return _clamp01(_eval_math_op(op, a, b, c))

    if ntype == "VALTORGB":
        fac_sock = node.inputs.get("Fac")
        fac = _eval_socket_scalar(fac_sock, cache, state, depth + 1, visited) if _is_linked(fac_sock) else None
        col = _colorramp_mean_and_sample(node, fac)
        if col is not None:
            return _clamp01((col[0] + col[1] + col[2]) / 3.0)

    if ntype in ("MIX", "MIX_RGB"):
        fac_s, a_s, b_s, blend = _get_mix_inputs(node)
        fac = _eval_socket_scalar(fac_s, cache, state, depth + 1, visited) if fac_s is not None else 0.5
        a = _eval_socket_scalar(a_s, cache, state, depth + 1, visited)
        b = _eval_socket_scalar(b_s, cache, state, depth + 1, visited)
        col = _eval_mix_color(blend, fac, (a, a, a), (b, b, b))
        return col[0]

    if ntype in ("TEX_NOISE", "TEX_VORONOI", "TEX_MUSGRAVE", "TEX_WAVE", "TEX_GRADIENT"):
        state["textured"] = True
        return 0.5

    return 0.5


def _collect_shader_terms(
    sock: Any,
    weight: float,
    cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]],
    state: Dict[str, Any],
    terms: List[Tuple[float, float, float, float, float]],
    depth: int = 0,
    visited: Optional[set] = None,
) -> None:
    """Walk upstream from Material Output Surface socket collecting weighted BSDF terms.

    Each term is (weight, metallic, roughness, transmission, luminance).
    """
    if sock is None or weight <= 1e-3 or depth > 8 or not _is_linked(sock):
        return
    if visited is None:
        visited = set()
    from_sock = _upstream_socket(sock)
    node = getattr(from_sock, "node", None) if from_sock is not None else None
    if node is None or id(node) in visited:
        return
    visited = visited | {id(node)}
    ntype = getattr(node, "type", "")

    if ntype == "MIX_SHADER":
        fac = _eval_socket_scalar(node.inputs.get("Fac"), cache, state, depth + 1, visited)
        s1 = node.inputs[1] if len(node.inputs) > 1 else None
        s2 = node.inputs[2] if len(node.inputs) > 2 else None
        _collect_shader_terms(s1, weight * (1.0 - fac), cache, state, terms, depth + 1, visited)
        _collect_shader_terms(s2, weight * fac, cache, state, terms, depth + 1, visited)
        return

    if ntype == "ADD_SHADER":
        s1 = node.inputs[0] if len(node.inputs) > 0 else None
        s2 = node.inputs[1] if len(node.inputs) > 1 else None
        _collect_shader_terms(s1, weight * 0.5, cache, state, terms, depth + 1, visited)
        _collect_shader_terms(s2, weight * 0.5, cache, state, terms, depth + 1, visited)
        return

    if ntype == "BSDF_PRINCIPLED":
        metallic = _eval_socket_scalar(node.inputs.get("Metallic"), cache, state, depth + 1, visited)
        roughness = _eval_socket_scalar(node.inputs.get("Roughness"), cache, state, depth + 1, visited)
        trans_sock = node.inputs.get("Transmission Weight") or node.inputs.get("Transmission")
        transmission = _eval_socket_scalar(trans_sock, cache, state, depth + 1, visited) if trans_sock is not None else 0.0
        col = _eval_socket_color(node.inputs.get("Base Color"), cache, state, depth + 1, visited)
        terms.append((weight, metallic, roughness, transmission, linear_rgb_luminance(col)))
        return

    if ntype == "BSDF_GLASS":
        roughness = _eval_socket_scalar(node.inputs.get("Roughness"), cache, state, depth + 1, visited)
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        terms.append((weight, 0.0, roughness, 1.0, linear_rgb_luminance(col)))
        return

    if ntype == "BSDF_METALLIC":
        roughness = _eval_socket_scalar(node.inputs.get("Roughness"), cache, state, depth + 1, visited)
        col = _eval_socket_color(node.inputs.get("Base Color"), cache, state, depth + 1, visited)
        terms.append((weight, 1.0, roughness, 0.0, linear_rgb_luminance(col)))
        return

    if ntype == "BSDF_GLOSSY":
        roughness = _eval_socket_scalar(node.inputs.get("Roughness"), cache, state, depth + 1, visited)
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        terms.append((weight, 0.9, roughness, 0.0, linear_rgb_luminance(col)))
        return

    if ntype == "BSDF_DIFFUSE":
        roughness = _eval_socket_scalar(node.inputs.get("Roughness"), cache, state, depth + 1, visited)
        col = _eval_socket_color(node.inputs.get("Color"), cache, state, depth + 1, visited)
        terms.append((weight, 0.0, max(0.35, roughness), 0.0, linear_rgb_luminance(col)))


def _evaluate_material_props(
    mat: Any,
    img_cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]],
) -> Tuple[float, float, float, float, bool]:
    """Return (metallic, roughness, transmission, luminance, is_textured) for one Material."""
    metallic = 0.0
    roughness = 0.5
    transmission = 0.0
    lum = 0.5
    found_shader = False
    state: Dict[str, Any] = {"textured": False}

    nt = getattr(mat, "node_tree", None)
    if nt is not None and getattr(nt, "nodes", None):
        terms: List[Tuple[float, float, float, float, float]] = []
        outputs = [n for n in nt.nodes if getattr(n, "type", "") == "OUTPUT_MATERIAL"]
        outputs.sort(key=lambda n: 0 if getattr(n, "is_active_output", False) else 1)
        if outputs:
            surf_sock = outputs[0].inputs.get("Surface")
            _collect_shader_terms(surf_sock, 1.0, img_cache, state, terms)

        if not terms:
            for node in nt.nodes:
                ntype = getattr(node, "type", "")
                if ntype == "BSDF_PRINCIPLED":
                    m = _eval_socket_scalar(node.inputs.get("Metallic"), img_cache, state)
                    r = _eval_socket_scalar(node.inputs.get("Roughness"), img_cache, state)
                    ts = node.inputs.get("Transmission Weight") or node.inputs.get("Transmission")
                    t = _eval_socket_scalar(ts, img_cache, state) if ts is not None else 0.0
                    col = _eval_socket_color(node.inputs.get("Base Color"), img_cache, state)
                    terms.append((1.0, m, r, t, linear_rgb_luminance(col)))
                    break
                if ntype == "BSDF_GLASS":
                    r = _eval_socket_scalar(node.inputs.get("Roughness"), img_cache, state)
                    col = _eval_socket_color(node.inputs.get("Color"), img_cache, state)
                    terms.append((1.0, 0.0, r, 1.0, linear_rgb_luminance(col)))
                    break
                if ntype == "BSDF_METALLIC":
                    r = _eval_socket_scalar(node.inputs.get("Roughness"), img_cache, state)
                    col = _eval_socket_color(node.inputs.get("Base Color"), img_cache, state)
                    terms.append((1.0, 1.0, r, 0.0, linear_rgb_luminance(col)))
                    break

        if terms:
            found_shader = True
            total_w = sum(t[0] for t in terms)
            metallic = sum(t[0] * t[1] for t in terms) / total_w
            roughness = sum(t[0] * t[2] for t in terms) / total_w
            transmission = sum(t[0] * t[3] for t in terms) / total_w
            lum = sum(t[0] * t[4] for t in terms) / total_w

    if not found_shader:
        dc = getattr(mat, "diffuse_color", (0.5, 0.5, 0.5, 1.0))
        lum = linear_rgb_luminance(dc)
        metallic = float(getattr(mat, "metallic", 0.0))
        roughness = float(getattr(mat, "roughness", 0.5))

    return (metallic, roughness, transmission, _clamp01(lum), bool(state["textured"]))


def _slot_materials(obj: Any) -> List[Any]:
    """Return resolved Material list aligned with polygon material_index (handles object links)."""
    slots = getattr(obj, "material_slots", None)
    if slots:
        return [s.material for s in slots]
    data = getattr(obj, "data", None)
    return list(getattr(data, "materials", None) or [])


def _mesh_material_areas(mesh: Any, world_mat: Any, max_polys: int = 50000) -> Dict[int, float]:
    """Compute world-space surface area grouped by material slot index."""
    polys = getattr(mesh, "polygons", None)
    verts = getattr(mesh, "vertices", None)
    if not polys or not verts:
        return {}

    sx, sy, sz = world_mat.to_scale()
    sx, sy, sz = abs(sx), abs(sy), abs(sz)
    is_uniform = (abs(sx - sy) <= 1e-3 * max(1.0, sx)) and (abs(sy - sz) <= 1e-3 * max(1.0, sy))
    scale2 = sx * sy
    lin3 = world_mat.to_3x3()

    n_polys = len(polys)
    step = max(1, n_polys // max_polys)
    areas: Dict[int, float] = {}

    if is_uniform:
        for i in range(0, n_polys, step):
            p = polys[i]
            idx = int(p.material_index)
            areas[idx] = areas.get(idx, 0.0) + float(p.area) * scale2 * step
    else:
        for i in range(0, n_polys, step):
            p = polys[i]
            v_ids = p.vertices
            if len(v_ids) < 3:
                continue
            v0 = lin3 @ verts[v_ids[0]].co
            prev = (lin3 @ verts[v_ids[1]].co) - v0
            a = 0.0
            for j in range(2, len(v_ids)):
                cur = (lin3 @ verts[v_ids[j]].co) - v0
                a += prev.cross(cur).length * 0.5
                prev = cur
            idx = int(p.material_index)
            areas[idx] = areas.get(idx, 0.0) + a * step
    return areas


def _world_bbox_matrix(obj: Any, world_mat: Any) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Compute world-space axis-aligned bounding box of `obj` under `world_mat`."""
    corners = [world_mat @ Vector(c) for c in obj.bound_box]
    xs = [v.x for v in corners]
    ys = [v.y for v in corners]
    zs = [v.z for v in corners]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _world_bbox(obj: Any) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Compute world-space axis-aligned bounding box of an object."""
    return _world_bbox_matrix(obj, obj.matrix_world)


def _expand_hero_units(
    obj: Any,
    parent_mat: Any,
    depth: int = 0,
    visited_cols: Optional[set] = None,
) -> List[Tuple[Any, Any, bool]]:
    """Expand a hero object into (source_obj, world_matrix, is_instanced) tuples.

    Recursively expands collection instances (`EMPTY` with `instance_type == 'COLLECTION'`),
    guarding against circular collection references.
    """
    if obj is None or depth > 8 or _is_helper_object(obj):
        return []

    if obj.type in SUPPORTED_HERO_TYPES:
        return [(obj, parent_mat, depth > 0)]

    if (
        obj.type == "EMPTY"
        and getattr(obj, "instance_type", "NONE") == "COLLECTION"
        and getattr(obj, "instance_collection", None) is not None
    ):
        col = obj.instance_collection
        if visited_cols is None:
            visited_cols = set()
        if col.name in visited_cols:
            return []
        next_visited = visited_cols | {col.name}
        offset = getattr(col, "instance_offset", Vector((0.0, 0.0, 0.0)))
        base_mat = parent_mat @ Matrix.Translation(-Vector(offset))

        units: List[Tuple[Any, Any, bool]] = []
        for child in col.objects:
            if _is_helper_object(child) or getattr(child, "hide_render", False):
                continue
            child_mat = base_mat @ child.matrix_world
            units.extend(_expand_hero_units(child, child_mat, depth + 1, next_visited))
        return units

    return []


def _bbox_for_unit(
    obj: Any,
    world_mat: Any,
    depsgraph: Any,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Accurate world bbox for meshes, curves, text, surfaces, and instanced objects."""
    if obj.type == "MESH" or depsgraph is None:
        return _world_bbox_matrix(obj, world_mat)

    eval_obj = None
    mesh = None
    try:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        if mesh is not None and len(mesh.vertices) > 0:
            xs = []
            ys = []
            zs = []
            step = max(1, len(mesh.vertices) // 2000)
            for i in range(0, len(mesh.vertices), step):
                p = world_mat @ mesh.vertices[i].co
                xs.append(p.x)
                ys.append(p.y)
                zs.append(p.z)
            return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    finally:
        if eval_obj is not None and mesh is not None:
            try:
                eval_obj.to_mesh_clear()
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    return _world_bbox_matrix(obj, world_mat)


def _analyze_materials(
    units: Sequence[Tuple[Any, Any, bool]],
    depsgraph: Any = None,
) -> MaterialStats:
    """Analyze hero materials weighted by real world-space surface area."""
    img_cache: Dict[Tuple[str, bool], Optional[Tuple[float, float, float, float]]] = {}
    mat_area: Dict[str, float] = {}
    mat_refs: Dict[str, Any] = {}

    for obj, world_mat, _ in units:
        mats = _slot_materials(obj)
        if not mats:
            continue

        areas_by_idx: Dict[int, float] = {}
        eval_obj = None
        temp_mesh = None
        try:
            if depsgraph is not None:
                eval_obj = obj.evaluated_get(depsgraph)
                if obj.type == "MESH" and not getattr(eval_obj, "modifiers", None):
                    areas_by_idx = _mesh_material_areas(eval_obj.data, world_mat)
                else:
                    temp_mesh = eval_obj.to_mesh()
                    if temp_mesh is not None:
                        areas_by_idx = _mesh_material_areas(temp_mesh, world_mat)
            elif obj.type == "MESH":
                areas_by_idx = _mesh_material_areas(obj.data, world_mat)
        except Exception:
            areas_by_idx = {}
        finally:
            if eval_obj is not None and temp_mesh is not None:
                try:
                    eval_obj.to_mesh_clear()
                except Exception as _exc:
                    logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)

        if areas_by_idx:
            for idx, area in areas_by_idx.items():
                mat = mats[idx] if 0 <= idx < len(mats) else mats[0]
                if mat is None:
                    continue
                mat_area[mat.name] = mat_area.get(mat.name, 0.0) + max(0.0, area)
                mat_refs[mat.name] = mat
        else:
            # Degenerate geometry fallback: spread bbox surface area across assigned materials
            bb_min, bb_max = _world_bbox_matrix(obj, world_mat)
            dx = max(0.001, bb_max[0] - bb_min[0])
            dy = max(0.001, bb_max[1] - bb_min[1])
            dz = max(0.001, bb_max[2] - bb_min[2])
            approx = 2.0 * (dx * dy + dy * dz + dx * dz)
            valid = [m for m in mats if m is not None]
            if valid:
                share = approx / len(valid)
                for mat in valid:
                    mat_area[mat.name] = mat_area.get(mat.name, 0.0) + share
                    mat_refs[mat.name] = mat

    if not mat_refs:
        return MaterialStats()

    entries: List[Tuple[str, float, float, float, float, float, bool]] = []
    for name, mat in mat_refs.items():
        metallic, roughness, transmission, lum, is_tex = _evaluate_material_props(mat, img_cache)
        entries.append((name, mat_area.get(name, 0.0), metallic, roughness, transmission, lum, is_tex))

    return aggregate_weighted_materials(entries)


def _get_view_forward_xy(context: Any, center: Sequence[float]) -> Tuple[Tuple[float, float], bool]:
    """Fallback forward vector from the active 3D viewport when no camera exists."""
    region_3d = getattr(context, "region_data", None)
    if region_3d is not None and hasattr(region_3d, "view_matrix"):
        try:
            view_inv = region_3d.view_matrix.inverted()
            cam_pos = view_inv.translation
            fwd = normalize_xy(center[0] - cam_pos.x, center[1] - cam_pos.y)
            return fwd, True
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    return (0.0, 1.0), False


def analyze_scene(context: Any, use_selected: bool = True) -> SceneReport:
    """Analyze the current Blender scene and return a complete SceneReport."""
    scene = context.scene
    report = SceneReport()

    # Count non-rig existing lights
    report.existing_light_count = sum(
        1 for o in scene.objects if o.type == "LIGHT" and not _is_helper_object(o)
    )

    # Gather hero candidates (meshes, curves, text, surfaces, metaballs, collection instances)
    def _is_hero_candidate(o: Any) -> bool:
        return not _is_helper_object(o) and is_supported_hero_object(
            o.type,
            getattr(o, "instance_type", "NONE"),
            getattr(o, "instance_collection", None) is not None,
        )

    selected_heroes = []
    if use_selected:
        selected_heroes = [o for o in getattr(context, "selected_objects", []) if _is_hero_candidate(o)]

    if selected_heroes:
        top_candidates = selected_heroes
        report.used_selection = True
    else:
        top_candidates = [
            o for o in scene.objects if _is_hero_candidate(o) and not o.hide_render
        ]
        if not top_candidates:
            top_candidates = [o for o in scene.objects if _is_hero_candidate(o)]

    depsgraph = None
    try:
        depsgraph = context.evaluated_depsgraph_get()
    except Exception:
        depsgraph = None

    # Expand collection instances while preserving top-level grouping for floor detection
    expanded_groups: List[Tuple[Any, List[Tuple[Any, Any, bool]], Tuple[Tuple[float, float, float], Tuple[float, float, float]]]] = []
    for cand in top_candidates:
        units = _expand_hero_units(cand, cand.matrix_world)
        if not units:
            continue
        uboxes = [_bbox_for_unit(u[0], u[1], depsgraph) for u in units]
        grp_min = (
            min(b[0][0] for b in uboxes),
            min(b[0][1] for b in uboxes),
            min(b[0][2] for b in uboxes),
        )
        grp_max = (
            max(b[1][0] for b in uboxes),
            max(b[1][1] for b in uboxes),
            max(b[1][2] for b in uboxes),
        )
        expanded_groups.append((cand, units, (grp_min, grp_max)))

    if not expanded_groups:
        report.used_fallback = True
        report.bbox_min = (-0.5, -0.5, 0.0)
        report.bbox_max = (0.5, 0.5, 1.0)
        report.center = (0.0, 0.0, 0.5)
        report.dimensions = (1.0, 1.0, 1.0)
        report.radius = 0.866
        report.dominant_size = 1.0
    else:
        boxes = [g[2] for g in expanded_groups]
        floor_idxs = set(detect_floor_indices(boxes)) if not report.used_selection else set()
        if floor_idxs:
            report.has_floor = True
            report.floor_z = max(boxes[i][1][2] for i in floor_idxs)
            hero_groups = [g for i, g in enumerate(expanded_groups) if i not in floor_idxs]
        else:
            hero_groups = expanded_groups

        if not hero_groups:
            hero_groups = expanded_groups

        hero_objs = [g[0] for g in hero_groups]
        hero_boxes = [g[2] for g in hero_groups]
        all_units: List[Tuple[Any, Any, bool]] = []
        for g in hero_groups:
            all_units.extend(g[1])

        min_x = min(b[0][0] for b in hero_boxes)
        min_y = min(b[0][1] for b in hero_boxes)
        min_z = min(b[0][2] for b in hero_boxes)
        max_x = max(b[1][0] for b in hero_boxes)
        max_y = max(b[1][1] for b in hero_boxes)
        max_z = max(b[1][2] for b in hero_boxes)

        dx = max(0.01, max_x - min_x)
        dy = max(0.01, max_y - min_y)
        dz = max(0.01, max_z - min_z)

        report.subject_count = len(hero_objs)
        report.subject_names = [o.name for o in hero_objs[:6]]
        report.instanced_count = sum(1 for u in all_units if u[2])
        report.non_mesh_count = sum(1 for u in all_units if u[0].type != "MESH")
        report.bbox_min = (min_x, min_y, min_z)
        report.bbox_max = (max_x, max_y, max_z)
        report.center = ((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5)
        report.dimensions = (dx, dy, dz)
        report.radius = max(0.05, math.sqrt(dx * dx + dy * dy + dz * dz) * 0.5)
        report.dominant_size = max(dx, dy, dz)
        report.materials = _analyze_materials(all_units, depsgraph=depsgraph)

    # Camera / framing direction
    cam = getattr(scene, "camera", None)
    if cam is not None and cam.type == "CAMERA":
        cpos = cam.matrix_world.translation
        report.has_camera = True
        report.camera_location = (float(cpos.x), float(cpos.y), float(cpos.z))
        vec = Vector(report.center) - cpos
        report.camera_distance = max(0.1, float(vec.length))
        report.forward_xy = normalize_xy(vec.x, vec.y)
        horiz = max(1e-5, math.hypot(vec.x, vec.y))
        report.camera_elevation_deg = math.degrees(math.atan2(cpos.z - report.center[2], horiz))
        report.camera_focal_length = float(getattr(cam.data, "lens", 50.0))
    else:
        fwd, _ = _get_view_forward_xy(context, report.center)
        report.forward_xy = fwd

    report.scale_class = classify_scale(report.dominant_size)
    report.shape_class = classify_shape(report.dimensions)
    report.surface_profile = classify_surface(report.materials)
    rec_preset, comp = recommend_preset_and_exposure(
        report.surface_profile,
        report.shape_class,
        report.scale_class,
        report.materials.avg_albedo_lum,
    )
    report.recommended_preset = rec_preset
    preset_spec = PRESETS[rec_preset]
    report.recommended_hdri = preset_spec.hdri_file
    report.preset_reason = explain_preset_choice(report, rec_preset, user_override=False)
    report.exposure_comp = comp

    key_spec = adjust_light_for_scene(preset_spec.lights[0], report, 0.0)
    key_dist = max(0.15, report.radius * key_spec.distance_mult)
    report.estimated_key_watts = compute_light_power(key_spec.irradiance, key_dist, comp, 1.0)
    report.summary_text = build_summary_text(report, preset_spec.label)
    return report


def analyze_individual_products(
    context: Any,
    use_selected: bool = True,
) -> Tuple[SceneReport, List[Tuple[Any, SceneReport]]]:
    """Analyze each hero product individually while sharing one scene-wide `forward_xy` key axis.

    Returns `(combined_report, [(product_obj, product_report), ...])`.
    Floor objects (detected by `detect_floor_indices`) are excluded when not using selection.
    Every per-product `SceneReport` gets its own bounding box, center, radius, and
    material stats, while sharing the camera/viewport `forward_xy` so all products
    have the exact same key side.
    """
    combined = analyze_scene(context, use_selected=use_selected)
    scene = context.scene

    def _is_hero_candidate(o: Any) -> bool:
        return not _is_helper_object(o) and is_supported_hero_object(
            o.type,
            getattr(o, "instance_type", "NONE"),
            getattr(o, "instance_collection", None) is not None,
        )

    selected_heroes = []
    if use_selected:
        selected_heroes = [o for o in getattr(context, "selected_objects", []) if _is_hero_candidate(o)]

    if selected_heroes:
        top_candidates = selected_heroes
        used_selection = True
    else:
        top_candidates = [o for o in scene.objects if _is_hero_candidate(o) and not o.hide_render]
        if not top_candidates:
            top_candidates = [o for o in scene.objects if _is_hero_candidate(o)]
        used_selection = False

    depsgraph = None
    try:
        depsgraph = context.evaluated_depsgraph_get()
    except Exception:
        depsgraph = None

    expanded_groups = []
    for cand in top_candidates:
        units = _expand_hero_units(cand, cand.matrix_world)
        if not units:
            continue
        uboxes = [_bbox_for_unit(u[0], u[1], depsgraph) for u in units]
        grp_min = (
            min(b[0][0] for b in uboxes),
            min(b[0][1] for b in uboxes),
            min(b[0][2] for b in uboxes),
        )
        grp_max = (
            max(b[1][0] for b in uboxes),
            max(b[1][1] for b in uboxes),
            max(b[1][2] for b in uboxes),
        )
        expanded_groups.append((cand, units, (grp_min, grp_max)))

    if not expanded_groups:
        return combined, []

    boxes = [g[2] for g in expanded_groups]
    floor_idxs = set(detect_floor_indices(boxes)) if not used_selection else set()
    hero_groups = [g for i, g in enumerate(expanded_groups) if i not in floor_idxs] or expanded_groups

    results: List[Tuple[Any, SceneReport]] = []
    for obj, units, (grp_min, grp_max) in hero_groups:
        dx = max(0.01, grp_max[0] - grp_min[0])
        dy = max(0.01, grp_max[1] - grp_min[1])
        dz = max(0.01, grp_max[2] - grp_min[2])
        center = (
            (grp_min[0] + grp_max[0]) * 0.5,
            (grp_min[1] + grp_max[1]) * 0.5,
            (grp_min[2] + grp_max[2]) * 0.5,
        )
        radius = max(0.05, math.sqrt(dx * dx + dy * dy + dz * dz) * 0.5)
        dom_size = max(dx, dy, dz)

        prod_report = SceneReport(
            subject_count=1,
            subject_names=[obj.name],
            instanced_count=sum(1 for u in units if u[2]),
            non_mesh_count=sum(1 for u in units if u[0].type != "MESH"),
            used_fallback=False,
            used_selection=used_selection,
            bbox_min=grp_min,
            bbox_max=grp_max,
            center=center,
            dimensions=(dx, dy, dz),
            radius=radius,
            dominant_size=dom_size,
            materials=_analyze_materials(units, depsgraph=depsgraph),
            has_camera=combined.has_camera,
            camera_location=combined.camera_location,
            camera_distance=combined.camera_distance,
            camera_focal_length=combined.camera_focal_length,
            camera_elevation_deg=combined.camera_elevation_deg,
            forward_xy=combined.forward_xy,  # SHARED key side across all products
            has_floor=combined.has_floor,
            floor_z=combined.floor_z,
            existing_light_count=combined.existing_light_count,
        )
        prod_report.scale_class = classify_scale(prod_report.dominant_size)
        prod_report.shape_class = classify_shape(prod_report.dimensions)
        prod_report.surface_profile = classify_surface(prod_report.materials)
        rec_preset, comp = recommend_preset_and_exposure(
            prod_report.surface_profile,
            prod_report.shape_class,
            prod_report.scale_class,
            prod_report.materials.avg_albedo_lum,
        )
        prod_report.recommended_preset = rec_preset
        prod_report.recommended_hdri = PRESETS[rec_preset].hdri_file
        prod_report.preset_reason = explain_preset_choice(prod_report, rec_preset, user_override=False)
        prod_report.exposure_comp = comp
        results.append((obj, prod_report))

    return combined, results


def _store_report(
    props: Any,
    report: SceneReport,
    preset: PresetSpec,
    hdri_used: str = "",
    user_override: bool = False,
) -> None:
    props.has_analysis = True
    props.last_preset_key = preset.key
    props.last_preset_label = preset.label
    props.last_hdri_used = hdri_used or report.recommended_hdri
    extra_parts = [f"{report.subject_count} obj"]
    if report.instanced_count > 0:
        extra_parts.append(f"{report.instanced_count} inst")
    if report.non_mesh_count > 0:
        extra_parts.append(f"{report.non_mesh_count} non-mesh")
    props.last_scale_info = (
        f"{report.scale_class.title()} · {format_size(report.dominant_size)} "
        f"({report.shape_class.title()}, {', '.join(extra_parts)})"
    )
    if report.used_fallback:
        props.last_scale_info = "Default Studio Scale (no geometry found)"
    mats = report.materials
    if mats.material_count > 0:
        tex_tag = f" · {mats.textured_count} tex" if mats.textured_count > 0 else ""
        dom_tag = (
            f" · {mats.dominant_material} {round(mats.dominant_share * 100)}%"
            if mats.dominant_material and mats.material_count > 1
            else ""
        )
        props.last_surface_info = (
            f"{report.surface_profile.replace('_', ' ').title()} "
            f"(Metal {mats.avg_metallic:.2f} · Rough {mats.avg_roughness:.2f} · Lum {mats.avg_albedo_lum:.2f}{tex_tag}{dom_tag})"
        )
    else:
        props.last_surface_info = "Balanced (no materials)"
    props.last_reason = explain_preset_choice(report, preset.key, user_override=user_override)
    if report.has_camera:
        props.last_camera_info = (
            f"Active Camera ({report.camera_focal_length:.0f} mm · {report.camera_elevation_deg:.0f}° elev)"
        )
    else:
        props.last_camera_info = "No camera (using viewport/front axis)"
    props.last_key_watts = report.estimated_key_watts
    props.last_summary = f"{report.summary_text} [{props.last_reason}]"

# ---------------------------------------------------------------------------
# Module: studio_lighting/world.py
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)





def find_builtin_hdri_dir() -> Optional[str]:
    """Locate Blender's bundled studio HDRI directory if available."""
    try:
        res = bpy.utils.system_resource("DATAFILES")
        if res:
            candidate = os.path.join(res, "studiolights", "world")
            if os.path.isdir(candidate):
                return candidate
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    return None


def resolve_builtin_hdri_path(filename: str) -> Optional[str]:
    """Return absolute path to a built-in Blender world HDRI, or None."""
    hdri_dir = find_builtin_hdri_dir()
    if not hdri_dir:
        return None
    full = os.path.join(hdri_dir, filename)
    if os.path.isfile(full):
        return full
    fallback = os.path.join(hdri_dir, "studio.exr")
    if os.path.isfile(fallback):
        return fallback
    return None

def _enable_world_nodes(world: Any) -> Any:
    """Safely enable nodes on a World (compatible with Blender 3.x-6.x)."""
    nt = getattr(world, "node_tree", None)
    if nt is None and hasattr(world, "use_nodes"):
        try:
            world.use_nodes = True
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        nt = getattr(world, "node_tree", None)
    return nt


def _load_hdri_image(filepath: str) -> Optional[Any]:
    if not filepath or not os.path.isfile(filepath):
        return None
    norm = os.path.abspath(filepath)
    for img in bpy.data.images:
        if getattr(img, "filepath", "") and os.path.abspath(bpy.path.abspath(img.filepath)) == norm:
            return img
    try:
        img = bpy.data.images.load(norm, check_existing=True)
        return img
    except Exception:
        return None


def _build_world_shader(
    scene: Any,
    props: Any,
    preset: PresetSpec,
    report: SceneReport,
) -> Tuple[str, Optional[str]]:
    """Create or update the managed studio World shader.

    Returns (source_description, optional_warning).
    """
    warning = None
    world = _get_rig_world(scene)
    if world is None:
        world = bpy.data.worlds.new(WORLD_NAME)
        props.rig_world = world
    world[TAG_HELPER] = True

    nt = _enable_world_nodes(world)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (700, 0)

    mode = props.hdri_mode
    strength = preset.hdri_strength * props.hdri_strength_mult
    total_rot_deg = preset.hdri_rotation_offset + props.hdri_rotation
    use_bg_override = props.use_camera_bg_override
    bg_color = tuple(props.camera_bg_color) if props.camera_bg_color_manual else preset.camera_bg_color
    source_desc = "Solid"

    if mode == "NONE":
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.location = (380, 0)
        bg.inputs["Color"].default_value = (*bg_color, 1.0)
        bg.inputs["Strength"].default_value = 1.0
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        scene.world = world
        return "None (Lights Only)", None

    # Resolve image path if using file-based HDRI
    img = None
    if mode == "AUTO":
        path = resolve_builtin_hdri_path(preset.hdri_file)
        if path:
            img = _load_hdri_image(path)
            source_desc = os.path.basename(path)
        else:
            mode = "PROCEDURAL"
            warning = "Built-in HDRI not found; using procedural studio dome."
    elif mode == "BUILTIN":
        path = resolve_builtin_hdri_path(props.builtin_hdri)
        if path:
            img = _load_hdri_image(path)
            source_desc = os.path.basename(path)
        else:
            mode = "PROCEDURAL"
            warning = f"{props.builtin_hdri} not found; using procedural studio dome."
    elif mode == "CUSTOM":
        resolved = bpy.path.abspath(props.custom_hdri_path) if props.custom_hdri_path else ""
        if resolved and os.path.isfile(resolved):
            img = _load_hdri_image(resolved)
            source_desc = os.path.basename(resolved)
        else:
            mode = "PROCEDURAL"
            warning = "Custom HDRI path missing or invalid; using procedural studio dome."

    env_bg = nt.nodes.new("ShaderNodeBackground")
    env_bg.name = "SL_Env_Background"
    env_bg.location = (220, 120)
    env_bg.inputs["Strength"].default_value = strength
    # Persist exact base HDRI values on the world so live sliders stay locked to
    # the built rig even if the user changes the Preset dropdown without rebuilding.
    world["sl_preset_key"] = preset.key
    world["sl_base_hdri_strength"] = float(preset.hdri_strength)
    world["sl_base_hdri_rot"] = float(preset.hdri_rotation_offset)

    if mode == "PROCEDURAL" or img is None:
        source_desc = "Procedural Dome"
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-820, 120)

        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.name = "SL_Mapping"
        mapping.location = (-620, 120)
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(total_rot_deg))
        nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        sep.location = (-420, 120)
        nt.links.new(mapping.outputs["Vector"], sep.inputs["Vector"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.location = (-200, 180)
        elts = ramp.color_ramp.elements
        elts[0].position = 0.0
        elts[0].color = (0.03, 0.032, 0.038, 1.0)
        elts[1].position = 0.85
        elts[1].color = (0.38, 0.42, 0.50, 1.0)
        mid = ramp.color_ramp.elements.new(0.48)
        mid.color = (0.20, 0.21, 0.23, 1.0)
        # Map Z from [-1, 1] -> [0, 1]
        z_map = nt.nodes.new("ShaderNodeMapRange")
        z_map.location = (-320, 220)
        z_map.inputs["From Min"].default_value = -0.35
        z_map.inputs["From Max"].default_value = 1.0
        nt.links.new(sep.outputs["Z"], z_map.inputs["Value"])
        nt.links.new(z_map.outputs["Result"], ramp.inputs["Fac"])

        # Add a soft studio key lobe oriented opposite camera-right
        norm_vec = nt.nodes.new("ShaderNodeVectorMath")
        norm_vec.operation = "NORMALIZE"
        norm_vec.location = (-420, -40)
        nt.links.new(mapping.outputs["Vector"], norm_vec.inputs[0])

        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.location = (-220, -40)
        key_dir = compute_light_position((0, 0, 0), report.forward_xy, 45.0, 35.0, 1.0)
        dot.inputs[1].default_value = key_dir
        nt.links.new(norm_vec.outputs["Vector"], dot.inputs[0])

        lobe_range = nt.nodes.new("ShaderNodeMapRange")
        lobe_range.interpolation_type = "SMOOTHSTEP"
        lobe_range.location = (-40, -40)
        lobe_range.inputs["From Min"].default_value = 0.55
        lobe_range.inputs["From Max"].default_value = 0.96
        lobe_range.inputs["To Min"].default_value = 0.0
        lobe_range.inputs["To Max"].default_value = 3.2
        nt.links.new(dot.outputs["Value"], lobe_range.inputs["Value"])

        lobe_col = nt.nodes.new("ShaderNodeMix")
        lobe_col.data_type = "RGBA"
        lobe_col.blend_type = "ADD"
        lobe_col.location = (60, 120)
        lobe_col.inputs["B"].default_value = (*kelvin_to_linear_rgb(5600.0), 1.0)
        nt.links.new(lobe_range.outputs["Result"], lobe_col.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], lobe_col.inputs["A"])
        nt.links.new(lobe_col.outputs["Result"], env_bg.inputs["Color"])
    else:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-740, 120)

        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.name = "SL_Mapping"
        mapping.location = (-540, 120)
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(total_rot_deg))
        nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

        env_tex = nt.nodes.new("ShaderNodeTexEnvironment")
        env_tex.name = "SL_Env_Texture"
        env_tex.location = (-280, 120)
        env_tex.image = img
        nt.links.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.name = "SL_HSV"
        hsv.location = (-20, 120)
        hsv.inputs["Saturation"].default_value = preset.hdri_saturation
        nt.links.new(env_tex.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], env_bg.inputs["Color"])

    if use_bg_override:
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (200, 320)

        cam_bg = nt.nodes.new("ShaderNodeBackground")
        cam_bg.name = "SL_Camera_Background"
        cam_bg.location = (220, -100)
        cam_bg.inputs["Color"].default_value = (*bg_color, 1.0)
        cam_bg.inputs["Strength"].default_value = 1.0

        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.name = "SL_Cam_Mix"
        mix.location = (470, 60)
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(env_bg.outputs["Background"], mix.inputs[1])
        nt.links.new(cam_bg.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(env_bg.outputs["Background"], out.inputs["Surface"])

    scene.world = world
    return source_desc, warning


def _save_original_world(scene: Any, props: Any) -> None:
    """Persist a live reference to the scene's original world across .blend reloads."""
    if props.has_saved_world:
        return
    props.has_saved_world = True
    cur = scene.world
    if cur is not None and not cur.get(TAG_HELPER, False):
        props.previous_world = cur
        props.previous_world_name = cur.name
        props.previous_world_had_fake_user = bool(getattr(cur, "use_fake_user", False))
        # Ensure Blender never garbage-collects the original world on save/reload
        if hasattr(cur, "use_fake_user"):
            cur.use_fake_user = True
    else:
        props.previous_world = None
        props.previous_world_name = ""
        props.previous_world_had_fake_user = False


def _restore_original_world(scene: Any, props: Any) -> bool:
    """Restore this scene's saved original world and clean up its managed studio world."""
    if not props.has_saved_world:
        return False

    orig = props.previous_world
    if orig is None and props.previous_world_name:
        orig = bpy.data.worlds.get(props.previous_world_name)

    managed_world = _get_rig_world(scene)
    # Release PointerProperty reference FIRST so Blender decrements managed_world.users to 0!
    props.rig_world = None
    if scene.world is not None and (scene.world == managed_world or scene.world.get(TAG_HELPER, False)):
        scene.world = orig
    elif orig is not None and scene.world is None:
        scene.world = orig

    if orig is not None and hasattr(orig, "use_fake_user"):
        orig.use_fake_user = bool(props.previous_world_had_fake_user)

    if managed_world is not None and managed_world.users == 0:
        bpy.data.worlds.remove(managed_world)

    props.previous_world = None
    props.previous_world_name = ""
    props.previous_world_had_fake_user = False
    props.has_saved_world = False
    return True


def _save_original_color_mgmt(scene: Any, props: Any) -> None:
    """Save original view_settings once before modifying color management."""
    if props.has_saved_color_mgmt:
        return
    vs = getattr(scene, "view_settings", None)
    if vs is None:
        return
    props.has_saved_color_mgmt = True
    props.previous_view_transform = str(getattr(vs, "view_transform", ""))
    props.previous_look = str(getattr(vs, "look", "None"))
    props.previous_exposure = float(getattr(vs, "exposure", 0.0))


def _restore_original_color_mgmt(scene: Any, props: Any) -> None:
    """Restore original view_settings saved prior to Studio Light setup."""
    if not props.has_saved_color_mgmt:
        return
    vs = getattr(scene, "view_settings", None)
    if vs is not None:
        if props.previous_view_transform:
            try:
                vs.view_transform = props.previous_view_transform
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        if props.previous_look:
            try:
                vs.look = props.previous_look
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        try:
            vs.exposure = float(props.previous_exposure)
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    props.previous_view_transform = ""
    props.previous_look = ""
    props.previous_exposure = 0.0
    props.has_saved_color_mgmt = False


def _configure_color_management(scene: Any, preset: PresetSpec) -> Tuple[str, str]:
    """Configure AgX (or Filmic fallback) and a matching contrast look via direct assignment.

    Blender's OCIO view_transform and look enums are dynamic — bl_rna.properties[...].enum_items
    only reports ['NONE'] statically, so candidates must be tested via assignment.
    """
    vs = getattr(scene, "view_settings", None)
    if vs is None:
        return ("", "")

    applied_vt = str(getattr(vs, "view_transform", ""))
    for candidate in ("AgX", "Filmic"):
        try:
            vs.view_transform = candidate
            applied_vt = candidate
            break
        except (TypeError, ValueError):
            continue

    # Build combined look fallback list matching the active view transform
    look_candidates = list(preset.agx_look_preference)
    if applied_vt == "Filmic":
        for lk in ("Medium High Contrast", "High Contrast", "None"):
            if lk not in look_candidates:
                look_candidates.append(lk)
    else:
        for lk in ("AgX - Base Contrast", "None"):
            if lk not in look_candidates:
                look_candidates.append(lk)

    applied_look = str(getattr(vs, "look", "None"))
    for candidate in look_candidates:
        try:
            vs.look = candidate
            applied_look = candidate
            break
        except (TypeError, ValueError):
            continue

    try:
        vs.exposure = float(preset.exposure)
    except (TypeError, ValueError) as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)

    return (applied_vt, applied_look)

# ---------------------------------------------------------------------------
# Module: studio_lighting/rig.py
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)




def compute_auto_camera_pose(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    angle: str = "THREE_QUARTER",
    lens_mm: float = 85.0,
    sensor_width_mm: float = 36.0,
    aspect_ratio: float = 16.0 / 9.0,
    margin: float = 1.22,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], float]:
    """Compute a camera position that fits the given AABB cleanly in frame.

    Returns (cam_location, target_center, distance).
    Uses exact projected extents of all 8 bounding-box corners onto the
    camera's right, up, and view axes so tall, wide, and compact subjects
    all fit inside the frame with the requested margin.
    """
    az_deg, el_deg = CAMERA_ANGLE_SPECS.get(angle, CAMERA_ANGLE_SPECS["THREE_QUARTER"])
    az = math.radians(az_deg)
    el = math.radians(el_deg)

    cx = (float(bbox_min[0]) + float(bbox_max[0])) * 0.5
    cy = (float(bbox_min[1]) + float(bbox_max[1])) * 0.5
    cz = (float(bbox_min[2]) + float(bbox_max[2])) * 0.5

    # Direction vector from target toward camera (FRONT sits on -Y looking toward +Y)
    cos_el = math.cos(el)
    dir_x = math.sin(az) * cos_el
    dir_y = -math.cos(az) * cos_el
    dir_z = math.sin(el)

    # Forward axis points from camera -> target
    fx, fy, fz = -dir_x, -dir_y, -dir_z

    # Right = forward x world_up(0, 0, 1) = (fy, -fx, 0)
    rx, ry = fy, -fx
    rlen = math.hypot(rx, ry)
    if rlen < 1e-6:
        rx, ry, rz = 1.0, 0.0, 0.0
    else:
        rx, ry, rz = rx / rlen, ry / rlen, 0.0

    # Up = right x forward
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx

    # Project all 8 AABB corners relative to center
    xs = (float(bbox_min[0]), float(bbox_max[0]))
    ys = (float(bbox_min[1]), float(bbox_max[1]))
    zs = (float(bbox_min[2]), float(bbox_max[2]))
    half_w = 0.0
    half_h = 0.0
    half_d = 0.0
    for x in xs:
        for y in ys:
            for z in zs:
                px, py, pz = x - cx, y - cy, z - cz
                proj_r = abs(px * rx + py * ry + pz * rz)
                proj_u = abs(px * ux + py * uy + pz * uz)
                proj_f = px * dir_x + py * dir_y + pz * dir_z  # toward camera
                half_w = max(half_w, proj_r)
                half_h = max(half_h, proj_u)
                half_d = max(half_d, proj_f)

    half_w = max(0.005, half_w) * max(1.0, float(margin))
    half_h = max(0.005, half_h) * max(1.0, float(margin))

    lens = max(10.0, float(lens_mm))
    sensor_w = max(10.0, float(sensor_width_mm))
    aspect = max(0.25, float(aspect_ratio))
    sensor_h = sensor_w / aspect

    tan_hfov = (sensor_w * 0.5) / lens
    tan_vfov = (sensor_h * 0.5) / lens

    dist_w = half_w / max(1e-4, tan_hfov)
    dist_h = half_h / max(1e-4, tan_vfov)
    distance = max(dist_w, dist_h) + half_d
    distance = max(0.05, distance)

    cam_loc = (cx + dir_x * distance, cy + dir_y * distance, cz + dir_z * distance)
    return (cam_loc, (cx, cy, cz), distance)


def _save_original_camera(scene: Any, props: Any) -> None:
    """Save the user's original active camera once before creating StudioLight_Camera."""
    if props.has_saved_camera:
        return
    props.has_saved_camera = True
    cur = getattr(scene, "camera", None)
    if cur is not None and not cur.get(TAG_HELPER, False):
        props.previous_camera = cur
    else:
        props.previous_camera = None


def _restore_original_camera(scene: Any, props: Any) -> None:
    """Restore this scene's original active camera and clean up its managed camera datablock."""
    rig_cam = _get_rig_camera(scene)
    rig_cam_data = getattr(rig_cam, "data", None) if rig_cam is not None else None
    props.rig_camera = None
    if props.has_saved_camera:
        cur = getattr(scene, "camera", None)
        if cur is None or (cur == rig_cam) or bool(cur.get(TAG_HELPER, False)):
            prev = props.previous_camera
            if prev is not None and prev.name in bpy.data.objects:
                scene.camera = prev
            else:
                scene.camera = None
        props.previous_camera = None
        props.has_saved_camera = False

    if rig_cam_data is not None and getattr(rig_cam_data, "users", 1) == 0:
        bpy.data.cameras.remove(rig_cam_data)


def _create_or_update_auto_camera(context: Any, scene: Any, props: Any, report: SceneReport) -> Any:
    """Create or reposition this scene's managed StudioLight_Camera inside its rig collection."""
    _save_original_camera(scene, props)
    col = _get_or_create_rig_collection(scene)

    render = scene.render
    res_x = max(1.0, float(render.resolution_x))
    res_y = max(1.0, float(render.resolution_y))
    asp_x = float(getattr(render, "pixel_aspect_x", 1.0))
    asp_y = float(getattr(render, "pixel_aspect_y", 1.0))
    aspect = (res_x * asp_x) / max(1.0, res_y * asp_y)

    cam_obj = _get_rig_camera(scene)
    if cam_obj is None or cam_obj.type != "CAMERA":
        cam_data = bpy.data.cameras.new(CAMERA_NAME)
        cam_obj = bpy.data.objects.new(CAMERA_NAME, cam_data)
        cam_obj[TAG_HELPER] = True
        cam_obj[TAG_ROLE] = "CAMERA"
        col.objects.link(cam_obj)
    elif cam_obj.name not in col.objects:
        col.objects.link(cam_obj)
    props.rig_camera = cam_obj

    cam_data = cam_obj.data
    cam_data.lens = float(props.camera_lens_mm)
    sensor_w = float(getattr(cam_data, "sensor_width", 36.0))
    cam_loc, target_pt, dist = compute_auto_camera_pose(
        report.bbox_min,
        report.bbox_max,
        angle=props.camera_angle,
        lens_mm=props.camera_lens_mm,
        sensor_width_mm=sensor_w,
        aspect_ratio=aspect,
        margin=props.camera_margin,
    )

    cam_obj.location = cam_loc
    direction = Vector(target_pt) - Vector(cam_loc)
    if direction.length > 1e-6:
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Keep clip planes comfortable across macro to large scales
    cam_data.clip_start = max(0.001, min(0.1, dist * 0.01))
    cam_data.clip_end = max(100.0, dist * 20.0)

    scene.camera = cam_obj
    view_layer = getattr(context, "view_layer", None)
    if view_layer is not None and hasattr(view_layer, "update"):
        view_layer.update()
    return cam_obj


_MINI_FONT_3X5: Dict[str, Tuple[str, ...]] = {
    "A": ("010", "101", "111", "101", "101"),
    "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"),
    "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"),
    "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"),
    "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"),
    "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "111", "101", "101"),
    "N": ("110", "101", "101", "101", "101"),
    "O": ("010", "101", "101", "101", "010"),
    "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "111", "011"),
    "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"),
    "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "111", "111", "101"),
    "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"),
    "Z": ("111", "001", "010", "100", "111"),
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "-": ("000", "000", "111", "000", "000"),
    "&": ("010", "101", "010", "101", "011"),
    " ": ("000", "000", "000", "000", "000"),
}


def _stamp_text_rgba(
    canvas: List[float],
    canvas_w: int,
    canvas_h: int,
    text: str,
    x0: int,
    y_top: int,
    color: Tuple[float, float, float, float] = (0.95, 0.96, 0.98, 1.0),
    scale: int = 2,
) -> None:
    """Stamp crisp uppercase bitmap text into a bottom-up flat RGBA float buffer."""
    cursor_x = x0
    for ch in (text or "").upper():
        glyph = _MINI_FONT_3X5.get(ch, _MINI_FONT_3X5[" "])
        for row_idx, row_str in enumerate(glyph):
            for col_idx, bit in enumerate(row_str):
                if bit != "1":
                    continue
                for sy in range(scale):
                    py = y_top - (row_idx * scale + sy)
                    if py < 0 or py >= canvas_h:
                        continue
                    row_off = py * canvas_w
                    for sx in range(scale):
                        px = cursor_x + col_idx * scale + sx
                        if 0 <= px < canvas_w:
                            i = (row_off + px) * 4
                            canvas[i] = color[0]
                            canvas[i + 1] = color[1]
                            canvas[i + 2] = color[2]
                            canvas[i + 3] = color[3]
        cursor_x += 4 * scale


def stitch_contact_sheet_rgba(
    tiles: Sequence[Tuple[str, int, int, Sequence[float]]],
    cols: int = 3,
    pad: int = 10,
    header_h: int = 22,
    bg: Tuple[float, float, float, float] = (0.055, 0.06, 0.072, 1.0),
) -> Tuple[int, int, List[float]]:
    """Stitch equal-sized (label, w, h, rgba_pixels) tiles into a labeled contact sheet."""
    if not tiles:
        return (1, 1, [0.0, 0.0, 0.0, 1.0])
    tile_w = max(1, int(tiles[0][1]))
    tile_h = max(1, int(tiles[0][2]))
    cols = max(1, min(int(cols), len(tiles)))
    rows = int(math.ceil(len(tiles) / float(cols)))

    cell_h = tile_h + header_h
    sheet_w = cols * tile_w + (cols + 1) * pad
    sheet_h = rows * cell_h + (rows + 1) * pad

    canvas = [bg[0], bg[1], bg[2], bg[3]] * (sheet_w * sheet_h)
    header_col = (0.11, 0.12, 0.145, 1.0)

    for idx, (label, w, h, px) in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tile_w + pad)
        # Row 0 sits at the top of Blender's bottom-up image coordinate system
        y_cell_top = sheet_h - pad - r * (cell_h + pad) - 1
        y_img_bot = y_cell_top - header_h - tile_h + 1

        # Draw header strip
        for hy in range(header_h):
            py = y_cell_top - hy
            if 0 <= py < sheet_h:
                base = (py * sheet_w + x0) * 4
                for hx in range(tile_w):
                    i = base + hx * 4
                    canvas[i] = header_col[0]
                    canvas[i + 1] = header_col[1]
                    canvas[i + 2] = header_col[2]
                    canvas[i + 3] = header_col[3]

        # Copy tile pixels
        copy_w = min(tile_w, w)
        copy_h = min(tile_h, h)
        for ty in range(copy_h):
            py = y_img_bot + ty
            if py < 0 or py >= sheet_h:
                continue
            dst_off = (py * sheet_w + x0) * 4
            src_off = (ty * w) * 4
            row_len = copy_w * 4
            canvas[dst_off:dst_off + row_len] = px[src_off:src_off + row_len]

        # Stamp uppercase label inside header strip
        _stamp_text_rgba(canvas, sheet_w, sheet_h, label, x0 + 8, y_cell_top - 6, scale=2)

    return (sheet_w, sheet_h, canvas)


def _get_scene_props(scene: Any) -> Any:
    return getattr(scene, "studio_light_props", None) if scene is not None else None


def _get_rig_collection(scene: Any) -> Optional[Any]:
    """Return the rig collection owned specifically by `scene`, or None."""
    props = _get_scene_props(scene)
    if props is None:
        return None
    col = getattr(props, "rig_collection", None)
    if col is not None and col.name in bpy.data.collections:
        return col
    return None


def _get_rig_world(scene: Any) -> Optional[Any]:
    """Return the managed studio world owned specifically by `scene`, or None."""
    props = _get_scene_props(scene)
    if props is None:
        return None
    world = getattr(props, "rig_world", None)
    if world is not None and world.name in bpy.data.worlds:
        return world
    return None


def _get_rig_backdrop_mat(scene: Any) -> Optional[Any]:
    """Return the managed backdrop material owned specifically by `scene`, or None."""
    props = _get_scene_props(scene)
    if props is None:
        return None
    mat = getattr(props, "rig_backdrop_mat", None)
    if mat is not None and mat.name in bpy.data.materials:
        return mat
    return None


def _get_rig_target(scene: Any) -> Optional[Any]:
    """Return the target empty owned specifically by `scene`, or None."""
    props = _get_scene_props(scene)
    col = _get_rig_collection(scene)
    if props is None or col is None:
        return None
    target = getattr(props, "rig_target", None)
    if target is not None and target.name in col.objects and target.get(TAG_HELPER, False):
        return target
    for obj in col.objects:
        if obj.get(TAG_HELPER, False) and obj.get(TAG_ROLE) == "TARGET":
            return obj
    return None


def _get_rig_camera(scene: Any) -> Optional[Any]:
    """Return the auto-framed camera owned specifically by `scene`, or None."""
    props = _get_scene_props(scene)
    col = _get_rig_collection(scene)
    if props is None or col is None:
        return None
    cam = getattr(props, "rig_camera", None)
    if cam is not None and cam.name in col.objects and cam.type == "CAMERA" and cam.get(TAG_HELPER, False):
        return cam
    for obj in col.objects:
        if obj.type == "CAMERA" and obj.get(TAG_HELPER, False) and obj.get(TAG_ROLE) == "CAMERA":
            return obj
    return None


def _has_active_rig(scene: Any, props: Any) -> bool:
    return (
        _get_rig_collection(scene) is not None
        or _get_rig_world(scene) is not None
        or bool(getattr(props, "has_saved_world", False))
        or bool(getattr(props, "has_saved_color_mgmt", False))
        or bool(getattr(props, "has_saved_camera", False))
    )


def _get_or_create_rig_collection(scene: Any) -> Any:
    props = _get_scene_props(scene)
    col = _get_rig_collection(scene)
    if col is None:
        col = bpy.data.collections.new(RIG_COLLECTION_NAME)
        col[TAG_RIG] = True
        col["sl_scene_name"] = scene.name
        scene.collection.children.link(col)
        if props is not None:
            props.rig_collection = col
    elif col.name not in scene.collection.children:
        scene.collection.children.link(col)
    return col


def _remove_object_completely(obj: Any) -> None:
    """Safely remove a managed helper object and its unused datablock. Never deletes user objects."""
    if obj is None or not obj.get(TAG_HELPER, False):
        return
    data = getattr(obj, "data", None)
    bpy.data.objects.remove(obj, do_unlink=True)
    if data is not None and getattr(data, "users", 1) == 0:
        if isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)
        elif isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)


def _clear_rig_objects(col: Any, scene: Any = None, keep_camera: bool = False) -> None:
    """Remove helper objects inside `col`. Any user object dragged into `col` is moved out safely."""
    for obj in list(col.objects):
        if not obj.get(TAG_HELPER, False):
            # Evacuate user object safely to the scene's root collection — NEVER delete it!
            try:
                col.objects.unlink(obj)
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
            if scene is not None and hasattr(scene, "collection") and obj.name not in scene.collection.objects:
                try:
                    scene.collection.objects.link(obj)
                except Exception as _exc:
                    logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
            continue
        if keep_camera and obj.get(TAG_ROLE) == "CAMERA":
            continue
        _remove_object_completely(obj)


def _restore_muted_lights(scene: Any) -> None:
    for obj in scene.objects:
        if obj.type == "LIGHT" and TAG_ORIGINAL_HIDE_RN in obj:
            obj.hide_render = bool(obj[TAG_ORIGINAL_HIDE_RN])
            obj.hide_viewport = bool(obj.get(TAG_ORIGINAL_HIDE_VP, False))
            del obj[TAG_ORIGINAL_HIDE_RN]
            if TAG_ORIGINAL_HIDE_VP in obj:
                del obj[TAG_ORIGINAL_HIDE_VP]


def _mute_existing_lights(scene: Any) -> None:
    for obj in scene.objects:
        if obj.type == "LIGHT" and not _is_helper_object(obj):
            if TAG_ORIGINAL_HIDE_RN not in obj:
                obj[TAG_ORIGINAL_HIDE_RN] = bool(obj.hide_render)
                obj[TAG_ORIGINAL_HIDE_VP] = bool(obj.hide_viewport)
            obj.hide_render = True
            obj.hide_viewport = True


def _create_target_empty(
    col: Any,
    center: Tuple[float, float, float],
    radius: float,
    name: str = TARGET_NAME,
    product_key: str = "",
) -> Any:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "SPHERE"
    empty.empty_display_size = max(0.05, radius * 0.14)
    empty.location = center
    empty[TAG_HELPER] = True
    empty[TAG_ROLE] = "TARGET"
    empty[TAG_PRODUCT_KEY] = str(product_key or "")
    col.objects.link(empty)
    return empty


def _create_area_light(
    col: Any,
    target_obj: Any,
    spec: LightSpec,
    report: SceneReport,
    exposure_comp: float,
    props: Any,
    product_key: str = "",
    name_prefix: str = "SL",
) -> Tuple[Any, float]:
    """Create a physically scaled Area light aimed at `target_obj`."""
    radius = report.radius
    distance = max(0.15, radius * spec.distance_mult)
    pos = compute_light_position(
        report.center,
        report.forward_xy,
        spec.azimuth_deg,
        spec.elevation_deg,
        distance,
    )
    base_power = compute_light_power(spec.irradiance, distance, exposure_comp, 1.0)
    power = compute_stop_scaled_power(base_power, 0.0, props.intensity_mult)
    color = apply_warmth_and_tint(spec.kelvin, spec.tint, props.warmth)

    size_x = max(0.08, radius * spec.size_x_mult)
    size_y = max(0.08, radius * spec.size_y_mult)

    light_name = f"{name_prefix}_{spec.role}"
    ldata = bpy.data.lights.new(name=light_name, type="AREA")
    ldata.shape = spec.shape
    ldata.size = size_x
    if spec.shape == "RECTANGLE" and hasattr(ldata, "size_y"):
        ldata.size_y = size_y
    ldata.energy = power
    ldata.color = color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(max(10.0, min(180.0, spec.spread_deg)))

    lobj = bpy.data.objects.new(name=light_name, object_data=ldata)
    lobj.location = pos
    lobj[TAG_HELPER] = True
    lobj[TAG_MANAGED_LIGHT] = True
    lobj[TAG_ROLE] = spec.role
    lobj[TAG_KEY_RATIO] = base_power
    lobj["sl_contrast_at_build"] = float(getattr(props, "contrast", 0.0))
    lobj[TAG_PRODUCT_KEY] = str(product_key or "")
    lobj[TAG_EXPOSURE_STOPS] = 0.0
    lobj[TAG_BASE_SIZE_X] = size_x
    lobj[TAG_BASE_SIZE_Y] = size_y
    lobj[TAG_BASE_COLOR] = list(spec.tint)
    lobj["sl_kelvin"] = float(spec.kelvin)
    lobj["sl_color_manual"] = False
    lobj["sl_last_applied_color"] = list(color)

    # Aim empty respects per-light target_z_offset while staying parented to StudioLight_Target
    if abs(spec.target_z_offset) > 1e-5:
        aim_obj = bpy.data.objects.new(name=f"{name_prefix}_Aim_{spec.role}", object_data=None)
        aim_obj.empty_display_type = "PLAIN_AXES"
        aim_obj.empty_display_size = max(0.03, radius * 0.08)
        aim_obj.parent = target_obj
        aim_obj.location = (0.0, 0.0, report.dimensions[2] * spec.target_z_offset)
        aim_obj[TAG_HELPER] = True
        aim_obj[TAG_ROLE] = "AIM_OFFSET"
        aim_obj[TAG_PRODUCT_KEY] = str(product_key or "")
        aim_obj["sl_target_z_offset"] = float(spec.target_z_offset)
        col.objects.link(aim_obj)
    else:
        aim_obj = target_obj

    # Set initial orientation directly so it is exact even before depsgraph updates
    aim_pt = Vector((
        report.center[0],
        report.center[1],
        report.center[2] + report.dimensions[2] * spec.target_z_offset,
    ))
    direction = aim_pt - Vector(pos)
    if direction.length > 1e-6:
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Track the aim empty so moving StudioLight_Target keeps every light's exact offset
    con = lobj.constraints.new(type="TRACK_TO")
    con.target = aim_obj
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    col.objects.link(lobj)
    return lobj, power


def _create_cyclorama(
    col: Any,
    report: SceneReport,
    preset: PresetSpec,
    props: Any,
) -> Any:
    """Build a proportional smooth L-curve studio cyclorama behind the subject."""
    s = max(0.25, report.dominant_size)
    width = s * 10.0
    front_len = s * 5.5
    curve_r = s * 2.2
    wall_h = s * 6.0
    segments = 14

    bm = bmesh.new()
    profile: List[Tuple[float, float]] = [(-front_len, 0.0), (0.0, 0.0)]
    for i in range(1, segments + 1):
        theta = (math.pi * 0.5) * (i / segments)
        y = math.sin(theta) * curve_r
        z = curve_r - math.cos(theta) * curve_r
        profile.append((y, z))
    profile.append((curve_r, wall_h))

    half_w = width * 0.5
    prev_pair = None
    for y, z in profile:
        v_l = bm.verts.new((-half_w, y, z))
        v_r = bm.verts.new((half_w, y, z))
        if prev_pair is not None:
            bm.faces.new((prev_pair[0], prev_pair[1], v_r, v_l))
        prev_pair = (v_l, v_r)

    mesh = bpy.data.meshes.new(BACKDROP_NAME)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(BACKDROP_NAME, mesh)
    floor_z = report.floor_z if report.has_floor else report.bbox_min[2]
    fx, fy = report.forward_xy
    yaw = math.atan2(-fx, fy)
    # Offset center slightly behind subject so subject sits in the flat zone
    back_shift = s * 2.2
    obj.location = (
        report.center[0] + fx * back_shift,
        report.center[1] + fy * back_shift,
        floor_z,
    )
    obj.rotation_euler = Euler((0.0, 0.0, yaw), "XYZ")
    obj[TAG_HELPER] = True
    obj[TAG_ROLE] = "BACKDROP"

    mat = props.rig_backdrop_mat if (getattr(props, "rig_backdrop_mat", None) and props.rig_backdrop_mat.name in bpy.data.materials) else None
    if mat is None:
        mat = bpy.data.materials.new(BACKDROP_MAT_NAME)
        props.rig_backdrop_mat = mat
    mat_nt = getattr(mat, "node_tree", None)
    if mat_nt is None and hasattr(mat, "use_nodes"):
        try:
            mat.use_nodes = True
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        mat_nt = getattr(mat, "node_tree", None)
    if mat_nt is not None:
        nt = mat_nt
        bsdf = None
        for n in nt.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bsdf = n
                break
        if bsdf is None:
            nt.nodes.clear()
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        col_rgb = tuple(props.backdrop_color) if props.backdrop_color_manual else preset.backdrop_color
        bsdf.inputs["Base Color"].default_value = (*col_rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.25

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def _resolve_active_preset(props: Any, report: Optional[SceneReport] = None) -> PresetSpec:
    """Resolve the preset that the *currently built rig* uses (never an unapplied dropdown)."""
    key = getattr(props, "active_preset_key", "") or getattr(props, "last_preset_key", "")
    if not key:
        if props.preset == "AUTO":
            key = report.recommended_preset if report else "SOFT_PRODUCT"
        else:
            key = props.preset
    return PRESETS.get(key, PRESETS["SOFT_PRODUCT"])


def _colors_close(a: Sequence[float], b: Sequence[float], tol: float = 1e-3) -> bool:
    return (
        len(a) >= 3
        and len(b) >= 3
        and abs(float(a[0]) - float(b[0])) <= tol
        and abs(float(a[1]) - float(b[1])) <= tol
        and abs(float(a[2]) - float(b[2])) <= tol
    )


def _update_rig_live(self: Any, context: Any) -> None:
    """Scale intensity, contrast, warmth, HDRI, and backdrop live without losing manual edits.

    - Intensity scales each light's *current* energy by the ratio `new / old`
      (never resets a manually edited 999 W light back to default power).
    - Warmth only adjusts color temperature on non-manual lights and never touches power.
    - Contrast scales fill vs. key/rim power & spread proportionally in real time.
    """
    if context is None or not hasattr(context, "scene"):
        return
    scene = context.scene
    props = getattr(scene, "studio_light_props", None)
    if props is None:
        return

    new_int = max(0.001, float(props.intensity_mult))
    old_int = max(0.001, float(getattr(props, "last_intensity_applied", new_int)))
    int_changed = abs(new_int - old_int) > 1e-5
    int_ratio = new_int / old_int if int_changed else 1.0

    new_con = float(props.contrast)
    old_con = float(getattr(props, "last_contrast_applied", new_con))
    con_changed = abs(new_con - old_con) > 1e-5

    warmth_changed = abs(float(props.warmth) - float(getattr(props, "last_warmth_applied", 0.0))) > 1e-5

    for obj in _collect_managed_lights(scene):
        # 1. Scale current energy proportionally when Intensity changes
        if int_changed:
            obj.data.energy = max(0.0, float(obj.data.energy) * int_ratio)

        # 2. Scale fill/key/rim energy & spread proportionally when Contrast changes
        if con_changed:
            role = str(obj.get(TAG_ROLE, ""))
            if role == "FILL":
                old_e = max(0.15, 1.0 - old_con * 0.65)
                new_e = max(0.15, 1.0 - new_con * 0.65)
                obj.data.energy = max(0.0, float(obj.data.energy) * (new_e / old_e))
                old_s = max(0.6, 1.0 - old_con * 0.15)
                new_s = max(0.6, 1.0 - new_con * 0.15)
                if hasattr(obj.data, "size"):
                    obj.data.size = max(0.01, float(obj.data.size) * (new_s / old_s))
            elif role in ("KEY", "RIM", "RIM_L", "RIM_R", "BACK"):
                old_e = max(0.5, 1.0 + old_con * 0.30)
                new_e = max(0.5, 1.0 + new_con * 0.30)
                obj.data.energy = max(0.0, float(obj.data.energy) * (new_e / old_e))
                if hasattr(obj.data, "spread"):
                    spread_deg = math.degrees(float(obj.data.spread)) - (new_con - old_con) * 28.0
                    obj.data.spread = math.radians(max(30.0, min(160.0, spread_deg)))

        # 3. Preserve manually edited colors and only apply Warmth when Warmth changes
        cur_col = [float(obj.data.color[0]), float(obj.data.color[1]), float(obj.data.color[2])]
        last_col = obj.get("sl_last_applied_color")
        if last_col is not None and not _colors_close(cur_col, last_col):
            obj["sl_color_manual"] = True
            obj["sl_last_applied_color"] = cur_col

        if warmth_changed and not bool(obj.get("sl_color_manual", False)):
            kelvin = float(obj.get("sl_kelvin", 5500.0))
            tint = tuple(obj.get(TAG_BASE_COLOR, (1.0, 1.0, 1.0)))
            new_col = apply_warmth_and_tint(kelvin, tint, props.warmth)
            obj.data.color = new_col
            obj["sl_last_applied_color"] = list(new_col)

    if int_changed:
        props.last_intensity_applied = new_int
    if con_changed:
        props.last_contrast_applied = new_con
    if warmth_changed:
        props.last_warmth_applied = float(props.warmth)

    world = _get_rig_world(scene)
    if world is not None and getattr(world, "node_tree", None):
        preset = _resolve_active_preset(props)
        base_strength = float(world.get("sl_base_hdri_strength", preset.hdri_strength))
        base_rot = float(world.get("sl_base_hdri_rot", preset.hdri_rotation_offset))
        nt = world.node_tree
        env_bg = nt.nodes.get("SL_Env_Background")
        if env_bg is not None:
            env_bg.inputs["Strength"].default_value = base_strength * props.hdri_strength_mult
        mapping = nt.nodes.get("SL_Mapping")
        if mapping is not None:
            mapping.inputs["Rotation"].default_value = (
                0.0,
                0.0,
                math.radians(base_rot + props.hdri_rotation),
            )
        cam_bg = nt.nodes.get("SL_Camera_Background")
        if cam_bg is not None and props.camera_bg_color_manual:
            cam_bg.inputs["Color"].default_value = (*props.camera_bg_color, 1.0)

    if props.backdrop_color_manual:
        mat = _get_rig_backdrop_mat(scene)
        if mat is not None and getattr(mat, "node_tree", None):
            for n in mat.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    n.inputs["Base Color"].default_value = (*props.backdrop_color, 1.0)
                    break



# ---------------------------------------------------------------------------
# Preview Collection & Fast Render Probe Helpers
# ---------------------------------------------------------------------------

_preview_collection: Any = None

def _get_preview_collection() -> Any:
    global _preview_collection
    if _preview_collection is not None:
        return _preview_collection
    try:
        import bpy.utils.previews as previews
        _preview_collection = previews.new()
    except Exception:
        _preview_collection = None
    return _preview_collection


def _clear_preview_collection() -> None:
    global _preview_collection
    if _preview_collection is not None:
        try:
            import bpy.utils.previews as previews
            previews.remove(_preview_collection)
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        _preview_collection = None


def _capture_render_state(scene: Any) -> Dict[str, Any]:
    """Snapshot render settings so Auto Exposure / Try All Looks restore cleanly."""
    r = scene.render
    ims = r.image_settings
    state: Dict[str, Any] = {
        "resolution_x": r.resolution_x,
        "resolution_y": r.resolution_y,
        "resolution_percentage": r.resolution_percentage,
        "filepath": r.filepath,
        "file_format": ims.file_format,
        "color_mode": ims.color_mode,
        "color_depth": ims.color_depth,
        "view_transform": scene.view_settings.view_transform,
        "look": scene.view_settings.look,
        "exposure": scene.view_settings.exposure,
    }
    if hasattr(ims, "media_type"):
        state["media_type"] = ims.media_type
    cycles = getattr(scene, "cycles", None)
    if cycles is not None:
        state["cycles_samples"] = getattr(cycles, "samples", 64)
        state["cycles_denoising"] = getattr(cycles, "use_denoising", False)
    eevee = getattr(scene, "eevee", None)
    if eevee is not None and hasattr(eevee, "taa_render_samples"):
        state["eevee_samples"] = eevee.taa_render_samples
    return state


def _restore_render_state(scene: Any, state: Dict[str, Any]) -> None:
    r = scene.render
    r.resolution_x = state["resolution_x"]
    r.resolution_y = state["resolution_y"]
    r.resolution_percentage = state["resolution_percentage"]
    r.filepath = state["filepath"]
    ims = r.image_settings
    if "media_type" in state and hasattr(ims, "media_type"):
        try:
            ims.media_type = state["media_type"]
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    try:
        ims.file_format = state["file_format"]
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    try:
        ims.color_mode = state["color_mode"]
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    try:
        ims.color_depth = state["color_depth"]
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    try:
        scene.view_settings.view_transform = state["view_transform"]
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    try:
        scene.view_settings.look = state["look"]
    except Exception as _exc:
        logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
    scene.view_settings.exposure = state["exposure"]

    cycles = getattr(scene, "cycles", None)
    if cycles is not None and "cycles_samples" in state:
        cycles.samples = state["cycles_samples"]
        if hasattr(cycles, "use_denoising"):
            cycles.use_denoising = state["cycles_denoising"]
    eevee = getattr(scene, "eevee", None)
    if eevee is not None and "eevee_samples" in state and hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = state["eevee_samples"]


def _set_fast_preview_samples(scene: Any, samples: int) -> None:
    cycles = getattr(scene, "cycles", None)
    if cycles is not None:
        cycles.samples = max(1, int(samples))
        if hasattr(cycles, "use_denoising"):
            cycles.use_denoising = False
    eevee = getattr(scene, "eevee", None)
    if eevee is not None and hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = max(1, int(samples))


def _measure_auto_exposure(scene: Any, target_luma: float = 0.22, samples: int = 6, res: int = 96) -> Tuple[float, float, float]:
    """Render a tiny linear HDR probe and return (delta_ev, measured_luma, p98_luma)."""
    state = _capture_render_state(scene)
    fd, tmp_path = tempfile.mkstemp(prefix="sl_auto_exp_", suffix=".hdr")
    os.close(fd)
    img = None
    try:
        scene.render.resolution_x = max(32, int(res))
        scene.render.resolution_y = max(32, int(res))
        scene.render.resolution_percentage = 100
        scene.render.filepath = tmp_path
        ims = scene.render.image_settings
        if hasattr(ims, "media_type"):
            ims.media_type = "IMAGE"
        ims.file_format = "HDR"
        ims.color_mode = "RGB"
        _set_fast_preview_samples(scene, samples)

        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(tmp_path, check_existing=False)
        w, h = int(img.size[0]), int(img.size[1])
        ch = int(getattr(img, "channels", 4))
        import array
        buf = array.array("f", [0.0]) * (w * h * ch)
        img.pixels.foreach_get(buf)

        # Focus on the center 60% crop where the hero subject is typically framed
        x0, x1 = int(w * 0.2), max(int(w * 0.2) + 1, int(w * 0.8))
        y0, y1 = int(h * 0.2), max(int(h * 0.2) + 1, int(h * 0.8))
        luma_samples: List[float] = []
        for y in range(y0, y1):
            row_off = y * w
            for x in range(x0, x1):
                i = (row_off + x) * ch
                r = buf[i]
                g = buf[i + 1] if ch >= 2 else r
                b = buf[i + 2] if ch >= 3 else r
                luma_samples.append(0.2126 * r + 0.7152 * g + 0.0722 * b)

        return compute_exposure_stops(luma_samples, target_luma=target_luma)
    finally:
        if img is not None:
            try:
                bpy.data.images.remove(img)
            except Exception as _exc:
                logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)
        _restore_render_state(scene, state)
        try:
            if os.path.isfile(tmp_path):
                os.remove(tmp_path)
        except Exception as _exc:
            logger.debug("Ignored %s: %s", type(_exc).__name__, _exc)


def _collect_managed_lights(scene: Any = None) -> List[Any]:
    """Return managed helper lights owned by `scene`'s rig collection."""
    if scene is None:
        scene = getattr(bpy.context, "scene", None)
    col = _get_rig_collection(scene)
    if col is None:
        return []
    return [o for o in col.objects if o.type == "LIGHT" and o.get(TAG_HELPER, False) and o.get(TAG_MANAGED_LIGHT, False)]


def _contrast_energy_mult(role: str, contrast: float) -> float:
    """Return the energy multiplier applied by the contrast slider for a light role."""
    if role == "FILL":
        return max(0.15, 1.0 - contrast * 0.65)
    if role in ("KEY", "RIM", "RIM_L", "RIM_R", "BACK"):
        return max(0.5, 1.0 + contrast * 0.30)
    return 1.0


def _apply_product_exposure_stops(scene: Any, props: Any, product_key: Optional[str] = None) -> int:
    """Apply non-compounding exposure stop offsets from `props.product_items` to matching lights.

    For each light matched to a product item (or matching `TAG_PRODUCT_KEY`):
      - `KEY` lights use `item.exposure_stops + item.key_exposure_stops`
      - All other roles use `item.exposure_stops`
      - Energy is always computed from stored unshifted `TAG_KEY_RATIO`:
        `energy = base_power * (new_con / build_con) * (2 ** stops) * props.intensity_mult`
    Returns the number of lights updated.
    """
    if scene is None or props is None:
        return 0
    items = getattr(props, "product_items", None)
    if not items:
        return 0

    item_map: Dict[str, Any] = {}
    for item in items:
        pkey = str(getattr(item, "product_key", "")).strip()
        if pkey and (product_key is None or pkey == product_key):
            item_map[pkey] = item

    if not item_map:
        return 0

    updated = 0
    intensity = float(getattr(props, "intensity_mult", 1.0))
    cur_con = float(getattr(props, "contrast", 0.0))
    for lobj in _collect_managed_lights(scene):
        pkey = str(lobj.get(TAG_PRODUCT_KEY, "")).strip()
        item = item_map.get(pkey)
        if item is None:
            continue
        base_power = float(lobj.get(TAG_KEY_RATIO, 0.0))
        if base_power <= 0.0:
            continue
        role = str(lobj.get(TAG_ROLE, ""))
        stops = float(getattr(item, "exposure_stops", 0.0))
        if role == "KEY":
            stops += float(getattr(item, "key_exposure_stops", 0.0))
        build_con = float(lobj.get("sl_contrast_at_build", cur_con))
        con_ratio = _contrast_energy_mult(role, cur_con) / _contrast_energy_mult(role, build_con)
        lobj.data.energy = compute_stop_scaled_power(base_power * con_ratio, stops, intensity)
        lobj[TAG_EXPOSURE_STOPS] = float(stops)
        updated += 1
    return updated


def _update_product_exposure_stops(self: Any, context: Any) -> None:
    """Live callback when a product's exposure_stops or key_exposure_stops changes."""
    if context is None or not hasattr(context, "scene"):
        return
    scene = context.scene
    props = getattr(scene, "studio_light_props", None)
    if props is None:
        return
    pkey = str(getattr(self, "product_key", "")).strip()
    if pkey:
        _apply_product_exposure_stops(scene, props, product_key=pkey)


def _update_light_exposure_stops(self: Any, context: Any) -> None:
    """Live callback for a single managed light's non-compounding stop offset."""
    if self is None or getattr(self, "type", "") != "LIGHT" or getattr(self, "data", None) is None:
        return
    if not self.get(TAG_MANAGED_LIGHT, False):
        return
    base_power = float(self.get(TAG_KEY_RATIO, 0.0))
    if base_power <= 0.0:
        return
    scene = getattr(context, "scene", None) if context is not None else None
    props = getattr(scene, "studio_light_props", None) if scene is not None else None
    intensity = float(getattr(props, "intensity_mult", 1.0)) if props is not None else 1.0
    cur_con = float(getattr(props, "contrast", 0.0)) if props is not None else 0.0
    build_con = float(self.get("sl_contrast_at_build", cur_con))
    role = str(self.get(TAG_ROLE, ""))
    con_ratio = _contrast_energy_mult(role, cur_con) / _contrast_energy_mult(role, build_con)
    stops = float(getattr(self, "sl_exposure_stops", 0.0))
    self.data.energy = compute_stop_scaled_power(base_power * con_ratio, stops, intensity)
    self[TAG_EXPOSURE_STOPS] = stops


def _restore_pre_solo_states(props: Any, scene: Any = None) -> None:
    for lobj in _collect_managed_lights(scene):
        if TAG_PRE_SOLO_MUTED in lobj:
            muted = bool(lobj[TAG_PRE_SOLO_MUTED])
            lobj.hide_viewport = muted
            lobj.hide_render = muted
            del lobj[TAG_PRE_SOLO_MUTED]
    props.solo_light_name = ""

# ---------------------------------------------------------------------------
# Module: studio_lighting/operators.py
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)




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

# ---------------------------------------------------------------------------
# Module: studio_lighting/ui.py
# ---------------------------------------------------------------------------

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

# ---------------------------------------------------------------------------
# Module: studio_lighting/__init__.py
# ---------------------------------------------------------------------------

# Re-export public symbols so tests & scripts can use `import studio_lighting as sl`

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
