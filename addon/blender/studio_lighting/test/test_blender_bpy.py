"""Real Blender (bpy) integration tests for Smart Studio Lighting.

Automatically skipped in pure-Python CI where only stubs are available.
Run inside Blender with:
    blender --background --factory-startup --python-expr "import pytest, sys; sys.exit(pytest.main(['test/test_blender_bpy.py', '-v']))"
"""
import math
import os
import sys
import tempfile

import bpy

REAL_BPY = hasattr(bpy, "app")

try:
    import pytest
    pytestmark = pytest.mark.skipif(not REAL_BPY, reason="Requires real Blender bpy runtime")
    _fixture = pytest.fixture
except ImportError:
    pytest = None
    def _fixture(fn):
        return fn

if REAL_BPY:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from mathutils import Vector
    import studio_lighting as sl


@_fixture
def clean_addon_scene():
    """Fresh empty scene with Smart Studio Lighting freshly registered."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sl.register()
    yield bpy.context.scene
    try:
        sl.unregister()
    except Exception:
        pass


def _add_camera(loc, target):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.active_object
    cam.rotation_euler = (Vector(target) - cam.matrix_world.translation).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def _make_solid_image(name, rgba, size=32, colorspace="sRGB"):
    img = bpy.data.images.new(name, width=size, height=size, alpha=True)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set([rgba[0], rgba[1], rgba[2], rgba[3]] * (size * size))
    img.pack()
    return img


def _new_node_material(name):
    """Create a material with node_tree enabled (compatible with Blender 4.2 and 5.x)."""
    mat = bpy.data.materials.new(name)
    if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    return mat


def test_setup_then_remove_leaves_scene_as_it_was(clean_addon_scene):
    scene = clean_addon_scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 1.35

    orig_world = bpy.data.worlds.new("UserWorld")
    orig_world.use_fake_user = False
    scene.world = orig_world

    bpy.ops.object.light_add(type="SUN", location=(3.0, -3.0, 5.0))
    user_sun = bpy.context.active_object
    user_sun.name = "UserSun"
    user_sun.hide_render = False
    user_sun.hide_viewport = False

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    cube = bpy.context.active_object
    _add_camera((0.0, -3.5, 1.5), (0.0, 0.0, 0.5))

    orig_objects = set(o.name for o in scene.objects)
    orig_worlds = set(w.name for w in bpy.data.worlds)
    orig_mats = set(m.name for m in bpy.data.materials)

    props = scene.studio_light_props
    props.add_backdrop = True
    props.configure_color_mgmt = True
    props.mute_existing_lights = True
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    # Rig modified scene as expected
    assert scene.world.name == sl.WORLD_NAME
    assert user_sun.hide_render is True
    assert scene.view_settings.view_transform == "AgX"
    assert abs(scene.view_settings.exposure - 0.0) < 1e-5
    assert sl.RIG_COLLECTION_NAME in bpy.data.collections

    # Remove restores everything cleanly
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert scene.world == orig_world
    assert orig_world.use_fake_user is False
    assert user_sun.hide_render is False
    assert user_sun.hide_viewport is False
    assert sl.TAG_ORIGINAL_HIDE_RN not in user_sun
    assert scene.view_settings.view_transform == "Standard"
    assert scene.view_settings.look == "None"
    assert abs(scene.view_settings.exposure - 1.35) < 1e-4
    assert sl.RIG_COLLECTION_NAME not in bpy.data.collections
    assert set(o.name for o in scene.objects) == orig_objects
    assert set(w.name for w in bpy.data.worlds) == orig_worlds
    assert set(m.name for m in bpy.data.materials) == orig_mats


def test_setup_reload_remove_keeps_original_world(clean_addon_scene):
    scene = clean_addon_scene
    orig_world = bpy.data.worlds.new("SavedOriginalWorld")
    orig_world.use_fake_user = False
    scene.world = orig_world
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.75

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.0, 1.0), (0.0, 0.0, 0.5))

    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    assert "SavedOriginalWorld" in bpy.data.worlds
    assert bpy.data.worlds["SavedOriginalWorld"].use_fake_user is True

    with tempfile.TemporaryDirectory() as tmp:
        blend_path = os.path.join(tmp, "reload_check.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if not hasattr(bpy.types.Scene, "studio_light_props"):
            sl.register()
        bpy.ops.wm.open_mainfile(filepath=blend_path)

        rscene = bpy.context.scene
        assert "SavedOriginalWorld" in bpy.data.worlds
        assert bpy.ops.studio_light.remove() == {"FINISHED"}
        assert rscene.world is not None and rscene.world.name == "SavedOriginalWorld"
        assert rscene.world.use_fake_user is False
        assert rscene.view_settings.view_transform == "Filmic"
        assert rscene.view_settings.look == "Medium High Contrast"
        assert abs(rscene.view_settings.exposure - (-0.75)) < 1e-4


def test_light_aiming_preserves_target_z_offset(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=2.0, location=(0.0, 0.0, 1.0))
    _add_camera((0.0, -5.0, 1.5), (0.0, 0.0, 1.0))

    props = scene.studio_light_props
    props.preset = "DRAMATIC_HERO"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    bpy.context.view_layer.update()

    # Check TOP light points at target.z + 2.0 * 0.2 (z = 1.4), NOT center (z = 1.0)
    top_light = bpy.data.objects["SL_TOP"]
    top_aim = bpy.data.objects["SL_Aim_TOP"]
    expected_aim = Vector((0.0, 0.0, 1.4))
    assert (top_aim.matrix_world.translation - expected_aim).length < 1e-4

    # Evaluated forward emission direction (-Z) must point directly at top_aim
    forward = (top_light.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    to_aim = (top_aim.matrix_world.translation - top_light.matrix_world.translation).normalized()
    assert forward.dot(to_aim) > 0.9999


def test_live_sliders_stay_locked_to_built_preset(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))

    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    soft = sl.PRESETS["SOFT_PRODUCT"]
    world = bpy.data.worlds[sl.WORLD_NAME]
    env_bg = world.node_tree.nodes["SL_Env_Background"]
    mapping = world.node_tree.nodes["SL_Mapping"]

    # Change preset dropdown WITHOUT rebuilding, then drag live HDRI sliders!
    props.preset = "HIGH_KEY_CLEAN"
    props.hdri_strength_mult = 2.0
    props.hdri_rotation = 30.0

    # Must still reflect SOFT_PRODUCT's base HDRI strength & rotation offset!
    assert math.isclose(env_bg.inputs["Strength"].default_value, soft.hdri_strength * 2.0, rel_tol=1e-4)
    assert math.isclose(
        mapping.inputs["Rotation"].default_value[2],
        math.radians(soft.hdri_rotation_offset + 30.0),
        rel_tol=1e-4,
    )


def test_reaim_updates_target_and_aim_offset_heights(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    first = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=3.0, location=(4.0, 2.0, 1.5))
    tall = bpy.context.active_object
    _add_camera((0.0, -5.0, 1.5), (0.0, 0.0, 0.5))

    bpy.ops.object.select_all(action="DESELECT")
    first.select_set(True)
    bpy.context.view_layer.objects.active = first
    props = scene.studio_light_props
    props.preset = "DRAMATIC_HERO"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    # Select taller offset mesh and re-aim
    bpy.ops.object.select_all(action="DESELECT")
    tall.select_set(True)
    bpy.context.view_layer.objects.active = tall
    assert bpy.ops.studio_light.reaim() == {"FINISHED"}

    target = bpy.data.objects[sl.TARGET_NAME]
    top_aim = bpy.data.objects["SL_Aim_TOP"]
    assert (target.location - Vector((4.0, 2.0, 1.5))).length < 1e-4
    # Height updated to 3.0 * 0.2 = 0.6 -> world z = 2.1
    assert math.isclose(top_aim.matrix_world.translation.z, 2.1, abs_tol=1e-4)

    top_light = bpy.data.objects["SL_TOP"]
    forward = (top_light.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    to_aim = (top_aim.matrix_world.translation - top_light.matrix_world.translation).normalized()
    assert forward.dot(to_aim) > 0.9999


def test_textured_material_sensing_reads_pixels_and_orm(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, location=(0.0, 0.0, 0.4))
    hero = bpy.context.active_object
    _add_camera((0.0, -2.5, 0.8), (0.0, 0.0, 0.4))

    mat = _new_node_material("DarkTex")
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _make_solid_image("DarkAlbedo", (0.18, 0.14, 0.12, 1.0), colorspace="sRGB")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    hero.data.materials.append(mat)

    assert bpy.ops.studio_light.analyze() == {"FINISHED"}
    assert scene.studio_light_props.last_preset_key == "DARK_LUXE"
    assert "tex" in scene.studio_light_props.last_surface_info


def test_area_weighting_ignores_tiny_metal_screw(clean_addon_scene):
    scene = clean_addon_scene
    # Large 1.0m matte white body (surface area = 6.0 m^2)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    body = bpy.context.active_object
    mat_body = _new_node_material("WhiteBody")
    bsdf_b = next(n for n in mat_body.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_b.inputs["Base Color"].default_value = (0.88, 0.88, 0.88, 1.0)
    bsdf_b.inputs["Roughness"].default_value = 0.55
    body.data.materials.append(mat_body)

    # Tiny 2cm chrome screw (surface area ~0.0024 m^2 — 0.04% of total!)
    bpy.ops.mesh.primitive_cube_add(size=0.02, location=(0.5, 0.0, 0.5))
    screw = bpy.context.active_object
    mat_screw = _new_node_material("ChromeScrew")
    bsdf_s = next(n for n in mat_screw.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_s.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
    bsdf_s.inputs["Metallic"].default_value = 1.0
    bsdf_s.inputs["Roughness"].default_value = 0.08
    screw.data.materials.append(mat_screw)

    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    scene.studio_light_props.use_selected = False
    assert bpy.ops.studio_light.analyze() == {"FINISHED"}
    props = scene.studio_light_props
    assert props.last_preset_key == "HIGH_KEY_CLEAN", f"Screw skewed preset: {props.last_preset_key} ({props.last_reason})"
    assert "WhiteBody 100%" in props.last_surface_info, props.last_surface_info
    assert "bright albedo" in props.last_reason, props.last_reason


def test_striped_image_texture_2d_sampling(clean_addon_scene):
    scene = clean_addon_scene
    # 128x128 alternating 1-row black (0.0) and 1-row white (1.0) sRGB texture
    # Linear mean should be exactly 0.5 (not 0.0 or 1.0 from row-aliasing!)
    w, h = 128, 128
    px = []
    for y in range(h):
        v = 1.0 if (y % 2 == 0) else 0.0
        px.extend([v, v, v, 1.0] * w)
    img = bpy.data.images.new("StripedTex", width=w, height=h, alpha=True)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(px)
    img.pack()

    cache = {}
    rgba = sl._sample_image_rgba(img, is_color=True, cache=cache, max_samples=1024)
    assert rgba is not None
    lum = sl.linear_rgb_luminance(rgba)
    assert 0.35 <= lum <= 0.65, f"2D sampler aliased on striped texture! lum={lum}"


def test_curves_text_and_collection_instances_included(clean_addon_scene):
    scene = clean_addon_scene

    # 1. Beveled curve
    bpy.ops.curve.primitive_bezier_circle_add(radius=0.4, location=(-1.0, 0.0, 0.5))
    curve_obj = bpy.context.active_object
    curve_obj.data.bevel_depth = 0.05
    mat_c = _new_node_material("CurveMetal")
    bsdf_c = next(n for n in mat_c.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_c.inputs["Metallic"].default_value = 1.0
    bsdf_c.inputs["Roughness"].default_value = 0.2
    curve_obj.data.materials.append(mat_c)

    # 2. 3D Text (FONT)
    bpy.ops.object.text_add(location=(0.0, 0.0, 0.5))
    text_obj = bpy.context.active_object
    text_obj.data.body = "PRO"
    text_obj.data.extrude = 0.08
    text_obj.data.materials.append(mat_c)

    # 3. Collection Instance (metal cylinder stored in separate unlinked collection)
    inst_col = bpy.data.collections.new("InstAssetCol")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=1.2, location=(1.2, 0.0, 0.6))
    cyl = bpy.context.active_object
    cyl.data.materials.append(mat_c)
    # Move cyl solely into inst_col (not scene.collection!)
    for c in list(cyl.users_collection):
        c.objects.unlink(cyl)
    inst_col.objects.link(cyl)

    inst_empty = bpy.data.objects.new("HeroInstance", None)
    inst_empty.instance_type = "COLLECTION"
    inst_empty.instance_collection = inst_col
    inst_empty.location = (0.5, 0.0, 0.0)
    scene.collection.objects.link(inst_empty)

    _add_camera((0.0, -4.5, 1.2), (0.0, 0.0, 0.5))
    scene.studio_light_props.use_selected = False
    assert bpy.ops.studio_light.analyze() == {"FINISHED"}
    report = sl.analyze_scene(bpy.context, use_selected=False)
    assert report.used_fallback is False
    assert report.non_mesh_count >= 2, f"Expected curve + text counted: {report.non_mesh_count}"
    assert report.instanced_count >= 1, f"Expected collection instance counted: {report.instanced_count}"
    assert report.recommended_preset == "DRAMATIC_HERO"
    assert "metallic surface" in scene.studio_light_props.last_reason, scene.studio_light_props.last_reason


def test_per_light_toggle_and_solo_restore_states(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    scene.studio_light_props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = bpy.data.objects["SL_KEY"]
    fill = bpy.data.objects["SL_FILL"]
    rim = bpy.data.objects["SL_RIM"]

    # Mute Fill manually first
    assert bpy.ops.studio_light.toggle_light(light_name=fill.name) == {"FINISHED"}
    assert fill.hide_render is True and fill.hide_viewport is True

    # Solo Key -> only Key active
    assert bpy.ops.studio_light.solo_light(light_name=key.name) == {"FINISHED"}
    assert key.hide_render is False
    assert fill.hide_render is True and rim.hide_render is True

    # Switch Solo to Rim -> only Rim active
    assert bpy.ops.studio_light.solo_light(light_name=rim.name) == {"FINISHED"}
    assert rim.hide_render is False
    assert key.hide_render is True and fill.hide_render is True

    # Click Solo on Rim again -> exits Solo & restores exact pre-solo state (Fill STILL muted!)
    assert bpy.ops.studio_light.solo_light(light_name=rim.name) == {"FINISHED"}
    assert key.hide_render is False
    assert rim.hide_render is False
    assert fill.hide_render is True
    assert scene.studio_light_props.solo_light_name == ""


def test_custom_preset_save_load_delete_roundtrip(clean_addon_scene):
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    # Customize one light, mute another, tweak exposure
    key = bpy.data.objects["SL_KEY"]
    fill = bpy.data.objects["SL_FILL"]
    key.data.energy = 123.4
    key.data.color = (1.0, 0.25, 0.1)
    fill.hide_render = True
    fill.hide_viewport = True
    scene.view_settings.exposure = 0.65

    with tempfile.TemporaryDirectory() as tmp:
        preset_path = os.path.join(tmp, "custom_red.json")
        assert bpy.ops.studio_light.save_preset(preset_name="Custom Red", filepath=preset_path) == {"FINISHED"}
        assert os.path.isfile(preset_path)

        # Clobber everything with a completely different rig & exposure
        props.preset = "HIGH_KEY_CLEAN"
        assert bpy.ops.studio_light.setup() == {"FINISHED"}
        scene.view_settings.exposure = -1.5

        # Load custom preset back and verify exact restoration
        assert bpy.ops.studio_light.load_preset(filepath=preset_path) == {"FINISHED"}
        key2 = bpy.data.objects["SL_KEY"]
        fill2 = bpy.data.objects["SL_FILL"]
        assert math.isclose(key2.data.energy, 123.4, rel_tol=1e-3)
        assert math.isclose(key2.data.color[0], 1.0, abs_tol=1e-3)
        assert math.isclose(key2.data.color[1], 0.25, abs_tol=1e-3)
        assert fill2.hide_render is True
        assert math.isclose(scene.view_settings.exposure, 0.65, abs_tol=1e-3)


def test_auto_exposure_calibrates_and_restores_render_settings(clean_addon_scene):
    scene = clean_addon_scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 37
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.3

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0.0, 0.0, 0.5))
    sphere = bpy.context.active_object
    mat = _new_node_material("DarkSphere")
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.08, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.6
    sphere.data.materials.append(mat)
    _add_camera((0.0, -2.5, 0.8), (0.0, 0.0, 0.5))

    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    assert bpy.ops.studio_light.auto_exposure() == {"FINISHED"}

    # Render settings must be completely restored
    assert scene.render.resolution_x == 640
    assert scene.render.resolution_y == 480
    assert scene.cycles.samples == 37
    assert scene.render.image_settings.file_format == "PNG"
    assert scene.studio_light_props.last_exposure_info != ""

    # Remove Rig still restores original exposure & color management!
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert scene.view_settings.view_transform == "Standard"
    assert scene.view_settings.look == "None"
    assert math.isclose(scene.view_settings.exposure, -0.3, abs_tol=1e-4)


def test_try_all_looks_renders_previews_and_contact_sheet(clean_addon_scene):
    scene = clean_addon_scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 19
    scene.render.resolution_x = 320
    scene.render.resolution_y = 240

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, location=(0.0, 0.0, 0.45), segments=32, ring_count=16)
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    mat = _new_node_material("HeroMetal")
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.85, 0.62, 0.28, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.9
    bsdf.inputs["Roughness"].default_value = 0.22
    obj.data.materials.append(mat)
    _add_camera((0.0, -2.4, 0.8), (0.0, 0.0, 0.45))

    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    props.preview_resolution = 128
    props.preview_samples = 6
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    assert bpy.ops.studio_light.try_all_looks() == {"FINISHED"}
    assert props.has_look_previews is True
    assert os.path.isfile(props.last_contact_sheet_path)
    out_dir = os.path.dirname(props.last_contact_sheet_path)
    for key in sl.PRESETS:
        assert os.path.isfile(os.path.join(out_dir, f"preview_{key.lower()}.png"))

    # Render settings and original preset restored cleanly
    assert scene.render.resolution_x == 320
    assert scene.render.resolution_y == 240
    assert scene.cycles.samples == 19
    assert props.preset == "SOFT_PRODUCT"


def test_auto_camera_framing_and_restore(clean_addon_scene):
    scene = clean_addon_scene
    orig_cam = _add_camera((10.0, -10.0, 6.0), (0.0, 0.0, 0.0))
    orig_cam.name = "UserOriginalCam"
    scene.camera = orig_cam

    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=1.6, location=(0.0, 0.0, 0.8))
    props = scene.studio_light_props
    props.camera_lens_mm = 85.0

    # Test all 3 framing angles
    for angle in ("FRONT", "THREE_QUARTER", "TOP_DOWN"):
        props.camera_angle = angle
        assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
        cam = scene.camera
        assert cam is not None and cam.name == sl.CAMERA_NAME
        assert cam.data.lens == 85.0
        # Camera must aim at subject center (0, 0, 0.8)
        fwd = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        to_center = (Vector((0.0, 0.0, 0.8)) - cam.matrix_world.translation).normalized()
        assert fwd.dot(to_center) > 0.9999

    # Running setup afterwards should keep the auto camera framed cleanly
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    assert scene.camera is not None and scene.camera.name == sl.CAMERA_NAME
    assert sl.CAMERA_NAME in bpy.data.objects

    # Remove Rig MUST restore UserOriginalCam and clean up StudioLight_Camera
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert scene.camera == orig_cam
    assert sl.CAMERA_NAME not in bpy.data.objects
    assert sl.CAMERA_NAME not in bpy.data.cameras


def test_video_output_and_manual_edits_survive_auto_exposure_and_try_all_looks(clean_addon_scene):
    scene = clean_addon_scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.render.resolution_x = 128
    scene.render.resolution_y = 128

    # Configure Blender 5.x VIDEO / FFmpeg output before calling any add-on operator
    ims = scene.render.image_settings
    if hasattr(ims, "media_type"):
        ims.media_type = "VIDEO"
    else:
        ims.file_format = "FFMPEG"

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, location=(0.0, 0.0, 0.4))
    props = scene.studio_light_props
    props.preview_resolution = 64
    props.preview_samples = 2

    # 1. Frame Camera FIRST, then One-Click Studio Light (must NOT delete auto camera!)
    assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    assert scene.camera is not None and scene.camera.name == sl.CAMERA_NAME

    # 2. Auto Exposure with VIDEO/FFmpeg output (must NOT crash, must restore VIDEO/FFMPEG)
    assert bpy.ops.studio_light.auto_exposure() == {"FINISHED"}
    if hasattr(ims, "media_type"):
        assert ims.media_type == "VIDEO"
    assert ims.file_format == "FFMPEG"

    # 3. Manual light edit (1234 W) must survive Try All Looks, AND VIDEO/FFmpeg must restore!
    bpy.data.objects["SL_KEY"].data.energy = 1234.0
    assert bpy.ops.studio_light.try_all_looks() == {"FINISHED"}
    assert math.isclose(bpy.data.objects["SL_KEY"].data.energy, 1234.0, rel_tol=1e-3)
    assert scene.camera is not None and scene.camera.name == sl.CAMERA_NAME
    if hasattr(ims, "media_type"):
        assert ims.media_type == "VIDEO"
    assert ims.file_format == "FFMPEG"


def test_bug1_user_objects_in_rig_collection_never_deleted(clean_addon_scene):
    """Regression test: user objects dragged into Studio_Light_Rig survive rebuild and Remove Rig."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    hero = bpy.context.active_object
    hero.name = "HeroAsset"
    bpy.ops.object.light_add(type="POINT", location=(2.0, 0.0, 2.0))
    user_pt = bpy.context.active_object
    user_pt.name = "UserAccentLight"
    user_pt.hide_render = False
    user_pt.hide_viewport = False

    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    rig_col = scene.studio_light_props.rig_collection
    assert rig_col is not None

    # Drag both a user mesh and user light directly into the rig collection!
    for uobj in (hero, user_pt):
        for c in list(uobj.users_collection):
            c.objects.unlink(uobj)
        rig_col.objects.link(uobj)

    # Rebuild rig -> both user objects must survive and be moved back to scene root
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    assert "HeroAsset" in bpy.data.objects
    assert "UserAccentLight" in bpy.data.objects
    assert "HeroAsset" in scene.collection.objects
    assert "UserAccentLight" in scene.collection.objects
    assert "HeroAsset" not in rig_col.objects

    # Put user mesh back into rig_col again and click Remove Rig -> must STILL survive!
    scene.collection.objects.unlink(hero)
    rig_col.objects.link(hero)
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert "HeroAsset" in bpy.data.objects
    assert "HeroAsset" in scene.collection.objects
    assert "UserAccentLight" in bpy.data.objects


