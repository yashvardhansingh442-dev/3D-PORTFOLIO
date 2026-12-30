"""Constants, dataclasses, curated studio presets, and custom JSON preset storage."""

import logging

logger = logging.getLogger(__name__)

import hashlib
import json
import math
import os
import re
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bpy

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
    from .rig import _collect_managed_lights, _colors_close, _get_rig_camera, _get_rig_target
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
    from .rig import _collect_managed_lights, _get_rig_camera, _get_rig_target, _restore_pre_solo_states
    from .world import _save_original_color_mgmt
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

