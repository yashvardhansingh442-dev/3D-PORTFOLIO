"""Multi-object sorting and stagger timing helpers."""

import random
from mathutils import Vector


def sort_objects_for_stagger(objects, context, mode="SELECTION", seed=1):
    """Sort objects into choreography order for staggered animations."""
    objs = list(objects)
    if len(objs) <= 1 or mode == "SELECTION":
        return objs

    if mode == "X_ASC":
        return sorted(objs, key=lambda o: o.matrix_world.translation.x)
    if mode == "X_DESC":
        return sorted(objs, key=lambda o: -o.matrix_world.translation.x)
    if mode == "Y_ASC":
        return sorted(objs, key=lambda o: o.matrix_world.translation.y)
    if mode == "Z_ASC":
        return sorted(objs, key=lambda o: o.matrix_world.translation.z)
    if mode == "Z_DESC":
        return sorted(objs, key=lambda o: -o.matrix_world.translation.z)
    if mode == "CURSOR_DIST":
        cursor = context.scene.cursor.location.copy()
        return sorted(objs, key=lambda o: (o.matrix_world.translation - cursor).length)
    if mode == "CENTER_OUT":
        avg = sum((o.matrix_world.translation for o in objs), Vector((0.0, 0.0, 0.0))) / len(objs)
        return sorted(objs, key=lambda o: (o.matrix_world.translation - avg).length)
    if mode == "RANDOM":
        rng = random.Random(seed)
        rng.shuffle(objs)
        return objs
    return objs


def compute_start_frames(count, base_frame, stagger_frames=4, mode="FIXED", duration=24):
    """Compute per-object start frames.

    If mode == 'OVERLAP', stagger_frames is treated as a fraction of duration.
    """
    if count <= 0:
        return []
    if stagger_frames <= 0:
        return [base_frame] * count
    return [base_frame + i * stagger_frames for i in range(count)]
