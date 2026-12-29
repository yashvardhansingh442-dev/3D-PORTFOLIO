"""Pytest configuration supporting both pure-Python CI (stubs) and real Blender (bpy)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("main file", "main-file", "stubs"):
    p = os.path.join(ROOT, sub)
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

# Only install lightweight stubs when real Blender's bpy module is not present
try:
    import bpy  # noqa: F401
    _HAS_REAL_BPY = hasattr(bpy, "app")
except ImportError:
    _HAS_REAL_BPY = False

if not _HAS_REAL_BPY:
    import blender_stubs as _bs  # noqa: E402
    _bs.install()
