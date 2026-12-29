import math

import studio_lighting as sl


def test_auto_camera_pose_angles_and_fit():
    bb_min = (-0.5, -0.5, 0.0)
    bb_max = (0.5, 0.5, 1.0)

    # Front: straight on -Y looking toward +Y, slightly elevated
    loc_f, tgt_f, dist_f = sl.compute_auto_camera_pose(bb_min, bb_max, angle="FRONT", lens_mm=85.0)
    assert math.isclose(loc_f[0], 0.0, abs_tol=1e-5)
    assert loc_f[1] < -1.0
    assert loc_f[2] > tgt_f[2]
    assert math.isclose(tgt_f[2], 0.5, abs_tol=1e-5)

    # Three-quarter: rotated toward +X and elevated
    loc_q, tgt_q, dist_q = sl.compute_auto_camera_pose(bb_min, bb_max, angle="THREE_QUARTER", lens_mm=85.0)
    assert loc_q[0] > 0.5
    assert loc_q[1] < -1.0
    assert loc_q[2] > loc_f[2]

    # Top-down: high above subject
    loc_t, tgt_t, dist_t = sl.compute_auto_camera_pose(bb_min, bb_max, angle="TOP_DOWN", lens_mm=85.0)
    assert loc_t[2] > tgt_t[2] + 1.5
    assert dist_t > 1.0

    # Longer lens pushes camera farther back proportionally
    _, _, dist_50 = sl.compute_auto_camera_pose(bb_min, bb_max, angle="FRONT", lens_mm=50.0)
    assert dist_f > dist_50

    # Larger margin pushes camera farther back
    _, _, dist_wide = sl.compute_auto_camera_pose(bb_min, bb_max, angle="FRONT", lens_mm=85.0, margin=1.5)
    assert dist_wide > dist_f


def test_auto_camera_enum_has_three_angles():
    keys = [k for k, _, _ in sl.CAMERA_ANGLE_ITEMS]
    assert keys == ["THREE_QUARTER", "FRONT", "TOP_DOWN"]
