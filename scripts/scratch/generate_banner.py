"""Generate an over-engineered, Neurones-inspired SVG banner for 3D-PORTFOLIO."""
import math
import random
from pathlib import Path


def cubic_bezier_branch(
    rng: random.Random,
    x0: float,
    y0: float,
    angle: float,
    length: float,
    depth: int,
    max_depth: int,
    color: str,
    palette_variants: list[str],
    paths_out: list[str],
    nodes_out: list[str],
    swirl: float = 0.35,
):
    """Recursively emit organic curved Bezier filaments and terminal nodes."""
    # Bend angle slightly for organic flow
    bend1 = angle + rng.uniform(-swirl, swirl)
    bend2 = angle + rng.uniform(-swirl * 1.3, swirl * 1.3)

    x1 = x0 + math.cos(bend1) * length * 0.38
    y1 = y0 + math.sin(bend1) * length * 0.38
    x2 = x0 + math.cos(bend2) * length * 0.74
    y2 = y0 + math.sin(bend2) * length * 0.74
    end_ang = angle + rng.uniform(-swirl * 0.9, swirl * 0.9)
    x3 = x0 + math.cos(end_ang) * length
    y3 = y0 + math.sin(end_ang) * length

    # Keep within safe banner bounds
    x3 = max(490.0, min(1565.0, x3))
    y3 = max(28.0, min(612.0, y3))

    t = depth / max_depth
    width = round(1.85 * (1.0 - 0.78 * t) + 0.22, 2)
    opacity = round(0.72 - 0.34 * t, 2)
    col = color if depth < 2 else rng.choice(palette_variants)

    paths_out.append(
        f'<path d="M{x0:.1f} {y0:.1f} C{x1:.1f} {y1:.1f},{x2:.1f} {y2:.1f},{x3:.1f} {y3:.1f}" '
        f'stroke="{col}" stroke-width="{width}" stroke-opacity="{opacity}"/>'
    )

    if depth >= max_depth:
        r = round(rng.uniform(1.1, 3.4), 2)
        node_col = rng.choice(palette_variants)
        if r > 2.55 and rng.random() < 0.45:
            nodes_out.append(
                f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="{r * 2.2:.1f}" fill="{node_col}" fill-opacity="0.18"/>'
            )
        nodes_out.append(
            f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="{r}" fill="{node_col}" fill-opacity="0.92"/>'
        )
        return

    # Occasional mid-branch synapse node
    if depth >= 2 and rng.random() < 0.22:
        nodes_out.append(
            f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="1.2" fill="{col}" fill-opacity="0.65"/>'
        )

    n_children = 3 if depth < 2 else (2 if rng.random() < 0.85 else 3)
    spread = 0.58 if depth == 0 else (0.48 if depth == 1 else 0.42)
    for i in range(n_children):
        offset = (i - (n_children - 1) / 2.0) * spread + rng.uniform(-0.18, 0.18)
        child_len = length * rng.uniform(0.62, 0.84)
        cubic_bezier_branch(
            rng,
            x3,
            y3,
            end_ang + offset,
            child_len,
            depth + 1,
            max_depth,
            col,
            palette_variants,
            paths_out,
            nodes_out,
            swirl=swirl * 1.05,
        )


