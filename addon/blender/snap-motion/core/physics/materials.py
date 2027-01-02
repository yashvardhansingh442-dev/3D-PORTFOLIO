"""SI physical material properties, mass & solid-body inertia tensor helpers."""

# density (kg/m^3), restitution (0..1), zeta (damping ratio), omega (rad/s),
# friction (Coulomb mu), drag_coeff (Cd), bounces
MATERIAL_PROPS = {
    "SOFT": {
        "label": "Soft",
        "density": 1150.0,      # silicone elastomer
        "stiffness": 12.0,
        "damping": 0.75,
        "restitution": 0.30,
        "bounces": 2,
        "friction": 0.85,
        "drag_coeff": 1.05,
    },
    "SNAPPY": {
        "label": "Snappy",
        "density": 1040.0,      # ABS plastic
        "stiffness": 24.0,
        "damping": 0.55,
        "restitution": 0.35,
        "bounces": 2,
        "friction": 0.45,
        "drag_coeff": 1.05,
    },
    "BOUNCY": {
        "label": "Bouncy",
        "density": 1100.0,      # vulcanized rubber
        "stiffness": 18.0,
        "damping": 0.25,
        "restitution": 0.60,
        "bounces": 4,
        "friction": 0.90,
        "drag_coeff": 0.47,
    },
    "HEAVY": {
        "label": "Heavy",
        "density": 7200.0,      # cast iron
        "stiffness": 10.0,
        "damping": 0.90,
        "restitution": 0.22,
        "bounces": 1,
        "friction": 0.50,
        "drag_coeff": 1.05,
    },
    "JELLY": {
        "label": "Jelly",
        "density": 1250.0,      # gelatin
        "stiffness": 32.0,
        "damping": 0.15,
        "restitution": 0.50,
        "bounces": 3,
        "friction": 0.60,
        "drag_coeff": 0.82,
    },
    "GLASS": {
        "label": "Glass",
        "density": 2230.0,      # borosilicate glass
        "stiffness": 40.0,
        "damping": 0.08,
        "restitution": 0.68,
        "bounces": 4,
        "friction": 0.25,
        "drag_coeff": 0.47,
    },
    "WOOD": {
        "label": "Wood",
        "density": 750.0,       # oak
        "stiffness": 16.0,
        "damping": 0.40,
        "restitution": 0.42,
        "bounces": 3,
        "friction": 0.55,
        "drag_coeff": 1.05,
    },
    "ALUMINUM": {
        "label": "Metal",
        "density": 2700.0,      # 6061 aluminum
        "stiffness": 36.0,
        "damping": 0.18,
        "restitution": 0.52,
        "bounces": 3,
        "friction": 0.42,
        "drag_coeff": 0.47,
    },
}


def get_material_props(key="SNAPPY"):
    """Return SI material dictionary for a feel/material key."""
    return MATERIAL_PROPS.get(key, MATERIAL_PROPS["SNAPPY"])


def estimate_mass(size_xyz, material_key="SNAPPY", min_mass=1e-3):
    """Estimate realistic mass (kg) from world bounding-box dimensions and SI density.

    Uses a solid fill factor (0.55) for compact objects (<= 1.0 m) and switches to
    a thin-shell approximation (3 cm wall thickness) for larger hollow objects like
    furniture so a 5 m table doesn't evaluate to 50+ tonnes.
    """
    mat = get_material_props(material_key)
    sx, sy, sz = (max(0.01, float(v)) for v in size_xyz)
    if max(sx, sy, sz) > 1.0:
        surface_area = 2.0 * (sx * sy + sy * sz + sz * sx)
        volume = min(sx * sy * sz * 0.55, surface_area * 0.03)
    else:
        volume = sx * sy * sz * 0.55
    return max(min_mass, volume * mat["density"])


def estimate_inertia_tensor(size_xyz, mass):
    """Principal moments of inertia (Ixx, Iyy, Izz) for a solid cuboid of size (sx, sy, sz)."""
    sx, sy, sz = (max(0.02, float(v)) for v in size_xyz)
    m = max(1e-4, float(mass))
    c = m / 12.0
    return (
        max(1e-6, c * (sy * sy + sz * sz)),
        max(1e-6, c * (sx * sx + sz * sz)),
        max(1e-6, c * (sx * sx + sy * sy)),
    )
