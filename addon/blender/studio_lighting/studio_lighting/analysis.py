"""Pure-math lighting calibration, texture/material sensing, and scene analysis."""

import logging

logger = logging.getLogger(__name__)

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bpy
from mathutils import Matrix, Vector

from .presets import (
    LightSpec,
    MaterialStats,
    PRESETS,
    PresetSpec,
    SceneReport,
    SUPPORTED_HERO_TYPES,
    TAG_HELPER,
)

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

