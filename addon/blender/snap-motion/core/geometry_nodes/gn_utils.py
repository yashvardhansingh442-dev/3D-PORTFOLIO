"""Reusable Geometry Nodes & Procedural Material builders (Blender 4.2 - 5.2+)."""

import bpy

from ..scene import compatibility as compat

FX_PREFIX = "SM_FX_"
FX_MOD_PREFIX = "SM_FX_"
FX_TAG = "_sm_fx_id"
FX_OWNER_TAG = "_sm_fx_owner"
GEAR_TAG = "_sm_gear"
HIDDEN_TAG = "_sm_hidden_by_gear"
SLIDE_TAG = "_sm_slideshow"
FX_MOD_TAG = "_sm_fx_mod_name"

_FX_CACHE = {"sig": None, "map": {}}


def invalidate_fx_cache():
    """Clear the lightweight UI lookup cache after FX creation or removal."""
    _FX_CACHE["sig"] = None
    _FX_CACHE["map"].clear()


# ---------------------------------------------------------------------------
# Node Group & Socket Helpers
# ---------------------------------------------------------------------------

def new_gn_group(name, fx_id=None, reuse=False, version=1):
    """Create a GeometryNodeTree (or reuse a tagged stateless one matching id & version)."""
    from ..scene import ownership

    if reuse and fx_id:
        for existing in bpy.data.node_groups:
            if (
                ownership.is_local(existing)
                and existing.get(ownership.GN_ID_TAG) == fx_id
                and int(existing.get(ownership.GN_VER_TAG, 1)) == int(version)
                and existing.name.startswith(name)
            ):
                return existing, None, None

    ng = bpy.data.node_groups.new(name=name, type="GeometryNodeTree")
    if fx_id:
        ng[ownership.GN_ID_TAG] = fx_id
        ng[ownership.GN_VER_TAG] = int(version)
    g_in = ng.nodes.new("NodeGroupInput")
    g_in.location = (-800, 0)
    g_out = ng.nodes.new("NodeGroupOutput")
    g_out.location = (800, 0)
    return ng, g_in, g_out


def add_socket(ng, name, in_out="INPUT", socket_type="NodeSocketFloat", default=None, min_val=None, max_val=None, subtype=None):
    """Add an interface socket cleanly (Blender 4.0 - 5.2+ API)."""
    sock = ng.interface.new_socket(name=name, in_out=in_out, socket_type=socket_type)
    if default is not None and hasattr(sock, "default_value"):
        try:
            sock.default_value = default
        except Exception:
            pass
    if min_val is not None and hasattr(sock, "min_value"):
        sock.min_value = min_val
    if max_val is not None and hasattr(sock, "max_value"):
        sock.max_value = max_val
    if subtype is not None and hasattr(sock, "subtype"):
        try:
            sock.subtype = subtype
        except Exception:
            pass
    return sock


def add_node(ng, node_type, loc=(0, 0), label=None, **props):
    """Create a Geometry Node, set optional node properties, and place it."""
    node = ng.nodes.new(node_type)
    node.location = loc
    if label:
        node.label = label
    for k, v in props.items():
        if hasattr(node, k):
            setattr(node, k, v)
    return node


def _find_socket(sockets, key, preferred_type=None):
    """Find a socket by integer index, or by name (optionally matching type)."""
    if isinstance(key, int):
        return sockets[key]
    if preferred_type is not None:
        for s in sockets:
            if s.name == key and s.type == preferred_type:
                return s
    for s in sockets:
        if s.name == key:
            return s
    raise KeyError(f"Socket '{key}' (type={preferred_type}) not found in {[s.name for s in sockets]}")


def link(ng, from_node, from_sock, to_node, to_sock, from_type=None, to_type=None):
    """Type-safe link between two node sockets."""
    out_s = _find_socket(from_node.outputs, from_sock, from_type)
    in_s = _find_socket(to_node.inputs, to_sock, to_type)
    ng.links.new(out_s, in_s)


