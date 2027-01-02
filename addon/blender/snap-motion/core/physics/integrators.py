"""Numerical ODE integrators and exact analytical solvers (zero external deps).

Provides:
- Classic 4th-order Runge-Kutta (RK4) with fixed sub-stepping
- Symplectic Velocity Verlet (time-reversible, energy-conserving)
- Symplectic (semi-implicit) Euler
- Exact closed-form 2nd-order damped harmonic oscillator (all 3 regimes)
- Machine-precision complete elliptic integral K(k) via Gauss's AGM
"""

import math


def _vec_add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _vec_scale(a, s):
    return tuple(x * s for x in a)


def rk4_step(deriv, t, state, dt):
    """Advance an ODE state tuple by dt using classic 4th-order Runge-Kutta."""
    k1 = deriv(t, state)
    s2 = tuple(y + 0.5 * dt * d1 for y, d1 in zip(state, k1))
    k2 = deriv(t + 0.5 * dt, s2)
    s3 = tuple(y + 0.5 * dt * d2 for y, d2 in zip(state, k2))
    k3 = deriv(t + 0.5 * dt, s3)
    s4 = tuple(y + dt * d3 for y, d3 in zip(state, k3))
    k4 = deriv(t + dt, s4)
    c = dt / 6.0
    return tuple(
        y + c * (d1 + 2.0 * d2 + 2.0 * d3 + d4)
        for y, d1, d2, d3, d4 in zip(state, k1, k2, k3, k4)
    )


def integrate_rk4(deriv, state0, t0, t1, steps=64, substeps=4):
    """Integrate an ODE from t0 to t1 with RK4 and fixed sub-stepping.

    Returns a list of (t, state) samples of length steps + 1.
    """
    steps = max(1, int(steps))
    substeps = max(1, int(substeps))
    state = tuple(float(v) for v in state0)
    t = float(t0)
    total = float(t1) - t
    dt_outer = total / steps
    dt_sub = dt_outer / substeps
    out = [(t, state)]
    for i in range(steps):
        for _ in range(substeps):
            state = rk4_step(deriv, t, state, dt_sub)
            t += dt_sub
        t = float(t0) + (i + 1) * dt_outer
        out.append((t, state))
    return out


def verlet_step(accel_fn, t, pos, vel, dt):
    """Advance (pos, vel) by dt using symplectic Velocity Verlet (2nd-order for drag)."""
    a0 = accel_fn(t, pos, vel)
    half_dt2 = 0.5 * dt * dt
    pos_next = tuple(p + v * dt + a * half_dt2 for p, v, a in zip(pos, vel, a0))
    vel_mid = tuple(v + 0.5 * a * dt for v, a in zip(vel, a0))
    a1 = accel_fn(t + dt, pos_next, vel_mid)
    vel_pred = tuple(vm + 0.5 * a * dt for vm, a in zip(vel_mid, a1))
    # One fixed-point corrector restores 2nd-order accuracy for velocity-dependent forces (L5)
    a1_corr = accel_fn(t + dt, pos_next, vel_pred)
    vel_next = tuple(vm + 0.5 * a * dt for vm, a in zip(vel_mid, a1_corr))
    return pos_next, vel_next


def integrate_verlet(accel_fn, pos0, vel0, t0, t1, steps=64, substeps=4):
    """Integrate a 2nd-order system with symplectic Velocity Verlet."""
    steps = max(1, int(steps))
    substeps = max(1, int(substeps))
    pos = tuple(float(v) for v in pos0)
    vel = tuple(float(v) for v in vel0)
    t = float(t0)
    dt_outer = (float(t1) - t) / steps
    dt_sub = dt_outer / substeps
    out = [(t, pos, vel)]
    for i in range(steps):
        for _ in range(substeps):
            pos, vel = verlet_step(accel_fn, t, pos, vel, dt_sub)
            t += dt_sub
        t = float(t0) + (i + 1) * dt_outer
        out.append((t, pos, vel))
    return out


def symplectic_euler_step(accel_fn, t, pos, vel, dt):
    """Advance (pos, vel) using semi-implicit (symplectic) Euler."""
    acc = accel_fn(t, pos, vel)
    vel_next = tuple(v + a * dt for v, a in zip(vel, acc))
    pos_next = tuple(p + v * dt for p, v in zip(pos, vel_next))
    return pos_next, vel_next


def harmonic_oscillator(t, x0=0.0, v0=0.0, target=1.0, omega=12.0, zeta=0.35):
    """Exact analytical solution to: x'' + 2*zeta*omega*x' + omega^2*(x - target) = 0.

    Handles all three physical damping regimes without numerical blow-up:
      - Underdamped (0 <= zeta < 1)
      - Critically damped (|zeta - 1| < 1e-4)
      - Overdamped (zeta > 1), using strictly decaying exponentials.

    Returns (position, velocity) at time t >= 0.
    """
    t = max(0.0, float(t))
    w = max(1e-6, float(omega))
    z = max(0.0, float(zeta))
    dx0 = float(x0) - float(target)
    v0 = float(v0)

    if t == 0.0:
        return float(x0), v0

    if z < 1.0 - 1e-3:
        # Underdamped regime
        wd = w * math.sqrt(1.0 - z * z)
        decay = math.exp(-z * w * t)
        a = dx0
        b = (v0 + z * w * dx0) / wd
        c_wt = math.cos(wd * t)
        s_wt = math.sin(wd * t)
        disp = decay * (a * c_wt + b * s_wt)
        vel = decay * ((-z * w * a + wd * b) * c_wt + (-z * w * b - wd * a) * s_wt)
        return float(target) + disp, vel

    if z <= 1.0 + 1e-3:
        # Critically damped regime (wide band avoids 1/(r2-r1) cancellation)
        decay = math.exp(-w * t)
        a = dx0
        b = v0 + w * dx0
        disp = decay * (a + b * t)
        vel = decay * (b - w * (a + b * t))
        return float(target) + disp, vel

    # Overdamped regime: strictly decaying eigenvalues r1, r2 > 0
    s = math.sqrt(z * z - 1.0)
    r1 = w * (z - s)
    r2 = w * (z + s)
    denom = r2 - r1
    c1 = (v0 + r2 * dx0) / denom
    c2 = -(v0 + r1 * dx0) / denom
    e1 = math.exp(-r1 * t)
    e2 = math.exp(-r2 * t)
    disp = c1 * e1 + c2 * e2
    vel = -r1 * c1 * e1 - r2 * c2 * e2
    return float(target) + disp, vel


def elliptic_k(k):
    """Complete elliptic integral of the first kind K(k) via Gauss's AGM.

    Accurate to machine precision (~1e-15) for |k| < 1.
    """
    k = abs(float(k))
    if k >= 1.0:
        return math.inf
    a = 1.0
    b = math.sqrt(1.0 - k * k)
    for _ in range(32):
        an = 0.5 * (a + b)
        bn = math.sqrt(a * b)
        if abs(an - bn) <= 1e-15 * an:
            return 0.5 * math.pi / an
        a, b = an, bn
    return 0.5 * math.pi / a
