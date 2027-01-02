"""10 iconic one-click procedural Magic FX presets (pure Geometry Nodes + Python)."""

import math
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

from ..core import anim_utils as au
from ..core import gn_utils as gu
from ..core import motion_tokens as mt


# ---------------------------------------------------------------------------
# 1. Bubbles on Path — real-time flowing merged bubbles along a 3D curve
# ---------------------------------------------------------------------------

def _build_bubbles_gn(name="SM_GN_BubblesOnPath"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="bubbles_on_path", reuse=True)
    if g_in is None:
        return ng
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Count", "INPUT", "NodeSocketInt", default=110, min_val=10, max_val=600)
    gu.add_socket(ng, "Bubble Size", "INPUT", "NodeSocketFloat", default=0.19, min_val=0.03, max_val=1.0)
    gu.add_socket(ng, "Spread", "INPUT", "NodeSocketFloat", default=0.22, min_val=0.0, max_val=1.5)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=0.22, min_val=0.0, max_val=2.0)
    gu.add_socket(ng, "Merge Smooth", "INPUT", "NodeSocketFloat", default=0.0, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    # Animated flow along curve via Index / Count + Time * Speed (wrapped 0..1)
    time_node = gu.add_node(ng, "GeometryNodeInputSceneTime", (-820, -260))
    mul_spd = gu.add_node(ng, "ShaderNodeMath", (-620, -260), operation="MULTIPLY")
    gu.link(ng, time_node, "Seconds", mul_spd, 0)
    gu.link(ng, g_in, "Speed", mul_spd, 1)

    idx_node = gu.add_node(ng, "GeometryNodeInputIndex", (-820, -60))
    cnt_f = gu.add_node(ng, "ShaderNodeMath", (-660, -100), operation="MAXIMUM")
    gu.link(ng, g_in, "Count", cnt_f, 0)
    gu.set_input(cnt_f, 1, 1.0)
    idx_norm = gu.add_node(ng, "ShaderNodeMath", (-520, -80), operation="DIVIDE")
    gu.link(ng, idx_node, "Index", idx_norm, 0)
    gu.link(ng, cnt_f, "Value", idx_norm, 1)

    add_t = gu.add_node(ng, "ShaderNodeMath", (-380, -140), operation="ADD")
    gu.link(ng, idx_norm, "Value", add_t, 0)
    gu.link(ng, mul_spd, "Value", add_t, 1)
    wrap = gu.add_node(ng, "ShaderNodeMath", (-240, -140), operation="WRAP")
    gu.set_input(wrap, 1, 0.0)
    gu.set_input(wrap, 2, 1.0)
    gu.link(ng, add_t, "Value", wrap, 0)

    # Use 4D noise so animated W flows smoothly along the curve
    noise = gu.add_node(ng, "ShaderNodeTexNoise", (-420, -340), noise_dimensions="4D")
    gu.set_input(noise, "Scale", 3.5)
    gu.set_input(noise, "Detail", 2.0)
    gu.link(ng, wrap, "Value", noise, "W")
    sub_half = gu.add_node(ng, "ShaderNodeVectorMath", (-220, -340), operation="SUBTRACT")
    gu.set_input(sub_half, 1, (0.5, 0.5, 0.5))
    gu.link(ng, noise, "Color", sub_half, 0)
    scale_spread = gu.add_node(ng, "ShaderNodeVectorMath", (-40, -340), operation="SCALE")
    gu.link(ng, sub_half, "Vector", scale_spread, "Vector")
    gu.link(ng, g_in, "Spread", scale_spread, "Scale")

    # Also build a sleek thin dark curve wire
    prof_circle = gu.add_node(ng, "GeometryNodeCurvePrimitiveCircle", (-340, 340), mode="RADIUS")
    gu.set_input(prof_circle, "Resolution", 8)
    gu.set_input(prof_circle, "Radius", 0.015)
    wire = gu.add_node(ng, "GeometryNodeCurveToMesh", (-120, 320))
    gu.link(ng, g_in, "Geometry", wire, "Curve")
    gu.link(ng, prof_circle, "Curve", wire, "Profile Curve")
    wire_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (100, 320))
    gu.link(ng, wire, "Mesh", wire_mat, "Geometry")
    gu.set_input(wire_mat, "Material", gu.get_rail_material())

    # Convert curve to points & slide points smoothly along curve using Sample Curve!
    c2p = gu.add_node(ng, "GeometryNodeCurveToPoints", (-360, 120), mode="COUNT")
    gu.link(ng, g_in, "Geometry", c2p, "Curve")
    gu.link(ng, g_in, "Count", c2p, "Count")

    sample_c = gu.add_node(ng, "GeometryNodeSampleCurve", (-180, 120), mode="FACTOR")
    gu.link(ng, g_in, "Geometry", sample_c, "Curves")
    gu.link(ng, wrap, "Value", sample_c, "Factor")

    rand_off_x = gu.add_node(ng, "FunctionNodeRandomValue", (-420, 20), data_type="FLOAT_VECTOR")
    gu.set_input(rand_off_x, "Min", (-1.0, -1.0, -1.0), "VECTOR")
    gu.set_input(rand_off_x, "Max", (1.0, 1.0, 1.0), "VECTOR")
    gu.set_input(rand_off_x, "Seed", 42)
    off_scale = gu.add_node(ng, "ShaderNodeVectorMath", (-200, 20), operation="SCALE")
    gu.link(ng, rand_off_x, "Value", off_scale, "Vector", from_type="VECTOR", to_type="VECTOR")
    gu.link(ng, g_in, "Spread", off_scale, "Scale")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (-20, 100))
    gu.link(ng, c2p, "Points", set_pos, "Geometry")
    gu.link(ng, sample_c, "Position", set_pos, "Position")
    add_off = gu.add_node(ng, "ShaderNodeVectorMath", (-10, -120), operation="ADD")
    gu.link(ng, off_scale, "Vector", add_off, 0)
    gu.link(ng, scale_spread, "Vector", add_off, 1)
    gu.link(ng, add_off, "Vector", set_pos, "Offset")

    # Varied bubble radii (clustered look like reference!)
    rand_rad = gu.add_node(ng, "FunctionNodeRandomValue", (-220, -520), data_type="FLOAT")
    gu.set_input(rand_rad, "Min", 0.35, "VALUE")
    gu.set_input(rand_rad, "Max", 1.45, "VALUE")
    gu.set_input(rand_rad, "Seed", 7)
    mul_rad = gu.add_node(ng, "ShaderNodeMath", (-20, -520), operation="MULTIPLY")
    gu.link(ng, rand_rad, "Value", mul_rad, 0, from_type="VALUE")
    gu.link(ng, g_in, "Bubble Size", mul_rad, 1)

    # Pulse gently as bubbles travel
    sin_pulse = gu.add_node(ng, "ShaderNodeMath", (-120, -240), operation="MULTIPLY")
    gu.link(ng, wrap, "Value", sin_pulse, 0)
    gu.set_input(sin_pulse, 1, math.tau)
    sin_n = gu.add_node(ng, "ShaderNodeMath", (20, -240), operation="SINE")
    gu.link(ng, sin_pulse, "Value", sin_n, 0)
    pulse_map = gu.add_node(ng, "ShaderNodeMapRange", (140, -240))
    gu.set_input(pulse_map, "From Min", -1.0, "VALUE")
    gu.set_input(pulse_map, "From Max", 1.0, "VALUE")
    gu.set_input(pulse_map, "To Min", 0.65, "VALUE")
    gu.set_input(pulse_map, "To Max", 1.25, "VALUE")
    gu.link(ng, sin_n, "Value", pulse_map, "Value")
    final_rad = gu.add_node(ng, "ShaderNodeMath", (240, -400), operation="MULTIPLY")
    gu.link(ng, mul_rad, "Value", final_rad, 0)
    gu.link(ng, pulse_map, "Result", final_rad, 1)

    ico = gu.add_node(ng, "GeometryNodeMeshIcoSphere", (-20, -680))
    gu.set_input(ico, "Radius", 1.0)
    gu.set_input(ico, "Subdivisions", 3)

    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (280, 60))
    gu.link(ng, set_pos, "Geometry", inst, "Points")
    gu.link(ng, ico, "Mesh", inst, "Instance")
    gu.link(ng, final_rad, "Value", inst, "Scale")

    realize = gu.add_node(ng, "GeometryNodeRealizeInstances", (440, 60))
    gu.link(ng, inst, "Instances", realize, "Geometry")

    # Optional smooth merge (switch when Merge Smooth > 0.05)
    m2v = gu.add_node(ng, "GeometryNodeMeshToVolume", (440, -140), resolution_mode="VOXEL_SIZE")
    gu.set_input(m2v, "Voxel Size", 0.055)
    gu.set_input(m2v, "Interior Band Width", 0.14)
    gu.link(ng, realize, "Geometry", m2v, "Mesh")
    v2m = gu.add_node(ng, "GeometryNodeVolumeToMesh", (600, -140), resolution_mode="VOXEL_SIZE")
    gu.set_input(v2m, "Voxel Size", 0.055)
    gu.set_input(v2m, "Threshold", 0.12)
    gu.link(ng, m2v, "Volume", v2m, "Volume")

    cmp_merge = gu.add_node(ng, "FunctionNodeCompare", (460, -320), data_type="FLOAT", operation="GREATER_THAN")
    gu.link(ng, g_in, "Merge Smooth", cmp_merge, "A")
    gu.set_input(cmp_merge, "B", 0.05)

    sw = gu.add_node(ng, "GeometryNodeSwitch", (620, 40), input_type="GEOMETRY")
    gu.link(ng, cmp_merge, "Result", sw, "Switch")
    gu.link(ng, realize, "Geometry", sw, "False")
    gu.link(ng, v2m, "Mesh", sw, "True")

    smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (720, 40))
    gu.link(ng, sw, "Output", smooth, 0)
    gu.set_input(smooth, "Shade Smooth", True)

    set_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (840, 40))
    gu.link(ng, smooth, 0, set_mat, "Geometry")
    gu.set_input(set_mat, "Material", gu.get_pearl_material())

    join = gu.add_node(ng, "GeometryNodeJoinGeometry", (980, 120))
    gu.link(ng, set_mat, "Geometry", join, "Geometry")
    gu.link(ng, wire_mat, "Geometry", join, "Geometry")
    gu.link(ng, join, "Geometry", g_out, "Geometry")
    return ng


def _create_spiral_bubble_curve(context, center, scale=1.0):
    col = gu.ensure_collection(context)
    curve_data = bpy.data.curves.new(f"{gu.FX_PREFIX}BubbleCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 28
    spline = curve_data.splines.new("BEZIER")
    turns = 2.2
    count = 11
    spline.bezier_points.add(count - 1)
    for i in range(count):
        t = i / (count - 1)
        ang = t * math.tau * turns
        rad = (1.55 - 0.15 * t) * scale
        z = (t - 0.5) * 4.2 * scale
        co = center + Vector((math.cos(ang) * rad, math.sin(ang) * rad * 0.65, z))
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(f"{gu.FX_PREFIX}BubblesOnPath", curve_data)
    col.objects.link(obj)
    return obj


def _remove_unowned_fx_by_id(fx_id):
    """Remove only unowned helpers of fx_id (never touches FX belonging to other objects)."""
    from ..core.scene import ownership

    candidate_data = []
    candidate_ng = []
    for o in [
        o for o in bpy.data.objects
        if o.get(gu.FX_TAG) == fx_id and not o.get(gu.FX_OWNER_TAG) and ownership.is_local(o)
    ]:
        for mod in list(getattr(o, "modifiers", ())):
            if mod.type == "NODES" and mod.node_group:
                candidate_ng.append(mod.node_group.name)
        if o.data is not None and (o.data.get(ownership.DATA_TAG) or o.data.get(ownership.UID_TAG)):
            candidate_data.append((type(o.data), o.data.name))
        bpy.data.objects.remove(o, do_unlink=True)
    for cls, name in candidate_data:
        pool = bpy.data.meshes if cls is bpy.types.Mesh else (bpy.data.curves if cls is bpy.types.Curve else None)
        if pool is not None:
            db = pool.get(name)
            if db is not None:
                tag = ownership.DATA_TAG if db.get(ownership.DATA_TAG) else ownership.UID_TAG
                ownership.safe_remove_datablock(pool, db, required_tag=tag)
    for gname in candidate_ng:
        ng = bpy.data.node_groups.get(gname)
        if ng is not None:
            ownership.safe_remove_datablock(bpy.data.node_groups, ng, required_tag=ownership.GN_ID_TAG)
    gu.invalidate_fx_cache()


def _run_bubbles_on_path(context, selected, props):
    from ..core.scene import ownership

    # Use selected user curve if present; rebuild only this owner's / selected helper's spiral (never delete others!)
    curve = next((o for o in selected if o.type == "CURVE" and not o.name.startswith(gu.FX_PREFIX)), None)
    if curve is None:
        owner = next((o for o in selected if o.type == "MESH" and not o.name.startswith(gu.FX_PREFIX)), None)
        if owner is None:
            # Re-clicking / Re-apply with generated Bubble Stream selected -> resolve owner or replace self
            for o in selected:
                if o.get(gu.FX_TAG) == "bubbles_on_path":
                    owner_name = o.get(gu.FX_OWNER_TAG)
                    if owner_name:
                        owner = bpy.data.objects.get(owner_name)
                    break
        center = context.scene.cursor.location.copy()
        if owner:
            center = au.get_world_bbox_info(owner)[0]
            _remove_fx_for_owner("bubbles_on_path", owner.name)
        else:
            _remove_unowned_fx_by_id("bubbles_on_path")
        uid = ownership.new_uid()
        curve = _create_spiral_bubble_curve(context, center, scale=props.intensity)
        ownership.stamp(curve, uid, system_id="bubbles_on_path", role="helper")
        ownership.mark_owned_data(curve.data, uid, system_id="bubbles_on_path")
        curve[gu.FX_TAG] = "bubbles_on_path"
        if owner:
            curve[gu.FX_OWNER_TAG] = owner.name

    ng = _build_bubbles_gn()
    mod = gu.attach_gn_modifier(curve, f"{gu.FX_MOD_PREFIX}BubblesOnPath", ng, "bubbles_on_path")
    gu.set_mod_input(mod, "Bubble Size", 0.17 * props.intensity)
    gu.set_mod_input(mod, "Spread", 0.24 * props.intensity)
    gu.set_mod_input(mod, "Speed", 0.25)
    gu.set_mod_input(mod, "Merge Smooth", 0.0)
    return [curve], "Generated Bubble Stream"


# ---------------------------------------------------------------------------
# 2. Slideshow B — Dynamic diagonal product slideshow conveyor
# ---------------------------------------------------------------------------

def _create_slide_rail(context, center, half):
    col = gu.ensure_collection(context)
    curve_data = bpy.data.curves.new(f"{gu.FX_PREFIX}SlideRail", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.025
    curve_data.bevel_resolution = 4
    spline = curve_data.splines.new("POLY")
    spline.points.add(1)
    p0, p1 = center - half, center + half
    spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
    spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)
    rail = bpy.data.objects.new(f"{gu.FX_PREFIX}SlideRail", curve_data)
    rail.data.materials.append(gu.get_rail_material())
    rail[gu.FX_TAG] = "slideshow_b"
    col.objects.link(rail)
    return rail


def _run_slideshow_b(context, selected, props):
    # Clicking again (rail or any product selected) rebuilds instead of stacking.
    old = {o[gu.SLIDE_TAG][0] for o in selected if gu.SLIDE_TAG in o}
    picked = [o for o in selected if gu.SLIDE_TAG not in o and not o.name.startswith(gu.FX_PREFIX)
              and not au.is_sm_rig(o)]
    for rail_name in old:
        picked += gu.remove_slideshow(rail_name, context)
    context.view_layer.update()

    objs = []
    for o in picked:
        parent = o.parent
        while parent is not None and parent not in picked:
            parent = parent.parent
        if parent is None and o not in objs and any(m.type == "MESH" for m in (o, *o.children_recursive)):
            objs.append(o)
    if not objs:
        return [], "Select product object(s) first."

    boxes = []
    for o in objs:
        pts = [m.matrix_world @ Vector(c) for m in (o, *o.children_recursive)
               if m.type == "MESH" for c in m.bound_box]
        boxes.append((Vector([min(p[k] for p in pts) for k in range(3)]),
                      Vector([max(p[k] for p in pts) for k in range(3)])))
    # Distance between stations: wide enough that the leaving and arriving products never touch
    gap = max(2.0, max(max(hi - lo) for lo, hi in boxes) * 1.8) * max(0.8, props.intensity)
    slope = math.radians(20.0)
    tilt = Matrix.Rotation(slope, 3, "Y")
    along = tilt @ Vector((1.0, 0.0, 0.0))
    lo, hi = boxes[0]
    hero = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + gap * 1.3 * math.sin(slope)))

    rail = _create_slide_rail(context, hero - tilt @ Vector((0.0, 0.0, 0.025)), along * gap * 1.3)
    rail[gu.SLIDE_TAG] = [rail.name, "-1"]

    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    step = max(mt.sec_to_frames(1.5, context.scene), scaled_dur * 2)
    move = 0.45  # share of each step spent travelling; the rest is a still hold
    count = max(2, len(objs))

    def ease(t):
        t = min(1.0, max(0.0, t))
        return t * t * t * (t * (t * 6 - 15) + 10)

    for idx, (obj, (lo, hi)) in enumerate(zip(objs, boxes)):
        obj[gu.SLIDE_TAG] = [rail.name, str(idx)]
        pivot = obj.matrix_world.translation - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        target = au.get_target_for_animation(obj, context, use_rig=True, stack_layer=False)
        au.clear_object_animation(target)
        au.restore_rest_state(target)
        au.ensure_euler_mode(target)
        rest_scale = au.get_rest_state(target)[2]

        for i in range(count * step + 1):
            q = (i / step - idx) % count
            if q <= 1:
                pos = ease((q - (1 - move)) / move)                 # hold, then leave
            elif q >= count - move:
                pos = ease((q - (count - move)) / move) - 1         # arrive
            else:
                pos = 1.0                                           # off stage
            size = max(0.001, 1 - ease((abs(pos) - 0.5) / 0.5))
            # Scaled about the base, so the product always rests on the rail
            au.insert_key(target, "location", hero + along * (gap * pos) + (tilt @ pivot) * size, base + i)
            au.insert_key(target, "rotation_euler", Euler((0.0, slope, 0.0), "XYZ"), base + i)
            au.insert_key(target, "scale", rest_scale * size, base + i)

        au.set_all_curves_interpolation(target, "LINEAR", data_paths={"location", "rotation_euler", "scale"})
        au.add_cycles_modifier(target, "REPEAT")
        au.tag_sm_action(target)
        target[au.PRESET_TAG] = "slideshow_b"

    context.scene.frame_end = max(context.scene.frame_end, base + count * step - 1)
    return objs, f"Created Slideshow B ({len(objs)} item{'s' if len(objs) > 1 else ''})"


# ---------------------------------------------------------------------------
# 3. Good Shapekeys — Proximity + Voronoi organic bump transition across mesh
# ---------------------------------------------------------------------------