def set_input(node, sock_key, value, sock_type=None):
    """Set a node input default value safely by name or index."""
    s = _find_socket(node.inputs, sock_key, sock_type)
    s.default_value = value


def attach_gn_modifier(obj, mod_name, node_group, fx_id):
    """Attach (or replace) a named SnapMotion Geometry Nodes modifier on obj."""
    existing = obj.modifiers.get(mod_name)
    if existing is not None:
        obj.modifiers.remove(existing)
    mod = obj.modifiers.new(name=mod_name, type="NODES")
    mod.node_group = node_group
    obj[FX_TAG] = fx_id
    invalidate_fx_cache()
    return mod


# Delegated to single compatibility layer (Blender 4.2 - 5.2+)
get_mod_input_identifier = compat.get_mod_input_identifier
get_mod_input_socket_obj = compat.get_mod_input_socket_obj
set_mod_input = compat.set_mod_input


def keyframe_mod_input(mod, obj, socket_name, value, frame):
    """Set and keyframe a Geometry Nodes modifier input (4.2 - 5.2+). Returns animation data_path."""
    return compat.keyframe_mod_input(mod, socket_name, value, frame)


def get_fx_modifier_inputs(obj):
    """Return list of (mod, [(name, identifier, socket_type, sock_obj), ...]) for live UI sliders."""
    results = []
    if not obj:
        return results
    for mod in getattr(obj, "modifiers", ()):
        if mod.type == "NODES" and mod.name.startswith(FX_MOD_PREFIX) and mod.node_group:
            items = []
            for item in mod.node_group.interface.items_tree:
                if (
                    getattr(item, "item_type", None) == "SOCKET"
                    and item.in_out == "INPUT"
                    and item.socket_type in {
                        "NodeSocketFloat",
                        "NodeSocketInt",
                        "NodeSocketBool",
                    }
                ):
                    sock_obj = get_mod_input_socket_obj(mod, item.identifier)
                    if sock_obj is not None:
                        items.append((item.name, item.identifier, item.socket_type, sock_obj))
                    else:
                        try:
                            if item.identifier in mod:
                                items.append((item.name, item.identifier, item.socket_type, None))
                        except TypeError:
                            pass
            if items:
                results.append((mod, items))
    return results


def _obj_references_owner(candidate, owner):
    """Check if a generated FX helper references owner by name OR live Object socket (rename-safe!)."""
    if candidate.get(FX_OWNER_TAG) == owner.name:
        return True
    if candidate.parent == owner:
        return True
    for mod in getattr(candidate, "modifiers", ()):
        if mod.type == "NODES" and mod.node_group:
            for node in mod.node_group.nodes:
                if node.type == "OBJECT_INFO":
                    inp = node.inputs.get("Object")
                    if inp is not None and inp.default_value == owner:
                        return True
            for item in mod.node_group.interface.items_tree:
                if getattr(item, "item_type", None) == "SOCKET" and item.in_out == "INPUT" and item.socket_type == "NodeSocketObject":
                    val = compat.get_mod_input(mod, item.name)
                    if val == owner:
                        return True
    return False


def find_related_fx_objects(obj):
    """Find SnapMotion FX objects owned by or referencing obj (survives object renaming)."""
    related = []
    if not obj:
        return related
    for candidate in bpy.data.objects:
        if candidate == obj:
            continue
        if candidate.name.startswith(FX_PREFIX) and FX_TAG in candidate:
            if _obj_references_owner(candidate, obj):
                related.append(candidate)
        elif candidate.get(FX_OWNER_TAG) == obj.name:
            related.append(candidate)
    return related


def find_related_fx_objects_cached(obj):
    """Fast cached lookup for UI redraws — avoids full scene scans on every frame/hover."""
    if not obj:
        return []
    sig = (len(bpy.data.objects), len(bpy.data.node_groups))
    if _FX_CACHE["sig"] != sig:
        _FX_CACHE["sig"] = sig
        _FX_CACHE["map"].clear()
    key = obj.name
    if key in _FX_CACHE["map"]:
        res = [bpy.data.objects.get(n) for n in _FX_CACHE["map"][key]]
        return [o for o in res if o is not None]
    found = find_related_fx_objects(obj)
    _FX_CACHE["map"][key] = [o.name for o in found]
    return found