def test_bug2_separate_rigs_per_scene(clean_addon_scene):
    """Regression test: Scene A and Scene B each own an isolated rig, world, camera, and target."""
    scene_a = clean_addon_scene
    scene_a.name = "SceneA"
    world_a_orig = bpy.data.worlds.new("WorldA_Orig")
    scene_a.world = world_a_orig
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    bpy.context.scene.studio_light_props.preset = "SOFT_PRODUCT"
    bpy.context.scene.studio_light_props.add_backdrop = True
    assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    col_a = scene_a.studio_light_props.rig_collection
    world_a = scene_a.studio_light_props.rig_world
    cam_a = scene_a.studio_light_props.rig_camera
    assert col_a is not None and world_a is not None and cam_a is not None

    # Create Scene B and switch to it
    scene_b = bpy.data.scenes.new("SceneB")
    bpy.context.window.scene = scene_b
    world_b_orig = bpy.data.worlds.new("WorldB_Orig")
    scene_b.world = world_b_orig
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, location=(5.0, 0.0, 0.6))
    scene_b.studio_light_props.preset = "DRAMATIC_HERO"
    scene_b.studio_light_props.add_backdrop = True
    assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    col_b = scene_b.studio_light_props.rig_collection
    world_b = scene_b.studio_light_props.rig_world
    cam_b = scene_b.studio_light_props.rig_camera
    assert col_b is not None and col_b != col_a
    assert world_b is not None and world_b != world_a
    assert cam_b is not None and cam_b != cam_a

    # Removing rig in Scene B must NOT touch Scene A's rig, world, or camera!
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert scene_b.world == world_b_orig
    assert col_a.name in bpy.data.collections
    assert scene_a.world == world_a
    assert scene_a.camera == cam_a
    assert len(sl._collect_managed_lights(scene_a)) >= 3

    # Switch back to Scene A and verify its own clean remove
    bpy.context.window.scene = scene_a
    assert bpy.ops.studio_light.remove() == {"FINISHED"}
    assert scene_a.world == world_a_orig


