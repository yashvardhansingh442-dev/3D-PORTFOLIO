[← Droplet Generator](README.md) &nbsp;/&nbsp; **v1.4.8 Release Notes**

# Droplet Generator v1.4.8

Release page (expected, unverified until published): [`droplet-gen-v1.4.8`](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/releases/tag/droplet-gen-v1.4.8)

---

## Install

Requires **Blender 4.0** or later (declared minimum: Blender 4.0; tested on **Blender 5.2 LTS** only).

1. Open the **[v1.4.8 release page](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/releases/tag/droplet-gen-v1.4.8)** and download `droplet_generator.py` from **Assets** (not "Source code (zip)").
2. In Blender, go to **Edit → Preferences → Add-ons**, open the drop-down menu at the top right, and choose **Install from Disk**.
3. Select the downloaded `droplet_generator.py` file and make sure **Droplet Generator** is enabled.
4. In the 3D Viewport press **N**, open the **Droplets** tab, select a mesh, and click **Generate Droplets**.

**Upgrading from an older version:** disable and remove the old version in **Edit → Preferences → Add-ons**, restart Blender, then install the new `droplet_generator.py`.

---

## What Changed (since v1.4.1)

Based on the diff between `v1.4.1` and the current add-on source:

- **Regeneration replaces previous droplets cleanly (`remove_droplets`, `_tidy_name`):**
  - Re-running **Generate Droplets** or **Generate Animation** on the same target object (or the fallback plane) replaces its previous `Droplets` and `Droplets_Flow` objects instead of stacking `.001` duplicates and orphaned meshes.
  - Old objects are only removed after the new ones are built successfully; failed or cancelled runs leave existing droplets untouched.
  - Switching from **Flowing** back to **Stagnant** removes the previous `Droplets_Flow` object.
  - Running with both **Main Droplets** and **Microdroplets** disabled (shells only) preserves existing droplets.
- **Viewport navigation during modal generation (`_NAV_EVENTS`):**
  - Both `DROPLETS_OT_generate` and `DROPLETS_OT_generate_animation` now pass through viewport navigation events (middle-mouse orbit/pan, scroll wheel, trackpad pan/zoom, NDOF, and numpad view keys) while keeping `Esc` / right-click cancel and blocking object-editing keys mid-run.
- **Blender 5.2 Geometry Nodes compatibility (`_set_gn_input`) & minimum version:**
  - Updated Geometry Nodes modifier input assignment for Blender 5.2+ (`create_moisture_shell` and node-group inputs).
  - Raised the declared minimum Blender version from `3.0` to `4.0` (Cold Haze and Base Moisture require `NodeTree.interface`, added in Blender 4.0).
- **Flow, animation, material, and cleanup updates:**
  - Added non-blocking modal flow buffer preparation (`iter_plan_flow`, `iter_build_flow_buffers`) and `_build_animated_droplets_objects`.
  - Added `DROPLETS_OT_cleanup_unused` (`cleanup_unused_addon_data`) to purge unused add-on materials, node groups, and meshes.
  - Added `adaptive_segments`, `micro_needs_conform`, `_eevee_fallback_wanted`, `_sync_spacing`, and target material-slot integrity warnings (`_material_slots_of`, `_warn_if_target_changed`).

---

## Known Limitations

- **Tested Blender versions:** Tested on **Blender 5.2 LTS** only; Blender **4.0 – 5.1** have not been tested yet.
- **Droplet caps:** Very large or very dense surfaces can hit **Max Droplet Cap** or **Microdroplets** caps; raise them if needed.
- **Baked timing:** Animation and flow timing are fixed when generated; regenerate after changing timing settings.
- **Interactive GUI checks:** Background-mode integration checks passed on Blender 5.2 LTS, while interactive viewport navigation, `Ctrl+Z` undo, and Cycles/EEVEE viewport rendering require manual verification in the Blender GUI.