def ensure_collection(context, name="SnapMotion_FX"):
    """Get or create a tidy collection for generated FX helper objects."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def remove_gear(gear_name):
    """Delete one local Gear Platform and its copies, unhide the originals and return their roots."""
    from ..scene import ownership

    for o in [o for o in bpy.data.objects if o.get(GEAR_TAG) == gear_name and ownership.is_local(o)]:
        bpy.data.objects.remove(o, do_unlink=True)
    hidden = [
        o for o in bpy.data.objects
        if HIDDEN_TAG in o and o[HIDDEN_TAG][0] == gear_name and ownership.is_local(o)
    ]
    for o in hidden:
        o.hide_viewport = bool(int(o[HIDDEN_TAG][2]))
        o.hide_render = bool(int(o[HIDDEN_TAG][3]))
    roots = sorted((o for o in hidden if o.parent not in hidden), key=lambda o: int(o[HIDDEN_TAG][1]))
    for o in hidden:
        del o[HIDDEN_TAG]
    invalidate_fx_cache()
    return roots


def remove_slideshow(rail_name, context):
    """Delete one slideshow rail, put its products back and return them in their original order."""
    from ..animation import anim_utils as au
    from ..scene import ownership

    members = sorted(
        (o for o in bpy.data.objects if SLIDE_TAG in o and o[SLIDE_TAG][0] == rail_name and ownership.is_local(o)),
        key=lambda o: int(o[SLIDE_TAG][1]),
    )
    products = []
    for o in members:
        index = int(o[SLIDE_TAG][1])
        del o[SLIDE_TAG]
        if index < 0:
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            au.clear_all_sm_motion(o, context)
            products.append(o)
    context.view_layer.update()
    return products


def hide_hero_for_fx(hero, fx_key):
    """Reversibly hide a hero object while a generated FX array showcases its instances."""
    if hero is None or fx_key is None:
        return
    if HIDDEN_TAG not in hero:
        hero[HIDDEN_TAG] = [fx_key, "0", str(int(hero.hide_viewport)), str(int(hero.hide_render))]
    hero.hide_viewport = True
    hero.hide_render = True


def restore_hidden_heroes(fx_key):
    """Restore original hide_viewport / hide_render state for heroes hidden by fx_key."""
    from ..scene import ownership

    if not fx_key:
        return 0
    restored = 0
    for o in [o for o in bpy.data.objects if HIDDEN_TAG in o and o[HIDDEN_TAG][0] == fx_key and ownership.is_local(o)]:
        o.hide_viewport = bool(int(o[HIDDEN_TAG][2]))
        o.hide_render = bool(int(o[HIDDEN_TAG][3]))
        del o[HIDDEN_TAG]
        restored += 1
    return restored


def clear_fx_on_object(obj, context=None):
    """Remove SnapMotion FX modifiers and generated helper objects linked to obj (ownership-safe)."""
    from ..scene import ownership

    ctx = context or bpy.context
    if GEAR_TAG in obj:
        remove_gear(obj[GEAR_TAG])
        return 1
    if SLIDE_TAG in obj:
        remove_slideshow(obj[SLIDE_TAG][0], ctx)
        return 1
    fx_keys_to_restore = set()
    # Ring Fan helpers carry their own Action; remember it so it does not linger
    ring_actions = {
        o.animation_data.action
        for o in bpy.data.objects
        if o.get(FX_TAG) == "ring_fan"
        and o.get(FX_OWNER_TAG) == (obj.get(FX_OWNER_TAG) or obj.name)
        and o.animation_data
        and o.animation_data.action
    }
    if obj.get(FX_TAG) in {"path_stream", "ring_fan"}:
        owner_name = obj.get(FX_OWNER_TAG) or obj.name
        fx_keys_to_restore.add(f"{obj.get(FX_TAG)}:{owner_name}")
    is_helper = obj.name.startswith(FX_PREFIX) and FX_TAG in obj
    removed = 0
    candidate_ng = set()
    candidate_data = set()

    for mod in list(getattr(obj, "modifiers", ())):
        if mod.name.startswith(FX_MOD_PREFIX):
            if mod.type == "NODES" and mod.node_group:
                candidate_ng.add(mod.node_group)
            obj.modifiers.remove(mod)
            removed += 1
    obj_fx_tag = obj.get(FX_TAG)
    obj_owner_tag = obj.get(FX_OWNER_TAG)
    if FX_TAG in obj:
        del obj[FX_TAG]

    to_remove = list(find_related_fx_objects(obj))
    if is_helper and obj_fx_tag and obj_owner_tag:
        # Also remove sibling helpers belonging to the same (fx_id, owner) — e.g. PathStream + PathStreamCurve
        for cand in bpy.data.objects:
            if (
                cand != obj
                and cand not in to_remove
                and cand.name.startswith(FX_PREFIX)
                and cand.get(FX_TAG) == obj_fx_tag
                and cand.get(FX_OWNER_TAG) == obj_owner_tag
                and ownership.is_local(cand)
            ):
                to_remove.append(cand)

    for helper in to_remove:
        if not ownership.is_local(helper):
            continue
        if helper.get(FX_TAG) in {"path_stream", "ring_fan"}:
            owner_name = helper.get(FX_OWNER_TAG) or obj.name
            fx_keys_to_restore.add(f"{helper.get(FX_TAG)}:{owner_name}")
            if helper.get(FX_TAG) == "ring_fan" and helper.animation_data and helper.animation_data.action:
                ring_actions.add(helper.animation_data.action)
        for mod in list(getattr(helper, "modifiers", ())):
            if mod.type == "NODES" and mod.node_group:
                candidate_ng.add(mod.node_group)
        if helper.data is not None and (helper.data.get(ownership.DATA_TAG) or helper.data.get(ownership.UID_TAG)):
            candidate_data.add(helper.data)
        bpy.data.objects.remove(helper, do_unlink=True)
        removed += 1

    if is_helper and obj.name in bpy.data.objects and ownership.is_local(obj):
        if obj.data is not None and (obj.data.get(ownership.DATA_TAG) or obj.data.get(ownership.UID_TAG)):
            candidate_data.add(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
        removed += 1

    for fk in fx_keys_to_restore:
        restore_hidden_heroes(fk)

    for db in candidate_data:
        if isinstance(db, bpy.types.Mesh) and db.name in bpy.data.meshes:
            tag = ownership.DATA_TAG if db.get(ownership.DATA_TAG) else ownership.UID_TAG
            ownership.safe_remove_datablock(bpy.data.meshes, db, required_tag=tag)
        elif isinstance(db, bpy.types.Curve) and db.name in bpy.data.curves:
            tag = ownership.DATA_TAG if db.get(ownership.DATA_TAG) else ownership.UID_TAG
            ownership.safe_remove_datablock(bpy.data.curves, db, required_tag=tag)
    for ng in candidate_ng:
        if ng.name in bpy.data.node_groups:
            ownership.safe_remove_datablock(bpy.data.node_groups, ng, required_tag=ownership.GN_ID_TAG)
    for act in ring_actions:
        if act.name in bpy.data.actions:
            ownership.safe_remove_datablock(bpy.data.actions, act)
    invalidate_fx_cache()
    return removed


# ---------------------------------------------------------------------------
# Clean Studio Procedural Materials (created ONCE — never overwrites artist edits!)
# ---------------------------------------------------------------------------

def _get_or_create_mat(name):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat, False
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    return mat, True


def _get_bsdf(mat):
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return bsdf


def _set_bsdf(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def get_pearl_material():
    mat, is_new = _get_or_create_mat("SM_Mat_Pearl")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.94, 0.90, 0.82, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.22)
        _set_bsdf(bsdf, "Coat Weight", 0.6)
        _set_bsdf(bsdf, "Coat Roughness", 0.08)
        _set_bsdf(bsdf, "Subsurface Weight", 0.15)
    return mat


def get_ice_material():
    mat, is_new = _get_or_create_mat("SM_Mat_Ice")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.86, 0.94, 0.99, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.18)
        _set_bsdf(bsdf, "IOR", 1.31)
        _set_bsdf(bsdf, "Transmission Weight", 0.85)
        _set_bsdf(bsdf, "Coat Weight", 0.8)
        _set_bsdf(bsdf, "Coat Roughness", 0.05)
        _set_bsdf(bsdf, "Alpha", 0.78)
    return mat


def get_tornado_material():
    mat, is_new = _get_or_create_mat("SM_Mat_Tornado")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.95, 0.95, 0.93, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.42)
        _set_bsdf(bsdf, "Subsurface Weight", 0.35)
        _set_bsdf(bsdf, "Coat Weight", 0.25)
    return mat


def get_gear_material():
    mat, is_new = _get_or_create_mat("SM_Mat_GearStudio")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.68, 0.68, 0.70, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.48)
        _set_bsdf(bsdf, "Metallic", 0.05)
    return mat


def get_ripple_material():
    mat, is_new = _get_or_create_mat("SM_Mat_RippleClay")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.38, 0.31, 0.22, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.32)
    return mat


def get_rail_material():
    mat, is_new = _get_or_create_mat("SM_Mat_SlideRail")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (0.04, 0.04, 0.045, 1.0))
        _set_bsdf(bsdf, "Roughness", 0.32)
        _set_bsdf(bsdf, "Metallic", 0.65)
    return mat


def get_sparkle_material():
    mat, is_new = _get_or_create_mat("SM_Mat_Sparkle")
    if is_new:
        bsdf = _get_bsdf(mat)
        _set_bsdf(bsdf, "Base Color", (1.0, 0.92, 0.72, 1.0))
        _set_bsdf(bsdf, "Emission Color", (1.0, 0.9, 0.65, 1.0))
        _set_bsdf(bsdf, "Emission Strength", 8.0)
        _set_bsdf(bsdf, "Roughness", 0.1)
    return mat


def get_soft_ball_material():
    """Warm matte bisque-clay studio material (configured once to preserve artist tweaks)."""
    mat, is_new = _get_or_create_mat("SM_Mat_SoftBallClay")
    if not is_new:
        return mat
    nt = mat.node_tree
    bsdf = _get_bsdf(mat)

    _set_bsdf(bsdf, "Base Color", (0.89, 0.84, 0.74, 1.0))
    _set_bsdf(bsdf, "Roughness", 0.66)
    _set_bsdf(bsdf, "Subsurface Weight", 0.24)
    _set_bsdf(bsdf, "Subsurface Scale", 0.10)
    _set_bsdf(bsdf, "Specular IOR Level", 0.44)
    _set_bsdf(bsdf, "Coat Weight", 0.08)
    _set_bsdf(bsdf, "Coat Roughness", 0.42)

    # Subtle tactile matte ceramic micro-texture (procedural, zero external assets)
    if nt.nodes.get("SM_SoftClayNoise") is None:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.name = "SM_SoftClayCoord"
        tex_coord.location = (-720, -180)

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.name = "SM_SoftClayNoise"
        noise.location = (-520, -180)
        noise.inputs["Scale"].default_value = 34.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.62

        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.name = "SM_SoftClayRoughMap"
        rough_map.location = (-300, -80)
        rough_map.inputs["From Min"].default_value = 0.25
        rough_map.inputs["From Max"].default_value = 0.75
        rough_map.inputs["To Min"].default_value = 0.58
        rough_map.inputs["To Max"].default_value = 0.78

        bump = nt.nodes.new("ShaderNodeBump")
        bump.name = "SM_SoftClayBump"
        bump.location = (-260, -280)
        bump.inputs["Strength"].default_value = 0.045
        bump.inputs["Distance"].default_value = 0.008

        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], rough_map.inputs["Value"])
        nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat
