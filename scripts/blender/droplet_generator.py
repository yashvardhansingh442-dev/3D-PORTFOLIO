bl_info = {
    "name": "Droplet Generator",
    "author": "AVU",
    "version": (1, 1, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar (N) > Droplets",
    "description": "Scatter realistic water droplets over a mesh surface",
    "category": "Add Mesh",
}

import itertools
import json
import math
import random

import bmesh
import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty)
from mathutils import Matrix, Quaternion, Vector

try:
    from mathutils.bvhtree import BVHTree
except ImportError:
    BVHTree = None

MATERIAL_NAME = "Droplet_Water"

# Shape limits.  A droplet is a unit sphere scaled to the semi-axes
# (r * stretch, r, r * height); these keep every axis within reach of a sphere.
HEIGHT_MIN, HEIGHT_MAX = 0.5, 1.25   # flatten / elongate along the normal
MAX_ASPECT = 3.0                     # longest axis / shortest axis, any droplet


# ----------------------------------------------------------------------------
# Material
# ----------------------------------------------------------------------------
PRESETS = {
    "WATER": dict(ior=1.333, roughness=0.0, transmission=1.0,
                  tint=(1.0, 1.0, 1.0), absorption=0.0),
    "DEW": dict(ior=1.333, roughness=0.03, transmission=1.0,
                tint=(0.95, 1.0, 1.0), absorption=0.0),
    "OIL": dict(ior=1.47, roughness=0.02, transmission=1.0,
                tint=(1.0, 0.72, 0.15), absorption=12.0),
    "SYRUP": dict(ior=1.50, roughness=0.0, transmission=1.0,
                  tint=(0.9, 0.45, 0.08), absorption=8.0),
}
_lock = False  # stops preset/value callbacks from triggering each other


