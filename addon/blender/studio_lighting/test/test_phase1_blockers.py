import pytest

import studio_lighting as sl


def test_linear_rgb_luminance_and_colorspace():
    assert abs(sl.linear_rgb_luminance((0.0, 0.0, 0.0)) - 0.0) < 1e-6
    assert abs(sl.linear_rgb_luminance((1.0, 1.0, 1.0)) - 1.0) < 1e-6
    assert sl.linear_rgb_luminance((1.0, 0.0, 0.0)) < sl.linear_rgb_luminance((0.0, 1.0, 0.0))

    assert sl.is_srgb_colorspace_name("sRGB") is True
    assert sl.is_srgb_colorspace_name("Rec.709") is True
    assert sl.is_srgb_colorspace_name("Non-Color") is False
    assert sl.is_srgb_colorspace_name("Linear Rec.709") is False
    assert sl.is_srgb_colorspace_name("Raw") is False


def test_color_management_direct_assignment_when_enum_items_only_none():
    """Regression test: Blender's OCIO enum_items only exposes ['NONE'] statically."""

    class _FakeEnumProp:
        enum_items = [type("Item", (), {"identifier": "NONE"})()]

    class _FakeRNA:
        properties = {"view_transform": _FakeEnumProp(), "look": _FakeEnumProp()}

    class _FakeViewSettings:
        bl_rna = _FakeRNA()

        def __init__(self):
            self._vt = "Standard"
            self._look = "None"
            self.exposure = 1.5

        @property
        def view_transform(self):
            return self._vt

        @view_transform.setter
        def view_transform(self, v):
            if v not in ("AgX", "Filmic", "Standard"):
                raise TypeError("invalid view transform")
            self._vt = v

        @property
        def look(self):
            return self._look

        @look.setter
        def look(self, v):
            valid = (
                ("None", "AgX - Base Contrast", "AgX - Medium High Contrast", "AgX - High Contrast", "AgX - Punchy")
                if self._vt == "AgX"
                else ("None", "Medium High Contrast", "High Contrast")
            )
            if v not in valid:
                raise TypeError("invalid look")
            self._look = v

    class _FakeScene:
        def __init__(self):
            self.view_settings = _FakeViewSettings()

    scene = _FakeScene()
    vt, lk = sl._configure_color_management(scene, sl.PRESETS["DRAMATIC_HERO"])
    assert vt == "AgX"
    assert lk == "AgX - High Contrast"
    assert scene.view_settings.view_transform == "AgX"
    assert scene.view_settings.look == "AgX - High Contrast"
    assert scene.view_settings.exposure == 0.0


def test_world_backup_and_restore_preserves_fake_user_and_pointer():
    class _FakeWorld(dict):
        def __init__(self, name, fake_user=False):
            super().__init__()
            self.name = name
            self.use_fake_user = fake_user
            self.users = 1

    orig = _FakeWorld("MyStudioHDRI", fake_user=False)
    managed = _FakeWorld(sl.WORLD_NAME, fake_user=False)
    managed[sl.TAG_HELPER] = True

    class _FakeProps:
        has_saved_world = False
        previous_world = None
        previous_world_name = ""
        previous_world_had_fake_user = False

    class _FakeScene:
        world = orig

    scene = _FakeScene()
    props = _FakeProps()

    sl._save_original_world(scene, props)
    assert props.has_saved_world is True
    assert props.previous_world is orig
    assert orig.use_fake_user is True  # Protected from GC on save/reload!

    # Re-running setup after scene.world is swapped MUST NOT overwrite saved backup
    scene.world = managed
    sl._save_original_world(scene, props)
    assert props.previous_world is orig

    # Restore restores exact world & original use_fake_user flag
    sl._restore_original_world(scene, props)
    assert scene.world is orig
    assert orig.use_fake_user is False
    assert props.has_saved_world is False
    assert props.previous_world is None


def test_eval_math_and_mix_color_helpers():
    assert abs(sl._eval_math_op("MULTIPLY", 0.5, 0.4) - 0.2) < 1e-6
    assert abs(sl._eval_math_op("MULTIPLY_ADD", 0.5, 0.4, 0.1) - 0.3) < 1e-6
    assert abs(sl._eval_math_op("DIVIDE", 1.0, 0.0) - 1.0) < 1e-6
    mixed = sl._eval_mix_color("MIX", 0.5, (0.0, 0.0, 0.0), (1.0, 0.5, 0.0))
    assert abs(mixed[0] - 0.5) < 1e-6
    assert abs(mixed[1] - 0.25) < 1e-6
    mult = sl._eval_mix_color("MULTIPLY", 1.0, (0.8, 0.5, 1.0), (0.5, 0.5, 0.5))
    assert abs(mult[0] - 0.4) < 1e-6
