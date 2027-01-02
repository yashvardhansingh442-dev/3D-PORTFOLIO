"""Hardcore Newtonian, Lagrangian & 3D Rigid-Body physics solvers (pure Python).

Zero Blender dependency so every solver can be numerically unit-tested standalone:
- Nonlinear large-angle pendulum ODE with exact AGM elliptic period
- Newtonian ballistic drop with quadratic air drag, restitution & Hertzian/volume-preserving squash
- Ballistic squash-jump with drag, kinetic-energy impact compression & analytical spring recovery
- 3D rigid-body tumble (Euler rotation equations + unit-quaternion RK4 + Coulomb floor bounce)
- Inverse-square Plummer-softened magnetic/gravitational attractor/repulsor ODE
- Inertia-tensor modal vibration frequencies
"""

import math

from .integrators import elliptic_k, harmonic_oscillator, integrate_rk4, rk4_step


# ---------------------------------------------------------------------------
# Minimal pure-Python 3-vector & quaternion helpers (w, x, y, z)
# ---------------------------------------------------------------------------

def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a):
    return math.sqrt(_dot(a, a))


def _q_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def _q_norm(q):
    n = math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3])
    if n < 1e-12:
        return (1.0, 0.0, 0.0, 0.0)
    inv = 1.0 / n
    return (q[0] * inv, q[1] * inv, q[2] * inv, q[3] * inv)


def _q_deriv(q, omega):
    """dq/dt = 0.5 * q ⊗ (0, omega_body)."""
    p = _q_mul(q, (0.0, omega[0], omega[1], omega[2]))
    return (0.5 * p[0], 0.5 * p[1], 0.5 * p[2], 0.5 * p[3])


def _euler_omega_deriv(omega, inertia, damping=0.0):
    """Euler's rotation equation: I * w' = -(w x (I * w)) - c * w."""
    ix, iy, iz = (max(1e-6, float(v)) for v in inertia)
    wx, wy, wz = omega
    iw = (ix * wx, iy * wy, iz * wz)
    tau_gyro = _cross(omega, iw)
    return (
        (-tau_gyro[0] - damping * wx) / ix,
        (-tau_gyro[1] - damping * wy) / iy,
        (-tau_gyro[2] - damping * wz) / iz,
    )


# ---------------------------------------------------------------------------
# Nonlinear Large-Angle Pendulum (exact AGM elliptic period + RK4)
# ---------------------------------------------------------------------------

def pendulum_period(theta0, length=1.0, gravity=9.81):
    """Exact undamped nonlinear pendulum period T = 4*sqrt(L/g)*K(sin(|theta0|/2))."""
    g = max(1e-4, float(gravity))
    L = max(1e-4, float(length))
    amp = min(math.pi - 1e-4, abs(float(theta0)))
    if amp < 1e-6:
        return math.tau * math.sqrt(L / g)
    return 4.0 * math.sqrt(L / g) * elliptic_k(math.sin(0.5 * amp))


def solve_pendulum(theta0, omega0=0.0, length=1.0, gravity=9.81, damping_ratio=0.0,
                   duration=None, steps=64, substeps=8):
    """Solve theta'' + 2*zeta*w0*theta' + (g/L)*sin(theta) = 0 with sub-stepped RK4.

    Returns (samples, period_sec) where samples = [(t_norm, theta, omega), ...].
    """
    g = max(1e-4, float(gravity))
    L = max(1e-4, float(length))
    w0 = math.sqrt(g / L)
    zeta = max(0.0, float(damping_ratio))
    total = float(duration) if duration is not None else pendulum_period(theta0, L, g)
    if duration is None and 0.0 < zeta < 1.0:
        # Damped oscillation period Td = T0 / sqrt(1 - zeta^2)
        total /= math.sqrt(max(1e-6, 1.0 - zeta * zeta))
    total = max(1e-4, total)

    def deriv(_t, s):
        th, om = s
        return (om, -2.0 * zeta * w0 * om - (g / L) * math.sin(th))

    raw = integrate_rk4(deriv, (float(theta0), float(omega0)), 0.0, total, steps=steps, substeps=substeps)
    samples = [(t / total, s[0], s[1]) for t, s in raw]
    return samples, total