def test_bug3_try_all_looks_leaves_scene_unchanged_without_prior_rig(clean_addon_scene):
    """Regression test: Try All Looks on an unrigged scene restores world, lights, color mgmt, and analysis."""
    scene = clean_addon_scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 11
    scene.render.resolution_x = 128
    scene.render.resolution_y = 96
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.45

    orig_world = bpy.data.worlds.new("PristineWorld")
    orig_world.use_fake_user = False
    scene.world = orig_world

    bpy.ops.object.light_add(type="SUN", location=(4.0, -4.0, 5.0))
    sun = bpy.context.active_object
    sun.name = "PristineSun"
    sun.hide_render = False
    sun.hide_viewport = False

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -2.8, 0.9), (0.0, 0.0, 0.5))

    props = scene.studio_light_props
    props.preview_resolution = 64
    props.preview_samples = 2
    props.preset = "AUTO"
    assert props.has_analysis is False

    orig_objs = set(o.name for o in scene.objects)
    orig_worlds = set(w.name for w in bpy.data.worlds)

    assert bpy.ops.studio_light.try_all_looks() == {"FINISHED"}

    # Previews generated, AND scene completely restored as if Try All Looks never touched it!
    assert props.has_look_previews is True
    assert scene.studio_light_props.rig_collection is None
    assert scene.world == orig_world
    assert orig_world.use_fake_user is False
    assert sun.hide_render is False and sun.hide_viewport is False
    assert scene.view_settings.view_transform == "Filmic"
    assert scene.view_settings.look == "Medium High Contrast"
    assert math.isclose(scene.view_settings.exposure, -0.45, abs_tol=1e-4)
    assert props.has_analysis is False
    assert props.preset == "AUTO"
    assert scene.render.resolution_x == 128 and scene.render.resolution_y == 96
    assert scene.cycles.samples == 11
    assert set(o.name for o in scene.objects) == orig_objs
    assert set(w.name for w in bpy.data.worlds) == orig_worlds