def build_material(p, name=MATERIAL_NAME):
    """Create or rebuild the droplet material from the current settings."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def setv(names, value):
        for n in names:
            if n in bsdf.inputs:
                bsdf.inputs[n].default_value = value
                return

    setv(["Base Color"], (*p.tint, 1.0))
    setv(["Roughness"], p.roughness)
    setv(["IOR"], p.ior)
    setv(["Transmission Weight", "Transmission"], p.transmission)  # 4.x / 3.x
    setv(["Specular IOR Level", "Specular"], 0.5)

    # Colour absorption through the droplet's volume (Cycles)
    if p.absorption > 0.0:
        vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
        vol.location = (100, -300)
        vol.inputs["Color"].default_value = (*p.tint, 1.0)
        vol.inputs["Density"].default_value = p.absorption
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # EEVEE refraction setup (3.x/4.0 and 4.2+ property names)
    if p.eevee_setup:
        if hasattr(mat, "use_screen_refraction"):
            mat.use_screen_refraction = True
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = "BLEND"
            except TypeError:
                pass
        if hasattr(mat, "use_raytrace_refraction"):
            mat.use_raytrace_refraction = True
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    return mat


def _refresh_material(p):
    if bpy.data.materials.get(MATERIAL_NAME):
        build_material(p)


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


# ----------------------------------------------------------------------------
# Properties
# ----------------------------------------------------------------------------
class DropletProps(bpy.types.PropertyGroup):
    count: IntProperty(name="Count", default=150, min=1, max=20000)
    seed: IntProperty(name="Seed", default=1, min=0)
    min_radius: FloatProperty(name="Min Radius", default=0.01, min=0.0001,
                              unit='LENGTH')
    max_radius: FloatProperty(name="Max Radius", default=0.05, min=0.0001,
                              unit='LENGTH')
    size_bias: FloatProperty(
        name="Small Bias", default=2.0, min=1.0, max=6.0,
        description="Higher values give many small droplets and few large ones")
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
               ("OIL", "Oil", "Amber oil with colour absorption"),
               ("SYRUP", "Syrup", "Thick, deep amber liquid"),
               ("CUSTOM", "Custom", "Your own values")])
    tint: FloatVectorProperty(
        name="Tint", subtype='COLOR', size=3, min=0.0, max=1.0,
        default=(1.0, 1.0, 1.0), update=update_values)
    ior: FloatProperty(name="IOR", default=1.333, min=1.0, max=2.5,
                       update=update_values)
    roughness: FloatProperty(name="Roughness", default=0.0, min=0.0, max=1.0,
                             update=update_values)
    transmission: FloatProperty(name="Transmission", default=1.0, min=0.0,
                                max=1.0, update=update_values)
    absorption: FloatProperty(
        name="Absorption", default=0.0, min=0.0, max=100.0,
        description="Colour density inside the droplet (Cycles volume)",
        update=update_values)
    eevee_setup: BoolProperty(
        name="EEVEE Refraction", default=True, update=update_eevee,
        description="Enable refraction settings so droplets look clear in EEVEE")
    behaviour_mode: EnumProperty(
        name="Behaviour", default="STAGNANT",
        items=[("STAGNANT", "Stagnant", "Stationary organic water beads"),
               ("FLOWING", "Flowing", "Elongated gravity-driven droplets"),
               ("MIXED", "Mixed", "Mix of stagnant beads and flowing droplets")],
        description="Physical droplet behaviour profile")
    enable_animation: BoolProperty(
        name="Enable Animation", default=True,
        description="Allow generating timeline animation for droplets")
    anim_start_frame: IntProperty(
        name="Start Frame", default=1, min=0,
        description="First frame of the droplet animation")
    anim_end_frame: IntProperty(
        name="End Frame", default=120, min=2,
        description="Last frame of the droplet animation")
    anim_speed: FloatProperty(
        name="Animation Speed", default=1.0, min=0.05, max=10.0,
        description="Overall movement speed multiplier for flowing droplets")
    flow_intensity: FloatProperty(
        name="Flow Intensity", default=1.0, min=0.0, max=3.0,
        description="Strength of downhill travel and dynamic stretch")
    anim_variation: FloatProperty(
        name="Random Variation", default=0.35, min=0.0, max=1.0,
        description="Per-droplet speed, delay, and pulse variation")
    animate_flowing: BoolProperty(
        name="Animate Flowing Droplets", default=True,
        description="Animate gravity-driven movement for flowing droplets")
    animate_stagnant: BoolProperty(
        name="Animate Stagnant Droplets", default=False,
        description="Apply subtle surface-tension wobble to stagnant beads")


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def surface_candidates(context, props, rng, n):
    """Return list of (world_position, world_normal) random surface samples."""
    obj = context.active_object
    out = []

    if obj and obj.type == 'MESH':
        dg = context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            me.calc_loop_triangles()
            tris = list(me.loop_triangles)
            if not tris:
                return out
            mw = ev.matrix_world
            nmat = mw.to_3x3().inverted_safe().transposed()
            # Triangle areas must be measured in world space: local-space areas
            # are wrong under non-uniform scale or shear.
            world = [mw @ v.co for v in me.vertices]
            corners = []
            areas = []
            for t in tris:
                a, b, c = (world[i] for i in t.vertices)
                area = 0.5 * (b - a).cross(c - a).length
                if not (area > 0.0 and math.isfinite(area)):
                    area = 0.0  # degenerate triangle: weight 0, never chosen
                corners.append((a, b, c))
                areas.append(area)
            cum = list(itertools.accumulate(areas))
            if cum[-1] <= 0.0:  # no usable surface at all
                return out
            for i in rng.choices(range(len(tris)), cum_weights=cum, k=n):
                if areas[i] <= 0.0:
                    continue
                a, b, c = corners[i]
                r1, r2 = rng.random(), rng.random()
                if r1 + r2 > 1.0:
                    r1, r2 = 1.0 - r1, 1.0 - r2
                p = a + r1 * (b - a) + r2 * (c - a)
                nrm = (nmat @ tris[i].normal).normalized()
                out.append((p, nrm))
        finally:
            ev.to_mesh_clear()
    else:
        half = props.plane_size / 2.0
        up = Vector((0, 0, 1))
        for _ in range(n):
            out.append((Vector((rng.uniform(-half, half),
                                rng.uniform(-half, half), 0.0)), up))
    return out


def droplet_axes(r, max_radius, height, streak, u):
    """Semi-axes (along flow, across flow, along normal) of one droplet.

    `u` is the droplet's random draw in [0, 1).  With the defaults the result
    is (r, r, r): a sphere.  Height and streak are clamped so the longest axis
    is never more than MAX_ASPECT times the shortest, and no axis is zero.
    """
    h = min(max(height, HEIGHT_MIN), HEIGHT_MAX)
    stretch = 1.0 + (streak - 1.0) * u * (r / max_radius)
    stretch = max(1.0, min(stretch, MAX_ASPECT * min(1.0, h)))
    return r * stretch, r, r * h


def flow_basis(n, rng, jitter):
    """Orthonormal basis (tangent, bitangent, normal); tangent points downhill."""
    g = Vector((0, 0, -1))
    t = g - n * g.dot(n)
    if t.length < 1e-4:  # surface is horizontal: random direction
        t = n.cross(Vector((1, 0, 0)))
        if t.length < 1e-4:
            t = n.cross(Vector((0, 1, 0)))
    t.normalize()
    if jitter > 0:
        t = Quaternion(n, rng.uniform(-jitter, jitter)) @ t
    b = n.cross(t).normalized()
    return t, b


def _create_local_uvsphere(bm, pos, t, b, n, sx, sy, sz, props):
    """Create a UV sphere aligned to (t, b, n) and return (verts, xform, xform_inv)."""
    rot = Matrix((t, b, n)).transposed().to_4x4()
    scale = Matrix.Diagonal((sx, sy, sz, 1.0))
    # Keep enough lower hemisphere embedded so curved surfaces have no air gap.
    center = pos + n * (sz * 0.65 * (1.0 - props.embed))
    xform = Matrix.Translation(center) @ rot @ scale
    xform_inv = (
        Matrix.Diagonal((1.0 / sx, 1.0 / sy, 1.0 / sz, 1.0))
        @ rot.transposed()
        @ Matrix.Translation(-center)
    )
    ret = bmesh.ops.create_uvsphere(
        bm,
        u_segments=props.segments,
        v_segments=max(4, props.segments // 2),
        radius=1.0,
        matrix=xform,
    )
    return ret["verts"], xform, xform_inv


def build_stagnant_droplet(bm, pos, t, b, n, r, props, rng):
    """Create one organic, surface-adhering stagnant water bead in `bm`.

    Deforms a UV sphere in local (t, b, n) space with multi-harmonic radial
    asymmetry, per-droplet height-to-width variation, a plump rounded upper
    dome, and a full embedded lower hemisphere so the contact perimeter stays
    seated inside curved surfaces without air gaps.
    """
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

    verts, xform, xform_inv = _create_local_uvsphere(
        bm, pos, t, b, n, sx, sy, sz, props
    )
    for v in verts:
        local = xform_inv @ v.co
        lx, ly, lz = local.x, local.y, local.z
        horiz = math.sqrt(lx * lx + ly * ly)
        if horiz > 1e-6:
            theta = math.atan2(ly, lx)
            radial_mod = 1.0 + horiz * (
                amp1 * math.cos(2.0 * theta + phase1)
                + amp2 * math.cos(theta + phase2)
                + amp3 * math.cos(3.0 * theta + phase3)
            )
            lx *= radial_mod
            ly *= radial_mod

        if lz > 0.0:
            # Plump upper dome + subtle downhill sag on the upper body only
            lz = lz * (1.0 + 0.06 * (1.0 - lz))
            if slope > 1e-3 and horiz > 1e-6:
                lx += 0.06 * slope * lz * horiz

        v.co = xform @ Vector((lx, ly, lz))

    return verts


def build_flowing_droplet(bm, pos, t, b, n, r, props, rng):
    """Create a lofted, variable-cross-section flowing droplet in `bm`.

    Sweeps elliptical/organic rings along a curved centerline in local
    (t, b, n) space from a rounded narrower uphill tail (s = 0) to a heavier,
    bulbous downhill head (s = 1) with watertight pole caps and outward winding.
    """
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

    def centerline(s):
        cx = (-0.68 + s) * total_len
        cy = (
            meander_1 * math.sin(math.pi * s)
            + meander_2 * math.sin(2.0 * math.pi * s)
        )
        return cx, cy

    # Tail and head pole vertices
    cx0, cy0 = centerline(0.0)
    cx1, cy1 = centerline(1.0)
    tail_tip = bm.verts.new(pos + t * cx0 + b * cy0)
    head_tip = bm.verts.new(pos + t * cx1 + b * cy1)

    rings = []
    for i in range(1, s_rings + 1):
        s = i / (s_rings + 1)
        cx, cy = centerline(s)
        u_cap = math.sin(math.pi * s) ** 0.55
        st = s * s * (3.0 - 2.0 * s)
        ripple = 1.0 + ripple_amp * math.sin(3.0 * math.pi * s + ripple_phase)

        w = r * width_scale * u_cap * (0.28 + 0.78 * (st ** 1.15)) * ripple
        hh = r * height_scale * u_cap * (0.24 + 0.82 * (st ** 1.25))
        cz = hh * embed_factor

        ring_center = pos + t * cx + b * cy + n * cz
        ring = []
        for j in range(u_segs):
            theta = 2.0 * math.pi * j / u_segs
            mod = 1.0 + asym_amp * math.cos(theta + asym_phase)
            co = (
                ring_center
                + b * (w * mod * math.cos(theta))
                + n * (hh * mod * math.sin(theta))
            )
            ring.append(bm.verts.new(co))
        rings.append(ring)

    # Tail cap faces (outward normal along -t)
    first_ring = rings[0]
    for j in range(u_segs):
        jn = (j + 1) % u_segs
        bm.faces.new((tail_tip, first_ring[jn], first_ring[j]))

    # Body quad strips (outward normal along +b*cos + n*sin)
    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(u_segs):
            jn = (j + 1) % u_segs
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))

    # Head cap faces (outward normal along +t)
    last_ring = rings[-1]
    for j in range(u_segs):
        jn = (j + 1) % u_segs
        bm.faces.new((head_tip, last_ring[j], last_ring[jn]))

    created = [tail_tip, head_tip]
    for ring in rings:
        created.extend(ring)
    return created


def _resolve_droplet_behaviour(behaviour_mode, n, r, max_radius, rng):
    """Resolve per-droplet behaviour for STAGNANT, FLOWING, or MIXED."""
    if behaviour_mode == "FLOWING":
        return "FLOWING"
    if behaviour_mode == "MIXED":
        slope = math.sqrt(max(0.0, 1.0 - n.z * n.z))
        size_ratio = r / max(max_radius, 1e-6)
        prob = min(0.85, 0.15 + 0.55 * slope * (0.4 + 0.6 * size_ratio))
        return "FLOWING" if rng.random() < prob else "STAGNANT"
    return "STAGNANT"


def build_droplet(bm, pos, t, b, n, r, props, rng, behaviour=None):
    """Dispatch droplet geometry creation for STAGNANT or FLOWING behaviour."""
    mode = behaviour if behaviour is not None else getattr(
        props, "behaviour_mode", "STAGNANT"
    )
    if mode == "FLOWING":
        return build_flowing_droplet(bm, pos, t, b, n, r, props, rng)
    return build_stagnant_droplet(bm, pos, t, b, n, r, props, rng)


# ----------------------------------------------------------------------------
# Animation
# ----------------------------------------------------------------------------
ANIM_STEPS = 6


def _build_surface_bvh(context, target_name):
    """Build a world-space BVHTree for the target mesh, or return None."""
    if not target_name or BVHTree is None:
        return None
    target = bpy.data.objects.get(target_name)
    if not target or target.type != 'MESH':
        return None
    dg = context.evaluated_depsgraph_get()
    ev = target.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.transform(ev.matrix_world)
        bm.normal_update()
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh
    finally:
        ev.to_mesh_clear()


def _reset_shape_keys(obj):
    """Restore Basis vertex positions and clear prior shape-key animation."""
    me = obj.data
    sk_data = getattr(me, "shape_keys", None)
    if sk_data is not None:
        if hasattr(sk_data, "animation_data_clear"):
            sk_data.animation_data_clear()
        basis = sk_data.key_blocks.get("Basis") if hasattr(sk_data.key_blocks, "get") else None
        if basis is not None:
            for i, v in enumerate(me.vertices):
                v.co = Vector(basis.data[i].co)
        obj.shape_key_clear()


def _advance_surface_frame(pos, t, b, n, step_dist, bvh):
    """Advance anchor point downhill by `step_dist` and project onto surface."""
    cand = pos + t * step_dist
    new_n = Vector(n)
    new_pos = cand
    if bvh is not None:
        loc, hit_n, _, _ = bvh.find_nearest(cand)
        if loc is not None and hit_n is not None and hit_n.length > 1e-6:
            new_pos = Vector(loc)
            new_n = Vector(hit_n).normalized()
            if new_n.dot(n) < 0.0:
                new_n = -new_n

    g = Vector((0, 0, -1))
    new_t = g - new_n * g.dot(new_n)
    if new_t.length < 1e-4:
        new_t = t - new_n * t.dot(new_n)
    if new_t.length < 1e-4:
        new_t = n.cross(Vector((1, 0, 0)))
    new_t.normalize()
    new_b = new_n.cross(new_t).normalized()
    return new_pos, new_t, new_b, new_n


def animate_droplet_object(context, obj, props):
    """Generate smooth, surface-aware shape-key animation on `obj`.

    Uses cumulative relative shape keys over [anim_start_frame, anim_end_frame]
    so repeated execution cleanly replaces old animation without altering the
    original Basis geometry.
    """
    raw_meta = obj.get("droplet_meta", "") if hasattr(obj, "get") else ""
    if not raw_meta:
        raise ValueError("Selected object has no droplet metadata; generate droplets first")

    records = json.loads(raw_meta)
    if not records:
        raise ValueError("Droplet metadata is empty")

    target_name = obj.get("droplet_target", "") if hasattr(obj, "get") else ""
    bvh = _build_surface_bvh(context, target_name)

    _reset_shape_keys(obj)
    me = obj.data
    base_coords = [Vector(v.co) for v in me.vertices]
    n_verts = len(base_coords)

    rng = random.Random(props.seed + 1013)
    steps = ANIM_STEPS
    step_coords = [list(base_coords)]
    for _ in range(steps):
        step_coords.append([Vector(c) for c in base_coords])

    variation = max(0.0, min(1.0, props.anim_variation))
    speed_mul = max(0.05, props.anim_speed)
    flow_mul = max(0.0, props.flow_intensity)

    for rec in records:
        s_idx, e_idx = rec["s"], min(rec["e"], n_verts)
        if s_idx >= e_idx:
            continue
        mode = rec["m"]
        pos0 = Vector(rec["p"])
        t0 = Vector(rec["t"]).normalized()
        b0 = Vector(rec["b"]).normalized()
        n0 = Vector(rec["n"]).normalized()
        r = rec["r"]
        slope = math.sqrt(max(0.0, 1.0 - n0.z * n0.z))

        # Cache original local coordinates in (t0, b0, n0) frame
        local_offsets = []
        for idx in range(s_idx, e_idx):
            d = base_coords[idx] - pos0
            local_offsets.append((d.dot(t0), d.dot(b0), d.dot(n0)))

        if mode == "FLOWING" and props.animate_flowing:
            speed_var = 1.0 + rng.uniform(-0.45, 0.55) * variation
            delay = rng.uniform(0.0, 0.28 * variation)
            pulse_phase = rng.uniform(0.0, 2.0 * math.pi)
            size_norm = r / max(props.max_radius, 1e-6)
            total_travel = (
                r * (1.8 + 4.5 * slope) * (0.55 + 0.45 * size_norm)
                * speed_mul * flow_mul * speed_var
            )

            cur_pos, cur_t, cur_b, cur_n = pos0, t0, b0, n0
            prev_prog = 0.0
            for k in range(1, steps + 1):
                u = k / steps
                # Delay + smooth ease-in/ease-out + organic pulse
                u_del = max(0.0, min(1.0, (u - delay) / max(1.0 - delay, 1e-4)))
                ease = u_del * u_del * (3.0 - 2.0 * u_del)
                surge = 0.06 * variation * math.sin(2.0 * math.pi * u_del + pulse_phase)
                prog = max(prev_prog, min(1.05, ease + surge))
                delta_dist = max(0.0, (prog - prev_prog) * total_travel)
                prev_prog = prog

                cur_pos, cur_t, cur_b, cur_n = _advance_surface_frame(
                    cur_pos, cur_t, cur_b, cur_n, delta_dist, bvh
                )
                stretch_t = 1.0 + 0.14 * flow_mul * math.sin(math.pi * u_del)
                width_b = 1.0 - 0.06 * flow_mul * math.sin(math.pi * u_del)

                buf = step_coords[k]
                for j, (lt, lb, ln) in enumerate(local_offsets):
                    buf[s_idx + j] = (
                        cur_pos
                        + cur_t * (lt * stretch_t)
                        + cur_b * (lb * width_b)
                        + cur_n * ln
                    )

        elif mode == "STAGNANT" and props.animate_stagnant:
            wobble_phase = rng.uniform(0.0, 2.0 * math.pi)
            wobble_amp = 0.035 * (0.5 + 0.5 * variation)
            for k in range(1, steps + 1):
                u = k / steps
                osc = math.sin(2.0 * math.pi * u + wobble_phase)
                scale_n = 1.0 + wobble_amp * osc
                scale_tb = 1.0 - 0.5 * wobble_amp * osc
                buf = step_coords[k]
                for j, (lt, lb, ln) in enumerate(local_offsets):
                    buf[s_idx + j] = (
                        pos0
                        + t0 * (lt * scale_tb)
                        + b0 * (lb * scale_tb)
                        + n0 * (ln * scale_n)
                    )

    # Create Basis + cumulative relative Flow_k shape keys and keyframes
    basis = obj.shape_key_add(name="Basis", from_mix=False)
    for i, co in enumerate(base_coords):
        basis.data[i].co = co

    me.shape_keys.use_relative = True
    f_start = props.anim_start_frame
    f_end = props.anim_end_frame
    span = f_end - f_start

    for k in range(1, steps + 1):
        sk = obj.shape_key_add(name=f"Flow_{k}", from_mix=False)
        prev_buf = step_coords[k - 1]
        cur_buf = step_coords[k]
        for i in range(n_verts):
            sk.data[i].co = base_coords[i] + (cur_buf[i] - prev_buf[i])

        fk_prev = round(f_start + span * ((k - 1) / steps))
        fk_cur = round(f_start + span * (k / steps))
        if fk_cur <= fk_prev:
            fk_cur = fk_prev + 1

        sk.value = 0.0
        sk.keyframe_insert(data_path="value", frame=fk_prev)
        sk.value = 1.0
        sk.keyframe_insert(data_path="value", frame=fk_cur)

    return steps


# ----------------------------------------------------------------------------
# Collision detection
# ----------------------------------------------------------------------------
CELL_MARGIN = 1e-5  # > float32 rounding error (about 3e-7) of the distance test


class CollisionGrid:
    """Spatial hash for the droplet overlap test.

    Two droplets collide when  distance < (r1 + r2) * spacing.  With radii
    capped at max_radius the largest distance at which any pair can collide is

        max_dist = 2 * max_radius * spacing

    Points closer than max_dist differ by at most `reach` cells along every
    axis, where reach = ceil(spacing) (at least 1).  The cell size is set to
    max_dist / reach, enlarged by CELL_MARGIN, so that reach * cell is always
    >= max_dist.  The margin is needed because mathutils.Vector stores float32:
    its subtraction/length can accept a pair a few 1e-7 (relative) farther
    apart than the exact limit, and the grid must still find that pair.
    All (2 * reach + 1)^3 cells around the candidate are therefore enough,
    and never more than needed.  The exact distance test is unchanged.
    """

    def __init__(self, max_radius, spacing):
        self.spacing = spacing
        self.max_dist = 2.0 * max_radius * spacing
        # spacing == 0 can never collide (distance < 0 is impossible)
        self.enabled = self.max_dist > 0.0
        self.cells = {}
        if self.enabled:
            self.reach = max(1, math.ceil(spacing))
            self.cell = self.max_dist / self.reach * (1.0 + CELL_MARGIN)
            self._offsets = range(-self.reach, self.reach + 1)

    def _key(self, v):
        c = self.cell
        return (int(v.x // c), int(v.y // c), int(v.z // c))

    def add(self, pos, r):
        if self.enabled:
            self.cells.setdefault(self._key(pos), []).append((pos, r))

    def collides(self, pos, r):
        if not self.enabled:
            return False
        kx, ky, kz = self._key(pos)
        spacing = self.spacing
        cells = self.cells
        for dx in self._offsets:
            for dy in self._offsets:
                for dz in self._offsets:
                    for q, rq in cells.get((kx + dx, ky + dy, kz + dz), ()):
                        if (pos - q).length < (r + rq) * spacing:
                            return True
        return False


# ----------------------------------------------------------------------------
# Placement: batch sampling with retries
# ----------------------------------------------------------------------------
# The generator keeps sampling the surface in small batches until `count`
# droplets are placed or it has good reason to stop.  Nothing here changes how
# a position is sampled (surface_candidates) or tested (CollisionGrid).
ATTEMPTS_PER_DROPLET = 50      # attempt budget = count * this ...
MIN_ATTEMPT_BUDGET = 1000      # ... but never less than this
MAX_ATTEMPT_BUDGET = 500_000   # ... and never more than this (bounds run time)
STALL_LIMIT = 1000             # consecutive rejected positions = surface is full
BATCH_MIN = 64                 # smallest / largest batch asked of the sampler;
BATCH_MAX = 4096               # BATCH_MAX bounds the memory of the candidate list
BATCH_HEADROOM = 1.25          # ask for 25 % more than the estimate needs
MIN_ACCEPT_RATE = 0.02         # floor for the acceptance-rate estimate

STOP_REACHED = "REACHED"         # requested count placed
STOP_NO_SURFACE = "NO_SURFACE"   # sampler returned nothing (empty / degenerate)
STOP_ATTEMPTS = "ATTEMPTS"       # attempt budget used up
STOP_STALLED = "STALLED"         # STALL_LIMIT rejections in a row


def attempt_budget(count):
    """Maximum number of candidate positions tried for `count` droplets."""
    return min(MAX_ATTEMPT_BUDGET,
               max(MIN_ATTEMPT_BUDGET, count * ATTEMPTS_PER_DROPLET))


def next_batch_size(remaining, accept_rate, attempts_left):
    """How many candidates to sample next (deterministic, always >= 1).

    Sized from the droplets still missing and the acceptance rate of the last
    batch, then clamped so the candidate list stays small and the attempt
    budget is never exceeded.
    """
    rate = max(accept_rate, MIN_ACCEPT_RATE)
    size = math.ceil(remaining / rate * BATCH_HEADROOM)
    size = max(BATCH_MIN, min(size, BATCH_MAX))
    return max(1, min(size, attempts_left))


class PlacementStats:
    """Outcome of one placement run, filled in by place_droplets()."""

    def __init__(self, requested):
        self.requested = requested
        self.placed = 0
        self.attempts = 0      # candidate positions tried
        self.batches = 0       # sampler calls
        self.max_attempts = attempt_budget(requested)
        self.stop = None       # one of the STOP_* values once finished

    @property
    def reached(self):
        return self.placed >= self.requested


def place_droplets(sample, rng, p, grid, stats):
    """Generator: yield (position, normal, radius) of each accepted droplet.

    `sample(n)` returns up to n (position, normal) candidates.  Candidates are
    requested in batches; every one consumes one attempt, whether or not it is
    accepted.  The run ends when the requested count is placed, the sampler
    has nothing to give, the attempt budget is spent, or STALL_LIMIT candidates
    in a row were rejected.  The reason is left in `stats.stop`.

    Everything is driven by `rng` and by counters, so the same seed and
    settings always give the same placements.  The caller may draw from `rng`
    between yields (droplet shape); that is just as repeatable.
    """
    stall = 0
    rate = 1.0  # acceptance-rate estimate; optimistic until measured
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
            r = p.min_radius + (p.max_radius - p.min_radius) * \
                rng.random() ** p.size_bias
            if grid.collides(pos, r):
                stall += 1
                if stall >= STALL_LIMIT:
                    stats.stop = STOP_STALLED
                    return
                continue
            stall = 0
            grid.add(pos, r)
            accepted += 1
            stats.placed += 1
            yield pos, n, r
            if stats.placed >= stats.requested:
                break
        if used:
            rate = accepted / used
    stats.stop = STOP_REACHED


def shortfall_message(stats):
    """Warning text for a run that did not reach the requested count."""
    head = f"Created {stats.placed} of {stats.requested} droplets"
    if stats.stop == STOP_STALLED:
        return (f"{head}: no more free room - {STALL_LIMIT} positions in a "
                f"row overlapped existing droplets. Try a smaller radius, "
                f"lower Spacing, a larger surface or a lower Count.")
    if stats.stop == STOP_ATTEMPTS:
        return (f"{head}: attempt limit ({stats.max_attempts} positions) "
                f"reached. The surface is too crowded for this count; try a "
                f"smaller radius, lower Spacing or a lower Count.")
    return f"{head}: the surface stopped providing sample positions."


# ----------------------------------------------------------------------------
# Operator
# ----------------------------------------------------------------------------
class DROPLETS_OT_generate(bpy.types.Operator):
    bl_idname = "droplets.generate"
    bl_label = "Generate Droplets"
    bl_description = "Scatter water droplets on the active mesh (or a plane)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.droplet_props
        if p.min_radius > p.max_radius:
            self.report({'ERROR'}, "Min Radius must be <= Max Radius")
            return {'CANCELLED'}

        rng = random.Random(p.seed)
        grid = CollisionGrid(p.max_radius, p.spacing)
        stats = PlacementStats(p.count)

        target_obj = context.active_object
        target_name = (
            target_obj.name if target_obj and target_obj.type == 'MESH' else ""
        )
        behaviour_mode = getattr(p, "behaviour_mode", "STAGNANT")

        def sample(n):
            return surface_candidates(context, p, rng, n)

        bm = bmesh.new()
        records = []
        for pos, n, r in place_droplets(sample, rng, p, grid, stats):
            t, b = flow_basis(n, rng, p.streak_jitter)
            mode = _resolve_droplet_behaviour(
                behaviour_mode, n, r, p.max_radius, rng
            )
            start_v = len(bm.verts)
            created = build_droplet(bm, pos, t, b, n, r, p, rng, behaviour=mode)
            end_v = start_v + len(created)
            records.append({
                "s": start_v,
                "e": end_v,
                "p": [float(pos.x), float(pos.y), float(pos.z)],
                "t": [float(t.x), float(t.y), float(t.z)],
                "b": [float(b.x), float(b.y), float(b.z)],
                "n": [float(n.x), float(n.y), float(n.z)],
                "r": float(r),
                "m": mode,
            })

        placed = stats.placed
        if placed == 0:  # empty or degenerate surface: nothing was sampled
            bm.free()
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        for f in bm.faces:
            f.smooth = True

        me = bpy.data.meshes.new("Droplets")
        bm.to_mesh(me)
        bm.free()

        obj = bpy.data.objects.new("Droplets", me)
        if hasattr(obj, "__setitem__"):
            obj["droplet_meta"] = json.dumps(records)
            obj["droplet_target"] = target_name
        context.collection.objects.link(obj)
        if p.add_material:
            me.materials.append(build_material(p))

        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj

        if stats.reached:
            self.report({'INFO'}, f"Created {placed} droplets")
        else:
            self.report({'WARNING'}, shortfall_message(stats))
        return {'FINISHED'}


class DROPLETS_OT_generate_animation(bpy.types.Operator):
    bl_idname = "droplets.generate_animation"
    bl_label = "Generate Animation"
    bl_description = "Generate timeline animation for the selected Droplets mesh"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        p = context.scene.droplet_props
        if not p.enable_animation:
            self.report({'WARNING'}, "Animation is disabled")
            return {'CANCELLED'}
        if p.anim_end_frame <= p.anim_start_frame:
            self.report({'ERROR'}, "End Frame must be greater than Start Frame")
            return {'CANCELLED'}

        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            for o in context.selected_objects:
                if o.type == 'MESH' and hasattr(o, "get") and o.get("droplet_meta"):
                    obj = o
                    break
        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Select a generated Droplets mesh object first")
            return {'CANCELLED'}

        try:
            steps = animate_droplet_object(context, obj, p)
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}

        self.report(
            {'INFO'},
            f"Generated {steps}-step animation ({p.anim_start_frame}–{p.anim_end_frame}) on {obj.name}",
        )
        return {'FINISHED'}


class DROPLETS_OT_apply_material(bpy.types.Operator):
    bl_idname = "droplets.apply_material"
    bl_label = "Apply to Selected"
    bl_description = "Build the droplet material and assign it to selected meshes"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        mat = build_material(context.scene.droplet_props)
        n = 0
        for o in context.selected_objects:
            if o.type == 'MESH':
                o.data.materials.clear()
                o.data.materials.append(mat)
                n += 1
        if n == 0:
            self.report({'WARNING'}, "Select a mesh object first")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Material applied to {n} object(s)")
        return {'FINISHED'}


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
class DROPLETS_PT_panel(bpy.types.Panel):
    bl_label = "Droplet Generator"
    bl_idname = "DROPLETS_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"

    def draw(self, context):
        layout = self.layout
        p = context.scene.droplet_props
        obj = context.active_object
        on_mesh = obj is not None and obj.type == 'MESH'

        layout.label(text=f"Target: {obj.name}" if on_mesh else "Target: plane",
                     icon='MESH_DATA' if on_mesh else 'MESH_PLANE')
        if not on_mesh:
            layout.prop(p, "plane_size")

        layout.prop(p, "behaviour_mode")

        col = layout.column(align=True)
        col.prop(p, "count")
        col.prop(p, "seed")

        box = layout.box()
        box.label(text="Size")
        box.prop(p, "min_radius")
        box.prop(p, "max_radius")
        box.prop(p, "size_bias")

        box = layout.box()
        box.label(text="Shape")
        box.prop(p, "height")
        box.prop(p, "embed")
        box.prop(p, "streak")
        box.prop(p, "streak_jitter")
        box.prop(p, "segments")

        layout.prop(p, "spacing")
        layout.operator("droplets.generate", icon='MATFLUID')


class DROPLETS_PT_animation(bpy.types.Panel):
    bl_label = "Animation"
    bl_idname = "DROPLETS_PT_animation"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"

    def draw(self, context):
        layout = self.layout
        p = context.scene.droplet_props
        layout.prop(p, "enable_animation")

        col = layout.column(align=True)
        col.enabled = p.enable_animation
        row = col.row(align=True)
        row.prop(p, "anim_start_frame")
        row.prop(p, "anim_end_frame")
        col.prop(p, "anim_speed")
        col.prop(p, "flow_intensity")
        col.prop(p, "anim_variation")
        col.prop(p, "animate_flowing")
        col.prop(p, "animate_stagnant")

        row_btn = layout.row()
        row_btn.enabled = p.enable_animation
        row_btn.operator("droplets.generate_animation", text="Generate Animation", icon='PLAY')


class DROPLETS_PT_material(bpy.types.Panel):
    bl_label = "Material"
    bl_idname = "DROPLETS_PT_material"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Droplets"
    bl_parent_id = "DROPLETS_PT_panel"

    def draw(self, context):
        layout = self.layout
        p = context.scene.droplet_props
        layout.prop(p, "add_material")
        layout.prop(p, "preset")
        col = layout.column(align=True)
        col.prop(p, "tint")
        col.prop(p, "ior")
        col.prop(p, "roughness")
        col.prop(p, "transmission")
        col.prop(p, "absorption")
        layout.prop(p, "eevee_setup")
        layout.operator("droplets.apply_material", icon='MATERIAL')


# ----------------------------------------------------------------------------
classes = (DropletProps, DROPLETS_OT_generate, DROPLETS_OT_generate_animation,
           DROPLETS_OT_apply_material, DROPLETS_PT_panel,
           DROPLETS_PT_animation, DROPLETS_PT_material)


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
