bl_info = {
    "name": "Droplet Generator",
    "author": "AVU",
    "version": (1, 0, 0),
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
from bpy.props import (BoolProperty, FloatProperty, IntProperty,
                       PointerProperty)
from mathutils import Matrix, Quaternion, Vector

MATERIAL_NAME = "Droplet_Water"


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
        name="Height", default=0.6, min=0.1, max=1.5,
        description="Droplet height relative to its radius (1 = full sphere)")
    embed: FloatProperty(
        name="Embed", default=0.5, min=0.0, max=1.0,
        description="How deep the droplet sinks into the surface")
    spacing: FloatProperty(
        name="Spacing", default=0.9, min=0.0, max=1.5,
        description="Overlap control. 1 = touching, below 1 = overlap allowed")
    streak: FloatProperty(
        name="Streak", default=1.0, min=1.0, max=4.0,
        description="Stretch bigger droplets downward, as if running (1 = off)")
    streak_jitter: FloatProperty(
        name="Streak Jitter", default=0.3, min=0.0, max=3.14,
        description="Random rotation of the streak direction (radians)")
    segments: IntProperty(name="Segments", default=16, min=6, max=64)
    plane_size: FloatProperty(
        name="Plane Size", default=2.0, min=0.01, unit='LENGTH',
        description="Area used when no mesh is selected")
    add_material: BoolProperty(name="Water Material", default=True)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def get_water_material():
    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat:
        return mat
    mat = bpy.data.materials.new(MATERIAL_NAME)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        def setv(names, value):
            for n in names:
                if n in bsdf.inputs:
                    bsdf.inputs[n].default_value = value
                    return
        setv(["Base Color"], (1, 1, 1, 1))
        setv(["Roughness"], 0.0)
        setv(["IOR"], 1.333)
        setv(["Transmission Weight", "Transmission"], 1.0)  # 4.x / 3.x
        setv(["Specular IOR Level", "Specular"], 0.5)
    return mat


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
            cum = list(itertools.accumulate(t.area for t in tris))
            mw = obj.matrix_world
            nmat = mw.to_3x3().inverted_safe().transposed()
            verts = me.vertices
            for t in rng.choices(tris, cum_weights=cum, k=n):
                a, b, c = (verts[i].co for i in t.vertices)
                r1, r2 = rng.random(), rng.random()
                if r1 + r2 > 1.0:
                    r1, r2 = 1.0 - r1, 1.0 - r2
                p = a + r1 * (b - a) + r2 * (c - a)
                nrm = (nmat @ t.normal).normalized()
                out.append((mw @ p, nrm))
        finally:
            ev.to_mesh_clear()
    else:
        half = props.plane_size / 2.0
        up = Vector((0, 0, 1))
        for _ in range(n):
            out.append((Vector((rng.uniform(-half, half),
                                rng.uniform(-half, half), 0.0)), up))
    return out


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
        candidates = surface_candidates(context, p, rng, p.count * 8)
        if not candidates:
            self.report({'ERROR'}, "Could not sample the surface")
            return {'CANCELLED'}

        cell = p.max_radius * 2.0
        grid = {}

        def key(v):
            return (int(v.x // cell), int(v.y // cell), int(v.z // cell))

        def collides(pos, r):
            kx, ky, kz = key(pos)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for q, rq in grid.get((kx + dx, ky + dy, kz + dz), ()):
                            if (pos - q).length < (r + rq) * p.spacing:
                                return True
            return False

        bm = bmesh.new()
        placed = 0
        for pos, n in candidates:
            if placed >= p.count:
                break
            r = p.min_radius + (p.max_radius - p.min_radius) * \
                rng.random() ** p.size_bias
            if collides(pos, r):
                continue
            grid.setdefault(key(pos), []).append((pos, r))

            t, b = flow_basis(n, rng, p.streak_jitter)
            rot = Matrix((t, b, n)).transposed().to_4x4()

            size_factor = r / p.max_radius
            stretch = 1.0 + (p.streak - 1.0) * rng.random() * size_factor
            sx, sy, sz = r * stretch, r, r * p.height
            scale = Matrix.Diagonal((sx, sy, sz, 1.0))
            center = pos + n * (sz * (1.0 - p.embed))
            m = Matrix.Translation(center) @ rot @ scale

            bmesh.ops.create_uvsphere(
                bm, u_segments=p.segments, v_segments=max(4, p.segments // 2),
                radius=1.0, matrix=m)
            placed += 1

        for f in bm.faces:
            f.smooth = True

        me = bpy.data.meshes.new("Droplets")
        bm.to_mesh(me)
        bm.free()

        obj = bpy.data.objects.new("Droplets", me)
        context.collection.objects.link(obj)
        if p.add_material:
            me.materials.append(get_water_material())

        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj

        self.report({'INFO'}, f"Created {placed} droplets")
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
        box.prop(p, "height")
        box.prop(p, "embed")
        box.prop(p, "streak")
        box.prop(p, "streak_jitter")
        box.prop(p, "segments")

        layout.prop(p, "spacing")
        layout.prop(p, "add_material")
        layout.operator("droplets.generate", icon='MATFLUID')


# ----------------------------------------------------------------------------
classes = (DropletProps, DROPLETS_OT_generate, DROPLETS_PT_panel)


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
