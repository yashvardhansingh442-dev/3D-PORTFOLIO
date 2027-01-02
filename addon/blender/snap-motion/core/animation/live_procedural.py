"""Debounced live-procedural auto-updater for SnapMotion.

When `scene.snap_motion.live_procedural` is enabled, adjusting any timing,
direction, easing, or physics slider automatically schedules a coalesced
in-place update of the active motion (preserving its original start frame),
so classic and Pro motion presets respond live like modifiers.
"""

import bpy

_DEBOUNCE_SEC = 0.08
_PENDING = {"scheduled": False, "busy": False}
_PROCEDURAL_SKIP_IDS = {
    "soft_balls",
    "bubbles_on_path",
    "slideshow_b",
    "good_shapekeys",
    "gear_platform",
    "projector",
    "ice_off",
    "the_tornado",
    "mesh_gen",
    "ripples",
    "easy_grid",
    "quick_twist",
    "wave_landscape",
    "unfold",
    "trail_gen",
    "path_stream",
    "ring_fan",
}


def cancel_pending():
    """Unregister any queued live-update timer (called on unregister/reload)."""
    _PENDING["scheduled"] = False
    try:
        if bpy.app.timers.is_registered(_run_live_update):
            bpy.app.timers.unregister(_run_live_update)
    except Exception:
        pass


def _run_live_update():
    _PENDING["scheduled"] = False
    if _PENDING["busy"]:
        return None
    scene = getattr(bpy.context, "scene", None)
    if scene is None or not hasattr(scene, "snap_motion"):
        return None
    props = scene.snap_motion
    if not getattr(props, "live_procedural", False):
        return None
    pid = getattr(props, "last_preset_id", "")
    if not pid or pid in _PROCEDURAL_SKIP_IDS or getattr(props, "stack_layer", False):
        return None

    # Only update when there is a valid target (selected objects or active camera for cam presets)
    selected = list(getattr(bpy.context, "selected_objects", ()))
    if not selected and not (props.category == "CAMERA" and scene.camera is not None):
        return None

    _PENDING["busy"] = True
    orig_auto_play = props.auto_play
    try:
        # Never yank playback on/off during live slider scrubs
        props.auto_play = False
        if bpy.ops.snap_motion.reapply.poll():
            bpy.ops.snap_motion.reapply()
    except Exception:
        pass
    finally:
        props.auto_play = orig_auto_play
        _PENDING["busy"] = False
    return None


def schedule_live_update(self, context):
    """Property `update` callback — coalesces rapid slider drags into one update."""
    if _PENDING["busy"]:
        return
    if not getattr(self, "live_procedural", False):
        return
    pid = getattr(self, "last_preset_id", "")
    if not pid or pid in _PROCEDURAL_SKIP_IDS or getattr(self, "stack_layer", False):
        return
    if _PENDING["scheduled"]:
        return
    _PENDING["scheduled"] = True
    try:
        bpy.app.timers.register(_run_live_update, first_interval=_DEBOUNCE_SEC)
    except Exception:
        _PENDING["scheduled"] = False
