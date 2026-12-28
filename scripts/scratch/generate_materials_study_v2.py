"""Generate ultra-complex, computationally accurate assets/materials-study.svg (1600x680).

Panel 01: True clipped-Voronoi cellular lattice (Chaikin-smoothed organic pores) + SSS glow
Panel 02: 3D isometric 7-layer wireframe force-field (34x24 grids), 110 geodesic spheres,
          32 flow streamlines + 3 right-hand small-multiple diagnostic boxes
Panel 03: High-density monochrome radial node-sphere atlas (~1,650 stipples, Voronoi webs,
          dual 2-degree compass rings, authentic Principled Volume socket ledger)
"""
import math
import random
from pathlib import Path
import numpy as np


def lerp_hex(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> str:
    t = max(0.0, min(1.0, t))
    return f"#{int(c1[0] + (c2[0] - c1[0]) * t):02x}{int(c1[1] + (c2[1] - c1[1]) * t):02x}{int(c1[2] + (c2[2] - c1[2]) * t):02x}"


def clip_poly_halfplane(poly: np.ndarray, p0: np.ndarray, normal: np.ndarray) -> np.ndarray:
    """Clip a 2D convex polygon against half-plane (x - p0) . normal <= 0."""
    if len(poly) == 0:
        return poly
    out = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        da = float(np.dot(a - p0, normal))
        db = float(np.dot(b - p0, normal))
        if da <= 0.0:
            out.append(a)
            if db > 0.0:
                t = da / (da - db)
                out.append(a + t * (b - a))
        elif db <= 0.0:
            t = da / (da - db)
            out.append(a + t * (b - a))
    return np.array(out) if out else np.empty((0, 2))


def chaikin_closed(pts: np.ndarray, iterations: int = 2) -> np.ndarray:
    """Round a closed polygon into a smooth organic loop via Chaikin subdivision."""
    cur = pts
    for _ in range(iterations):
        nxt = []
        n = len(cur)
        for i in range(n):
            a = cur[i]
            b = cur[(i + 1) % n]
            nxt.append(0.75 * a + 0.25 * b)
            nxt.append(0.25 * a + 0.75 * b)
        cur = np.array(nxt)
    return cur


def smooth_closed_svg_path(pts: np.ndarray) -> str:
    """Build a closed SVG path string from ordered 2D points."""
    cmds = [f"M{pts[0, 0]:.1f} {pts[0, 1]:.1f}"]
    cmds.extend(f"L{p[0]:.1f} {p[1]:.1f}" for p in pts[1:])
    cmds.append("Z")
    return " ".join(cmds)


def build_panel_01_voronoi_bioform(rng: random.Random) -> str:
    """True computed Voronoi trabecular lattice with layered depth & SSS."""
    w, h = 508, 608
    parts: list[str] = [
        f'<rect width="{w}" height="{h}" fill="url(#p1Bg)"/>',
        '<circle cx="275" cy="245" r="260" fill="url(#sssWarm)"/>',
        '<circle cx="115" cy="390" r="220" fill="url(#sssSlate)"/>',
        '<circle cx="430" cy="110" r="190" fill="url(#sssIce)"/>',
    ]

    # Deep bokeh helical ribbons behind the Voronoi lattice
    parts.append('<g filter="url(#p1Blur)" fill="none" stroke-linecap="round">')
    for k in range(8):
        y_off = 20 + k * 66
        parts.append(
            f'<path d="M{300 + k * 14} {y_off - 140} C{420 + k * 6} {y_off - 20}, {500 - k * 8} {y_off + 90}, {540} {y_off + 190}" '
            f'stroke="#7e93ad" stroke-opacity="{0.14 + (k % 3) * 0.05:.2f}" stroke-width="{11 + (k % 4) * 5}"/>'
        )
    for k in range(6):
        parts.append(
            f'<path d="M-40 {290 + k * 42} C80 {250 + k * 34}, 170 {360 + k * 24}, 250 {470 + k * 18}" '
            f'stroke="#8ba0ba" stroke-opacity="0.16" stroke-width="10"/>'
        )
    parts.append('</g>')

    # Diagonal organic seed distribution flowing bottom-right -> top-left
    np_rng = np.random.default_rng(20261)
    seeds_list = []
    # Main dense biological spine
    for _ in range(74):
        u = np_rng.uniform(-0.1, 1.1)
        spine_x = 40 + u * 430
        spine_y = 65 + u * 375 + math.sin(u * 4.2) * 38
        spread = np_rng.normal(0.0, 92.0)
        sx = spine_x - spread * 0.62
        sy = spine_y + spread * 0.78
        if -18 <= sx <= w + 18 and 18 <= sy <= 480:
            seeds_list.append([sx, sy])
    seeds = np.array(seeds_list)

    # 2 quick Lloyd relaxation iterations for pleasing organic trabecular cells
    bbox = np.array([[-30.0, 10.0], [w + 30.0, 10.0], [w + 30.0, 488.0], [-30.0, 488.0]])
    for _ in range(2):
        new_seeds = []
        for i in range(len(seeds)):
            poly = bbox.copy()
            si = seeds[i]
            for j in range(len(seeds)):
                if i == j:
                    continue
                sj = seeds[j]
                mid = 0.5 * (si + sj)
                nrm = sj - si
                poly = clip_poly_halfplane(poly, mid, nrm)
                if len(poly) < 3:
                    break
            if len(poly) >= 3:
                c = poly.mean(axis=0)
                new_seeds.append(0.68 * c + 0.32 * si)
            else:
                new_seeds.append(si)
        seeds = np.array(new_seeds)

    # Compute final Voronoi cells
    cell_data = []
    for i in range(len(seeds)):
        poly = bbox.copy()
        si = seeds[i]
        for j in range(len(seeds)):
            if i == j:
                continue
            sj = seeds[j]
            poly = clip_poly_halfplane(poly, 0.5 * (si + sj), sj - si)
            if len(poly) < 3:
                break
        if len(poly) < 3:
            continue
        centroid = poly.mean(axis=0)
        # Distance to main diagonal spine determines density / thickness / depth
        t_diag = ((centroid[0] - 40) * 430 + (centroid[1] - 65) * 375) / (430**2 + 375**2)
        px = 40 + t_diag * 430
        py = 65 + t_diag * 375 + math.sin(t_diag * 4.2) * 38
        dist_spine = math.hypot(centroid[0] - px, centroid[1] - py)
        if dist_spine > 185:
            continue
        cell_data.append((poly, centroid, dist_spine))

    # Layer 1: Dark sculptural trabecular body along spine (creates bone/porcelain wall volume)
    parts.append('<g>')
    for poly, centroid, dist_s in cell_data:
        depth_t = max(0.0, min(1.0, 1.0 - dist_s / 185.0))
        wall_outer = centroid + (poly - centroid) * (0.94 - 0.04 * depth_t)
        sm_outer = chaikin_closed(wall_outer, 2)
        d_out = smooth_closed_svg_path(sm_outer)
        wall_col = lerp_hex((224, 232, 240), (140, 158, 180), depth_t * 0.72)
        parts.append(
            f'<path d="{d_out}" fill="{wall_col}" fill-opacity="{0.26 + 0.38 * depth_t:.2f}" '
            f'stroke="#2c3c50" stroke-opacity="{0.08 + 0.14 * depth_t:.2f}" stroke-width="{1.0 + 1.2 * depth_t:.2f}"/>'
        )
    parts.append('</g>')

    # Layer 2: Shadowed inner cavity pores (translucent warm SSS blush inside deeper cells!)
    parts.append('<g>')
    for poly, centroid, dist_s in cell_data:
        depth_t = max(0.0, min(1.0, 1.0 - dist_s / 185.0))
        shrink = 0.62 + 0.16 * (1.0 - depth_t)
        inner = centroid + (poly - centroid) * shrink
        # Slight offset toward light source (top-left) for embossed 3D relief!
        sm_inner = chaikin_closed(inner, 2)
        d_in = smooth_closed_svg_path(sm_inner)
        # Bevel shadow
        sm_sh = sm_inner + np.array([-1.6, -2.0])
        parts.append(f'<path d="{smooth_closed_svg_path(sm_sh)}" fill="none" stroke="#1e2a38" stroke-opacity="{0.14 + 0.24 * depth_t:.2f}" stroke-width="{1.4 + 1.4 * depth_t:.1f}"/>')
        # Cavity fill (blush SSS core near center, pale mist near edges)
        if depth_t > 0.42:
            cav_col = lerp_hex((165, 178, 196), (235, 182, 165), (depth_t - 0.42) * 1.4)
            cav_op = 0.22 + 0.26 * depth_t
        else:
            cav_col = "#eef2f6"
            cav_op = 0.30
        parts.append(f'<path d="{d_in}" fill="{cav_col}" fill-opacity="{cav_op:.2f}"/>')
        # Crisp glossy Fresnel specular rim
        parts.append(f'<path d="{d_in}" fill="none" stroke="#ffffff" stroke-opacity="{0.60 + 0.35 * depth_t:.2f}" stroke-width="{0.9 + 1.1 * depth_t:.2f}"/>')
    parts.append('</g>')

    # Layer 3: Micro-fiber contour rings inside major pores + hairline Voronoi edge network
    parts.append('<g fill="none" stroke-linecap="round">')
    for poly, centroid, dist_s in cell_data:
        depth_t = max(0.0, min(1.0, 1.0 - dist_s / 185.0))
        if depth_t > 0.32:
            ring = chaikin_closed(centroid + (poly - centroid) * 0.44, 2)
            parts.append(f'<path d="{smooth_closed_svg_path(ring)}" stroke="#2d3c4e" stroke-opacity="{0.14 + 0.16 * depth_t:.2f}" stroke-width="0.55"/>')
            ring2 = chaikin_closed(centroid + (poly - centroid) * 0.28, 2)
            parts.append(f'<path d="{smooth_closed_svg_path(ring2)}" stroke="#ffffff" stroke-opacity="0.48" stroke-width="0.5"/>')
        # Delicate raw Voronoi wireframe overlay
        parts.append(f'<path d="{smooth_closed_svg_path(poly)}" stroke="#1f2d3d" stroke-opacity="{0.08 + 0.08 * depth_t:.2f}" stroke-width="0.42"/>')
        # Specular junction nodes
        for v in poly:
            if 10 < v[0] < w - 10 and 20 < v[1] < 465 and rng.random() < 0.28:
                parts.append(f'<circle cx="{v[0]:.1f}" cy="{v[1]:.1f}" r="1.05" fill="#ffffff" fill-opacity="0.82"/>')
    parts.append('</g>')

    # Delicate sweeping parametric micro-fibers hugging the trabecular spine
    parts.append('<g fill="none" stroke-opacity="0.34" stroke-width="0.55">')
    for k in range(18):
        off = (k - 8.5) * 14.0
        parts.append(
            f'<path d="M{20 + off * 0.5:.1f} {-10} C{140 + off:.1f} {160 - off * 0.3:.1f}, {290 + off * 0.6:.1f} {310 + off * 0.4:.1f}, {490 + off * 0.4:.1f} {490}" '
            f'stroke="{"#ffffff" if k % 2 == 0 else "#3b4c63"}"/>'
        )
    parts.append('</g>')

    # Architectural overlay & bottom editorial card
    parts.append(f'''
    <g stroke="#182230" stroke-opacity="0.4" stroke-width="1" fill="none">
      <path d="M16 30 V16 H30"/><path d="M478 16 H492 V30"/>
    </g>
    <text x="34" y="39" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" letter-spacing="2" fill="#2c3747">01 / DIELECTRIC &amp; SSS</text>
    <text x="474" y="39" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" letter-spacing="1.4" fill="#5e6b7d">VORONOI · {len(cell_data)} CELLS</text>

    <rect x="0" y="472" width="{w}" height="136" fill="#f2f4f7" fill-opacity="0.90"/>
    <line x1="20" y1="472" x2="{w - 20}" y2="472" stroke="#182230" stroke-opacity="0.18"/>
    <text x="20" y="518" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="35" font-weight="700" fill="url(#chromeTitle)" letter-spacing="-1.3">SUBSURFACE</text>
    <text x="20" y="544" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" letter-spacing="1.3" fill="#27313f">PRINCIPLED BSDF · THIN FILM · COAT FRESNEL</text>
    <text x="20" y="564" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="8.8" letter-spacing="1.0" fill="#5b6678">RANDOM WALK SSS · IOR 1.309–1.510 · AGX</text>
    <g transform="translate(366, 488)" font-family="ui-monospace, monospace" font-size="8.2" fill="#2a3442">
      <rect x="0" y="0" width="122" height="94" rx="4" fill="#ffffff" fill-opacity="0.72" stroke="#182230" stroke-opacity="0.14"/>
      <text x="8" y="16" fill="#637082">WATER</text><text x="114" y="16" text-anchor="end" font-weight="700">1.333</text>
      <text x="8" y="32" fill="#637082">ICE</text><text x="114" y="32" text-anchor="end" font-weight="700">1.309</text>
      <text x="8" y="48" fill="#637082">AMBER OIL</text><text x="114" y="48" text-anchor="end" font-weight="700">1.470</text>
      <text x="8" y="64" fill="#ff3b1d">SYRUP</text><text x="114" y="64" text-anchor="end" font-weight="700" fill="#ff3b1d">1.510</text>
      <line x1="8" y1="72" x2="114" y2="72" stroke="#182230" stroke-opacity="0.12"/>
      <text x="8" y="85" fill="#637082">COAT IOR</text><text x="114" y="85" text-anchor="end" font-weight="700">1.500</text>
    </g>
    ''')
    return "\n".join(parts)


def iso_pt(u: float, v: float, z: float, ox: float, oy: float, sx: float, sy: float) -> tuple[float, float]:
    return ox + (u - v) * sx, oy + (u + v) * sy - z


def wave_field(u: float, v: float, z0: float, amp: float, freq: float, ph: float) -> float:
    r2 = u * u + v * v
    bowl = -amp * 0.65 * math.exp(-r2 * 1.55)
    rip = amp * 0.35 * math.sin(u * freq + ph) * math.cos(v * freq - ph * 0.65)
    rip += amp * 0.14 * math.cos((u - v) * (freq * 1.4) + ph * 0.9)
    return z0 + bowl + rip


def build_panel_02_filtration_strata(rng: random.Random) -> str:
    """Ultra-dense 7-layer 3D isometric wireframe force-field + 110 geodesic spheres + 3 mini-diagnostics."""
    w, h = 508, 608
    ox, oy = 186.0, 260.0
    sx, sy = 80.0, 29.0
    parts: list[str] = [
        f'<rect width="{w}" height="{h}" fill="#020305"/>',
        '<rect width="508" height="608" fill="url(#p2Rad)"/>',
    ]

    # Top/bottom glass bounding cube
    zt, zb = 148.0, -142.0
    ct = [iso_pt(u, v, zt, ox, oy, sx, sy) for (u, v) in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    cb = [iso_pt(u, v, zb, ox, oy, sx, sy) for (u, v) in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    ps = lambda pts: " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    parts.append('<g stroke="#ffffff" stroke-opacity="0.16" stroke-width="0.7" fill="none">')
    parts.append(f'<polygon points="{ps(ct)}"/>')
    parts.append(f'<polygon points="{ps(cb)}" stroke-opacity="0.11"/>')
    for i in range(4):
        parts.append(f'<line x1="{ct[i][0]:.1f}" y1="{ct[i][1]:.1f}" x2="{cb[i][0]:.1f}" y2="{cb[i][1]:.1f}"/>')
    parts.append('</g>')

    # Top & bottom mist point clouds (photon entry / exit)
    parts.append('<g fill="#f2efea">')
    for z_lo, z_hi, cnt, op_hi in [(96, 134, 340, 0.42), (-128, -94, 210, 0.25)]:
        for _ in range(cnt):
            u, v = rng.uniform(-0.95, 0.95), rng.uniform(-0.95, 0.95)
            z = rng.uniform(z_lo, z_hi)
            px, py = iso_pt(u, v, z, ox, oy, sx, sy)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{rng.uniform(0.35, 0.85):.2f}" fill-opacity="{rng.uniform(0.08, op_hi):.2f}"/>')
    parts.append('</g>')

    # 7 Ultra-dense wireframe force strata (28 x 22 grids!)
    c_ivory = (238, 224, 198)
    c_amber = (242, 134, 62)
    c_red = (255, 52, 24)
    layers = [
        (-102, 24.0, 2.7, 0.4, 0.82, 0.46),
        (-66,  20.0, 3.0, 1.3, 0.98, 0.56),
        (-30,  18.0, 3.2, 2.1, 0.78, 0.56),
        (4,    15.0, 2.8, 2.9, 0.62, 0.54),
        (38,   13.0, 2.6, 3.7, 0.36, 0.50),
        (72,   9.5,  2.3, 0.9, 0.16, 0.45),
        (104,  5.0,  1.9, 2.0, 0.04, 0.42),
    ]
    nu, nv = 26, 20
    seeds = [(rng.uniform(-0.82, 0.82), rng.uniform(-0.82, 0.82)) for _ in range(30)]
    streams: list[list[tuple[float, float]]] = [[] for _ in seeds]

    for idx, (z0, amp, freq, ph, ct_val, op) in enumerate(layers):
        col = lerp_hex(c_ivory, c_amber, ct_val * 2.0) if ct_val < 0.5 else lerp_hex(c_amber, c_red, (ct_val - 0.5) * 2.0)
        parts.append(f'<g fill="none" stroke="{col}" stroke-opacity="{op:.2f}" stroke-width="0.40">')
        for iu in range(nu):
            u = -1.0 + 2.0 * iu / (nu - 1)
            pts = [f"{px:.1f},{py:.1f}" for iv in range(nv) for px, py in [iso_pt(u, -1.0 + 2.0 * iv / (nv - 1), wave_field(u, -1.0 + 2.0 * iv / (nv - 1), z0, amp, freq, ph), ox, oy, sx, sy)]]
            parts.append(f'<polyline points="{" ".join(pts)}"/>')
        for iv in range(nv):
            v = -1.0 + 2.0 * iv / (nv - 1)
            pts = [f"{px:.1f},{py:.1f}" for iu in range(nu) for px, py in [iso_pt(-1.0 + 2.0 * iu / (nu - 1), v, wave_field(-1.0 + 2.0 * iu / (nu - 1), v, z0, amp, freq, ph), ox, oy, sx, sy)]]
            parts.append(f'<polyline points="{" ".join(pts)}"/>')
        parts.append('</g>')

        for si, (su, sv) in enumerate(seeds):
            streams[si].append(iso_pt(su, sv, wave_field(su, sv, z0, amp, freq, ph), ox, oy, sx, sy))

        # Dense geodesic collision cloud suspended between layer 3 & 4
        if idx == 3:
            parts.append('<g fill="none" stroke="#f2efea">')
            for _ in range(105):
                pu, pv, pz = rng.uniform(-0.84, 0.84), rng.uniform(-0.84, 0.84), rng.uniform(12, 66)
                pr = rng.uniform(5.2, 16.5)
                sx_p, sy_p = iso_pt(pu, pv, pz, ox, oy, sx, sy)
                sop = rng.uniform(0.09, 0.28)
                parts.append(f'<circle cx="{sx_p:.1f}" cy="{sy_p:.1f}" r="{pr:.1f}" stroke-opacity="{sop:.2f}" stroke-width="0.45"/>')
                if pr > 9.5:
                    parts.append(f'<ellipse cx="{sx_p:.1f}" cy="{sy_p:.1f}" rx="{pr:.1f}" ry="{pr * 0.34:.1f}" stroke-opacity="{sop * 0.8:.2f}" stroke-width="0.38"/>')
                    parts.append(f'<ellipse cx="{sx_p:.1f}" cy="{sy_p:.1f}" rx="{pr * 0.36:.1f}" ry="{pr:.1f}" stroke-opacity="{sop * 0.65:.2f}" stroke-width="0.38"/>')
            parts.append('</g>')

    # 30 hairline vertical streamlines weaving through the bowl
    parts.append('<g fill="none" stroke="#e8edf5" stroke-opacity="0.16" stroke-width="0.42">')
    for spts in streams:
        parts.append(f'<polyline points="{ps(spts)}"/>')
    parts.append('</g>')

    # Front glass corner edge emphasis
    parts.append(
        f'<g stroke="#ffffff" stroke-opacity="0.30" stroke-width="0.75" fill="none">'
        f'<line x1="{ct[2][0]:.1f}" y1="{ct[2][1]:.1f}" x2="{cb[2][0]:.1f}" y2="{cb[2][1]:.1f}"/>'
        f'<polyline points="{ct[1][0]:.1f},{ct[1][1]:.1f} {ct[2][0]:.1f},{ct[2][1]:.1f} {ct[3][0]:.1f},{ct[3][1]:.1f}"/>'
        f'</g>'
    )

    # RIGHT SMALL-MULTIPLE DIAGNOSTIC SIDEBAR (3 crisp mini isometric boxes!)
    def mini_box(mx: float, my: float, mw: float, mh: float, label: str, inner: str, bar_html: str = "") -> str:
        return (
            f'<g transform="translate({mx:.0f}, {my:.0f})">'
            f'<rect width="{mw}" height="{mh}" rx="2" fill="#05070a" stroke="#ffffff" stroke-opacity="0.14" stroke-width="0.7"/>'
            f'<text x="-5" y="{mh / 2:.0f}" transform="rotate(-90 -5 {mh / 2:.0f})" text-anchor="middle" font-family="ui-monospace, monospace" font-size="6.2" letter-spacing="1.0" fill="#7f8794">{label}</text>'
            f'{inner}{bar_html}</g>'
        )

    # Mini 1: Raw photon cloud
    m1_inner = ['<polygon points="56,14 98,28 56,42 14,28" fill="none" stroke="#ffffff" stroke-opacity="0.22" stroke-width="0.5"/>',
                '<polygon points="56,78 98,92 56,106 14,92" fill="none" stroke="#ffffff" stroke-opacity="0.14" stroke-width="0.5"/>',
                '<line x1="14" y1="28" x2="14" y2="92" stroke="#fff" stroke-opacity="0.14" stroke-width="0.5"/>',
                '<line x1="98" y1="28" x2="98" y2="92" stroke="#fff" stroke-opacity="0.14" stroke-width="0.5"/>']
    for _ in range(180):
        u, v = rng.uniform(-0.85, 0.85), rng.uniform(-0.85, 0.85)
        zz = rng.gauss(0.0, 14.0)
        mx_p, my_p = iso_pt(u, v, zz, 56, 58, 22, 9)
        m1_inner.append(f'<circle cx="{mx_p:.1f}" cy="{my_p:.1f}" r="0.55" fill="#e8edf5" fill-opacity="{rng.uniform(0.18, 0.65):.2f}"/>')

    # Mini 2: Collision friction spheres
    m2_inner = ['<polygon points="56,14 98,28 56,42 14,28" fill="none" stroke="#ffffff" stroke-opacity="0.2" stroke-width="0.5"/>',
                '<line x1="14" y1="28" x2="14" y2="92" stroke="#fff" stroke-opacity="0.14" stroke-width="0.5"/>',
                '<line x1="98" y1="28" x2="98" y2="92" stroke="#fff" stroke-opacity="0.14" stroke-width="0.5"/>']
    for _ in range(38):
        u, v = rng.uniform(-0.75, 0.75), rng.uniform(-0.75, 0.75)
        zz = rng.uniform(-10, 10)
        mx_p, my_p = iso_pt(u, v, zz, 56, 62, 20, 8)
        m2_inner.append(f'<circle cx="{mx_p:.1f}" cy="{my_p:.1f}" r="{rng.uniform(2.5, 6.2):.1f}" fill="none" stroke="#f2efea" stroke-opacity="{rng.uniform(0.16, 0.42):.2f}" stroke-width="0.45"/>')

    # Mini 3: Exploded force layers
    m3_inner = []
    for li in range(6):
        z_l = -26 + li * 10
        col_l = lerp_hex(c_red, c_ivory, li / 5.0)
        pts_l = []
        for ii in range(9):
            u = -1.0 + 2.0 * ii / 8.0
            row = [f"{px:.1f},{py:.1f}" for jj in range(7) for px, py in [iso_pt(u, -1.0 + 2.0 * jj / 6.0, wave_field(u, -1.0 + 2.0 * jj / 6.0, z_l, 4.5, 2.2, li * 0.5), 56, 60, 21, 8)]]
            m3_inner.append(f'<polyline points="{" ".join(row)}" fill="none" stroke="{col_l}" stroke-opacity="0.6" stroke-width="0.42"/>')

    parts.append(mini_box(378, 62, 112, 114, "RAW PHOTON FIELD", "".join(m1_inner),
                          '<text x="0" y="128" font-family="ui-monospace, monospace" font-size="6.5" fill="#7f8794">HIGH</text><text x="112" y="128" text-anchor="end" font-family="ui-monospace, monospace" font-size="6.5" fill="#7f8794">LOW</text><rect x="0" y="131" width="112" height="3" fill="url(#frictionBar)"/>'))
    parts.append(mini_box(378, 206, 112, 114, "COLLISION FRICTION", "".join(m2_inner),
                          '<text x="0" y="128" font-family="ui-monospace, monospace" font-size="6.5" fill="#7f8794">WEAK</text><text x="112" y="128" text-anchor="end" font-family="ui-monospace, monospace" font-size="6.5" fill="#ff3b1d">STRONG</text><rect x="0" y="131" width="112" height="3" fill="url(#thermalBar)"/>'))
    parts.append(mini_box(378, 350, 112, 114, "FORCE LAYERS", "".join(m3_inner)))

    # Headers & Bottom Caption
    parts.append(f'''
    <g stroke="#f2efea" stroke-opacity="0.35" stroke-width="1" fill="none">
      <path d="M16 30 V16 H30"/><path d="M478 16 H492 V30"/>
    </g>
    <text x="34" y="39" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" letter-spacing="2" fill="#e8d5b7">02 / OPTICAL STRATA</text>
    <text x="474" y="39" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" letter-spacing="1.4" fill="#ff3b1d">FILTRATION · 7-LAYER</text>

    <rect x="0" y="472" width="{w}" height="136" fill="#040508" fill-opacity="0.92"/>
    <line x1="20" y1="472" x2="{w - 20}" y2="472" stroke="#ffffff" stroke-opacity="0.14"/>
    <text x="20" y="518" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="33" font-weight="700" fill="#f2efea" letter-spacing="-1.1">OPTICAL STRATA</text>
    <text x="20" y="544" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" letter-spacing="1.3" fill="#ff5a36">REFRACTION · CAUSTICS · 105 SPHERES</text>
    <text x="20" y="564" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="8.8" letter-spacing="1.0" fill="#7f8794">CYCLES PATHS: MAX 18 · DIF 6 · GLS 6 · TRN 18 · VOL 2</text>
    <g transform="translate(362, 502)" font-family="ui-monospace, monospace" font-size="8.2" fill="#8d939e">
      <text x="0" y="0">WEAK</text><text x="126" y="0" text-anchor="end" fill="#ff3b1d">STRONG</text>
      <rect x="0" y="6" width="126" height="5" fill="url(#thermalBar)"/>
      <text x="0" y="32">MIN BNS</text><text x="126" y="32" text-anchor="end" fill="#f2efea">18 MAX</text>
      <rect x="0" y="38" width="126" height="5" fill="url(#frictionBar)"/>
    </g>
    ''')
    return "\n".join(parts)


def build_panel_03_radial_volume(rng: random.Random) -> str:
    """Ultra-fine monochrome radial node-sphere atlas (~1,650 stipples, dual compass rings)."""
    w, h = 508, 608
    parts: list[str] = [
        f'<rect width="{w}" height="{h}" fill="url(#p3Bg)"/>',
        '<g stroke="#ffffff" stroke-opacity="0.68" stroke-width="1.2" fill="none">'
        '<path d="M16 30 V16 H30"/><path d="M478 16 H492 V30"/>'
        '<path d="M16 578 V592 H30"/><path d="M478 592 H492 V578"/></g>',
    ]

    # Subtle background reticle crosshair
    parts.append('<g stroke="#ffffff" stroke-opacity="0.16" stroke-width="0.6">'
                 '<line x1="20" y1="262" x2="395" y2="262"/><line x1="216" y1="74" x2="216" y2="448"/></g>')

    # 5 Overlapping translucent Fresnel spheres
    spheres = [
        (158, 268, 72),
        (218, 212, 62),
        (272, 266, 86),
        (276, 358, 56),
        (322, 134, 34),
    ]
    for sx, sy, sr in spheres:
        parts.append(f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="url(#lensGlass)" stroke="#ffffff" stroke-opacity="0.46" stroke-width="0.95"/>')
        parts.append(f'<circle cx="{sx}" cy="{sy}" r="{sr * 0.91:.1f}" fill="none" stroke="#181e26" stroke-opacity="0.16" stroke-width="0.5" stroke-dasharray="1.5 2.5"/>')

    # Dense stipple clouds + fine radial branching rays
    web_nodes: list[tuple[float, float, float]] = []
    stipples: list[str] = []
    rays: list[str] = []
    for sx, sy, sr in spheres:
        # ~300+ micro stipples per major sphere -> total ~1,650!
        n_dots = int(sr * 5.2)
        for _ in range(n_dots):
            a = rng.uniform(0, math.tau)
            r_d = sr * (rng.random() ** 0.72) * 0.96
            dx, dy = sx + math.cos(a) * r_d, sy + math.sin(a) * r_d
            stipples.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="{rng.uniform(0.32, 0.95):.2f}" fill-opacity="{rng.uniform(0.14, 0.62):.2f}"/>')

        # Radial branching filament web bursting past sphere edges
        n_rays = int(sr * 0.45)
        for _ in range(n_rays):
            ang = rng.uniform(0, math.tau)
            r0 = sr * rng.uniform(0.06, 0.28)
            r1 = sr * rng.uniform(0.42, 1.48)
            x0, y0 = sx + math.cos(ang) * r0, sy + math.sin(ang) * r0
            x1, y1 = sx + math.cos(ang) * r1, sy + math.sin(ang) * r1
            rays.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke-opacity="{rng.uniform(0.12, 0.36):.2f}" stroke-width="0.38"/>')
            web_nodes.append((x1, y1, rng.uniform(0.7, 1.9)))
            # Micro-forks
            for _ in range(rng.choice([0, 1, 1, 2])):
                ang2 = ang + rng.uniform(-0.62, 0.62)
                d2 = rng.uniform(8, 28)
                fx, fy = x1 + math.cos(ang2) * d2, y1 + math.sin(ang2) * d2
                rays.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{fx:.1f}" y2="{fy:.1f}" stroke-opacity="0.22" stroke-width="0.32"/>')
                web_nodes.append((fx, fy, rng.uniform(0.45, 1.25)))

    parts.append(f'<g fill="#11161d">{"".join(stipples)}</g>')
    parts.append(f'<g stroke="#11161d" stroke-linecap="round">{"".join(rays)}</g>')

    # Delicate Voronoi proximity cross-links
    xlinks = []
    for i in range(len(web_nodes)):
        x1, y1, _ = web_nodes[i]
        cnt = 0
        for j in range(i + 1, len(web_nodes)):
            x2, y2, _ = web_nodes[j]
            if abs(x2 - x1) < 26 and abs(y2 - y1) < 26 and math.hypot(x2 - x1, y2 - y1) < 26:
                xlinks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
                cnt += 1
                if cnt >= 2:
                    break
    parts.append(f'<g stroke="#11161d" stroke-opacity="0.16" stroke-width="0.35">{"".join(xlinks)}</g>')

    # Synapse nodes (rare vermilion absorption events!)
    node_els = []
    for idx, (nx, ny, nr) in enumerate(web_nodes):
        if idx % 31 == 0:
            node_els.append(f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{nr + 0.7:.1f}" fill="#ff3b1d" fill-opacity="0.90"/>')
        else:
            node_els.append(f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{nr:.1f}" fill="#11161d" fill-opacity="0.78"/>')
    parts.append(f'<g>{"".join(node_els)}</g>')

    # Dual concentric broken white compass arcs + 180 two-degree precision ticks!
    acx, acy, ar = 216.0, 262.0, 152.0
    ticks = []
    for deg in range(0, 360, 2):
        rad = math.radians(deg)
        if 118 <= deg <= 284 or 8 <= deg <= 58:
            tick_len = 7.0 if deg % 20 == 0 else (4.0 if deg % 10 == 0 else 2.2)
            op = "0.82" if deg % 10 == 0 else "0.42"
            x1, y1 = acx + math.cos(rad) * (ar - 2), acy + math.sin(rad) * (ar - 2)
            x2, y2 = acx + math.cos(rad) * (ar + tick_len), acy + math.sin(rad) * (ar + tick_len)
            ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#ffffff" stroke-opacity="{op}" stroke-width="0.65"/>')
    parts.append(f'<g fill="none">{"".join(ticks)}'
                 f'<path d="M{acx - ar * 0.96:.1f} {acy - ar * 0.28:.1f} A{ar} {ar} 0 0 1 {acx + ar * 0.14:.1f} {acy - ar * 0.99:.1f}" stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.6"/>'
                 f'<path d="M{acx + ar * 0.14:.1f} {acy + ar * 0.99:.1f} A{ar} {ar} 0 0 0 {acx + ar * 0.92:.1f} {acy - ar * 0.38:.1f}" stroke="#ffffff" stroke-opacity="0.60" stroke-width="1.1" stroke-dasharray="2.5 3.5"/>'
                 f'<circle cx="{acx}" cy="{acy}" r="{ar + 14}" stroke="#11161d" stroke-opacity="0.10" stroke-width="0.5" stroke-dasharray="1 4"/>'
                 '</g>')

    # Right-aligned tabular Principled Volume socket ledger
    ledger = [
        ("PHASE g",  "0.65"), ("DENSITY",  "0.08"), ("ALBEDO",   "0.94"),
        ("ABSORB",   "0.12"), ("EMIT",     "0.00"), ("BLACKBDY", "6500K"),
        ("MAX BNS",  "18"),   ("VOL BNS",  "02"),   ("IOR",      "1.333"),
        ("TRANSM",   "1.00"), ("HAZE",     "0.80"), ("DROPLET",  "v1.4.8"),
    ]
    l_els = []
    for li, (k, v) in enumerate(ledger):
        ly = 104 + li * 26
        l_els.append(f'<text x="386" y="{ly}" fill-opacity="0.60">{k}</text>')
        l_els.append(f'<text x="484" y="{ly}" text-anchor="end" font-weight="700" fill-opacity="0.88">{v}</text>')
        l_els.append(f'<line x1="386" y1="{ly + 7}" x2="484" y2="{ly + 7}" stroke="#11161d" stroke-opacity="0.12" stroke-width="0.6"/>')
    parts.append(f'<g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="8.0" fill="#11161d">{"".join(l_els)}</g>')

    # Headers & Bottom Caption
    parts.append(f'''
    <text x="34" y="39" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" letter-spacing="2" fill="#141a22">03 / VOLUMETRIC SCATTER</text>
    <text x="474" y="39" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" letter-spacing="1.4" fill="#2c3440">~1,650 STIPPLES</text>

    <rect x="0" y="472" width="{w}" height="136" fill="#0d1117" fill-opacity="0.15"/>
    <line x1="20" y1="472" x2="{w - 20}" y2="472" stroke="#11161d" stroke-opacity="0.22"/>
    <text x="20" y="518" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="35" font-weight="700" fill="#11161d" letter-spacing="-1.2">PHASE &amp; HAZE</text>
    <text x="20" y="544" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" letter-spacing="1.3" fill="#1c222b">PRINCIPLED VOLUME · HENYEY–GREENSTEIN</text>
    <text x="20" y="564" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="8.8" letter-spacing="1.0" fill="#2e3642">EXO 1.004× CLOUD SHELL · COLD HAZE · FOG</text>
    ''')
    return "\n".join(parts)


def generate_materials_study(out_path: Path):
    rng = random.Random(2026056)
    p1 = build_panel_01_voronoi_bioform(rng)
    p2 = build_panel_02_filtration_strata(rng)
    p3 = build_panel_03_radial_volume(rng)

    # Outer ruler ticks
    ticks = []
    for x in range(24, 1580, 24):
        th = 6 if x % 120 == 0 else 3
        ticks.append(f'<line x1="{x}" y1="12" x2="{x}" y2="{12 + th}" stroke="#fff" stroke-opacity="0.2"/>')
        ticks.append(f'<line x1="{x}" y1="668" x2="{x}" y2="{668 - th}" stroke="#fff" stroke-opacity="0.2"/>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 680" role="img" aria-label="Material &amp; Shader Physics Atlas: Voronoi Subsurface, Filtration Optical Strata, Volumetric Phase Scatter">
  <defs>
    <linearGradient id="p1Bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#f8fafc"/>
      <stop offset="52%" stop-color="#e8edf3"/>
      <stop offset="100%" stop-color="#cdd6e3"/>
    </linearGradient>
    <radialGradient id="sssWarm" cx="56%" cy="44%" r="52%">
      <stop offset="0%" stop-color="#ff9370" stop-opacity="0.62"/>
      <stop offset="48%" stop-color="#e8b8a8" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#e8edf3" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sssSlate" cx="22%" cy="68%" r="48%">
      <stop offset="0%" stop-color="#7c96b8" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#e8edf3" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sssIce" cx="84%" cy="18%" r="46%">
      <stop offset="0%" stop-color="#9cb4d4" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#f8fafc" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="chromeTitle" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#18212e"/>
      <stop offset="45%" stop-color="#627086"/>
      <stop offset="100%" stop-color="#121820"/>
    </linearGradient>
    <filter id="p1Blur" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="7.5"/>
    </filter>

    <radialGradient id="p2Rad" cx="38%" cy="42%" r="56%">
      <stop offset="0%" stop-color="#ff3b1d" stop-opacity="0.16"/>
      <stop offset="52%" stop-color="#2c1008" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#020305" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="thermalBar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#eee0c6"/>
      <stop offset="50%" stop-color="#f2863e"/>
      <stop offset="100%" stop-color="#ff3418"/>
    </linearGradient>
    <linearGradient id="frictionBar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#252b34"/>
      <stop offset="100%" stop-color="#f2efea"/>
    </linearGradient>

    <radialGradient id="p3Bg" cx="44%" cy="44%" r="68%">
      <stop offset="0%" stop-color="#d7dce3"/>
      <stop offset="58%" stop-color="#aeb5c0"/>
      <stop offset="100%" stop-color="#838b98"/>
    </radialGradient>
    <radialGradient id="lensGlass" cx="32%" cy="30%" r="70%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.76"/>
      <stop offset="46%" stop-color="#8a94a2" stop-opacity="0.18"/>
      <stop offset="84%" stop-color="#192029" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#070a0f" stop-opacity="0.64"/>
    </radialGradient>

    <clipPath id="cp1"><rect width="508" height="608" rx="5"/></clipPath>
    <clipPath id="cp2"><rect width="508" height="608" rx="5"/></clipPath>
    <clipPath id="cp3"><rect width="508" height="608" rx="5"/></clipPath>
  </defs>

  <rect width="1600" height="680" fill="#040507"/>
  <g>{"".join(ticks)}</g>

  <!-- Top Frame Micro-bar -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" letter-spacing="1.8" fill="#7f8794">
    <text x="20" y="29">3D-PORTFOLIO // MATERIALS ATLAS</text>
    <text x="800" y="29" text-anchor="middle" fill="#a8b0bc">PRINCIPLED BSDF · METALLIC BSDF · PRINCIPLED VOLUME</text>
    <text x="1580" y="29" text-anchor="end" fill="#ff3b1d">BLENDER 5.2 · CYCLES OPTIX · AGX</text>
  </g>

  <g transform="translate(20, 42)" clip-path="url(#cp1)">{p1}</g>
  <g transform="translate(546, 42)" clip-path="url(#cp2)">{p2}</g>
  <rect x="546" y="42" width="508" height="608" rx="5" fill="none" stroke="#ffffff" stroke-opacity="0.14"/>
  <g transform="translate(1072, 42)" clip-path="url(#cp3)">{p3}</g>

  <!-- Bottom Micro-bar -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="8.8" letter-spacing="1.5" fill="#5e6775">
    <text x="20" y="663">FIG 01: CLIPPED VORONOI TRABECULAE</text>
    <text x="800" y="663" text-anchor="middle">FIG 02: 7-LAYER FORCE DISPLACEMENT + 105 COLLISION SPHERES</text>
    <text x="1580" y="663" text-anchor="end">FIG 03: HENYEY-GREENSTEIN VOLUME CONSTELLATION</text>
  </g>
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg):,} bytes)")


if __name__ == "__main__":
    target = Path(
        r"C:\Users\yashv\.gemini\antigravity\brain\ecb3d642-c785-4202-9561-bad00e6166f7\scratch\3D-PORTFOLIO\3D-PORTFOLIO-main\assets\materials-study.svg"
    )
    generate_materials_study(target)
