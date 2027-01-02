"""Clear operator — safely removes SnapMotion animations, rigs & owned FX helpers."""

import bpy

from ..core.animation import anim_utils as au
from ..core.geometry_nodes import gn_utils as gu


class SNAPMOTION_OT_clear_motion(bpy.types.Operator):
    """Remove SnapMotion animations & rigs and restore original transforms"""

    bl_idname = "snap_motion.clear_motion"
    bl_label = "Clear"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.snap_motion
        selected = list(context.selected_objects)
        target_names = [o.name for o in selected]

        # Bug 1 fix: on the Camera tab, include the active scene camera even if unselected
        if props.category == "CAMERA":
            cam = next((o for o in selected if o.type == "CAMERA"), context.scene.camera)
            if cam is not None and cam.name not in target_names:
                target_names.append(cam.name)

        if not target_names:
            self.report({"WARNING"}, "Select object(s) to clear.")
            return {"CANCELLED"}

        # Bug 3 fix: capture FX owner objects whose rig/animation was driven by the FX (e.g. Tornado)
        fx_owner_names = []
        for name in list(target_names):
            obj = bpy.data.objects.get(name)
            if obj and obj.get(gu.FX_TAG) == "the_tornado" and obj.get(gu.FX_OWNER_TAG):
                owner_name = obj[gu.FX_OWNER_TAG]
                if owner_name not in fx_owner_names:
                    fx_owner_names.append(owner_name)

        cleared = 0
        for name in target_names:
            obj = bpy.data.objects.get(name)
            if obj:
                gu.clear_fx_on_object(obj, context=context)
            obj = bpy.data.objects.get(name)
            if obj:
                au.clear_all_sm_motion(obj, context)
            cleared += 1

        for oname in fx_owner_names:
            owner = bpy.data.objects.get(oname)
            if owner:
                rig = au.find_sm_rig(owner) or owner
                if rig.get(au.PRESET_TAG) == "the_tornado":
                    au.clear_all_sm_motion(owner, context)

        self.report({"INFO"}, f"Cleared animation on {cleared} object(s)")
        return {"FINISHED"}


classes = (SNAPMOTION_OT_clear_motion,)