def test_bug4_custom_light_colors_not_lost_on_live_sliders(clean_addon_scene):
    """Regression test: manual per-light color edits & loaded preset colors survive Intensity & Warmth sliders."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    custom_magenta = (0.95, 0.12, 0.85)
    key.data.color = custom_magenta

    # Dragging Intensity must detect manual color edit and NEVER overwrite it!
    props.intensity_mult = 2.0
    assert math.isclose(key.data.color[0], custom_magenta[0], abs_tol=1e-3)
    assert math.isclose(key.data.color[1], custom_magenta[1], abs_tol=1e-3)
    assert math.isclose(key.data.color[2], custom_magenta[2], abs_tol=1e-3)

    # Dragging Warmth must preserve the manually edited KEY light color while warming FILL!
    fill = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "FILL")
    fill_before_r = float(fill.data.color[0])
    props.warmth = 0.8
    assert math.isclose(key.data.color[0], custom_magenta[0], abs_tol=1e-3)
    assert math.isclose(key.data.color[1], custom_magenta[1], abs_tol=1e-3)
    assert math.isclose(key.data.color[2], custom_magenta[2], abs_tol=1e-3)
    assert float(fill.data.color[0]) >= fill_before_r

    # Save & reload custom preset -> custom color STILL survives dragging Intensity!
    with tempfile.TemporaryDirectory() as tmp:
        pfile = os.path.join(tmp, "magenta_key.json")
        assert bpy.ops.studio_light.save_preset(preset_name="Magenta Key", filepath=pfile) == {"FINISHED"}
        assert bpy.ops.studio_light.load_preset(filepath=pfile) == {"FINISHED"}
        props.intensity_mult = 1.5
        key2 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
        assert math.isclose(key2.data.color[0], custom_magenta[0], abs_tol=1e-3)
        assert math.isclose(key2.data.color[1], custom_magenta[1], abs_tol=1e-3)
        assert math.isclose(key2.data.color[2], custom_magenta[2], abs_tol=1e-3)


def test_bug5_preset_name_collisions_do_not_overwrite(clean_addon_scene):
    """Regression test: distinct names sharing a slug ('Look A!' vs 'Look A?') save to separate files."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    with tempfile.TemporaryDirectory() as tmp:
        orig_presets_fn = sl.presets.get_custom_preset_dir
        orig_ops_fn = sl.operators.get_custom_preset_dir
        sl.presets.get_custom_preset_dir = lambda create=False: tmp
        sl.operators.get_custom_preset_dir = lambda create=False: tmp
        try:
            key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
            key.data.energy = 111.0
            assert bpy.ops.studio_light.save_preset(preset_name="Look A!") == {"FINISHED"}

            key.data.energy = 222.0
            assert bpy.ops.studio_light.save_preset(preset_name="Look A?") == {"FINISHED"}

            entries = sl.list_custom_presets()
            assert len(entries) == 2, f"Expected 2 presets, got {entries}"
            names = {e[1] for e in entries}
            assert names == {"Look A!", "Look A?"}

            # Verify both presets retain their distinct saved energies when loaded back
            by_name = {name: slug for slug, name, _ in entries}
            assert bpy.ops.studio_light.load_preset(preset_id=by_name["Look A!"]) == {"FINISHED"}
            k1 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
            assert math.isclose(k1.data.energy, 111.0, rel_tol=1e-3)

            assert bpy.ops.studio_light.load_preset(preset_id=by_name["Look A?"]) == {"FINISHED"}
            k2 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
            assert math.isclose(k2.data.energy, 222.0, rel_tol=1e-3)
        finally:
            sl.presets.get_custom_preset_dir = orig_presets_fn
            sl.operators.get_custom_preset_dir = orig_ops_fn


