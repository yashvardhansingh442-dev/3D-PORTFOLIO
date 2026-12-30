"""Per-scene rig management, lights, cyclorama, auto camera, live updates, and previews."""

import logging

logger = logging.getLogger(__name__)

import math
import os
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Vector

from .analysis import (
    _is_helper_object,
    apply_warmth_and_tint,
    compute_light_position,
    compute_light_power,
    compute_stop_scaled_power,
    compute_exposure_stops,
    srgb_to_linear_channel,
)
from .presets import (
    BACKDROP_MAT_NAME,
    BACKDROP_NAME,
    CAMERA_ANGLE_SPECS,
    CAMERA_NAME,
    LightSpec,
    PRESETS,
    PresetSpec,
    RIG_COLLECTION_NAME,
    SceneReport,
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
    get_preview_dir,
)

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

