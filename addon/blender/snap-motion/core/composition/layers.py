"""Parent-inverse controller layer splice, stage ordering & edit preservation.

Evaluation formula: World(child) = World(parent) @ ParentInverse(child) @ Basis(child).
Splicing edits only parent_inverse — never writes child.matrix_world or child.matrix_basis.
"""

import json

import bpy
from mathutils import Matrix, Vector

from ..scene import compatibility as compat

LAYER_TAG = "_lm_is_layer"
LAYER_STAGE_TAG = "_lm_stage"
LAYER_REST_TAG = "_lm_rest_mat"
LAYER_UID_TAG = "_lm_uid"

STAGES = ("DETAIL", "PARTS", "FORMATION", "PRESENTATION")
STAGE_ORDER = {name: i for i, name in enumerate(STAGES)}

_I = Matrix.Identity(4)


def _mat_to_flat(mat):
    return [float(v) for row in mat for v in row]


def _flat_to_mat(flat):
    return Matrix([flat[i : i + 4] for i in range(0, 16, 4)])


def is_layer(obj):
    return bool(obj and obj.type == "EMPTY" and (obj.get(LAYER_TAG) or obj.get("_sm_is_rig")))


def get_rest_matrix(layer):
    """Return the 4x4 rest matrix recorded when the layer was created."""
    if LAYER_REST_TAG in layer:
        raw = layer[LAYER_REST_TAG]
        try:
            vals = json.loads(raw) if isinstance(raw, str) else list(raw)
            if len(vals) == 16:
                return _flat_to_mat(vals)
        except Exception:
            pass
    return Matrix.Translation(layer.location.copy())


def _world_ref(obj, context, use_rest=True):
    """Return world matrix of obj; with use_rest=True evaluates owned layers at rest."""
    if obj is None:
        return _I.copy()
    if not use_rest or LAYER_REST_TAG not in obj:
        return obj.matrix_world.copy()
    up = obj.parent
    if up is not None:
        return _world_ref(up, context, True) @ obj.matrix_parent_inverse @ get_rest_matrix(obj)
    return get_rest_matrix(obj)


def get_subject_mesh_recursive(obj):
    """Follow owned layer Empties inward to find the underlying subject object."""
    curr = obj
    seen = set()
    while curr is not None and is_layer(curr) and curr.children and curr.name not in seen:
        seen.add(curr.name)
        curr = curr.children[0]
    return curr


def get_effective_size_recursive(obj):
    """Return scale-normalized max bbox dimension of the subject mesh beneath nested layers."""
    subj = get_subject_mesh_recursive(obj)
    if subj and hasattr(subj, "bound_box") and subj.bound_box:
        corners = [subj.matrix_world @ Vector(c) for c in subj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        return max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 0.5)
    return 1.0


def find_layer_chain(obj):
    """Return all owned controller layers above obj (innermost to outermost)."""
    chain = []
    curr = obj if is_layer(obj) else obj.parent
    seen = set()
    while curr is not None and is_layer(curr) and curr.name not in seen:
        seen.add(curr.name)
        chain.append(curr)
        curr = curr.parent
    return chain


def get_stage_insertion_target(subject, stage="DETAIL"):
    """Find the object to wrap so stage ordering holds:
    user parent -> PRESENTATION -> FORMATION -> PARTS -> DETAIL -> subject.
    Returns the child that the new layer should wrap.
    """
    target_rank = STAGE_ORDER.get(stage, 0)
    chain = find_layer_chain(subject)
    # Chain is innermost -> outermost. Walk past layers with strictly lower rank.
    wrap_target = subject
    for layer in chain:
        l_stage = layer.get(LAYER_STAGE_TAG, "DETAIL")
        l_rank = STAGE_ORDER.get(l_stage, 0)
        if l_rank <= target_rank:
            wrap_target = layer
        else:
            break
    return wrap_target


