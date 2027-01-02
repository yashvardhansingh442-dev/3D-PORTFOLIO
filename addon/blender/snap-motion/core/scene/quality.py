"""Centralized geometry quality / subdivision safety helpers."""


def clamp_subdiv_level(obj, requested_level, max_faces=250_000):
    """Clamp a requested Catmull-Clark subdiv level so face count stays responsive.

    Prevents runaway hangs on already dense hero meshes while keeping simple
    primitives (cubes, planes, bottles) crisp.
    """
    level = max(0, int(requested_level))
    if obj is None or getattr(obj, "type", None) != "MESH" or getattr(obj, "data", None) is None:
        return min(level, 3)
    base_polys = len(obj.data.polygons)
    if base_polys <= 0:
        return min(level, 3)
    if base_polys >= max_faces:
        return 0
    best = 0
    for lv in range(1, level + 1):
        if base_polys * (4 ** lv) <= max_faces:
            best = lv
        else:
            break
    return best