# ---------------------------------------------------------------------------
# Newtonian Ballistic Drop with Quadratic Air Drag & Restitution
# ---------------------------------------------------------------------------

def _drag_accel_z(vz, drag_coeff, mass, area, air_density):
    if drag_coeff <= 0.0 or mass <= 0.0 or area <= 0.0:
        return 0.0
    k = 0.5 * air_density * drag_coeff * area / mass
    return -k * vz * abs(vz)


def _bisect_contact_rk4(deriv, t, state, dt, iters=18):
    """Find exact root z(t + h) = 0 inside [0, dt] using RK4 bisection."""
    lo, hi = 0.0, float(dt)
    best = state
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        s_mid = rk4_step(deriv, t, state, mid)
        best = s_mid
        if s_mid[0] > 0.0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-10:
            break
    return t + 0.5 * (lo + hi), best[1]


def solve_ballistic_drop(height, restitution=0.45, max_bounces=3, gravity=9.81,
                         drag_coeff=0.0, mass=1.0, area=0.25, air_density=1.225,
                         squash_max=0.22, samples=64):
    """Simulate vertical drop under gravity + quadratic drag with exact floor impulses.

    During brief Kelvin-Voigt contact pulses, compression depth drives
    volume-preserving neo-Hookean squash-and-stretch (sz, sxy = sz^-0.5).

    Returns (out, total_time) where out = [(t_norm, z, vz, sz), ...].
    """
    h0 = max(1e-4, float(height))
    g = max(0.1, float(gravity))
    e = min(0.95, max(0.0, float(restitution)))
    max_b = max(0, int(max_bounces))
    cd = max(0.0, float(drag_coeff))
    m = max(1e-3, float(mass))
    a = max(0.0, float(area))
    rho = max(0.0, float(air_density))
    sq_max = min(0.45, max(0.0, float(squash_max)))

    # Flight physics with exact impact detection
    def deriv(_t, s):
        _, vz = s
        return (vz, -g + _drag_accel_z(vz, cd, m, a, rho))

    # Estimate characteristic fall time for adaptive integration step
    t_fall = math.sqrt(2.0 * h0 / g)
    dt = max(1e-4, t_fall / 180.0)
    v_stop = math.sqrt(2.0 * g * h0) * 0.03

    # Build event trace: (time, z, vz, sz)
    trace = [(0.0, h0, 0.0, 1.0)]
    t = 0.0
    z, vz = h0, 0.0
    bounces_done = 0
    max_sim_time = t_fall * (1.0 + 4.0 * max_b + 4.0)

    # Precompute drag-aware reference impact velocity so drag does not systematically under-squash (M5)
    t_tmp, z_tmp, vz_tmp = 0.0, h0, 0.0
    v_impact_ref = math.sqrt(2.0 * g * h0)
    if cd > 0.0 and a > 0.0:
        for _ in range(4000):
            zn_t, vzn_t = rk4_step(deriv, t_tmp, (z_tmp, vz_tmp), dt)
            if zn_t <= 0.0:
                _, v_hit_ref = _bisect_contact_rk4(deriv, t_tmp, (z_tmp, vz_tmp), dt)
                v_impact_ref = max(1e-4, abs(v_hit_ref))
                break
            t_tmp += dt
            z_tmp, vz_tmp = zn_t, vzn_t

    while t < max_sim_time:
        nxt = rk4_step(deriv, t, (z, vz), dt)
        zn, vzn = nxt
        if zn <= 0.0 and vz <= 0.0:
            # High-precision RK4 bisection root-find to exact contact instant z = 0
            t_hit, v_hit = _bisect_contact_rk4(deriv, t, (z, vz), dt)
            t = t_hit
            speed_ratio_hit = min(1.0, abs(v_hit) / max(1e-6, v_impact_ref * 1.25))
            sz_hit_entry = 1.0 + sq_max * 0.28 * (speed_ratio_hit * speed_ratio_hit)
            trace.append((t, 0.0, v_hit, sz_hit_entry))

            # Brief contact squash pulse scaled by impact velocity ratio
            impact_ratio = min(1.0, abs(v_hit) / max(1e-6, v_impact_ref))
            sq_amp = sq_max * impact_ratio
            if sq_amp > 0.002:
                contact_dur = max(dt * 4.0, 0.045 * t_fall * (0.45 + 0.55 * impact_ratio))
                for u in (0.2, 0.4, 0.5, 0.6, 0.8):
                    # Hertzian-like rounded compression pulse: sin(pi*u)^1.15
                    sz = 1.0 - sq_amp * (math.sin(math.pi * u) ** 1.15)
                    trace.append((t + u * contact_dur, 0.0, 0.0, sz))
                t += contact_dur
                trace.append((t, 0.0, 0.0, 1.0))

            if bounces_done >= max_b or abs(v_hit) * e < v_stop:
                break

            vz = -e * v_hit
            z = 0.0
            bounces_done += 1
            trace.append((t, 0.0, vz, 1.0))
        else:
            t += dt
            z, vz = zn, vzn
            # Subtle aerodynamic velocity stretch in air (capped nicely)
            speed_ratio = min(1.0, abs(vz) / max(1e-6, v_impact_ref * 1.25))
            sz_air = 1.0 + sq_max * 0.28 * (speed_ratio * speed_ratio)
            trace.append((t, z, vz, sz_air))

    # Add a short calm rest settle tail so final frame sits solidly at rest
    rest_tail = max(dt * 2.0, 0.08 * t_fall)
    t_end = t + rest_tail
    trace.append((t_end, 0.0, 0.0, 1.0))

    # Uniformly resample trace into `samples + 1` points
    steps = max(2, int(samples))
    out = []
    idx = 0
    n = len(trace)
    half = 0.5 * t_end / steps
    for i in range(steps + 1):
        t_norm = i / steps
        tq = t_norm * t_end
        # A contact pulse can fall between keys: hold its peak on the nearest one
        peak = min((r for r in trace if tq - half <= r[0] < tq + half and r[3] < 1.0),
                   key=lambda r: r[3], default=None)
        if peak is not None:
            out.append((t_norm, 0.0, 0.0, peak[3]))
            continue
        while idx < n - 2 and trace[idx + 1][0] < tq:
            idx += 1
        t0, z0, v0, s0 = trace[idx]
        t1, z1, v1, s1 = trace[min(n - 1, idx + 1)]
        if t1 > t0:
            u = max(0.0, min(1.0, (tq - t0) / (t1 - t0)))
            out.append((
                t_norm,
                z0 + (z1 - z0) * u,
                v0 + (v1 - v0) * u,
                s0 + (s1 - s0) * u,
            ))
        else:
            out.append((t_norm, z0, v0, s0))
    return out, t_end