def test_try_all_looks_restores_rig_transforms_and_clears_created_lights(clean_addon_scene):
    """Phase 1 finish: Try All Looks restores moved/scaled rig transforms & removes created lights if none existed."""
    scene = clean_addon_scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.render.resolution_x = 64
    scene.render.resolution_y = 64

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, location=(0.0, 0.0, 0.4))
    props = scene.studio_light_props
    props.preview_resolution = 64
    props.preview_samples = 2

    # Case A: Frame Camera only (NO lights beforehand) -> Try All Looks must remove created lights, keep camera!
    assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
    assert len(sl._collect_managed_lights(scene)) == 0
    assert bpy.ops.studio_light.try_all_looks() == {"FINISHED"}
    assert len(sl._collect_managed_lights(scene)) == 0
    assert scene.camera is not None and scene.camera.name == sl.CAMERA_NAME

    # Case B: Existing rig with manually moved/rotated/scaled light & custom energy/color
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    custom_loc = Vector((3.25, -1.75, 4.5))
    custom_rot = (0.4, -0.2, 1.1)
    custom_scale = Vector((1.5, 2.0, 1.0))
    key.location = custom_loc
    key.rotation_euler = custom_rot
    key.scale = custom_scale
    key.data.energy = 777.0
    key.data.color = (0.2, 0.9, 0.4)

    assert bpy.ops.studio_light.try_all_looks() == {"FINISHED"}
    key_after = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    assert (key_after.location - custom_loc).length < 1e-4
    assert math.isclose(key_after.rotation_euler.x, custom_rot[0], abs_tol=1e-4)
    assert math.isclose(key_after.rotation_euler.z, custom_rot[2], abs_tol=1e-4)
    assert (key_after.scale - custom_scale).length < 1e-4
    assert math.isclose(key_after.data.energy, 777.0, rel_tol=1e-3)
    assert math.isclose(key_after.data.color[1], 0.9, abs_tol=1e-3)


