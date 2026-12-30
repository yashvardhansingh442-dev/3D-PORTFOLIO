import json
import math

import pytest

import studio_lighting as sl


def test_slugify_and_preset_json_roundtrip():
    assert sl.slugify_preset_name("My Red Drink Look!") == "my_red_drink_look"
    assert sl.slugify_preset_name("   ") == "custom_preset"

    payload = sl.serialize_custom_preset(
        "Warm Hero",
        {"preset": "DRAMATIC_HERO", "intensity_mult": 1.35, "exposure": 0.4},
        [{"role": "KEY", "energy": 85.0, "color": [1.0, 0.8, 0.6], "muted": False}],
    )
    raw = json.dumps(payload)
    loaded = sl.deserialize_custom_preset(raw)
    assert loaded["name"] == "Warm Hero"
    assert loaded["schema_version"] == sl.CUSTOM_PRESET_SCHEMA
    assert loaded["settings"]["intensity_mult"] == 1.35
    assert loaded["lights"][0]["role"] == "KEY"

    with pytest.raises(ValueError):
        sl.deserialize_custom_preset('{"settings": {}}')
    with pytest.raises(ValueError):
        sl.deserialize_custom_preset('{"name": "Bad", "settings": "nope"}')


def test_resolve_unique_preset_path_prevents_collisions(tmp_path):
    pdir = str(tmp_path)
    slug1, path1 = sl.resolve_unique_preset_path(pdir, "Look A!")
    assert slug1 == "look_a"
    with open(path1, "w", encoding="utf-8") as f:
        f.write("{}")

    # Punctuation-colliding name MUST NOT overwrite look_a.json
    slug2, path2 = sl.resolve_unique_preset_path(pdir, "Look A?")
    assert slug2 == "look_a_2"
    assert path2 != path1
    with open(path2, "w", encoding="utf-8") as f:
        f.write("{}")

    # Third collision increments cleanly
    slug3, path3 = sl.resolve_unique_preset_path(pdir, "Look A!")
    assert slug3 == "look_a_3"
    assert path3 not in (path1, path2)

    # Explicit overwrite=True reuses base slug
    slug_ow, path_ow = sl.resolve_unique_preset_path(pdir, "Look A!", overwrite=True)
    assert slug_ow == "look_a"
    assert path_ow == path1


def test_non_english_preset_names_append_short_hash():
    # Plain ASCII stays clean with no hash suffix
    assert sl.slugify_preset_name("Warm Studio Look") == "warm_studio_look"

    # Distinct non-English names produce distinct hashed filenames
    slug_jp = sl.slugify_preset_name("日本語ライト")
    slug_cn = sl.slugify_preset_name("中文灯光")
    assert slug_jp != slug_cn
    assert slug_jp.startswith("custom_preset_")
    assert slug_cn.startswith("custom_preset_")
    assert len(slug_jp.rsplit("_", 1)[1]) == 8

    # Mixed ASCII + accented names also include hash so 'Café' != 'Cafe'
    slug_accent = sl.slugify_preset_name("Café Studio")
    slug_plain = sl.slugify_preset_name("Cafe Studio")
    assert slug_accent != slug_plain
    assert len(slug_accent.rsplit("_", 1)[1]) == 8


def test_compute_exposure_stops_dark_bright_and_highlight_cap():
    # Underexposed dark frame (0.055 linear -> target 0.22 => +2.0 EV)
    ev_dark, luma_d, _ = sl.compute_exposure_stops([0.055] * 100, target_luma=0.22)
    assert math.isclose(ev_dark, 2.0, abs_tol=0.05)
    assert math.isclose(luma_d, 0.055, abs_tol=1e-4)

    # Overexposed bright frame (0.88 linear -> target 0.22 => -2.0 EV)
    ev_bright, _, _ = sl.compute_exposure_stops([0.88] * 100, target_luma=0.22)
    assert math.isclose(ev_bright, -2.0, abs_tol=0.05)

    # Highlight protection caps EV boost when p98 would blow past max_p98
    samples = [0.05] * 90 + [4.5] * 10
    ev_capped, _, p98 = sl.compute_exposure_stops(samples, target_luma=0.22, max_p98=5.0)
    assert p98 >= 4.0
    assert ev_capped < 0.5  # Strongly capped vs raw +2.1 EV

    # Clamps to min/max bounds safely
    ev_max, _, _ = sl.compute_exposure_stops([0.0] * 50, target_luma=0.22, max_ev=3.5)
    assert ev_max == 3.5


def test_stitch_contact_sheet_dimensions_and_labels():
    tiles = [
        ("SOFT PRODUCT", 16, 16, [0.2, 0.2, 0.2, 1.0] * 256),
        ("DARK LUXE", 16, 16, [0.05, 0.05, 0.05, 1.0] * 256),
        ("SPLIT CINEMA", 16, 16, [0.4, 0.2, 0.6, 1.0] * 256),
        ("RIM GLASS", 16, 16, [0.1, 0.3, 0.4, 1.0] * 256),
    ]
    sw, sh, buf = sl.stitch_contact_sheet_rgba(tiles, cols=2, pad=4, header_h=12)
    assert sw == 2 * 16 + 3 * 4
    assert sh == 2 * (16 + 12) + 3 * 4
    assert len(buf) == sw * sh * 4
    # Confirm non-uniform label pixels were drawn inside the top header strip
    top_slice = buf[-(sw * 12 * 4):]
    assert max(top_slice) > 0.8