# ---------------------------------------------------------------------------
# Ballistic Squash Jump (launch velocity + drag + exact spring recovery)
# ---------------------------------------------------------------------------

def solve_squash_jump(height, crouch=0.20, gravity=9.81, drag_coeff=0.0,
                      mass=1.0, area=0.25, air_density=1.225,
                      stiffness=14.0, damping=0.35, samples=48):
    """Simulate anticipation crouch, launch, ballistic flight with drag, impact & spring recovery.

    Returns list of (t_norm, z, sz).
    """
    h = max(1e-4, float(height))
    g = max(0.1, float(gravity))
    sq = min(0.38, max(0.02, float(crouch)))
    cd = max(0.0, float(drag_coeff))
    m = max(1e-3, float(mass))
    a = max(0.0, float(area))
    rho = max(0.0, float(air_density))

    # Analytical drag-compensated launch velocity (no post-hoc norm_scale cancelling drag)
    drag_k = 0.5 * rho * cd * a / m
    v_vac = math.sqrt(2.0 * g * h)
    v_launch = v_vac * math.sqrt(1.0 + max(0.0, drag_k * h))

    def deriv(_t, s):
        _, vz = s
        return (vz, -g + _drag_accel_z(vz, cd, m, a, rho))

    # Integrate flight phase until returning to z = 0
    dt = max(1e-4, (2.0 * v_launch / g) / 160.0)
    flight = [(0.0, 0.0, v_launch)]
    t, z, vz = 0.0, 0.0, v_launch
    max_flight_steps = 8000
    for _ in range(max_flight_steps):
        zn, vzn = rk4_step(deriv, t, (z, vz), dt)
        if zn <= 0.0 and vz < 0.0 and t > dt:
            frac = max(0.0, min(1.0, z / max(1e-12, z - zn)))
            flight.append((t + frac * dt, 0.0, vz + frac * (vzn - vz)))
            break
        t += dt
        z, vz = zn, vzn
        flight.append((t, z, vz))

    t_flight = max(1e-4, flight[-1][0])

    # Derive physical phase boundaries from flight time and spring natural frequency
    t_crouch = 0.34 * t_flight
    t_push = 0.14 * t_flight
    t_impact = 0.15 * t_flight
    t_recover = max(0.28 * t_flight, min(0.8 * t_flight, 2.2 / max(2.0, float(stiffness) * 0.75)))
    t_total = t_crouch + t_push + t_flight + t_impact + t_recover
    b1 = t_crouch / t_total
    b2 = (t_crouch + t_push) / t_total
    b3 = (t_crouch + t_push + t_flight) / t_total
    b4 = (t_crouch + t_push + t_flight + t_impact) / t_total

    def sample_flight(u):
        tq = max(0.0, min(1.0, u)) * t_flight
        lo, hi = 0, len(flight) - 1
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if flight[mid][0] <= tq:
                lo = mid
            else:
                hi = mid
        t0, z0, v0 = flight[lo]
        t1, z1, v1 = flight[hi]
        f = (tq - t0) / max(1e-12, t1 - t0)
        return z0 + (z1 - z0) * f, v0 + (v1 - v0) * f

    steps = max(4, int(samples))
    out = []
    for i in range(steps + 1):
        tn = i / steps
        if tn < b1:
            u = tn / max(1e-6, b1)
            z_val = 0.0
            sz = 1.0 - sq * (math.sin(0.5 * math.pi * u) ** 2)
        elif tn < b2:
            u = (tn - b1) / max(1e-6, b2 - b1)
            z_val = 0.0
            sz = 1.0 - sq + sq * 1.65 * (u * u)
        elif tn < b3:
            u = (tn - b2) / max(1e-6, b3 - b2)
            z_val, vz_val = sample_flight(u)
            sr = min(1.0, abs(vz_val) / max(1e-6, v_launch))
            sz = 1.0 + sq * 0.65 * sr
        elif tn < b4:
            u = (tn - b3) / max(1e-6, b4 - b3)
            z_val = 0.0
            sz = 1.0 + sq * 0.65 - sq * 1.65 * math.sin(0.5 * math.pi * u)
        else:
            u = (tn - b4) / max(1e-6, 1.0 - b4)
            z_val = 0.0
            sz, _ = harmonic_oscillator(u, x0=1.0 - sq, v0=0.0, target=1.0, omega=stiffness, zeta=damping)
        out.append((tn, z_val, max(0.35, sz)))
    return out


