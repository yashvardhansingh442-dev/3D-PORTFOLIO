"""Tuned physical material feel presets (derived from SI MATERIAL_PROPS)."""

from .materials import MATERIAL_PROPS, get_material_props

# (label, stiffness, damping ratio, restitution/bounce, bounces)
FEELS = {
    key: (
        m["label"],
        m["stiffness"],
        m["damping"],
        m["restitution"],
        m["bounces"],
    )
    for key, m in MATERIAL_PROPS.items()
}


def get_feel(key="SNAPPY"):
    """Return full SI material dictionary (density, stiffness, damping, restitution, friction, drag)."""
    return get_material_props(key)
