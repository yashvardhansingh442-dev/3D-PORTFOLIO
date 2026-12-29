import os
import tomllib

import pytest

import bpy

import studio_lighting as sl

REAL_BPY = hasattr(bpy, "app")
ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_bl_info_and_presets_valid():
    assert sl.bl_info["name"] == "Smart Studio Lighting"
    assert sl.bl_info["category"] == "Lighting"
    assert len(sl.PRESETS) >= 6
    for key, preset in sl.PRESETS.items():
        assert preset.key == key
        assert len(preset.lights) >= 3
        assert preset.hdri_file in sl.BUILTIN_HDRI_FILES


def test_manifest_permissions_and_version_match():
    manifest_path = os.path.join(ADDON_ROOT, "blender_manifest.toml")
    with open(manifest_path, "rb") as f:
        data = tomllib.load(f)
    bl_ver = ".".join(str(x) for x in sl.bl_info["version"])
    assert data["id"] == "studio_lighting"
    assert data["version"] == bl_ver
    assert data["type"] == "add-on"
    assert data["blender_version_min"] == "4.2.0"
    assert "permissions" in data and "files" in data["permissions"]
    files_perm = data["permissions"]["files"].strip()
    assert 10 < len(files_perm) <= 64, f"Blender requires files permission <= 64 chars, got {len(files_perm)}"
    assert files_perm[-1].isalnum(), "Blender requires files permission not to end with punctuation"


def test_single_stubs_file_only():
    matches = []
    for dirpath, _, filenames in os.walk(ADDON_ROOT):
        if "__pycache__" in dirpath:
            continue
        for fn in filenames:
            if "stubs" in fn.lower() and fn.endswith(".py"):
                matches.append(os.path.relpath(os.path.join(dirpath, fn), ADDON_ROOT))
    assert matches == [os.path.join("stubs", "blender_stubs.py")], f"Duplicate stubs found: {matches}"


@pytest.mark.skipif(REAL_BPY, reason="Uses stub-only bpy.utils._registered tracker")
def test_register_and_unregister_roundtrip():
    sl.register()
    assert hasattr(bpy.types.Scene, "studio_light_props")
    assert len(bpy.utils._registered) == len(sl.CLASSES)

    sl.unregister()
    assert not hasattr(bpy.types.Scene, "studio_light_props")
    assert len(bpy.utils._registered) == 0


def test_preset_enum_matches_presets():
    enum_keys = {item[0] for item in sl.PRESET_ENUM_ITEMS}
    assert "AUTO" in enum_keys
    assert set(sl.PRESETS.keys()).issubset(enum_keys)
