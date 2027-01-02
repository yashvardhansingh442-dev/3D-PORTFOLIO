"""SnapMotion extensible catalogue package (Product / Object / Camera / Dynamic)."""
from . import metadata, registry
from .metadata import CATALOGUE_CATEGORIES, CATALOGUE_TARGETS, MotionMetadata
__all__ = ["metadata", "registry", "CATALOGUE_CATEGORIES", "CATALOGUE_TARGETS", "MotionMetadata"]
