bl_info = {
    "name": "Droplet Generator",
    "author": "AVU",
    "version": (1, 4, 7),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar (N) > Droplets",
    "description": "Scatter realistic water droplets over a mesh surface",
    "category": "Add Mesh",
}

import itertools
import logging
import math
import random
import time

import bmesh
import bpy
import numpy as np
from bpy.props import (BoolProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty)
from mathutils import Matrix, Quaternion, Vector, noise
from mathutils.bvhtree import BVHTree

MATERIAL_NAME = "Droplet_Water"
OWNER_KEY = "_droplet_owner"         # custom property on every material we make;
                                     # its value is the base name we made it for

# Shape limits.  A droplet is a unit sphere scaled to the semi-axes
# (r * stretch, r, r * height); these keep every axis within reach of a sphere.
HEIGHT_MIN, HEIGHT_MAX = 0.5, 1.25   # flatten / elongate along the normal
MAX_ASPECT = 3.0                     # longest axis / shortest axis, any droplet

# Behaviour modes (Chunk 1).
BEHAVIOUR_STAGNANT = "STAGNANT"

# Density model constants
MAX_COVERAGE_FRACTION = 0.65
DENSITY_EXPONENT = 1.35
MIN_SPACING_EFFECTIVE = 0.35   # Spacing slider floor; the count model and placement both use it

# Modal batching
MODAL_TIME_BUDGET_SEC = 0.035

# Build meshes from flat NumPy arrays with foreach_set instead of Python lists
# + from_pydata. Falls back to from_pydata by itself if the fast path fails or
# does not verify; set False to force the old path.
FAST_MESH_BUILD = True

# Condensation layers (Stage 1)
LAYER_MAIN, LAYER_MICRO = 0, 1       # per-face material slot of each layer
MICRO_SEGMENTS = 10                  # fallback / flow beads
MICRO_SEGMENTS_MEDIUM = 12           # medium tier is big enough to show facets
MICRO_SPACING = 0.6                  # tighter packing than main droplets
MICRO_EMBED = 0.75                   # sunk in: low profile, no floating
# MICRO_SIZE_BIAS removed: replaced by the two-tier distribution below
MICRO_HEIGHT = (0.35, 0.65)          # flat caps, not scaled-down spheres
MICRO_HEIGHT_FLOOR = MICRO_HEIGHT[0] # droplet_axes clamp for micro (below HEIGHT_MIN)
MICRO_STREAK_MAX = 1.25
# Two-tier size distribution (fractions of the micro size range)
MICRO_MEDIUM_SHARE = 0.30            # share of droplets in the medium tier
MICRO_TIER_SPLIT = 0.50              # (legacy two-tier values, kept for scripts)
MICRO_FINE_BIAS = 1.5
# Three-tier size distribution (positions in the micro size range, 0..1).
# Fine droplets never go below MICRO_FINE_FLOOR: a speck that small is under a
# pixel in most renders, so it costs geometry and shows nothing.
MICRO_FINE_SHARE = 0.58              # share of droplets in the fine tier
MICRO_LARGE_SHARE = 0.10             # share in the occasional large tier
MICRO_FINE_FLOOR = 0.12              # fine tier spans g = FLOOR .. FINE_TOP
MICRO_FINE_TOP = 0.38
MICRO_MEDIUM_TOP = 0.72              # medium tier spans FINE_TOP .. MEDIUM_TOP
MICRO_FINE_POWER = 1.2               # >1 packs the fine tier toward its floor
MICRO_LARGE_POWER = 1.5              # >1 keeps large beads near the tier floor
# Geometry quality: segment count grows with droplet size, because the
# polygonal-silhouette error in pixels is about R / n^2, so a droplet three
# times larger needs about 1.7x the segments to look equally round.
GEOM_SEG_MIN = 8
GEOM_SEG_MAX = 40
GEOM_SEG_BOOST = 1.5                 # the largest droplet gets 1.5 x Segments
GEOM_SEG_RATIO_MIN = 0.55            # ... the smallest not less than 0.55 x
# Density model: Density 1 targets this effective packing fraction.
# Random sequential packing of discs jams near 0.55, so 0.50 is "very dense".
MICRO_PACK_MAX = 0.50
MICRO_MIN_FREE_FRACTION = 0.15       # floor when main droplets cover most of the surface
MICRO_ROUGHNESS_ADD = 0.04
MICRO_MATERIAL_NAME = "Droplet_Water_Micro"
MOISTURE_MAT_NAME = "Droplet_Moisture"
MOISTURE_GROUP_NAME = "DropletMoistureShell"
MOISTURE_OFFSET_FRACTION = 0.0004    # shell offset, fraction of target size
MOISTURE_OFFSET_MIN = 1e-4
MOISTURE_MAX_ALPHA = 0.8             # alpha at intensity 1.0 and full mask
MOISTURE_MAT_VERSION = 3             # bump to rebuild flagged moisture materials
MOISTURE_STRETCH = (0.38, 0.62)      # noise range stretched to 0..1 (tunable)
MOISTURE_GRAIN_SCALE = 40.0          # fine grain frequency, x Noise Scale
MICRO_VAR_AMP = 0.08                 # micro roughness variation (+/- half)
MICRO_VAR_PATCH_RADII = 3.0          # variation patch size, in main min radii


# ----------------------------------------------------------------------------
# Material
# ----------------------------------------------------------------------------
DROPLET_MAT_GROUP_VERSION = 4          # v4: lens-caustic shadow, crisp rim coat, brighter EEVEE edge

PRESETS = {
    "WATER": dict(
        ior=1.333, roughness=0.0, transmission=1.0,
        surface_color=(1.0, 1.0, 1.0),
        absorption_color=(0.95, 0.99, 1.0), absorption=0.0,
    ),
    "DEW": dict(
        ior=1.333, roughness=0.03, transmission=1.0,
        surface_color=(1.0, 1.0, 1.0),
        absorption_color=(0.92, 0.98, 1.0), absorption=0.1,
    ),
    "OIL": dict(
        ior=1.47, roughness=0.02, transmission=1.0,
        surface_color=(1.0, 1.0, 1.0),
        absorption_color=(1.0, 0.72, 0.15), absorption=4.0,
    ),
    "SYRUP": dict(
        ior=1.50, roughness=0.0, transmission=1.0,
        surface_color=(1.0, 1.0, 1.0),
        absorption_color=(0.85, 0.35, 0.05), absorption=6.0,
    ),
}
_lock = False  # stops preset/value callbacks from triggering each other


def _group_socket(ng, name, in_out, socket_type):
    """Add a group socket: node_group.interface (4.0+) or inputs/outputs."""
    iface = getattr(ng, "interface", None)
    if iface is not None and hasattr(iface, "new_socket"):
        return iface.new_socket(name=name, in_out=in_out, socket_type=socket_type)
    elif in_out == 'INPUT':
        return ng.inputs.new(socket_type, name)
    else:
        return ng.outputs.new(socket_type, name)


def _is_owned_legacy(m):
    """A material made by v1.4.3 or earlier, before the marker existed.

    Recognised by a signature a stranger's material would not have: our
    DropletOutput and DropletGroup nodes, with the group built by this add-on
    (it carries the shader-group version tag). A node that merely happens to be
    called DropletOutput is not enough.
    """
    nt = m.node_tree if m.use_nodes else None
    if nt is None:
        return False
    out, grp = nt.nodes.get("DropletOutput"), nt.nodes.get("DropletGroup")
    return (out is not None and grp is not None and grp.node_tree is not None
            and grp.node_tree.get("_droplet_mat_version") is not None)


def _find_owned_material(base):
    """The material this add-on owns for `base`, or None. Never a user's."""
    for m in bpy.data.materials:
        if m.get(OWNER_KEY) == base:
            return m
    for nm in (base, base + "_Generated"):        # pre-marker scenes
        m = bpy.data.materials.get(nm)
        if m is not None and _is_owned_legacy(m):
            m[OWNER_KEY] = base                   # adopt once, then marked
            return m
    return None


def _claim_material(base):
    """Our material for `base`, created if needed. A user's material that
    happens to share the name is left alone: new() picks a free name."""
    m = _find_owned_material(base)
    if m is None:
        m = bpy.data.materials.new(base)
        m[OWNER_KEY] = base
    return m


def _find_owned_mat_group():
    for g in bpy.data.node_groups:
        if g.type == 'SHADER' and g.get("_droplet_mat_version") is not None:
            return g
    return None


def _group_is_current(ng):
    """True if `ng` is a shader group built by this addon version."""
    return (
        ng is not None
        and ng.type == 'SHADER'
        and ng.get("_droplet_mat_version") == DROPLET_MAT_GROUP_VERSION
    )


def ensure_droplet_mat_group(name="DropletMat"):
    """Return the reusable `DropletMat` shader node group, building it once.

    An outdated group is rebuilt in place (same datablock), so every material
    already using it picks up the new internals.
    """
    ng = _find_owned_mat_group()          # never a user's group that shares the name
    if _group_is_current(ng):
        return ng

    if ng is None:
        ng = bpy.data.node_groups.new(name, 'ShaderNodeTree')

    ng.nodes.clear()
    if hasattr(ng, "interface") and hasattr(ng.interface, "clear"):
        ng.interface.clear()
    else:
        ng.inputs.clear()
        ng.outputs.clear()

    s_col = _group_socket(ng, "Base Color", 'INPUT', 'NodeSocketColor')
    s_rough = _group_socket(ng, "Roughness", 'INPUT', 'NodeSocketFloat')
    s_ior = _group_socket(ng, "IOR", 'INPUT', 'NodeSocketFloat')
    s_trans = _group_socket(ng, "Transmission", 'INPUT', 'NodeSocketFloat')
    s_bounces = _group_socket(
        ng, "Max Transmission Bounces", 'INPUT', 'NodeSocketInt'
    )
    s_shad = _group_socket(ng, "Limit Shadows", 'INPUT', 'NodeSocketFloat')
    s_fb = _group_socket(ng, "EEVEE Fallback", 'INPUT', 'NodeSocketFloat')
    _group_socket(ng, "Shader", 'OUTPUT', 'NodeSocketShader')

    for sock, default, lo, hi in (
        (s_col, (1.0, 1.0, 1.0, 1.0), None, None),
        (s_rough, 0.0, 0.0, 1.0),
        (s_ior, 1.333, 1.0, 3.0),
        (s_trans, 1.0, 0.0, 1.0),
        (s_bounces, 12, 0, 32),
        (s_shad, 0.45, 0.0, 1.0),
        (s_fb, 0.0, 0.0, 1.0),
    ):
        if hasattr(sock, "default_value"):
            sock.default_value = default
        if lo is not None and hasattr(sock, "min_value"):
            sock.min_value = lo
        if hi is not None and hasattr(sock, "max_value"):
            sock.max_value = hi

    nodes, links = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gin.location = (-700, 0)
    gout = nodes.new("NodeGroupOutput")
    gout.location = (700, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-200, 200)
    links.new(gin.outputs["Base Color"], bsdf.inputs["Base Color"])
    links.new(gin.outputs["Roughness"], bsdf.inputs["Roughness"])
    links.new(gin.outputs["IOR"], bsdf.inputs["IOR"])
    for tname in ("Transmission Weight", "Transmission"):
        if tname in bsdf.inputs:
            links.new(gin.outputs["Transmission"], bsdf.inputs[tname])
            break
    for sname in ("Specular IOR Level", "Specular"):
        if sname in bsdf.inputs:
            bsdf.inputs[sname].default_value = 0.5
            break
    # Sharp clearcoat rim keeps catchlights crisp even over dark surfaces.
    for cname in ("Coat Weight", "Clearcoat"):
        if cname in bsdf.inputs:
            bsdf.inputs[cname].default_value = 0.25
            break
    for crname in ("Coat Roughness", "Clearcoat Roughness"):
        if crname in bsdf.inputs:
            bsdf.inputs[crname].default_value = 0.0
            break
    if "Coat IOR" in bsdf.inputs:
        bsdf.inputs["Coat IOR"].default_value = 1.45

    # Neutral white fallback so deep rays and shadows do not double-tint
    transp = nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (-200, -180)
    transp.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    lp = nodes.new("ShaderNodeLightPath")
    lp.location = (-700, -260)

    # Artistic ray-depth workaround: 0 = unlimited, >0 = fallback past N bounces
    depth_exceeded = nodes.new("ShaderNodeMath")
    depth_exceeded.operation = 'GREATER_THAN'
    depth_exceeded.location = (-160, -260)
    links.new(lp.outputs["Transmission Depth"], depth_exceeded.inputs[0])
    links.new(gin.outputs["Max Transmission Bounces"], depth_exceeded.inputs[1])

    depth_enabled = nodes.new("ShaderNodeMath")
    depth_enabled.operation = 'GREATER_THAN'
    depth_enabled.location = (-320, -260)
    links.new(gin.outputs["Max Transmission Bounces"], depth_enabled.inputs[0])
    depth_enabled.inputs[1].default_value = 0.0

    depth_mask = nodes.new("ShaderNodeMath")
    depth_mask.operation = 'MULTIPLY'
    depth_mask.use_clamp = True
    depth_mask.location = (20, -200)
    links.new(depth_exceeded.outputs[0], depth_mask.inputs[0])
    links.new(depth_enabled.outputs[0], depth_mask.inputs[1])

    mix_depth = nodes.new("ShaderNodeMixShader")
    mix_depth.location = (220, 80)
    links.new(depth_mask.outputs[0], mix_depth.inputs["Fac"])
    links.new(bsdf.outputs["BSDF"], mix_depth.inputs[1])
    links.new(transp.outputs["BSDF"], mix_depth.inputs[2])

    # Lens-caustic shadow: bright focused center, crisp refractive rim shadow.
    lw_shad = nodes.new("ShaderNodeLayerWeight")
    lw_shad.location = (-520, -440)
    lw_shad.inputs["Blend"].default_value = 0.45

    facing_pow = nodes.new("ShaderNodeMath")
    facing_pow.operation = 'POWER'
    facing_pow.use_clamp = True
    facing_pow.location = (-340, -440)
    facing_pow.inputs[1].default_value = 1.6
    links.new(lw_shad.outputs["Facing"], facing_pow.inputs[0])

    rim_shad = nodes.new("ShaderNodeMath")
    rim_shad.operation = 'MULTIPLY'
    rim_shad.use_clamp = True
    rim_shad.location = (-160, -440)
    links.new(gin.outputs["Limit Shadows"], rim_shad.inputs[0])
    links.new(facing_pow.outputs[0], rim_shad.inputs[1])

    inv_shad = nodes.new("ShaderNodeMath")
    inv_shad.operation = 'SUBTRACT'
    inv_shad.use_clamp = True
    inv_shad.location = (20, -440)
    inv_shad.inputs[0].default_value = 1.0
    links.new(rim_shad.outputs[0], inv_shad.inputs[1])

    shad_mask = nodes.new("ShaderNodeMath")
    shad_mask.operation = 'MULTIPLY'
    shad_mask.use_clamp = True
    shad_mask.location = (220, -340)
    links.new(lp.outputs["Is Shadow Ray"], shad_mask.inputs[0])
    links.new(inv_shad.outputs[0], shad_mask.inputs[1])

    mix_shad = nodes.new("ShaderNodeMixShader")
    mix_shad.location = (460, 0)
    links.new(shad_mask.outputs[0], mix_shad.inputs["Fac"])
    links.new(mix_depth.outputs["Shader"], mix_shad.inputs[1])
    links.new(transp.outputs["BSDF"], mix_shad.inputs[2])

    # EEVEE fallback: clear center, subtle rim darkening, boosted Fresnel edge
    # reflection so droplets read cleanly against both light and dark surfaces.
    fres = nodes.new("ShaderNodeFresnel")
    fres.location = (-200, -620)
    links.new(gin.outputs["IOR"], fres.inputs["IOR"])
    fres_boost = nodes.new("ShaderNodeMath")
    fres_boost.operation = 'MULTIPLY'
    fres_boost.use_clamp = True
    fres_boost.location = (20, -620)
    fres_boost.inputs[1].default_value = 1.45
    links.new(fres.outputs["Fac"], fres_boost.inputs[0])
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.location = (20, -700)
    gloss.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(gin.outputs["Roughness"], gloss.inputs["Roughness"])
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.location = (-200, -820)
    lw.inputs["Blend"].default_value = 0.35
    rim_dark = nodes.new("ShaderNodeVectorMath")
    rim_dark.operation = 'SCALE'
    rim_dark.location = (-200, -980)
    rim_dark.inputs["Scale"].default_value = 0.62
    links.new(gin.outputs["Base Color"], rim_dark.inputs[0])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.location = (20, -820)
    links.new(gin.outputs["Base Color"], clear.inputs["Color"])
    rim = nodes.new("ShaderNodeBsdfTransparent")
    rim.location = (20, -940)
    links.new(rim_dark.outputs[0], rim.inputs["Color"])
    mix_rim = nodes.new("ShaderNodeMixShader")
    mix_rim.location = (240, -860)
    links.new(lw.outputs["Facing"], mix_rim.inputs["Fac"])
    links.new(clear.outputs["BSDF"], mix_rim.inputs[1])
    links.new(rim.outputs["BSDF"], mix_rim.inputs[2])
    mix_gloss = nodes.new("ShaderNodeMixShader")
    mix_gloss.location = (460, -760)
    links.new(fres_boost.outputs[0], mix_gloss.inputs["Fac"])
    links.new(mix_rim.outputs["Shader"], mix_gloss.inputs[1])
    links.new(gloss.outputs["BSDF"], mix_gloss.inputs[2])
    mix_fb = nodes.new("ShaderNodeMixShader")
    mix_fb.location = (600, 0)
    links.new(gin.outputs["EEVEE Fallback"], mix_fb.inputs["Fac"])
    links.new(mix_shad.outputs["Shader"], mix_fb.inputs[1])
    links.new(mix_gloss.outputs["Shader"], mix_fb.inputs[2])
    gout.location = (820, 0)
    links.new(mix_fb.outputs["Shader"], gout.inputs["Shader"])
    ng["_droplet_mat_version"] = DROPLET_MAT_GROUP_VERSION
    return ng


EEVEE_ENGINES = {'BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'}


def configure_eevee_material(mat, enable=True):
    """Configure EEVEE refraction on `mat`. Returns (ok, warning_or_none)."""
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'DITHERED'
        if hasattr(mat, "use_raytrace_refraction"):
            mat.use_raytrace_refraction = bool(enable)
            return True, None
        return False, (
            "Material refraction property 'use_raytrace_refraction' is not "
            "exposed in this Blender version."
        )
    if hasattr(mat, "use_screen_refraction"):
        mat.use_screen_refraction = bool(enable)
        if enable and hasattr(mat, "blend_method"):
            try:
                mat.blend_method = 'BLEND'
            except TypeError:
                pass
        return True, None
    return False, (
        "EEVEE material refraction properties are not exposed in this "
        "Blender version."
    )


def configure_eevee_scene(scene):
    """Enable EEVEE ray tracing / SSR refraction on `scene`."""
    if scene.render.engine not in EEVEE_ENGINES:
        return 'NOT_EEVEE', None
    eevee = getattr(scene, "eevee", None)
    if eevee is None:
        return 'UNSUPPORTED', "Scene has no EEVEE settings."
    if hasattr(eevee, "use_raytracing"):
        eevee.use_raytracing = True
        return 'ENABLED', None
    if hasattr(eevee, "use_ssr"):
        eevee.use_ssr = True
        if hasattr(eevee, "use_ssr_refraction"):
            eevee.use_ssr_refraction = True
        return 'ENABLED', None
    return 'UNSUPPORTED', (
        "EEVEE scene ray tracing is not exposed in this Blender version; "
        "refraction may not render as expected."
    )


def _apply_eevee_if_requested(op, scene, mat, p):
    if not p.eevee_setup:
        return
    mat_ok, mat_warn = configure_eevee_material(mat, True)
    status, scene_warn = configure_eevee_scene(scene)
    if scene.render.engine in EEVEE_ENGINES:
        if not mat_ok and mat_warn:
            op.report({'WARNING'}, mat_warn)
        if status == 'UNSUPPORTED' and scene_warn:
            op.report({'WARNING'}, scene_warn)


def _set_group_input(grp, name, value):
    """Set a group-node input by name; silently skip sockets that don't exist."""
    sock = grp.inputs.get(name)
    if sock is not None and hasattr(sock, "default_value"):
        sock.default_value = value


def _eevee_fallback_wanted(p, mat=None):
    """True only when EEVEE is active and lacks real EEVEE refraction.

    When Blender's EEVEE raytraced / screen-space refraction is supported and
    enabled (`eevee_setup`), keep the real refractive Principled BSDF active
    instead of replacing it with the Transparent BSDF fallback.
    """
    if not getattr(p, "eevee_setup", True):
        return False
    try:
        scene = bpy.context.scene
        if scene is None or scene.render.engine not in EEVEE_ENGINES:
            return False
    except Exception:
        return False
    if mat is not None and (
        hasattr(mat, "use_raytrace_refraction")
        or hasattr(mat, "use_screen_refraction")
    ):
        return False
    return True


def update_material_inputs(mat, p):
    """Update exposed shader inputs and volume absorption without rebuilding.

    Returns False (touching nothing) if the material has no droplet nodes or
    its node group is outdated; `build_material` then builds or migrates.
    """
    nt = mat.node_tree
    out = nt.nodes.get("DropletOutput")
    grp = nt.nodes.get("DropletGroup")
    vol = nt.nodes.get("DropletVolume")
    if out is None or grp is None or not _group_is_current(grp.node_tree):
        return False

    if hasattr(mat, "diffuse_color"):
        mat.diffuse_color = (*p.surface_color, 1.0)

    _set_group_input(grp, "Base Color", (*p.surface_color, 1.0))
    _set_group_input(grp, "Roughness", p.roughness)
    _set_group_input(grp, "IOR", p.ior)
    _set_group_input(grp, "Transmission", p.transmission)
    _set_group_input(grp, "Max Transmission Bounces",
                     getattr(p, "max_ray_bounces", 12))
    _set_group_input(grp, "Limit Shadows", getattr(p, "limit_shadows", 0.45))
    _set_group_input(
        grp, "EEVEE Fallback", 1.0 if _eevee_fallback_wanted(p, mat) else 0.0
    )

    if p.absorption > 0.0:
        if vol is None:
            vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
            vol.name = "DropletVolume"
            vol.location = (100, -300)
        vol.inputs["Color"].default_value = (*p.absorption_color, 1.0)
        vol.inputs["Density"].default_value = p.absorption
        if not any(
            l.from_node == vol and l.to_socket == out.inputs["Volume"]
            for l in nt.links
        ):
            nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    else:
        for l in list(nt.links):
            if l.to_socket == out.inputs["Volume"]:
                nt.links.remove(l)

    configure_eevee_material(mat, p.eevee_setup)
    return True


def migrate_material_group(mat):
    """Upgrade an existing droplet material to the current node-group version.

    Only the shader group is rebuilt; the material's other nodes (output,
    volume absorption, user additions) stay. Group-node input values and
    links are captured by socket name before the rebuild and restored after,
    for every socket that still exists. Returns True if the material now
    uses a current group.
    """
    nt = mat.node_tree
    grp = nt.nodes.get("DropletGroup")
    if grp is None:
        return False

    saved_values = {}
    for sock in grp.inputs:
        if hasattr(sock, "default_value"):
            v = sock.default_value
            try:
                v = tuple(v)            # color / vector sockets
            except TypeError:
                pass                    # float / int sockets
            saved_values[sock.name] = v
    saved_links = [
        (l.from_node.name,
         list(l.from_node.outputs).index(l.from_socket),
         l.to_socket.name)
        for l in nt.links if l.to_node == grp
    ]

    ng = ensure_droplet_mat_group("DropletMat")   # rebuilds outdated in place
    grp.node_tree = None                          # force socket re-sync
    grp.node_tree = ng
    if hasattr(nt, "update"):
        nt.update()

    for name, v in saved_values.items():
        sock = grp.inputs.get(name)
        if sock is not None and hasattr(sock, "default_value"):
            try:
                sock.default_value = v
            except (TypeError, ValueError, AttributeError):
                pass
    for node_name, out_idx, to_name in saved_links:
        src = nt.nodes.get(node_name)
        dst = grp.inputs.get(to_name)
        if src is None or dst is None or out_idx >= len(src.outputs):
            continue
        if not dst.is_linked:
            nt.links.new(src.outputs[out_idx], dst)
    return _group_is_current(grp.node_tree)


def build_material(p, name=MATERIAL_NAME):
    """Return the droplet material, building or migrating its nodes if needed.

    Fast path (every property update): the material already has a current
    group, so only input values are written. An outdated group is migrated
    in place; only a material with no droplet nodes at all is built fresh.
    """
    mat = _claim_material(name)           # ours only: it is safe to rebuild
    mat.use_nodes = True

    if update_material_inputs(mat, p):
        return mat

    grp = mat.node_tree.nodes.get("DropletGroup")
    if (
        grp is not None
        and mat.node_tree.nodes.get("DropletOutput") is not None
        and grp.node_tree is not None
        and migrate_material_group(mat)
    ):
        update_material_inputs(mat, p)
        return mat

    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.name = "DropletOutput"
    out.location = (400, 0)

    ng = ensure_droplet_mat_group("DropletMat")
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.name = "DropletGroup"
    grp.node_tree = ng
    grp.location = (100, 0)
    nt.links.new(grp.outputs["Shader"], out.inputs["Surface"])

    update_material_inputs(mat, p)
    return mat


def build_trail_material(p):
    """Material for trails and their beads: the droplet liquid, slightly
    rougher and less clear so the thin film shows up against the surface."""
    view = _PropsView(
        p,
        roughness=min(1.0, max(p.roughness, 0.0) + TRAIL_ROUGHNESS_ADD),
        transmission=min(p.transmission, TRAIL_TRANSMISSION_MAX),
        ior=min(2.5, p.ior + TRAIL_IOR_ADD),
    )
    return build_material(view, name=TRAIL_MATERIAL_NAME)


def _refresh_material(p):
    if _find_owned_material(MATERIAL_NAME) is not None:
        build_material(p)
    if _find_owned_material(TRAIL_MATERIAL_NAME) is not None:
        build_trail_material(p)
    if _find_owned_material(MICRO_MATERIAL_NAME) is not None:
        build_micro_material(p)


def update_values(self, context):
    global _lock
    if _lock:
        return
    _lock = True
    try:
        if self.preset != "CUSTOM":
            self.preset = "CUSTOM"
    finally:
        _lock = False
    _refresh_material(self)


def update_preset(self, context):
    global _lock
    if _lock or self.preset not in PRESETS:
        return
    _lock = True
    try:
        for k, v in PRESETS[self.preset].items():
            setattr(self, k, v)
    finally:
        _lock = False
    _refresh_material(self)


def update_eevee(self, context):
    _refresh_material(self)
    if self.eevee_setup and context is not None and context.scene is not None:
        configure_eevee_scene(context.scene)


# ----------------------------------------------------------------------------
# Condensation layers: micro material, moisture shell (Stage 1)
# ----------------------------------------------------------------------------
class _PropsView:
    """Read-through view of `base` with some attributes overridden.

    Lets the existing builders and placement code run on microdroplet
    settings without touching the user's real properties.
    """

    def __init__(self, base, **overrides):
        self._base = base
        self.__dict__.update(overrides)

    def __getattr__(self, name):
        return getattr(self._base, name)


def build_micro_material(p):
    """Microdroplet liquid: same DropletMat group, slightly rougher."""
    base_rough = min(1.0, max(p.roughness, 0.0) + MICRO_ROUGHNESS_ADD)
    view = _PropsView(p, roughness=base_rough)
    mat = build_material(view, name=MICRO_MATERIAL_NAME)
    _add_micro_variation(mat, base_rough, p.min_radius)
    return mat


def _add_micro_variation(mat, base_rough, min_radius):
    """Vary micro roughness in soft patches so beads do not all reflect alike.

    Lives in the micro material only (the shared DropletMat group and the main
    droplet material are untouched). Renderer-agnostic: position noise, not
    per-island data. The base roughness stays a node value, so the Roughness
    slider keeps its meaning.
    """
    nt = mat.node_tree
    grp = nt.nodes.get("DropletGroup")
    if grp is None or grp.inputs.get("Roughness") is None:
        return
    base = nt.nodes.get("MicroRoughBase")
    if base is None:
        N, L = nt.nodes, nt.links
        base = N.new("ShaderNodeValue")
        base.name = base.label = "MicroRoughBase"
        base.location = (-500, -120)
        scale = N.new("ShaderNodeValue")
        scale.name = scale.label = "MicroNoiseScale"
        scale.location = (-500, -240)
        tc = N.new("ShaderNodeTexCoord")
        tc.location = (-700, -240)
        noise = N.new("ShaderNodeTexNoise")
        noise.location = (-500, -380)
        noise.inputs["Detail"].default_value = 2.0
        centre = N.new("ShaderNodeMath")
        centre.operation = 'SUBTRACT'
        centre.inputs[1].default_value = 0.5
        centre.location = (-300, -380)
        rough = N.new("ShaderNodeMath")
        rough.operation = 'MULTIPLY_ADD'     # (noise - 0.5) * amp + base
        rough.use_clamp = True
        rough.inputs[1].default_value = MICRO_VAR_AMP
        rough.location = (-100, -300)
        L.new(tc.outputs["Object"], noise.inputs["Vector"])
        L.new(scale.outputs[0], noise.inputs["Scale"])
        L.new(noise.outputs["Fac"], centre.inputs[0])
        L.new(centre.outputs[0], rough.inputs[0])
        L.new(base.outputs[0], rough.inputs[2])
        if not grp.inputs["Roughness"].is_linked:
            L.new(rough.outputs[0], grp.inputs["Roughness"])
    base.outputs[0].default_value = base_rough
    nt.nodes["MicroNoiseScale"].outputs[0].default_value = \
        1.0 / max(min_radius * MICRO_VAR_PATCH_RADII, 1e-6)


def _find_flagged(collection, key):
    for d in collection:
        if d.get(key):
            return d
    return None