def test_intensity_and_warmth_preserve_manual_light_power(clean_addon_scene):
    """Moving Warmth keeps a manual 999 W light at 999 W; Intensity scales it proportionally."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    key.data.energy = 999.0

    # Moving Warmth must NOT touch light energy
    props.warmth = 0.65
    assert math.isclose(key.data.energy, 999.0, rel_tol=1e-4)

    # Moving Intensity from 1.0 -> 2.0 must scale 999 W -> 1998 W (not reset to default)
    props.intensity_mult = 2.0
    assert math.isclose(key.data.energy, 1998.0, rel_tol=1e-3)

    # Moving Intensity back 2.0 -> 1.0 returns cleanly to 999 W
    props.intensity_mult = 1.0
    assert math.isclose(key.data.energy, 999.0, rel_tol=1e-3)


def test_presets_save_and_restore_light_transforms_relative_to_subject(clean_addon_scene):
    """Saved presets restore each light's position/rotation/scale relative to the subject target."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    cube = bpy.context.active_object
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    target = props.rig_target
    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    rel_offset = Vector((2.75, -1.5, 3.25))
    key.location = target.location + rel_offset
    key.rotation_euler = (0.35, -0.15, 0.9)
    key.scale = Vector((1.4, 0.8, 1.2))

    with tempfile.TemporaryDirectory() as tmp:
        pfile = os.path.join(tmp, "moved_key.json")
        assert bpy.ops.studio_light.save_preset(preset_name="Moved Key", filepath=pfile) == {"FINISHED"}

        # Move subject by (+4, +2, 0) and load preset -> light should follow subject at rel_offset
        shift = Vector((4.0, 2.0, 0.0))
        cube.location = cube.location + shift
        bpy.context.view_layer.update()
        assert bpy.ops.studio_light.load_preset(filepath=pfile) == {"FINISHED"}

        new_target = props.rig_target
        key2 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
        actual_rel = key2.location - new_target.location
        assert (actual_rel - rel_offset).length < 1e-3, f"Expected rel {rel_offset}, got {actual_rel}"
        assert math.isclose(key2.rotation_euler.x, 0.35, abs_tol=1e-3)
        assert math.isclose(key2.rotation_euler.z, 0.9, abs_tol=1e-3)
        assert (key2.scale - Vector((1.4, 0.8, 1.2))).length < 1e-3


def test_presets_save_and_restore_camera_settings(clean_addon_scene):
    """Saved presets preserve auto camera angle, focal length (e.g. 50 mm), and framing margin."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.camera_angle = "FRONT"
    props.camera_lens_mm = 50.0
    props.camera_margin = 1.45
    assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    with tempfile.TemporaryDirectory() as tmp:
        pfile = os.path.join(tmp, "cam_50mm.json")
        assert bpy.ops.studio_light.save_preset(preset_name="Cam 50mm", filepath=pfile) == {"FINISHED"}

        # Change camera settings to 85 mm three-quarter
        props.camera_angle = "THREE_QUARTER"
        props.camera_lens_mm = 85.0
        props.camera_margin = 1.25
        assert bpy.ops.studio_light.frame_camera() == {"FINISHED"}
        assert math.isclose(props.rig_camera.data.lens, 85.0, abs_tol=1e-3)

        # Load preset -> must restore 50 mm, FRONT, 1.45
        assert bpy.ops.studio_light.load_preset(filepath=pfile) == {"FINISHED"}
        assert props.camera_angle == "FRONT"
        assert math.isclose(props.camera_lens_mm, 50.0, abs_tol=1e-3)
        assert math.isclose(props.camera_margin, 1.45, abs_tol=1e-3)
        assert props.rig_camera is not None
        assert math.isclose(props.rig_camera.data.lens, 50.0, abs_tol=1e-3)


def test_old_preset_json_without_transform_or_camera_fields_loads_cleanly(clean_addon_scene):
    """Backwards compatibility: older JSON presets missing rel_location/rotation/scale/camera_* still load."""
    import json

    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))

    legacy_payload = {
        "schema_version": 1,
        "name": "Legacy Look",
        "settings": {
            "preset": "SOFT_PRODUCT",
            "intensity_mult": 1.2,
            "warmth": 0.1,
            "contrast": 0.0,
        },
        "lights": [
            {
                "role": "KEY",
                "energy": 450.0,
                "color": [1.0, 0.95, 0.9],
                "hide_render": False,
                "hide_viewport": False,
            }
        ],
    }

    with tempfile.TemporaryDirectory() as tmp:
        pfile = os.path.join(tmp, "legacy.json")
        with open(pfile, "w", encoding="utf-8") as f:
            json.dump(legacy_payload, f)
        assert bpy.ops.studio_light.load_preset(filepath=pfile) == {"FINISHED"}
        key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
        assert math.isclose(key.data.energy, 450.0, rel_tol=1e-3)


def test_contrast_slider_updates_rig_live(clean_addon_scene):
    """Moving Contrast updates KEY/FILL energy and KEY spread live without calling setup()."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    fill = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "FILL")
    key_e0 = float(key.data.energy)
    fill_e0 = float(fill.data.energy)
    key_spread0 = float(key.data.spread)

    props.contrast = 0.8
    assert float(key.data.energy) > key_e0
    assert float(fill.data.energy) < fill_e0
    assert float(key.data.spread) < key_spread0


