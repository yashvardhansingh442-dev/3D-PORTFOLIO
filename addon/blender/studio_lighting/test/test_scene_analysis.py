import studio_lighting as sl


def test_scale_and_shape_classification():
    assert sl.classify_scale(0.08) == "MACRO"
    assert sl.classify_scale(0.5) == "PRODUCT"
    assert sl.classify_scale(4.0) == "FURNITURE"
    assert sl.classify_scale(15.0) == "LARGE"

    assert sl.classify_shape((0.5, 0.5, 2.0)) == "TALL"
    assert sl.classify_shape((4.0, 1.5, 1.0)) == "WIDE"
    assert sl.classify_shape((1.0, 1.0, 1.0)) == "COMPACT"


def test_surface_classification_and_preset_recommendation():
    glass = sl.MaterialStats(
        material_count=1, avg_transmission=0.95, avg_roughness=0.02, glass_ratio=1.0
    )
    assert sl.classify_surface(glass) == "GLASS_REFRACTIVE"
    preset, _ = sl.recommend_preset_and_exposure("GLASS_REFRACTIVE", "TALL", "PRODUCT", 0.9)
    assert preset == "RIM_GLASS"

    metal = sl.MaterialStats(
        material_count=1, avg_metallic=0.95, avg_roughness=0.18, metallic_ratio=1.0
    )
    assert sl.classify_surface(metal) == "METALLIC_GLOSSY"
    preset, _ = sl.recommend_preset_and_exposure("METALLIC_GLOSSY", "COMPACT", "PRODUCT", 0.6)
    assert preset == "DRAMATIC_HERO"

    dark = sl.MaterialStats(material_count=1, avg_albedo_lum=0.08, avg_roughness=0.45)
    assert sl.classify_surface(dark) == "DARK_SUBJECT"
    preset, comp_dark = sl.recommend_preset_and_exposure("DARK_SUBJECT", "COMPACT", "PRODUCT", 0.08)
    assert preset == "DARK_LUXE"
    assert comp_dark > 1.05

    bright = sl.MaterialStats(material_count=1, avg_albedo_lum=0.88, avg_roughness=0.6)
    assert sl.classify_surface(bright) == "BRIGHT_SUBJECT"
    preset, comp_bright = sl.recommend_preset_and_exposure("BRIGHT_SUBJECT", "COMPACT", "PRODUCT", 0.88)
    assert preset == "HIGH_KEY_CLEAN"
    assert comp_bright < 0.9


def test_floor_detection_skips_giant_ground_plane():
    hero_box = ((-0.5, -0.5, 0.0), (0.5, 0.5, 1.2))
    floor_box = ((-20.0, -20.0, -0.02), (20.0, 20.0, 0.0))
    floors = sl.detect_floor_indices([hero_box, floor_box])
    assert floors == [1]

    # Similar-sized objects should NOT be flagged as floors
    assert sl.detect_floor_indices([hero_box, ((-1.0, -1.0, 0.0), (1.0, 1.0, 1.0))]) == []


def test_adjust_light_for_tall_and_contrast():
    report = sl.SceneReport(shape_class="TALL", has_camera=True, camera_elevation_deg=15.0)
    key = sl.PRESETS["SOFT_PRODUCT"].lights[0]
    fill = sl.PRESETS["SOFT_PRODUCT"].lights[1]

    tall_key = sl.adjust_light_for_scene(key, report, contrast=0.0)
    assert tall_key.size_y_mult > key.size_y_mult
    assert tall_key.size_x_mult < key.size_x_mult

    punchy_key = sl.adjust_light_for_scene(key, report, contrast=0.8)
    punchy_fill = sl.adjust_light_for_scene(fill, report, contrast=0.8)
    assert punchy_key.irradiance > key.irradiance
    assert punchy_key.spread_deg < key.spread_deg
    assert punchy_fill.irradiance < fill.irradiance