def _build_moisture_nodes(mat):
    nt = mat.node_tree
    nt.nodes.clear()    # safe: only ever called on a material we flagged
    N, L = nt.nodes, nt.links

    def value(name, loc):
        n = N.new("ShaderNodeValue")
        n.name = n.label = name
        n.location = loc
        return n

    def math(op, loc, a=None, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        n.location = loc
        if a is not None:
            n.inputs[0].default_value = a
        if b is not None:
            n.inputs[1].default_value = b
        return n

    def noise(loc, detail):
        n = N.new("ShaderNodeTexNoise")
        n.location = loc
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.55
        return n

    intensity = value("MoistIntensity", (-1100, -300))
    coverage = value("MoistCoverage", (-1100, -420))
    scale = value("MoistNoiseScale", (-1100, 250))
    tc = N.new("ShaderNodeTexCoord")
    tc.location = (-1100, 450)

    n1 = noise((-800, 300), 5.0)                  # broad, soft patches
    n2 = noise((-800, 0), 3.0)                    # fine breakup
    n3 = noise((-800, -300), 2.0)                 # very fine grain
    fine_scale = math('MULTIPLY', (-950, 100), b=5.0)
    grain_scale = math('MULTIPLY', (-950, -200), b=MOISTURE_GRAIN_SCALE)
    for n in (n1, n2, n3):
        L.new(tc.outputs["Object"], n.inputs["Vector"])
    L.new(scale.outputs[0], n1.inputs["Scale"])
    L.new(scale.outputs[0], fine_scale.inputs[0])
    L.new(fine_scale.outputs[0], n2.inputs["Scale"])
    L.new(scale.outputs[0], grain_scale.inputs[0])
    L.new(grain_scale.outputs[0], n3.inputs["Scale"])

    w1 = math('MULTIPLY', (-560, 300), b=0.7)
    w2 = math('MULTIPLY', (-560, 0), b=0.3)
    mix = math('ADD', (-380, 200))
    L.new(n1.outputs["Fac"], w1.inputs[0])
    L.new(n2.outputs["Fac"], w2.inputs[0])
    L.new(w1.outputs[0], mix.inputs[0])
    L.new(w2.outputs[0], mix.inputs[1])

    # Noise values cluster near 0.5, which would make Coverage act like a
    # global brightness knob. Stretch them to ~0..1 first so the threshold
    # really selects "how much of the surface" gets haze.
    stretch = N.new("ShaderNodeMapRange")
    stretch.clamp = True
    stretch.location = (-380, 0)
    stretch.inputs["From Min"].default_value = MOISTURE_STRETCH[0]
    stretch.inputs["From Max"].default_value = MOISTURE_STRETCH[1]
    L.new(mix.outputs[0], stretch.inputs["Value"])

    # Coverage slides a soft threshold across the stretched field:
    # 0 = none, 1 = everywhere (lo = 1 - 1.3*cov, hi = lo + 0.3).
    lo = math('MULTIPLY_ADD', (-560, -300), b=-1.3)
    lo.inputs[2].default_value = 1.0
    hi = math('ADD', (-560, -420), b=0.3)
    L.new(coverage.outputs[0], lo.inputs[0])
    L.new(lo.outputs[0], hi.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.clamp = True
    mr.location = (-200, 200)
    L.new(stretch.outputs["Result"], mr.inputs["Value"])
    L.new(lo.outputs[0], mr.inputs["From Min"])
    L.new(hi.outputs[0], mr.inputs["From Max"])

    # Grain: 45% .. 100% of the patch value, so the haze reads as fine
    # moisture speckle rather than a smooth cloud. Never fully removes it.
    gr = N.new("ShaderNodeMapRange")
    gr.interpolation_type = 'SMOOTHSTEP'
    gr.clamp = True
    gr.location = (-200, -100)
    gr.inputs["From Min"].default_value = 0.35
    gr.inputs["From Max"].default_value = 0.65
    gr.inputs["To Min"].default_value = 0.45
    gr.inputs["To Max"].default_value = 1.0
    L.new(n3.outputs["Fac"], gr.inputs["Value"])
    grained = math('MULTIPLY', (40, 100))
    L.new(mr.outputs["Result"], grained.inputs[0])
    L.new(gr.outputs["Result"], grained.inputs[1])

    a1 = math('MULTIPLY', (60, 250))
    a2 = math('MULTIPLY', (240, 250), b=MOISTURE_MAX_ALPHA, clamp=True)
    L.new(grained.outputs[0], a1.inputs[0])
    L.new(intensity.outputs[0], a1.inputs[1])
    L.new(a1.outputs[0], a2.inputs[0])

    # Denser moisture scatters highlights more: roughness 0.2 (thin) .. 0.5.
    rough = math('MULTIPLY_ADD', (240, -100), b=0.3)
    rough.inputs[2].default_value = 0.2
    L.new(mr.outputs["Result"], rough.inputs[0])

    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (440, 200)
    bsdf.inputs["Base Color"].default_value = (0.86, 0.91, 0.96, 1.0)
    bsdf.inputs["IOR"].default_value = 1.45
    for sname in ("Specular IOR Level", "Specular"):
        if sname in bsdf.inputs:
            bsdf.inputs[sname].default_value = 0.5
            break
    L.new(rough.outputs[0], bsdf.inputs["Roughness"])
    L.new(a2.outputs[0], bsdf.inputs["Alpha"])

    out = N.new("ShaderNodeOutputMaterial")
    out.name = "MoistureOutput"
    out.location = (760, 200)
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Alpha needs a blend mode in EEVEE; Cycles reads Principled alpha as-is.
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'DITHERED'
    elif hasattr(mat, "blend_method"):
        try:
            mat.blend_method = 'BLEND'
        except TypeError:
            pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = 'NONE'
        except TypeError:
            pass


def _update_moisture_inputs(mat, p):
    N = mat.node_tree.nodes
    for node_name, v in (("MoistIntensity", p.moisture_intensity),
                         ("MoistCoverage", p.moisture_coverage),
                         ("MoistNoiseScale", p.moisture_noise_scale)):
        node = N.get(node_name)
        if node is not None:
            node.outputs[0].default_value = v


def ensure_moisture_material(p):
    """Return the addon-owned moisture material, built once, values updated."""
    mat = _find_flagged(bpy.data.materials, "_droplet_moisture")
    if mat is None:
        mat = bpy.data.materials.new(MOISTURE_MAT_NAME)   # never reuses a user's
    mat.use_nodes = True
    if (mat.get("_droplet_moisture") != MOISTURE_MAT_VERSION
            or mat.node_tree.nodes.get("MoistureOutput") is None):
        _build_moisture_nodes(mat)           # ours (flagged): safe to rebuild
        mat["_droplet_moisture"] = MOISTURE_MAT_VERSION
    _update_moisture_inputs(mat, p)
    return mat


def ensure_moisture_group(mat):
    """Shared Geometry Nodes group: evaluated host surface pushed along its
    normals by Distance, with the moisture material assigned. No mesh copy."""
    ng = _find_flagged(bpy.data.node_groups, "_droplet_moisture_gn")
    if ng is None:
        ng = bpy.data.node_groups.new(MOISTURE_GROUP_NAME, 'GeometryNodeTree')
        ng["_droplet_moisture_gn"] = True
        s_host = _group_socket(ng, "Host", 'INPUT', 'NodeSocketObject')
        s_dist = _group_socket(ng, "Distance", 'INPUT', 'NodeSocketFloat')
        _group_socket(ng, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
        if hasattr(s_dist, "default_value"):
            s_dist.default_value = 0.001
        N, L = ng.nodes, ng.links
        N.clear()
        gin = N.new("NodeGroupInput")
        gin.location = (-700, 0)
        gout = N.new("NodeGroupOutput")
        gout.location = (500, 0)
        info = N.new("GeometryNodeObjectInfo")
        info.transform_space = 'RELATIVE'   # shell sits at identity: world space
        info.location = (-450, 100)
        nrm = N.new("GeometryNodeInputNormal")
        nrm.location = (-450, -150)
        push = N.new("ShaderNodeVectorMath")
        push.operation = 'SCALE'
        push.location = (-250, -150)
        setpos = N.new("GeometryNodeSetPosition")
        setpos.location = (-30, 50)
        setmat = N.new("GeometryNodeSetMaterial")
        setmat.name = "MoistureSetMaterial"
        setmat.location = (200, 50)
        L.new(gin.outputs["Host"], info.inputs["Object"])
        L.new(nrm.outputs["Normal"], push.inputs[0])
        L.new(gin.outputs["Distance"], push.inputs["Scale"])
        L.new(info.outputs["Geometry"], setpos.inputs["Geometry"])
        L.new(push.outputs["Vector"], setpos.inputs["Offset"])
        L.new(setpos.outputs["Geometry"], setmat.inputs["Geometry"])
        L.new(setmat.outputs["Geometry"], gout.inputs["Geometry"])
    setmat = ng.nodes.get("MoistureSetMaterial")
    if setmat is not None:
        setmat.inputs["Material"].default_value = mat
    return ng


def _gc_moisture_resources():
    """Drop our shared group/material once no Moisture object remains."""
    if any(o.get("is_droplets_moisture") for o in bpy.data.objects):
        return
    for ng in list(bpy.data.node_groups):
        if ng.get("_droplet_moisture_gn"):
            bpy.data.node_groups.remove(ng, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.get("_droplet_moisture") and m.users == 0:
            bpy.data.materials.remove(m, do_unlink=True)


def remove_moisture(host=None, keep=None):
    """Remove Moisture shells for `host` (all of them if None), except `keep`.
    Returns count."""
    n = 0
    for o in list(bpy.data.objects):
        if not o.get("is_droplets_moisture") or o == keep:
            continue
        if host is not None and o.get("droplet_source") != host.name:
            continue
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
        n += 1
    _gc_moisture_resources()
    return n


def _set_gn_input(mod, sock_id, val):
    """Assign a Geometry Nodes modifier input across Blender 3.x–5.2+."""
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs") and sock_id in props.inputs:
        props.inputs[sock_id]["value"] = val
    else:
        mod[sock_id] = val


def create_moisture_shell(context, p, host):
    """Create the Moisture object for `host` (replacing any previous one)."""
    if "interface" not in bpy.types.NodeTree.bl_rna.properties:
        raise RuntimeError("the moisture shell needs Blender 4.0 or newer")
    # Build the new shell first and only then retire the old one, so a failure
    # leaves the previous shell exactly as it was.
    me = obj = None
    try:
        mat = ensure_moisture_material(p)
        ng = ensure_moisture_group(mat)
        dims = host.dimensions
        size = max(dims.x, dims.y, dims.z)
        dist = max(MOISTURE_OFFSET_FRACTION * (size if size > 0 else 1.0),
                   MOISTURE_OFFSET_MIN)

        me = bpy.data.meshes.new("Moisture")    # empty: geometry comes from GN
        obj = bpy.data.objects.new("Moisture", me)
        obj["is_droplets_moisture"] = True
        obj["droplet_source"] = host.name
        obj.visible_shadow = False              # haze must not shade the scene
        context.collection.objects.link(obj)
        mod = obj.modifiers.new("Moisture Shell", 'NODES')
        mod.node_group = ng
        ids = {i.name: i.identifier for i in ng.interface.items_tree
               if i.item_type == 'SOCKET' and i.in_out == 'INPUT'}
        _set_gn_input(mod, ids["Host"], host)
        _set_gn_input(mod, ids["Distance"], dist)
        obj.update_tag()
        remove_moisture(host, keep=obj)
        _tidy_name(obj, "Moisture")
    except BaseException:
        _discard(obj, me, None)
        _gc_moisture_resources()                # drop what this attempt created
        raise
    return obj


def _tidy_name(obj, base):
    """Give a freshly built replacement its plain name once the old one is gone."""
    if obj.name != base and bpy.data.objects.get(base) is None:
        obj.name = base


def cleanup_unused_addon_data():
    """Remove add-on-owned materials and node groups that nothing uses.

    Only datablocks carrying one of our own markers are ever considered, and
    only when they have no users (a fake user counts as a user), so a user's
    own materials and node groups are never touched. Returns the count.
    """
    mat_keys = (OWNER_KEY, "_droplet_moisture", "_droplet_film",
                "_droplet_coldhaze")
    grp_keys = ("_droplet_mat_version", "_droplet_flow_gn",
                "_droplet_moisture_gn", "_droplet_coldhaze_gn",
                "_droplet_formation_gn")
    removed = 0
    changed = True
    while changed:                  # a group frees the material it points at
        changed = False
        for m in list(bpy.data.materials):
            if m.users == 0 and any(m.get(k) for k in mat_keys):
                bpy.data.materials.remove(m)
                removed += 1
                changed = True
        for g in list(bpy.data.node_groups):
            if g.users == 0 and any(g.get(k) is not None for k in grp_keys):
                bpy.data.node_groups.remove(g)
                removed += 1
                changed = True
    return removed


def update_moisture(self, context):
    mat = _find_flagged(bpy.data.materials, "_droplet_moisture")
    if mat is not None and mat.node_tree is not None:
        _update_moisture_inputs(mat, self)


def _build_film_nodes(mat):
    nt = mat.node_tree
    nt.nodes.clear()    # safe: only ever called on a material we flagged
    N, L = nt.nodes, nt.links

    def value(name, loc):
        n = N.new("ShaderNodeValue")
        n.name = n.label = name
        n.location = loc
        return n

    def math(op, loc, a=None, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        n.location = loc
        if a is not None:
            n.inputs[0].default_value = a
        if b is not None:
            n.inputs[1].default_value = b
        return n

    strength = value("FilmStrength", (-900, -260))
    relief = value("FilmRelief", (-900, -380))
    scale = value("FilmNoiseScale", (-900, 120))

    attr = N.new("ShaderNodeAttribute")
    attr.attribute_type = 'GEOMETRY'
    attr.attribute_name = FILM_ATTR
    attr.location = (-900, 360)

    tc = N.new("ShaderNodeTexCoord")
    tc.location = (-1100, 0)
    noise = N.new("ShaderNodeTexNoise")
    noise.location = (-700, 120)
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.55
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    L.new(scale.outputs[0], noise.inputs["Scale"])

    # Grain: the film is never perfectly even, 55% .. 100% of the mask.
    grain = N.new("ShaderNodeMapRange")
    grain.clamp = True
    grain.location = (-500, 120)
    grain.inputs["From Min"].default_value = 0.30
    grain.inputs["From Max"].default_value = 0.70
    grain.inputs["To Min"].default_value = 0.55
    grain.inputs["To Max"].default_value = 1.0
    L.new(noise.outputs["Fac"], grain.inputs["Value"])

    mask = math('MULTIPLY', (-280, 300))
    mask.name = mask.label = "FilmMask"
    L.new(attr.outputs["Fac"], mask.inputs[0])
    L.new(grain.outputs["Result"], mask.inputs[1])

    a1 = math('MULTIPLY', (-60, 300))
    a2 = math('MULTIPLY', (120, 300), b=FILM_MAX_ALPHA, clamp=True)
    L.new(mask.outputs[0], a1.inputs[0])
    L.new(strength.outputs[0], a1.inputs[1])
    L.new(a1.outputs[0], a2.inputs[0])

    # The mask is also the height map: lit edges and soft relief.
    bump = N.new("ShaderNodeBump")
    bump.location = (-60, -120)
    bump.inputs["Distance"].default_value = FILM_BUMP_DISTANCE
    L.new(relief.outputs[0], bump.inputs["Strength"])
    L.new(mask.outputs[0], bump.inputs["Height"])

    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 160)
    bsdf.inputs["Base Color"].default_value = (0.94, 0.97, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["IOR"].default_value = 1.333
    for tname in ("Transmission Weight", "Transmission"):
        if tname in bsdf.inputs:
            bsdf.inputs[tname].default_value = 1.0
            break
    for sname in ("Specular IOR Level", "Specular"):
        if sname in bsdf.inputs:
            bsdf.inputs[sname].default_value = 0.5
            break
    L.new(a2.outputs[0], bsdf.inputs["Alpha"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # A film this thin must not shade the scene: transparent to shadow rays.
    transp = N.new("ShaderNodeBsdfTransparent")
    transp.location = (180, -200)
    lp = N.new("ShaderNodeLightPath")
    lp.location = (180, -340)
    mix = N.new("ShaderNodeMixShader")
    mix.location = (460, 100)
    L.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    L.new(bsdf.outputs["BSDF"], mix.inputs[1])
    L.new(transp.outputs["BSDF"], mix.inputs[2])

    out = N.new("ShaderNodeOutputMaterial")
    out.name = "FilmOutput"
    out.location = (700, 100)
    L.new(mix.outputs["Shader"], out.inputs["Surface"])

    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'DITHERED'
    elif hasattr(mat, "blend_method"):
        try:
            mat.blend_method = 'BLEND'
        except TypeError:
            pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = 'NONE'
        except TypeError:
            pass


def _update_film_inputs(mat, p):
    N = mat.node_tree.nodes
    for node_name, v in (
            ("FilmStrength", p.film_strength),
            ("FilmRelief", p.film_relief),
            ("FilmNoiseScale",
             1.0 / max(FILM_GRAIN_SCALE * p.max_radius, 1e-6))):
        node = N.get(node_name)
        if node is not None:
            node.outputs[0].default_value = v


def ensure_film_material(p):
    """Return the addon-owned trail-film material, built once, values updated."""
    mat = _find_flagged(bpy.data.materials, "_droplet_film")
    if mat is None:
        mat = bpy.data.materials.new(FILM_MAT_NAME)       # never reuses a user's
    mat.use_nodes = True
    if (mat.get("_droplet_film") != FILM_MAT_VERSION
            or mat.node_tree.nodes.get("FilmOutput") is None):
        _build_film_nodes(mat)
        mat["_droplet_film"] = FILM_MAT_VERSION
    _update_film_inputs(mat, p)
    return mat


def update_film(self, context):
    mat = _find_flagged(bpy.data.materials, "_droplet_film")
    if mat is not None and mat.node_tree is not None:
        _update_film_inputs(mat, self)


# ----------------------------------------------------------------------------
# Cold haze: a soft, connected condensation layer that can form over time.
#
# Deliberately separate from Base Moisture: its own shell object, Geometry
# Nodes group, material and flags. Nothing here edits the moisture group or
# material, and nothing touches the droplet materials.
# ----------------------------------------------------------------------------
HAZE_MAT_NAME = "Droplet_ColdHaze"
HAZE_GROUP_NAME = "DropletColdHazeShell"
HAZE_MAT_VERSION = 4                 # bump to rebuild flagged haze materials
HAZE_OFFSET_FRACTION = 0.0008        # shell offset, fraction of target size
HAZE_OFFSET_MIN = 2e-4               # (above the moisture shell, so both can coexist)
HAZE_MAX_ALPHA = 0.6                 # alpha ceiling: objects stay readable through it
HAZE_STRETCH = (0.38, 0.62)          # noise range stretched to 0..1
HAZE_WIDTH_MIN, HAZE_WIDTH_SPAN = 0.06, 0.60   # edge width: Softness 0 .. 1
HAZE_ONSET_SCALE = 0.6               # formation-order noise vs patch noise
HAZE_FINE_MULT = 12.0                # micro texture frequency, x patch frequency
HAZE_GRAIN_MULT = 60.0               # finest grain frequency, x patch frequency
HAZE_TINT_THIN = (0.70, 0.82, 0.94, 1.0)    # thin haze: cool blue-grey
HAZE_TINT_DENSE = (0.90, 0.95, 1.0, 1.0)    # dense haze: pale, never pure white
HAZE_TRAIL_ATTR = "haze_trail"       # per-point trail proximity, written by the shell
HAZE_FACE_BUDGETS = (150000, 400000, 1200000)   # Trail Detail 1..3: shell faces
HAZE_NEAR_FRACTION = 0.35            # assumed share of faces near trails
HAZE_CRYSTAL_MULT = 100.0            # frost-crystal frequency, x patch frequency
HAZE_BUMP_FRACTION = 0.003           # grain relief height, fraction of target size
HAZE_SIZE_ATTR = "haze_inv_size"     # per-shell custom property read by the shader
HAZE_PROGRESS_PATH = 'nodes["HazeProgress"].outputs[0].default_value'


def _build_haze_nodes(mat):
    nt = mat.node_tree
    nt.nodes.clear()    # safe: only ever called on a material we flagged
    N, L = nt.nodes, nt.links

    def value(name, loc):
        n = N.new("ShaderNodeValue")
        n.name = n.label = name
        n.location = loc
        return n

    def math(op, loc, a=None, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        n.location = loc
        if a is not None:
            n.inputs[0].default_value = a
        if b is not None:
            n.inputs[1].default_value = b
        return n

    def noise(loc, detail, dims='3D', distortion=0.0):
        n = N.new("ShaderNodeTexNoise")
        n.location = loc
        n.noise_dimensions = dims
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.6
        if distortion:
            n.inputs["Distortion"].default_value = distortion
        return n

    def map_range(loc, lo=None, hi=None, smooth=False):
        n = N.new("ShaderNodeMapRange")
        n.clamp = True
        if smooth:
            n.interpolation_type = 'SMOOTHSTEP'
        n.location = loc
        if lo is not None:
            n.inputs["From Min"].default_value = lo
        if hi is not None:
            n.inputs["From Max"].default_value = hi
        return n

    intensity = value("HazeIntensity", (-1900, -300))
    lo = value("HazeLo", (-1900, -420))          # coverage threshold, low edge
    hi = value("HazeHi", (-1900, -540))          # coverage threshold, high edge
    patch = value("HazePatch", (-1900, 300))     # 1 / patch size (target-relative)
    micro = value("HazeMicro", (-1900, -660))
    variation = value("HazeVariation", (-1900, -780))
    progress = value("HazeProgress", (-1900, -900))   # 0..1; driven when animated
    seed_w = value("HazeSeedW", (-1900, 100))
    clear_v = value("HazeClear", (-1900, -1020))      # trail clearing strength
    rim_v = value("HazeRim", (-1900, -1140))          # frost build-up at trail edges
    streak_z = value("HazeStreakZ", (-1900, -1260))   # vertical stretch of the noise
    grad_v = value("HazeGradient", (-1900, -1380))    # denser at the bottom

    # Per-shell scale: 1 / target size, so one shared material suits any host.
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_type = 'OBJECT'
    attr.attribute_name = '["%s"]' % HAZE_SIZE_ATTR
    attr.location = (-1900, 480)
    base = math('MULTIPLY', (-1700, 400))
    L.new(attr.outputs["Fac"], base.inputs[0])
    L.new(patch.outputs[0], base.inputs[1])
    scales = {}
    for key, mult, y in (("onset", HAZE_ONSET_SCALE, 220), ("med", 4.0, 60),
                         ("fine", HAZE_FINE_MULT, -100),
                         ("grain", HAZE_GRAIN_MULT, -260),
                         ("crystal", HAZE_CRYSTAL_MULT, -420)):
        sc = math('MULTIPLY', (-1700, y), b=mult)
        L.new(base.outputs[0], sc.inputs[0])
        scales[key] = sc
    seed_w2 = math('ADD', (-1700, 120), b=13.7)
    L.new(seed_w.outputs[0], seed_w2.inputs[0])

    # World-space coordinates, optionally stretched vertically so patches and
    # mottling run in gravity-aligned streaks, like frost on a cold can.
    tc = N.new("ShaderNodeTexCoord")
    tc.location = (-1700, 640)
    zs = N.new("ShaderNodeCombineXYZ")
    zs.location = (-1700, 560)
    zs.inputs["X"].default_value = 1.0
    zs.inputs["Y"].default_value = 1.0
    L.new(streak_z.outputs[0], zs.inputs["Z"])
    vstr = N.new("ShaderNodeVectorMath")
    vstr.operation = 'MULTIPLY'
    vstr.location = (-1500, 600)
    L.new(tc.outputs["Object"], vstr.inputs[0])
    L.new(zs.outputs["Vector"], vstr.inputs[1])

    n_patch = noise((-1300, 400), 6.0, '4D', 0.5)    # domain-warped: organic edges
    n_med = noise((-1300, 150), 4.0)                 # mid-scale breakup of the edges
    n_onset = noise((-1300, -100), 2.0, '4D')        # which areas form first
    n_fine = noise((-1300, -350), 3.0)               # fine moisture variation
    n_grain = noise((-1300, -600), 2.0)              # finest grain (isotropic)
    vor = N.new("ShaderNodeTexVoronoi")              # frost crystals
    vor.voronoi_dimensions = '3D'
    vor.feature = 'F1'
    vor.location = (-1300, -850)
    for n in (n_patch, n_med, n_onset, n_fine):
        L.new(vstr.outputs["Vector"], n.inputs["Vector"])
    L.new(tc.outputs["Object"], n_grain.inputs["Vector"])
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    L.new(base.outputs[0], n_patch.inputs["Scale"])
    L.new(scales["med"].outputs[0], n_med.inputs["Scale"])
    L.new(scales["onset"].outputs[0], n_onset.inputs["Scale"])
    L.new(scales["fine"].outputs[0], n_fine.inputs["Scale"])
    L.new(scales["grain"].outputs[0], n_grain.inputs["Scale"])
    L.new(scales["crystal"].outputs[0], vor.inputs["Scale"])
    L.new(seed_w.outputs[0], n_patch.inputs["W"])
    L.new(seed_w2.outputs[0], n_onset.inputs["W"])

    # Patch field: broad warped noise + mid breakup, stretched to ~0..1, then
    # a soft coverage threshold.
    pm = math('MULTIPLY', (-1050, 420), b=0.72)
    L.new(n_patch.outputs["Fac"], pm.inputs[0])
    mm = math('MULTIPLY', (-1050, 260), b=0.28)
    L.new(n_med.outputs["Fac"], mm.inputs[0])
    psum = math('ADD', (-870, 340))
    L.new(pm.outputs[0], psum.inputs[0])
    L.new(mm.outputs[0], psum.inputs[1])
    # Vertical gradient: shift the field so the haze is thicker toward the
    # bottom of the target (world Z, using per-shell height props).
    za0 = N.new("ShaderNodeAttribute")
    za0.attribute_type = 'OBJECT'
    za0.attribute_name = '["haze_z0"]'
    za0.location = (-1300, 960)
    za1 = N.new("ShaderNodeAttribute")
    za1.attribute_type = 'OBJECT'
    za1.attribute_name = '["haze_inv_h"]'
    za1.location = (-1300, 840)
    sepz = N.new("ShaderNodeSeparateXYZ")
    sepz.location = (-1300, 720)
    L.new(tc.outputs["Object"], sepz.inputs[0])
    zsub = math('SUBTRACT', (-1100, 900))
    L.new(sepz.outputs["Z"], zsub.inputs[0])
    L.new(za0.outputs["Fac"], zsub.inputs[1])
    zn = math('MULTIPLY', (-920, 900), clamp=True)
    L.new(zsub.outputs[0], zn.inputs[0])
    L.new(za1.outputs["Fac"], zn.inputs[1])
    zg1 = math('SUBTRACT', (-740, 900), a=0.5)
    L.new(zn.outputs[0], zg1.inputs[1])
    zg2 = math('MULTIPLY', (-560, 900))
    L.new(zg1.outputs[0], zg2.inputs[0])
    L.new(grad_v.outputs[0], zg2.inputs[1])
    zg3 = math('MULTIPLY', (-380, 900), b=0.5)
    L.new(zg2.outputs[0], zg3.inputs[0])
    psum2 = math('ADD', (-700, 560))
    L.new(psum.outputs[0], psum2.inputs[0])
    L.new(zg3.outputs[0], psum2.inputs[1])
    f = map_range((-690, 340), *HAZE_STRETCH)
    L.new(psum2.outputs[0], f.inputs["Value"])
    m = map_range((-480, 340), smooth=True)
    L.new(f.outputs["Result"], m.inputs["Value"])
    L.new(lo.outputs[0], m.inputs["From Min"])
    L.new(hi.outputs[0], m.inputs["From Max"])

    # Formation order: dense patch cores first, plus independent noise.
    o = map_range((-1050, -100), *HAZE_STRETCH)
    L.new(n_onset.outputs["Fac"], o.inputs["Value"])
    core = math('MULTIPLY_ADD', (-870, -100), b=-0.5)      # 0.5 * (1 - f)
    core.inputs[2].default_value = 0.5
    L.new(f.outputs["Result"], core.inputs[0])
    onset = math('MULTIPLY_ADD', (-690, -100), b=0.5, clamp=True)
    L.new(o.outputs["Result"], onset.inputs[0])
    L.new(core.outputs[0], onset.inputs[2])

    # Local formation: P*(1+V) - V*onset.
    one_v = math('ADD', (-540, -300), b=1.0)
    L.new(variation.outputs[0], one_v.inputs[0])
    pmul = math('MULTIPLY', (-340, -300))
    L.new(progress.outputs[0], pmul.inputs[0])
    L.new(one_v.outputs[0], pmul.inputs[1])
    vo = math('MULTIPLY', (-340, -140))
    L.new(variation.outputs[0], vo.inputs[0])
    L.new(onset.outputs[0], vo.inputs[1])
    a = math('SUBTRACT', (-140, -200))
    L.new(pmul.outputs[0], a.inputs[0])
    L.new(vo.outputs[0], a.inputs[1])
    local = map_range((60, -200), 0.0, 1.0, smooth=True)
    L.new(a.outputs[0], local.inputs["Value"])

    # Micro texture: fine mottling + grain + crystals inside the haze.
    nf = math('MULTIPLY', (-1050, -400), b=0.40)
    L.new(n_fine.outputs["Fac"], nf.inputs[0])
    ng = math('MULTIPLY', (-1050, -560), b=0.25)
    L.new(n_grain.outputs["Fac"], ng.inputs[0])
    cry = map_range((-1050, -860), 0.05, 0.75)
    L.new(vor.outputs["Distance"], cry.inputs["Value"])
    cr3 = math('MULTIPLY', (-870, -860), b=0.35)
    L.new(cry.outputs["Result"], cr3.inputs[0])
    gs1 = math('ADD', (-870, -480))
    L.new(nf.outputs[0], gs1.inputs[0])
    L.new(ng.outputs[0], gs1.inputs[1])
    gs2 = math('ADD', (-690, -560))
    L.new(gs1.outputs[0], gs2.inputs[0])
    L.new(cr3.outputs[0], gs2.inputs[1])
    g = map_range((-510, -560), 0.3, 0.7)
    L.new(gs2.outputs[0], g.inputs["Value"])
    inv_m = math('SUBTRACT', (-510, -760), a=1.0)
    L.new(micro.outputs[0], inv_m.inputs[1])
    gf = math('MULTIPLY_ADD', (-300, -560))                # 1 - M + M*g
    L.new(g.outputs["Result"], gf.inputs[0])
    L.new(micro.outputs[0], gf.inputs[1])
    L.new(inv_m.outputs[0], gf.inputs[2])

    # Trail clearing. The shell writes `haze_trail`: 1 on a trail, falling to 0
    # across its edge. Haze is wiped there, frost builds up along the edge,
    # and the wiped strip is wetter (glossier).
    tattr = N.new("ShaderNodeAttribute")
    tattr.attribute_type = 'GEOMETRY'
    tattr.attribute_name = HAZE_TRAIL_ATTR
    tattr.location = (-300, 760)
    cc = math('MULTIPLY', (-100, 760))
    L.new(tattr.outputs["Fac"], cc.inputs[0])
    L.new(clear_v.outputs[0], cc.inputs[1])
    omc = math('SUBTRACT', (-100, 620), a=1.0)
    L.new(tattr.outputs["Fac"], omc.inputs[1])
    r1 = math('MULTIPLY', (100, 620))                      # peaks at the edge
    L.new(tattr.outputs["Fac"], r1.inputs[0])
    L.new(omc.outputs[0], r1.inputs[1])
    r2 = math('MULTIPLY', (280, 620))
    L.new(r1.outputs[0], r2.inputs[0])
    L.new(rim_v.outputs[0], r2.inputs[1])
    r3 = math('MULTIPLY', (460, 620), b=2.4)
    L.new(r2.outputs[0], r3.inputs[0])
    r4 = math('MULTIPLY', (640, 620))                      # only where haze is
    L.new(r3.outputs[0], r4.inputs[0])
    L.new(m.outputs["Result"], r4.inputs[1])
    keepc = math('SUBTRACT', (100, 780), a=1.0)
    L.new(cc.outputs[0], keepc.inputs[1])
    dc = math('MULTIPLY', (280, 780))
    L.new(m.outputs["Result"], dc.inputs[0])
    L.new(keepc.outputs[0], dc.inputs[1])
    dens = math('ADD', (820, 700), clamp=True)
    L.new(dc.outputs[0], dens.inputs[0])
    L.new(r4.outputs[0], dens.inputs[1])

    # Alpha = density x formation x mottling x intensity, capped.
    a1 = math('MULTIPLY', (1000, 300))
    L.new(dens.outputs[0], a1.inputs[0])
    L.new(local.outputs["Result"], a1.inputs[1])
    a2 = math('MULTIPLY', (1180, 300))
    L.new(a1.outputs[0], a2.inputs[0])
    L.new(gf.outputs[0], a2.inputs[1])
    a3 = math('MULTIPLY', (1360, 300))
    L.new(a2.outputs[0], a3.inputs[0])
    L.new(intensity.outputs[0], a3.inputs[1])
    a4 = math('MULTIPLY', (1540, 300), b=HAZE_MAX_ALPHA, clamp=True)
    L.new(a3.outputs[0], a4.inputs[0])

    # Roughness: mottled, and glossier on wiped strips.
    gm = math('MULTIPLY', (-300, -760))
    L.new(g.outputs["Result"], gm.inputs[0])
    L.new(micro.outputs[0], gm.inputs[1])
    rough = math('MULTIPLY_ADD', (-100, -760), b=-0.25, clamp=True)
    rough.inputs[2].default_value = 0.55
    L.new(gm.outputs[0], rough.inputs[0])
    wetk = math('MULTIPLY_ADD', (100, -900), b=-0.6)
    wetk.inputs[2].default_value = 1.0
    L.new(cc.outputs[0], wetk.inputs[0])
    rough2 = math('MULTIPLY', (300, -760))
    L.new(rough.outputs[0], rough2.inputs[0])
    L.new(wetk.outputs[0], rough2.inputs[1])

    # Grain relief so frost catches light like fine crystals.
    bstr = math('MULTIPLY', (-100, -1000), b=0.8)
    L.new(micro.outputs[0], bstr.inputs[0])
    bdist = math('DIVIDE', (-100, -1140), a=HAZE_BUMP_FRACTION)
    L.new(attr.outputs["Fac"], bdist.inputs[1])
    bump = N.new("ShaderNodeBump")
    bump.location = (300, -1000)
    L.new(g.outputs["Result"], bump.inputs["Height"])
    L.new(bstr.outputs[0], bump.inputs["Strength"])
    L.new(bdist.outputs[0], bump.inputs["Distance"])

    # Colour: thin haze is cool blue-grey, dense haze is pale (not white).
    tint = N.new("ShaderNodeMixRGB")
    tint.location = (1000, 60)
    tint.inputs["Color1"].default_value = HAZE_TINT_THIN
    tint.inputs["Color2"].default_value = HAZE_TINT_DENSE
    L.new(dens.outputs[0], tint.inputs["Fac"])

    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (1750, 200)
    bsdf.inputs["IOR"].default_value = 1.33
    for sname in ("Specular IOR Level", "Specular"):
        if sname in bsdf.inputs:
            bsdf.inputs[sname].default_value = 0.5
            break
    L.new(tint.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(rough2.outputs[0], bsdf.inputs["Roughness"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    L.new(a4.outputs[0], bsdf.inputs["Alpha"])

    out = N.new("ShaderNodeOutputMaterial")
    out.name = "HazeOutput"
    out.location = (2050, 200)
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'DITHERED'
    elif hasattr(mat, "blend_method"):
        try:
            mat.blend_method = 'BLEND'
        except TypeError:
            pass
    if hasattr(mat, "show_transparent_back"):
        mat.show_transparent_back = False
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = 'NONE'
        except TypeError:
            pass


def _apply_haze_timing(mat, p):
    """Static: progress fixed at 1. Animated: a driver on the progress value.

    The driver is a simple expression, (frame - start) / time, so it needs no
    script permission, and the haze material is the only thing it touches.
    """
    nt = mat.node_tree
    node = nt.nodes.get("HazeProgress")
    if node is None:
        return
    ad = nt.animation_data
    if ad is not None:
        for fc in list(ad.drivers):
            if fc.data_path == HAZE_PROGRESS_PATH:
                ad.drivers.remove(fc)
    sock = node.outputs[0]
    if p.haze_mode != 'ANIMATED':
        sock.default_value = 1.0
        return
    sock.default_value = 0.0
    fc = sock.driver_add("default_value")
    drv = fc.driver
    drv.type = 'SCRIPTED'
    start = int(p.haze_form_start)
    dur = max(1, int(p.haze_form_time))
    drv.expression = f"(frame - {start}) / {dur}"


def _update_haze_inputs(mat, p):
    width = HAZE_WIDTH_MIN + HAZE_WIDTH_SPAN * min(max(p.haze_softness, 0.0), 1.0)
    cov = min(max(p.haze_coverage, 0.0), 1.0)
    lo = 1.0 - cov * (1.0 + width)     # cov 0 -> nothing, cov 1 -> everywhere
    values = (
        ("HazeIntensity", p.haze_intensity),
        ("HazeLo", lo),
        ("HazeHi", lo + width),
        ("HazePatch", 1.0 / max(p.haze_patch_scale, 1e-3)),
        ("HazeMicro", p.haze_micro),
        ("HazeVariation", p.haze_form_variation),
        ("HazeSeedW", (int(p.seed) % 1000) * 0.371),
        ("HazeGradient", p.haze_gradient),
        ("HazeClear", p.haze_clear_strength),
        ("HazeRim", p.haze_rim),
        ("HazeStreakZ", 1.0 - 0.75 * min(max(p.haze_streak, 0.0), 1.0)),
    )
    N = mat.node_tree.nodes
    for node_name, v in values:
        node = N.get(node_name)
        if node is not None:
            node.outputs[0].default_value = v
    _apply_haze_timing(mat, p)


def ensure_haze_material(p):
    """Return the addon-owned cold-haze material, built once, values updated."""
    mat = _find_flagged(bpy.data.materials, "_droplet_coldhaze")
    if mat is None:
        mat = bpy.data.materials.new(HAZE_MAT_NAME)       # never reuses a user's
    mat.use_nodes = True
    if (mat.get("_droplet_coldhaze") != HAZE_MAT_VERSION
            or mat.node_tree.nodes.get("HazeOutput") is None):
        _build_haze_nodes(mat)
        mat["_droplet_coldhaze"] = HAZE_MAT_VERSION
    _update_haze_inputs(mat, p)
    return mat


def _value_input(node, name):
    """The float input called `name` (Store Named Attribute has one per type)."""
    for i in node.inputs:
        if i.name == name and i.type == 'VALUE':
            return i
    raise KeyError(name)


def make_haze_group(mat, host, dist, size, face, p, flow_obj=None, level=0):
    """A small Geometry Nodes group for one haze shell.

    Pipeline: evaluated host surface -> (faces near trails are separated and
    subdivided linearly, so they stay on the host's own faces) -> pushed along
    the normals by `dist` -> per-point `haze_trail` written from the distance
    to the trail geometry (Droplets_Flow, evaluated at the current frame, so
    the wiped strip appears as each droplet passes) -> haze material.
    Target and distances live inside the group: no modifier custom inputs.
    """
    w = p.haze_clear_width * size
    sf = max(p.haze_clear_soft * size, 1e-6)
    thr = w + sf + face
    ng = bpy.data.node_groups.new(f"{HAZE_GROUP_NAME}_{host.name}",
                                  'GeometryNodeTree')
    try:
        ng["_droplet_coldhaze_gn"] = True
        ng["haze_size"] = float(size)
        ng["haze_face"] = float(face)
        _group_socket(ng, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
        N, L = ng.nodes, ng.links
        N.clear()

        def value(name, v, loc):
            n = N.new("ShaderNodeValue")
            n.name = n.label = name
            n.location = loc
            n.outputs[0].default_value = v
            return n

        def mth(op, a, b=None, clamp=False, loc=(0, 0)):
            n = N.new("ShaderNodeMath")
            n.operation = op
            n.use_clamp = clamp
            n.location = loc
            for idx, val in ((0, a), (1, b)):
                if val is None:
                    continue
                if isinstance(val, (int, float)):
                    n.inputs[idx].default_value = val
                else:
                    L.new(val, n.inputs[idx])
            return n.outputs[0]

        gout = N.new("NodeGroupOutput")
        gout.location = (1500, 0)
        info = N.new("GeometryNodeObjectInfo")
        info.transform_space = 'RELATIVE'   # shell sits at identity: world space
        info.location = (-1000, 100)
        info.inputs["Object"].default_value = host
        geo = info.outputs["Geometry"]

        tgeo = None
        if flow_obj is not None:
            tinfo = N.new("GeometryNodeObjectInfo")
            tinfo.transform_space = 'RELATIVE'
            tinfo.location = (-1000, -500)
            tinfo.inputs["Object"].default_value = flow_obj
            tgeo = tinfo.outputs["Geometry"]

        def proximity(loc):
            prox = N.new("GeometryNodeProximity")
            prox.target_element = 'FACES'   # distance 0 inside the trail strip
            prox.location = loc
            L.new(tgeo, prox.inputs["Target"])
            return prox.outputs["Distance"]

        if tgeo is not None and level > 0:
            thr_v = value("HazeNearThr", thr, (-800, -300))
            near = mth('LESS_THAN', proximity((-800, -500)), thr_v.outputs[0],
                       loc=(-600, -450))
            sep = N.new("GeometryNodeSeparateGeometry")
            sep.domain = 'FACE'
            sep.location = (-420, 100)
            L.new(geo, sep.inputs["Geometry"])
            L.new(near, sep.inputs["Selection"])
            sub = N.new("GeometryNodeSubdivideMesh")
            sub.location = (-200, 160)
            sub.inputs["Level"].default_value = int(level)
            L.new(sep.outputs["Selection"], sub.inputs["Mesh"])
            join = N.new("GeometryNodeJoinGeometry")
            join.location = (20, 100)
            L.new(sub.outputs["Mesh"], join.inputs["Geometry"])
            L.new(sep.outputs["Inverted"], join.inputs["Geometry"])
            geo = join.outputs["Geometry"]

        nrm = N.new("GeometryNodeInputNormal")
        nrm.location = (20, -150)
        push = N.new("ShaderNodeVectorMath")
        push.operation = 'SCALE'
        push.location = (220, -150)
        push.inputs["Scale"].default_value = dist
        setpos = N.new("GeometryNodeSetPosition")
        setpos.location = (420, 50)
        L.new(nrm.outputs["Normal"], push.inputs[0])
        L.new(geo, setpos.inputs["Geometry"])
        L.new(push.outputs["Vector"], setpos.inputs["Offset"])

        store = N.new("GeometryNodeStoreNamedAttribute")
        store.data_type = 'FLOAT'
        store.domain = 'POINT'
        store.location = (900, 50)
        store.inputs["Name"].default_value = HAZE_TRAIL_ATTR
        L.new(setpos.outputs["Geometry"], store.inputs["Geometry"])
        val = _value_input(store, "Value")
        if tgeo is not None:
            wv = value("HazeClearWidth", w, (420, -450))
            sv = value("HazeClearSoft", sf, (420, -600))
            d = proximity((420, -300))
            x = mth('DIVIDE', mth('SUBTRACT', d, wv.outputs[0], loc=(620, -400)),
                    sv.outputs[0], clamp=True, loc=(800, -400))
            t3n = N.new("ShaderNodeMath")          # 3 - 2x
            t3n.operation = 'MULTIPLY_ADD'
            t3n.location = (980, -500)
            L.new(x, t3n.inputs[0])
            t3n.inputs[1].default_value = -2.0
            t3n.inputs[2].default_value = 3.0
            sq = mth('MULTIPLY', x, x, loc=(980, -400))
            sm = mth('MULTIPLY', sq, t3n.outputs[0], loc=(1160, -400))
            L.new(mth('SUBTRACT', 1.0, sm, loc=(1340, -400)), val)
        else:
            val.default_value = 0.0

        setmat = N.new("GeometryNodeSetMaterial")
        setmat.name = "HazeSetMaterial"
        setmat.location = (1200, 50)
        setmat.inputs["Material"].default_value = mat
        L.new(store.outputs["Geometry"], setmat.inputs["Geometry"])
        L.new(setmat.outputs["Geometry"], gout.inputs["Geometry"])
    except BaseException:
        bpy.data.node_groups.remove(ng)
        raise
    return ng


def _find_flow_object(host):
    """Newest Droplets_Flow object generated for `host`, or None."""
    found = None
    for o in bpy.data.objects:
        if (o.get("is_droplets_object") and o.name.startswith("Droplets_Flow")
                and o.get("droplet_source") == host.name):
            found = o
    return found


def _haze_mesh_stats(context, host):
    """(polygon count, typical face size in scene units) of the evaluated host."""
    try:
        me = host.evaluated_get(context.evaluated_depsgraph_get()).data
    except Exception:
        me = host.data
    n = len(me.polygons)
    if n == 0:
        return 0, 0.0
    areas = np.empty(n, dtype=np.float64)
    me.polygons.foreach_get("area", areas)
    sc = abs(float(np.prod(host.matrix_world.to_scale()))) ** (1.0 / 3.0)
    return n, 1.5 * math.sqrt(max(float(areas.mean()), 0.0)) * sc


def _haze_subdiv_level(faces, budget):
    """Subdivision level for the near-trail faces that fits `budget`."""
    level = 0
    while level < 4 and (faces * HAZE_NEAR_FRACTION * 1.5
                         * 4 ** (level + 1)) <= budget:
        level += 1
    return level


def _update_haze_groups(p):
    """Live-update the clearing widths on existing shells."""
    for ng in bpy.data.node_groups:
        if not ng.get("_droplet_coldhaze_gn"):
            continue
        size = float(ng.get("haze_size", 1.0))
        face = float(ng.get("haze_face", 0.0))
        w = p.haze_clear_width * size
        sf = max(p.haze_clear_soft * size, 1e-6)
        for name, v in (("HazeClearWidth", w), ("HazeClearSoft", sf),
                        ("HazeNearThr", w + sf + face)):
            node = ng.nodes.get(name)
            if node is not None:
                node.outputs[0].default_value = v


def _gc_haze_resources():
    """Drop the haze group/material once no cold-haze object remains."""
    if any(o.get("is_droplets_coldhaze") for o in bpy.data.objects):
        return
    for ng in list(bpy.data.node_groups):
        if ng.get("_droplet_coldhaze_gn"):
            bpy.data.node_groups.remove(ng, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.get("_droplet_coldhaze") and m.users == 0:
            bpy.data.materials.remove(m, do_unlink=True)


def remove_haze(host=None, keep=None):
    """Remove cold-haze shells for `host` (all of them if None), except `keep`.
    Returns count."""
    n = 0
    for o in list(bpy.data.objects):
        if not o.get("is_droplets_coldhaze") or o == keep:
            continue
        if host is not None and o.get("droplet_source") != host.name:
            continue
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
        n += 1
    for ng in list(bpy.data.node_groups):        # shell groups nobody uses now
        if ng.get("_droplet_coldhaze_gn") and ng.users == 0:
            bpy.data.node_groups.remove(ng)
    _gc_haze_resources()
    return n


def create_haze_shell(context, p, host):
    """Create the cold-haze object for `host` (replacing any previous one).

    A failure is rolled back and re-raised as RuntimeError naming the step.
    """
    if "interface" not in bpy.types.NodeTree.bl_rna.properties:
        raise RuntimeError("the cold haze shell needs Blender 4.0 or newer")
    me = obj = ng = None
    step = "removing the previous shell"
    try:
        # The old shell is retired only after the new one is built (below),
        # so a failure here leaves the previous haze untouched.
        step = "building the haze material"
        mat = ensure_haze_material(p)
        step = "measuring the target"
        dims = host.dimensions
        size = max(dims.x, dims.y, dims.z)
        size = size if size > 0 else 1.0
        dist = max(HAZE_OFFSET_FRACTION * size, HAZE_OFFSET_MIN)
        step = "finding the trails"
        flow_obj = _find_flow_object(host)
        faces, face = _haze_mesh_stats(context, host)
        budget = HAZE_FACE_BUDGETS[min(max(int(p.haze_detail), 1), 3) - 1]
        level = _haze_subdiv_level(faces, budget) if flow_obj is not None else 0
        step = "building the shell node group"
        ng = make_haze_group(mat, host, dist, size, face, p, flow_obj, level)
        step = "creating the shell object"
        me = bpy.data.meshes.new("ColdHaze")     # empty: geometry comes from GN
        obj = bpy.data.objects.new("ColdHaze", me)
        step = "tagging the shell object"
        obj["is_droplets_coldhaze"] = True
        obj["droplet_source"] = host.name
        obj[HAZE_SIZE_ATTR] = 1.0 / size         # read by the shader
        zs = [(host.matrix_world @ Vector(c)).z for c in host.bound_box]
        obj["haze_z0"] = float(min(zs))          # for the vertical gradient
        obj["haze_inv_h"] = 1.0 / max(max(zs) - min(zs), 1e-6)
        obj.visible_shadow = False               # haze must not shade the scene
        step = "linking the shell object"
        context.collection.objects.link(obj)
        step = "adding the shell modifier"
        mod = obj.modifiers.new("Cold Haze Shell", 'NODES')
        mod.node_group = ng
        obj.hide_viewport = obj.hide_render = not p.haze_enable
        obj.update_tag()
        step = "removing the previous shell"
        remove_haze(host, keep=obj)
        _tidy_name(obj, "ColdHaze")
    except BaseException as exc:
        _discard(obj, me, ng)
        _gc_haze_resources()                    # drop what this attempt created
        if isinstance(exc, Exception):
            raise RuntimeError(f"{step}: {exc}") from exc
        raise
    return obj


def update_haze(self, context):
    mat = _find_flagged(bpy.data.materials, "_droplet_coldhaze")
    if mat is not None and mat.node_tree is not None:
        _update_haze_inputs(mat, self)
    _update_haze_groups(self)


def update_haze_enable(self, context):
    """The master switch hides/shows existing shells; it never rebuilds them."""
    for o in bpy.data.objects:
        if o.get("is_droplets_coldhaze"):
            o.hide_viewport = o.hide_render = not self.haze_enable


# ----------------------------------------------------------------------------
# Properties
# ----------------------------------------------------------------------------
class DropletProps(bpy.types.PropertyGroup):
    density: FloatProperty(
        name="Droplet Density", default=0.35, min=0.01, max=1.0,
        subtype='FACTOR',
        description="Target surface coverage relative to mesh area, droplet "
                    "size, and spacing (0.01 = sparse, 1.0 = very dense)",
    )
    clustering: FloatProperty(
        name="Clustering", default=0.0, min=0.0, max=1.0,
        subtype='FACTOR',
        description="Modulate droplet density with 3D noise for natural "
                    "condensation patches (0 = uniform, 1 = strongly clustered)",
    )
    cluster_streak: FloatProperty(
        name="Band Streak", default=0.0, min=0.0, max=1.0,
        subtype='FACTOR',
        description="Stretch clusters vertically so droplets gather in "
                    "vertical bands with clear glass between (0 = round "
                    "clusters; needs Clustering above 0)",
    )
    cluster_contrast: FloatProperty(
        name="Band Contrast", default=0.0, min=0.0, max=1.0,
        subtype='FACTOR',
        description="Sharpen clusters into dense bands and clear gaps "
                    "(0 = soft, as before; needs Clustering above 0)",
    )
    cluster_scale: FloatProperty(
        name="Cluster Scale", default=5.0, min=0.1, max=100.0,
        description="Spatial frequency of condensation clusters (higher = "
                    "smaller patches)",
    )
    max_droplet_count: IntProperty(
        name="Max Droplet Cap", default=3000, min=1, max=50000,
        description="Safety cap on generated droplets to prevent memory "
                    "exhaustion or UI freezes on large/dense meshes",
    )
    conform_surface: BoolProperty(
        name="Conform to Curvature", default=True,
        description="Project droplet undersides onto curved surfaces via BVH "
                    "(disable for maximum speed on flat surfaces)",
    )
    count: IntProperty(
        name="Calculated Count", default=150, min=1, max=100000,
        description="Internal / backward-compatibility target count derived "
                    "from Density and surface area",
    )
    seed: IntProperty(name="Seed", default=1, min=0)
    main_enable: BoolProperty(
        name="Main Droplets", default=True,
        description="Generate the main water beads (off for moisture or "
                    "microdroplets only)",
    )
    moisture_enable: BoolProperty(
        name="Base Moisture", default=False,
        description="Add a separate Moisture shell object: faint cloudy haze "
                    "that follows the target surface. Never touches the "
                    "target's material",
    )
    moisture_intensity: FloatProperty(
        name="Intensity", default=0.3, min=0.0, max=1.0,
        description="Strength of the haze; keep low so it only supports the "
                    "droplets",
        update=update_moisture,
    )
    moisture_coverage: FloatProperty(
        name="Coverage", default=0.6, min=0.0, max=1.0,
        description="How much of the surface is hazy (0 none, 1 everywhere)",
        update=update_moisture,
    )
    moisture_noise_scale: FloatProperty(
        name="Noise Scale", default=15.0, min=0.5, max=500.0,
        description="Patch size: higher = smaller, finer patches (per scene "
                    "unit)",
        update=update_moisture,
    )
    haze_enable: BoolProperty(
        name="Enable Cold Haze", default=False, update=update_haze_enable,
        description="Soft, connected condensation layer on the target, in its "
                    "own shell object and material (separate from Base "
                    "Moisture and from the droplet materials). Off hides "
                    "existing haze",
    )
    haze_intensity: FloatProperty(
        name="Haze Intensity", default=0.35, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Overall strength. Even at 1 the haze stays see-through "
                    "so the surface and droplets remain readable",
    )
    haze_coverage: FloatProperty(
        name="Coverage", default=0.3, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="How much of the surface becomes hazy (0 none, 1 everywhere)",
    )
    haze_patch_scale: FloatProperty(
        name="Patch Scale", default=0.25, min=0.02, max=2.0,
        update=update_haze,
        description="Size of the cloudy formations, as a fraction of the "
                    "target's largest dimension (higher = bigger patches)",
    )
    haze_softness: FloatProperty(
        name="Softness", default=0.5, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="How gently the haze fades between clear and hazy areas",
    )
    haze_micro: FloatProperty(
        name="Micro Texture", default=0.5, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Fine moisture variation inside the haze (0 = smooth veil)",
    )
    haze_gradient: FloatProperty(
        name="Vertical Gradient", default=0.0, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Haze gets thicker toward the bottom and clears toward "
                    "the top, like fog on a cold window (0 = even). "
                    "Regenerate the haze after changing the target",
    )
    haze_streak: FloatProperty(
        name="Streakiness", default=0.5, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Stretch the frost patterns vertically (gravity-aligned "
                    "streaks, like frost on a cold can). 0 = round patches",
    )
    haze_clear_strength: FloatProperty(
        name="Trail Clearing", default=0.9, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="How completely a flowing droplet wipes the haze from its "
                    "path (needs Flowing droplets; regenerate the haze after "
                    "generating them)",
    )
    haze_clear_width: FloatProperty(
        name="Clear Width", default=0.004, min=0.0, max=0.1,
        update=update_haze,
        description="Extra width of the wiped strip beyond the trail, as a "
                    "fraction of the target's largest dimension (live)",
    )
    haze_clear_soft: FloatProperty(
        name="Edge Softness", default=0.006, min=0.001, max=0.1,
        update=update_haze,
        description="How softly the wiped strip fades back into frost, as a "
                    "fraction of the target's largest dimension (live)",
    )
    haze_rim: FloatProperty(
        name="Edge Frost", default=0.5, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Frost that builds up along the edges of wiped strips, "
                    "which makes the mark read clearly",
    )
    haze_detail: IntProperty(
        name="Trail Detail", default=2, min=1, max=3,
        description="Mesh resolution of the shell around trails (1 fast, 3 "
                    "sharpest). Higher = crisper wiped edges, heavier scene. "
                    "Takes effect when the haze is generated",
    )
    haze_mode: EnumProperty(
        name="Formation", default="STATIC", update=update_haze,
        description="Whether the haze is fully formed or develops over time",
        items=[("STATIC", "Static", "Haze is fully formed at every frame"),
               ("ANIMATED", "Animated",
                "Haze forms gradually, driven by the scene frame")])
    haze_form_time: IntProperty(
        name="Formation Time", default=120, min=1, max=1000000,
        update=update_haze,
        description="Frames the haze takes to develop (Animated)",
    )
    haze_form_start: IntProperty(
        name="Start Frame", default=1, min=0, max=1000000,
        update=update_haze,
        description="Frame where the haze begins to form (Animated)",
    )
    haze_form_variation: FloatProperty(
        name="Formation Variation", default=0.6, min=0.0, max=1.0,
        subtype='FACTOR', update=update_haze,
        description="Randomness in where it develops: 0 = everywhere fades in "
                    "together, 1 = patches form at clearly different times "
                    "(Animated)",
    )
    micro_enable: BoolProperty(
        name="Microdroplets", default=False,
        description="Add fine condensation: many tiny, flat-capped droplets "
                    "with their own size range",
    )
    micro_density: FloatProperty(
        name="Density", default=0.6, min=0.01, max=1.0,
        description="Coverage of the free surface by microdroplets. Scales "
                    "the droplet count linearly (low/medium/high give "
                    "proportionally sparse/medium/dense results); 1.0 is "
                    "close to fully packed",
    )
    micro_size: FloatProperty(
        name="Size", default=0.55, min=0.05, max=1.0,
        description="Largest microdroplet radius as a fraction of the main "
                    "Min Radius",
    )
    micro_size_variation: FloatProperty(
        name="Size Variation", default=0.75, min=0.0, max=0.95,
        description="Spread between the smallest and largest microdroplets. "
                    "About 30% of droplets are medium-sized (upper half of "
                    "the range); the rest are fine",
    )
    micro_max_count: IntProperty(
        name="Micro Cap", default=6000, min=100, max=50000,
        description="Upper limit on microdroplets (each is ~50 faces)",
    )
    min_radius: FloatProperty(name="Min Radius", default=0.01, min=0.0001,
                              unit='LENGTH')
    max_radius: FloatProperty(name="Max Radius", default=0.05, min=0.0001,
                              unit='LENGTH')
    size_bias: FloatProperty(
        name="Small Bias", default=2.0, min=1.0, max=6.0,
        description="Higher values give many small droplets and few large ones")
    behaviour_mode: EnumProperty(
        name="Behaviour", default="STAGNANT",
        description="How each droplet is shaped",
        items=[("STAGNANT", "Stagnant",
                "Round droplets that sit on the surface"),
               ("FLOWING", "Flowing",
                "A few droplets slide down, absorb droplets in their way "
                "and leave a wet trail; the rest stay put")])
    flow_count: IntProperty(
        name="Flowing Droplets", default=60, min=0, max=500,
        description="Flowing mode: how many droplets slide down. They are "
                    "spread across the surface; all others stay put")
    flow_length: FloatProperty(
        name="Flow Length", default=0.35, min=0.05, max=1.0,
        description="How far a droplet runs, as a fraction of the target's "
                    "height (varies per droplet)")
    flow_width: FloatProperty(
        name="Trail Width", default=1.0, min=0.3, max=2.5,
        description="Overall width of the wet trails (1 = default)")
    flow_thin_ratio: FloatProperty(
        name="Thin Trails", default=0.35, min=0.0, max=1.0,
        subtype='FACTOR',
        description="Share of trails that are long, thin and straight; the "
                    "rest are wide and wobbly")
    flow_beads: BoolProperty(
        name="Trail Beads", default=True,
        description="Leave small beads along the edges of each trail")
    flow_bead_density: FloatProperty(
        name="Bead Density", default=0.5, min=0.0, max=2.0,
        description="How many beads each trail leaves behind")
    film_enable: BoolProperty(
        name="Trail Map", default=True,
        description="Add a soft wet film under every trail, rendered as a "
                    "height map (lit edges, soft relief) in its own material")
    film_width: FloatProperty(
        name="Film Width", default=1.0, min=0.5, max=2.5,
        description="Width of the wet film relative to the trail "
                    "(1 = default)")
    film_strength: FloatProperty(
        name="Film Strength", default=0.5, min=0.0, max=1.0,
        subtype='FACTOR', update=update_film,
        description="How visible the wet film is (updates live)")
    film_relief: FloatProperty(
        name="Film Relief", default=0.7, min=0.0, max=1.0,
        subtype='FACTOR', update=update_film,
        description="How strongly the film bends light at its edges "
                    "(updates live)")
    flow_gravity: FloatVectorProperty(
        name="Flow Direction", subtype='DIRECTION', size=3,
        default=(0.0, 0.0, -1.0),
        description="Direction droplets run along the surface (default: "
                    "straight down). Change it for a tilted or rotated target "
                    "so the flow follows the intended 'downhill'")
    flow_gravity_local: BoolProperty(
        name="Relative to Object", default=False,
        description="Rotate Flow Direction with the target object, so a "
                    "tilted or rotated target still flows down its own -Z")
    flow_meander: FloatProperty(
        name="Meander", default=1.0, min=0.0, max=2.5,
        description="How irregularly runs wander from straight downhill "
                    "(0 = straight)")
    flow_stick: FloatProperty(
        name="Stick-Slip", default=0.5, min=0.0, max=1.0, subtype='FACTOR',
        description="Speed variation: slow stretches and brief stalls where "
                    "a droplet hesitates (0 = steady speed)")
    flow_speed: FloatProperty(
        name="Flow Speed", default=1.0, min=0.2, max=4.0,
        description="Higher = faster runs (frames per run = 100 / speed)")
    height: FloatProperty(
        name="Height", default=1.0, min=HEIGHT_MIN, max=HEIGHT_MAX,
        description="Droplet height relative to its radius "
                    "(1 = round sphere, lower = flatter)")
    embed: FloatProperty(
        name="Embed", default=0.5, min=0.0, max=1.0,
        description="How deep the droplet sinks into the surface")
    spacing: FloatProperty(
        name="Spacing", default=0.9, min=MIN_SPACING_EFFECTIVE, max=1.5,
        description="Overlap control. 1 = touching, below 1 = overlap allowed "
                    "(the lowest value is the one the density model plans "
                    "with, so the predicted count matches what placement does)")
    streak: FloatProperty(
        name="Streak", default=1.0, min=1.0, max=MAX_ASPECT,
        description="Stretch bigger droplets downward, as if running "
                    "(1 = off). Limited so no droplet is more than "
                    "3x longer than it is thick")
    streak_jitter: FloatProperty(
        name="Streak Jitter", default=0.3, min=0.0, max=3.14,
        description="Random rotation of the streak direction (radians)")
    segments: IntProperty(name="Segments", default=16, min=6, max=64)
    plane_size: FloatProperty(
        name="Plane Size", default=2.0, min=0.01, unit='LENGTH',
        description="Area used when no mesh is selected")
    add_material: BoolProperty(
        name="Assign Material", default=True,
        description="Assign the droplet material when generating")
    preset: EnumProperty(
        name="Preset", default="WATER", update=update_preset,
        items=[("WATER", "Water", "Clear water"),
               ("DEW", "Morning Dew", "Water with a slight surface haze"),
               ("OIL", "Oil", "Amber oil with volume absorption"),
               ("SYRUP", "Syrup", "Thick, deep amber liquid"),
               ("CUSTOM", "Custom", "Your own values")])
    surface_color: FloatVectorProperty(
        name="Surface Color", subtype='COLOR', size=3, min=0.0, max=1.0,
        default=(1.0, 1.0, 1.0),
        description="Surface tint of the droplet (keep white for clear liquids)",
        update=update_values)
    absorption_color: FloatVectorProperty(
        name="Absorption Color", subtype='COLOR', size=3, min=0.0, max=1.0,
        default=(0.95, 0.99, 1.0),
        description="Color absorbed as light travels through the droplet (Cycles)",
        update=update_values)
    ior: FloatProperty(name="IOR", default=1.333, min=1.0, max=2.5,
                       update=update_values)
    roughness: FloatProperty(name="Roughness", default=0.0, min=0.0, max=1.0,
                             update=update_values)
    transmission: FloatProperty(name="Transmission", default=1.0, min=0.0,
                                max=1.0, update=update_values)
    absorption: FloatProperty(
        name="Absorption Density", default=0.0, min=0.0, max=100.0,
        description="Volume absorption strength in scene units (Cycles; "
                    "depends on droplet size and scene scale)",
        update=update_values)
    max_ray_bounces: IntProperty(
        name="Max Transmission Bounces", default=12, min=0, max=32,
        description="Artistic workaround: blend transmission rays past this "
                    "bounce count to neutral transparent (0 = unlimited; does "
                    "not alter Blender's render bounce settings)",
        update=update_values)
    limit_shadows: FloatProperty(
        name="Limit Shadows", default=0.45, min=0.0, max=1.0,
        description="Rim shadow strength (0 = clear/caustic pass-through, "
                    "1 = full refractive rim shadow)",
        update=update_values)
    eevee_setup: BoolProperty(
        name="EEVEE Refraction", default=True, update=update_eevee,
        description="Enable EEVEE material and scene refraction settings")

    # Read-only diagnostics populated on generation
    diag_surface_area: FloatProperty(
        name="Surface Area", default=0.0, min=0.0, precision=4,
        description="Evaluated world-space surface area of the last run (m^2)",
    )
    diag_target_count: IntProperty(
        name="Target Count", default=0, min=0,
        description="Target droplet count calculated from Density and area",
    )
    diag_placed_count: IntProperty(
        name="Placed Count", default=0, min=0,
        description="Actual droplets placed in the last run",
    )
    diag_micro_target_count: IntProperty(
        name="Micro Target", default=0, min=0,
        description="Microdroplets requested in the last run, after the free "
                    "surface left by the main droplets was taken into account",
    )
    diag_micro_placed_count: IntProperty(
        name="Micro Placed", default=0, min=0,
        description="Microdroplets the collision system actually placed in the "
                    "last run (below the target means the surface is full)",
    )

    # --- Animation (Chunk 4); only used by Generate Animation ---------------
    enable_animation: BoolProperty(
        name="Enable Animation", default=False,
        description="Allow Generate Animation (droplets form over time)")
    anim_mode: EnumProperty(
        name="Mode", default="SEQUENTIAL",
        description="Order in which droplets appear",
        items=[("SEQUENTIAL", "Sequential", "One droplet after another"),
               ("BATCH", "Batch", "Droplets appear in groups"),
               ("PROGRESSIVE", "Progressive",
                "A wetting front sweeps across the surface")])
    anim_style: EnumProperty(
        name="Formation", default="SCALE_UP",
        description="How each droplet appears",
        items=[("INSTANT", "Instant", "Droplet pops in at its start frame"),
               ("SCALE_UP", "Scale Up", "Grows quickly, then settles"),
               ("GRADUAL", "Gradual", "Slow start and end, no popping"),
               ("RANDOMIZED", "Randomized",
                "Gradual, each droplet with its own growth time")])
    anim_start_frame: IntProperty(
        name="Start Frame", default=1, min=0, max=1000000,
        description="Frame of the first droplet")
    anim_frames_per_droplet: IntProperty(
        name="Frames Per Droplet", default=12, min=0, max=10000,
        description="Frames a droplet takes to grow to full size "
                    "(0 = appears instantly)")
    anim_interval: FloatProperty(
        name="Frame Interval", default=2.0, min=0.0, max=10000.0,
        description="Frames between droplets (Sequential) or between "
                    "batches (Batch)")
    anim_random_timing: BoolProperty(
        name="Random Timing", default=True,
        description="Vary start frames; reproducible from the Animation Seed")
    anim_randomness: FloatProperty(
        name="Timing Randomness", default=0.5, min=0.0, max=1.0,
        description="How far start frames may drift (0 = regular, 1 = loose)")
    anim_batch_size: IntProperty(
        name="Batch Size", default=10, min=1, max=100000,
        description="Droplets that appear together (Batch mode)")
    anim_duration: IntProperty(
        name="Animation Duration", default=120, min=0, max=1000000,
        description="Frames over which the whole surface is wetted "
                    "(Progressive mode)")
    anim_seed: IntProperty(
        name="Animation Seed", default=1, min=0,
        description="Seed of the timing randomness only; droplet placement "
                    "and shape use Seed")


# ----------------------------------------------------------------------------
# Density Model & Target Resolution
# ----------------------------------------------------------------------------
def expected_droplet_radius_sq(min_radius, max_radius, size_bias):
    """Exact E[r^2] for r = min_r + (max_r - min_r) * U^size_bias."""
    r_min = max(1e-6, float(min_radius))
    r_max = max(r_min, float(max_radius))
    dr = r_max - r_min
    b = max(1.0, float(size_bias))
    return (
        r_min * r_min
        + 2.0 * r_min * dr / (b + 1.0)
        + (dr * dr) / (2.0 * b + 1.0)
    )


def calculate_target_count(surface_area, p):
    """Convert evaluated surface area, density, size, and spacing to count."""
    if not (math.isfinite(surface_area) and surface_area > 0.0):
        return 0
    density = min(max(float(getattr(p, "density", 0.35)), 0.0), 1.0)
    if density <= 0.0:
        return 0
    coverage = MAX_COVERAGE_FRACTION * (density ** DENSITY_EXPONENT)
    e_r2 = expected_droplet_radius_sq(p.min_radius, p.max_radius, p.size_bias)
    eff_spacing = max(float(p.spacing), MIN_SPACING_EFFECTIVE)
    eff_droplet_area = math.pi * e_r2 * (eff_spacing * eff_spacing)
    if eff_droplet_area <= 0.0:
        return 0
    raw = round((surface_area * coverage) / eff_droplet_area)
    cap = max(1, int(getattr(p, "max_droplet_count", 3000)))
    return max(1, min(raw, cap))


def resolve_target_count(sampler, p):
    """Measure surface area from `sampler` (or fallback plane) and compute count."""
    area = sampler.total_area if sampler is not None else float(p.plane_size) ** 2
    target = calculate_target_count(area, p)
    p.diag_surface_area = max(0.0, float(area))
    p.diag_target_count = target
    if target > 0:
        p.count = target
    return target, area


def _is_generated_object(o):
    """True for any object this addon made (droplets, moisture, cold haze)."""
    return bool(o.get("is_droplets_object") or o.get("is_droplets_moisture")
                or o.get("is_droplets_coldhaze"))


def resolve_source_object(context):
    """Return the target mesh object, refusing to scatter on a Droplets result.

    Returns (source_obj_or_None, error_message_or_None).
    """
    obj = context.active_object
    if obj is None:
        return None, None
    if _is_generated_object(obj):
        src_name = obj.get("droplet_source", "")
        src_obj = bpy.data.objects.get(src_name) if src_name else None
        if (src_obj is not None and src_obj.type == 'MESH'
                and not _is_generated_object(src_obj)):
            return src_obj, None
        return None, (
            f"Active object '{obj.name}' is a generated Droplets mesh. "
            "Select the target surface mesh first."
        )
    if obj.type == 'MESH':
        return obj, None
    return None, None


# ----------------------------------------------------------------------------
# Helpers & Low-Memory SurfaceSampler
# ----------------------------------------------------------------------------
def surface_candidates(context, props, rng, n, target_obj=None):
    """Return list of (world_position, world_normal) random surface samples."""
    obj = target_obj if target_obj is not None else context.active_object
    out = []

    if obj and obj.type == 'MESH':
        sampler = SurfaceSampler.from_object(context, obj, build_bvh=False)
        return sampler.candidates(rng, n)

    half = props.plane_size / 2.0
    up = Vector((0, 0, 1))
    for _ in range(n):
        out.append((Vector((rng.uniform(-half, half),
                            rng.uniform(-half, half), 0.0)), up))
    return out


# Grid-fit conforming (see SurfaceSampler.conform_droplet)
CONFORM_GRID_LEVELS = (3, 5)    # try 3x3 then 5x5 before exact fallback
CONFORM_POS_TOL = 0.01          # probe position error, fraction of droplet radius
CONFORM_NRM_DOT_TOL = 0.998     # probe normal agreement (~3.6 deg)
CONFORM_NODE_DOT_MIN = 0.97     # adjacent grid-node normals (~14 deg) => no crease
_CONFORM_UNIT_AXES = {k: tuple(float(v) for v in np.linspace(-1.0, 1.0, k))
                      for k in CONFORM_GRID_LEVELS}
_CONFORM_UNIT_PROBES = np.array([[0.37, -0.61], [-0.73, 0.29]], dtype=np.float64)


class SurfaceSampler:
    """Compact NumPy-backed triangle sampler + C-level object BVH.

    Avoids copying millions of Python Vector/tuple objects on dense or
    subdivided meshes.
    """

    def __init__(self, verts_co, tri_idx, cum_areas, total_area, mw,
                 bvh=None, bvh_in_world=False):
        self.verts_co = verts_co      # (N_v, 3) float32 local coords
        self.tri_idx = tri_idx        # (N_t, 3) int32 vertex indices
        self.cum_areas = cum_areas    # (N_t,) float64 cumulative world areas
        self.total_area = total_area  # float
        self.mw = mw.copy()
        self.mw_inv = mw.inverted_safe()
        self.nmat = self.mw_inv.to_3x3().transposed()
        # A mirroring transform (negative determinant) reverses triangle
        # winding in world space, so a cross-product normal built from the
        # transformed vertices points INTO the surface. nearest() gets its
        # normals from the BVH, which already corrects for this, so
        # candidates() must flip too or the two disagree.
        self._mirrored = self.mw.to_3x3().determinant() < 0.0
        self._bvh = bvh
        # True  -> BVH was built from world-space triangles (needed whenever
        #          the object matrix is not a similarity, e.g. non-uniform
        #          scale or shear). False -> BVH is in object-local space.
        self._bvh_in_world = bvh_in_world
        self.fast_count = 0           # droplets conformed via grid fit
        self.exact_count = 0          # droplets that needed per-vertex queries

    @staticmethod
    def _is_similarity(mw, rel_tol=1e-4):
        """True if mw's linear part is rotation * uniform scale (* mirror).

        Only then are nearest-point queries invariant under the transform, so
        the cheap local-space BVH is valid. Non-uniform scale / shear distort
        Euclidean distance, so world-metric queries need a world-space BVH.
        """
        a = np.array(mw.to_3x3(), dtype=np.float64)
        gram = a.T @ a                      # == s^2 * I for a similarity
        s2 = np.trace(gram) / 3.0
        if not (s2 > 0.0 and np.isfinite(s2)):
            return False
        return bool(np.allclose(gram, s2 * np.eye(3),
                                rtol=rel_tol, atol=rel_tol * s2))

    @staticmethod
    def _build_world_bvh(verts_co, tri_idx, mw):
        """Build a BVH over world-space triangles (exact world metric)."""
        a = np.array(mw.to_3x3(), dtype=np.float64)
        t = np.array(mw.translation, dtype=np.float64)
        world = verts_co.astype(np.float64) @ a.T + t
        tris = tri_idx
        if np.linalg.det(a) < 0.0:
            # Mirroring flips triangle winding, which would flip BVH face
            # normals inward; swap two indices to keep them outward.
            tris = tri_idx[:, [0, 2, 1]]
        return BVHTree.FromPolygons(
            [tuple(v) for v in world.tolist()],
            [tuple(f) for f in tris.tolist()],
            all_triangles=True,
        )

    @classmethod
    def from_object(cls, context, obj, build_bvh=True):
        """Extract compact NumPy arrays + optional C-level BVH from `obj`."""
        dg = context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        mw = ev.matrix_world.copy()
        # Similarity transforms (uniform scale): local BVH is exact and cheap.
        # Otherwise the BVH is built in world space after extracting arrays.
        world_bvh = build_bvh and not cls._is_similarity(mw)
        bvh = (BVHTree.FromObject(ev, dg)
               if build_bvh and not world_bvh else None)
        me = ev.to_mesh()
        try:
            me.calc_loop_triangles()
            n_verts = len(me.vertices)
            n_tris = len(me.loop_triangles)
            if n_verts == 0 or n_tris == 0:
                return cls(
                    np.zeros((0, 3), dtype=np.float32),
                    np.zeros((0, 3), dtype=np.int32),
                    np.zeros((0,), dtype=np.float64),
                    0.0, mw, bvh,
                )

            verts_co = np.empty(n_verts * 3, dtype=np.float32)
            me.vertices.foreach_get("co", verts_co)
            verts_co = verts_co.reshape((n_verts, 3))

            tri_idx = np.empty(n_tris * 3, dtype=np.int32)
            me.loop_triangles.foreach_get("vertices", tri_idx)
            tri_idx = tri_idx.reshape((n_tris, 3))

            m3 = np.array(mw.to_3x3(), dtype=np.float32)
            v0 = verts_co[tri_idx[:, 0]]
            e1 = (verts_co[tri_idx[:, 1]] - v0) @ m3.T
            e2 = (verts_co[tri_idx[:, 2]] - v0) @ m3.T
            cross = np.cross(e1, e2)
            areas = 0.5 * np.linalg.norm(cross, axis=1).astype(np.float64)
            areas[~np.isfinite(areas)] = 0.0
            cum_areas = np.cumsum(areas)
            total_area = float(cum_areas[-1]) if n_tris > 0 else 0.0
            if world_bvh:
                bvh = cls._build_world_bvh(verts_co, tri_idx, mw)
        finally:
            ev.to_mesh_clear()

        return cls(verts_co, tri_idx, cum_areas, total_area, mw, bvh,
                   bvh_in_world=world_bvh)

    @property
    def usable(self):
        return self.total_area > 0.0 and len(self.tri_idx) > 0

    def candidates(self, rng, n):
        """Return up to n (world_position, world_unit_normal) samples."""
        if not self.usable or n <= 0:
            return []
        u = np.fromiter((rng.random() for _ in range(n)), dtype=np.float64, count=n)
        u *= self.total_area
        chosen = np.searchsorted(self.cum_areas, u, side='right')
        np.clip(chosen, 0, len(self.tri_idx) - 1, out=chosen)

        # All the maths in NumPy; only the two Vectors each consumer needs are
        # created per sample (the loop used to allocate ~15). Random numbers
        # are drawn in the same order as before: the n area picks above, then
        # a pair per non-degenerate triangle.
        a4 = np.array(self.mw, dtype=np.float64)
        m3, tr = a4[:3, :3], a4[:3, 3]
        v = self.verts_co[self.tri_idx[chosen]].astype(np.float64) @ m3.T + tr
        a, b, c = v[:, 0], v[:, 1], v[:, 2]
        nrm = np.cross(b - a, c - a)
        nlen = np.linalg.norm(nrm, axis=1)
        ok = np.isfinite(nlen) & (nlen > 1e-12)
        a, b, c, nrm, nlen = a[ok], b[ok], c[ok], nrm[ok], nlen[ok]
        nrm /= nlen[:, None]
        if self._mirrored:
            nrm = -nrm
        k = len(a)
        if k == 0:
            return []
        r = np.fromiter((rng.random() for _ in range(2 * k)),
                        dtype=np.float64, count=2 * k).reshape(k, 2)
        r1, r2 = r[:, 0], r[:, 1]
        fold = (r1 + r2) > 1.0
        r1, r2 = np.where(fold, 1.0 - r1, r1), np.where(fold, 1.0 - r2, r2)
        pos = a + r1[:, None] * (b - a) + r2[:, None] * (c - a)
        return [(Vector(p), Vector(q))
                for p, q in zip(pos.tolist(), nrm.tolist())]

    def nearest(self, world_point):
        """Nearest point on the world-space surface, in the *world* metric.

        Returns (world_point, world_unit_normal, world_distance) or None.
        """
        if self._bvh is None:
            return None
        if self._bvh_in_world:
            # BVH already lives in world space (non-uniform scale / shear),
            # so find_nearest minimises true world distance directly and the
            # returned face normal is already a world normal.
            loc, nrm, idx, dist = self._bvh.find_nearest(world_point)
            if loc is None or idx is None:
                return None
            w_nrm = nrm.normalized()
            return loc, w_nrm, (loc - world_point).length
        # Similarity transform: nearest point is invariant, local BVH is exact.
        local_pt = self.mw_inv @ world_point
        loc, nrm, idx, _dist = self._bvh.find_nearest(local_pt)
        if loc is None or idx is None:
            return None
        w_loc = self.mw @ loc
        w_nrm = (self.nmat @ nrm).normalized()
        w_dist = (w_loc - world_point).length
        return w_loc, w_nrm, w_dist

    # ------------------------------------------------------------------
    # Surface conforming
    #
    # Old cost: one BVH find_nearest per droplet vertex (~180 per droplet).
    # A droplet is tiny relative to the surface's curvature, so the map
    # "lateral offset -> nearest surface point / normal" is smooth over its
    # footprint. We sample that map on a coarse k x k grid (9 or 25 queries),
    # interpolate it for every vertex with NumPy, and verify the fit with
    # two off-grid probe queries. Creases, open edges or tight curvature
    # fail verification and fall back to the exact per-vertex path, so
    # quality is preserved where it matters.
    # ------------------------------------------------------------------
    @staticmethod
    def _tangent_axes(n):
        nx, ny, nz = float(n[0]), float(n[1]), float(n[2])
        if abs(nx) < 0.9:
            # cross(n, (1, 0, 0)) = (0, nz, -ny)
            ex, ey, ez = 0.0, nz, -ny
        else:
            # cross(n, (0, 1, 0)) = (-nz, 0, nx)
            ex, ey, ez = -nz, 0.0, nx
        inv = 1.0 / math.sqrt(ex * ex + ey * ey + ez * ez)
        ex *= inv; ey *= inv; ez *= inv
        # cross(n, e1)
        fx = ny * ez - nz * ey
        fy = nz * ex - nx * ez
        fz = nx * ey - ny * ex
        return (np.array((ex, ey, ez), dtype=np.float64),
                np.array((fx, fy, fz), dtype=np.float64))

    @staticmethod
    def _bilerp(ax_min, ax_max, grids, xy):
        """Bilinear lookup. grids: (k, k, c) array; xy: (m, 2) lateral coords."""
        k = grids.shape[0]
        scale = (k - 1) / (ax_max - ax_min)
        fx = np.clip((xy[:, 0] - ax_min) * scale, 0.0, (k - 1) - 1e-9)
        fy = np.clip((xy[:, 1] - ax_min) * scale, 0.0, (k - 1) - 1e-9)
        i = fx.astype(np.intp)
        j = fy.astype(np.intp)
        u = (fx - i)[:, None]
        w = (fy - j)[:, None]
        om_u = 1.0 - u
        om_w = 1.0 - w
        return ((grids[i, j] * om_u + grids[i + 1, j] * u) * om_w
                + (grids[i, j + 1] * om_u + grids[i + 1, j + 1] * u) * w)

    def _query(self, point):
        hit = self.nearest(Vector((float(point[0]), float(point[1]), float(point[2]))))
        if hit is None:
            return None
        loc, nrm, dist = hit
        return (np.array(loc, dtype=np.float64),
                np.array(nrm, dtype=np.float64), float(dist))

    def _query_into(self, out_row, x, y, z):
        hit = self.nearest(Vector((x, y, z)))
        if hit is None:
            return False
        loc, nrm, dist = hit
        out_row[0], out_row[1], out_row[2] = loc[0], loc[1], loc[2]
        out_row[3], out_row[4], out_row[5] = nrm[0], nrm[1], nrm[2]
        out_row[6] = float(dist)
        return True

    def _fit_grid(self, pos, n, e1, e2, L, k, max_lat, reach, hit0, prev_g=None):
        """Return interpolated (Q, NQ, D) callable fields, or None if the
        local surface is too irregular for the k x k fit."""
        px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
        e1x, e1y, e1z = float(e1[0]), float(e1[1]), float(e1[2])
        e2x, e2y, e2z = float(e2[0]), float(e2[1]), float(e2[2])
        uax = _CONFORM_UNIT_AXES[k]
        G = np.empty((k, k, 7), dtype=np.float64)  # [q(3), nq(3), dist]
        mid = k // 2
        can_reuse = prev_g is not None and k == 5 and prev_g.shape[0] == 3
        for i, ui in enumerate(uax):
            axi = ui * L
            bx = px + e1x * axi
            by = py + e1y * axi
            bz = pz + e1z * axi
            for j, uj in enumerate(uax):
                if can_reuse and (i & 1) == 0 and (j & 1) == 0:
                    G[i, j] = prev_g[i >> 1, j >> 1]
                elif i == mid and j == mid:
                    G[i, j, 0:3] = hit0[0]
                    G[i, j, 3:6] = hit0[1]
                    G[i, j, 6] = hit0[2]
                else:
                    axj = uj * L
                    if not self._query_into(G[i, j],
                                            bx + e2x * axj,
                                            by + e2y * axj,
                                            bz + e2z * axj):
                        return None, None
        nq = G[:, :, 3:6]
        if (G[:, :, 6] > reach).any() or (nq @ n <= 0.0).any():
            return None, G
        # Neighbouring grid nodes must have similar normals (no crease).
        if ((nq[:-1] * nq[1:]).sum(axis=2) < CONFORM_NODE_DOT_MIN).any():
            return None, G
        if ((nq[:, :-1] * nq[:, 1:]).sum(axis=2) < CONFORM_NODE_DOT_MIN).any():
            return None, G
        # Probe at two off-grid points; the interpolant must reproduce them.
        probes = _CONFORM_UNIT_PROBES * L
        pred = self._bilerp(-L, L, G, probes)
        tol_pos_sq = (CONFORM_POS_TOL * max_lat) ** 2
        for idx in range(2):
            prx = float(probes[idx, 0])
            pry = float(probes[idx, 1])
            hit = self.nearest(Vector((px + e1x * prx + e2x * pry,
                                       py + e1y * prx + e2y * pry,
                                       pz + e1z * prx + e2z * pry)))
            if hit is None:
                return None, G
            loc, nrm, _d = hit
            p_row = pred[idx]
            dx = loc[0] - p_row[0]
            dy = loc[1] - p_row[1]
            dz = loc[2] - p_row[2]
            if dx * dx + dy * dy + dz * dz > tol_pos_sq:
                return None, G
            pnx, pny, pnz = p_row[3], p_row[4], p_row[5]
            plen = math.sqrt(pnx * pnx + pny * pny + pnz * pnz)
            if plen > 1e-12:
                invp = 1.0 / plen
                dotp = (pnx * nrm[0] + pny * nrm[1] + pnz * nrm[2]) * invp
            else:
                dotp = 0.0
            if dotp < CONFORM_NRM_DOT_TOL:
                return None, G
        return G, G

    def conform_droplet(self, verts, pos, n):
        """BMVert-list wrapper around conform_coords (kept for compatibility)."""
        if not verts:
            return False
        m = len(verts)
        co = np.fromiter(itertools.chain.from_iterable(v.co for v in verts),
                         dtype=np.float64, count=3 * m).reshape(m, 3)
        out = self.conform_coords(co, pos, n)
        if out is co:
            return False
        for i in np.flatnonzero(np.abs(out - co).max(axis=1) > 0.0).tolist():
            verts[i].co = out[i].tolist()
        return True

    def conform_coords(self, co, pos, n):
        """Project droplet vertex coords (m, 3) onto the curved surface while
        preserving upper volume. Returns a new array, or `co` itself when the
        droplet is not conformed.

        Same result as the original per-vertex projection, but BVH queries per
        droplet drop from ~len(co) to ~11-28 on smooth surfaces.
        """
        if not self.usable or self._bvh is None or len(co) == 0:
            return co
        co = np.asarray(co, dtype=np.float64)
        m = len(co)
        pos_a = np.array(pos, dtype=np.float64)
        n_a = np.array(n, dtype=np.float64)

        d = co - pos_a
        h = d @ n_a
        d_lat = d - h[:, None] * n_a
        lat_r = np.sqrt((d_lat * d_lat).sum(axis=1))
        max_lat = float(lat_r.max())
        max_h = float(max(h.max(), 0.0))

        hit0 = self._query(pos_a)
        if hit0 is None or hit0[2] > max(1e-3, max_lat):
            return co
        reach = max(0.05, 2.5 * max_lat)

        Q = NQ = D = None
        if max_lat > 1e-9:
            e1, e2 = self._tangent_axes(n_a)
            L = max_lat * 1.001
            xy = np.stack([d_lat @ e1, d_lat @ e2], axis=1)
            prev_g = None
            for k in CONFORM_GRID_LEVELS:
                G, prev_g = self._fit_grid(pos_a, n_a, e1, e2, L, k, max_lat, reach, hit0, prev_g)
                if G is not None:
                    F = self._bilerp(-L, L, G, xy)
                    Q, NQ, D = F[:, 0:3], F[:, 3:6], F[:, 6]
                    nq_len = np.sqrt((NQ * NQ).sum(axis=1))
                    NQ = NQ / np.maximum(nq_len, 1e-12)[:, None]
                    ok = np.ones(m, dtype=bool)
                    self.fast_count += 1
                    break
        if Q is None:
            # Exact fallback: one BVH query per vertex (original behaviour).
            self.exact_count += 1
            Q = np.zeros((m, 3)); NQ = np.zeros((m, 3)); D = np.zeros(m)
            ok = np.zeros(m, dtype=bool)
            for i in range(m):
                if lat_r[i] < 1e-12:
                    continue
                res = self._query(pos_a + d_lat[i])
                if res is None:
                    continue
                Q[i], NQ[i], D[i] = res
                ok[i] = True

        dot_n = NQ @ n_a
        ok &= (D <= reach) & (dot_n > 0.0)

        t_h = np.minimum(1.0, np.maximum(h, 0.0) / max(max_h, 1e-6))
        blend = 0.65 * t_h * t_h
        blend = np.where(dot_n < 0.7,
                         np.maximum(blend, (0.7 - dot_n) / 0.7 * 0.35), blend)
        blend = np.where(h > 0.0, blend, 0.0)
        n_eff = NQ * (1.0 - blend)[:, None] + n_a * blend[:, None]
        n_eff /= np.maximum(np.linalg.norm(n_eff, axis=1), 1e-12)[:, None]

        out = np.where(ok[:, None], Q + n_eff * h[:, None], co)
        pole = lat_r < 1e-12
        if pole.any():
            out[pole] = hit0[0] + n_a * h[pole][:, None]

        return out


def surface_sampler_pair(context, props, rng, target_obj=None):
    obj = target_obj if target_obj is not None else context.active_object
    if obj and obj.type == 'MESH':
        sampler = SurfaceSampler.from_object(
            context, obj,
            build_bvh=(bool(getattr(props, "conform_surface", True))
                       or getattr(props, "behaviour_mode", "") == "FLOWING"))
        return (lambda n: sampler.candidates(rng, n)), sampler
    return (lambda n: surface_candidates(context, props, rng, n, target_obj=None)), None


def surface_sampler_fn(context, props, rng):
    return surface_sampler_pair(context, props, rng)[0]


def droplet_axes(r, max_radius, height, streak, u, height_min=HEIGHT_MIN):
    h = min(max(height, height_min), HEIGHT_MAX)
    stretch = 1.0 + (streak - 1.0) * u * (r / max_radius)
    stretch = max(1.0, min(stretch, MAX_ASPECT * min(1.0, h)))
    return r * stretch, r, r * h


def flow_basis(n, rng, jitter, angle=None):
    g = Vector((0, 0, -1))
    t = g - n * g.dot(n)
    if t.length < 1e-4:
        t = n.cross(Vector((1, 0, 0)))
        if t.length < 1e-4:
            t = n.cross(Vector((0, 1, 0)))
    t.normalize()
    if angle is None:
        angle = rng.uniform(-jitter, jitter) if jitter > 0 else 0.0
    if angle:
        t = Quaternion(n, angle) @ t
    b = n.cross(t).normalized()
    return t, b


class Topology:
    """Face connectivity (local vertex indices) shared by many droplets."""
    __slots__ = ("tris", "quads", "nverts")

    def __init__(self, tris, quads, nverts):
        self.tris = np.ascontiguousarray(tris, dtype=np.int64).reshape(-1, 3)
        self.quads = np.ascontiguousarray(quads, dtype=np.int64).reshape(-1, 4)
        self.nverts = nverts


class MeshBuffer:
    """Accumulates droplets as NumPy chunks and builds the Mesh in one go.

    Replaces per-droplet bmesh calls (create_uvsphere / verts.new / faces.new
    plus a Python loop over every vertex): each droplet is just one array
    append, and vertices/faces are written to the Mesh in bulk at the end.
    """

    def __init__(self):
        self._chunks = []
        self._groups = {}   # id(topology) -> (topology, [bases], [layers])
        self.vert_count = 0

    def append(self, co, topo, layer=0):
        co = np.asarray(co, dtype=np.float32)
        base = self.vert_count
        self._chunks.append(co)
        self.vert_count += len(co)
        entry = self._groups.get(id(topo))
        if entry is None:
            entry = self._groups[id(topo)] = (topo, [], [])
        entry[1].append(base)
        entry[2].append(layer)
        return base

    def _build(self):
        if self._chunks:
            co = np.concatenate(self._chunks, axis=0)
        else:
            co = np.zeros((0, 3), dtype=np.float32)
        faces, layers = [], []
        for topo, bases, lays in self._groups.values():
            b = np.asarray(bases, dtype=np.int64)[:, None, None]
            lay = np.asarray(lays, dtype=np.int32)
            for arr in (topo.tris, topo.quads):
                if len(arr):
                    faces.extend((b + arr[None]).reshape(-1, arr.shape[1]).tolist())
                    layers.append(np.repeat(lay, len(arr)))   # same face order
        face_layer = (np.concatenate(layers) if layers
                      else np.zeros(0, dtype=np.int32))
        return co, faces, face_layer

    def arrays(self):
        co, faces, _layers = self._build()
        return co, faces

    def _build_np(self):
        """Same mesh as _build(), as flat NumPy arrays (no Python lists):
        coords (n, 3) float32, the vertex index of every face corner, each
        face's first corner and corner count, and each face's layer."""
        if self._chunks:
            co = np.concatenate(self._chunks, axis=0)
        else:
            co = np.zeros((0, 3), dtype=np.float32)
        loops, totals, layers = [], [], []
        for topo, bases, lays in self._groups.values():
            b = np.asarray(bases, dtype=np.int64)[:, None, None]
            lay = np.asarray(lays, dtype=np.int32)
            for arr in (topo.tris, topo.quads):
                if len(arr):
                    loops.append((b + arr[None]).reshape(-1))
                    totals.append(np.full(len(bases) * len(arr), arr.shape[1],
                                          dtype=np.int32))
                    layers.append(np.repeat(lay, len(arr)))   # same face order
        if not loops:
            e = np.zeros(0, dtype=np.int32)
            return co, e, e, e, e
        loop_total = np.concatenate(totals)
        loop_start = (np.cumsum(loop_total) - loop_total).astype(np.int32)
        return (co, np.concatenate(loops).astype(np.int32), loop_start,
                loop_total, np.concatenate(layers))

    def _to_mesh_fast(self, me, smooth):
        co, loops, starts, totals, face_layer = self._build_np()
        nv, nf = len(co), len(starts)
        if nf == 0:
            raise ValueError("no faces")
        me.vertices.add(nv)
        me.vertices.foreach_set("co", co.ravel())
        me.loops.add(len(loops))
        me.loops.foreach_set("vertex_index", loops)
        me.polygons.add(nf)
        me.polygons.foreach_set("loop_start", starts)
        try:
            me.polygons.foreach_set("loop_total", totals)  # needed before 3.6
        except Exception:
            pass                       # read-only in newer Blender: derived
        me.update(calc_edges=True)
        # Verify instead of trusting: counts, and the first/last face layout.
        if len(me.vertices) != nv or len(me.polygons) != nf:
            raise RuntimeError("mesh counts differ after foreach_set")
        for i in (0, nf // 2, nf - 1):
            poly = me.polygons[i]
            if poly.loop_start != int(starts[i]) or poly.loop_total != int(totals[i]):
                raise RuntimeError("face layout differs after foreach_set")
        self._finish_mesh(me, smooth, face_layer)

    def _finish_mesh(self, me, smooth, face_layer):
        if smooth and len(me.polygons):
            me.polygons.foreach_set(
                "use_smooth", np.ones(len(me.polygons), dtype=np.bool_))
        if len(face_layer) and face_layer.any() and len(me.polygons) == len(face_layer):
            me.polygons.foreach_set("material_index", face_layer)
        me.update()

    def to_mesh(self, me, smooth=True):
        if FAST_MESH_BUILD:
            try:
                self._to_mesh_fast(me, smooth)
                return
            except Exception as exc:
                _log.warning("Fast mesh build failed (%s); using from_pydata", exc)
                try:
                    me.clear_geometry()      # drop anything half-written
                except Exception:
                    pass
        co, faces, face_layer = self._build()
        me.from_pydata(co.tolist(), [], faces)
        if smooth and len(me.polygons):
            me.polygons.foreach_set(
                "use_smooth", np.ones(len(me.polygons), dtype=np.bool_))
        if len(face_layer) and face_layer.any() and len(me.polygons) == len(face_layer):
            me.polygons.foreach_set("material_index", face_layer)
        me.update()

    def free(self):
        self._chunks = []
        self._groups = {}
        self.vert_count = 0


class _UVTemplate:
    """Unit UV sphere (+Z poles, outward faces) with per-vertex trig cached."""

    def __init__(self, u_seg, v_seg):
        rings = v_seg - 1
        theta = math.pi * np.arange(1, v_seg) / v_seg
        phi = 2.0 * math.pi * np.arange(u_seg) / u_seg
        x = (np.sin(theta)[:, None] * np.cos(phi)[None, :]).ravel()
        y = (np.sin(theta)[:, None] * np.sin(phi)[None, :]).ravel()
        z = np.repeat(np.cos(theta), u_seg)
        self.x = np.concatenate(([0.0, 0.0], x))
        self.y = np.concatenate(([0.0, 0.0], y))
        self.z = np.concatenate(([1.0, -1.0], z))

        def ring(i, j):
            return 2 + i * u_seg + (j % u_seg)

        tris, quads = [], []
        for j in range(u_seg):
            tris.append((0, ring(0, j + 1), ring(0, j)))
            tris.append((1, ring(rings - 1, j), ring(rings - 1, j + 1)))
        for i in range(rings - 1):
            for j in range(u_seg):
                quads.append((ring(i, j), ring(i, j + 1),
                              ring(i + 1, j + 1), ring(i + 1, j)))
        tris = np.array(tris, dtype=np.int64)
        quads = np.array(quads, dtype=np.int64).reshape(-1, 4)
        pts = np.stack([self.x, self.y, self.z], axis=1)
        if self._volume(pts, tris, quads) < 0.0:      # make faces point outward
            tris = tris[:, ::-1]
            quads = quads[:, ::-1]
        self.topo = Topology(tris, quads, len(self.x))

        self.horiz = np.hypot(self.x, self.y)
        ang = np.arctan2(self.y, self.x)
        self.c1, self.s1 = np.cos(ang), np.sin(ang)
        self.c2, self.s2 = np.cos(2 * ang), np.sin(2 * ang)
        self.c3, self.s3 = np.cos(3 * ang), np.sin(3 * ang)
        self.upper = self.z > 0.0
        self.flank = self.upper & (self.horiz > 1e-6)

    @staticmethod
    def _volume(pts, tris, quads):
        t = np.concatenate([tris, quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
        a, b, c = pts[t[:, 0]], pts[t[:, 1]], pts[t[:, 2]]
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


_UV_TEMPLATES = {}


def _uv_template(u_seg, v_seg):
    key = (u_seg, v_seg)
    tpl = _UV_TEMPLATES.get(key)
    if tpl is None:
        tpl = _UV_TEMPLATES[key] = _UVTemplate(u_seg, v_seg)
    return tpl


def adaptive_segments(base, r, r_ref, lo=GEOM_SEG_MIN, hi=GEOM_SEG_MAX):
    """Even segment count for a droplet of radius r.

    `base` is the Segments setting, `r_ref` the largest droplet radius.  The
    count follows sqrt(r / r_ref): GEOM_SEG_BOOST x base for the largest
    droplet, never below GEOM_SEG_RATIO_MIN x base (and `lo`) for the rest.
    """
    if r_ref <= 0.0 or r <= 0.0:
        return int(max(lo, base))
    f = GEOM_SEG_BOOST * math.sqrt(min(r / r_ref, 1.0))
    f = max(f, GEOM_SEG_RATIO_MIN)
    n = int(round(base * f / 2.0)) * 2
    return int(min(max(n, lo), hi))


def build_stagnant_droplet(bm, pos, t, b, n, r, props, rng, segments=None):
    """Return (coords (N, 3), Topology). `bm` is unused (API compatibility).

    `segments` overrides props.segments (adaptive resolution, see
    adaptive_segments); without it the old behaviour applies."""
    sx, sy, sz = droplet_axes(
        r, props.max_radius, props.height, props.streak, rng.random(),
        getattr(props, "height_min", HEIGHT_MIN),
    )
    sx *= rng.uniform(0.90, 1.12)
    sy *= rng.uniform(0.90, 1.12)
    sz *= rng.uniform(0.88, 1.10)

    phase1 = rng.uniform(0.0, 2.0 * math.pi)
    phase2 = rng.uniform(0.0, 2.0 * math.pi)
    phase3 = rng.uniform(0.0, 2.0 * math.pi)
    amp1 = rng.uniform(0.03, 0.09)
    amp2 = rng.uniform(0.02, 0.05)
    amp3 = rng.uniform(0.01, 0.035)
    slope = math.sqrt(max(0.0, 1.0 - n.z * n.z))

    seg = int(props.segments if segments is None else segments)
    tpl = _uv_template(seg, max(4, seg // 2))

    # cos(k*theta + phase) via angle addition: no trig per droplet.
    radial = tpl.horiz * (
        amp1 * (tpl.c2 * math.cos(phase1) - tpl.s2 * math.sin(phase1))
        + amp2 * (tpl.c1 * math.cos(phase2) - tpl.s1 * math.sin(phase2))
        + amp3 * (tpl.c3 * math.cos(phase3) - tpl.s3 * math.sin(phase3))
    )
    radial += 1.0
    lx = tpl.x * radial
    ly = tpl.y * radial
    lz = np.where(tpl.upper, tpl.z * (1.0 + 0.06 * (1.0 - tpl.z)), tpl.z)
    if slope > 1e-3:
        lx = lx + np.where(tpl.flank, (0.06 * slope) * lz * tpl.horiz, 0.0)

    tv = np.array((t[0], t[1], t[2]), dtype=np.float64)
    bv = np.array((b[0], b[1], b[2]), dtype=np.float64)
    nv = np.array((n[0], n[1], n[2]), dtype=np.float64)
    shift = sz * 0.65 * (1.0 - props.embed)
    center = np.array((pos[0], pos[1], pos[2]), dtype=np.float64) + nv * shift
    co = (center
          + (sx * lx)[:, None] * tv
          + (sy * ly)[:, None] * bv
          + (sz * lz)[:, None] * nv)
    return co, tpl.topo


def build_droplet(bm, pos, t, b, n, r, props, rng, segments=None):
    return build_stagnant_droplet(bm, pos, t, b, n, r, props, rng, segments)


# ----------------------------------------------------------------------------
# Droplet footprints (collision shapes)
# ----------------------------------------------------------------------------
MAX_COLLISION_SAMPLES = 6
STAG_AXIS_MAX = 1.12
STAG_RADIAL_MAX = 1.175
STAG_SAG_MAX = 0.031


def stagnant_chain(r, max_radius, height, streak):
    a, w, _ = droplet_axes(r, max_radius, height, streak, 1.0)
    if a - w <= 1e-9 * w:
        return ((0.0, r),)
    ax = STAG_AXIS_MAX * a * (STAG_RADIAL_MAX + STAG_SAG_MAX)
    wy = STAG_AXIS_MAX * w * STAG_RADIAL_MAX
    reach = ax - wy
    m = min((MAX_COLLISION_SAMPLES - 1) // 2,
            max(1, math.ceil(reach / wy - 1e-9)))
    step = reach / m
    rho = wy + (step * step / 8.0) * (1.0 / wy - wy / (ax * ax))
    return tuple((i * step, rho) for i in range(-m, m + 1))


class Footprint:
    __slots__ = ("x", "y", "z", "spheres", "behaviour", "basis")

    def __init__(self, x, y, z, spheres, behaviour=BEHAVIOUR_STAGNANT,
                 basis=None):
        self.x, self.y, self.z = x, y, z
        self.spheres = spheres
        self.behaviour = behaviour
        self.basis = basis

    def extent(self, spacing):
        return max(off + rad * spacing for _, _, _, rad, off in self.spheres)


def sphere_footprint(pos, r):
    return Footprint(pos[0], pos[1], pos[2], ((pos[0], pos[1], pos[2], r, 0.0),))


def make_footprint(pos, n, r, p, rng):
    chain = stagnant_chain(r, p.max_radius, p.height, p.streak)
    px, py, pz = pos[0], pos[1], pos[2]
    if len(chain) == 1:
        return Footprint(px, py, pz, ((px, py, pz, chain[0][1], 0.0),))
    jitter = p.streak_jitter
    angle = rng.uniform(-jitter, jitter) if jitter > 0 else 0.0
    t, b = flow_basis(n, rng, jitter, angle)
    spheres = tuple((px + t[0] * off, py + t[1] * off, pz + t[2] * off,
                     rad, abs(off)) for off, rad in chain)
    return Footprint(px, py, pz, spheres, BEHAVIOUR_STAGNANT, (t, b))


def footprint_bound(p):
    best = p.max_radius * p.spacing
    chain = stagnant_chain(p.max_radius, p.max_radius, p.height, p.streak)
    return max(best, max(abs(o) + rad * p.spacing for o, rad in chain))


def footprints_collide(a, b, spacing):
    for ax, ay, az, ar, _ in a.spheres:
        for bx, by, bz, br, _ in b.spheres:
            dx, dy, dz = ax - bx, ay - by, az - bz
            if math.sqrt(dx * dx + dy * dy + dz * dz) < (ar + br) * spacing:
                return True
    return False


# ----------------------------------------------------------------------------
# Collision detection
# ----------------------------------------------------------------------------
CELL_MARGIN = 1e-5


class CollisionGrid:
    def __init__(self, max_radius, spacing, max_extent=None):
        self.spacing = spacing
        base = max_radius * spacing
        self.extent_bound = base if max_extent is None else max(base, max_extent)
        self.max_dist = 2.0 * self.extent_bound
        self.enabled = self.max_dist > 0.0
        self.cells = {}
        self._stored_extent = 0.0
        if self.enabled:
            self.reach = max(1, math.ceil(spacing))
            self.cell = self.max_dist / self.reach * (1.0 + CELL_MARGIN)
            self._offsets = range(-self.reach, self.reach + 1)

    def _key(self, v):
        c = self.cell
        return (int(v.x // c), int(v.y // c), int(v.z // c))

    def add(self, pos, r):
        self.add_footprint(sphere_footprint(pos, r))

    def collides(self, pos, r):
        return self.collides_footprint(sphere_footprint(pos, r))

    def add_footprint(self, fp):
        if not self.enabled:
            return
        ext = fp.extent(self.spacing)
        c = self.cell
        key = (int(fp.x // c), int(fp.y // c), int(fp.z // c))
        self.cells.setdefault(key, []).append(
            (fp.x, fp.y, fp.z, ext, fp.spheres))
        if ext > self._stored_extent:
            self._stored_extent = ext

    def collides_footprint(self, fp):
        if not self.enabled:
            return False
        cells = self.cells
        if not cells:
            return False
        spacing = self.spacing
        c = self.cell
        ext = fp.extent(spacing)
        # A stored centre can only matter within `span` of this one, so only the
        # cells spanning [p - lim, p + lim] are visited: 1-2 per axis for a small
        # droplet, instead of a fixed 3 (27 lookups -> typically 1-8).
        span = (ext + self._stored_extent) * (1.0 + CELL_MARGIN)
        px, py, pz = fp.x, fp.y, fp.z
        spheres = fp.spheres
        for ix in range(int((px - span) // c), int((px + span) // c) + 1):
            for iy in range(int((py - span) // c), int((py + span) // c) + 1):
                for iz in range(int((pz - span) // c), int((pz + span) // c) + 1):
                    for qx, qy, qz, qext, qs in cells.get((ix, iy, iz), ()):
                        ex, ey, ez = px - qx, py - qy, pz - qz
                        lim = ext + qext
                        if ex * ex + ey * ey + ez * ez > lim * lim * (1.0 + 1e-9):
                            continue
                        for ax, ay, az, ar, _ in spheres:
                            for bx, by, bz, br, _ in qs:
                                sx, sy, sz = ax - bx, ay - by, az - bz
                                if math.sqrt(sx * sx + sy * sy + sz * sz) < \
                                        (ar + br) * spacing:
                                    return True
        return False


# ----------------------------------------------------------------------------
# Placement: batch sampling with retries + optional 3D noise clustering
# ----------------------------------------------------------------------------
ATTEMPTS_PER_DROPLET = 50
MIN_ATTEMPT_BUDGET = 1000
MAX_ATTEMPT_BUDGET = 500_000
STALL_LIMIT = 1000
BATCH_MIN = 64
BATCH_MAX = 4096
BATCH_HEADROOM = 1.25
MIN_ACCEPT_RATE = 0.02

STOP_REACHED = "REACHED"
STOP_NO_SURFACE = "NO_SURFACE"
STOP_ATTEMPTS = "ATTEMPTS"
STOP_STALLED = "STALLED"


def attempt_budget(count):
    return min(MAX_ATTEMPT_BUDGET,
               max(MIN_ATTEMPT_BUDGET, count * ATTEMPTS_PER_DROPLET))


def next_batch_size(remaining, accept_rate, attempts_left):
    rate = max(accept_rate, MIN_ACCEPT_RATE)
    size = math.ceil(remaining / rate * BATCH_HEADROOM)
    size = max(BATCH_MIN, min(size, BATCH_MAX))
    return max(1, min(size, attempts_left))


class PlacementStats:
    def __init__(self, requested):
        self.requested = requested
        self.placed = 0
        self.attempts = 0
        self.batches = 0
        self.max_attempts = attempt_budget(requested)
        self.stop = None
        self.sum_r = 0.0       # for micro free-area estimate
        self.sum_r2 = 0.0

    @property
    def reached(self):
        return self.placed >= self.requested


def place_droplets(sample, rng, p, grid, stats, shape=None, radius=None):
    stall = 0
    rate = 1.0
    clustering = min(max(float(getattr(p, "clustering", 0.0)), 0.0), 1.0)
    cluster_scale = max(0.1, float(getattr(p, "cluster_scale", 5.0)))
    seed_val = int(getattr(p, "seed", 1))
    noise_offset = Vector((
        seed_val * 0.137, seed_val * 0.293, seed_val * 0.419
    ))
    band_z = 1.0 - 0.8 * min(max(float(getattr(p, "cluster_streak", 0.0)),
                                 0.0), 1.0)
    contrast = min(max(float(getattr(p, "cluster_contrast", 0.0)), 0.0), 1.0)

    while stats.placed < stats.requested:
        left = stats.max_attempts - stats.attempts
        if left <= 0:
            stats.stop = STOP_ATTEMPTS
            return
        batch = sample(next_batch_size(stats.requested - stats.placed,
                                       rate, left))
        stats.batches += 1
        if not batch:
            stats.stop = STOP_NO_SURFACE
            return

        used = accepted = 0
        for pos, n in batch:
            if stats.attempts >= stats.max_attempts:
                break
            stats.attempts += 1
            used += 1

            if clustering > 0.0:
                q = Vector((pos[0] * cluster_scale, pos[1] * cluster_scale,
                            pos[2] * cluster_scale * band_z)) + noise_offset
                nval = 0.5 * (noise.noise(q) + 1.0)
                nval = min(max(nval, 0.0), 1.0)
                if contrast > 0.0:
                    nval = min(max(0.5 + (nval - 0.5) * (1.0 + 6.0 * contrast),
                                   0.0), 1.0)
                    nval = nval * nval * (3.0 - 2.0 * nval)
                accept_prob = (1.0 - clustering) + clustering * (nval ** 1.5)
                if rng.random() > accept_prob:
                    continue

            if radius is None:
                r = p.min_radius + (p.max_radius - p.min_radius) * \
                    rng.random() ** p.size_bias
            else:
                r = radius(rng)
            fp = None if shape is None else shape(pos, n, r, rng)
            if (grid.collides(pos, r) if fp is None
                    else grid.collides_footprint(fp)):
                stall += 1
                if stall >= STALL_LIMIT:
                    stats.stop = STOP_STALLED
                    return
                continue
            stall = 0
            if fp is None:
                grid.add(pos, r)
            else:
                grid.add_footprint(fp)
            accepted += 1
            stats.placed += 1
            stats.sum_r += r
            stats.sum_r2 += r * r
            if fp is None:
                yield pos, n, r
            else:
                yield pos, n, r, fp
            if stats.placed >= stats.requested:
                break
        if used:
            rate = accepted / used
    stats.stop = STOP_REACHED


def shortfall_message(stats):
    head = f"Created {stats.placed} of {stats.requested} droplets"
    if stats.stop == STOP_STALLED:
        return (f"{head}: no more free room - {STALL_LIMIT} positions in a "
                f"row overlapped existing droplets. Try lower Density, a "
                f"smaller radius, lower Spacing, or a larger surface.")
    if stats.stop == STOP_ATTEMPTS:
        return (f"{head}: attempt limit ({stats.max_attempts} positions) "
                f"reached. The surface is too crowded; try lower Density, a "
                f"smaller radius, or lower Spacing.")
    return f"{head}: the surface stopped providing sample positions."


def iter_build_droplets(bm, sample, rng, p, stats, records=None, conform=None,
                        grid=None):
    """Generator yielding placed count after each droplet for modal slicing."""
    if grid is None:
        grid = CollisionGrid(p.max_radius, p.spacing, footprint_bound(p))

    def shape(pos, n, r, rng_):
        return make_footprint(pos, n, r, p, rng_)

    for pos, n, r, fp in place_droplets(sample, rng, p, grid, stats, shape):
        if fp.basis is not None:
            t, b = fp.basis
        else:
            t, b = flow_basis(n, rng, p.streak_jitter)
        co, topo = build_droplet(
            bm, pos, t, b, n, r, p, rng,
            segments=adaptive_segments(p.segments, r, p.max_radius))
        if conform is not None:
            co = conform(co, pos, n)
        first = bm.append(co, topo)
        if records is not None:
            records.append(DropletRecord(tuple(pos), first, len(co),
                                         radius=r, normal=tuple(n)))
        yield stats.placed


def generate_droplets(bm, sample, rng, p, stats, records=None, conform=None):
    for _ in iter_build_droplets(bm, sample, rng, p, stats, records, conform):
        pass


# ----------------------------------------------------------------------------
# Microdroplet layer (Stage 1)
# ----------------------------------------------------------------------------
def micro_radius(u, r_lo, r_hi):
    """Quantile function of the three-tier micro size distribution (0..1).

    Fine (58%): the smallest droplets that still read, packed toward the
    low end.  Medium (32%): spread evenly, the visible variation.  Large
    (10%): occasional beads at the top of the micro range, mostly near the
    tier's lower edge.  Continuous and monotonic at both joins.
    """
    fine_end = MICRO_FINE_SHARE
    med_end = 1.0 - MICRO_LARGE_SHARE
    if u < fine_end:
        g = MICRO_FINE_FLOOR + (MICRO_FINE_TOP - MICRO_FINE_FLOOR) \
            * (u / fine_end) ** MICRO_FINE_POWER
    elif u < med_end:
        t = (u - fine_end) / (med_end - fine_end)
        g = MICRO_FINE_TOP + (MICRO_MEDIUM_TOP - MICRO_FINE_TOP) * t
    else:
        t = (u - med_end) / MICRO_LARGE_SHARE
        g = MICRO_MEDIUM_TOP + (1.0 - MICRO_MEDIUM_TOP) * t ** MICRO_LARGE_POWER
    return r_lo + (r_hi - r_lo) * g


def micro_size_moments(r_lo, r_hi, n=256):
    """(E[r], E[r^2]) of micro_radius, by deterministic quadrature."""
    s1 = s2 = 0.0
    for i in range(n):
        r = micro_radius((i + 0.5) / n, r_lo, r_hi)
        s1 += r
        s2 += r * r
    return s1 / n, s2 / n


class MicroPlan:
    __slots__ = ("props", "rng", "sample", "stats", "radius", "area",
                 "mean_r", "cap", "full_count", "sampler", "conformed")

    def __init__(self, props, rng, sample, stats, radius, area, mean_r,
                 cap, full_count, sampler=None):
        self.props, self.rng, self.sample, self.stats = props, rng, sample, stats
        self.radius, self.area, self.mean_r = radius, area, mean_r
        self.cap, self.full_count = cap, full_count
        self.sampler = sampler
        self.conformed = 0            # droplets that needed curvature conforming

    @property
    def capped(self):
        """True when Density 1 would need more droplets than Micro Cap."""
        return self.full_count > self.cap


def make_micro_plan(context, p, sampler, area):
    """Microdroplet settings, own RNG stream and target count (None = off).

    The RNG is separate so enabling microdroplets never changes where the
    main droplets land for a given seed.

    Count = Density x (count that reaches MICRO_PACK_MAX packing), with the
    Micro Cap applied to the Density-1 count. Density therefore always scales
    the result linearly, even when the cap binds, instead of saturating.
    """
    if not p.micro_enable:
        return None
    if not (math.isfinite(area) and area > 0.0):
        return None
    r_hi = max(1e-5, p.min_radius * p.micro_size)
    var = min(max(p.micro_size_variation, 0.0), 0.95)
    r_lo = max(1e-6, r_hi * (1.0 - var))
    mp = _PropsView(
        p, min_radius=r_lo, max_radius=r_hi, size_bias=1.0,
        spacing=MICRO_SPACING, density=p.micro_density,
        max_droplet_count=p.micro_max_count, segments=MICRO_SEGMENTS,
        embed=MICRO_EMBED, height=1.0, streak=1.0,
        height_min=MICRO_HEIGHT_FLOOR,
    )
    mean_r, mean_r2 = micro_size_moments(r_lo, r_hi)
    full = MICRO_PACK_MAX * area / (math.pi * mean_r2 * MICRO_SPACING ** 2)
    cap = max(1, int(p.micro_max_count))
    density = min(max(float(p.micro_density), 0.0), 1.0)
    count = max(1, int(round(density * min(full, cap))))

    rng = random.Random(int(p.seed) * 7919 + 17)
    if sampler is not None:
        def sample(n):
            return sampler.candidates(rng, n)
    else:
        def sample(n):
            return surface_candidates(context, p, rng, n)

    def radius(rng_):
        return micro_radius(rng_.random(), r_lo, r_hi)

    return MicroPlan(mp, rng, sample, PlacementStats(count), radius, area,
                     mean_r, cap, full, sampler)


def retarget_micro(micro, main_stats, main_p):
    """Scale the micro target by the surface the main droplets leave free.

    Run after the main layer is placed, so Density means "coverage of the
    free surface" and the request is not inflated by area that collision
    will reject anyway.
    """
    if main_stats.placed <= 0 or micro.area <= 0.0:
        return
    m = micro.mean_r
    excluded = math.pi * main_p.spacing ** 2 * (
        main_stats.sum_r2 + 2.0 * m * main_stats.sum_r
        + m * m * main_stats.placed)
    free = min(1.0, max(MICRO_MIN_FREE_FRACTION, 1.0 - excluded / micro.area))
    count = max(1, int(round(micro.stats.requested * free)))
    micro.stats.requested = count
    micro.stats.max_attempts = attempt_budget(count)


class _MicroGrid:
    """Collision for microdroplets: against main droplets and each other.

    Separate cell sizes keep the check cheap: thousands of tiny droplets in
    the main grid's large cells would make every query scan hundreds.
    """

    def __init__(self, main_grid, mp):
        self.main = main_grid
        self.own = CollisionGrid(mp.max_radius, mp.spacing)

    def collides(self, pos, r):
        fp = sphere_footprint(pos, r)
        return (self.main.collides_footprint(fp)
                or self.own.collides_footprint(fp))

    def add(self, pos, r):
        self.own.add(pos, r)


# A microdroplet is flat and sunk in (MICRO_EMBED), so it tolerates a little
# curvature. Over one droplet radius the surface may fall away (convex) or rise
# (concave) by this fraction of the radius before the droplet visibly floats
# or buries itself. On a surface of curvature radius R that is R < r / (2 * tol),
# i.e. only real fillets and small details; walls and bottles stay on the
# fast path.
MICRO_CONFORM_TOL = 0.15


def micro_needs_conform(sampler, pos, n, r, t, b):
    """Probe the surface one radius away along both tangents; True when it
    leaves the tangent plane by more than MICRO_CONFORM_TOL * r."""
    if sampler is None or sampler._bvh is None:
        return False
    tol = MICRO_CONFORM_TOL * r
    for axis in (t, b):
        res = sampler.nearest(pos + axis * r)
        if res is None:
            return True
        q, _qn, _d = res
        if abs((q - pos).dot(n)) > tol:
            return True
    return False


def iter_build_micro(bm, micro, main_grid, conform=None):
    mp, rng = micro.props, micro.rng
    grid = _MicroGrid(main_grid, mp)
    main_p = getattr(mp, "_base", mp)      # the user's props: Segments, main radius
    for pos, n, r in place_droplets(micro.sample, rng, mp, grid, micro.stats,
                                    radius=micro.radius):
        mp.height = rng.uniform(*MICRO_HEIGHT)
        mp.streak = rng.uniform(1.0, MICRO_STREAK_MAX)
        t, b = flow_basis(n, rng, math.pi)          # random in-plane rotation
        seg = adaptive_segments(main_p.segments, r, main_p.max_radius,
                                lo=MICRO_SEGMENTS)
        co, topo = build_stagnant_droplet(bm, pos, t, b, n, r, mp, rng, seg)
        # Fast path on gentle surfaces; conform only where a probe says the
        # surface bends away under this droplet (see MICRO_CONFORM_TOL).
        if conform is not None and micro_needs_conform(
                micro.sampler, pos, n, r, t, b):
            co = conform(co, pos, n)
            micro.conformed += 1
        bm.append(co, topo, layer=LAYER_MICRO)
        yield micro.stats.placed


def iter_build_layers(bm, sample, rng, p, stats, micro=None, conform=None,
                      flow=None):
    """Main droplets, flow plan, then microdroplets avoiding both."""
    main_grid = CollisionGrid(p.max_radius, p.spacing, footprint_bound(p))
    records = flow.records if flow is not None else None
    for _ in iter_build_droplets(bm, sample, rng, p, stats, records, conform,
                                 grid=main_grid):
        yield stats.placed
    if flow is not None:
        flow.plan = yield from iter_plan_flow(flow, flow.records, p, None)
        for m in flow.plan.movers:          # keep microdroplets off trails + beads
            clear = (FLOW_HALF_WIDTH * m.width + 2.0 * FLOW_BEAD_SIZE[1]) \
                * m.r0 * 1.3
            for pt in m.pts:
                main_grid.add(pt, clear)
    if micro is not None:
        retarget_micro(micro, stats, p)
        yield from iter_build_micro(bm, micro, main_grid, conform)


# ----------------------------------------------------------------------------
# Flowing droplets: a few droplets slide down the surface, absorb the droplets
# they meet and leave a thin wet rivulet behind. Everything is planned once at
# generate time; playback is a Geometry Nodes modifier reading per-vertex
# attributes, so no mesh is rebuilt per frame.
# ----------------------------------------------------------------------------
FLOW_MIN_SLOPE = 0.25         # sin(angle to horizontal) needed to start flowing
FLOW_STEP = 0.6               # path step, in droplet radii
FLOW_SEGMENTS = 32            # waypoints per path (displacement is piecewise linear)
FLOW_NORMAL_FLIP_DOT = -0.2   # reject a step whose surface normal turns past ~100 deg (thin sheet, other side)
FLOW_DRIFT = 0.07             # slow lateral heading bias (large-scale meander)
FLOW_MAX_MERGES = 6
FLOW_ACCEL = 0.3              # fraction of the run spent speeding up
FLOW_DECEL = 0.25             # fraction of the run spent slowing to a stop
FLOW_SMOOTH_PASSES = 3        # path smoothing before waypoints and trail
FLOW_EVENT_FRAMES = 10.0      # frames a merge takes
FLOW_SPEED_FRAMES = 100.0     # typical run time at Flow Speed 1
FLOW_START_WINDOW = 60.0      # starts are spread over this many frames
FLOW_SEPARATION = 3.0         # min distance between movers, in max radii
FLOW_RING_SPACING = 0.25      # ring spacing along the rivulet, in radii
FLOW_PROFILE_VERTS = 11       # vertices across the rivulet (rounder meniscus)
FLOW_HALF_WIDTH = 0.50        # rivulet half-width, in droplet radii (was 0.40)
FLOW_HEIGHT = 0.55            # rivulet height / half-width (was 0.85: tube-like)
FLOW_PROFILE_POWER = 2.0      # cross-section sin(t)^p: 0.5 = ellipse (vertical edges), 2 = parabola (finite contact angle)
FLOW_TIP_LEN = 0.06           # fraction of the run over which the trail start tapers in
FLOW_TIP_MIN = 0.30           # width at the very start, fraction of full
FLOW_TAPER_START = 0.70       # width at the rivulet's start, fraction of full
FLOW_MIN_HALF_WIDTH = 0.30    # width floor, in main Min Radius (thin trails)
# Two trail types, like real glass: long straight threads and wide wobbly runs.
THIN_WIDTH = (0.26, 0.42)     # width multiplier range of thin trails
THIN_WANDER = 0.25            # path wobble of thin trails (1 = old behaviour)
THIN_LENGTH = (1.3, 1.8)      # thin trails run longer
THIN_WOBBLE = 0.45            # width irregularity of thin trails
WIDE_WIDTH = (0.80, 1.15)
WIDE_WANDER = (1.0, 1.5)
WIDE_WOBBLE = 1.3
# Beads left along the trail edges.
FLOW_BEADS_PER_RADIUS = 1.2   # beads per droplet radius of trail at density 1
FLOW_BEAD_MAX = 40            # per trail
FLOW_BEAD_SIZE = (0.10, 0.30) # bead radius, fraction of the mover's radius
FLOW_BEAD_BIG_CHANCE = 0.12   # chance a bead is up to 1.6x larger
FLOW_BEAD_HEIGHT = (0.45, 0.8)
FLOW_BEAD_EMBED = 0.7
FLOW_BEAD_DELAY = (2.0, 8.0)  # frames after the head passes
LAYER_TRAIL = 1               # material slot 1 of the Droplets_Flow object
# Trail map ("wet film"): a soft-edged, slightly raised strip under every trail.
# It carries a per-vertex mask (1 at the centre, 0 at the edges) that its
# material turns into relief, so the trail reads like a height map: soft wet
# area with lit edges, plus the geometry trail and beads on top.
LAYER_FILM = 2                # material slot 2 of the Droplets_Flow object
FILM_PROFILE_VERTS = 15       # vertices across the film
FILM_WIDTH_MUL = 2.4          # film half-width vs trail half-width (x Film Width)
FILM_MIN_OVER_TRAIL = 1.15    # film is always at least this much wider
FILM_OFFSET_FRACTION = 0.03   # lift off the surface, fraction of mover radius
FILM_FADE_IN = 0.12           # fraction of the run over which the film fades in
FILM_ATTR = "trail_mask"
FILM_MAT_NAME = "Droplet_Trail_Film"
FILM_MAT_VERSION = 1          # bump to rebuild flagged film materials
FILM_MAX_ALPHA = 0.85         # alpha at Strength 1 and full mask
FILM_BUMP_DISTANCE = 0.0045   # relief height (scene units) at full mask
FILM_GRAIN_SCALE = 3.0        # grain frequency = 1 / (FILM_GRAIN_SCALE x max radius)
# Trail material: same crystal-clear liquid so trails glisten instead of
# looking frosted or milky.
TRAIL_MATERIAL_NAME = "Droplet_Water_Trail"
TRAIL_TRANSMISSION_MAX = 0.98
TRAIL_ROUGHNESS_ADD = 0.008
TRAIL_IOR_ADD = 0.02
FLOW_ABSORB_NEVER = 1.0e9
FLOW_ATTRS_VEC = (["flow_c", "flow_tan"]
                  + [f"flow_d{k}" for k in range(FLOW_SEGMENTS)]
                  + ["flow_ef0", "flow_ef1", "flow_ds0", "flow_ds1",
                     "flow_absdir"])
FLOW_ATTRS_FLOAT = ["flow_start", "flow_dur", "flow_abs", "flow_reveal"]
FLOW_MODIFIER_NAME = "Droplet Flow"


def _flow_speed():
    return 1.0 / (1.0 - FLOW_ACCEL / 2.0 - FLOW_DECEL / 2.0)


def flow_u_of_t(t):
    """Distance fraction after time fraction t: speed up, steady, slow to a stop."""
    c1, c2, v = FLOW_ACCEL, FLOW_DECEL, _flow_speed()
    t = min(max(t, 0.0), 1.0)
    tau = max(t - (1.0 - c2), 0.0)
    return v * (min(t, c1) ** 2 / (2.0 * c1)
                + max(min(t, 1.0 - c2) - c1, 0.0)
                + tau - tau * tau / (2.0 * c2))


def flow_t_of_u(u):
    c1, c2, v = FLOW_ACCEL, FLOW_DECEL, _flow_speed()
    u = min(max(u, 0.0), 1.0)
    u1 = v * c1 / 2.0
    u2 = v * (c1 / 2.0 + (1.0 - c2 - c1))
    if u <= u1:
        return math.sqrt(2.0 * c1 * u / v)
    if u <= u2:
        return c1 + u / v - c1 / 2.0
    w = min((u - u2) / v, c2 / 2.0)
    return 1.0 - c2 + c2 * (1.0 - math.sqrt(max(0.0, 1.0 - 2.0 * w / c2)))


class FlowJob:
    """Inputs for the flow stage of one generation, and its result."""

    def __init__(self, sampler, frame_start, frame_end, height_ref,
                 props=None):
        self.props = props
        self.sampler = sampler
        self.frame_start, self.frame_end = frame_start, frame_end
        self.height_ref = height_ref
        self.records = []
        self.plan = None
        self.static_records = None


class FlowMover:
    __slots__ = ("rec", "pts", "nrm", "s", "total", "start", "dur", "events",
                 "r0", "kind", "width", "wobble", "prog", "vseg", "stretch")


class FlowPlan:
    def __init__(self, movers, absorbed, end_frame):
        self.movers = movers          # [FlowMover]
        self.absorbed = absorbed      # {record index: (frame, target xyz)}
        self.end_frame = end_frame


def _flow_gravity(p, mw=None):
    """Unit flow direction ('down'), optionally rotated with the target.

    With Relative to Object on, the Flow Direction is taken in the target's
    own axes, so a tilted or rotated object still runs down its own -Z.
    """
    g = np.array(getattr(p, "flow_gravity", (0.0, 0.0, -1.0)), dtype=np.float64)
    if mw is not None and getattr(p, "flow_gravity_local", False):
        g = np.array(mw.to_3x3(), dtype=np.float64) @ g
    n = float(np.linalg.norm(g))
    return g / n if n > 1e-6 else np.array([0.0, 0.0, -1.0])


def trace_flow_path(sampler, pos, n, r0, length, rng, wander=1.0,
                    gravity=None, restore=0.25):
    """Follow the surface downhill. Returns (pts, normals).

    The heading is a damped random walk around straight downhill (water
    meanders irregularly, not sinusoidally) with inertia, rare sideways kicks
    where the droplet "catches" on the surface, and tolerance: a failed step
    tries several nearby headings before it counts as stuck, and a short flat
    patch is coasted over on momentum, so a run no longer dies at the first
    hiccup. A slow correlated drift adds large-scale meander on top of the
    short-range jitter (strong on wide trails, almost none on thin ones,
    because `restore` pulls thin trails back to straight harder).
    """
    step = FLOW_STEP * r0
    g = Vector(tuple(gravity)) if gravity is not None else Vector((0.0, 0.0, -1.0))
    g.normalize()
    p, nn = Vector(pos), Vector(n)
    pts, nrm = [tuple(p)], [tuple(nn)]
    s = 0.0
    heading = 0.0
    prev = None
    coast = 0
    fails = 0
    sigma = 0.12 * wander
    kick = 0.025 * wander
    nsteps = int(length / step * 2) + 10
    drift = _smooth_noise(nsteps, 12.0, rng)          # slow lateral bias
    for it in range(nsteps):
        down = g - nn * g.dot(nn)
        if down.length >= FLOW_MIN_SLOPE * 0.8:
            d0 = down.normalized()
            coast = 6
        elif prev is not None and coast > 0:
            d0 = prev - nn * prev.dot(nn)
            if d0.length < 1e-6:
                break
            d0.normalize()
            coast -= 1
        else:
            break                                    # surface too flat to run on
        heading = (heading * (1.0 - restore) + sigma * rng.gauss(0.0, 1.0)
                   + FLOW_DRIFT * wander * drift[it])
        if kick > 0.0 and rng.random() < kick:
            heading += rng.choice((-1.0, 1.0)) * rng.uniform(0.25, 0.6)
        base = max(-1.0, min(1.0, heading))
        moved = False
        for off in (0.0, 0.35, -0.35, 0.8, -0.8):    # try nearby headings
            d = Quaternion(nn, max(-1.4, min(1.4, base + off))) @ d0
            if prev is not None:                     # inertia
                pt_ = prev - nn * prev.dot(nn)
                if pt_.length > 1e-6:
                    d = d * 0.7 + pt_.normalized() * 0.3
                    d = d - nn * d.dot(nn)
                    if d.length < 1e-6:
                        continue
                    d.normalize()
            res = sampler.nearest(p + d * step)
            if res is None:
                continue
            q, qn, dist = res
            if (dist > 2.0 * step or (q - p).dot(d) < 0.2 * step
                    or qn.dot(nn) < FLOW_NORMAL_FLIP_DOT):
                continue            # off the surface, stuck, or jumped to the far side
            moved = True
            heading = base + 0.5 * off
            break
        if not moved:
            fails += 1
            if fails > 3:
                break
            continue
        fails = 0
        s += (q - p).length
        prev = (q - p).normalized()
        p, nn = q, qn.normalized()
        pts.append(tuple(p))
        nrm.append(tuple(nn))
        if s >= length:
            break
    return np.array(pts, dtype=np.float64), np.array(nrm, dtype=np.float64)


def smooth_flow_path(sampler, pts, nrm):
    """Low-pass the traced path, then put it back on the surface.

    Removes the step-to-step jaggedness so the head does not snap sideways at
    waypoints. Start point stays exactly on its droplet.
    """
    if len(pts) < 4:
        return pts, nrm
    pts, nrm = pts.copy(), nrm.copy()
    orig = pts.copy()                                # known to be on the surface
    reach = 1.5 * float(np.linalg.norm(np.diff(pts, axis=0), axis=1).mean())
    for _ in range(FLOW_SMOOTH_PASSES):
        pts[1:-1] = 0.25 * pts[:-2] + 0.5 * pts[1:-1] + 0.25 * pts[2:]
    for i in range(1, len(pts)):
        res = sampler.nearest(Vector(tuple(pts[i])))
        if res is not None:
            q, qn, d = res
            # Smoothing can cut a corner onto another face or, on a thin
            # sheet, to its back. Only accept a projection that stays close
            # and keeps facing the same way; otherwise keep the original.
            if d <= reach and qn.dot(Vector(tuple(nrm[i]))) > 0.0:
                pts[i] = tuple(q)
                nrm[i] = tuple(qn.normalized())
                continue
        pts[i] = orig[i]
    return pts, nrm


def _arclength(pts):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return np.concatenate(([0.0], np.cumsum(seg)))


def build_progress_map(m, shape_rng, p, events_arc):
    """Per-mover distance-vs-progress map (waypoint arclengths).

    The Geometry Nodes playback moves heads by a global speed profile over
    equally spaced *progress* steps; placing the waypoints at uneven distances
    gives each droplet its own speed history: slow stretches, brief stalls
    (stick-slip), and a faster run after each merge (a heavier droplet).
    """
    n = FLOW_SEGMENTS
    stick = min(max(float(getattr(p, "flow_stick", 0.5)), 0.0), 1.0)
    u = (np.arange(n) + 0.5) / n
    v = np.exp(0.30 * stick * _smooth_noise(n, 2.5, shape_rng))
    for _ in range(shape_rng.choice((0, 1, 1, 2))):
        c, w = shape_rng.uniform(0.15, 0.9), shape_rng.uniform(0.03, 0.07)
        v *= 1.0 - 0.8 * stick * np.exp(-((u - c) / w) ** 2)
    for ue, rb, ra in events_arc:
        t = np.clip((u - ue) / 0.08, 0.0, 1.0)
        t = t * t * (3.0 - 2.0 * t)
        v *= 1.0 + 0.5 * (math.sqrt(ra / rb) - 1.0) * t
    v = np.maximum(v, 0.12)
    m.vseg = v
    m.prog = m.total * np.concatenate(([0.0], np.cumsum(v))) / v.sum()


def _pick_separated(cand, centers_l, sep, count):
    """The first `count` candidates (in order) that are at least `sep` from every
    one already picked. Identical result to testing each candidate against all
    picks, but each test looks only at the neighbouring cells of a hash grid
    whose cell size is `sep` (O(candidates), not O(candidates x picks))."""
    grid, chosen = {}, []
    inv, sep2 = 1.0 / sep, sep * sep
    floor = math.floor
    for i in cand:
        x, y, z = centers_l[i]
        kx, ky, kz = floor(x * inv), floor(y * inv), floor(z * inv)
        clear = True
        for ix in (kx - 1, kx, kx + 1):
            for iy in (ky - 1, ky, ky + 1):
                for iz in (kz - 1, kz, kz + 1):
                    for qx, qy, qz in grid.get((ix, iy, iz), ()):
                        dx, dy, dz = x - qx, y - qy, z - qz
                        if dx * dx + dy * dy + dz * dz < sep2:
                            clear = False
                            break
                    if not clear:
                        break
                if not clear:
                    break
            if not clear:
                break
        if clear:
            chosen.append(i)
            grid.setdefault((kx, ky, kz), []).append((x, y, z))
            if len(chosen) == count:
                break
    return chosen


def plan_flow(job, records, p, rng):
    """Run iter_plan_flow to the end and return its FlowPlan."""
    gen = iter_plan_flow(job, records, p, rng)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value


def iter_plan_flow(job, records, p, rng):
    """Choose movers, trace their paths, find merges and assign timing.

    A generator (one step per mover) so the modal operator can interleave it
    with the UI; its return value is the FlowPlan.
    """
    if p.behaviour_mode != 'FLOWING' or job.sampler is None or not records:
        return FlowPlan([], {}, job.frame_start)
    count = max(0, int(p.flow_count))
    g = _flow_gravity(p, job.sampler.mw)
    centers = np.array([r.center for r in records], dtype=np.float64)
    radii = np.array([r.radius for r in records], dtype=np.float64)
    nrm_arr = np.array([r.normal for r in records], dtype=np.float64)
    down = g[None, :] - nrm_arr * (nrm_arr @ g)[:, None]
    slope = np.linalg.norm(down, axis=1)             # steepness along the flow direction
    cand = np.flatnonzero(slope >= FLOW_MIN_SLOPE).tolist()
    # prefer the larger droplets: rivulets start from beads that have grown
    big_r = p.min_radius + 0.25 * (p.max_radius - p.min_radius)
    big = [i for i in cand if radii[i] >= big_r]
    if len(big) >= count:
        cand = big
    pick = random.Random(int(p.seed) * 104729 + 5)
    pick.shuffle(cand)
    sep = FLOW_SEPARATION * p.max_radius
    centers_l = centers.tolist()
    chosen = []
    while len(chosen) < count and sep > 0.2 * p.max_radius:
        chosen = _pick_separated(cand, centers_l, sep, count)
        sep *= 0.7                                   # relax if too crowded

    flow_rng = random.Random(int(p.seed) * 7907 + 3)
    kind_rng = random.Random(int(p.seed) * 6151 + 11)   # trail types only
    shape_rng = random.Random(int(p.seed) * 3571 + 19)  # speed history, head shape
    thin_ratio = min(max(float(getattr(p, "flow_thin_ratio", 0.35)), 0.0), 1.0)
    width_scale = max(0.05, float(getattr(p, "flow_width", 1.0)))
    meander = max(0.0, float(getattr(p, "flow_meander", 1.0)))
    window = min(FLOW_START_WINDOW,
                 max(1.0, 0.5 * (job.frame_end - job.frame_start)))
    timed = []
    for i in chosen:
        start = job.frame_start + flow_rng.uniform(0.0, window)
        dur = FLOW_SPEED_FRAMES / max(p.flow_speed, 0.05) * flow_rng.uniform(0.75, 1.35)
        timed.append((start, dur, i))
    timed.sort()                                     # earlier movers absorb first

    alive = np.ones(len(records), dtype=bool)
    alive[chosen] = False                            # movers are never absorbed
    movers, absorbed, end = [], {}, job.frame_start
    rmax = float(radii.max())
    for start, dur, i in timed:
        yield
        rec = records[i]
        length = (p.flow_length * job.height_ref * flow_rng.uniform(0.6, 1.2))
        thin = kind_rng.random() < thin_ratio
        if thin:
            kind, wander, restore = "thin", THIN_WANDER, 0.45
            width, wobble = kind_rng.uniform(*THIN_WIDTH), THIN_WOBBLE
            length *= kind_rng.uniform(*THIN_LENGTH)
        else:
            kind, wander, restore = "wide", kind_rng.uniform(*WIDE_WANDER), 0.2
            width, wobble = kind_rng.uniform(*WIDE_WIDTH), WIDE_WOBBLE
        pts, nrm = trace_flow_path(job.sampler, rec.center, rec.normal,
                                   rec.radius, length, flow_rng,
                                   wander * meander, g, restore)
        if len(pts) < 3:
            continue
        pts, nrm = smooth_flow_path(job.sampler, pts, nrm)
        r_cur = rec.radius
        events = []                                  # (point index, j, r_before, r_after)
        cut_at = len(pts)
        # Only droplets near this path can be met: one box test over all
        # droplets per mover, then the per-point distances run on that few.
        r_bound = (rec.radius ** 3 + FLOW_MAX_MERGES * rmax ** 3) ** (1.0 / 3.0)
        reach = r_bound + 0.9 * rmax
        lo, hi = pts.min(axis=0) - reach, pts.max(axis=0) + reach
        near = np.flatnonzero(alive & (centers >= lo).all(axis=1)
                              & (centers <= hi).all(axis=1))
        c_near, r_near = centers[near], radii[near]
        for k in range(1, len(pts)):
            while True:
                if not near.size or not alive[near].any():
                    break
                d = np.linalg.norm(c_near - pts[k], axis=1)
                hit = alive[near] & (d < r_cur + 0.9 * r_near)
                if not hit.any():
                    break
                if len(events) == FLOW_MAX_MERGES:
                    cut_at = k + 1
                    break
                jj = int(np.argmin(np.where(hit, d - r_near, np.inf)))
                j = int(near[jj])
                r_after = (r_cur ** 3 + radii[j] ** 3) ** (1.0 / 3.0)
                events.append((k, j, r_cur, r_after))
                alive[j] = False
                r_cur = r_after
            if cut_at != len(pts):
                break
        pts, nrm = pts[:cut_at], nrm[:cut_at]
        s = _arclength(pts)
        if s[-1] <= 1e-9:
            continue
        m = FlowMover()
        m.rec, m.pts, m.nrm, m.s, m.total = i, pts, nrm, s, float(s[-1])
        m.start, m.dur, m.r0 = start, dur, rec.radius
        m.kind, m.width, m.wobble = kind, width * width_scale, wobble
        m.stretch = 1.0 + (0.35 if thin else 0.15) * shape_rng.random()
        kept = [(k, j, rb, ra) for k, j, rb, ra in events if k < cut_at]
        for k, j, rb, ra in events:
            if k >= cut_at:
                alive[j] = True                      # never reached: stays put
        build_progress_map(m, shape_rng, p,
                           [(s[k] / m.total, rb, ra) for k, j, rb, ra in kept])
        pgrid = np.linspace(0.0, 1.0, len(m.prog))
        m.events = []
        for k, j, rb, ra in kept:
            u = s[k] / m.total
            pr = float(np.interp(s[k], m.prog, pgrid))
            frame = start + dur * flow_t_of_u(pr)
            f_mid = frame + FLOW_EVENT_FRAMES * 0.5
            u_t = flow_u_of_t((f_mid - start) / dur)
            s_at = float(np.interp(u_t, pgrid, m.prog))
            target = np.array([np.interp(s_at, s, pts[:, a]) for a in range(3)])
            m.events.append((u, frame, j, rb, ra))
            absorbed[j] = (frame, target)
        movers.append(m)
        end = max(end, start + dur)
    return FlowPlan(movers, absorbed, end)


_RIBBON_TOPOLOGIES = {}


def _ribbon_topology(rings, m=None):
    m = FLOW_PROFILE_VERTS if m is None else m
    topo = _RIBBON_TOPOLOGIES.get((rings, m))
    if topo is None:
        quads = []
        for i in range(rings - 1):
            for j in range(m - 1):
                a, b = i * m + j, i * m + j + 1
                quads.append((a, a + m, b + m, b))     # faces point away from the glass
        topo = _RIBBON_TOPOLOGIES[(rings, m)] = Topology(
            np.zeros((0, 3), dtype=np.int64), quads, rings * m)
    return topo


def _smooth_noise(n, scale, rng):
    """Unit-variance correlated noise of length n (white noise low-passed over
    about `scale` samples). Deterministic for a given rng state."""
    if n <= 0:
        return np.zeros(0)
    k = max(1, int(round(scale * 2.5)))
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / max(scale, 1e-6)) ** 2)
    raw = np.array([rng.gauss(0.0, 1.0) for _ in range(n + 2 * k)])
    out = np.convolve(raw, w / w.sum(), mode='valid')[:n]
    sd = float(out.std())
    return out / sd if sd > 1e-9 else out


def _smooth_noise2d(rows, cols, srow, scol, rng):
    """Unit-variance 2D correlated noise (rows x cols), for organic breakup."""
    kr, kc = max(1, int(round(srow * 2.5))), max(1, int(round(scol * 2.5)))
    raw = np.array([[rng.gauss(0.0, 1.0) for _ in range(cols + 2 * kc)]
                    for _ in range(rows + 2 * kr)])
    wr = np.exp(-0.5 * (np.arange(-kr, kr + 1) / max(srow, 1e-6)) ** 2)
    wc = np.exp(-0.5 * (np.arange(-kc, kc + 1) / max(scol, 1e-6)) ** 2)
    tmp = np.apply_along_axis(lambda a: np.convolve(a, wr / wr.sum(), 'valid'),
                              0, raw)
    out = np.apply_along_axis(lambda a: np.convolve(a, wc / wc.sum(), 'valid'),
                              1, tmp)
    sd = float(out.std())
    return out / sd if sd > 1e-9 else out


def _project_points(sampler, pts, nrm_hint):
    """Snap points onto the evaluated surface so nothing floats on curves.

    Returns (points, normals); each normal is the surface normal blended with
    the hint so the lift direction stays smooth across faces.
    """
    out = np.array(pts, dtype=np.float64)
    nout = np.array(nrm_hint, dtype=np.float64)
    for i in range(len(out)):
        res = sampler.nearest(Vector((float(out[i, 0]), float(out[i, 1]),
                                      float(out[i, 2]))))
        if res is None:
            continue
        q, qn, _d = res
        qn_a = np.array((qn.x, qn.y, qn.z))
        if float(qn_a @ nout[i]) <= 0.0:             # nearest face points away: other side
            continue
        out[i] = (q.x, q.y, q.z)
        v = 0.5 * qn_a + 0.5 * nout[i]
        ln = float(np.linalg.norm(v))
        if ln > 1e-9:
            nout[i] = v / ln
    return out, nout


class Rivulet:
    """Geometry of one trail plus the frame data its beads are placed from."""
    __slots__ = ("co", "topo", "reveal", "pts", "half", "half_l", "half_r",
                 "nrm", "side", "tan", "u", "prog", "slow")


def build_rivulet(mover, rng, p=None, sampler=None):
    """Irregular, glossy water trail along a mover's path.

    Width varies at several scales and independently on each side (so the
    edges are not mirror images), the centre line drifts a little, slow
    stretches are wider (water pools where the droplet hesitated), each merge
    leaves a bulge and a lasting widening, periodic swellings pool along the
    run, and every vertex is snapped onto the surface so the trail stays
    attached on curves.
    """
    r0, total = mover.r0, mover.total
    spacing = FLOW_RING_SPACING * r0
    rings = max(3, int(total / spacing) + 1)
    s = np.linspace(0.0, total, rings)
    pts = np.stack([np.interp(s, mover.s, mover.pts[:, a]) for a in range(3)], 1)
    nrm = np.stack([np.interp(s, mover.s, mover.nrm[:, a]) for a in range(3)], 1)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    if sampler is not None:
        pts, nrm = _project_points(sampler, pts, nrm)
    tan = np.gradient(pts, axis=0)
    tan -= nrm * np.einsum("ij,ij->i", tan, nrm)[:, None]
    tan /= np.maximum(np.linalg.norm(tan, axis=1), 1e-12)[:, None]
    side = np.cross(nrm, tan)

    u = s / total
    pgrid = np.linspace(0.0, 1.0, len(mover.prog))
    prog = np.interp(s, mover.prog, pgrid)
    vseg = mover.vseg
    vr = vseg[np.minimum((prog * len(vseg)).astype(int), len(vseg) - 1)] \
        / float(vseg.mean())
    slow = np.clip(vr ** -0.5, 0.75, 1.45)           # slower => wider

    taper = FLOW_TAPER_START + (1.0 - FLOW_TAPER_START) * u ** 0.6
    grow = np.ones(rings)
    for ue, _f, _j, rb, ra in mover.events:
        grow *= np.interp(u, [ue, min(1.0, ue + 1.5 * r0 / total + 1e-9)],
                          [1.0, ra / rb])
    wobble = mover.wobble
    wob = (1.0 + 0.16 * wobble * _smooth_noise(rings, 16, rng)
           + 0.10 * wobble * _smooth_noise(rings, 4, rng))
    for _ in range(3 if mover.kind == "wide" else 1):   # thicker blobs
        c, w = rng.uniform(0.2, 0.9), rng.uniform(0.04, 0.09)
        wob += rng.uniform(0.25, 0.45) * 0.6 * wobble * np.exp(-((u - c) / w) ** 2)
    # Pooling swellings: real rivulets bulge at intervals instead of staying
    # a uniform strip. Cubing the sine makes them sparse; the envelope noise
    # fades them in and out along the run. Beads gather at these swellings
    # because build_trail_beads weights placement by how fast the width changes.
    lam = rng.uniform(5.0, 9.0) * r0
    pulse = 0.5 + 0.5 * np.sin(2.0 * np.pi * s / lam + rng.uniform(0.0, 6.283))
    env = np.clip(0.5 + 0.5 * _smooth_noise(rings, 20, rng), 0.0, 1.0)
    wob += (0.35 if mover.kind == "thin" else 0.15) * pulse ** 3 * env
    for ue, _f, _j, rb, ra in mover.events:             # bulge where a merge happened
        wob += min(0.5, (ra - rb) / rb) * np.exp(-((u - ue) / 0.035) ** 2)
    wob = np.maximum(wob, 0.35)
    half = FLOW_HALF_WIDTH * mover.width * r0 * taper * grow * slow * wob
    tip = np.clip(u / FLOW_TIP_LEN, 0.0, 1.0)         # taper the blunt start
    tip = tip * tip * (3.0 - 2.0 * tip)
    tipf = FLOW_TIP_MIN + (1.0 - FLOW_TIP_MIN) * tip
    half = half * tipf
    floor = (FLOW_MIN_HALF_WIDTH * p.min_radius * (0.5 + 0.5 * tip)
             if p is not None else 0.0)
    if p is not None:
        half = np.maximum(half, floor)
    half_l = np.maximum(half * np.clip(
        1.0 + 0.10 * wobble * _smooth_noise(rings, 5, rng), 0.7, 1.35), floor)
    half_r = np.maximum(half * np.clip(
        1.0 + 0.10 * wobble * _smooth_noise(rings, 5, rng), 0.7, 1.35), floor)
    centre = 0.10 * wobble * _smooth_noise(rings, 8, rng) * half
    height = FLOW_HEIGHT * 0.5 * (half_l + half_r)

    m = FLOW_PROFILE_VERTS
    th = math.pi - math.pi * np.arange(m) / (m - 1)   # one side to the other
    c_ = np.cos(th)[None, :]
    x = (np.where(c_ >= 0.0, half_r[:, None], half_l[:, None]) * c_
         + centre[:, None])
    z = (height[:, None] * np.abs(np.sin(th))[None, :] ** FLOW_PROFILE_POWER
         - 0.2 * height[:, None])
    ground = pts[:, None, :] + x[:, :, None] * side[:, None, :]
    nrm_all = np.repeat(nrm[:, None, :], m, axis=1)
    if sampler is not None:
        gflat, nflat = _project_points(sampler, ground.reshape(-1, 3),
                                       nrm_all.reshape(-1, 3))
        ground, nrm_all = gflat.reshape(rings, m, 3), nflat.reshape(rings, m, 3)
    co = (ground + z[:, :, None] * nrm_all).reshape(-1, 3)
    reveal = np.array([mover.start + mover.dur * flow_t_of_u(v) for v in prog])
    rv = Rivulet()
    rv.co, rv.topo, rv.reveal = co, _ribbon_topology(rings), reveal
    rv.pts, rv.half, rv.nrm, rv.side, rv.tan, rv.u = pts, half, nrm, side, tan, u
    rv.half_l, rv.half_r, rv.prog, rv.slow = half_l, half_r, prog, slow
    return rv


def build_trail_film(mover, rv, p, rng, sampler=None):
    """Soft wet strip under a trail. Returns (coords, topology, mask, reveal).

    `mask` is 1 along the centre and falls to 0 at the strip's edges through a
    smooth profile, broken up by correlated 2D noise so the wet area has an
    organic, patchy edge instead of a clean gradient. Each side has its own
    irregular width, and every vertex is snapped onto the surface (then lifted
    a hair) so the film never floats on curves.
    """
    m = FILM_PROFILE_VERTS
    rings = len(rv.pts)
    scale = max(0.1, float(getattr(p, "film_width", 1.0)))
    nl = _smooth_noise(rings, 9, rng)
    nr = _smooth_noise(rings, 9, rng)
    hf_l = np.maximum(rv.half_l * FILM_WIDTH_MUL * scale * (1.0 + 0.28 * nl),
                      rv.half_l * FILM_MIN_OVER_TRAIL)
    hf_r = np.maximum(rv.half_r * FILM_WIDTH_MUL * scale * (1.0 + 0.28 * nr),
                      rv.half_r * FILM_MIN_OVER_TRAIL)
    xs = np.linspace(-1.0, 1.0, m)
    lateral = np.where(xs[None, :] >= 0.0, xs[None, :] * hf_r[:, None],
                       xs[None, :] * hf_l[:, None])
    ground = rv.pts[:, None, :] + lateral[:, :, None] * rv.side[:, None, :]
    nrm_all = np.repeat(rv.nrm[:, None, :], m, axis=1)
    if sampler is not None:
        gflat, nflat = _project_points(sampler, ground.reshape(-1, 3),
                                       nrm_all.reshape(-1, 3))
        ground, nrm_all = gflat.reshape(rings, m, 3), nflat.reshape(rings, m, 3)
    lift = FILM_OFFSET_FRACTION * mover.r0
    co = (ground + lift * nrm_all).reshape(-1, 3)

    edge = 1.0 - np.abs(xs)
    prof = edge * edge * (3.0 - 2.0 * edge)              # smoothstep falloff
    t = np.clip(rv.u / FILM_FADE_IN, 0.0, 1.0)
    fade = 0.3 + 0.7 * t * t * (3.0 - 2.0 * t)
    breakup = _smooth_noise2d(rings, m, 6.0, 2.0, rng)
    mask = fade[:, None] * prof[None, :] * np.clip(0.80 + 0.22 * breakup,
                                                   0.35, 1.1)
    mask = np.clip(mask, 0.0, 1.0).reshape(-1)
    reveal = np.repeat(rv.reveal, m)
    return co, _ribbon_topology(rings, m), mask, reveal


def build_trail_beads(mover, rv, p, rng, sampler=None):
    """Small flat-capped beads left along a trail's edges.

    Beads gather where the trail changes width fast or where the droplet
    slowed (that is where real trails shed water), overlap the trail edge so
    they read as attached to it, scale with the local trail width, and big
    ones may have tiny satellites. Each appears a few frames after the head
    passes. Returns a list of (coords, topology, reveal frame per vertex).
    """
    if p is None or not getattr(p, "flow_beads", True):
        return []
    density = max(0.0, float(getattr(p, "flow_bead_density", 0.5)))
    r0, total = mover.r0, mover.total
    n = min(FLOW_BEAD_MAX,
            int(round(total / r0 * density * FLOW_BEADS_PER_RADIUS)))
    if n <= 0:
        return []
    scale = 0.55 + 0.45 * min(1.0, mover.width)       # thin trails: finer beads
    rings = len(rv.pts)
    rel = np.abs(np.gradient(rv.half)) / np.maximum(rv.half, 1e-9)
    rel = rel / max(float(rel.max()), 1e-9)
    slowz = np.clip(rv.slow - 1.0, 0.0, None)
    slowz = slowz / max(float(slowz.max()), 1e-9)
    w = 0.25 + 1.5 * rel + 1.0 * slowz
    w[:max(1, int(0.04 * rings))] = 0.0               # not on the very start
    cum = np.cumsum(w)
    mean_half = max(float(rv.half.mean()), 1e-9)
    ring_len = max(total / rings, 1e-9)
    out = []

    def make(i, sign, r, off, delay):
        pos = rv.pts[i] + rv.side[i] * (sign * off)
        n_i = rv.nrm[i]
        if sampler is not None:
            res = sampler.nearest(Vector((float(pos[0]), float(pos[1]),
                                          float(pos[2]))))
            if res is not None:
                q, qn, _d = res
                pos = np.array((q.x, q.y, q.z))
                n_i = 0.5 * np.array((qn.x, qn.y, qn.z)) + 0.5 * n_i
                n_i = n_i / max(float(np.linalg.norm(n_i)), 1e-9)
        t_i = rv.tan[i] - n_i * float(rv.tan[i] @ n_i)
        t_i = t_i / max(float(np.linalg.norm(t_i)), 1e-9)
        b_i = np.cross(n_i, t_i)
        view = _PropsView(p, segments=MICRO_SEGMENTS, embed=FLOW_BEAD_EMBED,
                          height=rng.uniform(*FLOW_BEAD_HEIGHT),
                          streak=rng.uniform(1.0, 1.5), max_radius=r)
        co, topo = build_stagnant_droplet(
            None, pos, t_i, b_i, Vector((float(n_i[0]), float(n_i[1]),
                                         float(n_i[2]))), r, view, rng)
        frame = (mover.start + mover.dur * flow_t_of_u(rv.prog[i]) + delay)
        out.append((co, topo, np.full(len(co), frame)))

    for _ in range(n):
        if len(out) >= FLOW_BEAD_MAX + 24:
            break
        i = min(int(np.searchsorted(cum, rng.random() * cum[-1])), rings - 1)
        sign = 1.0 if rng.random() < 0.5 else -1.0
        half_side = float(rv.half_r[i] if sign > 0 else rv.half_l[i])
        r = (r0 * rng.uniform(*FLOW_BEAD_SIZE) * scale
             * (0.65 + 0.7 * float(rv.half[i]) / mean_half))
        if rng.random() < FLOW_BEAD_BIG_CHANCE:
            r *= rng.uniform(1.0, 1.6)
        r = max(r, 0.25 * p.min_radius)
        off = half_side * rng.uniform(0.85, 1.15) + r * rng.uniform(0.0, 0.45)
        delay = rng.uniform(*FLOW_BEAD_DELAY)
        make(i, sign, r, off, delay)
        if r > 0.18 * r0 and rng.random() < 0.4:      # tiny satellites
            for _k in range(rng.choice((1, 2))):
                di = int(round(rng.uniform(-1.0, 1.0) * 2.0 * r / ring_len))
                j = min(max(i + di, 0), rings - 1)
                rs = max(r * rng.uniform(0.25, 0.45), 0.15 * p.min_radius)
                side_half = float(rv.half_r[j] if sign > 0 else rv.half_l[j])
                make(j, sign, rs, side_half + r * rng.uniform(0.7, 1.5),
                     delay + rng.uniform(1.0, 4.0))
    return out


def _stretch_head(co, centre, m):
    """Shape a moving droplet into an asymmetric teardrop along its travel axis.

    Keeps the leading front (+t) plump and rounded while drawing the trailing
    rear (-t) back into the rivulet and narrowing it gently so it blends with
    the trail rather than looking like a symmetric stretched oval.
    """
    if m.stretch <= 1.001 or len(m.pts) < 2:
        return co
    t = m.pts[min(2, len(m.pts) - 1)] - m.pts[0]
    ln = float(np.linalg.norm(t))
    if ln < 1e-9:
        return co
    t = t / ln
    c = np.asarray(centre, dtype=np.float64)
    v = np.asarray(co, dtype=np.float64) - c
    along = v @ t
    perp = v - np.outer(along, t)
    s_ext = m.stretch - 1.0
    # Trailing side stretches further back and tapers slightly inward.
    rear = np.minimum(along, 0.0)
    front = np.maximum(along, 0.0)
    new_along = front * (1.0 + 0.35 * s_ext) + rear * (1.0 + 1.45 * s_ext)
    taper = np.where(along < 0.0,
                     1.0 - 0.22 * np.minimum(1.0, (-along / max(m.r0, 1e-6))),
                     1.0 + 0.06 * np.minimum(1.0, (along / max(m.r0, 1e-6))))
    return (c + perp * taper[:, None] + np.outer(new_along, t)).astype(np.float32)


def build_flow_buffers(bm, job, rng):
    """Run iter_build_flow_buffers to the end and return its result."""
    gen = iter_build_flow_buffers(bm, job, rng)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value


def iter_build_flow_buffers(bm, job, rng):
    """Split `bm` into (static buffer, flow buffer, vertex attributes, ribbons).

    Moving and absorbed droplets keep their stagnant geometry; they just move
    into the flow buffer, together with one rivulet per mover. A generator
    (a step every couple of thousand droplets and per rivulet / film) so the
    modal operator can interleave it with the UI; the result is its return
    value.
    """
    plan, records = job.plan, job.records
    co_all = (np.concatenate(bm._chunks, axis=0) if bm._chunks
              else np.zeros((0, 3), dtype=np.float32))
    mover_rec = {m.rec: m for m in plan.movers}
    moved = set(mover_rec) | set(plan.absorbed)
    move_bases = {records[i].first for i in moved}

    static, flow = MeshBuffer(), MeshBuffer()
    new_base = {}
    head_of = {records[m.rec].first: m for m in plan.movers}
    rec_by_first = {r.first: r for r in records}
    static_recs = []
    copied = 0
    for topo, bases, lays in bm._groups.values():
        for base, lay in zip(bases, lays):
            sl = co_all[base:base + topo.nverts]
            if base in head_of:                       # moving heads: teardrop shape
                hm = head_of[base]
                sl = _stretch_head(sl, records[hm.rec].center, hm)
            if base in move_bases:
                new_base[base] = (flow.append(sl, topo, lay), topo.nverts)
            else:
                s_base = static.append(sl, topo, lay)
                orig = rec_by_first.get(base)
                if orig is not None:
                    static_recs.append(DropletRecord(
                        orig.center, s_base, orig.count,
                        radius=orig.radius, normal=orig.normal))
            copied += 1
            if copied % 2000 == 0:
                yield
    job.static_records = static_recs

    ribbons, beads = [], []
    for m in plan.movers:
        rv = build_rivulet(m, rng, job.props, job.sampler)
        ribbons.append(rv)
        beads.extend(build_trail_beads(m, rv, job.props, rng, job.sampler))
        yield
    films = []
    props = job.props
    if (props is not None and getattr(props, "film_enable", True)
            and getattr(props, "add_material", True)):
        for m, rv in zip(plan.movers, ribbons):
            films.append(build_trail_film(m, rv, props, rng, job.sampler))
            yield
    n_head = flow.vert_count
    for rv in ribbons:
        flow.append(rv.co, rv.topo, LAYER_TRAIL)
    for co, topo, _rev in beads:
        flow.append(co, topo, LAYER_TRAIL)
    for co, topo, _mask, _rev in films:
        flow.append(co, topo, LAYER_FILM)

    nv = flow.vert_count
    attrs = {k: np.zeros((nv, 3)) for k in FLOW_ATTRS_VEC}
    attrs.update({k: np.zeros(nv) for k in FLOW_ATTRS_FLOAT})
    attrs[FILM_ATTR] = np.zeros(nv)
    attrs["flow_start"][:] = FLOW_ABSORB_NEVER
    attrs["flow_dur"][:] = 1.0
    attrs["flow_abs"][:] = FLOW_ABSORB_NEVER
    attrs["flow_reveal"][:] = -FLOW_ABSORB_NEVER
    for key in ("flow_ef0", "flow_ef1"):
        attrs[key][:] = FLOW_ABSORB_NEVER

    for m in plan.movers:
        rec = records[m.rec]
        base, cnt = new_base[rec.first]
        sl = slice(base, base + cnt)
        attrs["flow_start"][sl] = m.start
        attrs["flow_dur"][sl] = m.dur
        attrs["flow_c"][sl] = rec.center
        wp = np.stack([np.interp(m.prog, m.s, m.pts[:, a])
                       for a in range(3)], 1)
        for k in range(FLOW_SEGMENTS):
            attrs[f"flow_d{k}"][sl] = wp[k + 1] - wp[k]
        if len(wp) >= 2:
            tan0 = wp[1] - wp[0]
            tlen = float(np.linalg.norm(tan0))
            if tlen > 1e-9:
                attrs["flow_tan"][sl] = tan0 / tlen
        for e, (_u, frame, _j, rb, ra) in enumerate(m.events):
            key = "flow_ef0" if e < 3 else "flow_ef1"
            ds = "flow_ds0" if e < 3 else "flow_ds1"
            attrs[key][sl, e % 3] = frame
            attrs[ds][sl, e % 3] = (ra - rb) / m.r0
    for j, (frame, target) in plan.absorbed.items():
        rec = records[j]
        base, cnt = new_base[rec.first]
        sl = slice(base, base + cnt)
        attrs["flow_c"][sl] = rec.center
        attrs["flow_abs"][sl] = frame
        attrs["flow_absdir"][sl] = target - np.array(rec.center)
    at = n_head
    for rv in ribbons:
        attrs["flow_reveal"][at:at + len(rv.co)] = np.repeat(
            rv.reveal, FLOW_PROFILE_VERTS)
        at += len(rv.co)
    for co, _topo, rev in beads:
        attrs["flow_reveal"][at:at + len(co)] = rev
        at += len(co)
    for co, _topo, mask, rev in films:
        attrs["flow_reveal"][at:at + len(co)] = rev
        attrs[FILM_ATTR][at:at + len(co)] = mask
        at += len(co)
    return static, flow, attrs, ribbons


def write_flow_attributes(me, attrs):
    for name, data in attrs.items():
        vec = data.ndim == 2
        a = me.attributes.new(name=name, type='FLOAT_VECTOR' if vec else 'FLOAT',
                              domain='POINT')
        a.data.foreach_set('vector' if vec else 'value',
                           np.asarray(data, dtype=np.float32).ravel())


def ensure_flow_group():
    """Shared Geometry Nodes group that plays back the baked flow attributes."""
    # The group's maths must match the attributes baked into the mesh, so it
    # is keyed by the settings it was built from. A stale group from an
    # older version is left alone (old objects keep working) and a fresh
    # one is made, instead of silently playing new data with old maths.
    key = (f"{FLOW_SEGMENTS}:{FLOW_ACCEL}:{FLOW_DECEL}:{FLOW_EVENT_FRAMES}:"
           f"{ANIM_MIN_SCALE}:bulge:dyn_stretch")
    for existing in bpy.data.node_groups:
        if existing.get("_droplet_flow_gn") == key:
            return existing
    ng = bpy.data.node_groups.new("Droplet_Flow", 'GeometryNodeTree')
    ng["_droplet_flow_gn"] = key
    try:
        _group_socket(ng, "Geometry", 'INPUT', 'NodeSocketGeometry')
        _group_socket(ng, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
        nodes, links = ng.nodes, ng.links

        def out(node, name):
            for o in node.outputs:
                if o.name == name and getattr(o, "enabled", True):
                    return o
            raise KeyError(name)

        def named(attr, dtype):
            n = nodes.new('GeometryNodeInputNamedAttribute')
            n.data_type = dtype
            n.inputs['Name'].default_value = attr
            return out(n, 'Attribute')

        def feed(sock, value):
            if isinstance(value, (int, float)):
                sock.default_value = value
            else:
                links.new(value, sock)

        def math_(op, a, b=None, clamp=False):
            n = nodes.new('ShaderNodeMath')
            n.operation = op
            n.use_clamp = clamp
            feed(n.inputs[0], a)
            if b is not None:
                feed(n.inputs[1], b)
            return n.outputs[0]

        def vec(op, a, b):
            n = nodes.new('ShaderNodeVectorMath')
            n.operation = op
            links.new(a, n.inputs[0])
            links.new(b, n.inputs[1])
            return n.outputs[0]

        def vscale(a, f):
            n = nodes.new('ShaderNodeVectorMath')
            n.operation = 'SCALE'
            links.new(a, n.inputs[0])
            feed(n.inputs[3], f)
            return n.outputs[0]

        def smooth(x):                                # smoothstep of a 0..1 value
            return math_('MULTIPLY', math_('MULTIPLY', x, x),
                         math_('SUBTRACT', 3.0, math_('MULTIPLY', x, 2.0)))

        def ramp(frame_val):                          # 0 -> 1 over the merge time
            return smooth(math_('DIVIDE', math_('SUBTRACT', frame, frame_val),
                                FLOW_EVENT_FRAMES, clamp=True))

        gin = nodes.new('NodeGroupInput')
        gout = nodes.new('NodeGroupOutput')
        position = out(nodes.new('GeometryNodeInputPosition'), 'Position')
        frame = out(nodes.new('GeometryNodeInputSceneTime'), 'Frame')
        c = named("flow_c", 'FLOAT_VECTOR')
        start = named("flow_start", 'FLOAT')
        dur = named("flow_dur", 'FLOAT')

        # time -> distance fraction (speed up, steady, slow to a stop)
        t = math_('DIVIDE', math_('SUBTRACT', frame, start), dur, clamp=True)
        v = _flow_speed()
        c1, c2 = FLOW_ACCEL, FLOW_DECEL
        m = math_('MINIMUM', t, c1)
        a = math_('MULTIPLY', math_('MULTIPLY', m, m), 1.0 / (2.0 * c1))
        b = math_('MAXIMUM', math_('SUBTRACT', math_('MINIMUM', t, 1.0 - c2), c1), 0.0)
        tau = math_('MAXIMUM', math_('SUBTRACT', t, 1.0 - c2), 0.0)
        d = math_('SUBTRACT', tau, math_('MULTIPLY', math_('MULTIPLY', tau, tau),
                                         1.0 / (2.0 * c2)))
        us = math_('MULTIPLY', math_('ADD', math_('ADD', a, b), d),
                   v * FLOW_SEGMENTS)

        disp = None
        for k in range(FLOW_SEGMENTS):
            wk = math_('SUBTRACT', us, float(k), clamp=True)
            term = vscale(named(f"flow_d{k}", 'FLOAT_VECTOR'), wk)
            disp = term if disp is None else vec('ADD', disp, term)

        # merge growth: 1 + sum(ds_k * ramp(ef_k))
        grow = None
        for ef, ds in (("flow_ef0", "flow_ds0"), ("flow_ef1", "flow_ds1")):
            efs = nodes.new('ShaderNodeSeparateXYZ')
            dss = nodes.new('ShaderNodeSeparateXYZ')
            links.new(named(ef, 'FLOAT_VECTOR'), efs.inputs[0])
            links.new(named(ds, 'FLOAT_VECTOR'), dss.inputs[0])
            for axis in ('X', 'Y', 'Z'):
                r_ = ramp(out(efs, axis))
                # slight overshoot: the droplet swells as it takes in water,
                # then settles to its new size
                bulge = math_('MULTIPLY',
                              math_('SINE', math_('MULTIPLY', r_, math.pi)), 0.12)
                term = math_('MULTIPLY', out(dss, axis), math_('ADD', r_, bulge))
                grow = term if grow is None else math_('ADD', grow, term)
        scale = math_('ADD', grow, 1.0)

        # absorbed droplets slide into the mover and shrink away
        a_t = ramp(named("flow_abs", 'FLOAT'))
        keep = math_('MAXIMUM', math_('SUBTRACT', 1.0, a_t), ANIM_MIN_SCALE)
        scale = math_('MULTIPLY', scale, keep)
        slide = vscale(named("flow_absdir", 'FLOAT_VECTOR'), a_t)

        rel = vscale(vec('SUBTRACT', position, c), scale)
        # Dynamic velocity-linked teardrop stretch + gentle surface-tension
        # pulse while moving (flow_tan is zero on trails, beads and films).
        tan = named("flow_tan", 'FLOAT_VECTOR')
        motion_env = math_('SINE', math_('MULTIPLY', t, math.pi))
        wobble = math_('MULTIPLY',
                       math_('SINE', math_('ADD', math_('MULTIPLY', frame, 0.42), start)),
                       0.08)
        dyn_k = math_('MULTIPLY', motion_env, math_('ADD', 0.28, wobble))
        dot_n = nodes.new('ShaderNodeVectorMath')
        dot_n.operation = 'DOT_PRODUCT'
        links.new(rel, dot_n.inputs[0])
        links.new(tan, dot_n.inputs[1])
        along = out(dot_n, 'Value')
        rel = vec('ADD', rel, vscale(tan, math_('MULTIPLY', along, dyn_k)))
        new_pos = vec('ADD', vec('ADD', vec('ADD', rel, c), disp), slide)

        setp = nodes.new('GeometryNodeSetPosition')
        links.new(gin.outputs[0], setp.inputs['Geometry'])
        links.new(new_pos, setp.inputs['Position'])

        # rivulet appears as the head passes
        hide = math_('LESS_THAN', frame, named("flow_reveal", 'FLOAT'))
        dele = nodes.new('GeometryNodeDeleteGeometry')
        dele.domain = 'POINT'
        links.new(setp.outputs['Geometry'], dele.inputs['Geometry'])
        links.new(hide, dele.inputs['Selection'])
        links.new(dele.outputs['Geometry'], gout.inputs[0])
    except BaseException:
        bpy.data.node_groups.remove(ng)
        raise
    return ng


def _host_height(obj):
    """Vertical extent of the target in world space."""
    zs = [(obj.matrix_world @ Vector(c)).z for c in obj.bound_box]
    return max(max(zs) - min(zs), 1e-6)


# ----------------------------------------------------------------------------
# Animation (Chunk 4)
# ----------------------------------------------------------------------------
ANIM_SEQUENTIAL = "SEQUENTIAL"
ANIM_BATCH = "BATCH"
ANIM_PROGRESSIVE = "PROGRESSIVE"
FORM_INSTANT = "INSTANT"
FORM_SCALE_UP = "SCALE_UP"
FORM_GRADUAL = "GRADUAL"
FORM_RANDOMIZED = "RANDOMIZED"
ANIM_MODES = (ANIM_SEQUENTIAL, ANIM_BATCH, ANIM_PROGRESSIVE)
FORM_STYLES = (FORM_INSTANT, FORM_SCALE_UP, FORM_GRADUAL, FORM_RANDOMIZED)

ANIM_EPS = 0.25
ANIM_MIN_SCALE = 2e-3
RANDOM_DURATION = (0.5, 1.5)
PROGRESSIVE_JITTER = 0.15
ATTR_START = "drop_start"
ATTR_DURATION = "drop_duration"
ATTR_CENTER = "drop_center"
NOT_ANIMATED_START = -1.0e9
MODIFIER_NAME = "Droplet Formation"


class DropletRecord:
    __slots__ = ("center", "first", "count", "verts", "radius", "normal")

    def __init__(self, center, first, count, verts=None, radius=0.0,
                 normal=(0.0, 0.0, 1.0)):
        self.center = center
        self.first = first
        self.count = count
        self.verts = verts
        self.radius = radius
        self.normal = normal


class AnimationSettings:
    def __init__(self, mode, style, start, frames_per_droplet, interval,
                 random_timing, randomness, batch_size, duration, seed):
        self.mode, self.style, self.start = mode, style, start
        self.frames_per_droplet = frames_per_droplet
        self.interval, self.random_timing = interval, random_timing
        self.randomness, self.batch_size = randomness, batch_size
        self.duration, self.seed = duration, seed


class AnimationPlan:
    def __init__(self, starts, durations, style, end_frame):
        self.starts, self.durations = starts, durations
        self.style, self.end_frame = style, end_frame


class AnimationError(Exception):
    pass


def _clamped(name, value, default, lo, hi, warnings, integer=False):
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = float(default)
    if not math.isfinite(v):
        v = float(default)
    out = min(max(v, lo), hi)
    if integer:
        out = int(round(out))
    if out != v:
        warnings.append(f"{name} adjusted to {out:g} (allowed {lo:g} to {hi:g})")
    return out


def resolve_animation_settings(p):
    w = []
    mode = getattr(p, "anim_mode", ANIM_SEQUENTIAL)
    if mode not in ANIM_MODES:
        w.append(f"Unknown animation mode {mode!r}; using Sequential")
        mode = ANIM_SEQUENTIAL
    style = getattr(p, "anim_style", FORM_SCALE_UP)
    if style not in FORM_STYLES:
        w.append(f"Unknown formation {style!r}; using Scale Up")
        style = FORM_SCALE_UP
    s = AnimationSettings(
        mode, style,
        _clamped("Start Frame", getattr(p, "anim_start_frame", 1), 1,
                 0, 1000000, w, integer=True),
        _clamped("Frames Per Droplet", getattr(p, "anim_frames_per_droplet", 12),
                 12, 0, 10000, w, integer=True),
        _clamped("Frame Interval", getattr(p, "anim_interval", 2.0), 2.0,
                 0.0, 10000.0, w),
        bool(getattr(p, "anim_random_timing", True)),
        _clamped("Timing Randomness", getattr(p, "anim_randomness", 0.5), 0.5,
                 0.0, 1.0, w),
        _clamped("Batch Size", getattr(p, "anim_batch_size", 10), 10,
                 1, 100000, w, integer=True),
        _clamped("Animation Duration", getattr(p, "anim_duration", 120), 120,
                 0, 1000000, w, integer=True),
        _clamped("Animation Seed", getattr(p, "anim_seed", 1), 1,
                 0, 2 ** 31 - 1, w, integer=True))
    if mode == ANIM_SEQUENTIAL and s.interval == 0.0:
        w.append("Frame Interval is 0: all droplets start on the same frame")
    if mode == ANIM_BATCH and s.interval == 0.0:
        w.append("Frame Interval is 0: all batches start on the same frame")
    if mode == ANIM_PROGRESSIVE and s.duration == 0:
        w.append("Animation Duration is 0: all droplets start on the same frame")
    return s, w


def plan_animation(positions, s):
    n = len(positions)
    rng = random.Random(s.seed)
    jitter = s.randomness if s.random_timing else 0.0
    starts = [0.0] * n

    if s.mode == ANIM_SEQUENTIAL:
        amp = jitter * s.interval
        for i in range(n):
            u = rng.uniform(-1.0, 1.0)
            starts[i] = s.start + max(0.0, i * s.interval + u * amp)
    elif s.mode == ANIM_BATCH:
        nb = -(-n // s.batch_size)
        us = [rng.uniform(-1.0, 1.0) for _ in range(nb)]
        amp = jitter * s.interval
        for i in range(n):
            g = i // s.batch_size
            starts[i] = s.start + max(0.0, g * s.interval + us[g] * amp)
    else:
        d = [rng.gauss(0.0, 1.0) for _ in range(3)]
        length = math.sqrt(sum(c * c for c in d))
        d = [c / length for c in d] if length > 0.0 else [0.0, 0.0, 1.0]
        us = [rng.uniform(-1.0, 1.0) for _ in range(n)]
        keys = [sum(a * b for a, b in zip(pos, d)) for pos in positions]
        order = sorted(range(n), key=lambda i: (keys[i], i))
        amp = jitter * PROGRESSIVE_JITTER * s.duration
        for rank, i in enumerate(order):
            frac = rank / (n - 1) if n > 1 else 0.0
            t = frac * s.duration + us[i] * amp
            starts[i] = s.start + min(max(t, 0.0), float(s.duration))

    base = 0.0 if s.style == FORM_INSTANT else float(s.frames_per_droplet)
    if s.style == FORM_RANDOMIZED:
        drng = random.Random(f"droplet-duration:{s.seed}")
        lo, hi = RANDOM_DURATION
        durations = [base * (lo + (hi - lo) * drng.random()) for _ in range(n)]
    else:
        durations = [base] * n
    for i in range(n):
        if durations[i] < ANIM_EPS:
            starts[i] -= ANIM_EPS
            durations[i] = ANIM_EPS
    end = max((a + b for a, b in zip(starts, durations)), default=float(s.start))
    return AnimationPlan(starts, durations, s.style, end)


def formation_progress(frame, start, duration, style):
    t = min(max((frame - start) / max(duration, ANIM_EPS), 0.0), 1.0)
    if style == FORM_SCALE_UP:
        return 1.0 - (1.0 - t) * (1.0 - t)
    if style in (FORM_GRADUAL, FORM_RANDOMIZED):
        return t * t * (3.0 - 2.0 * t)
    return t


def droplet_vertex_attributes(records, plan, vert_count):
    if len(records) != len(plan.starts):
        raise ValueError("records and plan disagree on the droplet count")
    start = [NOT_ANIMATED_START] * vert_count
    dur = [1.0] * vert_count
    center = [0.0] * (3 * vert_count)
    for rec, s, d in zip(records, plan.starts, plan.durations):
        verts = getattr(rec, "verts", None)
        if verts is not None and all(
                0 <= getattr(v, "index", -1) < vert_count for v in verts):
            c = list(rec.center)
            for v in verts:
                idx = v.index
                start[idx] = s
                dur[idx] = d
                center[3 * idx:3 * idx + 3] = c
        else:
            lo, hi = rec.first, rec.first + rec.count
            if lo < 0 or hi > vert_count:
                raise ValueError("droplet vertex range outside the mesh")
            start[lo:hi] = [s] * rec.count
            dur[lo:hi] = [d] * rec.count
            center[3 * lo:3 * hi] = list(rec.center) * rec.count
    return {ATTR_START: ('FLOAT', start), ATTR_DURATION: ('FLOAT', dur),
            ATTR_CENTER: ('FLOAT_VECTOR', center)}


def write_animation_attributes(me, attrs):
    for name, (kind, data) in attrs.items():
        attr = me.attributes.new(name=name, type=kind, domain='POINT')
        attr.data.foreach_set('vector' if kind == 'FLOAT_VECTOR' else 'value',
                              data)


def build_formation_node_group(style):
    ng = bpy.data.node_groups.new("Droplet_Formation", 'GeometryNodeTree')
    ng["_droplet_formation_gn"] = True
    try:
        _group_socket(ng, "Geometry", 'INPUT', 'NodeSocketGeometry')
        _group_socket(ng, "Geometry", 'OUTPUT', 'NodeSocketGeometry')
        nodes, links = ng.nodes, ng.links

        def out(node, name):
            for o in node.outputs:
                if o.name == name and getattr(o, "enabled", True):
                    return o
            raise KeyError(name)

        def named(attr, dtype):
            n = nodes.new('GeometryNodeInputNamedAttribute')
            n.data_type = dtype
            n.inputs['Name'].default_value = attr
            return out(n, 'Attribute')

        def feed(sock, value):
            if isinstance(value, (int, float)):
                sock.default_value = value
            else:
                links.new(value, sock)

        def math_(op, a, b=None, clamp=False):
            n = nodes.new('ShaderNodeMath')
            n.operation = op
            n.use_clamp = clamp
            feed(n.inputs[0], a)
            if b is not None:
                feed(n.inputs[1], b)
            return n.outputs[0]

        def vec(op, a, b):
            n = nodes.new('ShaderNodeVectorMath')
            n.operation = op
            links.new(a, n.inputs[0])
            links.new(b, n.inputs[1])
            return n.outputs[0]

        gin = nodes.new('NodeGroupInput')
        gout = nodes.new('NodeGroupOutput')
        position = out(nodes.new('GeometryNodeInputPosition'), 'Position')
        frame = out(nodes.new('GeometryNodeInputSceneTime'), 'Frame')
        center = named(ATTR_CENTER, 'FLOAT_VECTOR')
        start = named(ATTR_START, 'FLOAT')
        dur = named(ATTR_DURATION, 'FLOAT')

        t = math_('DIVIDE', math_('SUBTRACT', frame, start), dur, clamp=True)
        if style == FORM_SCALE_UP:
            inv = math_('SUBTRACT', 1.0, t)
            scale = math_('SUBTRACT', 1.0, math_('MULTIPLY', inv, inv))
        elif style in (FORM_GRADUAL, FORM_RANDOMIZED):
            three = math_('SUBTRACT', 3.0, math_('MULTIPLY', t, 2.0))
            scale = math_('MULTIPLY', math_('MULTIPLY', t, t), three)
        else:
            scale = t
        scale = math_('MAXIMUM', scale, ANIM_MIN_SCALE)

        offset = vec('SUBTRACT', position, center)
        scaled = nodes.new('ShaderNodeVectorMath')
        scaled.operation = 'SCALE'
        links.new(offset, scaled.inputs[0])
        links.new(scale, scaled.inputs[3])
        new_pos = vec('ADD', scaled.outputs[0], center)

        setp = nodes.new('GeometryNodeSetPosition')
        links.new(gin.outputs[0], setp.inputs['Geometry'])
        links.new(new_pos, setp.inputs['Position'])
        links.new(setp.outputs['Geometry'], gout.inputs[0])
    except BaseException:
        bpy.data.node_groups.remove(ng)
        raise
    return ng


def add_formation_modifier(obj, ng):
    mod = obj.modifiers.new(MODIFIER_NAME, 'NODES')
    mod.node_group = ng
    return mod


def frame_warnings(plan, scene):
    out = []
    if not plan.starts:
        return out
    first, last = min(plan.starts), plan.end_frame
    fs, fe = getattr(scene, "frame_start", None), getattr(scene, "frame_end", None)
    if fs is not None and first < fs:
        out.append(f"Animation starts at frame {first:g}, before the scene "
                   f"start ({fs})")
    if fe is not None and last > fe:
        out.append(f"Animation ends at frame {last:g}, after the scene end "
                   f"({fe}); raise the End frame to see every droplet formed")
    return out


class AnimationResult:
    def __init__(self, obj, stats, plan, warnings):
        self.obj, self.stats, self.plan, self.warnings = obj, stats, plan, warnings


_log = logging.getLogger(__name__)


def _id_name(item):
    try:
        return item.name
    except ReferenceError:
        return "<already removed>"


def _discard(obj, me, ng, op=None):
    """Roll back a failed generation and return a list of cleanup failures.

    Order matters: unlink the object from every collection, remove the object
    (this also drops its modifier's reference to the node group), then remove
    the mesh and finally the node group, so neither is still in use when it
    is deleted. Each step runs even if an earlier one failed. Failures are
    logged and, when `op` (an operator) is given, reported as a warning; a
    datablock that is already gone is not a failure.
    """
    failures = []

    def attempt(label, item, fn):
        try:
            fn()
        except ReferenceError:
            pass    # datablock already freed, nothing left to clean up
        except Exception as exc:
            failures.append(
                f"{label} '{_id_name(item)}': {type(exc).__name__}: {exc}")

    if obj is not None:
        try:
            colls = list(obj.users_collection)
        except ReferenceError:
            colls = []
        for coll in colls:
            attempt("unlink object", obj, lambda c=coll: c.objects.unlink(obj))
        attempt("remove object", obj,
                lambda: bpy.data.objects.remove(obj, do_unlink=True))
    if me is not None:
        attempt("remove mesh", me,
                lambda: bpy.data.meshes.remove(me, do_unlink=True))
    if ng is not None:
        attempt("remove node group", ng,
                lambda: bpy.data.node_groups.remove(ng, do_unlink=True))

    if failures:
        msg = "Droplet rollback incomplete: " + "; ".join(failures)
        _log.warning(msg)
        if op is not None:
            op.report({'WARNING'}, msg + ". Use File > Clean Up > Purge "
                                         "Unused Data to clear leftovers.")
    return failures


def _material_slots_of(obj):
    """The target's material slots as (material name or None, link), in order.
    Taken before and after generation: generation writes only to the meshes it
    creates, so this must never change."""
    if obj is None:
        return None
    return [(s.material.name if s.material else None, s.link)
            for s in obj.material_slots]


def _warn_if_target_changed(op, obj, before):
    if obj is None or before is None:
        return
    now = _material_slots_of(obj)
    if now != before:
        msg = (f"'{obj.name}' material slots changed during generation "
               f"({before} -> {now}). The add-on never writes to the target, "
               f"so something else did; check Edit > Undo History.")
        _log.error(msg)
        op.report({'ERROR'}, msg)


def _tag_droplets_object(obj, src_obj):
    obj["is_droplets_object"] = True
    obj["droplet_source"] = src_obj.name if src_obj is not None else ""


def remove_droplets(host=None, keep=()):
    """Remove generated Droplets / Droplets_Flow objects for `host` (or the
    fallback plane when `host` is None), except any object in `keep`.
    Returns the number of removed objects."""
    keep_ids = {id(o) for o in keep}
    host_name = host.name if host is not None else None
    n = 0
    for o in list(bpy.data.objects):
        if not o.get("is_droplets_object") or id(o) in keep_ids:
            continue
        src = o.get("droplet_source")
        if host_name is not None:
            if src != host_name:
                continue
        elif src not in (None, ""):
            continue
        me = getattr(o, "data", None)
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
        n += 1
    return n


def _select_result_keep_source_active(context, obj, src_obj):
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    if src_obj is not None and src_obj.name in context.view_layer.objects:
        context.view_layer.objects.active = src_obj
    else:
        context.view_layer.objects.active = obj


# ----------------------------------------------------------------------------
# Operators (Modal with Progress + ESC Cancel, plus Synchronous Execute)
# ----------------------------------------------------------------------------
def _finish_layers(context, op, p, bm, src_obj, stats, micro, flow=None,
                   prebuilt=None):
    """Create the Droplets object (if anything was placed) and Moisture shell.

    With a flow plan, the moving droplets and their rivulets go to a second
    object, "Droplets_Flow", driven by a Geometry Nodes modifier; the static
    Droplets object keeps everything else.
    Returns (droplets_obj, shell, main_material, flow_obj).
    A failure while building the droplet objects is rolled back and re-raised;
    a failure of the optional moisture shell only warns.
    """
    micro_placed = micro.stats.placed if micro is not None else 0
    me = obj = mat = fme = fobj = None
    slots_before = _material_slots_of(src_obj)
    split = flow is not None and flow.plan is not None and bool(flow.plan.movers)
    if stats.placed + micro_placed > 0:
        static = fbuf = None
        try:
            source, attrs = bm, None
            if split:
                static, fbuf, attrs, _ribbons = prebuilt or build_flow_buffers(
                    bm, flow, random.Random(int(p.seed) * 104729 + 13))
                source = static
            me = bpy.data.meshes.new("Droplets")
            source.to_mesh(me)
            obj = bpy.data.objects.new("Droplets", me)
            _tag_droplets_object(obj, src_obj)
            context.collection.objects.link(obj)
            if p.add_material:
                mat = build_material(p)                     # slot 0: main
                me.materials.append(mat)
                if micro_placed:
                    me.materials.append(build_micro_material(p))   # slot 1
            if split:
                ng = ensure_flow_group()
                fme = bpy.data.meshes.new("Droplets_Flow")
                fbuf.to_mesh(fme)
                write_flow_attributes(fme, attrs)
                fobj = bpy.data.objects.new("Droplets_Flow", fme)
                _tag_droplets_object(fobj, src_obj)
                mod = fobj.modifiers.new(FLOW_MODIFIER_NAME, 'NODES')
                mod.node_group = ng
                context.collection.objects.link(fobj)
                if mat is not None:
                    fme.materials.append(mat)                   # slot 0: heads
                    fme.materials.append(build_trail_material(p))  # slot 1
                    if p.film_enable:
                        fme.materials.append(ensure_film_material(p))  # slot 2
        except BaseException:
            _discard(fobj, fme, None, op=op)
            _discard(obj, me, None, op=op)
            raise
        finally:
            for buf in (static, fbuf):
                if buf is not None:
                    buf.free()
        keep = tuple(o for o in (obj, fobj) if o is not None)
        remove_droplets(src_obj, keep=keep)
        _tidy_name(obj, "Droplets")
        if fobj is not None:
            _tidy_name(fobj, "Droplets_Flow")

    shell = None
    if p.moisture_enable:
        if src_obj is None:
            op.report({'WARNING'},
                      "Base moisture needs a mesh target; skipped on the "
                      "fallback plane")
        else:
            try:
                shell = create_moisture_shell(context, p, src_obj)
            except Exception as exc:
                _log.warning("Moisture shell failed: %s", exc)
                op.report({'WARNING'}, f"Moisture shell failed: {exc}")
    _warn_if_target_changed(op, src_obj, slots_before)
    return obj, shell, mat, fobj


def _sync_spacing(op, p):
    """Raise a stored Spacing below the model's floor (older scenes could hold
    one, e.g. 0) so the predicted count and the placement use the same value."""
    if p.spacing < MIN_SPACING_EFFECTIVE:
        p.spacing = MIN_SPACING_EFFECTIVE
        op.report({'INFO'}, f"Spacing raised to {MIN_SPACING_EFFECTIVE:g}, the "
                            f"lowest value the density model plans for")


def _flow_job_for(context, p, sampler, src_obj, main_count):
    """FlowJob when Flowing is on and the target is a mesh, else None."""
    if (p.behaviour_mode != 'FLOWING' or sampler is None or src_obj is None
            or main_count <= 0 or p.flow_count <= 0):
        return None
    sc = context.scene
    return FlowJob(sampler, sc.frame_start, sc.frame_end,
                   _host_height(src_obj), props=p)


def _flow_report(op, flow, scene):
    if flow is None or flow.plan is None:
        return
    if not flow.plan.movers:
        op.report({'WARNING'}, "Flowing: no droplet sits on a slope steep "
                               "enough to run; nothing flows")
    elif flow.plan.end_frame > scene.frame_end:
        op.report({'WARNING'}, f"Flow runs until frame {flow.plan.end_frame:.0f}"
                               f", after the scene end ({scene.frame_end})")


def _record_micro_diag(p, micro):
    p.diag_micro_target_count = micro.stats.requested if micro is not None else 0
    p.diag_micro_placed_count = micro.stats.placed if micro is not None else 0


def _micro_report(op, micro):
    if micro is None:
        return
    st = micro.stats
    if micro.capped:
        op.report({'WARNING'},
                  f"Microdroplets: full coverage at this size needs about "
                  f"{micro.full_count:.0f} droplets but Micro Cap is "
                  f"{micro.cap}, so Density 1 is limited to {micro.cap}. "
                  f"Raise Size (fewer, larger droplets) or the cap.")
    if st.placed < st.requested:
        why = {STOP_STALLED: "no free room left",
               STOP_ATTEMPTS: "attempt limit reached"}.get(
                   st.stop, "the surface stopped providing samples")
        pct = 100.0 * st.placed / max(st.requested, 1)
        op.report({'WARNING'},
                  f"Microdroplets: placed {st.placed} of {st.requested} "
                  f"({pct:.0f}%, {why}). Lower Micro Density or Size "
                  f"Variation.")
    if micro.conformed:
        op.report({'INFO'},
                  f"Microdroplets: {micro.conformed} sat on tight curvature "
                  f"and were conformed to the surface")


def _make_haze(context, op, p, src_obj):
    """Create the cold-haze shell when enabled; failures only warn."""
    if not p.haze_enable:
        return None
    if src_obj is None:
        op.report({'WARNING'}, "Cold haze needs a mesh target; skipped on the "
                               "fallback plane")
        return None
    try:
        return create_haze_shell(context, p, src_obj)
    except Exception as exc:
        _log.warning("Cold haze shell failed: %s", exc)
        op.report({'WARNING'}, f"Cold haze failed: {exc}")
        return None


def _wants_shell(p, src_obj):
    """True when a moisture or cold-haze shell is requested on a mesh."""
    return (p.moisture_enable or p.haze_enable) and src_obj is not None


def _layer_summary(stats, micro, shell, flow=None, haze=None):
    parts = []
    if stats.requested:
        parts.append(f"{stats.placed} droplets")
    if flow is not None and flow.plan is not None and flow.plan.movers:
        merges = sum(len(m.events) for m in flow.plan.movers)
        parts.append(f"{len(flow.plan.movers)} flowing ({merges} merges)")
    if micro is not None:
        ms = micro.stats
        parts.append(f"{ms.placed} microdroplets" if ms.placed >= ms.requested
                     else f"{ms.placed} of {ms.requested} microdroplets")
    if shell is not None:
        parts.append("a moisture shell")
    if haze is not None:
        parts.append("a cold haze shell")
    return "Created " + (", ".join(parts) if parts else "nothing")


def _nothing_to_do(p, src_obj, main_count, micro):
    return (main_count == 0 and micro is None
            and not _wants_shell(p, src_obj))


_NAV_EVENTS = frozenset({
    'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'WHEELINMOUSE',
    'WHEELOUTMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM', 'MOUSEROTATE',
    'NDOF_MOTION', 'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE',
    'NUMPAD_0', 'NUMPAD_1', 'NUMPAD_2', 'NUMPAD_3', 'NUMPAD_4',
    'NUMPAD_5', 'NUMPAD_6', 'NUMPAD_7', 'NUMPAD_8', 'NUMPAD_9',
    'NUMPAD_PERIOD', 'NUMPAD_PLUS', 'NUMPAD_MINUS',
})


class DROPLETS_OT_generate(bpy.types.Operator):
    bl_idname = "droplets.generate"
    bl_label = "Generate Droplets"
    bl_description = "Scatter water droplets by density on the active mesh (or plane)"
    bl_options = {'REGISTER', 'UNDO'}

    _timer = None
    _bm = None
    _gen = None
    _stats = None
    _micro = None
    _flow = None
    _src_obj = None
    _finished = False
    _buf_gen = None          # flow buffers being built, a slice per timer tick
    _prebuilt = None         # their finished result

    def _cleanup_modal(self, context):
        wm = context.window_manager
        if self._timer is not None:
            wm.event_timer_remove(self._timer)
            self._timer = None
        wm.progress_end()
        if self._bm is not None:
            self._bm.free()
            self._bm = None
        self._gen = None
        self._micro = None
        self._flow = None
        self._buf_gen = None
        self._prebuilt = None

    def _finalize(self, context):
        p = context.scene.droplet_props
        stats, micro, flow = self._stats, self._micro, self._flow
        p.diag_placed_count = stats.placed
        placed = stats.placed + (micro.stats.placed if micro is not None else 0)
        if placed == 0 and not _wants_shell(p, self._src_obj):
            self._cleanup_modal(context)
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        # The trails, beads and films are the slow part of finishing: build them
        # a slice per timer tick (Esc still cancels) before the final, quick
        # mesh creation.
        if (self._prebuilt is None and self._buf_gen is None and flow is not None
                and flow.plan is not None and flow.plan.movers):
            self._buf_gen = iter_build_flow_buffers(
                self._bm, flow, random.Random(int(p.seed) * 104729 + 13))
            return {'RUNNING_MODAL'}

        try:
            obj, shell, mat, fobj = _finish_layers(
                context, self, p, self._bm, self._src_obj, stats, micro, flow,
                prebuilt=self._prebuilt)
        except BaseException:
            self._cleanup_modal(context)
            raise

        self._cleanup_modal(context)
        _flow_report(self, flow, context.scene)
        _record_micro_diag(context.scene.droplet_props, micro)
        _micro_report(self, micro)
        haze = _make_haze(context, self, p, self._src_obj)

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        result = (obj if obj is not None
                  else shell if shell is not None else haze)
        if result is not None:
            _select_result_keep_source_active(context, result, self._src_obj)

        if stats.reached:
            self.report({'INFO'}, _layer_summary(stats, micro, shell, flow, haze))
        else:
            self.report({'WARNING'}, shortfall_message(stats))
        return {'FINISHED'}

    def invoke(self, context, event):
        if context.window is None:
            return self.execute(context)

        p = context.scene.droplet_props
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}
        _sync_spacing(self, p)

        src_obj, err = resolve_source_object(context)
        if err:
            self.report({'ERROR'}, err)
            return {'CANCELLED'}

        rng = random.Random(p.seed)
        sample, sampler = surface_sampler_pair(context, p, rng, target_obj=src_obj)
        target_count, area = resolve_target_count(sampler, p)
        if target_count <= 0:
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        main_count = target_count if p.main_enable else 0
        micro = make_micro_plan(context, p, sampler, area)
        if _nothing_to_do(p, src_obj, main_count, micro):
            self.report({'ERROR'}, "Nothing to generate: enable Main Droplets, "
                                   "Microdroplets or Base Moisture")
            return {'CANCELLED'}

        self._src_obj = src_obj
        self._stats = PlacementStats(main_count)
        self._micro = micro
        self._flow = _flow_job_for(context, p, sampler, src_obj, main_count)
        self._bm = MeshBuffer()
        conform = (
            sampler.conform_coords
            if (sampler is not None and p.conform_surface)
            else None
        )
        self._gen = iter_build_layers(
            self._bm, sample, rng, p, self._stats, micro, conform=conform,
            flow=self._flow
        )

        wm = context.window_manager
        wm.progress_begin(
            0, max(1, main_count + (micro.stats.requested if micro else 0)))
        self._timer = wm.event_timer_add(0.005, window=context.window)
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'}:
            self._cleanup_modal(context)
            self.report({'WARNING'}, "Droplet generation cancelled")
            return {'CANCELLED'}

        if event.type == 'TIMER' and self._buf_gen is not None:
            t0 = time.monotonic()
            try:
                while time.monotonic() - t0 < MODAL_TIME_BUDGET_SEC:
                    next(self._buf_gen)
            except StopIteration as stop:
                self._prebuilt, self._buf_gen = stop.value, None
                return self._finalize(context)
            except BaseException:
                self._cleanup_modal(context)
                raise
            return {'RUNNING_MODAL'}

        if event.type == 'TIMER':
            t0 = time.monotonic()
            done = False
            try:
                while time.monotonic() - t0 < MODAL_TIME_BUDGET_SEC:
                    next(self._gen)
            except StopIteration:
                done = True
            except BaseException:
                self._cleanup_modal(context)
                raise

            micro_placed = self._micro.stats.placed if self._micro else 0
            context.window_manager.progress_update(
                self._stats.placed + micro_placed)
            if done:
                return self._finalize(context)
        if event.type in _NAV_EVENTS:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}

    def execute(self, context):
        p = context.scene.droplet_props
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}
        _sync_spacing(self, p)

        src_obj, err = resolve_source_object(context)
        if err:
            self.report({'ERROR'}, err)
            return {'CANCELLED'}

        rng = random.Random(p.seed)
        sample, sampler = surface_sampler_pair(context, p, rng, target_obj=src_obj)
        target_count, area = resolve_target_count(sampler, p)
        if target_count <= 0:
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        main_count = target_count if p.main_enable else 0
        micro = make_micro_plan(context, p, sampler, area)
        if _nothing_to_do(p, src_obj, main_count, micro):
            self.report({'ERROR'}, "Nothing to generate: enable Main Droplets, "
                                   "Microdroplets or Base Moisture")
            return {'CANCELLED'}

        stats = PlacementStats(main_count)
        bm = MeshBuffer()
        flow = _flow_job_for(context, p, sampler, src_obj, main_count)
        try:
            conform = (
                sampler.conform_coords
                if (sampler is not None and p.conform_surface)
                else None
            )
            for _ in iter_build_layers(bm, sample, rng, p, stats, micro,
                                       conform=conform, flow=flow):
                pass

            p.diag_placed_count = stats.placed
            placed = stats.placed + (micro.stats.placed if micro else 0)
            if placed == 0 and not _wants_shell(p, src_obj):
                self.report({'ERROR'}, "Could not sample the surface")
                return {'CANCELLED'}

            obj, shell, mat, fobj = _finish_layers(
                context, self, p, bm, src_obj, stats, micro, flow)
        finally:
            bm.free()
        _flow_report(self, flow, context.scene)
        _record_micro_diag(context.scene.droplet_props, micro)
        _micro_report(self, micro)
        haze = _make_haze(context, self, p, src_obj)

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        result = (obj if obj is not None
                  else shell if shell is not None else haze)
        if result is not None:
            _select_result_keep_source_active(context, result, src_obj)

        if stats.reached:
            self.report({'INFO'}, _layer_summary(stats, micro, shell, flow, haze))
        else:
            self.report({'WARNING'}, shortfall_message(stats))
        return {'FINISHED'}


class DROPLETS_OT_remove_moisture(bpy.types.Operator):
    bl_idname = "droplets.remove_moisture"
    bl_label = "Remove Moisture"
    bl_description = ("Delete the Moisture shell of the target mesh (every "
                      "Moisture shell if no mesh is targeted) and its "
                      "generated resources. Your own materials are untouched")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        src_obj, _err = resolve_source_object(context)
        n = remove_moisture(src_obj)
        if n == 0:
            self.report({'INFO'}, "No Moisture shell to remove")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Removed {n} Moisture shell(s)")
        return {'FINISHED'}


class DROPLETS_OT_generate_haze(bpy.types.Operator):
    bl_idname = "droplets.generate_haze"
    bl_label = "Generate Cold Haze"
    bl_description = ("Create or rebuild the Cold Haze shell on the target "
                      "mesh without regenerating any droplets")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.droplet_props
        if not p.haze_enable:
            self.report({'ERROR'}, "Tick Enable Cold Haze first")
            return {'CANCELLED'}
        src_obj, err = resolve_source_object(context)
        if err or src_obj is None:
            self.report({'ERROR'}, err or "Select a target mesh first")
            return {'CANCELLED'}
        try:
            create_haze_shell(context, p, src_obj)
        except Exception as exc:
            _log.warning("Cold haze shell failed: %s", exc)
            self.report({'ERROR'}, f"Cold haze failed: {exc}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Cold haze created on {src_obj.name}")
        return {'FINISHED'}


class DROPLETS_OT_remove_haze(bpy.types.Operator):
    bl_idname = "droplets.remove_haze"
    bl_label = "Remove Cold Haze"
    bl_description = ("Delete the Cold Haze shell of the target mesh (every "
                      "haze shell if no mesh is targeted) and its generated "
                      "resources. Droplets, moisture and your own materials "
                      "are untouched")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        src_obj, _err = resolve_source_object(context)
        n = remove_haze(src_obj)
        if n == 0:
            self.report({'INFO'}, "No Cold Haze shell to remove")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Removed {n} Cold Haze shell(s)")
        return {'FINISHED'}


# One-click looks. Sizes (Min/Max Radius) are scene-scale dependent, so looks
# never touch them; set those for your object first.
LOOKS = {
    # References: fog gradient + banded condensation + wiped trails.
    "COLD_GLASS": dict(
        main_enable=True, density=0.22, spacing=0.75, size_bias=3.0,
        clustering=0.9, cluster_scale=6.0, cluster_streak=0.8,
        cluster_contrast=0.6, height=0.9, embed=0.45,
        micro_enable=True, micro_density=0.85, micro_size=0.7,
        micro_size_variation=0.7, micro_max_count=12000,
        behaviour_mode="FLOWING", flow_count=14, flow_length=0.45,
        flow_speed=1.0, flow_width=1.3, flow_thin_ratio=0.3,
        flow_beads=True, flow_bead_density=0.6, film_enable=True,
        haze_enable=True, haze_mode="STATIC", haze_intensity=0.55,
        haze_coverage=0.6, haze_patch_scale=0.35, haze_softness=0.7,
        haze_micro=0.8, haze_streak=0.5, haze_gradient=0.7,
        haze_clear_strength=0.95, haze_clear_width=0.004,
        haze_clear_soft=0.003, haze_rim=0.6, haze_detail=3,
    ),
    # Reference: sparse rain on clear glass with a few long wobbly runs.
    "RAIN_GLASS": dict(
        main_enable=True, density=0.12, spacing=0.9, size_bias=2.5,
        clustering=0.3, cluster_scale=8.0, cluster_streak=0.5,
        cluster_contrast=0.0, height=0.9, embed=0.4,
        micro_enable=True, micro_density=0.35, micro_size=0.5,
        micro_size_variation=0.8, micro_max_count=6000,
        behaviour_mode="FLOWING", flow_count=3, flow_length=0.7,
        flow_speed=0.8, flow_width=1.6, flow_thin_ratio=0.0,
        flow_beads=True, flow_bead_density=0.4, film_enable=True,
        haze_enable=False,
    ),
}


class DROPLETS_OT_apply_look(bpy.types.Operator):
    bl_idname = "droplets.apply_look"
    bl_label = "Apply Look"
    bl_description = ("Set droplet, microdroplet, flow and cold haze controls "
                      "for a reference look (radii are left as they are). "
                      "Then Generate Droplets and Generate Cold Haze")
    bl_options = {'REGISTER', 'UNDO'}

    look: bpy.props.StringProperty()

    def execute(self, context):
        vals = LOOKS.get(self.look)
        if vals is None:
            self.report({'ERROR'}, f"Unknown look {self.look!r}")
            return {'CANCELLED'}
        p = context.scene.droplet_props
        for key, v in vals.items():
            setattr(p, key, v)
        self.report({'INFO'}, "Look applied: now Generate Droplets, then "
                              "Generate Cold Haze")
        return {'FINISHED'}


def _build_animated_droplets_objects(context, op, p, bm, records, settings,
                                     src_obj, flow=None, prebuilt=None):
    """Build animated Droplets (formation) and optional Droplets_Flow objects."""
    split = flow is not None and flow.plan is not None and bool(flow.plan.movers)
    static = fbuf = None
    me = obj = ng = mat = fme = fobj = fng = None
    try:
        source = bm
        active_records = records
        if split:
            static, fbuf, fattrs, _ribbons = prebuilt or build_flow_buffers(
                bm, flow, random.Random(int(p.seed) * 104729 + 13))
            source = static
            if flow.static_records is not None:
                active_records = flow.static_records

        plan = plan_animation([r.center for r in active_records], settings)
        attrs = droplet_vertex_attributes(
            active_records, plan, source.vert_count
        )
        me = bpy.data.meshes.new("Droplets")
        source.to_mesh(me)
        write_animation_attributes(me, attrs)
        ng = build_formation_node_group(settings.style)
        obj = bpy.data.objects.new("Droplets", me)
        _tag_droplets_object(obj, src_obj)
        add_formation_modifier(obj, ng)
        context.collection.objects.link(obj)
        if p.add_material:
            mat = build_material(p)
            me.materials.append(mat)

        if split:
            fng = ensure_flow_group()
            fme = bpy.data.meshes.new("Droplets_Flow")
            fbuf.to_mesh(fme)
            write_flow_attributes(fme, fattrs)
            fobj = bpy.data.objects.new("Droplets_Flow", fme)
            _tag_droplets_object(fobj, src_obj)
            mod = fobj.modifiers.new(FLOW_MODIFIER_NAME, 'NODES')
            mod.node_group = fng
            context.collection.objects.link(fobj)
            if mat is not None:
                fme.materials.append(mat)
                fme.materials.append(build_trail_material(p))
                if p.film_enable:
                    fme.materials.append(ensure_film_material(p))
    except BaseException:
        _discard(fobj, fme, None, op=op)
        _discard(obj, me, ng, op=op)
        raise
    finally:
        for buf in (static, fbuf):
            if buf is not None:
                buf.free()
    keep = tuple(o for o in (obj, fobj) if o is not None)
    remove_droplets(src_obj, keep=keep)
    _tidy_name(obj, "Droplets")
    if fobj is not None:
        _tidy_name(fobj, "Droplets_Flow")
    return obj, fobj, mat, plan


class DROPLETS_OT_generate_animation(bpy.types.Operator):
    bl_idname = "droplets.generate_animation"
    bl_label = "Generate Animation"
    bl_description = ("Droplets form over time (and flow downhill when "
                      "Behaviour is set to Flowing)")
    bl_options = {'REGISTER', 'UNDO'}

    _timer = None
    _bm = None
    _gen = None
    _stats = None
    _records = None
    _flow = None
    _buf_gen = None
    _prebuilt = None
    _settings = None
    _warnings = None
    _src_obj = None
    _slots_before = None

    def _cleanup_modal(self, context):
        wm = context.window_manager
        if self._timer is not None:
            wm.event_timer_remove(self._timer)
            self._timer = None
        wm.progress_end()
        if self._bm is not None:
            self._bm.free()
            self._bm = None
        self._gen = None
        self._flow = None
        self._buf_gen = None
        self._prebuilt = None

    def _finalize(self, context):
        p = context.scene.droplet_props
        p.diag_placed_count = self._stats.placed
        if not self._records:
            self._cleanup_modal(context)
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        if (self._prebuilt is None and self._buf_gen is None
                and self._flow is not None and self._flow.plan is not None
                and self._flow.plan.movers):
            self._buf_gen = iter_build_flow_buffers(
                self._bm, self._flow,
                random.Random(int(p.seed) * 104729 + 13))
            return {'RUNNING_MODAL'}

        try:
            obj, fobj, mat, plan = _build_animated_droplets_objects(
                context, self, p, self._bm, self._records, self._settings,
                self._src_obj, flow=self._flow, prebuilt=self._prebuilt)
        except BaseException:
            self._cleanup_modal(context)
            raise

        flow = self._flow
        self._cleanup_modal(context)

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        _select_result_keep_source_active(context, obj, self._src_obj)
        _warn_if_target_changed(self, self._src_obj, self._slots_before)
        _flow_report(self, flow, context.scene)

        for w in self._warnings + frame_warnings(plan, context.scene):
            self.report({'WARNING'}, w)
        if not self._stats.reached:
            self.report({'WARNING'}, shortfall_message(self._stats))
        flow_msg = (f", {len(flow.plan.movers)} flowing"
                    if fobj is not None else "")
        self.report({'INFO'}, f"Created {self._stats.placed} droplets{flow_msg}, "
                              f"formed by frame {plan.end_frame:g}")
        return {'FINISHED'}

    def invoke(self, context, event):
        if context.window is None:
            return self.execute(context)

        p = context.scene.droplet_props
        if not p.enable_animation:
            self.report({'ERROR'}, "Tick Enable Animation first")
            return {'CANCELLED'}
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}
        _sync_spacing(self, p)

        src_obj, err = resolve_source_object(context)
        if err:
            self.report({'ERROR'}, err)
            return {'CANCELLED'}

        self._settings, self._warnings = resolve_animation_settings(p)
        rng = random.Random(p.seed)
        sample, sampler = surface_sampler_pair(context, p, rng, target_obj=src_obj)
        target_count, _area = resolve_target_count(sampler, p)
        if target_count <= 0:
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        self._src_obj = src_obj
        self._slots_before = _material_slots_of(src_obj)
        self._stats = PlacementStats(target_count)
        self._flow = _flow_job_for(context, p, sampler, src_obj, target_count)
        self._records = self._flow.records if self._flow is not None else []
        self._bm = MeshBuffer()
        conform = (
            sampler.conform_coords
            if (sampler is not None and p.conform_surface)
            else None
        )

        def _iter_anim_build():
            for _ in iter_build_droplets(
                self._bm, sample, rng, p, self._stats, self._records,
                conform=conform
            ):
                yield self._stats.placed
            if self._flow is not None:
                self._flow.plan = yield from iter_plan_flow(
                    self._flow, self._records, p, None)

        self._gen = _iter_anim_build()

        wm = context.window_manager
        wm.progress_begin(0, target_count)
        self._timer = wm.event_timer_add(0.005, window=context.window)
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'}:
            self._cleanup_modal(context)
            self.report({'WARNING'}, "Droplet animation generation cancelled")
            return {'CANCELLED'}

        if event.type == 'TIMER' and self._buf_gen is not None:
            t0 = time.monotonic()
            try:
                while time.monotonic() - t0 < MODAL_TIME_BUDGET_SEC:
                    next(self._buf_gen)
            except StopIteration as stop:
                self._prebuilt, self._buf_gen = stop.value, None
                return self._finalize(context)
            except BaseException:
                self._cleanup_modal(context)
                raise
            return {'RUNNING_MODAL'}

        if event.type == 'TIMER':
            t0 = time.monotonic()
            done = False
            try:
                while time.monotonic() - t0 < MODAL_TIME_BUDGET_SEC:
                    next(self._gen)
            except StopIteration:
                done = True
            except BaseException:
                self._cleanup_modal(context)
                raise

            context.window_manager.progress_update(self._stats.placed)
            if done:
                return self._finalize(context)
        if event.type in _NAV_EVENTS:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}

    def execute(self, context):
        p = context.scene.droplet_props
        if not p.enable_animation:
            self.report({'ERROR'}, "Tick Enable Animation first")
            return {'CANCELLED'}
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}
        _sync_spacing(self, p)

        src_obj, err = resolve_source_object(context)
        if err:
            self.report({'ERROR'}, err)
            return {'CANCELLED'}

        settings, warnings = resolve_animation_settings(p)
        slots_before = _material_slots_of(src_obj)
        rng = random.Random(p.seed)
        bm = MeshBuffer()
        try:
            sample, sampler = surface_sampler_pair(context, p, rng, target_obj=src_obj)
            target_count, _area = resolve_target_count(sampler, p)
            if target_count <= 0:
                self.report({'ERROR'}, "Could not sample the surface")
                return {'CANCELLED'}
            stats = PlacementStats(target_count)
            flow = _flow_job_for(context, p, sampler, src_obj, target_count)
            records = flow.records if flow is not None else []
            conform = (
                sampler.conform_coords
                if (sampler is not None and p.conform_surface)
                else None
            )
            generate_droplets(bm, sample, rng, p, stats, records, conform=conform)
            p.diag_placed_count = stats.placed
            if not records:
                self.report({'ERROR'}, "Could not sample the surface")
                return {'CANCELLED'}
            if flow is not None:
                flow.plan = plan_flow(flow, records, p, None)
            obj, fobj, mat, plan = _build_animated_droplets_objects(
                context, self, p, bm, records, settings, src_obj, flow=flow)
        finally:
            bm.free()

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        _select_result_keep_source_active(context, obj, src_obj)
        _warn_if_target_changed(self, src_obj, slots_before)
        _flow_report(self, flow, context.scene)

        for w in warnings + frame_warnings(plan, context.scene):
            self.report({'WARNING'}, w)
        if not stats.reached:
            self.report({'WARNING'}, shortfall_message(stats))
        flow_msg = (f", {len(flow.plan.movers)} flowing"
                    if fobj is not None else "")
        self.report({'INFO'}, f"Created {stats.placed} droplets{flow_msg}, "
                              f"formed by frame {plan.end_frame:g}")
        return {'FINISHED'}


class DROPLETS_OT_apply_material(bpy.types.Operator):
    bl_idname = "droplets.apply_material"
    bl_label = "Apply to Selected"
    bl_description = ("Build the droplet material and assign it to selected "
                      "meshes. Meshes that already carry your own materials "
                      "are skipped unless Replace Existing is ticked")
    bl_options = {'REGISTER', 'UNDO'}

    replace: bpy.props.BoolProperty(
        name="Replace Existing", default=False,
        description="Also apply to objects the default skips (their own "
                    "materials, a shared mesh, or a generation target); this "
                    "clears the mesh's material slots")

    def execute(self, context):
        p = context.scene.droplet_props
        mat = build_material(p)
        n = skipped = 0
        # Objects droplets were generated on belong to the user: never a
        # default target of this button, even when they have no material yet.
        targets = {o.get("droplet_source") for o in bpy.data.objects
                   if o.get("droplet_source")}
        for o in context.selected_objects:
            if o.type != 'MESH':
                continue
            slots = o.data.materials
            foreign = [m for m in slots
                       if m is not None and not m.get(OWNER_KEY)]
            # A mesh shared with an unselected object would change that
            # object's materials too.
            n_sel = sum(1 for x in context.selected_objects if x.data is o.data)
            shared = o.data.users > n_sel
            if (foreign or shared or o.name in targets) and not self.replace:
                skipped += 1                    # leave the user's objects alone
                continue
            if foreign:
                slots.clear()
                slots.append(mat)
            elif len(slots):
                slots[0] = mat                  # ours only: keep micro/trail slots
            else:
                slots.append(mat)
            n += 1
        if n == 0 and skipped == 0:
            self.report({'WARNING'}, "Select a mesh object first")
            return {'CANCELLED'}
        if skipped:
            self.report({'WARNING'},
                        f"Skipped {skipped} object(s): they carry your own "
                        f"materials, share their mesh with another object, or "
                        f"are a target droplets were generated on. Tick "
                        f"Replace Existing in the operator panel to apply "
                        f"anyway")
        if n:
            _apply_eevee_if_requested(self, context.scene, mat, p)
            self.report({'INFO'}, f"Material applied to {n} object(s)")
        return {'FINISHED'}


class DROPLETS_OT_cleanup_unused(bpy.types.Operator):
    bl_idname = "droplets.cleanup_unused"
    bl_label = "Clean Up Unused Data"
    bl_description = ("Remove the add-on's own materials and node groups that "
                      "nothing uses any more. Your materials and node groups "
                      "are never touched")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        n = cleanup_unused_addon_data()
        self.report({'INFO'}, f"Removed {n} unused datablock(s)" if n
                    else "Nothing unused to remove")
        return {'FINISHED'}


# ----------------------------------------------------------------------------
# UI (Density-First N-Panel)
# ----------------------------------------------------------------------------
class DROPLETS_PT_panel(bpy.types.Panel):
    bl_label = "Droplet Generator v1.4"
    bl_idname = "DROPLETS_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        p = context.scene.droplet_props
        obj = context.active_object
        src_obj, src_err = resolve_source_object(context)
        on_mesh = src_obj is not None

        # A. Header and Target
        target_box = layout.box()
        if src_err:
            target_box.label(text="Select Target Mesh (Not Droplets)", icon='ERROR')
        elif on_mesh:
            target_box.label(text=f"Target: {src_obj.name}", icon='MESH_DATA')
        elif obj is not None:
            target_box.label(
                text=f"Invalid ({obj.type}) — Using Plane", icon='ERROR'
            )
        else:
            target_box.label(
                text="No Mesh Selected — Fallback Plane", icon='MESH_PLANE'
            )

        min_r = getattr(p, "min_radius", 0.01)
        max_r = getattr(p, "max_radius", 0.05)
        valid_radii = min_r <= max_r
        if not valid_radii:
            warn_box = layout.box()
            warn_box.label(text="Min Radius must be <= Max Radius", icon='ERROR')

        looks_box = layout.box()
        looks_box.label(text="Looks", icon='PRESET')
        looks_row = looks_box.row(align=True)
        op = looks_row.operator("droplets.apply_look", text="Cold Glass")
        op.look = "COLD_GLASS"
        op = looks_row.operator("droplets.apply_look", text="Rain Glass")
        op.look = "RAIN_GLASS"

        # B. Generation (Density-first)
        gen_box = layout.box()
        gen_box.label(text="Generation", icon='MOD_PARTICLES')
        col = gen_box.column(align=True)
        col.prop(p, "main_enable")
        col.prop(p, "density", slider=True)
        col.prop(p, "spacing")
        col.prop(p, "clustering", slider=True)
        if p.clustering > 0.0:
            col.prop(p, "cluster_scale")
            col.prop(p, "cluster_streak", slider=True)
            col.prop(p, "cluster_contrast", slider=True)
        col.prop(p, "seed")
        if not on_mesh and not src_err:
            col.prop(p, "plane_size")

        # I. Main Action
        row = layout.row()
        row.scale_y = 1.4
        row.enabled = valid_radii and not bool(src_err)
        row.operator(
            "droplets.generate", text="Generate Droplets", icon='MATFLUID'
        )


class DROPLETS_PT_size(bpy.types.Panel):
    bl_label = "Size"
    bl_idname = "DROPLETS_PT_size"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props

        col = layout.column(align=True)
        col.prop(p, "min_radius")
        col.prop(p, "max_radius")
        col.prop(p, "size_bias")


class DROPLETS_PT_condensation(bpy.types.Panel):
    bl_label = "Condensation"
    bl_idname = "DROPLETS_PT_condensation"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw_header(self, context):
        self.layout.prop(context.scene.droplet_props, "moisture_enable", text="")

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props
        col = layout.column(align=True)
        col.active = p.moisture_enable
        col.prop(p, "moisture_intensity", slider=True)
        col.prop(p, "moisture_coverage", slider=True)
        col.prop(p, "moisture_noise_scale")
        layout.operator("droplets.remove_moisture", icon='TRASH')


class DROPLETS_PT_cold_haze(bpy.types.Panel):
    bl_label = "Cold Haze"
    bl_idname = "DROPLETS_PT_cold_haze"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw_header(self, context):
        self.layout.prop(context.scene.droplet_props, "haze_enable", text="")

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props
        src_obj, src_err = resolve_source_object(context)

        col = layout.column(align=True)
        col.active = p.haze_enable
        col.prop(p, "haze_intensity", slider=True)
        col.prop(p, "haze_coverage", slider=True)
        col.prop(p, "haze_patch_scale")
        col.prop(p, "haze_softness", slider=True)
        col.prop(p, "haze_micro", slider=True)
        col.prop(p, "haze_streak", slider=True)
        col.prop(p, "haze_gradient", slider=True)
        col.separator()
        col.label(text="Wiped by flowing droplets")
        col.prop(p, "haze_clear_strength", slider=True)
        col.prop(p, "haze_clear_width")
        col.prop(p, "haze_clear_soft")
        col.prop(p, "haze_rim", slider=True)
        col.prop(p, "haze_detail")

        form = layout.column(align=True)
        form.active = p.haze_enable
        form.prop(p, "haze_mode", expand=True)
        if p.haze_mode == 'ANIMATED':
            form.prop(p, "haze_form_time")
            form.prop(p, "haze_form_start")
            form.prop(p, "haze_form_variation", slider=True)

        row = layout.row()
        row.enabled = p.haze_enable and src_obj is not None and not src_err
        row.operator("droplets.generate_haze", icon='MOD_FLUIDSIM')
        layout.operator("droplets.remove_haze", icon='TRASH')


class DROPLETS_PT_microdroplets(bpy.types.Panel):
    bl_label = "Microdroplets"
    bl_idname = "DROPLETS_PT_microdroplets"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw_header(self, context):
        self.layout.prop(context.scene.droplet_props, "micro_enable", text="")

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props
        col = layout.column(align=True)
        col.active = p.micro_enable
        col.prop(p, "micro_density", slider=True)
        col.prop(p, "micro_size")
        col.prop(p, "micro_size_variation", slider=True)


class DROPLETS_PT_behaviour_shape(bpy.types.Panel):
    bl_label = "Behaviour & Shape"
    bl_idname = "DROPLETS_PT_behaviour_shape"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props

        beh_box = layout.box()
        beh_box.label(text="Behaviour", icon='FORCE_WIND')
        beh_box.prop(p, "behaviour_mode")
        if p.behaviour_mode == 'FLOWING':
            beh_box.prop(p, "flow_count")
            beh_box.prop(p, "flow_length", slider=True)
            beh_box.prop(p, "flow_speed")
            beh_box.prop(p, "flow_gravity")
            beh_box.prop(p, "flow_gravity_local")
            beh_box.prop(p, "flow_meander")
            beh_box.prop(p, "flow_stick", slider=True)
            beh_box.prop(p, "flow_width")
            beh_box.prop(p, "flow_thin_ratio", slider=True)
            beh_box.prop(p, "flow_beads")
            if p.flow_beads:
                beh_box.prop(p, "flow_bead_density")
            beh_box.prop(p, "film_enable")
            if p.film_enable:
                film_col = beh_box.column(align=True)
                film_col.prop(p, "film_width")
                film_col.prop(p, "film_strength", slider=True)
                film_col.prop(p, "film_relief", slider=True)

        shape_box = layout.box()
        shape_box.label(text="Shape", icon='SPHERE')
        col = shape_box.column(align=True)
        col.prop(p, "height")
        col.prop(p, "embed")
        col.prop(p, "streak")


class DROPLETS_PT_materials(bpy.types.Panel):
    bl_label = "Materials"
    bl_idname = "DROPLETS_PT_materials"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props

        layout.prop(p, "add_material")
        layout.prop(p, "preset")

        col = layout.column(align=True)
        col.prop(p, "surface_color")
        col.prop(p, "absorption_color")
        col.prop(p, "absorption")
        col.prop(p, "ior")
        col.prop(p, "roughness")
        col.prop(p, "transmission")
        col.prop(p, "max_ray_bounces")
        col.prop(p, "limit_shadows")

        has_selected_mesh = any(
            o.type == 'MESH' for o in context.selected_objects
        )
        row = layout.row()
        row.enabled = has_selected_mesh
        row.operator("droplets.apply_material", icon='MATERIAL')


class DROPLETS_PT_animation(bpy.types.Panel):
    bl_label = "Animation"
    bl_idname = "DROPLETS_PT_animation"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props
        _src_obj, src_err = resolve_source_object(context)

        layout.prop(p, "enable_animation")
        if not p.enable_animation:
            return

        valid_radii = p.min_radius <= p.max_radius

        flow_box = layout.box()
        flow_box.label(text="Flow & Formation", icon='ANIM')
        flow_box.prop(p, "anim_mode")
        flow_box.prop(p, "anim_style")

        time_box = layout.box()
        time_box.label(text="Timing", icon='TIME')
        time_col = time_box.column(align=True)
        time_col.prop(p, "anim_start_frame")
        time_col.prop(p, "anim_frames_per_droplet")
        if p.anim_mode in ('SEQUENTIAL', 'BATCH'):
            time_col.prop(p, "anim_interval")
        if p.anim_mode == 'BATCH':
            time_col.prop(p, "anim_batch_size")
        if p.anim_mode == 'PROGRESSIVE':
            time_col.prop(p, "anim_duration")

        rand_box = layout.box()
        rand_box.label(text="Timing Randomness", icon='RNDCURVE')
        rand_box.prop(p, "anim_random_timing")
        rand_col = rand_box.column(align=True)
        rand_col.enabled = p.anim_random_timing
        rand_col.prop(p, "anim_randomness")
        rand_col.prop(p, "anim_seed")

        row = layout.row()
        row.scale_y = 1.3
        row.enabled = valid_radii and not bool(src_err)
        row.operator("droplets.generate_animation",
                     text="Generate Animation", icon='PLAY')


class DROPLETS_PT_advanced(bpy.types.Panel):
    bl_label = "Advanced Settings"
    bl_idname = "DROPLETS_PT_advanced"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.droplet_props
        src_obj, _src_err = resolve_source_object(context)
        on_mesh = src_obj is not None

        diag_box = layout.box()
        diag_box.label(text="Placement Diagnostics", icon='INFO')
        diag_box.label(
            text="Surface Conformity: BVH Active"
            if (on_mesh and p.conform_surface)
            else ("Surface Conformity: Disabled" if on_mesh else "Surface Conformity: Plane Mode")
        )
        diag_col = diag_box.column(align=True)
        diag_col.enabled = False
        diag_col.prop(p, "diag_surface_area")
        diag_col.prop(p, "diag_target_count")
        diag_col.prop(p, "diag_placed_count")
        diag_col.prop(p, "diag_micro_target_count")
        diag_col.prop(p, "diag_micro_placed_count")

        geom_box = layout.box()
        geom_box.label(text="Geometry & Limits", icon='PREFERENCES')
        geom_box.prop(p, "max_droplet_count")
        geom_box.prop(p, "micro_max_count")
        geom_box.prop(p, "conform_surface")
        geom_box.prop(p, "segments")
        jitter_row = geom_box.row()
        jitter_row.enabled = p.behaviour_mode != 'STAGNANT' or p.streak > 1.001
        jitter_row.prop(p, "streak_jitter")

        render_box = layout.box()
        render_box.label(text="Render", icon='SHADING_RENDERED')
        render_box.prop(p, "eevee_setup")

        layout.operator("droplets.cleanup_unused", icon='BRUSH_DATA')


# ----------------------------------------------------------------------------
classes = (
    DropletProps,
    DROPLETS_OT_generate,
    DROPLETS_OT_generate_animation,
    DROPLETS_OT_apply_material,
    DROPLETS_OT_cleanup_unused,
    DROPLETS_OT_remove_moisture,
    DROPLETS_OT_generate_haze,
    DROPLETS_OT_remove_haze,
    DROPLETS_OT_apply_look,
    DROPLETS_PT_panel,
    DROPLETS_PT_size,
    DROPLETS_PT_condensation,
    DROPLETS_PT_cold_haze,
    DROPLETS_PT_microdroplets,
    DROPLETS_PT_behaviour_shape,
    DROPLETS_PT_materials,
    DROPLETS_PT_animation,
    DROPLETS_PT_advanced,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.droplet_props = PointerProperty(type=DropletProps)


def unregister():
    del bpy.types.Scene.droplet_props
    for c in reversed(classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
