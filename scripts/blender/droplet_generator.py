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
import math
import random

import bmesh
import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty)
from mathutils import Matrix, Quaternion, Vector

MATERIAL_NAME = "Droplet_Water"

# Shape limits.  A droplet is a unit sphere scaled to the semi-axes
# (r * stretch, r, r * height); these keep every axis within reach of a sphere.
HEIGHT_MIN, HEIGHT_MAX = 0.5, 1.25   # flatten / elongate along the normal
MAX_ASPECT = 3.0                     # longest axis / shortest axis, any droplet

# Behaviour modes (Chunk 1).  AUTO decides per droplet from the local face
# normal only: slope angle = angle between the surface and the horizontal,
# measured with abs(normal . gravity), so floors and ceilings both read 0 deg
# and a vertical wall reads 90 deg.
BEHAVIOUR_STAGNANT = "STAGNANT"
BEHAVIOUR_FLOWING = "FLOWING"
BEHAVIOUR_AUTO = "AUTO"
GRAVITY = (0.0, 0.0, -1.0)
AUTO_SLOPE_DEFAULT = 35.0   # degrees; slope >= threshold -> FLOWING
SLOPE_EPS = 1e-4            # degrees; > float32 error of a Vector normal (~1e-5)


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


class SurfaceSample:
    """One point drawn from a SurfaceSampler (everything in world space)."""
    __slots__ = ("position", "normal", "tri_index", "bary")

    def __init__(self, position, normal, tri_index, bary):
        self.position = position    # Vector
        self.normal = normal        # unit Vector (inverse-transpose of local)
        self.tri_index = tri_index  # index into the evaluated loop triangles
        self.bary = bary            # (wa, wb, wc); position = wa*a+wb*b+wc*c


class SurfaceSampler:
    """World-space triangle cache of one evaluated mesh, sampled by area.

    Built once from the evaluated object (`from_object`) and then sampled any
    number of times, so the depsgraph is evaluated and the mesh converted a
    single time per run instead of once per candidate batch.

    Draws from `rng` are exactly those of the old surface_candidates():
    `rng.choices(cum_weights=..., k=n)` first (a binary search over the
    cumulative areas), then two rng.random() per usable triangle.  The same
    seed therefore gives the same candidates as before.

    Invalidation: the cache holds copies only (no reference into the evaluated
    mesh, which Blender frees), and is meant to live for one operator run.
    `is_current(obj)` detects a changed object matrix; it cannot see mesh
    edits or modifier changes, so never keep a sampler across runs - rebuild.
    """

    def __init__(self, corners, normals, areas, matrix_key=None):
        self.corners = corners      # [(a, b, c)] world-space Vectors
        self.normals = normals      # [unit Vector, or None if degenerate]
        self.areas = areas          # world-space areas; 0.0 for degenerate
        self.centroids = [(a + b + c) / 3.0 for a, b, c in corners]
        self.cum_areas = list(itertools.accumulate(areas))
        self.total_area = self.cum_areas[-1] if self.cum_areas else 0.0
        self.matrix_key = matrix_key

    @staticmethod
    def _matrix_key(obj):
        return tuple(c for row in obj.matrix_world for c in row)

    @classmethod
    def from_object(cls, context, obj):
        """Extract the evaluated, triangulated world-space surface of `obj`."""
        dg = context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            me.calc_loop_triangles()
            mw = ev.matrix_world
            nmat = mw.to_3x3().inverted_safe().transposed()
            # World-space areas: local areas are wrong under non-uniform
            # scale or shear.
            world = [mw @ v.co for v in me.vertices]
            corners, normals, areas = [], [], []
            for t in me.loop_triangles:
                a, b, c = (world[i] for i in t.vertices)
                area = 0.5 * (b - a).cross(c - a).length
                if area > 0.0 and math.isfinite(area):
                    normals.append((nmat @ t.normal).normalized())
                else:
                    area = 0.0      # degenerate: weight 0, never chosen
                    normals.append(None)
                corners.append((a, b, c))
                areas.append(area)
        finally:
            ev.to_mesh_clear()      # `me` is invalid from here on
        return cls(corners, normals, areas, cls._matrix_key(obj))

    def is_current(self, obj):
        """False once the object's matrix differs from the cached one."""
        return self.matrix_key == self._matrix_key(obj)

    @property
    def usable(self):
        return self.total_area > 0.0

    def sample(self, rng, n):
        """Up to n SurfaceSample, uniform over surface area (not triangles)."""
        if not self.usable:
            return []
        out = []
        for i in rng.choices(range(len(self.areas)),
                             cum_weights=self.cum_areas, k=n):
            if self.areas[i] <= 0.0:
                continue
            a, b, c = self.corners[i]
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1.0:
                r1, r2 = 1.0 - r1, 1.0 - r2
            p = a + r1 * (b - a) + r2 * (c - a)
            out.append(SurfaceSample(p, self.normals[i], i,
                                     (1.0 - r1 - r2, r1, r2)))
        return out

    def candidates(self, rng, n):
        """Same (position, normal) list as surface_candidates()."""
        return [(s.position, s.normal) for s in self.sample(rng, n)]


