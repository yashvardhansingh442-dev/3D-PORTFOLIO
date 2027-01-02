"""Instance-scoped datablock ownership, fingerprinting, safe removal & rollback.

Core rule: NEVER delete a datablock because its name starts with SM_ or LM_.
Delete only when local, stamped with the owning UID/tag, not fake-user, and zero users.
"""

import hashlib
import json
import uuid

import bpy

from . import compatibility as compat

UID_TAG = "_lm_uid"
SYSTEM_TAG = "_lm_system_id"
VERSION_TAG = "_lm_version"
ROLE_TAG = "_lm_role"
GN_ID_TAG = "_lm_gn_id"
GN_VER_TAG = "_lm_gn_ver"
GN_OWNER_TAG = "_lm_gn_owner"
DATA_TAG = "_lm_fx_data"
ACTION_UID_TAG = "_lm_action_uid"
ACTION_FP_TAG = "_lm_action_fp"
ACTION_TAG = "_sm_action"
LEGACY_FP_TAG = "_sm_action_fp"


def new_uid():
    return f"lm_{uuid.uuid4().hex[:12]}"


def stamp(datablock, uid, system_id="", role="", version=1):
    """Stamp a Blender datablock with instance ownership metadata."""
    if datablock is None:
        return datablock
    datablock[UID_TAG] = uid
    if system_id:
        datablock[SYSTEM_TAG] = system_id
    if role:
        datablock[ROLE_TAG] = role
    if version:
        datablock[VERSION_TAG] = int(version)
    return datablock


def mark_owned_data(datablock, uid, system_id=""):
    """Stamp a generated mesh/curve datablock so UID cleanup and legacy FX clear both recognize it."""
    if datablock is None:
        return datablock
    datablock[UID_TAG] = uid
    datablock[DATA_TAG] = True
    if system_id:
        datablock[SYSTEM_TAG] = system_id
    return datablock


def is_local(db):
    """True only if datablock is local (not linked or library-overridden)."""
    if db is None:
        return False
    if getattr(db, "library", None) is not None:
        return False
    if getattr(db, "override_library", None) is not None:
        return False
    return True


def is_action_in_nla(action):
    """True if any datablock NLA track references this action."""
    if action is None:
        return False
    pools = (
        bpy.data.objects,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.shape_keys,
        bpy.data.materials,
        bpy.data.worlds,
        bpy.data.node_groups,
        bpy.data.curves,
        bpy.data.meshes,
        bpy.data.armatures,
    )
    for id_pool in pools:
        for db in id_pool:
            ad = getattr(db, "animation_data", None)
            if not ad:
                continue
            for tr in getattr(ad, "nla_tracks", ()):
                for st in getattr(tr, "strips", ()):
                    if getattr(st, "action", None) == action:
                        return True
    return False


def compute_action_fingerprint(target):
    """Compute a deterministic hash of all F-curves (incl. handles & modifier params) on target."""
    fcs = compat.get_action_fcurves(target)
    if not fcs:
        return ""
    payload = []
    for fc in sorted(fcs, key=lambda f: (f.data_path, f.array_index)):
        kps = [
            (
                round(float(kp.co.x), 4),
                round(float(kp.co.y), 4),
                kp.interpolation,
                kp.easing,
                kp.handle_left_type,
                kp.handle_right_type,
                round(float(kp.handle_left.x), 4),
                round(float(kp.handle_left.y), 4),
                round(float(kp.handle_right.x), 4),
                round(float(kp.handle_right.y), 4),
            )
            for kp in fc.keyframe_points
        ]
        mods = []
        for m in fc.modifiers:
            entry = [m.type]
            for attr in ("strength", "scale", "phase", "mode_before", "mode_after", "blend_type", "use_restricted_range", "frame_start", "frame_end"):
                if hasattr(m, attr):
                    v = getattr(m, attr)
                    entry.append(round(float(v), 4) if isinstance(v, float) else v)
            mods.append(entry)
        payload.append((fc.data_path, fc.array_index, kps, mods))
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()


def _fp_tag_for_target(target, base_tag):
    """Per-slot fingerprint key on Blender 4.4+/5.x layered Actions (so cam + cam.data never collide)."""
    ad = getattr(target, "animation_data", None)
    slot = getattr(ad, "action_slot", None) if ad else None
    ident = getattr(slot, "identifier", "") if slot else ""
    return f"{base_tag}_{ident}" if ident else base_tag