def _build_good_shapekeys_gn(effector, name="SM_GN_GoodShapekeys"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="good_shapekeys")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Radius", "INPUT", "NodeSocketFloat", default=1.45, min_val=0.1, max_val=8.0)
    gu.add_socket(ng, "Bump Height", "INPUT", "NodeSocketFloat", default=0.22, min_val=-1.0, max_val=1.5)
    gu.add_socket(ng, "Bump Scale", "INPUT", "NodeSocketFloat", default=4.8, min_val=0.5, max_val=20.0)
    gu.add_socket(ng, "Noise Warp", "INPUT", "NodeSocketFloat", default=0.35, min_val=0.0, max_val=2.0)
    gu.add_socket(ng, "Subdiv Level", "INPUT", "NodeSocketInt", default=4, min_val=0, max_val=5)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    sub = gu.add_node(ng, "GeometryNodeSubdivisionSurface", (-580, 120))
    gu.link(ng, g_in, "Geometry", sub, "Mesh")
    gu.link(ng, g_in, "Subdiv Level", sub, "Level")
    gu.set_input(sub, "Edge Crease", 1.0)

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-620, -140))
    nrm = gu.add_node(ng, "GeometryNodeInputNormal", (-420, -400))

    obj_info = gu.add_node(ng, "GeometryNodeObjectInfo", (-620, -320), transform_space="RELATIVE")
    gu.set_input(obj_info, "Object", effector)

    dist = gu.add_node(ng, "ShaderNodeVectorMath", (-400, -140), operation="DISTANCE")
    gu.link(ng, pos, "Position", dist, 0)
    gu.link(ng, obj_info, "Location", dist, 1)

    # Organic noise warp on the proximity boundary
    noise = gu.add_node(ng, "ShaderNodeTexNoise", (-420, 40))
    gu.set_input(noise, "Scale", 2.2)
    gu.set_input(noise, "Detail", 3.0)
    gu.link(ng, pos, "Position", noise, "Vector")
    warp_mul = gu.add_node(ng, "ShaderNodeMath", (-240, 20), operation="MULTIPLY")
    gu.link(ng, noise, 0, warp_mul, 0)
    gu.link(ng, g_in, "Noise Warp", warp_mul, 1)
    d_warp = gu.add_node(ng, "ShaderNodeMath", (-220, -140), operation="ADD")
    gu.link(ng, dist, "Value", d_warp, 0)
    gu.link(ng, warp_mul, "Value", d_warp, 1)

    # Smooth falloff mask (1 inside effector radius -> 0 outside)
    falloff = gu.add_node(ng, "ShaderNodeMapRange", (-40, -140), interpolation_type="SMOOTHERSTEP")
    gu.set_input(falloff, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Radius", falloff, "From Max", to_type="VALUE")
    gu.set_input(falloff, "To Min", 1.0, "VALUE")
    gu.set_input(falloff, "To Max", 0.0, "VALUE")
    gu.link(ng, d_warp, "Value", falloff, "Value")

    # Bold puffy rounded sculptural domes (matches clay cube reference!)
    vor = gu.add_node(ng, "ShaderNodeTexVoronoi", (-220, -340), feature="F1")
    gu.link(ng, pos, "Position", vor, "Vector")
    gu.link(ng, g_in, "Bump Scale", vor, "Scale")
    gu.set_input(vor, "Randomness", 0.06)

    bump_shape = gu.add_node(ng, "ShaderNodeMapRange", (-20, -340), interpolation_type="SMOOTHERSTEP", clamp=True)
    gu.set_input(bump_shape, "From Min", 0.0, "VALUE")
    gu.set_input(bump_shape, "From Max", 0.42, "VALUE")
    gu.set_input(bump_shape, "To Min", 1.0, "VALUE")
    gu.set_input(bump_shape, "To Max", 0.0, "VALUE")
    gu.link(ng, vor, "Distance", bump_shape, "Value")

    # Combine proximity mask * bump dome * height
    m1 = gu.add_node(ng, "ShaderNodeMath", (220, -220), operation="MULTIPLY")
    gu.link(ng, falloff, "Result", m1, 0)
    gu.link(ng, bump_shape, "Result", m1, 1)
    m2 = gu.add_node(ng, "ShaderNodeMath", (300, -220), operation="MULTIPLY")
    gu.link(ng, m1, "Value", m2, 0)
    gu.link(ng, g_in, "Bump Height", m2, 1)

    offset = gu.add_node(ng, "ShaderNodeVectorMath", (460, -220), operation="SCALE")
    gu.link(ng, nrm, "Normal", offset, "Vector")
    gu.link(ng, m2, "Value", offset, "Scale")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (620, 80))
    gu.link(ng, sub, "Mesh", set_pos, "Geometry")
    gu.link(ng, offset, "Vector", set_pos, "Offset")

    smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (780, 80))
    gu.link(ng, set_pos, "Geometry", smooth, 0)
    gu.set_input(smooth, "Shade Smooth", True)
    gu.link(ng, smooth, 0, g_out, "Geometry")
    return ng


def _remove_fx_for_owner(fx_id, owner_name):
    from ..core.scene import ownership

    candidate_data = []
    candidate_ng = []
    for o in [o for o in bpy.data.objects if o.get(gu.FX_TAG) == fx_id and o.get(gu.FX_OWNER_TAG) == owner_name and ownership.is_local(o)]:
        for mod in list(getattr(o, "modifiers", ())):
            if mod.type == "NODES" and mod.node_group:
                candidate_ng.append(mod.node_group.name)
        if o.data is not None and (o.data.get(ownership.DATA_TAG) or o.data.get(ownership.UID_TAG)):
            candidate_data.append((type(o.data), o.data.name))
        bpy.data.objects.remove(o, do_unlink=True)
    for cls, name in candidate_data:
        pool = bpy.data.meshes if cls is bpy.types.Mesh else (bpy.data.curves if cls is bpy.types.Curve else None)
        if pool is not None:
            db = pool.get(name)
            if db is not None:
                tag = ownership.DATA_TAG if db.get(ownership.DATA_TAG) else ownership.UID_TAG
                ownership.safe_remove_datablock(pool, db, required_tag=tag)
    for gname in candidate_ng:
        ng = bpy.data.node_groups.get(gname)
        if ng is not None:
            ownership.safe_remove_datablock(bpy.data.node_groups, ng, required_tag=ownership.GN_ID_TAG)
    gu.invalidate_fx_cache()


def _remove_fx_by_id(fx_id):
    for o in [o for o in bpy.data.objects if o.get(gu.FX_TAG) == fx_id and o.name.startswith(gu.FX_PREFIX)]:
        bpy.data.objects.remove(o, do_unlink=True)


def _resolve_owner_meshes(selected, fx_id):
    """Resolve user mesh targets, or fall back to owner if user selected the generated FX object."""
    meshes = [o for o in selected if o.type == "MESH" and not o.name.startswith(gu.FX_PREFIX)]
    if meshes:
        return meshes
    owners = []
    for o in selected:
        if o.get(gu.FX_TAG) == fx_id and o.get(gu.FX_OWNER_TAG):
            owner = bpy.data.objects.get(o[gu.FX_OWNER_TAG])
            if owner and owner.type == "MESH" and owner not in owners:
                owners.append(owner)
    return owners


def _run_good_shapekeys(context, selected, props):
    meshes = _resolve_owner_meshes(selected, "good_shapekeys")
    if not meshes:
        return [], "Select a mesh object (cube, bottle, etc.) for Proximity Bumps."

    col = gu.ensure_collection(context)
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    dur = max(mt.sec_to_frames(1.5, context.scene), scaled_dur * 2)

    for obj in meshes:
        _remove_fx_for_owner("good_shapekeys", obj.name)
        center, size, _, max_dim = au.get_world_bbox_info(obj)
        eff = bpy.data.objects.new(f"{gu.FX_PREFIX}ShapeEffector_{obj.name}", None)
        eff.empty_display_type = "SPHERE"
        eff.empty_display_size = max_dim * 0.45
        eff[gu.FX_TAG] = "good_shapekeys"
        eff[gu.FX_OWNER_TAG] = obj.name
        col.objects.link(eff)

        p0 = center + Vector((-max_dim * 0.9, -max_dim * 0.6, max_dim * 0.6))
        p1 = center + Vector((max_dim * 0.9, max_dim * 0.4, -max_dim * 0.6))
        au.insert_key(eff, "location", p0, base)
        au.insert_key(eff, "location", p1, base + round(dur * 0.5))
        au.insert_key(eff, "location", p0, base + dur)
        au.set_all_curves_interpolation(eff, "BEZIER", "EASE_IN_OUT", {"location"})
        au.add_cycles_modifier(eff, "REPEAT", {"location"})

        from ..core.scene import quality

        ng = _build_good_shapekeys_gn(eff)
        mod = gu.attach_gn_modifier(obj, f"{gu.FX_MOD_PREFIX}GoodShapekeys", ng, "good_shapekeys")
        gu.set_mod_input(mod, "Radius", max_dim * 1.15)
        gu.set_mod_input(mod, "Bump Height", max_dim * 0.16 * props.intensity)
        gu.set_mod_input(mod, "Bump Scale", max(2.0, 2.6 / max(0.5, max_dim * 0.5)))
        gu.set_mod_input(mod, "Subdiv Level", quality.clamp_subdiv_level(obj, 5, max_faces=250_000))

    return meshes, f"Applied Good Shapekeys to {len(meshes)} mesh(es)"


# ---------------------------------------------------------------------------
# 4. Auto Animate — Instant organic life for boring objects & collections!
# ---------------------------------------------------------------------------

def _run_auto_animate(context, selected, props):
    objs = [o for o in selected if not au.is_sm_rig(o)]
    if not objs:
        return [], "Select one or more objects first for Auto Animate."

    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    period = max(mt.sec_to_frames(2.0, context.scene), scaled_dur * 3)
    rng = random.Random(props.random_seed + 13)

    animated = 0
    skipped = []
    for idx, obj in enumerate(objs):
        if not props.use_rig and au.has_user_animation(obj):
            skipped.append(obj.name)
            continue
        target = au.get_target_for_animation(obj, context, use_rig=props.use_rig, stack_layer=False)
        au.clear_object_animation(target)
        au.restore_rest_state(target)
        au.ensure_euler_mode(target)
        rest_loc, rest_rot, rest_scale, _ = au.get_rest_state(target)

        sz = au.get_effective_size(obj)
        phase = rng.uniform(0.0, math.tau)
        speed_mult = rng.choice([1, 1, 2])
        amp_z = sz * rng.uniform(0.12, 0.28) * props.intensity
        amp_x = sz * rng.uniform(0.04, 0.12) * props.intensity
        tilt_x = math.radians(rng.uniform(4.0, 14.0) * props.intensity)
        tilt_y = math.radians(rng.uniform(4.0, 14.0) * props.intensity)
        spin_z = math.radians(rng.uniform(6.0, 22.0) * props.intensity)

        for i in range(period + 1):
            t = i / period
            ang = t * math.tau * speed_mult + phase
            f = base + i
            pos = rest_loc + Vector((
                math.cos(ang * 0.5 + phase) * amp_x if speed_mult == 2 else math.cos(ang + phase) * amp_x,
                0.0,
                math.sin(ang) * amp_z,
            ))
            rot = Euler((
                rest_rot.x + math.sin(ang + 0.7) * tilt_x,
                rest_rot.y + math.cos(ang * 1.0) * tilt_y,
                rest_rot.z + math.sin(ang * 0.5 + phase) * spin_z if speed_mult == 2 else rest_rot.z + math.sin(ang + 1.2) * spin_z,
            ), "XYZ")
            au.insert_key(target, "location", pos, f)
            au.insert_key(target, "rotation_euler", rot, f)

        au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "rotation_euler"}, preserve_custom_handles=False)
        au.add_cycles_modifier(target, "REPEAT", {"location", "rotation_euler"})
        au.tag_sm_action(target)
        target[au.PRESET_TAG] = "auto_animate"
        animated += 1

    if animated == 0:
        return [], "Selected object(s) have user keyframes. Enable Keep Original to animate non-destructively."
    msg = f"Auto-Animated {animated} object(s)!"
    if skipped:
        msg += f" (Skipped user-keyed: {', '.join(skipped)})"
    return objs, msg


# ---------------------------------------------------------------------------
# 5. Gear Platform — Beveled rotating star/gear display wheel with products
# ---------------------------------------------------------------------------

