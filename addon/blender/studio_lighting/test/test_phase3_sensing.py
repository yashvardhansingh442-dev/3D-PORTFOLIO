import studio_lighting as sl


def test_area_weighting_prevents_tiny_metal_screw_bias():
    # 1.0 m^2 matte white plastic body + 0.0005 m^2 chrome screw
    entries = [
        ("Body_Plastic", 1.0, 0.0, 0.55, 0.0, 0.85, False),
        ("Tiny_Screw", 0.0005, 1.0, 0.15, 0.0, 0.80, False),
    ]
    stats = sl.aggregate_weighted_materials(entries)
    assert stats.material_count == 2
    assert stats.dominant_material == "Body_Plastic"
    assert stats.dominant_share > 0.99
    assert stats.metallic_ratio < 0.01
    assert sl.classify_surface(stats) == "BRIGHT_SUBJECT"


def test_area_weighting_detects_majority_metallic_surface():
    entries = [
        ("Brushed_Metal", 0.68, 1.0, 0.22, 0.0, 0.65, True),
        ("Rubber_Grip", 0.32, 0.0, 0.70, 0.0, 0.12, False),
    ]
    stats = sl.aggregate_weighted_materials(entries)
    assert abs(stats.metallic_ratio - 0.68) < 1e-6
    assert stats.textured_count == 1
    assert sl.classify_surface(stats) == "METALLIC_GLOSSY"

    report = sl.SceneReport(
        surface_profile="METALLIC_GLOSSY",
        materials=stats,
        recommended_preset="DRAMATIC_HERO",
    )
    reason = sl.explain_preset_choice(report, "DRAMATIC_HERO", user_override=False)
    assert "68% metallic surface" in reason
    assert "1 texture sampled" in reason


def test_supported_hero_object_types():
    assert sl.is_supported_hero_object("MESH") is True
    assert sl.is_supported_hero_object("CURVE") is True
    assert sl.is_supported_hero_object("FONT") is True
    assert sl.is_supported_hero_object("SURFACE") is True
    assert sl.is_supported_hero_object("META") is True
    assert sl.is_supported_hero_object("EMPTY", "COLLECTION", True) is True
    assert sl.is_supported_hero_object("EMPTY", "COLLECTION", False) is False
    assert sl.is_supported_hero_object("EMPTY", "NONE", False) is False
    assert sl.is_supported_hero_object("LIGHT") is False
    assert sl.is_supported_hero_object("CAMERA") is False


def test_explain_preset_choice_manual_override_and_glass():
    glass = sl.MaterialStats(
        material_count=1, avg_transmission=0.95, avg_roughness=0.03, glass_ratio=0.82
    )
    report = sl.SceneReport(
        surface_profile="GLASS_REFRACTIVE",
        materials=glass,
        recommended_preset="RIM_GLASS",
    )
    auto_reason = sl.explain_preset_choice(report, "RIM_GLASS", user_override=False)
    assert "82% transmissive/glass surface" in auto_reason

    override_reason = sl.explain_preset_choice(report, "SPLIT_CINEMA", user_override=True)
    assert "Manual preset" in override_reason
    assert "Glass & Liquid" in override_reason
    assert "82% transmissive/glass surface" in override_reason