def record_action_ownership(target, uid=None, legacy_sm=False):
    """Stamp active Action with ownership tag + per-slot F-curve fingerprint for edit detection."""
    ad = getattr(target, "animation_data", None)
    if not ad or not ad.action:
        return ""
    action = ad.action
    fp = compute_action_fingerprint(target)
    if uid:
        action[ACTION_UID_TAG] = uid
        action[_fp_tag_for_target(target, ACTION_FP_TAG)] = fp
    if legacy_sm:
        action[ACTION_TAG] = True
        action[_fp_tag_for_target(target, LEGACY_FP_TAG)] = fp
    return fp


def is_action_customized(target, expected_fp=""):
    """Return True if an owned Action slot was modified by the user after creation."""
    ad = getattr(target, "animation_data", None)
    if not ad or not ad.action:
        return False
    action = ad.action
    stored = (
        expected_fp
        or action.get(_fp_tag_for_target(target, ACTION_FP_TAG), "")
        or action.get(_fp_tag_for_target(target, LEGACY_FP_TAG), "")
        or action.get(ACTION_FP_TAG, "")
        or action.get(LEGACY_FP_TAG, "")
    )
    if not stored:
        return False
    current = compute_action_fingerprint(target)
    return current != stored


def safe_remove_datablock(collection, db, required_tag=None, expected_uid=None):
    """Delete a datablock ONLY if local, owned, non-fake-user, and unreferenced."""
    if not is_local(db):
        return False
    if required_tag and not db.get(required_tag):
        return False
    if expected_uid and db.get(UID_TAG) != expected_uid and db.get(ACTION_UID_TAG) != expected_uid:
        return False
    if getattr(db, "use_fake_user", False):
        return False
    if getattr(db, "users", 1) != 0:
        return False
    try:
        collection.remove(db)
        return True
    except Exception:
        return False


def detach_and_keep_or_remove_action(target, uid=None, legacy_sm=False):
    """Safely detach an owned Action; preserve if user-edited, NLA-used, fake-user, or shared."""
    ad = getattr(target, "animation_data", None)
    if not ad or not ad.action:
        return "NONE"
    action = ad.action
    owned_by_uid = bool(uid and action.get(ACTION_UID_TAG) == uid)
    owned_legacy = bool(legacy_sm and action.get(ACTION_TAG))
    if not (owned_by_uid or owned_legacy):
        return "USER_OWNED"

    # Never detach or destroy if the artist modified keyframes inside the Action!
    if is_action_customized(target):
        if owned_by_uid and UID_TAG in action:
            del action[UID_TAG]
        if owned_by_uid and ACTION_UID_TAG in action:
            del action[ACTION_UID_TAG]
        if ACTION_TAG in action:
            del action[ACTION_TAG]
        action.use_fake_user = True
        if not action.name.endswith("_kept"):
            action.name = f"{action.name}_kept"
        return "KEPT_CUSTOMIZED"

    # Check foreign slots on layered Actions (4.4+ / 5.x)
    if compat.is_foreign_action_slot(ad, action):
        ad.action = None
        if not is_action_in_nla(action) and not action.use_fake_user and action.users == 0 and is_local(action):
            try:
                bpy.data.actions.remove(action)
                return "REMOVED"
            except Exception:
                pass
        return "DETACHED_SHARED_SLOTS"

    # Safe to detach now
    ad.action = None
    if is_action_in_nla(action) or action.use_fake_user or action.users > 0 or not is_local(action):
        return "DETACHED_REFERENCED"

    try:
        bpy.data.actions.remove(action)
        return "REMOVED"
    except Exception:
        return "DETACHED_ERROR"


def collect_owned_objects(uid):
    """Return all local objects stamped with uid."""
    return [o for o in bpy.data.objects if o.get(UID_TAG) == uid and is_local(o)]