def _static_edit_delta(layer, rest):
    """Capture static unkeyed transform edits made directly on a controller Empty."""
    fcs = compat.get_action_fcurves(layer)
    if not fcs:
        cur_basis = layer.matrix_basis.copy()
        delta = rest.inverted() @ cur_basis
        err = max(abs(delta[i][j] - _I[i][j]) for i in range(4) for j in range(4))
        return delta if err > 1e-5 else None

    # Per-channel protection: only fold static edits on channels that have zero F-curves
    keyed_paths = {fc.data_path for fc in fcs}
    has_loc_key = "location" in keyed_paths
    has_rot_key = bool({"rotation_euler", "rotation_quaternion", "rotation_axis_angle"} & keyed_paths)
    has_scale_key = "scale" in keyed_paths
    if has_loc_key and has_rot_key and has_scale_key:
        return None
    loc_d = Vector((0.0, 0.0, 0.0))
    if not has_loc_key:
        loc_d = layer.location - rest.to_translation()
    rot_mat = _I.copy()
    has_rot = False
    if not has_rot_key:
        rest_q = rest.to_quaternion()
        cur_q = layer.matrix_basis.to_quaternion()
        rot_d = rest_q.inverted() @ cur_q
        if abs(rot_d.angle) > 1e-5:
            rot_mat = rot_d.to_matrix().to_4x4()
            has_rot = True
    scale_d = Vector((1.0, 1.0, 1.0))
    if not has_scale_key:
        scale_d = layer.scale.copy()
    has_loc = loc_d.length > 1e-5
    has_scale = max(abs(scale_d[i] - 1.0) for i in range(3)) > 1e-5
    if not (has_loc or has_rot or has_scale):
        return None
    d = Matrix.Translation(loc_d) @ rot_mat @ Matrix.Diagonal((scale_d.x, scale_d.y, scale_d.z, 1.0))
    return d


def insert_layer(child, pivot_world, name="LM_Layer", stage="DETAIL", uid="", system_id="", context=None):
    """Splice a new controller Empty between child and child.parent without moving child."""
    ctx = context or bpy.context
    ctx.view_layer.update()

    parent = child.parent
    old_mpi = child.matrix_parent_inverse.copy()
    pw = _world_ref(parent, ctx, use_rest=True)
    rest = Matrix.Translation(Vector(pivot_world))

    layer = bpy.data.objects.new(name, None)
    layer.empty_display_type = "PLAIN_AXES"
    layer.empty_display_size = max(get_effective_size_recursive(child) * 0.45, 0.25)
    target_col = child.users_collection[0] if child.users_collection else ctx.scene.collection
    target_col.objects.link(layer)

    layer.rotation_mode = "XYZ"
    layer.parent = parent
    layer.matrix_parent_inverse = pw.inverted() if parent is not None else _I.copy()
    layer.matrix_basis = rest.copy()

    child.parent = layer
    child.matrix_parent_inverse = rest.inverted() @ ((pw @ old_mpi) if parent is not None else _I.copy())

    layer[LAYER_TAG] = True
    layer[LAYER_STAGE_TAG] = stage
    layer[LAYER_REST_TAG] = json.dumps(_mat_to_flat(rest))
    if uid:
        layer[LAYER_UID_TAG] = uid
    if system_id:
        layer["_lm_system_id"] = system_id

    ctx.view_layer.update()
    return layer


def insert_layer_at_stage(subject, pivot_world=None, name="LM_Layer", stage="DETAIL", uid="", system_id="", context=None):
    """Insert a controller layer obeying stage order:
    user parent -> PRESENTATION -> FORMATION -> PARTS -> DETAIL -> subject.
    """
    ctx = context or bpy.context
    wrap_target = get_stage_insertion_target(subject, stage=stage)
    if pivot_world is None:
        pivot_world = wrap_target.matrix_world.translation.copy()
    return insert_layer(
        wrap_target,
        pivot_world=pivot_world,
        name=name,
        stage=stage,
        uid=uid,
        system_id=system_id,
        context=ctx,
    )


def remove_layer(layer, context=None, preserve_static_edits=True, delete_empty=True):
    """Splice out a controller layer at any depth, preserving every child's local transforms.

    When preserve_static_edits=True and the layer has no animation F-curves, any static
    offset the artist placed on the controller Empty is folded into each child's
    parent_inverse so user adjustments survive removal.
    """
    ctx = context or bpy.context
    if layer is None or layer.name not in bpy.data.objects:
        return False
    ctx.view_layer.update()

    parent = layer.parent
    rest = get_rest_matrix(layer)
    static_delta = _static_edit_delta(layer, rest) if preserve_static_edits else None
    effective = (rest @ static_delta) if static_delta is not None else rest

    for ch in list(layer.children):
        if parent is not None:
            new_mpi = layer.matrix_parent_inverse @ effective @ ch.matrix_parent_inverse
            ch.parent = parent
            ch.matrix_parent_inverse = new_mpi
        else:
            if static_delta is not None:
                # No parent exists, so Blender ignores parent_inverse; fold delta into basis.
                ch_world = (effective @ ch.matrix_parent_inverse @ ch.matrix_basis)
                ch.parent = None
                ch.matrix_parent_inverse = _I.copy()
                ch.matrix_basis = ch_world
            else:
                ch.parent = None
                ch.matrix_parent_inverse = _I.copy()

    if delete_empty:
        bpy.data.objects.remove(layer, do_unlink=True)
    else:
        layer.parent = None
        layer.matrix_parent_inverse = _I.copy()

    ctx.view_layer.update()
    return True
