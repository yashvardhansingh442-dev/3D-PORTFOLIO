"""Metadata schema for SnapMotion's extensible 4-category catalogue."""

from dataclasses import dataclass
from typing import Callable, Optional, Tuple

CATALOGUE_CATEGORIES = ("PRODUCT", "OBJECT", "CAMERA", "DYNAMIC")
CATALOGUE_TARGETS = {
    "PRODUCT": 15,
    "OBJECT": 12,
    "CAMERA": 11,
    "DYNAMIC": 12,
}


@dataclass(frozen=True)
class MotionMetadata:
    id: str
    name: str
    category: str                      # PRODUCT | OBJECT | CAMERA | DYNAMIC
    description: str
    difficulty: str = "BEGINNER"       # BEGINNER | INTERMEDIATE | ADVANCED
    icon: str = "ACTION"
    version: int = 1
    required_selection: str = "ONE_OR_MORE"
    supported_types: Tuple[str, ...] = ("MESH", "EMPTY", "CURVE", "FONT")
    controls: Tuple[str, ...] = ("duration", "intensity")
    supports_loop: bool = False
    requires_bake: bool = False
    apply_func: Optional[Callable] = None