def _create_gear_mesh(name, outer_r, depth, arms=6):
    """Chamfered six-arm wheel in the XZ plane (faces Front view), one flat tip straight up."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    ring = []
    for i in range(arms * 2):
        ang = i / (arms * 2) * math.tau + math.pi / 6
        if i % 2 == 0:
            for a in (ang - math.radians(14), ang + math.radians(14)):
                ring.append(bm.verts.new((math.cos(a) * outer_r, 0.0, math.sin(a) * outer_r)))
        else:
            ring.append(bm.verts.new((math.cos(ang) * outer_r * 0.44, 0.0, math.sin(ang) * outer_r * 0.44)))
    ret = bmesh.ops.extrude_face_region(bm, geom=[bm.faces.new(ring)])
    top = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0.0, depth, 0.0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, -depth * 0.5, 0.0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=outer_r * 0.025, segments=2, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gu.get_gear_material())
    return bpy.data.objects.new(name, mesh)


def _run_gear_platform(context, selected, props):
    # Clicking again (with the wheel or a display copy selected) rebuilds instead of stacking.
    old = {o[gu.GEAR_TAG] for o in selected if gu.GEAR_TAG in o}
    picked = [o for o in selected if gu.GEAR_TAG not in o]
    for gear_name in old:
        picked += gu.remove_gear(gear_name)
    context.view_layer.update()

    roots = []
    for o in picked:
        parent = o.parent
        while parent is not None and parent not in picked:
            parent = parent.parent
        family = [o, *o.children_recursive]
        if parent is None and o not in roots and any(m.type == "MESH" for m in family):
            roots.append(o)
    roots = roots[:6]

    def bounds(root):
        pts = [m.matrix_world @ Vector(c) for m in (root, *root.children_recursive)
               if m.type == "MESH" for c in m.bound_box]
        return (Vector([min(p[k] for p in pts) for k in range(3)]),
                Vector([max(p[k] for p in pts) for k in range(3)]))

    boxes = [bounds(o) for o in roots]
    sizes = [hi - lo for lo, hi in boxes] or [Vector((1.0, 1.0, 1.0))]
    size = max(max(s) for s in sizes)
    height = max(s.z for s in sizes)
    outer_r = max(1.5, size * 2.0) * max(0.8, props.intensity)
    tip = outer_r * math.cos(math.radians(14))

    if boxes:
        lo, hi = boxes[0]
        # High enough that the product hanging at the bottom never dips under the original floor
        center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + tip + height * 1.1))
    else:
        center = context.scene.cursor.location.copy()

    col = gu.ensure_collection(context)
    gear = _create_gear_mesh(f"{gu.FX_PREFIX}GearPlatform", outer_r, max(0.6, max(s.y for s in sizes) * 1.1))
    gear.location = center
    gear[gu.FX_TAG] = "gear_platform"
    gear[gu.GEAR_TAG] = gear.name
    col.objects.link(gear)

    # Display copies stand on the arm tips; the originals are only hidden.
    for slot in range(6 if roots else 0):
        root, (lo, hi) = roots[slot % len(roots)], boxes[slot % len(roots)]
        family = [root, *root.children_recursive]
        copies = {o: o.copy() for o in family}
        for src, dup in copies.items():
            dup.animation_data_clear()
            dup.constraints.clear()
            dup[gu.GEAR_TAG] = gear.name
            col.objects.link(dup)
            if src is not root:
                dup.parent = copies[src.parent]
                dup.matrix_parent_inverse = src.matrix_parent_inverse.copy()  # assigning parent resets it

        theta = math.pi / 2 + slot * math.tau / 6
        pivot_from_base = root.matrix_world.translation - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        pose = root.matrix_world.copy()
        pose.translation = pivot_from_base
        top = copies[root]
        top.parent = gear
        top.matrix_parent_inverse.identity()
        top.matrix_basis = (
            Matrix.Translation((math.cos(theta) * tip, 0.0, math.sin(theta) * tip))
            @ Matrix.Rotation(math.pi / 2 - theta, 4, "Y")
            @ pose
        )

    for index, root in enumerate(roots):
        for o in (root, *root.children_recursive):
            o[gu.HIDDEN_TAG] = [gear.name, str(index), str(int(o.hide_viewport)), str(int(o.hide_render))]
            o.hide_viewport = o.hide_render = True

    # Indexed turntable: hold the hero upright, then ease exactly one arm (60 degrees) to the next.
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    step = max(mt.sec_to_frames(1.5, context.scene), scaled_dur * 2)
    turn = round(step * 0.45)
    for i in range(6 * step + 1):
        n, f = divmod(i, step)
        t = max(0.0, (f - (step - turn)) / turn)
        eased = t * t * t * (t * (t * 6 - 15) + 10)
        au.insert_key(gear, "rotation_euler", Euler((0.0, (n + eased) * math.tau / 6, 0.0), "XYZ"), base + i)
    au.set_all_curves_interpolation(gear, "LINEAR", data_paths={"rotation_euler"})
    au.add_cycles_modifier(gear, "REPEAT_OFFSET", {"rotation_euler"})
    context.scene.frame_end = max(context.scene.frame_end, base + 6 * step - 1)

    return [gear], "Created Gear Platform (originals hidden; Clear the wheel to restore them)"


# ---------------------------------------------------------------------------
# 6. Projector — Flowing dot columns projecting hero product's silhouette!
# ---------------------------------------------------------------------------

def _build_projector_gn(hero_obj, name="SM_GN_Projector"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="projector")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Width", "INPUT", "NodeSocketFloat", default=6.0, min_val=1.0, max_val=20.0)
    gu.add_socket(ng, "Height", "INPUT", "NodeSocketFloat", default=6.0, min_val=1.0, max_val=20.0)
    gu.add_socket(ng, "Columns", "INPUT", "NodeSocketInt", default=18, min_val=4, max_val=60)
    gu.add_socket(ng, "Rows", "INPUT", "NodeSocketInt", default=28, min_val=6, max_val=80)
    gu.add_socket(ng, "Dot Size", "INPUT", "NodeSocketFloat", default=0.14, min_val=0.02, max_val=0.6)
    gu.add_socket(ng, "Halo Radius", "INPUT", "NodeSocketFloat", default=1.25, min_val=0.2, max_val=5.0)
    gu.add_socket(ng, "Flow Speed", "INPUT", "NodeSocketFloat", default=0.8, min_val=0.0, max_val=4.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    grid = gu.add_node(ng, "GeometryNodeMeshGrid", (-620, 120))
    gu.link(ng, g_in, "Width", grid, "Size X")
    gu.link(ng, g_in, "Height", grid, "Size Y")
    gu.link(ng, g_in, "Columns", grid, "Vertices X")
    gu.link(ng, g_in, "Rows", grid, "Vertices Y")

    # Rotate upright facing -Y camera
    rot_grid = gu.add_node(ng, "GeometryNodeTransform", (-440, 120))
    gu.link(ng, grid, "Mesh", rot_grid, "Geometry")
    gu.set_input(rot_grid, "Rotation", (math.pi * 0.5, 0.0, 0.0))

    # Animated flowing wave vertical offset using Scene Time
    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-440, -140))
    sep = gu.add_node(ng, "ShaderNodeSeparateXYZ", (-260, -140))
    gu.link(ng, pos, "Position", sep, "Vector")
    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-440, -320))
    mul_t = gu.add_node(ng, "ShaderNodeMath", (-260, -320), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", mul_t, 0)
    gu.link(ng, g_in, "Flow Speed", mul_t, 1)

    wave_in = gu.add_node(ng, "ShaderNodeMath", (-100, -180), operation="ADD")
    gu.link(ng, sep, "Z", wave_in, 0)
    gu.link(ng, mul_t, "Value", wave_in, 1)
    sin_wave = gu.add_node(ng, "ShaderNodeMath", (60, -180), operation="SINE")
    gu.link(ng, wave_in, "Value", sin_wave, 0)

    # Sample proximity to hero product!
    obj_info = gu.add_node(ng, "GeometryNodeObjectInfo", (-440, -500), transform_space="RELATIVE")
    gu.set_input(obj_info, "Object", hero_obj)
    prox = gu.add_node(ng, "GeometryNodeProximity", (-200, -500), target_element="FACES")
    gu.link(ng, obj_info, "Geometry", prox, "Geometry")

    prox_map = gu.add_node(ng, "ShaderNodeMapRange", (20, -480), interpolation_type="SMOOTHSTEP")
    gu.set_input(prox_map, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Halo Radius", prox_map, "From Max", to_type="VALUE")
    gu.set_input(prox_map, "To Min", 1.85, "VALUE")
    gu.set_input(prox_map, "To Max", 0.52, "VALUE")
    gu.link(ng, prox, "Distance", prox_map, "Value")

    # Combine proximity relief with subtle animated ripple
    wave_scale = gu.add_node(ng, "ShaderNodeMapRange", (200, -180))
    gu.set_input(wave_scale, "From Min", -1.0, "VALUE")
    gu.set_input(wave_scale, "From Max", 1.0, "VALUE")
    gu.set_input(wave_scale, "To Min", 0.72, "VALUE")
    gu.set_input(wave_scale, "To Max", 1.18, "VALUE")
    gu.link(ng, sin_wave, "Value", wave_scale, "Value")

    sc_mul = gu.add_node(ng, "ShaderNodeMath", (340, -300), operation="MULTIPLY")
    gu.link(ng, prox_map, "Result", sc_mul, 0)
    gu.link(ng, wave_scale, "Result", sc_mul, 1)
    dot_final = gu.add_node(ng, "ShaderNodeMath", (480, -300), operation="MULTIPLY")
    gu.link(ng, sc_mul, "Value", dot_final, 0)
    gu.link(ng, g_in, "Dot Size", dot_final, 1)

    # Push dots gracefully forward around product silhouette
    push_map = gu.add_node(ng, "ShaderNodeMapRange", (200, -480))
    gu.set_input(push_map, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Halo Radius", push_map, "From Max", to_type="VALUE")
    gu.set_input(push_map, "To Min", -0.65, "VALUE")
    gu.set_input(push_map, "To Max", 0.0, "VALUE")
    gu.link(ng, prox, "Distance", push_map, "Value")
    comb_off = gu.add_node(ng, "ShaderNodeCombineXYZ", (360, -480))
    gu.link(ng, push_map, "Result", comb_off, "Y")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (480, 60))
    gu.link(ng, rot_grid, "Geometry", set_pos, "Geometry")
    gu.link(ng, comb_off, "Vector", set_pos, "Offset")

    ico = gu.add_node(ng, "GeometryNodeMeshIcoSphere", (260, -640))
    gu.set_input(ico, "Radius", 1.0)
    gu.set_input(ico, "Subdivisions", 2)
    ico_smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (440, -640))
    gu.link(ng, ico, "Mesh", ico_smooth, 0)
    gu.set_input(ico_smooth, "Shade Smooth", True)

    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (640, 60))
    gu.link(ng, set_pos, "Geometry", inst, "Points")
    gu.link(ng, ico_smooth, 0, inst, "Instance")
    gu.link(ng, dot_final, "Value", inst, "Scale")

    set_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (780, 60))
    gu.link(ng, inst, "Instances", set_mat, "Geometry")
    gu.set_input(set_mat, "Material", gu.get_pearl_material())
    gu.link(ng, set_mat, "Geometry", g_out, "Geometry")
    return ng


def _run_projector(context, selected, props):
    heroes = _resolve_owner_meshes(selected, "projector")
    hero = heroes[0] if heroes else None
    if hero is None:
        return [], "Select your hero product mesh first for Dot Wall."

    from ..core.scene import ownership

    _remove_fx_for_owner("projector", hero.name)
    col = gu.ensure_collection(context)
    center, _, _, max_dim = au.get_world_bbox_info(hero)
    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}ProjectorGrid")
    ownership.mark_owned_data(mesh, uid, system_id="projector")
    proj = bpy.data.objects.new(f"{gu.FX_PREFIX}Projector_{hero.name}", mesh)
    ownership.stamp(proj, uid, system_id="projector", role="helper")
    proj.location = center + Vector((0.0, max_dim * 0.42, 0.0))
    proj[gu.FX_TAG] = "projector"
    proj[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(proj)

    ng = _build_projector_gn(hero)
    mod = gu.attach_gn_modifier(proj, f"{gu.FX_MOD_PREFIX}Projector", ng, "projector")
    gu.set_mod_input(mod, "Width", max(4.0, max_dim * 3.8) * props.intensity)
    gu.set_mod_input(mod, "Height", max(4.0, max_dim * 3.4) * props.intensity)
    gu.set_mod_input(mod, "Dot Size", max(0.08, max_dim * 0.07))
    gu.set_mod_input(mod, "Halo Radius", max(0.8, max_dim * 0.85))
    return [proj], f"Created live Dot Wall silhouette for {hero.name}!"


# ---------------------------------------------------------------------------
# 7. Ice Off — Frosted fractured ice shell that cracks & explodes off object!
# ---------------------------------------------------------------------------

def _build_ice_off_gn(name="SM_GN_IceOff"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="ice_off")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Break Progress", "INPUT", "NodeSocketFloat", default=0.0, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Blast Force", "INPUT", "NodeSocketFloat", default=2.2, min_val=0.0, max_val=8.0)
    gu.add_socket(ng, "Thickness", "INPUT", "NodeSocketFloat", default=0.08, min_val=0.01, max_val=0.4)
    gu.add_socket(ng, "Shell Offset", "INPUT", "NodeSocketFloat", default=0.05, min_val=0.0, max_val=0.5)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    # Initial slight inflation so ice sits cleanly outside hero product
    nrm_init = gu.add_node(ng, "GeometryNodeInputNormal", (-780, -140))
    inflate_v = gu.add_node(ng, "ShaderNodeVectorMath", (-600, -140), operation="SCALE")
    gu.link(ng, nrm_init, "Normal", inflate_v, "Vector")
    gu.link(ng, g_in, "Shell Offset", inflate_v, "Scale")
    inflate = gu.add_node(ng, "GeometryNodeSetPosition", (-440, 80))
    gu.link(ng, g_in, "Geometry", inflate, "Geometry")
    gu.link(ng, inflate_v, "Vector", inflate, "Offset")

    # Split mesh into individual chunky shard polygons
    split = gu.add_node(ng, "GeometryNodeSplitEdges", (-280, 80))
    gu.link(ng, inflate, "Geometry", split, "Mesh")

    # Organic per-shard threshold timing so shards crack off unevenly!
    rand_delay = gu.add_node(ng, "FunctionNodeRandomValue", (-420, -320), data_type="FLOAT")
    gu.set_input(rand_delay, "Min", 0.0, "VALUE")
    gu.set_input(rand_delay, "Max", 0.45, "VALUE")
    gu.set_input(rand_delay, "Seed", 19)

    sub_delay = gu.add_node(ng, "ShaderNodeMath", (-240, -320), operation="SUBTRACT")
    gu.link(ng, g_in, "Break Progress", sub_delay, 0)
    gu.link(ng, rand_delay, "Value", sub_delay, 1, from_type="VALUE")
    clamp_t = gu.add_node(ng, "ShaderNodeMapRange", (-80, -320), interpolation_type="SMOOTHSTEP")
    gu.set_input(clamp_t, "From Min", 0.0, "VALUE")
    gu.set_input(clamp_t, "From Max", 0.62, "VALUE")
    gu.set_input(clamp_t, "To Min", 0.0, "VALUE")
    gu.set_input(clamp_t, "To Max", 1.0, "VALUE")
    gu.link(ng, sub_delay, "Value", clamp_t, "Value")

    # Evaluate direction & shatter timing on FACE domain so every shard stays a rigid solid crystal!
    nrm = gu.add_node(ng, "GeometryNodeInputNormal", (-240, -520))
    rand_dir = gu.add_node(ng, "FunctionNodeRandomValue", (-240, -680), data_type="FLOAT_VECTOR")
    gu.set_input(rand_dir, "Min", (-0.55, -0.55, -0.25), "VECTOR")
    gu.set_input(rand_dir, "Max", (0.55, 0.55, 0.65), "VECTOR")
    gu.set_input(rand_dir, "Seed", 88)
    add_dir = gu.add_node(ng, "ShaderNodeVectorMath", (-60, -540), operation="ADD")
    gu.link(ng, nrm, "Normal", add_dir, 0)
    gu.link(ng, rand_dir, "Value", add_dir, 1, from_type="VECTOR", to_type="VECTOR")

    force_mul = gu.add_node(ng, "ShaderNodeMath", (100, -340), operation="MULTIPLY")
    gu.link(ng, clamp_t, "Result", force_mul, 0)
    gu.link(ng, g_in, "Blast Force", force_mul, 1)

    off_vec = gu.add_node(ng, "ShaderNodeVectorMath", (240, -480), operation="SCALE")
    gu.link(ng, add_dir, "Vector", off_vec, "Vector")
    gu.link(ng, force_mul, "Value", off_vec, "Scale")

    face_off = gu.add_node(ng, "GeometryNodeFieldOnDomain", (380, -480), domain="FACE", data_type="FLOAT_VECTOR")
    gu.link(ng, off_vec, "Vector", face_off, "Value")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (-60, 80))
    gu.link(ng, split, "Mesh", set_pos, "Geometry")
    gu.link(ng, face_off, "Value", set_pos, "Offset")

    # Shrink shards cleanly to vanish as they fly away
    sc_map = gu.add_node(ng, "ShaderNodeMapRange", (260, -240), clamp=True)
    gu.set_input(sc_map, "From Min", 0.25, "VALUE")
    gu.set_input(sc_map, "From Max", 1.0, "VALUE")
    gu.set_input(sc_map, "To Min", 1.0, "VALUE")
    gu.set_input(sc_map, "To Max", 0.01, "VALUE")
    gu.link(ng, clamp_t, "Result", sc_map, "Value")

    sc_el = gu.add_node(ng, "GeometryNodeScaleElements", (140, 80), domain="FACE")
    gu.link(ng, set_pos, "Geometry", sc_el, "Geometry")
    gu.link(ng, sc_map, "Result", sc_el, "Scale")

    # Extrude AFTER blasting/scaling so every shard stays a solid chunky 3D crystal!
    ext = gu.add_node(ng, "GeometryNodeExtrudeMesh", (380, 80), mode="FACES")
    gu.link(ng, sc_el, "Geometry", ext, "Mesh")
    gu.link(ng, g_in, "Thickness", ext, "Offset Scale")
    gu.set_input(ext, "Individual", True)

    set_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (620, 80))
    gu.link(ng, ext, "Mesh", set_mat, "Geometry")
    gu.set_input(set_mat, "Material", gu.get_ice_material())
    gu.link(ng, set_mat, "Geometry", g_out, "Geometry")
    return ng


def _run_ice_off(context, selected, props):
    meshes = _resolve_owner_meshes(selected, "ice_off")
    if not meshes:
        return [], "Select your product mesh first for Ice Shatter."

    col = gu.ensure_collection(context)
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    dur = max(mt.sec_to_frames(1.25, context.scene), scaled_dur * 2)
    created = []

    for obj in meshes:
        _remove_fx_for_owner("ice_off", obj.name)
        shell = obj.copy()
        shell.data = obj.data.copy()
        shell.name = f"{gu.FX_PREFIX}IceShell_{obj.name}"
        shell[gu.FX_TAG] = "ice_off"
        shell[gu.FX_OWNER_TAG] = obj.name
        shell.data.materials.clear()
        shell.data.materials.append(gu.get_ice_material())
        col.objects.link(shell)

        # Parent to hero so moving product moves ice shell too
        shell.parent = obj
        shell.matrix_parent_inverse = obj.matrix_world.inverted()
        shell.matrix_world = obj.matrix_world.copy()

        # Quick remesh so ice chunks look chunky & crystalline even on low-poly meshes
        remesh = shell.modifiers.new("SM_RemeshIce", type="REMESH")
        remesh.mode = "VOXEL"
        remesh.voxel_size = max(0.08, au.get_effective_size(obj) * 0.14)

        ng = _build_ice_off_gn()
        mod = gu.attach_gn_modifier(shell, f"{gu.FX_MOD_PREFIX}IceOff", ng, "ice_off")
        gu.set_mod_input(mod, "Blast Force", max(1.2, au.get_effective_size(obj) * 1.4) * props.intensity)

        # Animate crack-and-shatter reveal!
        gu.keyframe_mod_input(mod, shell, "Break Progress", 0.0, base)
        gu.keyframe_mod_input(mod, shell, "Break Progress", 1.0, base + dur)
        au.set_all_curves_interpolation(shell, "CUBIC", "EASE_IN_OUT")
        created.append(shell)

    return created, f"Added Ice Shatter shell to {len(created)} object(s)!"


# ---------------------------------------------------------------------------
# 8. The Tornado — Procedural swirling vortex funnel + orbiting slices!
# ---------------------------------------------------------------------------

def _build_tornado_gn(name="SM_GN_Tornado"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="the_tornado")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Twist", "INPUT", "NodeSocketFloat", default=3.2, min_val=0.0, max_val=10.0)
    gu.add_socket(ng, "Spin Speed", "INPUT", "NodeSocketFloat", default=2.4, min_val=0.0, max_val=10.0)
    gu.add_socket(ng, "Roughness", "INPUT", "NodeSocketFloat", default=0.32, min_val=0.0, max_val=1.5)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-680, 120))
    sep = gu.add_node(ng, "ShaderNodeSeparateXYZ", (-500, 120))
    gu.link(ng, pos, "Position", sep, "Vector")
    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-680, -240))

    # Height taper (narrow bottom -> wide swirling top funnel!)
    taper = gu.add_node(ng, "ShaderNodeMapRange", (-320, 220))
    gu.set_input(taper, "From Min", -2.0, "VALUE")
    gu.set_input(taper, "From Max", 2.0, "VALUE")
    gu.set_input(taper, "To Min", 0.22, "VALUE")
    gu.set_input(taper, "To Max", 1.55, "VALUE")
    gu.link(ng, sep, "Z", taper, "Value")

    # Swirling twist angle = Z * Twist + Time * Spin Speed
    z_twist = gu.add_node(ng, "ShaderNodeMath", (-320, -40), operation="MULTIPLY")
    gu.link(ng, sep, "Z", z_twist, 0)
    gu.link(ng, g_in, "Twist", z_twist, 1)
    t_spin = gu.add_node(ng, "ShaderNodeMath", (-320, -220), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_spin, 0)
    gu.link(ng, g_in, "Spin Speed", t_spin, 1)
    ang = gu.add_node(ng, "ShaderNodeMath", (-160, -120), operation="ADD")
    gu.link(ng, z_twist, "Value", ang, 0)
    gu.link(ng, t_spin, "Value", ang, 1)

    cos_a = gu.add_node(ng, "ShaderNodeMath", (0, -40), operation="COSINE")
    sin_a = gu.add_node(ng, "ShaderNodeMath", (0, -180), operation="SINE")
    gu.link(ng, ang, "Value", cos_a, 0)
    gu.link(ng, ang, "Value", sin_a, 0)

    # Rotate & taper X, Y around Z
    x_c = gu.add_node(ng, "ShaderNodeMath", (160, 80), operation="MULTIPLY")
    y_s = gu.add_node(ng, "ShaderNodeMath", (160, -40), operation="MULTIPLY")
    gu.link(ng, sep, "X", x_c, 0)
    gu.link(ng, cos_a, "Value", x_c, 1)
    gu.link(ng, sep, "Y", y_s, 0)
    gu.link(ng, sin_a, "Value", y_s, 1)
    nx = gu.add_node(ng, "ShaderNodeMath", (300, 20), operation="SUBTRACT")
    gu.link(ng, x_c, "Value", nx, 0)
    gu.link(ng, y_s, "Value", nx, 1)

    x_s = gu.add_node(ng, "ShaderNodeMath", (160, -180), operation="MULTIPLY")
    y_c = gu.add_node(ng, "ShaderNodeMath", (160, -300), operation="MULTIPLY")
    gu.link(ng, sep, "X", x_s, 0)
    gu.link(ng, sin_a, "Value", x_s, 1)
    gu.link(ng, sep, "Y", y_c, 0)
    gu.link(ng, cos_a, "Value", y_c, 1)
    ny = gu.add_node(ng, "ShaderNodeMath", (300, -240), operation="ADD")
    gu.link(ng, x_s, "Value", ny, 0)
    gu.link(ng, y_c, "Value", ny, 1)

    nx_t = gu.add_node(ng, "ShaderNodeMath", (440, 80), operation="MULTIPLY")
    ny_t = gu.add_node(ng, "ShaderNodeMath", (440, -120), operation="MULTIPLY")
    gu.link(ng, nx, "Value", nx_t, 0)
    gu.link(ng, taper, "Result", nx_t, 1)
    gu.link(ng, ny, "Value", ny_t, 0)
    gu.link(ng, taper, "Result", ny_t, 1)

    comb_pos = gu.add_node(ng, "ShaderNodeCombineXYZ", (580, 0))
    gu.link(ng, nx_t, "Value", comb_pos, "X")
    gu.link(ng, ny_t, "Value", comb_pos, "Y")
    gu.link(ng, sep, "Z", comb_pos, "Z")

    # Swirling ribbon noise displacement
    noise = gu.add_node(ng, "ShaderNodeTexNoise", (240, -480), noise_dimensions="4D")
    gu.set_input(noise, "Scale", 2.4)
    gu.set_input(noise, "Detail", 4.0)
    gu.link(ng, comb_pos, "Vector", noise, "Vector")
    gu.link(ng, t_spin, "Value", noise, "W")

    n_sub = gu.add_node(ng, "ShaderNodeMath", (420, -480), operation="SUBTRACT")
    gu.link(ng, noise, 0, n_sub, 0)
    gu.set_input(n_sub, 1, 0.5)
    n_mul = gu.add_node(ng, "ShaderNodeMath", (560, -480), operation="MULTIPLY")
    gu.link(ng, n_sub, "Value", n_mul, 0)
    gu.link(ng, g_in, "Roughness", n_mul, 1)

    nrm = gu.add_node(ng, "GeometryNodeInputNormal", (420, -640))
    n_off = gu.add_node(ng, "ShaderNodeVectorMath", (680, -520), operation="SCALE")
    gu.link(ng, nrm, "Normal", n_off, "Vector")
    gu.link(ng, n_mul, "Value", n_off, "Scale")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (760, 80))
    gu.link(ng, g_in, "Geometry", set_pos, "Geometry")
    gu.link(ng, comb_pos, "Vector", set_pos, "Position")
    gu.link(ng, n_off, "Vector", set_pos, "Offset")

    smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (900, 80))
    gu.link(ng, set_pos, "Geometry", smooth, 0)
    gu.set_input(smooth, "Shade Smooth", True)

    set_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (1020, 80))
    gu.link(ng, smooth, 0, set_mat, "Geometry")
    gu.set_input(set_mat, "Material", gu.get_tornado_material())
    gu.link(ng, set_mat, "Geometry", g_out, "Geometry")
    return ng


def _run_the_tornado(context, selected, props):
    products = [o for o in selected if o.type == "MESH" and not o.name.startswith(gu.FX_PREFIX)]
    if not products:
        # Re-clicking / Re-apply with the generated Tornado selected -> resolve its owner or replace unowned copy
        for o in selected:
            if o.get(gu.FX_TAG) == "the_tornado" and o.get(gu.FX_OWNER_TAG):
                owner = bpy.data.objects.get(o[gu.FX_OWNER_TAG])
                if owner is not None and owner.type == "MESH":
                    products.append(owner)
    if products:
        for prod in products:
            _remove_fx_for_owner("the_tornado", prod.name)
    else:
        _remove_unowned_fx_by_id("the_tornado")
    col = gu.ensure_collection(context)
    center = context.scene.cursor.location.copy()
    scale = props.intensity
    if products:
        center = sum((au.get_world_bbox_info(o)[0] for o in products), Vector((0, 0, 0))) / len(products)
        scale = max(1.0, max(au.get_effective_size(o) for o in products) * 0.9) * props.intensity

    from ..core.scene import ownership

    # Create high-res open cylinder funnel
    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}TornadoMesh")
    ownership.mark_owned_data(mesh, uid, system_id="the_tornado")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=48, radius1=1.0, radius2=1.0, depth=4.0)
    # Subdivide vertically for silky smooth swirling ribbons
    horiz_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.1]
    bmesh.ops.subdivide_edges(bm, edges=horiz_edges, cuts=28)
    bm.to_mesh(mesh)
    bm.free()

    tornado = bpy.data.objects.new(f"{gu.FX_PREFIX}TheTornado", mesh)
    ownership.stamp(tornado, uid, system_id="the_tornado", role="helper")
    tornado.location = center
    tornado.scale = (scale, scale, scale)
    tornado[gu.FX_TAG] = "the_tornado"
    if products:
        tornado[gu.FX_OWNER_TAG] = products[0].name
    col.objects.link(tornado)

    ng = _build_tornado_gn()
    mod = gu.attach_gn_modifier(tornado, f"{gu.FX_MOD_PREFIX}TheTornado", ng, "the_tornado")
    gu.set_mod_input(mod, "Twist", 3.4)
    gu.set_mod_input(mod, "Spin Speed", 2.8)
    gu.set_mod_input(mod, "Roughness", 0.36)

    # Also swirl any selected products cleanly around the tornado funnel!
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    period = max(mt.sec_to_frames(2.0, context.scene), scaled_dur * 3)
    swirled = 0
    skipped = []
    for idx, prod in enumerate(products):
        if not props.use_rig and au.has_user_animation(prod):
            skipped.append(prod.name)
            continue
        target = au.get_target_for_animation(prod, context, use_rig=props.use_rig, stack_layer=False)
        au.clear_object_animation(target)
        au.ensure_euler_mode(target)
        steps = 20
        phase = (idx / max(1, len(products))) * math.tau
        for i in range(steps + 1):
            t = i / steps
            ang = phase + t * math.tau * 2.0
            rad = (0.65 + 1.15 * t) * scale
            z = (-1.4 + 2.8 * t) * scale
            f = base + round(t * period)
            au.insert_key(target, "location", center + Vector((math.cos(ang) * rad, math.sin(ang) * rad, z)), f)
            au.insert_key(target, "rotation_euler", Euler((ang * 0.4, ang * 0.6, ang), "XYZ"), f)
        au.set_all_curves_interpolation(target, "LINEAR", "AUTO", {"location", "rotation_euler"})
        au.add_cycles_modifier(target, "REPEAT", {"location", "rotation_euler"})
        au.tag_sm_action(target)
        target[au.PRESET_TAG] = "the_tornado"
        swirled += 1

    msg = "Spawned The Tornado" + (f" with {swirled} swirling object(s)!" if swirled else "!")
    if skipped:
        msg += f" (Skipped user-keyed: {', '.join(skipped)})"
    return [tornado], msg


# ---------------------------------------------------------------------------
# 9. MeshGen / Build Reveal v2 — Directional 4D procedural growth + glints!
# ---------------------------------------------------------------------------

def _build_meshgen_gn(effector, name="SM_GN_MeshGen"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="mesh_gen", version=2)
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Edge Band", "INPUT", "NodeSocketFloat", default=0.55, min_val=0.05, max_val=5.0)
    gu.add_socket(ng, "Noise Amp", "INPUT", "NodeSocketFloat", default=0.25, min_val=0.0, max_val=3.0)
    gu.add_socket(ng, "Noise Scale", "INPUT", "NodeSocketFloat", default=2.6, min_val=0.2, max_val=15.0)
    gu.add_socket(ng, "Shimmer Speed", "INPUT", "NodeSocketFloat", default=0.45, min_val=0.0, max_val=4.0)
    gu.add_socket(ng, "Pop Offset", "INPUT", "NodeSocketFloat", default=0.14, min_val=0.0, max_val=5.0)
    gu.add_socket(ng, "Sparkles", "INPUT", "NodeSocketBool", default=True)
    gu.add_socket(ng, "Sparkle Size", "INPUT", "NodeSocketFloat", default=0.03, min_val=0.002, max_val=0.5)
    gu.add_socket(ng, "Sparkle Density", "INPUT", "NodeSocketFloat", default=0.35, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Detail", "INPUT", "NodeSocketInt", default=2, min_val=0, max_val=4)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    sub_in = gu.add_node(ng, "GeometryNodeSubdivideMesh", (-1080, 140))
    gu.link(ng, g_in, "Geometry", sub_in, "Mesh")
    gu.link(ng, g_in, "Detail", sub_in, "Level")

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-900, 140))

    # Arbitrary 3D sweep plane driven by Effector arrow's location AND rotation!
    # signed_dist = dot(pos - eff_loc, rotate((0, 0, 1), eff_rot))
    eff_info = gu.add_node(ng, "GeometryNodeObjectInfo", (-900, -140), transform_space="RELATIVE")
    gu.set_input(eff_info, "Object", effector)

    rel_pos = gu.add_node(ng, "ShaderNodeVectorMath", (-700, 60), operation="SUBTRACT")
    gu.link(ng, pos, "Position", rel_pos, 0)
    gu.link(ng, eff_info, "Location", rel_pos, 1)

    plane_nrm = gu.add_node(ng, "FunctionNodeRotateVector", (-700, -160))
    gu.set_input(plane_nrm, "Vector", (0.0, 0.0, 1.0))
    gu.link(ng, eff_info, "Rotation", plane_nrm, "Rotation")

    signed_d = gu.add_node(ng, "ShaderNodeVectorMath", (-520, 0), operation="DOT_PRODUCT")
    gu.link(ng, rel_pos, "Vector", signed_d, 0)
    gu.link(ng, plane_nrm, "Vector", signed_d, 1)

    # 4D living shimmer noise centered around 0 (so completed geometry is bit-exact!)
    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-900, -380))
    t_mul = gu.add_node(ng, "ShaderNodeMath", (-720, -380), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_mul, 0)
    gu.link(ng, g_in, "Shimmer Speed", t_mul, 1)

    noise = gu.add_node(ng, "ShaderNodeTexNoise", (-540, -340), noise_dimensions="4D")
    gu.link(ng, pos, "Position", noise, "Vector")
    gu.link(ng, t_mul, "Value", noise, "W")
    gu.link(ng, g_in, "Noise Scale", noise, "Scale")
    gu.set_input(noise, "Detail", 3.0)
    gu.set_input(noise, "Roughness", 0.55)

    n_center = gu.add_node(ng, "ShaderNodeMath", (-360, -340), operation="SUBTRACT")
    gu.link(ng, noise, 0, n_center, 0)
    gu.set_input(n_center, 1, 0.5)
    n_mul = gu.add_node(ng, "ShaderNodeMath", (-200, -340), operation="MULTIPLY")
    gu.link(ng, n_center, "Value", n_mul, 0)
    gu.link(ng, g_in, "Noise Amp", n_mul, 1)

    d_noisy = gu.add_node(ng, "ShaderNodeMath", (-180, -40), operation="ADD")
    gu.link(ng, signed_d, "Value", d_noisy, 0)
    gu.link(ng, n_mul, "Value", d_noisy, 1)

    # Delete faces strictly ahead of the sweeping build band
    cmp_del = gu.add_node(ng, "FunctionNodeCompare", (0, -40), data_type="FLOAT", operation="GREATER_THAN")
    gu.link(ng, d_noisy, "Value", cmp_del, "A")
    gu.link(ng, g_in, "Edge Band", cmp_del, "B")

    del_geo = gu.add_node(ng, "GeometryNodeDeleteGeometry", (180, 140), domain="FACE")
    gu.link(ng, sub_in, "Mesh", del_geo, "Geometry")
    gu.link(ng, cmp_del, "Result", del_geo, "Selection")

    # Smoothstep scale grow (1.0 behind plane -> 0.001 at leading lip)
    band_sc = gu.add_node(ng, "ShaderNodeMapRange", (0, -240), interpolation_type="SMOOTHSTEP")
    gu.set_input(band_sc, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Edge Band", band_sc, "From Max", to_type="VALUE")
    gu.set_input(band_sc, "To Min", 1.0, "VALUE")
    gu.set_input(band_sc, "To Max", 0.001, "VALUE")
    gu.link(ng, d_noisy, "Value", band_sc, "Value")

    sc_el = gu.add_node(ng, "GeometryNodeScaleElements", (360, 140), domain="FACE")
    gu.link(ng, del_geo, "Geometry", sc_el, "Geometry")
    gu.link(ng, band_sc, "Result", sc_el, "Scale")

    # Smooth outward tuck-and-lock normal pop (strictly 0 behind plane!)
    nrm = gu.add_node(ng, "GeometryNodeInputNormal", (180, -440))
    inv_sc = gu.add_node(ng, "ShaderNodeMath", (180, -260), operation="SUBTRACT")
    gu.set_input(inv_sc, 0, 1.0)
    gu.link(ng, band_sc, "Result", inv_sc, 1)
    # Quadratic ease so faces seat flush with zero lingering lift
    pop_ease = gu.add_node(ng, "ShaderNodeMath", (340, -260), operation="POWER")
    gu.link(ng, inv_sc, "Value", pop_ease, 0)
    gu.set_input(pop_ease, 1, 1.6)
    pop_m = gu.add_node(ng, "ShaderNodeMath", (500, -300), operation="MULTIPLY")
    gu.link(ng, pop_ease, "Value", pop_m, 0)
    gu.link(ng, g_in, "Pop Offset", pop_m, 1)
    pop_v = gu.add_node(ng, "ShaderNodeVectorMath", (640, -360), operation="SCALE")
    gu.link(ng, nrm, "Normal", pop_v, "Vector")
    gu.link(ng, pop_m, "Value", pop_v, "Scale")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (560, 140))
    gu.link(ng, sc_el, "Geometry", set_pos, "Geometry")
    gu.link(ng, pop_v, "Vector", set_pos, "Offset")

    # Varied, thinned, bell-faded sparkle glints hovering right on the active growth lip!
    band_u = gu.add_node(ng, "ShaderNodeMapRange", (40, -640), clamp=True)
    gu.set_input(band_u, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Edge Band", band_u, "From Max", to_type="VALUE")
    gu.set_input(band_u, "To Min", 0.0, "VALUE")
    gu.set_input(band_u, "To Max", math.pi, "VALUE")
    gu.link(ng, d_noisy, "Value", band_u, "Value")

    in_a = gu.add_node(ng, "FunctionNodeCompare", (200, -560), data_type="FLOAT", operation="GREATER_THAN")
    gu.link(ng, d_noisy, "Value", in_a, "A")
    gu.set_input(in_a, "B", 0.0)
    in_b = gu.add_node(ng, "FunctionNodeCompare", (200, -700), data_type="FLOAT", operation="LESS_THAN")
    gu.link(ng, d_noisy, "Value", in_b, "A")
    gu.link(ng, g_in, "Edge Band", in_b, "B")
    in_band = gu.add_node(ng, "FunctionNodeBooleanMath", (380, -620), operation="AND")
    gu.link(ng, in_a, "Result", in_band, 0)
    gu.link(ng, in_b, "Result", in_band, 1)

    rnd_keep = gu.add_node(ng, "FunctionNodeRandomValue", (200, -860), data_type="FLOAT")
    gu.set_input(rnd_keep, "Min", 0.0)
    gu.set_input(rnd_keep, "Max", 1.0)
    gu.set_input(rnd_keep, "Seed", 17)
    keep_cmp = gu.add_node(ng, "FunctionNodeCompare", (380, -860), data_type="FLOAT", operation="LESS_THAN")
    gu.link(ng, rnd_keep, "Value", keep_cmp, "A")
    gu.link(ng, g_in, "Sparkle Density", keep_cmp, "B")

    sel_spark = gu.add_node(ng, "FunctionNodeBooleanMath", (540, -700), operation="AND")
    gu.link(ng, in_band, "Boolean", sel_spark, 0)
    gu.link(ng, keep_cmp, "Result", sel_spark, 1)

    # Sparkle scale = sin(band_u) * random(0.35..1.45) * Sparkle Size
    glint_env = gu.add_node(ng, "ShaderNodeMath", (220, -1000), operation="SINE")
    gu.link(ng, band_u, "Result", glint_env, 0)
    rnd_sc = gu.add_node(ng, "FunctionNodeRandomValue", (220, -1160), data_type="FLOAT")
    gu.set_input(rnd_sc, "Min", 0.35)
    gu.set_input(rnd_sc, "Max", 1.45)
    gu.set_input(rnd_sc, "Seed", 42)
    sc_m1 = gu.add_node(ng, "ShaderNodeMath", (420, -1040), operation="MULTIPLY")
    gu.link(ng, glint_env, "Value", sc_m1, 0)
    gu.link(ng, rnd_sc, "Value", sc_m1, 1)
    sc_m2 = gu.add_node(ng, "ShaderNodeMath", (580, -1040), operation="MULTIPLY")
    gu.link(ng, sc_m1, "Value", sc_m2, 0)
    gu.link(ng, g_in, "Sparkle Size", sc_m2, 1)

    spark_geo = gu.add_node(ng, "GeometryNodeMeshIcoSphere", (540, -880))
    gu.set_input(spark_geo, "Radius", 1.0)
    gu.set_input(spark_geo, "Subdivisions", 2)
    spark_smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (640, -880))
    gu.link(ng, spark_geo, "Mesh", spark_smooth, 0)
    gu.set_input(spark_smooth, "Shade Smooth", True)
    sparks = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (740, -700))
    gu.link(ng, sub_in, "Mesh", sparks, "Points")
    gu.link(ng, sel_spark, "Boolean", sparks, "Selection")
    gu.link(ng, spark_smooth, 0, sparks, "Instance")
    gu.link(ng, sc_m2, "Value", sparks, "Scale")
    spark_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (920, -700))
    gu.link(ng, sparks, "Instances", spark_mat, "Geometry")
    gu.set_input(spark_mat, "Material", gu.get_sparkle_material())

    sw_sparks = gu.add_node(ng, "GeometryNodeSwitch", (960, -120), input_type="GEOMETRY")
    gu.link(ng, g_in, "Sparkles", sw_sparks, "Switch")
    gu.link(ng, spark_mat, "Geometry", sw_sparks, "True")

    join = gu.add_node(ng, "GeometryNodeJoinGeometry", (1120, 100))
    gu.link(ng, set_pos, "Geometry", join, "Geometry")
    gu.link(ng, sw_sparks, "Output", join, "Geometry")
    gu.link(ng, join, "Geometry", g_out, "Geometry")
    return ng


def _run_mesh_gen(context, selected, props):
    from ..core.scene import ownership, quality

    meshes = _resolve_owner_meshes(selected, "mesh_gen")
    if not meshes:
        return [], "Select a mesh object first for Build Reveal."

    col = gu.ensure_collection(context)
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    dur = max(mt.sec_to_frames(2.2, context.scene), scaled_dur * 2)

    # Sweep direction from Timing -> Direction (rotate arrow Empty so users can also aim it freely!)
    sweep_dir = au.get_direction_vector(getattr(props, "direction", "UP"))
    if sweep_dir.length < 1e-6:
        sweep_dir = Vector((0.0, 0.0, 1.0))
    eff_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(sweep_dir.normalized()).to_euler("XYZ")

    for obj in meshes:
        _remove_fx_for_owner("mesh_gen", obj.name)
        center, size, _, max_dim = au.get_hierarchy_world_bbox_info(obj)
        # Half-extent projected onto sweep axis guarantees 100% hidden at start & 100% solid at end
        half_span = (
            abs(sweep_dir.x) * size.x
            + abs(sweep_dir.y) * size.y
            + abs(sweep_dir.z) * size.z
        ) * 0.5
        edge_band = max(0.15, half_span * 2.0 * 0.24)
        noise_amp = max(0.06, half_span * 2.0 * 0.14) * props.intensity
        margin = edge_band + noise_amp + half_span * 0.18

        uid = ownership.new_uid()
        eff = bpy.data.objects.new(f"{gu.FX_PREFIX}MeshGen_{obj.name}", None)
        ownership.stamp(eff, uid, system_id="mesh_gen", role="helper")
        eff.empty_display_type = "SINGLE_ARROW"
        eff.empty_display_size = max(0.35, max_dim * 0.45)
        eff.rotation_euler = eff_rot
        eff[gu.FX_TAG] = "mesh_gen"
        eff[gu.FX_OWNER_TAG] = obj.name
        col.objects.link(eff)

        p_start = center - sweep_dir * (half_span + margin)
        p_end = center + sweep_dir * (half_span + margin)
        au.insert_key(eff, "location", p_start, base)
        au.insert_key(eff, "location", p_end, base + dur)
        mt.apply_bezier_curve(eff, {"location"}, base, base + dur, "commercial_in_out")

        ng = _build_meshgen_gn(eff)
        mod = gu.attach_gn_modifier(obj, f"{gu.FX_MOD_PREFIX}MeshGen", ng, "mesh_gen")
        gu.set_mod_input(mod, "Edge Band", edge_band)
        gu.set_mod_input(mod, "Noise Amp", noise_amp)
        gu.set_mod_input(mod, "Noise Scale", max(0.8, 3.0 / max(0.5, max_dim * 0.5)))
        gu.set_mod_input(mod, "Shimmer Speed", 0.45)
        gu.set_mod_input(mod, "Pop Offset", max(0.04, max_dim * 0.075))
        gu.set_mod_input(mod, "Sparkle Size", max(0.010, max_dim * 0.015))
        gu.set_mod_input(mod, "Sparkle Density", 0.32)
        gu.set_mod_input(mod, "Detail", quality.clamp_subdiv_level(obj, 3, max_faces=250_000))

    return meshes, f"Applied Build Reveal to {len(meshes)} mesh(es)!"


# ---------------------------------------------------------------------------
# 10. Ripples — Interactive real-time surface ripples tracking your product!
# ---------------------------------------------------------------------------

def _build_ripples_gn(hero_obj, name="SM_GN_Ripples"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="ripples")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Wave Height", "INPUT", "NodeSocketFloat", default=0.14, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Frequency", "INPUT", "NodeSocketFloat", default=9.0, min_val=0.05, max_val=60.0)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=4.2, min_val=0.0, max_val=30.0)
    gu.add_socket(ng, "Falloff", "INPUT", "NodeSocketFloat", default=4.5, min_val=0.5, max_val=10000.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-620, 120))
    hero_info = gu.add_node(ng, "GeometryNodeObjectInfo", (-620, -140), transform_space="RELATIVE")
    gu.set_input(hero_info, "Object", hero_obj)

    prox = gu.add_node(ng, "GeometryNodeProximity", (-400, -140), target_element="FACES")
    gu.link(ng, hero_info, "Geometry", prox, "Geometry")
    gu.link(ng, pos, "Position", prox, "Sample Position")

    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-400, -340))
    mul_t = gu.add_node(ng, "ShaderNodeMath", (-220, -340), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", mul_t, 0)
    gu.link(ng, g_in, "Speed", mul_t, 1)

    mul_f = gu.add_node(ng, "ShaderNodeMath", (-220, -140), operation="MULTIPLY")
    gu.link(ng, prox, "Distance", mul_f, 0)
    gu.link(ng, g_in, "Frequency", mul_f, 1)

    phase = gu.add_node(ng, "ShaderNodeMath", (-40, -200), operation="SUBTRACT")
    gu.link(ng, mul_f, "Value", phase, 0)
    gu.link(ng, mul_t, "Value", phase, 1)

    sin_w = gu.add_node(ng, "ShaderNodeMath", (120, -200), operation="SINE")
    gu.link(ng, phase, "Value", sin_w, 0)

    falloff = gu.add_node(ng, "ShaderNodeMapRange", (-40, -20), interpolation_type="SMOOTHSTEP")
    gu.set_input(falloff, "From Min", 0.0, "VALUE")
    gu.link(ng, g_in, "Falloff", falloff, "From Max", to_type="VALUE")
    gu.set_input(falloff, "To Min", 1.0, "VALUE")
    gu.set_input(falloff, "To Max", 0.0, "VALUE")
    gu.link(ng, prox, "Distance", falloff, "Value")

    amp1 = gu.add_node(ng, "ShaderNodeMath", (280, -140), operation="MULTIPLY")
    gu.link(ng, sin_w, "Value", amp1, 0)
    gu.link(ng, falloff, "Result", amp1, 1)
    amp2 = gu.add_node(ng, "ShaderNodeMath", (420, -140), operation="MULTIPLY")
    gu.link(ng, amp1, "Value", amp2, 0)
    gu.link(ng, g_in, "Wave Height", amp2, 1)

    comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (560, -140))
    gu.link(ng, amp2, "Value", comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (700, 80))
    gu.link(ng, g_in, "Geometry", set_pos, "Geometry")
    gu.link(ng, comb, "Vector", set_pos, "Offset")

    smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (840, 80))
    gu.link(ng, set_pos, "Geometry", smooth, 0)
    gu.set_input(smooth, "Shade Smooth", True)
    gu.link(ng, smooth, 0, g_out, "Geometry")
    return ng


def _run_ripples(context, selected, props):
    hero = next((o for o in selected if o.type == "MESH" and not o.name.startswith(gu.FX_PREFIX)), None)
    if hero is None:  # the surface itself is selected after the first click
        owner = next((o.get(gu.FX_OWNER_TAG) for o in selected if o.get(gu.FX_TAG) == "ripples"), None)
        hero = bpy.data.objects.get(owner) if owner else None
    if hero is None:
        return [], "Select your product mesh first for Ripple Floor."

    for o in [o for o in bpy.data.objects
              if o.get(gu.FX_TAG) == "ripples" and o.get(gu.FX_OWNER_TAG) == hero.name]:
        bpy.data.objects.remove(o, do_unlink=True)

    context.view_layer.update()
    col = gu.ensure_collection(context)
    center, size, min_z, max_dim = au.get_world_bbox_info(hero)
    footprint = math.hypot(size.x, size.y) / 2
    reach = max(3.0, max_dim * 2.5)          # how far the rings travel before dying out
    wavelength = max(0.25, max_dim * 0.45)   # ring spacing follows the product's size
    radius = footprint + reach

    # Round disc (no square corners), about 16 vertex rings per wave
    segments, rings = 192, min(400, math.ceil(radius / (wavelength / 16)))
    verts = [(0.0, 0.0, 0.0)]
    for r in range(1, rings + 1):
        d = radius * r / rings
        verts += [(math.cos(a * math.tau / segments) * d, math.sin(a * math.tau / segments) * d, 0.0)
                  for a in range(segments)]
    faces = [(0, 1 + a, 1 + (a + 1) % segments) for a in range(segments)]
    for r in range(rings - 1):
        i, o = 1 + r * segments, 1 + (r + 1) * segments
        faces += [(i + a, o + a, o + (a + 1) % segments, i + (a + 1) % segments) for a in range(segments)]
    from ..core.scene import ownership

    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}RippleSurface")
    ownership.mark_owned_data(mesh, uid, system_id="ripples")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(gu.get_ripple_material())

    surf = bpy.data.objects.new(f"{gu.FX_PREFIX}Ripples_{hero.name}", mesh)
    ownership.stamp(surf, uid, system_id="ripples", role="helper")
    surf.location = Vector((center.x, center.y, min_z))
    surf[gu.FX_TAG] = "ripples"
    surf[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(surf)

    mod = gu.attach_gn_modifier(surf, f"{gu.FX_MOD_PREFIX}Ripples", _build_ripples_gn(hero), "ripples")
    fps = context.scene.render.fps / context.scene.render.fps_base
    gu.set_mod_input(mod, "Wave Height", wavelength * 0.09 * props.intensity)
    gu.set_mod_input(mod, "Frequency", math.tau / wavelength)
    gu.set_mod_input(mod, "Speed", math.tau * fps / 36)  # one ring every 36 frames: loops cleanly
    gu.set_mod_input(mod, "Falloff", reach)

    return [surf], f"Added Ripple Floor tracking {hero.name}!"


# ---------------------------------------------------------------------------
# 11. Easy Grid — Instant animated product grid with wave delay
# ---------------------------------------------------------------------------

def _build_easy_grid_gn(hero_obj, name="SM_GN_EasyGrid"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="easy_grid")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Columns", "INPUT", "NodeSocketInt", default=4, min_val=1, max_val=20)
    gu.add_socket(ng, "Rows", "INPUT", "NodeSocketInt", default=3, min_val=1, max_val=20)
    gu.add_socket(ng, "Spacing X", "INPUT", "NodeSocketFloat", default=2.6, min_val=0.2, max_val=15.0)
    gu.add_socket(ng, "Spacing Y", "INPUT", "NodeSocketFloat", default=2.6, min_val=0.2, max_val=15.0)
    gu.add_socket(ng, "Wave Height", "INPUT", "NodeSocketFloat", default=0.45, min_val=0.0, max_val=5.0)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=2.4, min_val=0.0, max_val=10.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    # Grid width = (Cols - 1) * Spacing X
    c_sub = gu.add_node(ng, "ShaderNodeMath", (-720, 220), operation="SUBTRACT")
    gu.link(ng, g_in, "Columns", c_sub, 0)
    gu.set_input(c_sub, 1, 1.0)
    w_mul = gu.add_node(ng, "ShaderNodeMath", (-560, 220), operation="MULTIPLY")
    gu.link(ng, c_sub, "Value", w_mul, 0)
    gu.link(ng, g_in, "Spacing X", w_mul, 1)

    r_sub = gu.add_node(ng, "ShaderNodeMath", (-720, 40), operation="SUBTRACT")
    gu.link(ng, g_in, "Rows", r_sub, 0)
    gu.set_input(r_sub, 1, 1.0)
    h_mul = gu.add_node(ng, "ShaderNodeMath", (-560, 40), operation="MULTIPLY")
    gu.link(ng, r_sub, "Value", h_mul, 0)
    gu.link(ng, g_in, "Spacing Y", h_mul, 1)

    grid = gu.add_node(ng, "GeometryNodeMeshGrid", (-380, 140))
    gu.link(ng, w_mul, "Value", grid, "Size X")
    gu.link(ng, h_mul, "Value", grid, "Size Y")
    gu.link(ng, g_in, "Columns", grid, "Vertices X")
    gu.link(ng, g_in, "Rows", grid, "Vertices Y")

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-560, -200))
    sep = gu.add_node(ng, "ShaderNodeSeparateXYZ", (-400, -200))
    gu.link(ng, pos, "Position", sep, "Vector")
    diag = gu.add_node(ng, "ShaderNodeMath", (-240, -200), operation="ADD")
    gu.link(ng, sep, "X", diag, 0)
    gu.link(ng, sep, "Y", diag, 1)

    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-400, -380))
    t_mul = gu.add_node(ng, "ShaderNodeMath", (-240, -380), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_mul, 0)
    gu.link(ng, g_in, "Speed", t_mul, 1)

    phase = gu.add_node(ng, "ShaderNodeMath", (-80, -260), operation="SUBTRACT")
    gu.link(ng, diag, "Value", phase, 0)
    gu.link(ng, t_mul, "Value", phase, 1)
    sin_w = gu.add_node(ng, "ShaderNodeMath", (80, -260), operation="SINE")
    gu.link(ng, phase, "Value", sin_w, 0)

    z_mul = gu.add_node(ng, "ShaderNodeMath", (240, -200), operation="MULTIPLY")
    gu.link(ng, sin_w, "Value", z_mul, 0)
    gu.link(ng, g_in, "Wave Height", z_mul, 1)
    comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (380, -200))
    gu.link(ng, z_mul, "Value", comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (200, 140))
    gu.link(ng, grid, "Mesh", set_pos, "Geometry")
    gu.link(ng, comb, "Vector", set_pos, "Offset")

    # Gentle scale pulse synced with wave
    sc_map = gu.add_node(ng, "ShaderNodeMapRange", (240, -380), clamp=True)
    gu.set_input(sc_map, "From Min", -1.0, "VALUE")
    gu.set_input(sc_map, "From Max", 1.0, "VALUE")
    gu.set_input(sc_map, "To Min", 0.86, "VALUE")
    gu.set_input(sc_map, "To Max", 1.12, "VALUE")
    gu.link(ng, sin_w, "Value", sc_map, "Value")

    hero_info = gu.add_node(ng, "GeometryNodeObjectInfo", (200, -560), transform_space="ORIGINAL")
    gu.set_input(hero_info, "Object", hero_obj)
    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (520, 100))
    gu.link(ng, set_pos, "Geometry", inst, "Points")
    gu.link(ng, hero_info, "Geometry", inst, "Instance")
    gu.link(ng, sc_map, "Result", inst, "Scale")
    gu.link(ng, inst, "Instances", g_out, "Geometry")
    return ng


def _run_easy_grid(context, selected, props):
    heroes = _resolve_owner_meshes(selected, "easy_grid")
    hero = heroes[0] if heroes else None
    if hero is None:
        return [], "Select a product mesh first for Product Wave Grid."

    from ..core.scene import ownership

    _remove_fx_for_owner("easy_grid", hero.name)
    col = gu.ensure_collection(context)
    center, size, _, max_dim = au.get_world_bbox_info(hero)
    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}EasyGridMesh")
    ownership.mark_owned_data(mesh, uid, system_id="easy_grid")
    grid_obj = bpy.data.objects.new(f"{gu.FX_PREFIX}EasyGrid_{hero.name}", mesh)
    ownership.stamp(grid_obj, uid, system_id="easy_grid", role="helper")
    grid_obj.location = center
    grid_obj[gu.FX_TAG] = "easy_grid"
    grid_obj[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(grid_obj)

    mod = gu.attach_gn_modifier(grid_obj, f"{gu.FX_MOD_PREFIX}EasyGrid", _build_easy_grid_gn(hero), "easy_grid")
    gu.set_mod_input(mod, "Spacing X", max(1.0, size.x * 1.45) * props.intensity)
    gu.set_mod_input(mod, "Spacing Y", max(1.0, size.y * 1.45) * props.intensity)
    gu.set_mod_input(mod, "Wave Height", max(0.15, max_dim * 0.25) * props.intensity)
    return [grid_obj], f"Created Product Wave Grid from {hero.name}!"


# ---------------------------------------------------------------------------
# 12. Quick Twist — Procedural animated torsional twist reveal/loop
# ---------------------------------------------------------------------------

def _build_quick_twist_gn(name="SM_GN_QuickTwist"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="quick_twist")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Twist Angle", "INPUT", "NodeSocketFloat", default=3.14, min_val=-12.56, max_val=12.56)
    gu.add_socket(ng, "Wave Speed", "INPUT", "NodeSocketFloat", default=2.0, min_val=0.0, max_val=10.0)
    gu.add_socket(ng, "Subdiv Level", "INPUT", "NodeSocketInt", default=2, min_val=0, max_val=4)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    sub = gu.add_node(ng, "GeometryNodeSubdivisionSurface", (-660, 100))
    gu.link(ng, g_in, "Geometry", sub, "Mesh")
    gu.link(ng, g_in, "Subdiv Level", sub, "Level")
    gu.set_input(sub, "Edge Crease", 0.9)

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-660, -140))
    sep = gu.add_node(ng, "ShaderNodeSeparateXYZ", (-480, -140))
    gu.link(ng, pos, "Position", sep, "Vector")
    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-660, -340))
    t_mul = gu.add_node(ng, "ShaderNodeMath", (-480, -340), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_mul, 0)
    gu.link(ng, g_in, "Wave Speed", t_mul, 1)
    sin_t = gu.add_node(ng, "ShaderNodeMath", (-320, -340), operation="SINE")
    gu.link(ng, t_mul, "Value", sin_t, 0)

    ang_mul = gu.add_node(ng, "ShaderNodeMath", (-160, -240), operation="MULTIPLY")
    gu.link(ng, sin_t, "Value", ang_mul, 0)
    gu.link(ng, g_in, "Twist Angle", ang_mul, 1)
    z_ang = gu.add_node(ng, "ShaderNodeMath", (0, -180), operation="MULTIPLY")
    gu.link(ng, sep, "Z", z_ang, 0)
    gu.link(ng, ang_mul, "Value", z_ang, 1)

    cos_a = gu.add_node(ng, "ShaderNodeMath", (160, -100), operation="COSINE")
    sin_a = gu.add_node(ng, "ShaderNodeMath", (160, -240), operation="SINE")
    gu.link(ng, z_ang, "Value", cos_a, 0)
    gu.link(ng, z_ang, "Value", sin_a, 0)

    xc = gu.add_node(ng, "ShaderNodeMath", (320, 40), operation="MULTIPLY")
    ys = gu.add_node(ng, "ShaderNodeMath", (320, -80), operation="MULTIPLY")
    gu.link(ng, sep, "X", xc, 0)
    gu.link(ng, cos_a, "Value", xc, 1)
    gu.link(ng, sep, "Y", ys, 0)
    gu.link(ng, sin_a, "Value", ys, 1)
    nx = gu.add_node(ng, "ShaderNodeMath", (460, -20), operation="SUBTRACT")
    gu.link(ng, xc, "Value", nx, 0)
    gu.link(ng, ys, "Value", nx, 1)

    xs = gu.add_node(ng, "ShaderNodeMath", (320, -200), operation="MULTIPLY")
    yc = gu.add_node(ng, "ShaderNodeMath", (320, -320), operation="MULTIPLY")
    gu.link(ng, sep, "X", xs, 0)
    gu.link(ng, sin_a, "Value", xs, 1)
    gu.link(ng, sep, "Y", yc, 0)
    gu.link(ng, cos_a, "Value", yc, 1)
    ny = gu.add_node(ng, "ShaderNodeMath", (460, -260), operation="ADD")
    gu.link(ng, xs, "Value", ny, 0)
    gu.link(ng, yc, "Value", ny, 1)

    comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (600, -100))
    gu.link(ng, nx, "Value", comb, "X")
    gu.link(ng, ny, "Value", comb, "Y")
    gu.link(ng, sep, "Z", comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (740, 80))
    gu.link(ng, sub, "Mesh", set_pos, "Geometry")
    gu.link(ng, comb, "Vector", set_pos, "Position")
    gu.link(ng, set_pos, "Geometry", g_out, "Geometry")
    return ng


def _run_quick_twist(context, selected, props):
    meshes = _resolve_owner_meshes(selected, "quick_twist")
    if not meshes:
        return [], "Select a mesh object first for Twist Wobble."

    for obj in meshes:
        mod = gu.attach_gn_modifier(obj, f"{gu.FX_MOD_PREFIX}QuickTwist", _build_quick_twist_gn(), "quick_twist")
        gu.set_mod_input(mod, "Twist Angle", 2.4 * props.intensity)
        gu.set_mod_input(mod, "Wave Speed", 2.0)
    return meshes, f"Applied Twist Wobble to {len(meshes)} mesh(es)!"


# ---------------------------------------------------------------------------
# 13. Wave Landscape — Undulating procedural studio terrain backdrop
# ---------------------------------------------------------------------------

def _build_wave_landscape_gn(name="SM_GN_WaveLandscape"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="wave_landscape")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Wave Height", "INPUT", "NodeSocketFloat", default=0.65, min_val=0.0, max_val=4.0)
    gu.add_socket(ng, "Noise Scale", "INPUT", "NodeSocketFloat", default=0.55, min_val=0.05, max_val=4.0)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=0.55, min_val=0.0, max_val=4.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-620, 40))
    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-620, -180))
    t_mul = gu.add_node(ng, "ShaderNodeMath", (-440, -180), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_mul, 0)
    gu.link(ng, g_in, "Speed", t_mul, 1)

    noise = gu.add_node(ng, "ShaderNodeTexNoise", (-240, -40), noise_dimensions="4D")
    gu.link(ng, pos, "Position", noise, "Vector")
    gu.link(ng, t_mul, "Value", noise, "W")
    gu.link(ng, g_in, "Noise Scale", noise, "Scale")
    gu.set_input(noise, "Detail", 3.0)
    gu.set_input(noise, "Roughness", 0.45)

    n_sub = gu.add_node(ng, "ShaderNodeMath", (-40, -40), operation="SUBTRACT")
    gu.link(ng, noise, 0, n_sub, 0)
    gu.set_input(n_sub, 1, 0.5)
    z_mul = gu.add_node(ng, "ShaderNodeMath", (120, -40), operation="MULTIPLY")
    gu.link(ng, n_sub, "Value", z_mul, 0)
    gu.link(ng, g_in, "Wave Height", z_mul, 1)
    comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (280, -40))
    gu.link(ng, z_mul, "Value", comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (440, 80))
    gu.link(ng, g_in, "Geometry", set_pos, "Geometry")
    gu.link(ng, comb, "Vector", set_pos, "Offset")
    smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (600, 80))
    gu.link(ng, set_pos, "Geometry", smooth, 0)
    gu.set_input(smooth, "Shade Smooth", True)
    gu.link(ng, smooth, 0, g_out, "Geometry")
    return ng


def _run_wave_landscape(context, selected, props):
    from ..core.scene import ownership

    hero = next((o for o in selected if o.type == "MESH" and not o.name.startswith(gu.FX_PREFIX)), None)
    if hero is None:
        # Re-clicking / Re-apply with generated Wave Terrain selected -> resolve owner or replace unowned copy
        for o in selected:
            if o.get(gu.FX_TAG) == "wave_landscape" and o.get(gu.FX_OWNER_TAG):
                owner = bpy.data.objects.get(o[gu.FX_OWNER_TAG])
                if owner is not None and owner.type == "MESH":
                    hero = owner
                    break
    if hero:
        center, _, min_z, max_dim = au.get_world_bbox_info(hero)
        size = max(8.0, max_dim * 5.0)
        _remove_fx_for_owner("wave_landscape", hero.name)
    else:
        _remove_unowned_fx_by_id("wave_landscape")
        center = context.scene.cursor.location.copy()
        min_z = center.z
        max_dim = 1.5
        size = 10.0

    col = gu.ensure_collection(context)
    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}WaveLandscapeMesh")
    ownership.mark_owned_data(mesh, uid, system_id="wave_landscape")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=96, y_segments=96, size=size * 0.5)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gu.get_ripple_material())

    land = bpy.data.objects.new(f"{gu.FX_PREFIX}WaveLandscape_{hero.name}" if hero else f"{gu.FX_PREFIX}WaveLandscape", mesh)
    ownership.stamp(land, uid, system_id="wave_landscape", role="helper")
    land.location = Vector((center.x, center.y, min_z - max_dim * 0.12))
    land[gu.FX_TAG] = "wave_landscape"
    if hero:
        land[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(land)

    mod = gu.attach_gn_modifier(land, f"{gu.FX_MOD_PREFIX}WaveLandscape", _build_wave_landscape_gn(), "wave_landscape")
    gu.set_mod_input(mod, "Wave Height", max(0.35, max_dim * 0.55) * props.intensity)
    return [land], "Created animated Wave Landscape!"


# ---------------------------------------------------------------------------
# 14. Unfold — Clean procedural curl/unfold reveal around the bottom edge
# ---------------------------------------------------------------------------

def _build_unfold_gn(name="SM_GN_Unfold"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="unfold")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Progress", "INPUT", "NodeSocketFloat", default=1.0, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Curl Angle", "INPUT", "NodeSocketFloat", default=3.14, min_val=0.2, max_val=9.42)
    gu.add_socket(ng, "Subdiv Level", "INPUT", "NodeSocketInt", default=2, min_val=0, max_val=4)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    sub = gu.add_node(ng, "GeometryNodeSubdivisionSurface", (-680, 100))
    gu.link(ng, g_in, "Geometry", sub, "Mesh")
    gu.link(ng, g_in, "Subdiv Level", sub, "Level")
    gu.set_input(sub, "Edge Crease", 1.0)

    pos = gu.add_node(ng, "GeometryNodeInputPosition", (-680, -140))
    sep = gu.add_node(ng, "ShaderNodeSeparateXYZ", (-500, -140))
    gu.link(ng, pos, "Position", sep, "Vector")

    # Amount of curl remaining = (1 - Progress)
    inv_p = gu.add_node(ng, "ShaderNodeMath", (-500, -320), operation="SUBTRACT")
    gu.set_input(inv_p, 0, 1.0)
    gu.link(ng, g_in, "Progress", inv_p, 1)

    max_ang = gu.add_node(ng, "ShaderNodeMath", (-340, -320), operation="MULTIPLY")
    gu.link(ng, inv_p, "Value", max_ang, 0)
    gu.link(ng, g_in, "Curl Angle", max_ang, 1)

    # Rotate vertices progressively around X based on Z height above origin
    z_ang = gu.add_node(ng, "ShaderNodeMath", (-180, -220), operation="MULTIPLY")
    gu.link(ng, sep, "Z", z_ang, 0)
    gu.link(ng, max_ang, "Value", z_ang, 1)

    cos_a = gu.add_node(ng, "ShaderNodeMath", (-20, -140), operation="COSINE")
    sin_a = gu.add_node(ng, "ShaderNodeMath", (-20, -280), operation="SINE")
    gu.link(ng, z_ang, "Value", cos_a, 0)
    gu.link(ng, z_ang, "Value", sin_a, 0)

    yc = gu.add_node(ng, "ShaderNodeMath", (160, -60), operation="MULTIPLY")
    zs = gu.add_node(ng, "ShaderNodeMath", (160, -180), operation="MULTIPLY")
    gu.link(ng, sep, "Y", yc, 0)
    gu.link(ng, cos_a, "Value", yc, 1)
    gu.link(ng, sep, "Z", zs, 0)
    gu.link(ng, sin_a, "Value", zs, 1)
    ny = gu.add_node(ng, "ShaderNodeMath", (320, -120), operation="SUBTRACT")
    gu.link(ng, yc, "Value", ny, 0)
    gu.link(ng, zs, "Value", ny, 1)

    ys = gu.add_node(ng, "ShaderNodeMath", (160, -300), operation="MULTIPLY")
    zc = gu.add_node(ng, "ShaderNodeMath", (160, -420), operation="MULTIPLY")
    gu.link(ng, sep, "Y", ys, 0)
    gu.link(ng, sin_a, "Value", ys, 1)
    gu.link(ng, sep, "Z", zc, 0)
    gu.link(ng, cos_a, "Value", zc, 1)
    nz = gu.add_node(ng, "ShaderNodeMath", (320, -360), operation="ADD")
    gu.link(ng, ys, "Value", nz, 0)
    gu.link(ng, zc, "Value", nz, 1)

    comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (480, -180))
    gu.link(ng, sep, "X", comb, "X")
    gu.link(ng, ny, "Value", comb, "Y")
    gu.link(ng, nz, "Value", comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (640, 80))
    gu.link(ng, sub, "Mesh", set_pos, "Geometry")
    gu.link(ng, comb, "Vector", set_pos, "Position")
    gu.link(ng, set_pos, "Geometry", g_out, "Geometry")
    return ng


def _run_unfold(context, selected, props):
    meshes = _resolve_owner_meshes(selected, "unfold")
    if not meshes:
        return [], "Select a mesh/card/label object first for Uncurl."

    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    dur = max(mt.sec_to_frames(0.75, context.scene), scaled_dur)
    for obj in meshes:
        mod = gu.attach_gn_modifier(obj, f"{gu.FX_MOD_PREFIX}Unfold", _build_unfold_gn(), "unfold")
        gu.set_mod_input(mod, "Curl Angle", 2.2 * props.intensity)
        path0 = gu.keyframe_mod_input(mod, obj, "Progress", 0.0, base)
        path1 = gu.keyframe_mod_input(mod, obj, "Progress", 1.0, base + dur)
        target_paths = {p for p in (path0, path1) if p}
        if target_paths:
            au.set_all_curves_interpolation(obj, "EXPO", "EASE_OUT", data_paths=target_paths)
    return meshes, f"Applied Uncurl reveal to {len(meshes)} mesh(es)!"


# ---------------------------------------------------------------------------
# 15. Trail Gen — Tapered glowing motion trail sampled along object path
# ---------------------------------------------------------------------------

def _run_trail_gen(context, selected, props):
    heroes = _resolve_owner_meshes(selected, "trail_gen")
    hero = heroes[0] if heroes else None
    if hero is None:
        return [], "Select an animated mesh object first for Motion Trail."

    _remove_fx_for_owner("trail_gen", hero.name)
    rig = au.find_sm_rig(hero) or hero
    bounds = au.get_keyframe_bounds(rig)
    f0 = int(round(bounds[0])) if bounds else context.scene.frame_start
    f1 = int(round(bounds[1])) if bounds else context.scene.frame_end
    if f1 <= f0:
        f1 = f0 + max(mt.sec_to_frames(1.0, context.scene), mt.duration_frames(props, context.scene, min_frames=4))

    orig_frame = context.scene.frame_current
    pts = []
    step = max(1, (f1 - f0) // 60)
    for f in range(f0, f1 + 1, step):
        context.scene.frame_set(f)
        pts.append(hero.matrix_world.translation.copy())
    context.scene.frame_set(orig_frame)

    if len(pts) < 2:
        return [], "Object needs motion across frames to generate a trail."

    from ..core.scene import ownership

    col = gu.ensure_collection(context)
    uid = ownership.new_uid()
    curve_data = bpy.data.curves.new(f"{gu.FX_PREFIX}TrailCurve", type="CURVE")
    ownership.mark_owned_data(curve_data, uid, system_id="trail_gen")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 16
    curve_data.bevel_depth = max(0.03, au.get_effective_size(hero) * 0.05) * props.intensity
    curve_data.bevel_resolution = 6
    spline = curve_data.splines.new("POLY")
    spline.points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        t = i / (len(pts) - 1)
        spline.points[i].co = (co.x, co.y, co.z, 1.0)
        spline.points[i].radius = math.sin(t * math.pi) * 0.9 + 0.1
    curve_data.materials.append(gu.get_sparkle_material())

    trail = bpy.data.objects.new(f"{gu.FX_PREFIX}Trail_{hero.name}", curve_data)
    ownership.stamp(trail, uid, system_id="trail_gen", role="helper")
    trail[gu.FX_TAG] = "trail_gen"
    trail[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(trail)

    # Animate draw-on reveal matching object's frame range
    curve_data.bevel_factor_start = 0.0
    curve_data.bevel_factor_end = 0.0
    curve_data.keyframe_insert(data_path="bevel_factor_end", frame=f0)
    curve_data.bevel_factor_end = 1.0
    curve_data.keyframe_insert(data_path="bevel_factor_end", frame=f1)
    return [trail], f"Generated Motion Trail for {hero.name}!"


# ---------------------------------------------------------------------------
# 16. Soft Balls — Live Simulation Zone magnetic cluster with real collision
# ---------------------------------------------------------------------------

def _build_soft_balls_gn(hero_obj=None, name="SM_GN_SoftBalls"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="soft_balls")
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Count", "INPUT", "NodeSocketInt", default=20, min_val=4, max_val=80)
    gu.add_socket(ng, "Ball Size", "INPUT", "NodeSocketFloat", default=0.38, min_val=0.04, max_val=2.0)
    gu.add_socket(ng, "Size Variance", "INPUT", "NodeSocketFloat", default=0.88, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Start Spread", "INPUT", "NodeSocketFloat", default=2.6, min_val=0.5, max_val=12.0)
    gu.add_socket(ng, "Attract Force", "INPUT", "NodeSocketFloat", default=7.5, min_val=0.0, max_val=30.0)
    gu.add_socket(ng, "Softness", "INPUT", "NodeSocketFloat", default=0.45, min_val=0.0, max_val=1.0)
    gu.add_socket(ng, "Damping", "INPUT", "NodeSocketFloat", default=0.88, min_val=0.5, max_val=0.99)
    gu.add_socket(ng, "Stagger", "INPUT", "NodeSocketFloat", default=1.4, min_val=0.0, max_val=5.0)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=1.0, min_val=0.1, max_val=3.0)
    gu.add_socket(ng, "Seed", "INPUT", "NodeSocketInt", default=7, min_val=0, max_val=9999)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    # ---- Initial Point Cloud (before Simulation Zone) ----
    pts = gu.add_node(ng, "GeometryNodePoints", (-1900, 260))
    gu.link(ng, g_in, "Count", pts, "Count")

    idx = gu.add_node(ng, "GeometryNodeInputIndex", (-2120, 40))

    # Balanced Fibonacci sphere directions for initial spread
    cnt_safe = gu.add_node(ng, "ShaderNodeMath", (-1900, 120), operation="MAXIMUM")
    gu.link(ng, g_in, "Count", cnt_safe, 0)
    gu.set_input(cnt_safe, 1, 1.0)
    idx_half = gu.add_node(ng, "ShaderNodeMath", (-1900, 20), operation="ADD")
    gu.link(ng, idx, "Index", idx_half, 0)
    gu.set_input(idx_half, 1, 0.5)
    t_norm = gu.add_node(ng, "ShaderNodeMath", (-1720, 60), operation="DIVIDE")
    gu.link(ng, idx_half, "Value", t_norm, 0)
    gu.link(ng, cnt_safe, "Value", t_norm, 1)

    two_t = gu.add_node(ng, "ShaderNodeMath", (-1560, 120), operation="MULTIPLY")
    gu.link(ng, t_norm, "Value", two_t, 0)
    gu.set_input(two_t, 1, 2.0)
    z_unit = gu.add_node(ng, "ShaderNodeMath", (-1400, 120), operation="SUBTRACT")
    gu.set_input(z_unit, 0, 1.0)
    gu.link(ng, two_t, "Value", z_unit, 1)
    z_raw = gu.add_node(ng, "ShaderNodeMath", (-1240, 120), operation="MULTIPLY")
    gu.link(ng, z_unit, "Value", z_raw, 0)
    gu.set_input(z_raw, 1, 0.90)

    z_sq = gu.add_node(ng, "ShaderNodeMath", (-1240, 0), operation="MULTIPLY")
    gu.link(ng, z_raw, "Value", z_sq, 0)
    gu.link(ng, z_raw, "Value", z_sq, 1)
    one_mz = gu.add_node(ng, "ShaderNodeMath", (-1080, 0), operation="SUBTRACT")
    gu.set_input(one_mz, 0, 1.0)
    gu.link(ng, z_sq, "Value", one_mz, 1)
    r_clamped = gu.add_node(ng, "ShaderNodeMath", (-920, 0), operation="MAXIMUM")
    gu.link(ng, one_mz, "Value", r_clamped, 0)
    gu.set_input(r_clamped, 1, 0.04)
    r_xy = gu.add_node(ng, "ShaderNodeMath", (-760, 0), operation="SQRT")
    gu.link(ng, r_clamped, "Value", r_xy, 0)

    gold_ang = gu.add_node(ng, "ShaderNodeMath", (-1560, -100), operation="MULTIPLY")
    gu.link(ng, idx, "Index", gold_ang, 0)
    gu.set_input(gold_ang, 1, 2.3999632)
    seed_ang = gu.add_node(ng, "ShaderNodeMath", (-1560, -200), operation="MULTIPLY")
    gu.link(ng, g_in, "Seed", seed_ang, 0)
    gu.set_input(seed_ang, 1, 1.6180339)
    theta = gu.add_node(ng, "ShaderNodeMath", (-1380, -140), operation="ADD")
    gu.link(ng, gold_ang, "Value", theta, 0)
    gu.link(ng, seed_ang, "Value", theta, 1)

    cos_th = gu.add_node(ng, "ShaderNodeMath", (-1200, -120), operation="COSINE")
    sin_th = gu.add_node(ng, "ShaderNodeMath", (-1200, -240), operation="SINE")
    gu.link(ng, theta, "Value", cos_th, 0)
    gu.link(ng, theta, "Value", sin_th, 0)

    dx = gu.add_node(ng, "ShaderNodeMath", (-1020, -100), operation="MULTIPLY")
    gu.link(ng, cos_th, "Value", dx, 0)
    gu.link(ng, r_xy, "Value", dx, 1)
    dy = gu.add_node(ng, "ShaderNodeMath", (-1020, -220), operation="MULTIPLY")
    gu.link(ng, sin_th, "Value", dy, 0)
    gu.link(ng, r_xy, "Value", dy, 1)
    comb_dir = gu.add_node(ng, "ShaderNodeCombineXYZ", (-840, -140))
    gu.link(ng, dx, "Value", comb_dir, "X")
    gu.link(ng, dy, "Value", comb_dir, "Y")
    gu.link(ng, z_raw, "Value", comb_dir, "Z")

    # Random initial distance shell (so balls start organically staggered in space)
    seed_d = gu.add_node(ng, "ShaderNodeMath", (-1560, -340), operation="ADD")
    gu.link(ng, g_in, "Seed", seed_d, 0)
    gu.set_input(seed_d, 1, 13.0)
    rand_d = gu.add_node(ng, "FunctionNodeRandomValue", (-1380, -340), data_type="FLOAT")
    gu.set_input(rand_d, "Min", 0.58, "VALUE")
    gu.set_input(rand_d, "Max", 1.18, "VALUE")
    gu.link(ng, seed_d, "Value", rand_d, "Seed")

    init_r = gu.add_node(ng, "ShaderNodeMath", (-1120, -340), operation="MULTIPLY")
    gu.link(ng, rand_d, "Value", init_r, 0, from_type="VALUE")
    gu.link(ng, g_in, "Start Spread", init_r, 1)

    init_pos = gu.add_node(ng, "ShaderNodeVectorMath", (-660, -140), operation="SCALE")
    gu.link(ng, comb_dir, "Vector", init_pos, "Vector")
    gu.link(ng, init_r, "Value", init_pos, "Scale")

    # Subtle wide studio framing: slightly wider in X, flatter in Y
    init_frame = gu.add_node(ng, "ShaderNodeVectorMath", (-500, -140), operation="MULTIPLY")
    gu.link(ng, init_pos, "Vector", init_frame, 0)
    gu.set_input(init_frame, 1, (1.28, 0.72, 1.08))

    # Dramatic editorial size contrast (tiny marbles + plush hero pillows!)
    seed_r = gu.add_node(ng, "ShaderNodeMath", (-1560, -540), operation="ADD")
    gu.link(ng, g_in, "Seed", seed_r, 0)
    gu.set_input(seed_r, 1, 41.0)
    rand_r = gu.add_node(ng, "FunctionNodeRandomValue", (-1380, -540), data_type="FLOAT")
    gu.set_input(rand_r, "Min", 0.0, "VALUE")
    gu.set_input(rand_r, "Max", 1.0, "VALUE")
    gu.link(ng, seed_r, "Value", rand_r, "Seed")

    r_pow = gu.add_node(ng, "ShaderNodeMath", (-1180, -540), operation="POWER")
    gu.link(ng, rand_r, "Value", r_pow, 0, from_type="VALUE")
    gu.set_input(r_pow, 1, 1.75)

    r_contrast = gu.add_node(ng, "ShaderNodeMapRange", (-980, -540))
    gu.set_input(r_contrast, "From Min", 0.0, "VALUE")
    gu.set_input(r_contrast, "From Max", 1.0, "VALUE")
    gu.set_input(r_contrast, "To Min", 0.28, "VALUE")
    gu.set_input(r_contrast, "To Max", 1.65, "VALUE")
    gu.link(ng, r_pow, "Value", r_contrast, "Value")

    r_blend = gu.add_node(ng, "ShaderNodeMix", (-760, -540), data_type="FLOAT")
    gu.link(ng, g_in, "Size Variance", r_blend, "Factor", to_type="VALUE")
    gu.set_input(r_blend, "A", 1.0, "VALUE")
    gu.link(ng, r_contrast, "Result", r_blend, "B", to_type="VALUE")

    ball_rad = gu.add_node(ng, "ShaderNodeMath", (-540, -540), operation="MULTIPLY")
    gu.link(ng, r_blend, "Result", ball_rad, 0, from_type="VALUE")
    gu.link(ng, g_in, "Ball Size", ball_rad, 1)

    # Staggered arrival delay: BIG balls rush in first, TINY marbles trail in & nestle!
    inv_size = gu.add_node(ng, "ShaderNodeMath", (-980, -700), operation="SUBTRACT")
    gu.set_input(inv_size, 0, 1.0)
    gu.link(ng, r_pow, "Value", inv_size, 1)
    delay_val = gu.add_node(ng, "ShaderNodeMath", (-760, -700), operation="MULTIPLY")
    gu.link(ng, inv_size, "Value", delay_val, 0)
    gu.link(ng, g_in, "Stagger", delay_val, 1)

    # Store attributes on initial point cloud
    set_init = gu.add_node(ng, "GeometryNodeSetPosition", (-320, 220))
    gu.link(ng, pts, "Points", set_init, "Geometry")
    gu.link(ng, init_frame, "Vector", set_init, "Position")

    st_rad = gu.add_node(ng, "GeometryNodeStoreNamedAttribute", (-140, 220), data_type="FLOAT", domain="POINT")
    gu.link(ng, set_init, "Geometry", st_rad, "Geometry")
    gu.set_input(st_rad, "Name", "sm_rad")
    gu.link(ng, ball_rad, "Value", st_rad, "Value")

    st_delay = gu.add_node(ng, "GeometryNodeStoreNamedAttribute", (40, 220), data_type="FLOAT", domain="POINT")
    gu.link(ng, st_rad, "Geometry", st_delay, "Geometry")
    gu.set_input(st_delay, "Name", "sm_delay")
    gu.link(ng, delay_val, "Value", st_delay, "Value")

    st_vel0 = gu.add_node(ng, "GeometryNodeStoreNamedAttribute", (220, 220), data_type="FLOAT_VECTOR", domain="POINT")
    gu.link(ng, st_delay, "Geometry", st_vel0, "Geometry")
    gu.set_input(st_vel0, "Name", "sm_vel")
    gu.set_input(st_vel0, "Value", (0.0, 0.0, 0.0))

    # ---- Simulation Zone: live magnetic pull + hero collision + ball-to-ball collision ----
    sim_in = gu.add_node(ng, "GeometryNodeSimulationInput", (440, 220))
    sim_out = gu.add_node(ng, "GeometryNodeSimulationOutput", (2440, 220))
    sim_in.pair_with_output(sim_out)
    gu.link(ng, st_vel0, "Geometry", sim_in, "Geometry")

    # Safe dt = clamp(Delta Time, 0, 0.05) * Speed
    dt_clamp = gu.add_node(ng, "ShaderNodeMath", (620, 420), operation="MINIMUM")
    gu.link(ng, sim_in, "Delta Time", dt_clamp, 0)
    gu.set_input(dt_clamp, 1, 0.05)
    dt = gu.add_node(ng, "ShaderNodeMath", (780, 420), operation="MULTIPLY")
    gu.link(ng, dt_clamp, "Value", dt, 0)
    gu.link(ng, g_in, "Speed", dt, 1)

    # Read current position, velocity, radius, delay
    pos = gu.add_node(ng, "GeometryNodeInputPosition", (620, 80))
    rd_vel = gu.add_node(ng, "GeometryNodeInputNamedAttribute", (620, -40), data_type="FLOAT_VECTOR")
    gu.set_input(rd_vel, "Name", "sm_vel")
    rd_rad = gu.add_node(ng, "GeometryNodeInputNamedAttribute", (620, -180), data_type="FLOAT")
    gu.set_input(rd_rad, "Name", "sm_rad")
    rd_delay = gu.add_node(ng, "GeometryNodeInputNamedAttribute", (620, -320), data_type="FLOAT")
    gu.set_input(rd_delay, "Name", "sm_delay")

    # Check if this ball's stagger delay has elapsed
    scene_t = gu.add_node(ng, "GeometryNodeInputSceneTime", (620, -460))
    t_scaled = gu.add_node(ng, "ShaderNodeMath", (780, -460), operation="MULTIPLY")
    gu.link(ng, scene_t, "Seconds", t_scaled, 0)
    gu.link(ng, g_in, "Speed", t_scaled, 1)
    active_cmp = gu.add_node(ng, "FunctionNodeCompare", (940, -380), data_type="FLOAT", operation="GREATER_EQUAL")
    gu.link(ng, t_scaled, "Value", active_cmp, "A")
    gu.link(ng, rd_delay, "Attribute", active_cmp, "B")

    # Magnetic pull toward hero origin: force = normalize(-pos) * Attract Force (when active)
    neg_pos = gu.add_node(ng, "ShaderNodeVectorMath", (820, 80), operation="SCALE")
    gu.link(ng, pos, "Position", neg_pos, "Vector")
    gu.set_input(neg_pos, "Scale", -1.0)
    pull_dir = gu.add_node(ng, "ShaderNodeVectorMath", (980, 80), operation="NORMALIZE")
    gu.link(ng, neg_pos, "Vector", pull_dir, 0)

    pull_f_sw = gu.add_node(ng, "GeometryNodeSwitch", (1100, -280), input_type="FLOAT")
    gu.link(ng, active_cmp, "Result", pull_f_sw, "Switch")
    gu.set_input(pull_f_sw, "False", 0.0)
    gu.link(ng, g_in, "Attract Force", pull_f_sw, "True")

    pull_acc = gu.add_node(ng, "ShaderNodeVectorMath", (1180, 80), operation="SCALE")
    gu.link(ng, pull_dir, "Vector", pull_acc, "Vector")
    gu.link(ng, pull_f_sw, "Output", pull_acc, "Scale")

    dv = gu.add_node(ng, "ShaderNodeVectorMath", (1340, 80), operation="SCALE")
    gu.link(ng, pull_acc, "Vector", dv, "Vector")
    gu.link(ng, dt, "Value", dv, "Scale")

    vel_pulled = gu.add_node(ng, "ShaderNodeVectorMath", (1500, 20), operation="ADD")
    gu.link(ng, rd_vel, "Attribute", vel_pulled, 0)
    gu.link(ng, dv, "Vector", vel_pulled, 1)

    # Smooth air damping (prevents wild orbiting, gives soft plush settle)
    vel_damped = gu.add_node(ng, "ShaderNodeVectorMath", (1660, 20), operation="SCALE")
    gu.link(ng, vel_pulled, "Vector", vel_damped, "Vector")
    gu.link(ng, g_in, "Damping", vel_damped, "Scale")

    # Predict next position
    step_p = gu.add_node(ng, "ShaderNodeVectorMath", (1660, 160), operation="SCALE")
    gu.link(ng, vel_damped, "Vector", step_p, "Vector")
    gu.link(ng, dt, "Value", step_p, "Scale")
    pos_pred = gu.add_node(ng, "ShaderNodeVectorMath", (1820, 160), operation="ADD")
    gu.link(ng, pos, "Position", pos_pred, 0)
    gu.link(ng, step_p, "Vector", pos_pred, 1)

    # Softness -> gentle cozy overlap factor (0 -> 0.0, 1 -> 0.12)
    ov_mul = gu.add_node(ng, "ShaderNodeMath", (1020, -560), operation="MULTIPLY")
    gu.link(ng, g_in, "Softness", ov_mul, 0)
    gu.set_input(ov_mul, 1, 0.12)
    one_m_ov = gu.add_node(ng, "ShaderNodeMath", (1180, -560), operation="SUBTRACT")
    gu.set_input(one_m_ov, 0, 1.0)
    gu.link(ng, ov_mul, "Value", one_m_ov, 1)

    # ---- Collision 1: Ball-to-Ball repulsion via Index of Nearest ----
    nearest = gu.add_node(ng, "GeometryNodeIndexOfNearest", (1200, -760))
    gu.link(ng, pos_pred, "Vector", nearest, "Position")

    samp_p = gu.add_node(ng, "GeometryNodeSampleIndex", (1400, -740), data_type="FLOAT_VECTOR", domain="POINT")
    gu.link(ng, sim_in, "Geometry", samp_p, "Geometry")
    gu.link(ng, pos, "Position", samp_p, "Value")
    gu.link(ng, nearest, "Index", samp_p, "Index")

    samp_r = gu.add_node(ng, "GeometryNodeSampleIndex", (1400, -900), data_type="FLOAT", domain="POINT")
    gu.link(ng, sim_in, "Geometry", samp_r, "Geometry")
    gu.link(ng, rd_rad, "Attribute", samp_r, "Value")
    gu.link(ng, nearest, "Index", samp_r, "Index")

    # sep = pos_pred - other_pos
    sep_v = gu.add_node(ng, "ShaderNodeVectorMath", (1600, -740), operation="SUBTRACT")
    gu.link(ng, pos_pred, "Vector", sep_v, 0)
    gu.link(ng, samp_p, "Value", sep_v, 1)
    sep_len = gu.add_node(ng, "ShaderNodeVectorMath", (1760, -740), operation="LENGTH")
    gu.link(ng, sep_v, "Vector", sep_len, 0)
    sep_dir = gu.add_node(ng, "ShaderNodeVectorMath", (1760, -860), operation="NORMALIZE")
    gu.link(ng, sep_v, "Vector", sep_dir, 0)

    r_sum = gu.add_node(ng, "ShaderNodeMath", (1600, -920), operation="ADD")
    gu.link(ng, rd_rad, "Attribute", r_sum, 0)
    gu.link(ng, samp_r, "Value", r_sum, 1)
    min_b_dist = gu.add_node(ng, "ShaderNodeMath", (1760, -980), operation="MULTIPLY")
    gu.link(ng, r_sum, "Value", min_b_dist, 0)
    gu.link(ng, one_m_ov, "Value", min_b_dist, 1)

    b_pen = gu.add_node(ng, "ShaderNodeMath", (1920, -840), operation="SUBTRACT")
    gu.link(ng, min_b_dist, "Value", b_pen, 0)
    gu.link(ng, sep_len, "Value", b_pen, 1)
    b_pen_pos = gu.add_node(ng, "ShaderNodeMath", (2060, -840), operation="MAXIMUM")
    gu.link(ng, b_pen, "Value", b_pen_pos, 0)
    gu.set_input(b_pen_pos, 1, 0.0)
    b_push_amt = gu.add_node(ng, "ShaderNodeMath", (2200, -840), operation="MULTIPLY")
    gu.link(ng, b_pen_pos, "Value", b_push_amt, 0)
    gu.set_input(b_push_amt, 1, 0.85)

    b_push_vec = gu.add_node(ng, "ShaderNodeVectorMath", (2200, -700), operation="SCALE")
    gu.link(ng, sep_dir, "Vector", b_push_vec, "Vector")
    gu.link(ng, b_push_amt, "Value", b_push_vec, "Scale")

    pos_after_balls = gu.add_node(ng, "ShaderNodeVectorMath", (1980, 160), operation="ADD")
    gu.link(ng, pos_pred, "Vector", pos_after_balls, 0)
    gu.link(ng, b_push_vec, "Vector", pos_after_balls, 1)

    # ---- Collision 2: Signed-Distance Hero Surface Collision (NEVER traps inside!) ----
    final_sim_pos = pos_after_balls
    final_sim_vel = vel_damped
    if hero_obj is not None:
        obj_info = gu.add_node(ng, "GeometryNodeObjectInfo", (1420, -360), transform_space="RELATIVE")
        gu.set_input(obj_info, "Object", hero_obj)
        prox = gu.add_node(ng, "GeometryNodeProximity", (1620, -360), target_element="FACES")
        gu.link(ng, obj_info, "Geometry", prox, "Geometry")
        gu.link(ng, pos_after_balls, "Vector", prox, "Sample Position")

        # True outward surface normal at closest point on hero mesh
        surf_nrm_in = gu.add_node(ng, "GeometryNodeInputNormal", (1420, -560))
        samp_nrm = gu.add_node(ng, "GeometryNodeSampleNearestSurface", (1620, -560), data_type="FLOAT_VECTOR")
        gu.link(ng, obj_info, "Geometry", samp_nrm, "Mesh")
        gu.link(ng, surf_nrm_in, "Normal", samp_nrm, "Value")
        gu.link(ng, pos_after_balls, "Vector", samp_nrm, "Sample Position")

        # Signed distance: positive outside hero, negative INSIDE hero!
        h_delta = gu.add_node(ng, "ShaderNodeVectorMath", (1820, -340), operation="SUBTRACT")
        gu.link(ng, pos_after_balls, "Vector", h_delta, 0)
        gu.link(ng, prox, "Position", h_delta, 1)
        signed_d = gu.add_node(ng, "ShaderNodeVectorMath", (1980, -340), operation="DOT_PRODUCT")
        gu.link(ng, h_delta, "Vector", signed_d, 0)
        gu.link(ng, samp_nrm, "Value", signed_d, 1)

        min_h_dist = gu.add_node(ng, "ShaderNodeMath", (1820, -500), operation="MULTIPLY")
        gu.link(ng, rd_rad, "Attribute", min_h_dist, 0)
        gu.link(ng, one_m_ov, "Value", min_h_dist, 1)

        # Penetration = max(min_h_dist - signed_d, 0) -> always pushes strictly OUTWARD!
        h_pen = gu.add_node(ng, "ShaderNodeMath", (1980, -500), operation="SUBTRACT")
        gu.link(ng, min_h_dist, "Value", h_pen, 0)
        gu.link(ng, signed_d, "Value", h_pen, 1)
        h_pen_pos = gu.add_node(ng, "ShaderNodeMath", (2120, -500), operation="MAXIMUM")
        gu.link(ng, h_pen, "Value", h_pen_pos, 0)
        gu.set_input(h_pen_pos, 1, 0.0)

        h_push_vec = gu.add_node(ng, "ShaderNodeVectorMath", (2140, -340), operation="SCALE")
        gu.link(ng, samp_nrm, "Value", h_push_vec, "Vector")
        gu.link(ng, h_pen_pos, "Value", h_push_vec, "Scale")

        pos_after_hero = gu.add_node(ng, "ShaderNodeVectorMath", (2140, 160), operation="ADD")
        gu.link(ng, pos_after_balls, "Vector", pos_after_hero, 0)
        gu.link(ng, h_push_vec, "Vector", pos_after_hero, 1)

        # Gentle contact damping on velocity when touching hero
        touch_cmp = gu.add_node(ng, "FunctionNodeCompare", (2120, -180), data_type="FLOAT", operation="GREATER_THAN")
        gu.link(ng, h_pen_pos, "Value", touch_cmp, "A")
        gu.set_input(touch_cmp, "B", 0.001)
        damp_sw = gu.add_node(ng, "GeometryNodeSwitch", (2260, -160), input_type="FLOAT")
        gu.link(ng, touch_cmp, "Result", damp_sw, "Switch")
        gu.set_input(damp_sw, "False", 1.0)
        gu.set_input(damp_sw, "True", 0.60)
        vel_touch = gu.add_node(ng, "ShaderNodeVectorMath", (2280, 20), operation="SCALE")
        gu.link(ng, vel_damped, "Vector", vel_touch, "Vector")
        gu.link(ng, damp_sw, "Output", vel_touch, "Scale")

        final_sim_pos = pos_after_hero
        final_sim_vel = vel_touch

    # Update point position & velocity inside Simulation Zone
    sim_set_p = gu.add_node(ng, "GeometryNodeSetPosition", (2260, 220))
    gu.link(ng, sim_in, "Geometry", sim_set_p, "Geometry")
    gu.link(ng, final_sim_pos, "Vector", sim_set_p, "Position")

    sim_st_vel = gu.add_node(ng, "GeometryNodeStoreNamedAttribute", (2340, 220), data_type="FLOAT_VECTOR", domain="POINT")
    gu.link(ng, sim_set_p, "Geometry", sim_st_vel, "Geometry")
    gu.set_input(sim_st_vel, "Name", "sm_vel")
    gu.link(ng, final_sim_vel, "Vector", sim_st_vel, "Value")

    gu.link(ng, sim_st_vel, "Geometry", sim_out, "Geometry")

    # ---- Instance Pure Round Matte Clay Spheres ----
    out_rad = gu.add_node(ng, "GeometryNodeInputNamedAttribute", (2460, -80), data_type="FLOAT")
    gu.set_input(out_rad, "Name", "sm_rad")

    ico = gu.add_node(ng, "GeometryNodeMeshIcoSphere", (2460, -240))
    gu.set_input(ico, "Radius", 1.0)
    gu.set_input(ico, "Subdivisions", 4)
    ico_smooth = gu.add_node(ng, "GeometryNodeSetShadeSmooth", (2640, -240))
    gu.link(ng, ico, "Mesh", ico_smooth, 0)
    gu.set_input(ico_smooth, "Shade Smooth", True)

    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (2680, 200))
    gu.link(ng, sim_out, "Geometry", inst, "Points")
    gu.link(ng, ico_smooth, 0, inst, "Instance")
    gu.link(ng, out_rad, "Attribute", inst, "Scale")

    set_mat = gu.add_node(ng, "GeometryNodeSetMaterial", (2860, 200))
    gu.link(ng, inst, "Instances", set_mat, "Geometry")
    gu.set_input(set_mat, "Material", gu.get_soft_ball_material())
    gu.link(ng, set_mat, "Geometry", g_out, "Geometry")
    return ng


def _run_soft_balls(context, selected, props):
    from ..core.scene import ownership

    heroes = _resolve_owner_meshes(selected, "soft_balls")
    hero = heroes[0] if heroes else None

    if hero is not None:
        _remove_fx_for_owner("soft_balls", hero.name)
        center, _, _, max_dim = au.get_world_bbox_info(hero)
        name = f"{gu.FX_PREFIX}SoftBalls_{hero.name}"
    else:
        center = context.scene.cursor.location.copy()
        max_dim = 1.6
        name = f"{gu.FX_PREFIX}SoftBalls"

    col = gu.ensure_collection(context)
    uid = ownership.new_uid()
    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}SoftBallsMesh")
    ownership.mark_owned_data(mesh, uid, system_id="soft_balls")
    fx_obj = bpy.data.objects.new(name, mesh)
    ownership.stamp(fx_obj, uid, system_id="soft_balls", role="helper")
    fx_obj.location = center
    fx_obj[gu.FX_TAG] = "soft_balls"
    if hero is not None:
        fx_obj[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(fx_obj)

    ng = _build_soft_balls_gn(hero_obj=hero)
    mod = gu.attach_gn_modifier(fx_obj, f"{gu.FX_MOD_PREFIX}SoftBalls", ng, "soft_balls")
    gu.set_mod_input(mod, "Count", 18)
    gu.set_mod_input(mod, "Ball Size", max(0.08, max_dim * 0.17) * props.intensity)
    gu.set_mod_input(mod, "Size Variance", 0.88)
    gu.set_mod_input(mod, "Start Spread", max(1.4, max_dim * 1.45) * props.intensity)
    gu.set_mod_input(mod, "Attract Force", max(3.5, max_dim * 3.8))
    gu.set_mod_input(mod, "Softness", 0.15)
    gu.set_mod_input(mod, "Damping", 0.88)
    gu.set_mod_input(mod, "Stagger", 1.4)
    gu.set_mod_input(mod, "Speed", 1.0)
    gu.set_mod_input(mod, "Seed", 7)

    # Start playback cleanly from frame 1 so the Simulation Zone runs freshly!
    if context.scene.frame_end < 150:
        context.scene.frame_end = 150

    target_label = hero.name if hero else "3D cursor"
    return [fx_obj], f"Added live Orbiting Spheres simulation around {target_label}! (Play from start frame)"


# ---------------------------------------------------------------------------
# 17. Path Stream — Curved product ribbon with helical twist & bell taper
# ---------------------------------------------------------------------------

def _create_path_stream_curve(context, center, scale=1.0):
    """Create a sculpted diagonal studio S-curve with graceful depth sweep."""
    col = gu.ensure_collection(context)
    curve_data = bpy.data.curves.new(f"{gu.FX_PREFIX}PathStreamCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 48
    spline = curve_data.splines.new("BEZIER")
    pts = [
        center + Vector((-3.9 * scale,  0.35 * scale, -2.35 * scale)),
        center + Vector((-1.35 * scale, -0.45 * scale, -0.70 * scale)),
        center + Vector(( 1.25 * scale,  0.40 * scale,  0.85 * scale)),
        center + Vector(( 3.85 * scale, -0.30 * scale,  2.30 * scale)),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(f"{gu.FX_PREFIX}PathStreamCurve", curve_data)
    col.objects.link(obj)
    return obj


def _build_path_stream_gn(hero_obj, curve_obj, name="SM_GN_PathStream"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="path_stream", version=2)
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Count", "INPUT", "NodeSocketInt", default=14, min_val=2, max_val=80)
    gu.add_socket(ng, "Speed", "INPUT", "NodeSocketFloat", default=0.16, min_val=-2.0, max_val=2.0)
    gu.add_socket(ng, "Center Slow", "INPUT", "NodeSocketFloat", default=0.28, min_val=0.0, max_val=0.9)
    gu.add_socket(ng, "Twist Turns", "INPUT", "NodeSocketFloat", default=1.65, min_val=-6.0, max_val=6.0)
    gu.add_socket(ng, "Tilt Angle", "INPUT", "NodeSocketFloat", default=1.05, min_val=-1.57, max_val=1.57, subtype="ANGLE")
    gu.add_socket(ng, "Helix Offset", "INPUT", "NodeSocketFloat", default=0.18, min_val=0.0, max_val=2.5)
    gu.add_socket(ng, "Spin Speed", "INPUT", "NodeSocketFloat", default=0.20, min_val=-4.0, max_val=4.0)
    gu.add_socket(ng, "End Taper", "INPUT", "NodeSocketFloat", default=0.45, min_val=0.05, max_val=1.5)
    gu.add_socket(ng, "Instance Scale", "INPUT", "NodeSocketFloat", default=0.95, min_val=0.05, max_val=4.0)
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    pts_line = gu.add_node(ng, "GeometryNodeMeshLine", (-1450, 120), mode="OFFSET", count_mode="TOTAL")
    gu.link(ng, g_in, "Count", pts_line, "Count")
    gu.set_input(pts_line, "Offset", (0.0, 0.0, 0.0))

    # u = fract(index / Count + seconds * Speed)
    idx = gu.add_node(ng, "GeometryNodeInputIndex", (-1450, -140))
    div = gu.add_node(ng, "ShaderNodeMath", (-1260, -140), operation="DIVIDE")
    gu.link(ng, idx, "Index", div, 0)
    gu.link(ng, g_in, "Count", div, 1)

    time_n = gu.add_node(ng, "GeometryNodeInputSceneTime", (-1450, -320))
    t_spd = gu.add_node(ng, "ShaderNodeMath", (-1260, -320), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", t_spd, 0)
    gu.link(ng, g_in, "Speed", t_spd, 1)

    u_raw = gu.add_node(ng, "ShaderNodeMath", (-1080, -220), operation="ADD")
    gu.link(ng, div, "Value", u_raw, 0)
    gu.link(ng, t_spd, "Value", u_raw, 1)

    u_frac = gu.add_node(ng, "ShaderNodeMath", (-900, -220), operation="FRACT")
    gu.link(ng, u_raw, "Value", u_frac, 0)

    # Organic pacing warp: u_w = u - (Center Slow / tau) * sin(tau * u)
    # Slows subtly near the hero center and accelerates smoothly at entry/exit.
    u_tau = gu.add_node(ng, "ShaderNodeMath", (-720, -380), operation="MULTIPLY")
    gu.link(ng, u_frac, "Value", u_tau, 0)
    gu.set_input(u_tau, 1, math.tau)
    sin_2pi = gu.add_node(ng, "ShaderNodeMath", (-560, -380), operation="SINE")
    gu.link(ng, u_tau, "Value", sin_2pi, 0)
    warp_amp = gu.add_node(ng, "ShaderNodeMath", (-720, -520), operation="DIVIDE")
    gu.link(ng, g_in, "Center Slow", warp_amp, 0)
    gu.set_input(warp_amp, 1, math.tau)
    warp_term = gu.add_node(ng, "ShaderNodeMath", (-400, -440), operation="MULTIPLY")
    gu.link(ng, sin_2pi, "Value", warp_term, 0)
    gu.link(ng, warp_amp, "Value", warp_term, 1)
    u_warped = gu.add_node(ng, "ShaderNodeMath", (-240, -360), operation="SUBTRACT")
    gu.link(ng, u_frac, "Value", u_warped, 0)
    gu.link(ng, warp_term, "Value", u_warped, 1)

    # Clamp warped u to [0.001, 0.999]
    u_clamp = gu.add_node(ng, "ShaderNodeMapRange", (-80, -360), clamp=True)
    gu.set_input(u_clamp, "From Min", 0.0, "VALUE")
    gu.set_input(u_clamp, "From Max", 1.0, "VALUE")
    gu.set_input(u_clamp, "To Min", 0.001, "VALUE")
    gu.set_input(u_clamp, "To Max", 0.999, "VALUE")
    gu.link(ng, u_warped, "Value", u_clamp, "Value")

    curve_info = gu.add_node(ng, "GeometryNodeObjectInfo", (-720, 320), transform_space="RELATIVE")
    gu.set_input(curve_info, "Object", curve_obj)

    sample = gu.add_node(ng, "GeometryNodeSampleCurve", (-440, 200), mode="FACTOR")
    gu.link(ng, curve_info, "Geometry", sample, "Curves")
    gu.link(ng, u_clamp, "Result", sample, "Factor")

    # Helix phase angle = u * tau * Twist Turns + time * Spin Speed * tau
    twist_mul = gu.add_node(ng, "ShaderNodeMath", (-260, -560), operation="MULTIPLY")
    gu.link(ng, u_clamp, "Result", twist_mul, 0)
    gu.link(ng, g_in, "Twist Turns", twist_mul, 1)
    spin_mul = gu.add_node(ng, "ShaderNodeMath", (-260, -700), operation="MULTIPLY")
    gu.link(ng, time_n, "Seconds", spin_mul, 0)
    gu.link(ng, g_in, "Spin Speed", spin_mul, 1)
    ang_sum = gu.add_node(ng, "ShaderNodeMath", (-80, -620), operation="ADD")
    gu.link(ng, twist_mul, "Value", ang_sum, 0)
    gu.link(ng, spin_mul, "Value", ang_sum, 1)
    ang_rad = gu.add_node(ng, "ShaderNodeMath", (100, -620), operation="MULTIPLY")
    gu.link(ng, ang_sum, "Value", ang_rad, 0)
    gu.set_input(ang_rad, 1, math.tau)

    # Bell-curve scale taper: 0.08 + 0.92 * max(0, sin(pi * u))^(End Taper * 2.0)
    u_pi = gu.add_node(ng, "ShaderNodeMath", (-240, -140), operation="MULTIPLY")
    gu.link(ng, u_clamp, "Result", u_pi, 0)
    gu.set_input(u_pi, 1, math.pi)
    bell = gu.add_node(ng, "ShaderNodeMath", (-80, -140), operation="SINE")
    gu.link(ng, u_pi, "Value", bell, 0)
    bell_pos = gu.add_node(ng, "ShaderNodeMath", (80, -140), operation="MAXIMUM")
    gu.link(ng, bell, "Value", bell_pos, 0)
    gu.set_input(bell_pos, 1, 0.0)
    taper_exp = gu.add_node(ng, "ShaderNodeMath", (-80, -260), operation="MULTIPLY")
    gu.link(ng, g_in, "End Taper", taper_exp, 0)
    gu.set_input(taper_exp, 1, 2.0)
    bell_pow = gu.add_node(ng, "ShaderNodeMath", (240, -180), operation="POWER")
    gu.link(ng, bell_pos, "Value", bell_pow, 0)
    gu.link(ng, taper_exp, "Value", bell_pow, 1)

    sc_map = gu.add_node(ng, "ShaderNodeMapRange", (420, -180), clamp=True)
    gu.set_input(sc_map, "From Min", 0.0, "VALUE")
    gu.set_input(sc_map, "From Max", 1.0, "VALUE")
    gu.set_input(sc_map, "To Min", 0.08, "VALUE")
    gu.set_input(sc_map, "To Max", 1.0, "VALUE")
    gu.link(ng, bell_pow, "Value", sc_map, "Value")

    sc_final = gu.add_node(ng, "ShaderNodeMath", (600, -180), operation="MULTIPLY")
    gu.link(ng, sc_map, "Result", sc_final, 0)
    gu.link(ng, g_in, "Instance Scale", sc_final, 1)

    # Sculptural radial helix offset perpendicular to path (scaled by bell so ends stay pinned to curve!)
    hx_cos = gu.add_node(ng, "ShaderNodeMath", (100, -400), operation="COSINE")
    gu.link(ng, ang_rad, "Value", hx_cos, 0)
    hx_sin = gu.add_node(ng, "ShaderNodeMath", (100, -500), operation="SINE")
    gu.link(ng, ang_rad, "Value", hx_sin, 0)
    hx_amp = gu.add_node(ng, "ShaderNodeMath", (260, -380), operation="MULTIPLY")
    gu.link(ng, g_in, "Helix Offset", hx_amp, 0)
    gu.link(ng, bell_pow, "Value", hx_amp, 1)
    hx_y = gu.add_node(ng, "ShaderNodeMath", (420, -420), operation="MULTIPLY")
    gu.link(ng, hx_cos, "Value", hx_y, 0)
    gu.link(ng, hx_amp, "Value", hx_y, 1)
    hx_z = gu.add_node(ng, "ShaderNodeMath", (420, -520), operation="MULTIPLY")
    gu.link(ng, hx_sin, "Value", hx_z, 0)
    gu.link(ng, hx_amp, "Value", hx_z, 1)
    hx_comb = gu.add_node(ng, "ShaderNodeCombineXYZ", (580, -460))
    gu.link(ng, hx_y, "Value", hx_comb, "Y")
    gu.link(ng, hx_z, "Value", hx_comb, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (200, 140))
    gu.link(ng, pts_line, "Mesh", set_pos, "Geometry")
    gu.link(ng, sample, "Position", set_pos, "Position")
    gu.link(ng, hx_comb, "Vector", set_pos, "Offset")

    # Align to curve tangent -> lean by Tilt Angle -> corkscrew around travel axis
    align = gu.add_node(ng, "FunctionNodeAlignEulerToVector", (-140, 20), axis="X", pivot_axis="AUTO")
    gu.link(ng, sample, "Tangent", align, "Vector")

    rot_tilt = gu.add_node(ng, "FunctionNodeRotateEuler", (80, 20), rotation_type="AXIS_ANGLE", space="LOCAL")
    gu.link(ng, align, "Rotation", rot_tilt, "Rotation")
    gu.set_input(rot_tilt, "Axis", (0.0, 1.0, 0.0))
    gu.link(ng, g_in, "Tilt Angle", rot_tilt, "Angle")

    rot_twist = gu.add_node(ng, "FunctionNodeRotateEuler", (320, 20), rotation_type="AXIS_ANGLE", space="LOCAL")
    gu.link(ng, rot_tilt, "Rotation", rot_twist, "Rotation")
    gu.set_input(rot_twist, "Axis", (1.0, 0.0, 0.0))
    gu.link(ng, ang_rad, "Value", rot_twist, "Angle")

    hero_info = gu.add_node(ng, "GeometryNodeObjectInfo", (380, 280), transform_space="ORIGINAL")
    gu.set_input(hero_info, "Object", hero_obj)

    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (760, 120))
    gu.link(ng, set_pos, "Geometry", inst, "Points")
    gu.link(ng, hero_info, "Geometry", inst, "Instance")
    gu.link(ng, rot_twist, "Rotation", inst, "Rotation")
    gu.link(ng, sc_final, "Value", inst, "Scale")
    gu.link(ng, inst, "Instances", g_out, "Geometry")
    return ng


def _run_path_stream(context, selected, props):
    from ..core.scene import ownership

    heroes = _resolve_owner_meshes(selected, "path_stream")
    hero = heroes[0] if heroes else None
    if hero is None:
        return [], "Select your product mesh first for Path Stream."

    user_curve = next((o for o in selected if o.type == "CURVE" and not o.name.startswith(gu.FX_PREFIX)), None)
    _remove_fx_for_owner("path_stream", hero.name)
    gu.restore_hidden_heroes(f"path_stream:{hero.name}")
    col = gu.ensure_collection(context)
    center, _, _, max_dim = au.get_world_bbox_info(hero)
    uid = ownership.new_uid()

    if user_curve is not None:
        curve_obj = user_curve
    else:
        curve_obj = _create_path_stream_curve(context, center, scale=max(0.65, max_dim * 0.62) * props.intensity)
        ownership.stamp(curve_obj, uid, system_id="path_stream", role="helper")
        ownership.mark_owned_data(curve_obj.data, uid, system_id="path_stream")
        curve_obj[gu.FX_TAG] = "path_stream"
        curve_obj[gu.FX_OWNER_TAG] = hero.name

    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}PathStreamMesh")
    ownership.mark_owned_data(mesh, uid, system_id="path_stream")
    fx_obj = bpy.data.objects.new(f"{gu.FX_PREFIX}PathStream_{hero.name}", mesh)
    ownership.stamp(fx_obj, uid, system_id="path_stream", role="helper")
    fx_obj.location = center
    fx_obj[gu.FX_TAG] = "path_stream"
    fx_obj[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(fx_obj)

    mod = gu.attach_gn_modifier(fx_obj, f"{gu.FX_MOD_PREFIX}PathStream", _build_path_stream_gn(hero, curve_obj), "path_stream")
    gu.set_mod_input(mod, "Count", 14)
    gu.set_mod_input(mod, "Speed", 0.16)
    gu.set_mod_input(mod, "Center Slow", 0.28)
    gu.set_mod_input(mod, "Twist Turns", 1.65)
    gu.set_mod_input(mod, "Tilt Angle", 1.05)
    gu.set_mod_input(mod, "Helix Offset", max(0.08, max_dim * 0.14))
    gu.set_mod_input(mod, "Spin Speed", 0.20)
    gu.set_mod_input(mod, "End Taper", 0.45)
    gu.set_mod_input(mod, "Instance Scale", max(0.35, min(2.0, props.intensity * 0.95)))

    gu.hide_hero_for_fx(hero, f"path_stream:{hero.name}")
    if context.scene.frame_end < 150:
        context.scene.frame_end = 150
    return [fx_obj], f"Created Path Stream flowing from {hero.name}! (Original hidden; Trash restores it)"


# ---------------------------------------------------------------------------
# 18. Ring Fan — Radial fan-out / hero hold / fold-back product array
# ---------------------------------------------------------------------------

def _build_ring_fan_gn(hero_obj, name="SM_GN_RingFan"):
    ng, g_in, g_out = gu.new_gn_group(name, fx_id="ring_fan", version=2)
    gu.add_socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    gu.add_socket(ng, "Count", "INPUT", "NodeSocketInt", default=8, min_val=2, max_val=36)
    gu.add_socket(ng, "Radius", "INPUT", "NodeSocketFloat", default=2.6, min_val=0.2, max_val=20.0)
    gu.add_socket(ng, "Progress", "INPUT", "NodeSocketFloat", default=1.0, min_val=-0.2, max_val=1.2)
    gu.add_socket(ng, "Stagger Lag", "INPUT", "NodeSocketFloat", default=0.30, min_val=0.0, max_val=0.8)
    gu.add_socket(ng, "Spread Angle", "INPUT", "NodeSocketFloat", default=math.tau, min_val=0.2, max_val=math.tau, subtype="ANGLE")
    gu.add_socket(ng, "Hold Drift", "INPUT", "NodeSocketFloat", default=0.0, min_val=-math.tau, max_val=math.tau, subtype="ANGLE")
    gu.add_socket(ng, "Instance Scale", "INPUT", "NodeSocketFloat", default=1.0, min_val=0.05, max_val=4.0)
    gu.add_socket(ng, "Self Spin", "INPUT", "NodeSocketFloat", default=0.0, min_val=-math.tau, max_val=math.tau, subtype="ANGLE")
    gu.add_socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    pts_line = gu.add_node(ng, "GeometryNodeMeshLine", (-1320, 120), mode="OFFSET", count_mode="TOTAL")
    gu.link(ng, g_in, "Count", pts_line, "Count")
    gu.set_input(pts_line, "Offset", (0.0, 0.0, 0.0))

    idx = gu.add_node(ng, "GeometryNodeInputIndex", (-1320, -140))
    frac = gu.add_node(ng, "ShaderNodeMath", (-1140, -140), operation="DIVIDE")
    gu.link(ng, idx, "Index", frac, 0)
    gu.link(ng, g_in, "Count", frac, 1)

    # Wave-staggered per-bottle progress: p_i = clamp(Progress * (1 + lag) - (1 - frac) * lag, 0..1.15)
    # Leading bottles race ahead while trailing bottles cascade cleanly behind!
    one_plus_lag = gu.add_node(ng, "ShaderNodeMath", (-1140, -340), operation="ADD")
    gu.set_input(one_plus_lag, 0, 1.0)
    gu.link(ng, g_in, "Stagger Lag", one_plus_lag, 1)
    prog_scaled = gu.add_node(ng, "ShaderNodeMath", (-960, -300), operation="MULTIPLY")
    gu.link(ng, g_in, "Progress", prog_scaled, 0)
    gu.link(ng, one_plus_lag, "Value", prog_scaled, 1)

    inv_frac = gu.add_node(ng, "ShaderNodeMath", (-1140, -500), operation="SUBTRACT")
    gu.set_input(inv_frac, 0, 1.0)
    gu.link(ng, frac, "Value", inv_frac, 1)
    lag_off = gu.add_node(ng, "ShaderNodeMath", (-960, -480), operation="MULTIPLY")
    gu.link(ng, inv_frac, "Value", lag_off, 0)
    gu.link(ng, g_in, "Stagger Lag", lag_off, 1)

    p_raw = gu.add_node(ng, "ShaderNodeMath", (-780, -360), operation="SUBTRACT")
    gu.link(ng, prog_scaled, "Value", p_raw, 0)
    gu.link(ng, lag_off, "Value", p_raw, 1)

    # Clamp per-bottle progress cleanly to [0.0, 1.0] so seam bottle never overlaps bottle 0!
    p_pos = gu.add_node(ng, "ShaderNodeMath", (-600, -360), operation="MAXIMUM")
    gu.link(ng, p_raw, "Value", p_pos, 0)
    gu.set_input(p_pos, 1, 0.0)
    p_i = gu.add_node(ng, "ShaderNodeMath", (-440, -360), operation="MINIMUM")
    gu.link(ng, p_pos, "Value", p_i, 0)
    gu.set_input(p_i, 1, 1.0)

    # Tiny card-deck fan when stacked so overlapping caps read clearly at frame 1
    one_minus_p = gu.add_node(ng, "ShaderNodeMapRange", (-440, -520), clamp=True)
    gu.set_input(one_minus_p, "From Min", 0.0, "VALUE")
    gu.set_input(one_minus_p, "From Max", 1.0, "VALUE")
    gu.set_input(one_minus_p, "To Min", 1.0, "VALUE")
    gu.set_input(one_minus_p, "To Max", 0.0, "VALUE")
    gu.link(ng, p_i, "Value", one_minus_p, "Value")

    deck_fan = gu.add_node(ng, "ShaderNodeMath", (-240, -500), operation="MULTIPLY")
    gu.link(ng, frac, "Value", deck_fan, 0)
    gu.set_input(deck_fan, 1, 0.08)
    deck_amt = gu.add_node(ng, "ShaderNodeMath", (-80, -500), operation="MULTIPLY")
    gu.link(ng, deck_fan, "Value", deck_amt, 0)
    gu.link(ng, one_minus_p, "Result", deck_amt, 1)

    full_ang = gu.add_node(ng, "ShaderNodeMath", (-440, -140), operation="MULTIPLY")
    gu.link(ng, frac, "Value", full_ang, 0)
    gu.link(ng, g_in, "Spread Angle", full_ang, 1)

    swept = gu.add_node(ng, "ShaderNodeMath", (-240, -140), operation="MULTIPLY")
    gu.link(ng, full_ang, "Value", swept, 0)
    gu.link(ng, p_i, "Value", swept, 1)

    ang_drift = gu.add_node(ng, "ShaderNodeMath", (-80, -180), operation="ADD")
    gu.link(ng, swept, "Value", ang_drift, 0)
    gu.link(ng, g_in, "Hold Drift", ang_drift, 1)

    angle = gu.add_node(ng, "ShaderNodeMath", (80, -220), operation="ADD")
    gu.link(ng, ang_drift, "Value", angle, 0)
    gu.link(ng, deck_amt, "Value", angle, 1)

    # Camera-facing XZ circle + depth micro-fan that collapses flush to Y=0 once fanned open
    cos_a = gu.add_node(ng, "ShaderNodeMath", (220, 40), operation="COSINE")
    gu.link(ng, angle, "Value", cos_a, 0)
    sin_a = gu.add_node(ng, "ShaderNodeMath", (220, -120), operation="SINE")
    gu.link(ng, angle, "Value", sin_a, 0)

    px = gu.add_node(ng, "ShaderNodeMath", (380, 40), operation="MULTIPLY")
    gu.link(ng, cos_a, "Value", px, 0)
    gu.link(ng, g_in, "Radius", px, 1)

    pz = gu.add_node(ng, "ShaderNodeMath", (380, -120), operation="MULTIPLY")
    gu.link(ng, sin_a, "Value", pz, 0)
    gu.link(ng, g_in, "Radius", pz, 1)

    py_base = gu.add_node(ng, "ShaderNodeMath", (220, -320), operation="MULTIPLY")
    gu.link(ng, idx, "Index", py_base, 0)
    gu.set_input(py_base, 1, 0.012)
    py = gu.add_node(ng, "ShaderNodeMath", (380, -320), operation="MULTIPLY")
    gu.link(ng, py_base, "Value", py, 0)
    gu.link(ng, one_minus_p, "Result", py, 1)

    comb_pos = gu.add_node(ng, "ShaderNodeCombineXYZ", (540, -120))
    gu.link(ng, px, "Value", comb_pos, "X")
    gu.link(ng, py, "Value", comb_pos, "Y")
    gu.link(ng, pz, "Value", comb_pos, "Z")

    set_pos = gu.add_node(ng, "GeometryNodeSetPosition", (700, 120))
    gu.link(ng, pts_line, "Mesh", set_pos, "Geometry")
    gu.link(ng, comb_pos, "Vector", set_pos, "Position")

    # Tangential orientation around Y (faces front camera -Y cleanly)
    ry = gu.add_node(ng, "ShaderNodeMath", (380, -480), operation="MULTIPLY")
    gu.link(ng, angle, "Value", ry, 0)
    gu.set_input(ry, 1, -1.0)
    comb_rot = gu.add_node(ng, "ShaderNodeCombineXYZ", (540, -480))
    gu.link(ng, ry, "Value", comb_rot, "Y")
    gu.link(ng, g_in, "Self Spin", comb_rot, "Z")

    # Tactile launch scale swell: 0.90 -> 1.0 as each bottle opens from the stack
    sc_swell = gu.add_node(ng, "ShaderNodeMapRange", (380, -640), clamp=True)
    gu.set_input(sc_swell, "From Min", 0.0, "VALUE")
    gu.set_input(sc_swell, "From Max", 0.35, "VALUE")
    gu.set_input(sc_swell, "To Min", 0.90, "VALUE")
    gu.set_input(sc_swell, "To Max", 1.0, "VALUE")
    gu.link(ng, p_i, "Value", sc_swell, "Value")
    sc_final = gu.add_node(ng, "ShaderNodeMath", (540, -640), operation="MULTIPLY")
    gu.link(ng, sc_swell, "Result", sc_final, 0)
    gu.link(ng, g_in, "Instance Scale", sc_final, 1)

    hero_info = gu.add_node(ng, "GeometryNodeObjectInfo", (700, 320), transform_space="ORIGINAL")
    gu.set_input(hero_info, "Object", hero_obj)

    inst = gu.add_node(ng, "GeometryNodeInstanceOnPoints", (900, 120))
    gu.link(ng, set_pos, "Geometry", inst, "Points")
    gu.link(ng, hero_info, "Geometry", inst, "Instance")
    gu.link(ng, comb_rot, "Vector", inst, "Rotation")
    gu.link(ng, sc_final, "Value", inst, "Scale")
    gu.link(ng, inst, "Instances", g_out, "Geometry")
    return ng


def _run_ring_fan(context, selected, props):
    from ..core.physics import engine as phys
    from ..core.scene import ownership

    heroes = _resolve_owner_meshes(selected, "ring_fan")
    hero = heroes[0] if heroes else None
    if hero is None:
        return [], "Select your product mesh first for Ring Fan."

    _remove_fx_for_owner("ring_fan", hero.name)
    gu.restore_hidden_heroes(f"ring_fan:{hero.name}")
    col = gu.ensure_collection(context)
    center, _, _, max_dim = au.get_world_bbox_info(hero)
    uid = ownership.new_uid()

    mesh = bpy.data.meshes.new(f"{gu.FX_PREFIX}RingFanMesh")
    ownership.mark_owned_data(mesh, uid, system_id="ring_fan")
    fx_obj = bpy.data.objects.new(f"{gu.FX_PREFIX}RingFan_{hero.name}", mesh)
    ownership.stamp(fx_obj, uid, system_id="ring_fan", role="helper")
    fx_obj.location = center
    fx_obj[gu.FX_TAG] = "ring_fan"
    fx_obj[gu.FX_OWNER_TAG] = hero.name
    col.objects.link(fx_obj)

    mod = gu.attach_gn_modifier(fx_obj, f"{gu.FX_MOD_PREFIX}RingFan", _build_ring_fan_gn(hero), "ring_fan")
    gu.set_mod_input(mod, "Count", 8)
    gu.set_mod_input(mod, "Radius", max(1.5, max_dim * 1.62) * props.intensity)
    gu.set_mod_input(mod, "Stagger Lag", 0.30)
    gu.set_mod_input(mod, "Spread Angle", math.tau)
    gu.set_mod_input(mod, "Instance Scale", 1.0)
    gu.set_mod_input(mod, "Self Spin", 0.0)

    # Every-frame physics curve:
    #   0.00 -> 0.38: cushioned damped spring unfurl (tiny overshoot settle)
    #   0.38 -> 0.66: clean hero hold with subtle living ring drift
    #   0.66 -> 1.00: C2 quintic smooth fold back into anchor stack
    base = context.scene.frame_current if props.use_current_frame else context.scene.frame_start
    scaled_dur = mt.duration_frames(props, context.scene, min_frames=4)
    cycle = max(mt.sec_to_frames(5.0, context.scene), scaled_dur * 5)

    dp_prog = None
    dp_drift = None
    for i in range(cycle + 1):
        t = i / cycle
        f = base + i
        if t < 0.38:
            p_val = phys.spring(t / 0.38, stiffness=18.0, damping=0.62)
        elif t < 0.66:
            p_val = 1.0
        else:
            u = min(1.0, (t - 0.66) / 0.34)
            p_val = 1.0 - (u * u * u * (u * (u * 6.0 - 15.0) + 10.0))
        drift_val = math.radians(10.0) * math.sin(t * math.pi)
        dp_prog = gu.keyframe_mod_input(mod, fx_obj, "Progress", p_val, f) or dp_prog
        dp_drift = gu.keyframe_mod_input(mod, fx_obj, "Hold Drift", drift_val, f) or dp_drift

    for dp in (dp_prog, dp_drift):
        fc = au.find_fcurve(fx_obj, dp) if dp else None
        if fc:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.update()
            if props.auto_loop:
                m = fc.modifiers.new(type="CYCLES")
                m.mode_before = "REPEAT"
                m.mode_after = "REPEAT"

    gu.hide_hero_for_fx(hero, f"ring_fan:{hero.name}")
    f_end = base + cycle
    if f_end > context.scene.frame_end:
        context.scene.frame_end = int(f_end)

    return [fx_obj], f"Created Ring Fan array around {hero.name}! (Original hidden; Trash restores it)"


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

MAGIC_PRESETS = [
    {"id": "soft_balls", "name": "Soft Balls", "icon": "META_BALL", "desc": "Orbiting soft matte clay spheres that cushion around your object", "func": _run_soft_balls},
    {"id": "bubbles_on_path", "name": "Bubbles Path", "icon": "CURVE_DATA", "desc": "Flowing & mergeable bubbles along a curve", "func": _run_bubbles_on_path},
    {"id": "slideshow_b", "name": "Slideshow B", "icon": "SEQ_PREVIEW", "desc": "Dynamic diagonal product slideshow rail", "func": _run_slideshow_b},
    {"id": "good_shapekeys", "name": "Good Shapekeys", "icon": "SHAPEKEY_DATA", "desc": "Proximity noise bump morph across any mesh", "func": _run_good_shapekeys},
    {"id": "auto_animate", "name": "Auto Animate", "icon": "SHADERFX", "desc": "Instant organic life for objects & collections", "func": _run_auto_animate},
    {"id": "gear_platform", "name": "Gear Platform", "icon": "MOD_ARRAY", "desc": "Rotating star showcase wheel for products", "func": _run_gear_platform},
    {"id": "projector", "name": "Projector", "icon": "MOD_WAVE", "desc": "Dot matrix projecting your product silhouette", "func": _run_projector},
    {"id": "ice_off", "name": "Ice Off", "icon": "FREEZE", "desc": "Fractured ice shell that cracks & flies off", "func": _run_ice_off},
    {"id": "the_tornado", "name": "The Tornado", "icon": "FORCE_VORTEX", "desc": "Swirling vortex funnel + orbiting objects", "func": _run_the_tornado},
    {"id": "mesh_gen", "name": "MeshGen", "icon": "MESH_ICOSPHERE", "desc": "Grow any mesh smoothly out of nothing", "func": _run_mesh_gen},
    {"id": "ripples", "name": "Ripples", "icon": "MOD_FLUID", "desc": "Interactive real-time ripples around product", "func": _run_ripples},
    {"id": "easy_grid", "name": "Easy Grid", "icon": "MESH_GRID", "desc": "Animated wave grid of your hero product", "func": _run_easy_grid},
    {"id": "quick_twist", "name": "Quick Twist", "icon": "MOD_SIMPLEDEFORM", "desc": "Live animated torsional twist deform", "func": _run_quick_twist},
    {"id": "wave_landscape", "name": "Wave Land", "icon": "RNDCURVE", "desc": "Undulating studio wave terrain backdrop", "func": _run_wave_landscape},
    {"id": "unfold", "name": "Unfold", "icon": "MOD_BUILD", "desc": "Smooth curl/unfold reveal animation", "func": _run_unfold},
    {"id": "trail_gen", "name": "Trail Gen", "icon": "CURVE_BEZCURVE", "desc": "Tapered glowing trail along object motion", "func": _run_trail_gen},
    {"id": "path_stream", "name": "Path Stream", "icon": "FORCE_CURVE", "desc": "Products flowing along a curved path with twist & tapered ends", "func": _run_path_stream},
    {"id": "ring_fan", "name": "Ring Fan", "icon": "MOD_ARRAY", "desc": "Circular product array that fans out, holds, and folds back", "func": _run_ring_fan},
]

MAGIC_BY_ID = {p["id"]: p for p in MAGIC_PRESETS}


def get_magic_preset(preset_id):
    return MAGIC_BY_ID.get(preset_id)
