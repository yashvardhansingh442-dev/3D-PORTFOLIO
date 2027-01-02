"""SnapMotion Core Engine — modular subpackages with backward-compatible shims."""

from . import animation
from . import composition
from . import geometry_nodes
from . import physics
from . import presets
from . import scene

# Backward-compatible flat module aliases
from .animation import anim_utils, motion_tokens
from .composition import layers, stagger
from .geometry_nodes import gn_utils
from .presets import preset_store
from .scene import compatibility as compat
from .scene import ownership

__all__ = [
    "animation",
    "composition",
    "geometry_nodes",
    "physics",
    "presets",
    "scene",
    "anim_utils",
    "compat",
    "gn_utils",
    "layers",
    "motion_tokens",
    "ownership",
    "preset_store",
    "stagger",
]