def generate_banner(out_path: Path):
    rng = random.Random(2026052)  # Deterministic seed

    cx, cy = 1045.0, 318.0
    paths: list[str] = []
    nodes: list[str] = []

    # 6 major domain clusters radiating from the core (Neurones topology)
    clusters = [
        # (base_angle_deg, count, len_range, max_depth, primary, variants, swirl)
        (-152, 5, (72, 108), 3, "#00e5ff", ["#00e5ff", "#38bdf8", "#a5f3fc", "#f2efea"], 0.38),  # Surface Beads / Ice
        (-95,  4, (68, 102), 3, "#34d399", ["#34d399", "#00e5ff", "#6ee7b7", "#a7f3d0"], 0.36),  # Cold Haze
        (-32,  5, (78, 118), 3, "#ff9ecb", ["#ff9ecb", "#c084fc", "#38bdf8", "#f472b6"], 0.40),  # EXO Strata / Starfield
        (24,   5, (76, 115), 3, "#ffe66d", ["#ffe66d", "#a3e635", "#34d399", "#ff9ecb"], 0.42),  # Flow Trails / Dew
        (92,   4, (66, 98),  3, "#ff3b1d", ["#ff3b1d", "#fb923c", "#ffe66d", "#ff9ecb"], 0.38),  # RED Thermal Key
        (154,  5, (70, 105), 3, "#6366f1", ["#6366f1", "#818cf8", "#00e5ff", "#ff9ecb"], 0.35),  # Cycles / Geometry Nodes
    ]

    for base_deg, count, len_rng, max_d, prim, variants, swirl in clusters:
        for i in range(count):
            ang = math.radians(base_deg + (i - (count - 1) / 2.0) * 11.5 + rng.uniform(-5, 5))
            l0 = rng.uniform(*len_rng)
            # Start slightly offset on an inner ring around the core
            sx = cx + math.cos(ang) * 26.0
            sy = cy + math.sin(ang) * 26.0
            cubic_bezier_branch(rng, sx, sy, ang, l0, 0, max_d, prim, variants, paths, nodes, swirl)

    # Secondary satellite cluster (bottom-right, echoing the Neurones poster's lower cluster)
    sx2, sy2 = 1390.0, 520.0
    sat_clusters = [
        (-145, 3, (34, 52), 2, "#00e5ff", ["#00e5ff", "#818cf8", "#f2efea"], 0.42),
        (-45,  3, (34, 54), 2, "#ff3b1d", ["#ff3b1d", "#fb923c", "#ffe66d"], 0.42),
        (170,  2, (32, 48), 2, "#34d399", ["#34d399", "#00e5ff", "#ff9ecb"], 0.38),
    ]
    for base_deg, count, len_rng, max_d, prim, variants, swirl in sat_clusters:
        for i in range(count):
            ang = math.radians(base_deg + i * 16.0 + rng.uniform(-6, 6))
            cubic_bezier_branch(
                rng, sx2, sy2, ang, rng.uniform(*len_rng), 0, max_d, prim, variants, paths, nodes, swirl
            )

    # Wireframe orbital rings + geodesic ticks around core
    tick_lines: list[str] = []
    for deg in range(0, 360, 6):
        rad = math.radians(deg)
        r_in = 158.0 if deg % 30 == 0 else 163.0
        r_out = 170.0
        x_a, y_a = cx + math.cos(rad) * r_in, cy + math.sin(rad) * r_in
        x_b, y_b = cx + math.cos(rad) * r_out, cy + math.sin(rad) * r_out
        op = "0.35" if deg % 30 == 0 else "0.14"
        tick_lines.append(
            f'<line x1="{x_a:.1f}" y1="{y_a:.1f}" x2="{x_b:.1f}" y2="{y_b:.1f}" '
            f'stroke="#f2efea" stroke-opacity="{op}" stroke-width="1"/>'
        )

    # Top & bottom ruler ticks
    ruler_ticks: list[str] = []
    for x in range(40, 1580, 20):
        h_tick = 8 if x % 100 == 0 else 4
        op = "0.26" if x % 100 == 0 else "0.1"
        ruler_ticks.append(f'<line x1="{x}" y1="16" x2="{x}" y2="{16 + h_tick}" stroke="#fff" stroke-opacity="{op}"/>')
        ruler_ticks.append(f'<line x1="{x}" y1="624" x2="{x}" y2="{624 - h_tick}" stroke="#fff" stroke-opacity="{op}"/>')

    # Ambient starfield / micro-mist specks in the background
    stars: list[str] = []
    for _ in range(90):
        bx = rng.uniform(500, 1570)
        by = rng.uniform(28, 612)
        br = rng.uniform(0.5, 1.3)
        bo = rng.uniform(0.12, 0.45)
        stars.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{br:.2f}" fill="#f2efea" fill-opacity="{bo:.2f}"/>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 640" role="img" aria-label="Yash Vardhan Singh — 3D Portfolio &amp; Procedural Lab">
  <defs>
    <pattern id="grid-minor" width="16" height="16" patternUnits="userSpaceOnUse">
      <path d="M16 0H0V16" fill="none" stroke="#ffffff" stroke-opacity="0.025" stroke-width="0.8"/>
    </pattern>
    <pattern id="grid-major" width="80" height="80" patternUnits="userSpaceOnUse">
      <path d="M80 0H0V80" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>
    </pattern>
    <radialGradient id="core-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#00e5ff" stop-opacity="0.28"/>
      <stop offset="38%" stop-color="#6366f1" stop-opacity="0.14"/>
      <stop offset="70%" stop-color="#ff3b1d" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#030406" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sat-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ff3b1d" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#030406" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="left-fade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#030406" stop-opacity="0.96"/>
      <stop offset="72%" stop-color="#030406" stop-opacity="0.82"/>
      <stop offset="100%" stop-color="#030406" stop-opacity="0"/>
    </linearGradient>
    <filter id="soft-glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <!-- Base Void + Technical Grid -->
  <rect width="1600" height="640" fill="#030406"/>
  <rect width="1600" height="640" fill="url(#grid-minor)"/>
  <rect width="1600" height="640" fill="url(#grid-major)"/>

  <!-- Atmospheric Radial Glows -->
  <circle cx="{cx:.0f}" cy="{cy:.0f}" r="360" fill="url(#core-glow)"/>
  <circle cx="{sx2:.0f}" cy="{sy2:.0f}" r="140" fill="url(#sat-glow)"/>

  <!-- Ambient Starfield / Micro-mist -->
  <g>{"".join(stars)}</g>

  <!-- Outer Frame & Ruler Ticks -->
  <rect x="16" y="16" width="1568" height="608" rx="6" fill="none" stroke="#ffffff" stroke-opacity="0.12" stroke-width="1"/>
  <g>{"".join(ruler_ticks)}</g>

  <!-- Corner Registration Marks -->
  <g stroke="#f2efea" stroke-opacity="0.55" stroke-width="1.4" fill="none">
    <path d="M28 44 V28 H44"/>
    <path d="M1556 28 H1572 V44"/>
    <path d="M28 596 V612 H44"/>
    <path d="M1556 612 H1572 V596"/>
  </g>

  <!-- Orbital Telemetry & Geodesic Core Rings -->
  <g fill="none">
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="265" stroke="#ffffff" stroke-opacity="0.06" stroke-dasharray="4 8"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="215" stroke="#00e5ff" stroke-opacity="0.12" stroke-dasharray="2 6"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="170" stroke="#ffffff" stroke-opacity="0.14"/>
    <ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="122" ry="44" transform="rotate(-24 {cx:.0f} {cy:.0f})" stroke="#00e5ff" stroke-opacity="0.2"/>
    <ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="122" ry="44" transform="rotate(36 {cx:.0f} {cy:.0f})" stroke="#ff3b1d" stroke-opacity="0.2"/>
    {"".join(tick_lines)}
    <!-- Crosshair axes -->
    <line x1="{cx - 290:.0f}" y1="{cy:.0f}" x2="{cx + 290:.0f}" y2="{cy:.0f}" stroke="#ffffff" stroke-opacity="0.07"/>
    <line x1="{cx:.0f}" y1="{cy - 275:.0f}" x2="{cx:.0f}" y2="{cy + 275:.0f}" stroke="#ffffff" stroke-opacity="0.07"/>
  </g>

  <!-- Neurones-Inspired Procedural Filaments -->
  <g fill="none" stroke-linecap="round">
    {"".join(paths)}
  </g>

  <!-- Glowing Terminal & Synapse Nodes -->
  <g filter="url(#soft-glow)">
    {"".join(nodes)}
  </g>

  <!-- Central Target Mesh Node -->
  <g>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="26" fill="#05070a" stroke="#00e5ff" stroke-opacity="0.85" stroke-width="1.6"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="11" fill="#05070a" stroke="#ff3b1d" stroke-opacity="0.9" stroke-width="1.4"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="3.5" fill="#f2efea"/>
    <circle cx="{sx2:.0f}" cy="{sy2:.0f}" r="7" fill="#05070a" stroke="#ff3b1d" stroke-width="1.2"/>
    <circle cx="{sx2:.0f}" cy="{sy2:.0f}" r="2.2" fill="#ffe66d"/>
  </g>

  <!-- Technical Callouts (Right / Graph Side) -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" fill="#9aa3b2">
    <polyline points="825,132 795,104 645,104" fill="none" stroke="#00e5ff" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="825" cy="132" r="2.5" fill="#00e5ff"/>
    <text x="645" y="97" fill="#f2efea" letter-spacing="1.2">NODE_01 // SURFACE_BEADS</text>
    <text x="645" y="118" fill="#7f8794">BVHTree · Spatial Collision Grid</text>

    <polyline points="1245,148 1280,112 1535,112" fill="none" stroke="#ff9ecb" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="1245" cy="148" r="2.5" fill="#ff9ecb"/>
    <text x="1535" y="105" text-anchor="end" fill="#f2efea" letter-spacing="1.2">NODE_02 // EXO_STRATA</text>
    <text x="1535" y="126" text-anchor="end" fill="#7f8794">Procedural Noise · Layer Weight</text>

    <polyline points="1295,410 1335,436 1535,436" fill="none" stroke="#ffe66d" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="1295" cy="410" r="2.5" fill="#ffe66d"/>
    <text x="1535" y="429" text-anchor="end" fill="#f2efea" letter-spacing="1.2">NODE_03 // FLOW_TRAILS</text>
    <text x="1535" y="450" text-anchor="end" fill="#7f8794">Gravity Paths · Bead Merging</text>

    <polyline points="920,475 880,515 650,515" fill="none" stroke="#ff3b1d" stroke-opacity="0.5" stroke-width="1"/>
    <circle cx="920" cy="475" r="2.5" fill="#ff3b1d"/>
    <text x="650" y="508" fill="#f2efea" letter-spacing="1.2">NODE_04 // RED_THERMAL</text>
    <text x="650" y="529" fill="#7f8794">IOR 1.333 · Cycles OptiX GPU</text>
  </g>

  <!-- Left Readability Backdrop -->
  <rect x="17" y="17" width="600" height="606" fill="url(#left-fade)"/>

  <!-- Left Editorial Dossier (Neurones + Swiss Technical Layout) -->
  <g transform="translate(56, 56)">
    <!-- Top Header Strip -->
    <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" letter-spacing="2">
      <circle cx="5" cy="-4" r="4" fill="#ff3b1d"/>
      <text x="18" y="0" fill="#f2efea">AVU // 3D-PORTFOLIO</text>
      <text x="230" y="0" fill="#7f8794">CASE FILE 2026</text>
    </g>

    <!-- Segmented Palette Spectrum Bar (Neurones Signature) -->
    <g transform="translate(0, 118)">
      <rect x="0"   y="0" width="54" height="6" fill="#ff3b1d"/>
      <rect x="54"  y="0" width="54" height="6" fill="#ffe66d"/>
      <rect x="108" y="0" width="54" height="6" fill="#ff9ecb"/>
      <rect x="162" y="0" width="54" height="6" fill="#00e5ff"/>
      <rect x="216" y="0" width="54" height="6" fill="#34d399"/>
      <rect x="270" y="0" width="54" height="6" fill="#6366f1"/>
    </g>

    <!-- Title Block -->
    <text x="0" y="176" fill="#f2efea" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="44" font-weight="700" letter-spacing="-1.2">Yash Vardhan Singh</text>
    <text x="0" y="222" fill="none" stroke="#f2efea" stroke-opacity="0.72" stroke-width="1.2" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-size="40" font-weight="700" letter-spacing="1.5">3D PORTFOLIO</text>
    <text x="0" y="256" fill="#9aa3b2" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="13" letter-spacing="1.4">CYCLES RENDERING · PROCEDURAL SHADING · BPY LAB</text>

    <!-- Swiss Index Numbers -->
    <g transform="translate(0, 316)" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-weight="700">
      <text x="0" y="34" fill="#f2efea" font-size="42" letter-spacing="-1">01–03</text>
      <text x="0" y="54" fill="#7f8794" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" font-weight="400" letter-spacing="1.5">EXHIBITED PLATES</text>

      <text x="155" y="34" fill="#00e5ff" font-size="42" letter-spacing="-1">v1.4.8</text>
      <text x="155" y="54" fill="#7f8794" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" font-weight="400" letter-spacing="1.5">DROPLET GENERATOR</text>
    </g>

    <!-- Divider -->
    <line x1="0" y1="404" x2="430" y2="404" stroke="#ffffff" stroke-opacity="0.14"/>

    <!-- Repo Architecture & Pipeline Telemetry -->
    <g transform="translate(0, 434)" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11">
      <text x="0" y="0" fill="#7f8794">PROJECTS</text>
      <text x="90" y="0" fill="#f2efea">01 RED (4K) · 02 EXO (9:16) · 03 DROPLET-GEN</text>

      <text x="0" y="24" fill="#7f8794">PIPELINE</text>
      <text x="90" y="24" fill="#f2efea">REF → BLOCKOUT → SHADE → LIGHT → GRADE</text>

      <text x="0" y="48" fill="#7f8794">ENGINE</text>
      <text x="90" y="48" fill="#00e5ff">BLENDER 5.2 · CYCLES OPTIX · PYTHON BPY</text>

      <text x="0" y="72" fill="#7f8794">HARDWARE</text>
      <text x="90" y="72" fill="#ff3b1d">NVIDIA RTX 4050 · AGX COLORSPACE</text>
    </g>
  </g>

  <!-- Top-Right & Bottom-Right Metadata -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" text-anchor="end">
    <text x="1548" y="56" fill="#f2efea" letter-spacing="1.5">BLENDER 5.2 LTS // CYCLES</text>
    <text x="1548" y="74" fill="#7f8794" letter-spacing="1.2">123 UNIT TESTS PASSING</text>
    <text x="1548" y="592" fill="#7f8794" letter-spacing="1.2">COLORSPACE: AGX · IOR 1.333 · MIT / ALL RIGHTS RESERVED</text>
  </g>
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg):,} bytes, {len(paths)} filaments, {len(nodes)} nodes)")


if __name__ == "__main__":
    target = Path(
        r"C:\Users\yashv\.gemini\antigravity\brain\ecb3d642-c785-4202-9561-bad00e6166f7\scratch\3D-PORTFOLIO\3D-PORTFOLIO-main\docs\images\banner.svg"
    )
    generate_banner(target)