def surface_sampler_fn(context, props, rng):
    """`sample(n)` for place_droplets(): the cached sampler on a mesh, the old
    surface_candidates() path (plane fallback) otherwise."""
    obj = context.active_object
    if obj and obj.type == 'MESH':
        sampler = SurfaceSampler.from_object(context, obj)
        return lambda n: sampler.candidates(rng, n)
    return lambda n: surface_candidates(context, props, rng, n)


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


def flow_basis(n, rng, jitter, angle=None):
    """Orthonormal basis (tangent, bitangent, normal); tangent points downhill.

    `angle` is an optional pre-drawn jitter rotation (radians).  When it is
    None the angle is drawn from `rng` exactly as before; collision uses the
    pre-drawn form so the footprint and the geometry share one orientation.
    """
    g = Vector((0, 0, -1))
    t = g - n * g.dot(n)
    if t.length < 1e-4:  # surface is horizontal: random direction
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


def slope_angle_degrees(normal, gravity=GRAVITY):
    """Angle in degrees between the surface and the horizontal, or None.

    Computed from the normalized normal as acos(abs(normal . gravity)):
    0 for a horizontal surface (facing up or down), 90 for a vertical one.
    Returns None for a zero-length, non-finite or malformed normal.
    """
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
    """AUTO rule: FLOWING when slope >= threshold, otherwise STAGNANT.

    An invalid normal is STAGNANT.  SLOPE_EPS makes "exactly at the
    threshold" robust against the float32 precision of Blender vectors.
    """
    angle = slope_angle_degrees(normal)
    if angle is None:
        return BEHAVIOUR_STAGNANT
    if not math.isfinite(threshold):
        threshold = AUTO_SLOPE_DEFAULT
    if angle >= threshold - SLOPE_EPS:
        return BEHAVIOUR_FLOWING
    return BEHAVIOUR_STAGNANT


def resolve_behaviour(mode, normal, props=None):
    """Turn a behaviour mode into STAGNANT or FLOWING for one droplet.

    AUTO uses only `normal` and the slope threshold: no random numbers, no
    radius, no position.  Unknown modes fall back to STAGNANT.
    """
    if mode == BEHAVIOUR_FLOWING:
        return BEHAVIOUR_FLOWING
    if mode == BEHAVIOUR_AUTO:
        return classify_behaviour(
            normal, getattr(props, "auto_slope_threshold", AUTO_SLOPE_DEFAULT))
    return BEHAVIOUR_STAGNANT


def build_droplet(bm, pos, t, b, n, r, props, rng, behaviour=None):
    """Dispatch droplet geometry creation (STAGNANT, FLOWING or AUTO).

    `behaviour` overrides props.behaviour_mode.  AUTO is resolved here from
    the sampled face normal `n`.
    """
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
# A footprint is a short chain of spheres centred on the droplet's flow axis
# (the tangent `t`, in the surface plane).  Two droplets collide when any
# sphere of one is closer to any sphere of the other than
#     (r_i + r_j) * spacing
# which for two single spheres is exactly the old test.  The chain models the
# deterministic part of the generated geometry (size, stretch, taper,
# orientation).  Where a builder draws a random size, the footprint takes the
# upper bound, so flowing and stretched droplets never poke out lengthwise.
# The small remaining jitter (width +-12 %, ripple +-10 %, meander) is not
# modelled, as it never was for round droplets; Spacing < 1 is what absorbs
# it.  A round STAGNANT droplet is one sphere of radius r, as before.
MAX_COLLISION_SAMPLES = 6
FLOW_ASYM_MAX = 1.07        # build_flowing_droplet draws asym_amp in [0.02, 0.07]
FLOW_LENGTH_MAX = 1.25      # ... and its length factor in [0.75, 1.25]
FLOW_PROFILE_STEPS = 48


