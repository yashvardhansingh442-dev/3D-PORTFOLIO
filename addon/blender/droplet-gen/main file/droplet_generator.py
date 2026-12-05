bl_info = {
    "name": "Droplet Generator",
    "author": "AVU",
    "version": (1, 2, 1),
    "blender": (3, 0, 0),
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

# Shape limits.  A droplet is a unit sphere scaled to the semi-axes
# (r * stretch, r, r * height); these keep every axis within reach of a sphere.
HEIGHT_MIN, HEIGHT_MAX = 0.5, 1.25   # flatten / elongate along the normal
MAX_ASPECT = 3.0                     # longest axis / shortest axis, any droplet

# Behaviour modes (Chunk 1).
BEHAVIOUR_STAGNANT = "STAGNANT"
BEHAVIOUR_FLOWING = "FLOWING"
BEHAVIOUR_AUTO = "AUTO"
GRAVITY = (0.0, 0.0, -1.0)
AUTO_SLOPE_DEFAULT = 35.0   # degrees; slope >= threshold -> FLOWING
SLOPE_EPS = 1e-4            # degrees; > float32 error of a Vector normal (~1e-5)

# Density model constants
MAX_COVERAGE_FRACTION = 0.65
DENSITY_EXPONENT = 1.35
MIN_SPACING_EFFECTIVE = 0.35

# Modal batching
MODAL_TIME_BUDGET_SEC = 0.035

# Condensation layers (Stage 1)
LAYER_MAIN, LAYER_MICRO = 0, 1       # per-face material slot of each layer
MICRO_SEGMENTS = 10                  # low-poly: microdroplets are tiny
MICRO_SPACING = 0.6                  # tighter packing than main droplets
MICRO_EMBED = 0.75                   # sunk in: low profile, no floating
MICRO_SIZE_BIAS = 2.5                # many more small than large
MICRO_HEIGHT = (0.35, 0.65)          # flat caps, not scaled-down spheres
MICRO_STREAK_MAX = 1.25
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
DROPLET_MAT_GROUP_VERSION = 2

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
    ng = bpy.data.node_groups.get(name)
    if _group_is_current(ng):
        return ng

    if ng is None or ng.type != 'SHADER':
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
    _group_socket(ng, "Shader", 'OUTPUT', 'NodeSocketShader')

    for sock, default, lo, hi in (
        (s_col, (1.0, 1.0, 1.0, 1.0), None, None),
        (s_rough, 0.0, 0.0, 1.0),
        (s_ior, 1.333, 1.0, 3.0),
        (s_trans, 1.0, 0.0, 1.0),
        (s_bounces, 5, 0, 32),
        (s_shad, 0.102, 0.0, 1.0),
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

    # Limit Shadows: 0 = 100% transparent shadow, 1 = 100% refractive shadow.
    inv_shad = nodes.new("ShaderNodeMath")
    inv_shad.operation = 'SUBTRACT'
    inv_shad.use_clamp = True
    inv_shad.location = (-160, -400)
    inv_shad.inputs[0].default_value = 1.0
    links.new(gin.outputs["Limit Shadows"], inv_shad.inputs[1])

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

    links.new(mix_shad.outputs["Shader"], gout.inputs["Shader"])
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
                     getattr(p, "max_ray_bounces", 5))
    _set_group_input(grp, "Limit Shadows", getattr(p, "limit_shadows", 0.102))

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
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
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


def _refresh_material(p):
    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat is not None:
        build_material(p)
    micro = bpy.data.materials.get(_addon_material_name(MICRO_MATERIAL_NAME))
    if micro is not None:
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


def _addon_material_name(base):
    """`base` if free or ours; a suffixed name if a foreign material owns it."""
    m = bpy.data.materials.get(base)
    if m is None:
        return base
    nt = m.node_tree if m.use_nodes else None
    if nt is not None and nt.nodes.get("DropletOutput") is not None:
        return base
    return base + "_Generated"


def build_micro_material(p):
    """Microdroplet liquid: same DropletMat group, slightly rougher."""
    base_rough = min(1.0, max(p.roughness, 0.0) + MICRO_ROUGHNESS_ADD)
    view = _PropsView(p, roughness=base_rough)
    mat = build_material(view, name=_addon_material_name(MICRO_MATERIAL_NAME))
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


def remove_moisture(host=None):
    """Remove Moisture shells for `host` (all of them if None). Returns count."""
    n = 0
    for o in list(bpy.data.objects):
        if not o.get("is_droplets_moisture"):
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


def create_moisture_shell(context, p, host):
    """Create the Moisture object for `host` (replacing any previous one)."""
    if "interface" not in bpy.types.NodeTree.bl_rna.properties:
        raise RuntimeError("the moisture shell needs Blender 4.0 or newer")
    remove_moisture(host)
    mat = ensure_moisture_material(p)
    ng = ensure_moisture_group(mat)
    dims = host.dimensions
    size = max(dims.x, dims.y, dims.z)
    dist = max(MOISTURE_OFFSET_FRACTION * (size if size > 0 else 1.0),
               MOISTURE_OFFSET_MIN)

    me = bpy.data.meshes.new("Moisture")        # empty: geometry comes from GN
    obj = bpy.data.objects.new("Moisture", me)
    try:
        obj["is_droplets_moisture"] = True
        obj["droplet_source"] = host.name
        obj.visible_shadow = False              # haze must not shade the scene
        context.collection.objects.link(obj)
        mod = obj.modifiers.new("Moisture Shell", 'NODES')
        mod.node_group = ng
        ids = {i.name: i.identifier for i in ng.interface.items_tree
               if i.item_type == 'SOCKET' and i.in_out == 'INPUT'}
        mod[ids["Host"]] = host
        mod[ids["Distance"]] = dist
        obj.update_tag()
    except BaseException:
        _discard(obj, me, None)
        raise
    return obj


def update_moisture(self, context):
    mat = _find_flagged(bpy.data.materials, "_droplet_moisture")
    if mat is not None and mat.node_tree is not None:
        _update_moisture_inputs(mat, self)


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
    micro_enable: BoolProperty(
        name="Microdroplets", default=False,
        description="Add fine condensation: many tiny, flat-capped droplets "
                    "with their own size range",
    )
    micro_density: FloatProperty(
        name="Density", default=0.5, min=0.01, max=1.0,
        description="Coverage of the surface by microdroplets",
    )
    micro_size: FloatProperty(
        name="Size", default=0.35, min=0.05, max=1.0,
        description="Largest microdroplet radius as a fraction of the main "
                    "Min Radius",
    )
    micro_size_variation: FloatProperty(
        name="Size Variation", default=0.6, min=0.0, max=0.95,
        description="Spread between the smallest and largest microdroplets",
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
                "Droplets elongated along the downhill direction"),
               ("AUTO", "Auto",
                "Choose per droplet from the local surface slope: gentle "
                "slopes stay stagnant, steep ones flow")])
    auto_slope_threshold: FloatProperty(
        name="Slope Threshold", default=AUTO_SLOPE_DEFAULT, min=0.0, max=90.0,
        precision=1,
        description="Auto mode: angle (degrees) between the surface and the "
                    "horizontal. Droplets on a surface at or above this "
                    "slope flow; below it they stay stagnant. 0 = flat "
                    "ground, 90 = vertical wall")
    height: FloatProperty(
        name="Height", default=1.0, min=HEIGHT_MIN, max=HEIGHT_MAX,
        description="Droplet height relative to its radius "
                    "(1 = round sphere, lower = flatter)")
    embed: FloatProperty(
        name="Embed", default=0.5, min=0.0, max=1.0,
        description="How deep the droplet sinks into the surface")
    spacing: FloatProperty(
        name="Spacing", default=0.9, min=0.0, max=1.5,
        description="Overlap control. 1 = touching, below 1 = overlap allowed")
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
        name="Max Transmission Bounces", default=5, min=0, max=32,
        description="Artistic workaround: blend transmission rays past this "
                    "bounce count to neutral transparent (0 = unlimited; does "
                    "not alter Blender's render bounce settings)",
        update=update_values)
    limit_shadows: FloatProperty(
        name="Limit Shadows", default=0.102, min=0.0, max=1.0,
        description="How much refractive shadow is kept (0 = clear/caustic "
                    "pass-through, 1 = full refractive shadow)",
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


def resolve_source_object(context):
    """Return the target mesh object, refusing to scatter on a Droplets result.

    Returns (source_obj_or_None, error_message_or_None).
    """
    obj = context.active_object
    if obj is None:
        return None, None
    if obj.get("is_droplets_object") or obj.get("is_droplets_moisture"):
        src_name = obj.get("droplet_source", "")
        src_obj = bpy.data.objects.get(src_name) if src_name else None
        if src_obj is not None and src_obj.type == 'MESH' and not src_obj.get("is_droplets_object") \
                and not src_obj.get("is_droplets_moisture"):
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

        mw = self.mw
        verts_co = self.verts_co
        tri_idx = self.tri_idx
        out = []
        for idx in chosen.tolist():
            i0, i1, i2 = tri_idx[idx]
            a = mw @ Vector(verts_co[i0])
            b = mw @ Vector(verts_co[i1])
            c = mw @ Vector(verts_co[i2])
            nrm = (b - a).cross(c - a)
            nlen = nrm.length
            if not (nlen > 1e-12 and math.isfinite(nlen)):
                continue
            nrm /= nlen
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1.0:
                r1, r2 = 1.0 - r1, 1.0 - r2
            pos = a + r1 * (b - a) + r2 * (c - a)
            out.append((pos, nrm))
        return out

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
        helper = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        e1 = np.cross(n, helper)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        return e1, e2

    @staticmethod
    def _bilerp(ax_min, ax_max, grids, xy):
        """Bilinear lookup. grids: (k, k, c) array; xy: (m, 2) lateral coords."""
        k = grids.shape[0]
        f = (xy - ax_min) / (ax_max - ax_min) * (k - 1)
        f = np.clip(f, 0.0, (k - 1) - 1e-9)
        i = f[:, 0].astype(np.intp)
        j = f[:, 1].astype(np.intp)
        u = (f[:, 0] - i)[:, None]
        w = (f[:, 1] - j)[:, None]
        return ((grids[i, j] * (1 - u) + grids[i + 1, j] * u) * (1 - w)
                + (grids[i, j + 1] * (1 - u) + grids[i + 1, j + 1] * u) * w)

    def _query(self, point):
        hit = self.nearest(Vector((float(point[0]), float(point[1]), float(point[2]))))
        if hit is None:
            return None
        loc, nrm, dist = hit
        return (np.array(loc, dtype=np.float64),
                np.array(nrm, dtype=np.float64), float(dist))

    def _fit_grid(self, pos, n, e1, e2, L, k, max_lat, reach, hit0):
        """Return interpolated (Q, NQ, D) callable fields, or None if the
        local surface is too irregular for the k x k fit."""
        ax = np.linspace(-L, L, k)
        G = np.empty((k, k, 7))          # [q(3), nq(3), dist]
        mid = k // 2
        for i in range(k):
            for j in range(k):
                if i == mid and j == mid:
                    res = hit0
                else:
                    res = self._query(pos + e1 * ax[i] + e2 * ax[j])
                if res is None:
                    return None
                G[i, j, 0:3], G[i, j, 3:6], G[i, j, 6] = res
        nq = G[:, :, 3:6]
        if (G[:, :, 6] > reach).any() or (nq @ n <= 0.0).any():
            return None
        # Neighbouring grid nodes must have similar normals (no crease).
        if ((nq[:-1] * nq[1:]).sum(axis=2) < CONFORM_NODE_DOT_MIN).any():
            return None
        if ((nq[:, :-1] * nq[:, 1:]).sum(axis=2) < CONFORM_NODE_DOT_MIN).any():
            return None
        # Probe at two off-grid points; the interpolant must reproduce them.
        probes = np.array([[0.37 * L, -0.61 * L], [-0.73 * L, 0.29 * L]])
        pred = self._bilerp(-L, L, G, probes)
        for (px, py), p in zip(probes, pred):
            res = self._query(pos + e1 * px + e2 * py)
            if res is None:
                return None
            q, nrm, _d = res
            if np.linalg.norm(q - p[0:3]) > CONFORM_POS_TOL * max_lat:
                return None
            pn = p[3:6] / max(np.linalg.norm(p[3:6]), 1e-12)
            if float(pn @ nrm) < CONFORM_NRM_DOT_TOL:
                return None
        return ax, G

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
        d_lat = d - np.outer(h, n_a)
        lat_r = np.linalg.norm(d_lat, axis=1)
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
            for k in CONFORM_GRID_LEVELS:
                fit = self._fit_grid(pos_a, n_a, e1, e2, L, k, max_lat, reach, hit0)
                if fit is not None:
                    _ax, G = fit
                    F = self._bilerp(-L, L, G, xy)
                    Q, NQ, D = F[:, 0:3], F[:, 3:6], F[:, 6]
                    NQ = NQ / np.maximum(np.linalg.norm(NQ, axis=1), 1e-12)[:, None]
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
            context, obj, build_bvh=bool(getattr(props, "conform_surface", True))
        )
        return (lambda n: sampler.candidates(rng, n)), sampler
    return (lambda n: surface_candidates(context, props, rng, n, target_obj=None)), None


