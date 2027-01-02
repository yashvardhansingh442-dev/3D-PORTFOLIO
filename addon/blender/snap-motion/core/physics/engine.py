"""Closed-form motion physics. Time t is normalised: 0 = first frame, 1 = last.

Every decaying response is exactly at rest at t = 1, so nothing snaps on the final key.
"""

import math


def settle_window(t, start=0.7):
    """1.0 until `start`, then eases (C2 continuous) to exactly 0.0 at t = 1."""
    u = min(1.0, max(0.0, (t - start) / (1.0 - start)))
    return 1.0 - u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def spring(t, stiffness=16.0, damping=0.35):
    """Damped spring step response 0 -> 1, starting with zero velocity."""
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    omega = max(4.0, stiffness * 0.75)
    zeta = min(0.999, max(0.05, damping))
    decay = max(4.0, zeta * omega)
    wd = omega * math.sqrt(1.0 - zeta * zeta) if zeta < 0.95 else omega * 0.31
    rest = math.exp(-decay * t) * (math.cos(wd * t) + (decay / wd) * math.sin(wd * t))
    return 1.0 - rest * settle_window(t)


def ring(t, frequency=3.0, damping=0.35, phase=0.0):
    """Decaying vibration around 0; starts and ends at rest."""
    if t <= 0.0 or t >= 1.0:
        return 0.0
    decay = 2.5 + 2.0 * max(0.0, damping)
    attack = min(1.0, t * 12.0) if abs(math.sin(phase)) > 1e-6 else 1.0
    wave = math.sin(math.tau * max(0.25, frequency) * t + phase)
    return math.exp(-decay * t) * wave * attack * settle_window(t)


def bounce_timeline(restitution=0.45, bounces=3, contact=0.07):
    """Gravity drop with rebounds, as segments (t0, t1, kind, size)."""
    e = min(0.8, max(0.05, restitution))
    parts = [("fall", 1.0, 1.0)]
    speed = 1.0
    for _ in range(max(0, int(bounces))):
        parts.append(("hit", contact / (1.0 - contact) * 2.0, speed))
        speed *= e
        parts.append(("air", 2.0 * speed, speed * speed))
    parts.append(("hit", contact / (1.0 - contact) * 2.0, speed))
    parts.append(("rest", 0.35, 0.0))
    total = sum(p[1] for p in parts)
    out, t = [], 0.0
    for kind, length, size in parts:
        out.append((t, t + length / total, kind, size))
        t += length / total
    return out


def bounce(t, timeline, squash=0.18):
    """Return (height 0..1, vertical scale) at time t on a bounce_timeline."""
    for t0, t1, kind, size in timeline:
        if t < t1:
            u = (t - t0) / (t1 - t0)
            if kind == "fall":
                return 1.0 - u * u, 1.0 + squash * 0.35 * u ** 3
            if kind == "air":
                return size * 4.0 * u * (1.0 - u), 1.0 + squash * 0.35 * math.sqrt(size) * (1.0 - 2.0 * u) ** 2
            if kind == "hit":
                edge = squash * 0.35 * size
                return 0.0, 1.0 + edge * abs(1.0 - 2.0 * u) - squash * size * math.sin(math.pi * u)
            break
    return 0.0, 1.0
