"""Closed-form & exact-ODE motion physics. Time t is normalised: 0 = first frame, 1 = last.

Upgraded in SnapMotion 2.0 to solve the true 2nd-order damped harmonic oscillator
across all three damping regimes (underdamped, critically damped, overdamped)
while keeping 100% API compatibility with existing callers.
"""

import math

from .integrators import harmonic_oscillator


def settle_window(t, start=0.72):
    """1.0 until `start`, then eases (C2 continuous) to exactly 0.0 at t = 1."""
    if start >= 1.0:
        return 0.0 if t >= 1.0 else 1.0
    u = min(1.0, max(0.0, (t - start) / (1.0 - float(start))))
    return 1.0 - u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def spring(t, stiffness=16.0, damping=0.35, settle=True):
    """Exact analytical damped harmonic oscillator step response 0 -> 1.

    Note: `stiffness` is an abstract visual rate mapped to omega = max(0.5, 0.75 * stiffness).
    Solves x'' + 2*zeta*omega*x' + omega^2*(x - 1) = 0 across all 3 damping regimes.
    """
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    omega = max(0.5, float(stiffness) * 0.75)
    zeta = max(0.0, float(damping))
    x, _ = harmonic_oscillator(t, x0=0.0, v0=0.0, target=1.0, omega=omega, zeta=zeta)
    if settle:
        return 1.0 - (1.0 - x) * settle_window(t, start=0.72)
    return x


def ring(t, frequency=3.0, damping=0.35, phase=0.0):
    """Exact damped harmonic oscillator vibration around 0; starts and ends at rest."""
    if t <= 0.0 or t >= 1.0:
        return 0.0
    wd = math.tau * max(0.25, float(frequency))
    zeta = min(0.95, max(0.0, float(damping) * 0.55))
    omega0 = wd / math.sqrt(max(1e-6, 1.0 - zeta * zeta))
    decay = math.exp(-zeta * omega0 * t)
    attack = min(1.0, t * 12.0)
    wave = math.sin(wd * t + phase)
    return decay * wave * attack * settle_window(t, start=0.72)


def bounce_timeline(restitution=0.45, bounces=3, contact=0.015):
    """Visual parabolic bounce timeline as segments (t0, t1, kind, size).

    For real Newtonian physics with drag, use `solve_ballistic_drop()`.
    `size` is impact speed ratio for 'hit' segments and peak height ratio (speed^2) for 'air'.
    """
    e = min(0.85, max(0.05, restitution))
    c_frac = min(0.15, max(0.002, float(contact)))
    parts = [("fall", 1.0, 1.0)]
    speed = 1.0
    for _ in range(max(0, int(bounces))):
        parts.append(("hit", c_frac / (1.0 - c_frac) * 2.0 * speed, speed))
        speed *= e
        parts.append(("air", 2.0 * speed, speed * speed))
    parts.append(("hit", c_frac / (1.0 - c_frac) * 2.0 * speed, speed))
    parts.append(("rest", 0.35, 0.0))
    total = sum(p[1] for p in parts)
    out, t = [], 0.0
    for kind, length, size in parts:
        out.append((t, t + length / total, kind, size))
        t += length / total
    return out


def bounce(t, timeline, squash=0.18):
    """Return (height 0..1, vertical scale) at time t on a visual bounce_timeline."""
    for t0, t1, kind, size in timeline:
        if t < t1:
            u = (t - t0) / max(1e-12, (t1 - t0))
            if kind == "fall":
                return 1.0 - u * u, 1.0 + squash * 0.35 * u ** 3
            if kind == "air":
                v_ratio = math.sqrt(max(0.0, size))
                return size * 4.0 * u * (1.0 - u), 1.0 + squash * 0.35 * v_ratio * (1.0 - 2.0 * u) ** 2
            if kind == "hit":
                edge = squash * 0.35 * size
                return 0.0, 1.0 + edge * ((1.0 - 2.0 * u) ** 2) - squash * size * (math.sin(math.pi * u) ** 1.15)
            break
    return 0.0, 1.0
