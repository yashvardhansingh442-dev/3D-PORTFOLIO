"""Single compatibility layer for Blender 4.2 through 5.2+ APIs."""

import bpy


def get_action_fcurves(target):
    """Return all F-curves for target's active Action (4.x legacy & 4.4+/5.x layered Actions)."""
    if target is None:
        return []
    anim_data = getattr(target, "animation_data", None)
    if not anim_data or not anim_data.action:
        return []

    action = anim_data.action
    legacy_fc = getattr(action, "fcurves", None)
    if legacy_fc is not None:
        try:
            items = list(legacy_fc)
            if items:
                return items
        except Exception:
            pass

    slot = getattr(anim_data, "action_slot", None)
    try:
        from bpy_extras import anim_utils as bpy_anim_utils
        if slot is not None and hasattr(bpy_anim_utils, "action_get_channelbag_for_slot"):
            bag = bpy_anim_utils.action_get_channelbag_for_slot(action, slot)
            if bag is not None and hasattr(bag, "fcurves"):
                return list(bag.fcurves)
    except Exception:
        pass

    found = []
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    bag_slot = getattr(bag, "slot", None)
                    if slot is None or bag_slot is None or bag_slot == slot:
                        found.extend(bag.fcurves)
    return found


def find_fcurve(target, data_path, index=-1):
    """Find a specific F-curve by data_path and optional array index."""
    for fc in get_action_fcurves(target):
        if fc.data_path == data_path and (index == -1 or fc.array_index == index):
            return fc
    return None


def assign_action_slot_safe(anim_data, action, slot_identifier=""):
    """Safely assign an action slot on Blender 4.4+ / 5.x without raising StopIteration."""
    if anim_data is None or action is None or not hasattr(anim_data, "action_slot"):
        return False
    slots = getattr(action, "slots", None)
    if not slots:
        return False
    if slot_identifier:
        for s in slots:
            if getattr(s, "identifier", "") == slot_identifier:
                try:
                    anim_data.action_slot = s
                    return True
                except Exception:
                    return False
    if anim_data.action_slot is None and len(slots) == 1:
        try:
            anim_data.action_slot = slots[0]
            return True
        except Exception:
            return False
    return False


def is_foreign_action_slot(anim_data, action):
    """True if a layered Action (4.4+/5.x) contains slots belonging to other datablocks."""
    if action is None:
        return False
    slots = getattr(action, "slots", None)
    if not slots:
        return False
    if len(slots) > 1:
        return True
    if anim_data is None:
        return False
    cur_slot = getattr(anim_data, "action_slot", None)
    if cur_slot is not None and len(slots) == 1 and slots[0] != cur_slot:
        return True
    return False


def get_mod_input_identifier(mod, socket_name):
    """Find the modifier socket identifier (e.g., 'Socket_1') by human-readable name."""
    if not mod or not mod.node_group:
        return None
    for item in mod.node_group.interface.items_tree:
        if getattr(item, "item_type", None) == "SOCKET" and item.in_out == "INPUT" and item.name == socket_name:
            return item.identifier
    return None


def get_mod_input_socket_obj(mod, ident):
    """Return Blender 5.x typed input wrapper (mod.properties.inputs.<ident>), or None on 4.x."""
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        sock_obj = getattr(props.inputs, ident, None)
        if sock_obj is not None and hasattr(sock_obj, "value"):
            return sock_obj
    return None


def get_mod_input_anim_path(mod, socket_name):
    """Return the F-curve data_path for a GN modifier input on this Blender version."""
    ident = get_mod_input_identifier(mod, socket_name)
    if ident is None:
        return None
    if get_mod_input_socket_obj(mod, ident) is not None:
        return f'modifiers["{mod.name}"].properties.inputs.{ident}.value'
    return f'modifiers["{mod.name}"]["{ident}"]'


def set_mod_input(mod, socket_name, value):
    """Set a Geometry Nodes modifier input by socket name (Blender 4.2 - 5.2+)."""
    ident = get_mod_input_identifier(mod, socket_name)
    if ident is None:
        return None
    sock_obj = get_mod_input_socket_obj(mod, ident)
    if sock_obj is not None:
        sock_obj.value = value
        return ident
    try:
        if hasattr(mod, "keys") and ident in mod.keys():
            mod[ident] = value
            return ident
    except Exception:
        pass
    return None


def get_mod_input(mod, socket_name, default=None):
    """Read a Geometry Nodes modifier input by socket name (Blender 4.2 - 5.2+)."""
    ident = get_mod_input_identifier(mod, socket_name)
    if ident is None:
        return default
    sock_obj = get_mod_input_socket_obj(mod, ident)
    if sock_obj is not None:
        return sock_obj.value
    try:
        if hasattr(mod, "keys") and ident in mod.keys():
            return mod[ident]
    except Exception:
        pass
    return default


def keyframe_mod_input(mod, socket_name, value, frame):
    """Set and keyframe a GN modifier input by socket name (Blender 4.2 - 5.2+)."""
    ident = get_mod_input_identifier(mod, socket_name)
    if ident is None:
        return None
    sock_obj = get_mod_input_socket_obj(mod, ident)
    if sock_obj is not None:
        sock_obj.value = value
        sock_obj.keyframe_insert(data_path="value", frame=frame)
        return f'modifiers["{mod.name}"].properties.inputs.{ident}.value'
    try:
        if hasattr(mod, "keys") and ident in mod.keys():
            mod[ident] = value
            mod.keyframe_insert(data_path=f'["{ident}"]', frame=frame)
            return f'modifiers["{mod.name}"]["{ident}"]'
    except Exception:
        pass
    return None


def play_animation_safe(context, start_frame=None):
    """Start viewport playback only when a GUI screen exists."""
    if start_frame is not None and context.scene is not None:
        context.scene.frame_set(start_frame)
    screen = getattr(context, "screen", None)
    if screen is None:
        return False
    if not getattr(screen, "is_animation_playing", False):
        try:
            bpy.ops.screen.animation_play()
            return True
        except Exception:
            return False
    return True