# ---------------------------------------------------------------------------
# 3D Rigid-Body Tumble (Euler Equations + Unit Quaternion RK4 + Coulomb Floor)
# ---------------------------------------------------------------------------

def solve_rigid_kick(lin_vel, ang_vel, inertia=(1.0, 1.0, 1.0), gravity=9.81,
                     drag_coeff=0.25, angular_drag=0.15, mass=1.0, area=0.25,
                     air_density=1.225, restitution=0.42, friction=0.5,
                     floor_z=None, half_height=0.0, total_time=1.0, steps=48, substeps=8):
    """Integrate full 3D rigid-body motion with Euler's rotation equation & quaternions.

    State = (px, py, pz, vx, vy, vz, qw, qx, qy, qz, wx, wy, wz).
    `floor_z` is the ground plane height relative to starting COM; `half_height` is the
    distance from COM to the bottom support surface.
    Applies true rotational contact impulses dw = I^-1 * (r_body x (J_n + J_t)) in body
    frame and suppresses micro-bounce jitter below the resting-contact threshold.
    Returns list of (t_norm, pos, quat_wxyz, vel, omega).
    """
    g = float(gravity)
    cd = max(0.0, float(drag_coeff))
    c_rot = max(0.0, float(angular_drag))
    m = max(1e-3, float(mass))
    ix, iy, iz = (max(1e-6, float(v)) for v in inertia)
    a = max(0.0, float(area))
    rho = max(0.0, float(air_density))
    e = min(0.95, max(0.0, float(restitution)))
    mu = max(0.0, float(friction))
    hh = max(0.0, float(half_height))
    total = max(1e-4, float(total_time))
    steps = max(2, int(steps))
    substeps = max(1, int(substeps))
    dt = total / (steps * substeps)
    v_rest = 5.0 * max(0.0, g) * dt
    max_omega = 60.0

    def _rot_world_to_body(q, vec):
        q_inv = (q[0], -q[1], -q[2], -q[3])
        _, bx, by, bz = _q_mul(_q_mul(q_inv, (0.0, vec[0], vec[1], vec[2])), q)
        return (bx, by, bz)

    def _clamp_omega(wx, wy, wz):
        mag = math.sqrt(wx * wx + wy * wy + wz * wz)
        if mag > max_omega:
            s = max_omega / mag
            return wx * s, wy * s, wz * s
        return wx, wy, wz

    def deriv(_t, s):
        px, py, pz, vx, vy, vz, qw, qx, qy, qz, wx, wy, wz = s
        speed = math.sqrt(vx * vx + vy * vy + vz * vz)
        drag_k = 0.5 * rho * cd * a / m * speed if speed > 1e-12 else 0.0
        ax = -drag_k * vx
        ay = -drag_k * vy
        az = -g - drag_k * vz
        q = (qw, qx, qy, qz)
        w = (wx, wy, wz)
        dq = _q_deriv(q, w)
        dw = _euler_omega_deriv(w, (ix, iy, iz), damping=c_rot)
        return (vx, vy, vz, ax, ay, az, dq[0], dq[1], dq[2], dq[3], dw[0], dw[1], dw[2])

    state = (
        0.0, 0.0, 0.0,
        float(lin_vel[0]), float(lin_vel[1]), float(lin_vel[2]),
        1.0, 0.0, 0.0, 0.0,
        float(ang_vel[0]), float(ang_vel[1]), float(ang_vel[2]),
    )
    out = [(0.0, state[0:3], state[6:10], state[3:6], state[10:13])]
    contact_plane = (floor_z + hh) if floor_z is not None else None

    for i in range(steps):
        for _ in range(substeps):
            prev_pz = state[2]
            prev_px, prev_py = state[0], state[1]
            state = rk4_step(deriv, 0.0, state, dt)
            px, py, pz, vx, vy, vz, qw, qx, qy, qz, wx, wy, wz = state
            q = _q_norm((qw, qx, qy, qz))

            # Support-plane contact with linear root-finding, resting threshold & r x J impulse
            if contact_plane is not None and pz <= contact_plane and vz < 0.0:
                if prev_pz > contact_plane and (prev_pz - pz) > 1e-12:
                    frac = max(0.0, min(1.0, (prev_pz - contact_plane) / (prev_pz - pz)))
                    px = prev_px + (px - prev_px) * frac
                    py = prev_py + (py - prev_py) * frac
                pz = contact_plane
                vn = -vz

                if vn < v_rest:
                    # Resting contact: kill bounce jitter, apply normal support + static friction
                    j_n_mag = m * vn
                    vz = 0.0
                else:
                    j_n_mag = (1.0 + e) * m * vn
                    vz = e * vn

                # Coulomb tangential friction impulse in world frame
                j_t_world = (0.0, 0.0, 0.0)
                vt = math.hypot(vx, vy)
                if vt > 1e-8:
                    j_t_mag = min(m * vt, mu * j_n_mag)
                    dv_t = j_t_mag / m
                    scale = max(0.0, (vt - dv_t) / vt)
                    dvx, dvy = vx * (scale - 1.0), vy * (scale - 1.0)
                    vx += dvx
                    vy += dvy
                    j_t_world = (m * dvx, m * dvy, 0.0)
                else:
                    damp_spin = max(0.0, 1.0 - 0.35 * mu)
                    wx *= damp_spin
                    wy *= damp_spin
                    wz *= damp_spin

                # True rotational impulse in body frame: dw = I^-1 * (r_body x (J_n_body + J_t_body))
                j_world = (j_t_world[0], j_t_world[1], j_n_mag)
                j_body = _rot_world_to_body(q, j_world)
                # Bottom support vector in world frame is (0, 0, -hh); rotate into body frame
                r_body = _rot_world_to_body(q, (0.0, 0.0, -hh if hh > 0.0 else 0.0))
                if hh > 0.0:
                    tau_imp = _cross(r_body, j_body)
                    wx += tau_imp[0] / ix
                    wy += tau_imp[1] / iy
                    wz += tau_imp[2] / iz

                wx, wy, wz = _clamp_omega(wx, wy, wz)

            state = (px, py, pz, vx, vy, vz, q[0], q[1], q[2], q[3], wx, wy, wz)

        out.append(((i + 1) / steps, state[0:3], state[6:10], state[3:6], state[10:13]))
    return out


