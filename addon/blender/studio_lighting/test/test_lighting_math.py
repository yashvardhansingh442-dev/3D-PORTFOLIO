import math

import pytest

import studio_lighting as sl


def test_kelvin_to_linear_rgb_warm_vs_cool():
    warm = sl.kelvin_to_linear_rgb(3200.0)
    neutral = sl.kelvin_to_linear_rgb(6500.0)
    cool = sl.kelvin_to_linear_rgb(9500.0)

    # Warm light should have more red than blue; cool light more blue than red
    assert warm[0] > warm[2]
    assert cool[2] > cool[0]
    # Neutral daylight should be reasonably balanced
    assert abs(neutral[0] - neutral[2]) < 0.15
    for rgb in (warm, neutral, cool):
        assert all(0.0 <= c <= 1.0 for c in rgb)


def test_inverse_square_exposure_invariance():
    # Moving a light 10x farther requires 100x power for identical irradiance
    p_near = sl.compute_light_power(irradiance=3.2, distance=1.0)
    p_far = sl.compute_light_power(irradiance=3.2, distance=10.0)
    assert math.isclose(p_far / p_near, 100.0, rel_tol=1e-6)

    # Exposure compensation and intensity multiplier scale linearly
    p_boost = sl.compute_light_power(irradiance=3.2, distance=2.0, exposure_comp=1.5, intensity_mult=2.0)
    p_base = sl.compute_light_power(irradiance=3.2, distance=2.0)
    assert math.isclose(p_boost, p_base * 3.0, rel_tol=1e-6)


def test_camera_anchored_light_position():
    center = (0.0, 0.0, 1.0)
    forward = (0.0, 1.0)  # Camera on -Y looking toward +Y

    # Azimuth 0, elevation 0 -> camera side (-Y)
    cam_side = sl.compute_light_position(center, forward, 0.0, 0.0, 4.0)
    assert math.isclose(cam_side[0], 0.0, abs_tol=1e-6)
    assert math.isclose(cam_side[1], -4.0, abs_tol=1e-6)
    assert math.isclose(cam_side[2], 1.0, abs_tol=1e-6)

    # Azimuth +90 -> screen right (+X)
    right = sl.compute_light_position(center, forward, 90.0, 0.0, 4.0)
    assert math.isclose(right[0], 4.0, abs_tol=1e-6)
    assert math.isclose(right[1], 0.0, abs_tol=1e-6)

    # Azimuth 180 -> behind subject (+Y)
    back = sl.compute_light_position(center, forward, 180.0, 0.0, 4.0)
    assert math.isclose(back[0], 0.0, abs_tol=1e-6)
    assert math.isclose(back[1], 4.0, abs_tol=1e-6)

    # Overhead -> z = center.z + dist
    top = sl.compute_light_position(center, forward, 0.0, 90.0, 5.0)
    assert math.isclose(top[2], 6.0, abs_tol=1e-6)

    # Distance preserved for arbitrary rotated camera axis
    fwd_rot = sl.normalize_xy(1.0, 1.0)
    p = sl.compute_light_position(center, fwd_rot, 42.0, 32.0, 3.5)
    dist = math.sqrt((p[0] - center[0]) ** 2 + (p[1] - center[1]) ** 2 + (p[2] - center[2]) ** 2)
    assert math.isclose(dist, 3.5, rel_tol=1e-6)


def test_warmth_shift_changes_color_balance():
    cooler = sl.apply_warmth_and_tint(5500.0, (1.0, 1.0, 1.0), warmth_shift=-1.0)
    warmer = sl.apply_warmth_and_tint(5500.0, (1.0, 1.0, 1.0), warmth_shift=1.0)
    assert warmer[0] >= cooler[0]
    assert cooler[2] > warmer[2]
    assert math.isclose(max(warmer), 1.0, rel_tol=1e-6)
    assert math.isclose(max(cooler), 1.0, rel_tol=1e-6)


def test_stop_scaled_power_non_compounding():
    base = 120.0
    assert math.isclose(sl.compute_stop_scaled_power(base, 0.0, 1.0), 120.0, rel_tol=1e-6)
    assert math.isclose(sl.compute_stop_scaled_power(base, 1.0, 1.0), 240.0, rel_tol=1e-6)
    assert math.isclose(sl.compute_stop_scaled_power(base, -1.0, 1.0), 60.0, rel_tol=1e-6)
    assert math.isclose(sl.compute_stop_scaled_power(base, -0.5, 1.0), base * (2.0 ** -0.5), rel_tol=1e-6)
    assert math.isclose(sl.compute_stop_scaled_power(base, 0.7, 1.5), base * (2.0 ** 0.7) * 1.5, rel_tol=1e-6)
    assert sl.compute_stop_scaled_power(0.0, 2.0, 1.0) == 0.0