def remove_instance_resources(uid, context=None):
    """Remove every resource stamped with uid in safe dependency order."""
    from ..composition import layers

    ctx = context or bpy.context
    owned_objs = collect_owned_objects(uid)
    owned_set = set(owned_objs)

    # 1. Capture candidate datablock NAMES before unlinking (never hold stale StructRNA refs!)
    candidate_actions = set()
    candidate_meshes = set()
    candidate_curves = set()
    candidate_ng = set()

    for obj in owned_objs:
        ad = getattr(obj, "animation_data", None)
        if ad and ad.action and ad.action.get(ACTION_UID_TAG) == uid:
            candidate_actions.add(ad.action.name)
        if obj.data is not None and obj.data.get(UID_TAG) == uid:
            if isinstance(obj.data, bpy.types.Mesh):
                candidate_meshes.add(obj.data.name)
            elif isinstance(obj.data, bpy.types.Curve):
                candidate_curves.add(obj.data.name)
        if obj.type == "CAMERA" and obj.data and getattr(obj.data, "animation_data", None):
            dad = obj.data.animation_data
            if dad.action and dad.action.get(ACTION_UID_TAG) == uid:
                candidate_actions.add(dad.action.name)
        for mod in list(getattr(obj, "modifiers", ())):
            if mod.type == "NODES" and mod.node_group and mod.node_group.get(GN_ID_TAG):
                candidate_ng.add(mod.node_group.name)

    # 2. Remove modifiers/constraints owned by uid on ALL objects (including user objects!)
    for obj in list(bpy.data.objects):
        if not is_local(obj):
            continue
        for mod in list(getattr(obj, "modifiers", ())):
            if uid and uid in mod.name:
                if mod.type == "NODES" and mod.node_group:
                    candidate_ng.add(mod.node_group.name)
                obj.modifiers.remove(mod)
        for con in list(getattr(obj, "constraints", ())):
            if uid and uid in con.name:
                obj.constraints.remove(con)

    # 3. Split layers vs helpers using names so removed StructRNA is never touched
    layer_names = [o.name for o in owned_objs if layers.is_layer(o)]
    helper_names = [o.name for o in owned_objs if not layers.is_layer(o)]

    for lname in layer_names:
        lobj = bpy.data.objects.get(lname)
        if lobj is not None:
            detach_and_keep_or_remove_action(lobj, uid=uid)
            layers.remove_layer(lobj, context=ctx, preserve_static_edits=True)

    # 4. Remove remaining generated helper objects (surfaces, curves, effectors)
    for hname in helper_names:
        hobj = bpy.data.objects.get(hname)
        if hobj is not None:
            detach_and_keep_or_remove_action(hobj, uid=uid)
            bpy.data.objects.remove(hobj, do_unlink=True)

    # 5. Remove unreferenced owned Actions, data blocks, and unused node groups (by name lookup)
    for aname in candidate_actions:
        act = bpy.data.actions.get(aname)
        if act is not None:
            safe_remove_datablock(bpy.data.actions, act, required_tag=ACTION_UID_TAG, expected_uid=uid)

    for mname in candidate_meshes:
        me = bpy.data.meshes.get(mname)
        if me is not None:
            safe_remove_datablock(bpy.data.meshes, me, required_tag=UID_TAG, expected_uid=uid)

    for cname in candidate_curves:
        cu = bpy.data.curves.get(cname)
        if cu is not None:
            safe_remove_datablock(bpy.data.curves, cu, required_tag=UID_TAG, expected_uid=uid)

    for gname in candidate_ng:
        ng = bpy.data.node_groups.get(gname)
        if ng is not None:
            safe_remove_datablock(bpy.data.node_groups, ng, required_tag=GN_ID_TAG)

    if ctx and getattr(ctx, "view_layer", None):
        ctx.view_layer.update()


class Transaction:
    """Staging/rollback guard for apply operations with property-level journaling."""

    def __init__(self, uid, context=None):
        self.uid = uid
        self.context = context or bpy.context
        self._committed = False
        self._prop_journal = []
        self._parent_journal = []

    def record_prop(self, datablock, attr):
        """Snapshot an RNA property on a pre-existing datablock for rollback on failure."""
        if datablock is None or not hasattr(datablock, attr):
            return
        try:
            val = getattr(datablock, attr)
            if hasattr(val, "copy"):
                val = val.copy()
            self._prop_journal.append((datablock.id_data.bl_rna.identifier, datablock.name, attr, val))
        except Exception:
            pass

    def record_parent(self, obj):
        """Snapshot object parent + matrix_parent_inverse for rollback on failure."""
        if obj is None:
            return
        pname = obj.parent.name if obj.parent else ""
        self._parent_journal.append((obj.name, pname, obj.matrix_parent_inverse.copy()))

    def __enter__(self):
        return self

    def commit(self):
        self._committed = True

    def _restore_journals(self):
        for obj_name, parent_name, mpi in reversed(self._parent_journal):
            obj = bpy.data.objects.get(obj_name)
            if obj is not None and is_local(obj):
                obj.parent = bpy.data.objects.get(parent_name) if parent_name else None
                obj.matrix_parent_inverse = mpi.copy()
        pool_map = {
            "Object": bpy.data.objects,
            "Scene": bpy.data.scenes,
            "Camera": bpy.data.cameras,
            "Action": bpy.data.actions,
            "Mesh": bpy.data.meshes,
            "Curve": bpy.data.curves,
        }
        for rna_id, db_name, attr, val in reversed(self._prop_journal):
            pool = pool_map.get(rna_id)
            db = pool.get(db_name) if pool is not None else None
            if db is not None and is_local(db) and hasattr(db, attr):
                try:
                    setattr(db, attr, val)
                except Exception:
                    pass

    def __exit__(self, exc_type, exc_val, exc_tb):
        if not self._committed:
            remove_instance_resources(self.uid, context=self.context)
            self._restore_journals()
        return False
