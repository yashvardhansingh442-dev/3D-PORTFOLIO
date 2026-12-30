"""World HDRI environment shader, procedural studio dome, and color management."""

import logging

logger = logging.getLogger(__name__)

import math
import os
from typing import Any, Optional, Tuple

import bpy

from .analysis import (
    compute_light_position,
    kelvin_to_linear_rgb,
)
from .presets import (
    PresetSpec,
    SceneReport,
    TAG_HELPER,
    WORLD_NAME,
)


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
    from .rig import _get_rig_world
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
    from .rig import _get_rig_world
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

