"""Central registry for future Product / Object / Camera / Dynamic catalogue systems.

No unapproved or fabricated entries are registered here yet. Existing 53 classic/Magic FX
and 56 Pro presets remain untouched inside `presets/` and coexist cleanly.
"""

from .metadata import CATALOGUE_CATEGORIES, MotionMetadata

_ENTRIES = {}


def clear():
    _ENTRIES.clear()


def register(meta: MotionMetadata):
    if meta.category not in CATALOGUE_CATEGORIES:
        raise ValueError(f"Invalid catalogue category '{meta.category}' for '{meta.id}'")
    if meta.id in _ENTRIES:
        raise ValueError(f"Duplicate catalogue motion ID: '{meta.id}'")
    _ENTRIES[meta.id] = meta
    return meta


def get(motion_id):
    return _ENTRIES.get(motion_id)


def list_all():
    return list(_ENTRIES.values())


def list_by_category(category):
    return [m for m in _ENTRIES.values() if m.category == category]