def test_rebuild_keep_light_positions_option(clean_addon_scene):
    """Rebuild preserves moved light transforms when keep_light_positions=True and resets when False."""
    scene = clean_addon_scene
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    _add_camera((0.0, -3.5, 1.2), (0.0, 0.0, 0.5))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    default_loc = key.location.copy()
    moved_loc = default_loc + Vector((1.75, 0.85, 1.1))
    key.location = moved_loc

    # Default True: rebuild keeps moved position
    props.keep_light_positions = True
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    key2 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    assert (key2.location - moved_loc).length < 1e-4

    # False: rebuild resets back to default position
    props.keep_light_positions = False
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    key3 = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    assert (key3.location - default_loc).length < 1e-4


def test_exposure_stops_never_compound_per_light_and_per_product(clean_addon_scene):
    """Step 2: energy = base * 2**stops never compounds across repeated stop changes."""
    scene = clean_addon_scene
    # Create 3 cans: blue left, red center, yellow right
    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.12, location=(-0.12, 0.0, 0.06))
    can_blue = bpy.context.active_object
    can_blue.name = "Can_Blue"

    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.12, location=(0.0, 0.0, 0.06))
    can_red = bpy.context.active_object
    can_red.name = "Can_Red"

    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.12, location=(0.12, 0.0, 0.06))
    can_yellow = bpy.context.active_object
    can_yellow.name = "Can_Yellow"

    _add_camera((0.0, -0.55, 0.14), (0.0, 0.0, 0.06))
    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    key = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    fill = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "FILL")
    base_key = float(key[sl.TAG_KEY_RATIO])
    base_fill = float(fill[sl.TAG_KEY_RATIO])

    # A. Per-light non-compounding stop offsets (repeated tweaks must NEVER compound)
    for stops in (0.7, 1.0, -0.5, 0.0):
        key.sl_exposure_stops = stops
        expected = base_key * (2.0 ** stops) * props.intensity_mult
        assert math.isclose(key.data.energy, expected, rel_tol=1e-4), (
            f"At {stops} stops: expected {expected}, got {key.data.energy}"
        )

    # B. Per-product Sync & non-compounding stops (yellow +0.7 -> +1.0, red key -0.5)
    for obj in (can_blue, can_red, can_yellow):
        obj.select_set(True)
    assert bpy.ops.studio_light.sync_products() == {"FINISHED"}
    assert len(props.product_items) == 3

    by_label = {item.label: item for item in props.product_items}
    red_item = by_label["Can_Red"]
    yellow_item = by_label["Can_Yellow"]

    # Assign TAG_PRODUCT_KEY on KEY/FILL to simulate red & yellow product lights (ready for Step 1)
    key[sl.TAG_PRODUCT_KEY] = red_item.product_key
    fill[sl.TAG_PRODUCT_KEY] = yellow_item.product_key

    # Red KEY -0.5 stop repeatedly must never compound
    for _ in range(3):
        red_item.key_exposure_stops = -0.5
    assert math.isclose(key.data.energy, base_key * (2.0 ** -0.5), rel_tol=1e-4)

    # Yellow +0.7 then +1.0 stop must always be exact from base_fill
    yellow_item.exposure_stops = 0.7
    assert math.isclose(fill.data.energy, base_fill * (2.0 ** 0.7), rel_tol=1e-4)
    yellow_item.exposure_stops = 1.0
    assert math.isclose(fill.data.energy, base_fill * (2.0 ** 1.0), rel_tol=1e-4)

    # Reset restores all offsets to 0.0 and exact base watts
    assert bpy.ops.studio_light.reset_product_stops() == {"FINISHED"}
    assert math.isclose(key.data.energy, base_key, rel_tol=1e-4)
    assert math.isclose(fill.data.energy, base_fill, rel_tol=1e-4)
    assert key.sl_exposure_stops == 0.0
    assert all(it.exposure_stops == 0.0 and it.key_exposure_stops == 0.0 for it in props.product_items)

    # C. Setting stops when contrast != 0.0 at setup must NOT double-apply contrast
    props.contrast = 0.8
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    key_c = next(o for o in sl._collect_managed_lights(scene) if o.get(sl.TAG_ROLE) == "KEY")
    built_key_e = float(key_c.data.energy)
    key_c.sl_exposure_stops = 1.0
    assert math.isclose(key_c.data.energy, built_key_e * 2.0, rel_tol=1e-4)
    key_c.sl_exposure_stops = 0.0
    assert math.isclose(key_c.data.energy, built_key_e, rel_tol=1e-4)