def _flow_profile():
    """(x position, half-width) of build_flowing_droplet, per unit of r / L.

    Mirrors the ring loop there: x = (-0.68 + s) * total_len and
    half-width = r * sin(pi s)^0.55 * (0.28 + 0.78 * smoothstep(s)^1.15).
    """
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
    """[(offset along flow axis, sphere radius)] for a STAGNANT droplet.

    Uses droplet_axes() (the builder's own stretch rule) with its random draw
    at the upper bound.  Without streak this is the single sphere (0, r).
    Otherwise a capsule-like chain of equal spheres that encloses the
    stretched ellipse; the stretch is already limited by Height and
    MAX_ASPECT inside droplet_axes().
    """
    a, w, _ = droplet_axes(r, max_radius, height, streak, 1.0)
    reach = a - w
    if reach <= 1e-9 * w:
        return ((0.0, r),)
    m = math.ceil(reach / w - 1e-9)
    step = reach / m
    rho = w + (step * step / 8.0) * (1.0 / w - w / (a * a))
    return tuple((i * step, rho) for i in range(-m, m + 1))


def flowing_chain(r, slope, max_radius, streak):
    """[(offset along flow axis, sphere radius)] for a FLOWING droplet.

    Follows build_flowing_droplet: total length from the same elongation
    rule at its longest random length (FLOW_LENGTH_MAX), tail at -0.68 L and
    head at +0.32 L from the sample point, width profile as above.  The
    profile is cut into k equal slices and each slice gets one sphere that
    encloses it.
    """
    size_factor = r / max(max_radius, 1e-6)
    elong = (max(1.35, streak) * (0.65 + 0.35 * size_factor)
             * (0.25 + 0.75 * slope))
    total_len = r * (2.0 + 1.4 * elong * FLOW_LENGTH_MAX)
    k = min(MAX_COLLISION_SAMPLES,
            max(2, math.ceil(total_len / (1.6 * r * FLOW_PEAK_WIDTH))))
    wk = r * FLOW_ASYM_MAX
    steps = FLOW_PROFILE_STEPS
    out = []
    for i in range(k):
        lo, hi = (i * steps) // k, ((i + 1) * steps) // k
        xc = 0.5 * (FLOW_PROFILE[lo][0] + FLOW_PROFILE[hi][0]) * total_len
        rad2 = 0.0
        for j in range(lo, hi + 1):
            dx = FLOW_PROFILE[j][0] * total_len - xc
            wy = FLOW_PROFILE[j][1] * wk
            d2 = dx * dx + wy * wy
            if d2 > rad2:
                rad2 = d2
        out.append((xc, math.sqrt(rad2)))
    return tuple(out)


class Footprint:
    """Collision shape of one droplet: world-space spheres around `pos`.

    spheres: tuple of (x, y, z, radius, offset), offset = distance of the
    sphere centre from the droplet's sample point.  basis is the (t, b)
    orientation the geometry must use, or None for an isotropic footprint.
    behaviour is the resolved STAGNANT / FLOWING behaviour.
    """

    __slots__ = ("x", "y", "z", "spheres", "behaviour", "basis")

    def __init__(self, x, y, z, spheres, behaviour=BEHAVIOUR_STAGNANT,
                 basis=None):
        self.x, self.y, self.z = x, y, z
        self.spheres = spheres
        self.behaviour = behaviour
        self.basis = basis

    def extent(self, spacing):
        """Farthest distance from the sample point at which this droplet can
        still collide with a zero-size neighbour."""
        return max(off + rad * spacing for _, _, _, rad, off in self.spheres)


def sphere_footprint(pos, r):
    """Footprint of a plain sphere: the legacy (position, radius) droplet."""
    return Footprint(pos[0], pos[1], pos[2], ((pos[0], pos[1], pos[2], r, 0.0),))


def make_footprint(pos, n, r, p, rng):
    """Footprint of the droplet that would be built at (pos, n, r).

    The behaviour is the resolved one (AUTO becomes STAGNANT or FLOWING from
    the normal), so the footprint matches the geometry build_droplet() makes.
    Round footprints draw nothing from `rng`.  An elongated footprint needs
    its orientation now, so it draws the jitter angle here (in the same
    position of the stream flow_basis() would draw it, just earlier) and hands
    the finished basis on in `.basis`.
    """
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
    """Upper bound of Footprint.extent() over every droplet these settings
    can produce (largest radius, steepest slope).  Sizes the grid cells."""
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
    """Brute-force pair test (reference for the grid and for the tests)."""
    for ax, ay, az, ar, _ in a.spheres:
        for bx, by, bz, br, _ in b.spheres:
            dx, dy, dz = ax - bx, ay - by, az - bz
            if math.sqrt(dx * dx + dy * dy + dz * dz) < (ar + br) * spacing:
                return True
    return False


