"""Real physics engine: analytical ODEs, RK4/Verlet integrators, SI materials & 3D rigid body."""

from .engine import bounce, bounce_timeline, ring, settle_window, spring
from .feels import FEELS, get_feel
from .integrators import (
    elliptic_k,
    harmonic_oscillator,
    integrate_rk4,
    integrate_verlet,
    rk4_step,
    symplectic_euler_step,
    verlet_step,
)
from .materials import (
    MATERIAL_PROPS,
    estimate_inertia_tensor,
    estimate_mass,
    get_material_props,
)
from .rigid_body import (
    inertia_modal_frequencies,
    pendulum_period,
    solve_attractor,
    solve_ballistic_drop,
    solve_pendulum,
    solve_rigid_kick,
    solve_squash_jump,
)

__all__ = [
    "FEELS",
    "get_feel",
    "MATERIAL_PROPS",
    "settle_window",
    "spring",
    "ring",
    "bounce_timeline",
    "bounce",
    "rk4_step",
    "integrate_rk4",
    "verlet_step",
    "integrate_verlet",
    "symplectic_euler_step",
    "harmonic_oscillator",
    "elliptic_k",
    "get_material_props",
    "estimate_mass",
    "estimate_inertia_tensor",
    "pendulum_period",
    "solve_pendulum",
    "solve_ballistic_drop",
    "solve_squash_jump",
    "solve_rigid_kick",
    "solve_attractor",
    "inertia_modal_frequencies",
]