def test_per_product_rigs_shared_key_side_and_stops(clean_addon_scene):
    """Step 1 + Step 2: 3-can scene gets matching per-product rigs, shared key side, bbox scaling, and stops."""
    scene = clean_addon_scene
    # Blue left, Red center hero (taller/larger), Yellow right
    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.12, location=(-0.18, 0.0, 0.06))
    can_blue = bpy.context.active_object
    can_blue.name = "Can_Blue"

    bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=0.20, location=(0.0, 0.0, 0.10))
    can_red = bpy.context.active_object
    can_red.name = "Can_Red"

    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.12, location=(0.18, 0.0, 0.06))
    can_yellow = bpy.context.active_object
    can_yellow.name = "Can_Yellow"

    _add_camera((0.0, -0.75, 0.16), (0.0, 0.0, 0.08))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (can_blue, can_red, can_yellow):
        obj.select_set(True)

    props = scene.studio_light_props
    props.preset = "SOFT_PRODUCT"
    props.per_product_mode = True
    assert bpy.ops.studio_light.setup() == {"FINISHED"}

    # 3 products x 3 lights (KEY, FILL, RIM) = 9 managed lights
    lights = sl._collect_managed_lights(scene)
    assert len(lights) == 9, f"Expected 9 lights, got {len(lights)}"
    assert len(props.product_items) == 3

    by_label = {item.label: item for item in props.product_items}
    keys = {}
    targets = {}
    col = sl.rig._get_rig_collection(scene)
    for lbl, obj in (("Can_Blue", can_blue), ("Can_Red", can_red), ("Can_Yellow", can_yellow)):
        pkey = by_label[lbl].product_key
        key_l = next(o for o in lights if o.get(sl.TAG_PRODUCT_KEY) == pkey and o.get(sl.TAG_ROLE) == "KEY")
        tgt = next(o for o in col.objects if o.get(sl.TAG_PRODUCT_KEY) == pkey and o.get(sl.TAG_ROLE) == "TARGET")
        keys[lbl] = key_l
        targets[lbl] = tgt
        # Target sits at each can's center
        assert (tgt.location - obj.location).length < 1e-3

    # Shared key side: normalized KEY->target vectors must match across all 3 cans!
    dirs = {}
    dists = {}
    for lbl in ("Can_Blue", "Can_Red", "Can_Yellow"):
        v = keys[lbl].location - targets[lbl].location
        dists[lbl] = v.length
        dirs[lbl] = v.normalized()
    assert dirs["Can_Blue"].dot(dirs["Can_Red"]) > 0.9999
    assert dirs["Can_Blue"].dot(dirs["Can_Yellow"]) > 0.9999

    # Larger red hero can has a larger light distance scaled from its own bounding box
    assert dists["Can_Red"] > dists["Can_Blue"] * 1.4
    assert math.isclose(dists["Can_Blue"], dists["Can_Yellow"], rel_tol=1e-4)

    # Apply Step 2 starting test values: yellow +0.7 -> +1.0, red key -0.5
    yellow_key = keys["Can_Yellow"]
    red_key = keys["Can_Red"]
    yellow_base = float(yellow_key[sl.TAG_KEY_RATIO])
    red_base = float(red_key[sl.TAG_KEY_RATIO])

    by_label["Can_Yellow"].exposure_stops = 0.7
    assert math.isclose(yellow_key.data.energy, yellow_base * (2.0 ** 0.7), rel_tol=1e-4)
    by_label["Can_Yellow"].exposure_stops = 1.0
    assert math.isclose(yellow_key.data.energy, yellow_base * 2.0, rel_tol=1e-4)

    by_label["Can_Red"].key_exposure_stops = -0.5
    assert math.isclose(red_key.data.energy, red_base * (2.0 ** -0.5), rel_tol=1e-4)

    # Re-running setup replaces add-on objects cleanly (no duplicates!), preserves stops & user cans
    assert bpy.ops.studio_light.setup() == {"FINISHED"}
    lights2 = sl._collect_managed_lights(scene)
    assert len(lights2) == 9
    assert "Can_Blue" in bpy.data.objects
    assert "Can_Red" in bpy.data.objects
    assert "Can_Yellow" in bpy.data.objects
    by_label2 = {item.label: item for item in props.product_items}
    assert math.isclose(by_label2["Can_Yellow"].exposure_stops, 1.0, rel_tol=1e-4)
    assert math.isclose(by_label2["Can_Red"].key_exposure_stops, -0.5, rel_tol=1e-4)


if __name__ == "__main__":
    if not REAL_BPY:
        print("Run this file inside Blender: blender --background --factory-startup --python test_blender_bpy.py")
        sys.exit(1)
    import traceback

    tests = [
        test_setup_then_remove_leaves_scene_as_it_was,
        test_setup_reload_remove_keeps_original_world,
        test_light_aiming_preserves_target_z_offset,
        test_live_sliders_stay_locked_to_built_preset,
        test_reaim_updates_target_and_aim_offset_heights,
        test_textured_material_sensing_reads_pixels_and_orm,
        test_area_weighting_ignores_tiny_metal_screw,
        test_striped_image_texture_2d_sampling,
        test_curves_text_and_collection_instances_included,
        test_per_light_toggle_and_solo_restore_states,
        test_custom_preset_save_load_delete_roundtrip,
        test_auto_exposure_calibrates_and_restores_render_settings,
        test_try_all_looks_renders_previews_and_contact_sheet,
        test_auto_camera_framing_and_restore,
        test_video_output_and_manual_edits_survive_auto_exposure_and_try_all_looks,
        test_bug1_user_objects_in_rig_collection_never_deleted,
        test_bug2_separate_rigs_per_scene,
        test_bug3_try_all_looks_leaves_scene_unchanged_without_prior_rig,
        test_bug4_custom_light_colors_not_lost_on_live_sliders,
        test_bug5_preset_name_collisions_do_not_overwrite,
        test_try_all_looks_restores_rig_transforms_and_clears_created_lights,
        test_intensity_and_warmth_preserve_manual_light_power,
        test_presets_save_and_restore_light_transforms_relative_to_subject,
        test_presets_save_and_restore_camera_settings,
        test_old_preset_json_without_transform_or_camera_fields_loads_cleanly,
        test_contrast_slider_updates_rig_live,
        test_rebuild_keep_light_positions_option,
        test_exposure_stops_never_compound_per_light_and_per_product,
        test_per_product_rigs_shared_key_side_and_stops,
    ]
    failed = 0
    for fn in tests:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sl.register()
        try:
            fn(bpy.context.scene)
            print(f"[PASS] {fn.__name__}")
        except Exception:
            failed += 1
            print(f"[FAIL] {fn.__name__}")
            traceback.print_exc()
        finally:
            try:
                sl.unregister()
            except Exception:
                pass
    print(f"=== {len(tests) - failed}/{len(tests)} real Blender tests passed ===")
    sys.exit(1 if failed else 0)