# ----------------------------------------------------------------------------
# Collision detection
# ----------------------------------------------------------------------------
CELL_MARGIN = 1e-5  # > float32 rounding error (about 3e-7) of the distance test


class CollisionGrid:
    """Spatial hash for the droplet overlap test.

    Two footprints collide when some sphere of one is closer to some sphere
    of the other than (r1 + r2) * spacing.  For two round droplets that is the
    original  distance < (r1 + r2) * spacing.

    Every footprint has an `extent`: the farthest its spheres reach from the
    droplet's sample point, radii scaled by spacing.  Two droplets can only
    collide when their sample points are closer than extent_a + extent_b.

    Cells are sized from `max_extent` (an upper bound of any footprint's
    extent; default max_radius * spacing, i.e. round droplets only) exactly
    like the old grid, cell = 2 * max_extent / reach, reach = ceil(spacing),
    enlarged by CELL_MARGIN because mathutils.Vector stores float32.

    A query does not assume that bound.  It looks
    ceil((extent + largest extent stored so far) / cell) cells in every
    direction, so a long droplet, even one longer than `max_extent` allowed
    for, is still compared with every neighbour it could touch.  Round droplets give
    the same 3x3x3 (reach 1) search as before.  Candidates are visited in cell
    order, then insertion order: deterministic.
    """

    def __init__(self, max_radius, spacing, max_extent=None):
        self.spacing = spacing
        base = max_radius * spacing
        self.extent_bound = base if max_extent is None else max(base, max_extent)
        self.max_dist = 2.0 * self.extent_bound
        # spacing == 0 can never collide (distance < 0 is impossible)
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
        """Add a round droplet (legacy interface)."""
        self.add_footprint(sphere_footprint(pos, r))

    def collides(self, pos, r):
        """Test a round droplet (legacy interface)."""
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
                            continue  # sample points too far apart to touch
                        for ax, ay, az, ar, _ in spheres:
                            for bx, by, bz, br, _ in qs:
                                sx, sy, sz = ax - bx, ay - by, az - bz
                                if math.sqrt(sx * sx + sy * sy + sz * sz) < \
                                        (ar + br) * spacing:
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


def place_droplets(sample, rng, p, grid, stats, shape=None):
    """Generator: yield (position, normal, radius) of each accepted droplet.

    With `shape(pos, n, r, rng) -> Footprint` the collision test uses each
    droplet's own footprint and the generator yields (position, normal,
    radius, footprint) instead.  Without it every droplet is a sphere, as
    before.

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


def generate_droplets(bm, sample, rng, p, stats):
    """Place droplets with shape-aware collision and build them into `bm`.

    The footprint is made from the behaviour the droplet will really get
    (AUTO already resolved) and its orientation is reused by the geometry.
    """
    grid = CollisionGrid(p.max_radius, p.spacing, footprint_bound(p))

    def shape(pos, n, r, rng_):
        return make_footprint(pos, n, r, p, rng_)

    for pos, n, r, fp in place_droplets(sample, rng, p, grid, stats, shape):
        if fp.basis is not None:
            t, b = fp.basis
        else:
            t, b = flow_basis(n, rng, p.streak_jitter)
        build_droplet(bm, pos, t, b, n, r, p, rng, behaviour=fp.behaviour)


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
        stats = PlacementStats(p.count)

        sample = surface_sampler_fn(context, p, rng)

        bm = bmesh.new()
        generate_droplets(bm, sample, rng, p, stats)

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
        box.prop(p, "behaviour_mode")
        if p.behaviour_mode == 'AUTO':
            box.prop(p, "auto_slope_threshold")
        box.prop(p, "height")
        box.prop(p, "embed")
        box.prop(p, "streak")
        box.prop(p, "streak_jitter")
        box.prop(p, "segments")

        layout.prop(p, "spacing")
        layout.operator("droplets.generate", icon='MATFLUID')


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
classes = (DropletProps, DROPLETS_OT_generate, DROPLETS_OT_apply_material,
           DROPLETS_PT_panel, DROPLETS_PT_material)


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