def surface_sampler_fn(context, props, rng):
    return surface_sampler_pair(context, props, rng)[0]


def droplet_axes(r, max_radius, height, streak, u):
    h = min(max(height, HEIGHT_MIN), HEIGHT_MAX)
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

    def to_mesh(self, me, smooth=True):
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


def build_stagnant_droplet(bm, pos, t, b, n, r, props, rng):
    """Return (coords (N, 3), Topology). `bm` is unused (API compatibility)."""
    sx, sy, sz = droplet_axes(
        r, props.max_radius, props.height, props.streak, rng.random()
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

    tpl = _uv_template(props.segments, max(4, props.segments // 2))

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


_FLOW_TOPOLOGIES = {}


def _flow_topology(s_rings, u_segs):
    key = (s_rings, u_segs)
    topo = _FLOW_TOPOLOGIES.get(key)
    if topo is not None:
        return topo
    ring = lambda i, j: 2 + i * u_segs + (j % u_segs)      # noqa: E731
    tris, quads = [], []
    for j in range(u_segs):
        tris.append((0, ring(0, j + 1), ring(0, j)))
    for i in range(s_rings - 1):
        for j in range(u_segs):
            quads.append((ring(i, j), ring(i, j + 1),
                          ring(i + 1, j + 1), ring(i + 1, j)))
    for j in range(u_segs):
        tris.append((1, ring(s_rings - 1, j), ring(s_rings - 1, j + 1)))
    topo = Topology(tris, quads, 2 + s_rings * u_segs)
    _FLOW_TOPOLOGIES[key] = topo
    return topo


def build_flowing_droplet(bm, pos, t, b, n, r, props, rng):
    """Return (coords (N, 3), Topology). `bm` is unused (API compatibility)."""
    h = min(max(props.height, HEIGHT_MIN), HEIGHT_MAX)
    slope = math.sqrt(max(0.0, 1.0 - n.z * n.z))
    size_factor = r / max(props.max_radius, 1e-6)
    elong_base = max(1.35, props.streak)
    elong = elong_base * (0.65 + 0.35 * size_factor) * (0.25 + 0.75 * slope)
    total_len = r * (2.0 + 1.4 * elong * rng.uniform(0.75, 1.25))

    width_scale = rng.uniform(0.88, 1.12)
    height_scale = h * rng.uniform(0.90, 1.10)
    meander_1 = rng.uniform(-0.18, 0.18) * r * (0.3 + 0.7 * slope)
    meander_2 = rng.uniform(-0.08, 0.08) * r * (0.3 + 0.7 * slope)
    ripple_amp = rng.uniform(-0.10, 0.10)
    ripple_phase = rng.uniform(0.0, 2.0 * math.pi)
    asym_amp = rng.uniform(0.02, 0.07)
    asym_phase = rng.uniform(0.0, 2.0 * math.pi)

    u_segs = max(8, props.segments)
    s_rings = max(8, props.segments)
    embed_factor = 0.65 * (1.0 - props.embed)

    tv = np.array((t[0], t[1], t[2]), dtype=np.float64)
    bv = np.array((b[0], b[1], b[2]), dtype=np.float64)
    nv = np.array((n[0], n[1], n[2]), dtype=np.float64)
    pv = np.array((pos[0], pos[1], pos[2]), dtype=np.float64)

    def centerline(s):
        cx = (-0.68 + s) * total_len
        cy = (meander_1 * np.sin(math.pi * s)
              + meander_2 * np.sin(2.0 * math.pi * s))
        return cx, cy

    cx0, cy0 = centerline(0.0)
    cx1, cy1 = centerline(1.0)
    tips = np.stack([pv + tv * cx0 + bv * cy0, pv + tv * cx1 + bv * cy1])

    s = np.arange(1, s_rings + 1) / (s_rings + 1)
    cx, cy = centerline(s)
    u_cap = np.sin(math.pi * s) ** 0.55
    st = s * s * (3.0 - 2.0 * s)
    ripple = 1.0 + ripple_amp * np.sin(3.0 * math.pi * s + ripple_phase)
    w = r * width_scale * u_cap * (0.28 + 0.78 * (st ** 1.15)) * ripple
    hh = r * height_scale * u_cap * (0.24 + 0.82 * (st ** 1.25))
    cz = hh * embed_factor

    ring_center = (pv + cx[:, None] * tv + cy[:, None] * bv + cz[:, None] * nv)
    theta = 2.0 * math.pi * np.arange(u_segs) / u_segs
    mod = 1.0 + asym_amp * np.cos(theta + asym_phase)
    wb = w[:, None] * (mod * np.cos(theta))[None, :]
    hn = hh[:, None] * (mod * np.sin(theta))[None, :]
    rings = (ring_center[:, None, :]
             + wb[:, :, None] * bv + hn[:, :, None] * nv)

    co = np.concatenate([tips, rings.reshape(-1, 3)], axis=0)
    return co, _flow_topology(s_rings, u_segs)


def slope_angle_degrees(normal, gravity=GRAVITY):
    try:
        nx, ny, nz = float(normal[0]), float(normal[1]), float(normal[2])
        gx, gy, gz = (float(c) for c in gravity)
    except (TypeError, ValueError, IndexError):
        return None
    nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
    glen = math.sqrt(gx * gx + gy * gy + gz * gz)
    if not (math.isfinite(nlen) and nlen > 1e-12 and glen > 1e-12):
        return None
    cos_theta = abs((nx * gx + ny * gy + nz * gz) / (nlen * glen))
    cos_theta = min(1.0, max(-1.0, cos_theta))
    return math.degrees(math.acos(cos_theta))


def classify_behaviour(normal, threshold=AUTO_SLOPE_DEFAULT):
    angle = slope_angle_degrees(normal)
    if angle is None:
        return BEHAVIOUR_STAGNANT
    if not math.isfinite(threshold):
        threshold = AUTO_SLOPE_DEFAULT
    if angle >= threshold - SLOPE_EPS:
        return BEHAVIOUR_FLOWING
    return BEHAVIOUR_STAGNANT


def resolve_behaviour(mode, normal, props=None):
    if mode == BEHAVIOUR_FLOWING:
        return BEHAVIOUR_FLOWING
    if mode == BEHAVIOUR_AUTO:
        return classify_behaviour(
            normal, getattr(props, "auto_slope_threshold", AUTO_SLOPE_DEFAULT))
    return BEHAVIOUR_STAGNANT


def build_droplet(bm, pos, t, b, n, r, props, rng, behaviour=None):
    mode = behaviour if behaviour is not None else getattr(
        props, "behaviour_mode", "STAGNANT"
    )
    mode = resolve_behaviour(mode, n, props)
    if mode == "FLOWING":
        return build_flowing_droplet(bm, pos, t, b, n, r, props, rng)
    return build_stagnant_droplet(bm, pos, t, b, n, r, props, rng)


# ----------------------------------------------------------------------------
# Droplet footprints (collision shapes)
# ----------------------------------------------------------------------------
MAX_COLLISION_SAMPLES = 6
FLOW_ASYM_MAX = 1.07
FLOW_LENGTH_MIN = 0.75
FLOW_LENGTH_MAX = 1.25
FLOW_WIDTH_MAX = 1.12
FLOW_RIPPLE_MAX = 1.10
FLOW_PROFILE_STEPS = 48
STAG_AXIS_MAX = 1.12
STAG_RADIAL_MAX = 1.175
STAG_SAG_MAX = 0.031


def _flow_profile():
    out = []
    for j in range(FLOW_PROFILE_STEPS + 1):
        s = j / FLOW_PROFILE_STEPS
        u_cap = max(0.0, math.sin(math.pi * s)) ** 0.55
        st = s * s * (3.0 - 2.0 * s)
        out.append((-0.68 + s, u_cap * (0.28 + 0.78 * st ** 1.15)))
    return tuple(out)


FLOW_PROFILE = _flow_profile()
FLOW_PEAK_WIDTH = max(w for _, w in FLOW_PROFILE) * FLOW_ASYM_MAX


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


def flowing_chain(r, slope, max_radius, streak):
    size_factor = r / max(max_radius, 1e-6)
    elong = (max(1.35, streak) * (0.65 + 0.35 * size_factor)
             * (0.25 + 0.75 * slope))
    l_min = r * (2.0 + 1.4 * elong * FLOW_LENGTH_MIN)
    l_max = r * (2.0 + 1.4 * elong * FLOW_LENGTH_MAX)
    k = min(MAX_COLLISION_SAMPLES,
            max(2, math.ceil(l_max / (1.6 * r * FLOW_PEAK_WIDTH))))
    width_mult = r * FLOW_WIDTH_MAX * FLOW_RIPPLE_MAX * FLOW_ASYM_MAX * 1.005
    meander_scale = r * (0.3 + 0.7 * slope)

    slices = []
    for i in range(k):
        x_lo = (-0.68 + i / k) * l_max
        x_hi = (-0.68 + (i + 1) / k) * l_max
        slices.append([x_lo, x_hi, 0.5 * (x_lo + x_hi), 0.0])

    for j, (x_rel, w_prof) in enumerate(FLOW_PROFILE):
        s = j / FLOW_PROFILE_STEPS
        meander = (0.18 * math.sin(math.pi * s)
                   + 0.08 * abs(math.sin(2.0 * math.pi * s))) * meander_scale
        wy = meander + width_mult * w_prof
        u_a, u_b = x_rel * l_min, x_rel * l_max
        u_lo, u_hi = (u_a, u_b) if u_a <= u_b else (u_b, u_a)
        for sl in slices:
            x_lo, x_hi, xc, rad2 = sl
            if x_hi < u_lo - 1e-12 or x_lo > u_hi + 1e-12:
                continue
            dx = max(abs(max(u_lo, x_lo) - xc), abs(min(u_hi, x_hi) - xc))
            d2 = dx * dx + wy * wy
            if d2 > rad2:
                sl[3] = d2

    return tuple((xc, math.sqrt(rad2)) for _, _, xc, rad2 in slices)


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
    mode = resolve_behaviour(
        getattr(p, "behaviour_mode", BEHAVIOUR_STAGNANT), n, p)
    if mode == BEHAVIOUR_FLOWING:
        slope = math.sqrt(max(0.0, 1.0 - n[2] * n[2]))
        chain = flowing_chain(r, slope, p.max_radius, p.streak)
    else:
        chain = stagnant_chain(r, p.max_radius, p.height, p.streak)
    px, py, pz = pos[0], pos[1], pos[2]
    if len(chain) == 1:
        return Footprint(px, py, pz, ((px, py, pz, chain[0][1], 0.0),), mode)
    jitter = p.streak_jitter
    angle = rng.uniform(-jitter, jitter) if jitter > 0 else 0.0
    t, b = flow_basis(n, rng, jitter, angle)
    spheres = tuple((px + t[0] * off, py + t[1] * off, pz + t[2] * off,
                     rad, abs(off)) for off, rad in chain)
    return Footprint(px, py, pz, spheres, mode, (t, b))


def footprint_bound(p):
    mode = getattr(p, "behaviour_mode", BEHAVIOUR_STAGNANT)
    spacing = p.spacing
    chains = []
    if mode != BEHAVIOUR_FLOWING:
        chains.append(stagnant_chain(p.max_radius, p.max_radius, p.height,
                                     p.streak))
    if mode in (BEHAVIOUR_FLOWING, BEHAVIOUR_AUTO):
        chains.append(flowing_chain(p.max_radius, 1.0, p.max_radius, p.streak))
    best = p.max_radius * spacing
    for chain in chains:
        best = max(best, max(abs(o) + rad * spacing for o, rad in chain))
    return best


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
        spacing = self.spacing
        c = self.cell
        ext = fp.extent(spacing)
        reach = max(1, math.ceil(
            (ext + self._stored_extent) * (1.0 + CELL_MARGIN) / c - 1e-9))
        px, py, pz = fp.x, fp.y, fp.z
        kx, ky, kz = int(px // c), int(py // c), int(pz // c)
        spheres = fp.spheres
        cells = self.cells
        rng = range(-reach, reach + 1)
        for dx in rng:
            for dy in rng:
                for dz in rng:
                    for qx, qy, qz, qext, qs in cells.get(
                            (kx + dx, ky + dy, kz + dz), ()):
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

    @property
    def reached(self):
        return self.placed >= self.requested


def place_droplets(sample, rng, p, grid, stats, shape=None):
    stall = 0
    rate = 1.0
    clustering = min(max(float(getattr(p, "clustering", 0.0)), 0.0), 1.0)
    cluster_scale = max(0.1, float(getattr(p, "cluster_scale", 5.0)))
    seed_val = int(getattr(p, "seed", 1))
    noise_offset = Vector((
        seed_val * 0.137, seed_val * 0.293, seed_val * 0.419
    ))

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
                nval = 0.5 * (noise.noise(pos * cluster_scale + noise_offset) + 1.0)
                nval = min(max(nval, 0.0), 1.0)
                accept_prob = (1.0 - clustering) + clustering * (nval ** 1.5)
                if rng.random() > accept_prob:
                    continue

            r = p.min_radius + (p.max_radius - p.min_radius) * \
                rng.random() ** p.size_bias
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
        co, topo = build_droplet(bm, pos, t, b, n, r, p, rng,
                                 behaviour=fp.behaviour)
        if conform is not None:
            co = conform(co, pos, n)
        first = bm.append(co, topo)
        if records is not None:
            records.append(DropletRecord(tuple(pos), first, len(co)))
        yield stats.placed


def generate_droplets(bm, sample, rng, p, stats, records=None, conform=None):
    for _ in iter_build_droplets(bm, sample, rng, p, stats, records, conform):
        pass


# ----------------------------------------------------------------------------
# Microdroplet layer (Stage 1)
# ----------------------------------------------------------------------------
class MicroPlan:
    __slots__ = ("props", "rng", "sample", "stats")

    def __init__(self, props, rng, sample, stats):
        self.props, self.rng, self.sample, self.stats = props, rng, sample, stats


def make_micro_plan(context, p, sampler, area):
    """Microdroplet settings, own RNG stream and target count (None = off).

    The RNG is separate so enabling microdroplets never changes where the
    main droplets land for a given seed.
    """
    if not p.micro_enable:
        return None
    r_max = max(1e-5, p.min_radius * p.micro_size)
    var = min(max(p.micro_size_variation, 0.0), 0.95)
    mp = _PropsView(
        p, min_radius=max(1e-6, r_max * (1.0 - var)), max_radius=r_max,
        size_bias=MICRO_SIZE_BIAS, spacing=MICRO_SPACING,
        density=p.micro_density, max_droplet_count=p.micro_max_count,
        segments=MICRO_SEGMENTS, embed=MICRO_EMBED, height=1.0, streak=1.0,
    )
    count = calculate_target_count(area, mp)
    if count <= 0:
        return None
    rng = random.Random(int(p.seed) * 7919 + 17)
    if sampler is not None:
        def sample(n):
            return sampler.candidates(rng, n)
    else:
        def sample(n):
            return surface_candidates(context, p, rng, n)
    return MicroPlan(mp, rng, sample, PlacementStats(count))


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


def iter_build_micro(bm, micro, main_grid):
    mp, rng = micro.props, micro.rng
    grid = _MicroGrid(main_grid, mp)
    for pos, n, r in place_droplets(micro.sample, rng, mp, grid, micro.stats):
        mp.height = rng.uniform(*MICRO_HEIGHT)
        mp.streak = rng.uniform(1.0, MICRO_STREAK_MAX)
        t, b = flow_basis(n, rng, math.pi)          # random in-plane rotation
        # shortcut: no curvature conform; r is mm-scale so the sagitta is
        # far below the embed depth. Upgrade if floating shows on tight curves.
        co, topo = build_stagnant_droplet(bm, pos, t, b, n, r, mp, rng)
        bm.append(co, topo, layer=LAYER_MICRO)
        yield micro.stats.placed


def iter_build_layers(bm, sample, rng, p, stats, micro=None, conform=None):
    """Main droplets, then microdroplets avoiding them. Yields per droplet."""
    main_grid = CollisionGrid(p.max_radius, p.spacing, footprint_bound(p))
    for _ in iter_build_droplets(bm, sample, rng, p, stats, None, conform,
                                 grid=main_grid):
        yield stats.placed
    if micro is not None:
        yield from iter_build_micro(bm, micro, main_grid)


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
    __slots__ = ("center", "first", "count", "verts")

    def __init__(self, center, first, count, verts=None):
        self.center = center
        self.first = first
        self.count = count
        self.verts = verts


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


def _tag_droplets_object(obj, src_obj):
    obj["is_droplets_object"] = True
    if src_obj is not None:
        obj["droplet_source"] = src_obj.name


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
def _finish_layers(context, op, p, bm, src_obj, stats, micro):
    """Create the Droplets object (if anything was placed) and Moisture shell.

    Returns (droplets_obj_or_None, shell_or_None, main_material_or_None).
    A failure while building the Droplets object is rolled back and re-raised;
    a failure of the optional moisture shell only warns.
    """
    micro_placed = micro.stats.placed if micro is not None else 0
    me = obj = mat = None
    if stats.placed + micro_placed > 0:
        try:
            me = bpy.data.meshes.new("Droplets")
            bm.to_mesh(me)
            obj = bpy.data.objects.new("Droplets", me)
            _tag_droplets_object(obj, src_obj)
            context.collection.objects.link(obj)
            if p.add_material:
                mat = build_material(p)                     # slot 0: main
                me.materials.append(mat)
                if micro_placed:
                    me.materials.append(build_micro_material(p))   # slot 1
        except BaseException:
            _discard(obj, me, None, op=op)
            raise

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
    return obj, shell, mat


def _layer_summary(stats, micro, shell):
    parts = []
    if stats.requested:
        parts.append(f"{stats.placed} droplets")
    if micro is not None:
        parts.append(f"{micro.stats.placed} microdroplets")
    if shell is not None:
        parts.append("a moisture shell")
    return "Created " + (", ".join(parts) if parts else "nothing")


def _nothing_to_do(p, src_obj, main_count, micro):
    return (main_count == 0 and micro is None
            and not (p.moisture_enable and src_obj is not None))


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
    _src_obj = None
    _finished = False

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

    def _finalize(self, context):
        p = context.scene.droplet_props
        stats, micro = self._stats, self._micro
        p.diag_placed_count = stats.placed
        placed = stats.placed + (micro.stats.placed if micro is not None else 0)
        if placed == 0 and not (p.moisture_enable and self._src_obj is not None):
            self._cleanup_modal(context)
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        try:
            obj, shell, mat = _finish_layers(
                context, self, p, self._bm, self._src_obj, stats, micro)
        except BaseException:
            self._cleanup_modal(context)
            raise

        self._cleanup_modal(context)

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        result = obj if obj is not None else shell
        if result is not None:
            _select_result_keep_source_active(context, result, self._src_obj)

        if stats.reached:
            self.report({'INFO'}, _layer_summary(stats, micro, shell))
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
        self._bm = MeshBuffer()
        conform = (
            sampler.conform_coords
            if (sampler is not None and p.conform_surface)
            else None
        )
        self._gen = iter_build_layers(
            self._bm, sample, rng, p, self._stats, micro, conform=conform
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
        return {'RUNNING_MODAL'}

    def execute(self, context):
        p = context.scene.droplet_props
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}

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
        try:
            conform = (
                sampler.conform_coords
                if (sampler is not None and p.conform_surface)
                else None
            )
            for _ in iter_build_layers(bm, sample, rng, p, stats, micro,
                                       conform=conform):
                pass

            p.diag_placed_count = stats.placed
            placed = stats.placed + (micro.stats.placed if micro else 0)
            if placed == 0 and not (p.moisture_enable and src_obj is not None):
                self.report({'ERROR'}, "Could not sample the surface")
                return {'CANCELLED'}

            obj, shell, mat = _finish_layers(
                context, self, p, bm, src_obj, stats, micro)
        finally:
            bm.free()

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        result = obj if obj is not None else shell
        if result is not None:
            _select_result_keep_source_active(context, result, src_obj)

        if stats.reached:
            self.report({'INFO'}, _layer_summary(stats, micro, shell))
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


class DROPLETS_OT_generate_animation(bpy.types.Operator):
    bl_idname = "droplets.generate_animation"
    bl_label = "Generate Animation"
    bl_description = ("Droplets form over time: one static mesh plus a "
                      "Geometry Nodes modifier that grows each droplet")
    bl_options = {'REGISTER', 'UNDO'}

    _timer = None
    _bm = None
    _gen = None
    _stats = None
    _records = None
    _settings = None
    _warnings = None
    _src_obj = None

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

    def _finalize(self, context):
        p = context.scene.droplet_props
        p.diag_placed_count = self._stats.placed
        if not self._records:
            self._cleanup_modal(context)
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        me = obj = ng = mat = None
        try:
            plan = plan_animation([r.center for r in self._records], self._settings)
            attrs = droplet_vertex_attributes(
                self._records, plan, self._bm.vert_count
            )
            me = bpy.data.meshes.new("Droplets")
            self._bm.to_mesh(me)
            write_animation_attributes(me, attrs)
            ng = build_formation_node_group(self._settings.style)
            obj = bpy.data.objects.new("Droplets", me)
            _tag_droplets_object(obj, self._src_obj)
            add_formation_modifier(obj, ng)
            context.collection.objects.link(obj)
            if p.add_material:
                mat = build_material(p)
                me.materials.append(mat)
        except BaseException:
            _discard(obj, me, ng, op=self)
            self._cleanup_modal(context)
            raise

        self._cleanup_modal(context)

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        _select_result_keep_source_active(context, obj, self._src_obj)

        for w in self._warnings + frame_warnings(plan, context.scene):
            self.report({'WARNING'}, w)
        if not self._stats.reached:
            self.report({'WARNING'}, shortfall_message(self._stats))
        self.report({'INFO'}, f"Created {self._stats.placed} droplets, formed "
                              f"by frame {plan.end_frame:g}")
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
        self._stats = PlacementStats(target_count)
        self._records = []
        self._bm = MeshBuffer()
        conform = (
            sampler.conform_coords
            if (sampler is not None and p.conform_surface)
            else None
        )
        self._gen = iter_build_droplets(
            self._bm, sample, rng, p, self._stats, self._records, conform=conform
        )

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
        return {'RUNNING_MODAL'}

    def execute(self, context):
        p = context.scene.droplet_props
        if not p.enable_animation:
            self.report({'ERROR'}, "Tick Enable Animation first")
            return {'CANCELLED'}
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}

        src_obj, err = resolve_source_object(context)
        if err:
            self.report({'ERROR'}, err)
            return {'CANCELLED'}

        settings, warnings = resolve_animation_settings(p)
        rng = random.Random(p.seed)
        records = []
        bm = MeshBuffer()
        me = obj = ng = mat = None
        try:
            sample, sampler = surface_sampler_pair(context, p, rng, target_obj=src_obj)
            target_count, _area = resolve_target_count(sampler, p)
            if target_count <= 0:
                self.report({'ERROR'}, "Could not sample the surface")
                return {'CANCELLED'}
            stats = PlacementStats(target_count)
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
            plan = plan_animation([r.center for r in records], settings)
            attrs = droplet_vertex_attributes(records, plan, bm.vert_count)
            me = bpy.data.meshes.new("Droplets")
            bm.to_mesh(me)
            write_animation_attributes(me, attrs)
            ng = build_formation_node_group(settings.style)
            obj = bpy.data.objects.new("Droplets", me)
            _tag_droplets_object(obj, src_obj)
            add_formation_modifier(obj, ng)
            context.collection.objects.link(obj)
            if p.add_material:
                mat = build_material(p)
                me.materials.append(mat)
        except BaseException:
            _discard(obj, me, ng, op=self)
            raise
        finally:
            bm.free()

        if mat is not None:
            _apply_eevee_if_requested(self, context.scene, mat, p)

        _select_result_keep_source_active(context, obj, src_obj)

        for w in warnings + frame_warnings(plan, context.scene):
            self.report({'WARNING'}, w)
        if not stats.reached:
            self.report({'WARNING'}, shortfall_message(stats))
        self.report({'INFO'}, f"Created {stats.placed} droplets, formed "
                              f"by frame {plan.end_frame:g}")
        return {'FINISHED'}


class DROPLETS_OT_apply_material(bpy.types.Operator):
    bl_idname = "droplets.apply_material"
    bl_label = "Apply to Selected"
    bl_description = "Build the droplet material and assign it to selected meshes"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.droplet_props
        mat = build_material(p)
        n = 0
        for o in context.selected_objects:
            if o.type == 'MESH':
                o.data.materials.clear()
                o.data.materials.append(mat)
                n += 1
        if n == 0:
            self.report({'WARNING'}, "Select a mesh object first")
            return {'CANCELLED'}
        _apply_eevee_if_requested(self, context.scene, mat, p)
        self.report({'INFO'}, f"Material applied to {n} object(s)")
        return {'FINISHED'}


# ----------------------------------------------------------------------------
# UI (Density-First N-Panel)
# ----------------------------------------------------------------------------
class DROPLETS_PT_panel(bpy.types.Panel):
    bl_label = "Droplet Generator v1.2"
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
        if p.behaviour_mode == 'AUTO':
            beh_box.prop(p, "auto_slope_threshold")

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


# ----------------------------------------------------------------------------
classes = (
    DropletProps,
    DROPLETS_OT_generate,
    DROPLETS_OT_generate_animation,
    DROPLETS_OT_apply_material,
    DROPLETS_OT_remove_moisture,
    DROPLETS_PT_panel,
    DROPLETS_PT_size,
    DROPLETS_PT_condensation,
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