# ---------------------------------------------------------------------------
# Inverse-Square Attractor / Repulsor (Plummer-softened central force ODE)
# ---------------------------------------------------------------------------

def solve_attractor(r0, v0=(0.0, 0.0, 0.0), mu=1.0, softening=0.25,
                    drag=0.0, total_time=1.0, steps=48, substeps=8):
    """Integrate r'' = -mu * r / (|r|^2 + eps^2)^(3/2) - drag * r' with RK4.

    Positive mu attracts toward origin; negative mu repels.
    Returns list of (t_norm, pos, vel).
    """
    mu = float(mu)
    eps2 = max(1e-6, float(softening) ** 2)
    c = max(0.0, float(drag))
    total = max(1e-4, float(total_time))

    def deriv(_t, s):
        rx, ry, rz, vx, vy, vz = s
        r2 = rx * rx + ry * ry + rz * rz + eps2
        inv_r3 = 1.0 / (r2 * math.sqrt(r2))
        k = -mu * inv_r3
        return (vx, vy, vz, k * rx - c * vx, k * ry - c * vy, k * rz - c * vz)

    s0 = (float(r0[0]), float(r0[1]), float(r0[2]), float(v0[0]), float(v0[1]), float(v0[2]))
    r0_mag = math.sqrt(s0[0] * s0[0] + s0[1] * s0[1] + s0[2] * s0[2])
    r_capture = max(0.02, float(softening) * 0.15) if mu > 0.0 else 0.0
    raw = integrate_rk4(deriv, s0, 0.0, total, steps=steps, substeps=substeps)
    out = []
    captured = False
    for t, s in raw:
        rx, ry, rz, vx, vy, vz = s
        if not captured and r_capture > 0.0 and r0_mag > r_capture:
            r_mag = math.sqrt(rx * rx + ry * ry + rz * rz)
            if r_mag <= r_capture:
                captured = True
        if captured:
            out.append((t / total, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
        else:
            out.append((t / total, (rx, ry, rz), (vx, vy, vz)))
    return out


# ---------------------------------------------------------------------------
# Coupled Inertia-Tensor Modal Vibration Frequencies
# ---------------------------------------------------------------------------

def inertia_modal_frequencies(size_xyz, base_freq=4.5):
    """Compute physical rotational vibration frequencies (fx, fy, fz) ~ 1 / sqrt(I_i)."""
    sx, sy, sz = (max(0.05, float(v)) for v in size_xyz)
    ix = sy * sy + sz * sz
    iy = sx * sx + sz * sz
    iz = sx * sx + sy * sy
    i_ref = (ix + iy + iz) / 3.0
    bf = max(0.5, float(base_freq))
    return (
        bf * math.sqrt(i_ref / max(1e-6, ix)),
        bf * math.sqrt(i_ref / max(1e-6, iy)),
        bf * math.sqrt(i_ref / max(1e-6, iz)),
    )
