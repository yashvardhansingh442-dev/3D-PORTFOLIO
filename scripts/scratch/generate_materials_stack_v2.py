"""Generate ultra-complex Dark Botanical BSDF Energy-Transport & Telemetry Poster.

Target: assets/materials-stack.svg (1600x700)
Direct repo grounding: Principled_BSDF.md, Metallic_BSDF.md, Principled-volume.md,
RED (4K), EXO (9:16), Droplet Generator v1.4.8, Cycles light path budgets, Blackbody Kelvin.
"""
import math
import random
from pathlib import Path


def emit_capillary(
    rng: random.Random,
    x0: float,
    y0: float,
    angle: float,
    length: float,
    depth: int,
    max_depth: int,
    channel_col: str,
    bark_paths: list[str],
    vein_paths: list[str],
    nodes_out: list[str],
):
    b1 = angle + rng.uniform(-0.28, 0.28)
    b2 = angle + rng.uniform(-0.36, 0.36)
    x1 = x0 + math.cos(b1) * length * 0.38
    y1 = y0 + math.sin(b1) * length * 0.38
    x2 = x0 + math.cos(b2) * length * 0.72
    y2 = y0 + math.sin(b2) * length * 0.72
    ea = angle + rng.uniform(-0.28, 0.28)
    x3 = x0 + math.cos(ea) * length
    y3 = y0 + math.sin(ea) * length

    x3 = max(430.0, min(1170.0, x3))
    y3 = max(86.0, min(426.0, y3))

    t = depth / max_depth
    bw = round(3.8 * (1.0 - 0.84 * t) + 0.32, 2)
    vw = round(max(0.32, bw * 0.44), 2)
    vop = round(0.34 + 0.50 * t, 2)

    bark_paths.append(
        f'<path d="M{x0:.1f} {y0:.1f} C{x1:.1f} {y1:.1f},{x2:.1f} {y2:.1f},{x3:.1f} {y3:.1f}" '
        f'stroke="#1a222c" stroke-width="{bw + 1.4:.2f}" stroke-opacity="0.82"/>'
    )
    vein_paths.append(
        f'<path d="M{x0:.1f} {y0:.1f} C{x1:.1f} {y1:.1f},{x2:.1f} {y2:.1f},{x3:.1f} {y3:.1f}" '
        f'stroke="{channel_col}" stroke-width="{vw}" stroke-opacity="{vop}"/>'
    )

    if depth >= max_depth:
        pal = ["#ff3b1d", "#ff5a36", "#34d399", "#00e5ff", "#ffe66d", "#f2efea"]
        nc = channel_col if rng.random() < 0.65 else rng.choice(pal)
        nr = round(rng.uniform(0.95, 2.75), 2)
        if nr > 2.05 and rng.random() < 0.55:
            nodes_out.append(f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="{nr * 2.4:.1f}" fill="{nc}" fill-opacity="0.20"/>')
        nodes_out.append(f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="{nr}" fill="{nc}" fill-opacity="0.96"/>')
        return
    elif depth >= 2 and rng.random() < 0.45:
        nodes_out.append(f'<circle cx="{x3:.1f}" cy="{y3:.1f}" r="1.1" fill="{channel_col}" fill-opacity="0.76"/>')

    # Delicate dual-strand bifurcating botanical canopy
    n_children = 2 if depth < 3 else (2 if rng.random() < 0.72 else 1)
    if depth == 1 and rng.random() < 0.35:
        n_children = 3
    spread = 0.50 if depth == 0 else (0.42 if depth == 1 else 0.38)
    for i in range(n_children):
        off = (i - (n_children - 1) / 2.0) * spread + rng.uniform(-0.15, 0.15)
        nxt_len = length * rng.uniform(0.68, 0.86)
        nxt_col = channel_col
        if depth >= 1 and rng.random() < 0.28:
            nxt_col = rng.choice(["#ff3b1d", "#34d399", "#00e5ff", "#ffe66d"])
        emit_capillary(rng, x3, y3, ea + off, nxt_len, depth + 1, max_depth, nxt_col, bark_paths, vein_paths, nodes_out)


def generate_materials_stack(out_path: Path):
    rng = random.Random(2026057)
    cx = 800.0
    trunk_top = 342.0
    trunk_bot = 492.0

    # 1. Dense Botanical Canopy (depth 4 -> ~320–450 delicate capillaries!)
    bark_paths: list[str] = []
    vein_paths: list[str] = []
    nodes_out: list[str] = []
    boughs = [
        (-146, 62, "#00e5ff"), (-134, 70, "#34d399"), (-122, 74, "#ff3b1d"),
        (-110, 78, "#00e5ff"), (-98,  82, "#ff3b1d"), (-88,  84, "#ffe66d"),
        (-78,  82, "#ff3b1d"), (-66,  78, "#34d399"), (-54,  74, "#ff3b1d"),
        (-42,  70, "#ffe66d"), (-32,  62, "#34d399"),
    ]
    for idx, (deg, ln, col) in enumerate(boughs):
        ox = cx + (idx - 5.0) * 6.8
        emit_capillary(rng, ox, trunk_top, math.radians(deg), ln, 0, 4, col, bark_paths, vein_paths, nodes_out)

    # 2. High-Density Braided Fiber-Optic Trunk & Flared Root System (36 parallel micro-conduits!)
    trunk_fibers: list[str] = []
    ch_cols = ["#00e5ff", "#ff3b1d", "#ffe66d", "#34d399", "#94a3b8", "#ff5a36"]
    for i in range(36):
        t = (i / 35.0) - 0.5
        tx = cx + t * 66.0
        rx = cx + t * 440.0 + rng.uniform(-18, 18)
        col = ch_cols[i % len(ch_cols)]
        op = 0.24 if i % 3 == 0 else 0.52
        trunk_fibers.append(
            f'<path d="M{tx:.1f} {trunk_top - 6:.1f} L{tx:.1f} {trunk_bot - 48:.1f} '
            f'C{tx:.1f} {trunk_bot - 2:.1f}, {cx + t * 190:.1f} {trunk_bot + 16:.1f}, {rx:.1f} 562.0" '
            f'fill="none" stroke="{col}" stroke-opacity="{op}" stroke-width="0.72"/>'
        )
    # Cross-section trunk rings
    for ry in range(358, 466, 22):
        trunk_fibers.append(f'<line x1="{cx - 35}" y1="{ry}" x2="{cx + 35}" y2="{ry}" stroke="#ffffff" stroke-opacity="0.10" stroke-width="0.5"/>')

    # 3. Ultra-Dense 150-bar Spectral Root Histogram (blazing crimson -> vermilion -> ivory peaks)
    hist: list[str] = []
    nb = 150
    hx0, hspan = 428.0, 744.0
    bw = hspan / nb
    base_y = 564.0
    env_main: list[str] = []
    env_cyan: list[str] = []
    for i in range(nb):
        u = (i / (nb - 1)) - 0.5
        gauss = math.exp(-u * u * 10.5)
        h_bar = 6.0 + gauss * 62.0 + abs(math.sin(i * 0.42)) * 12.0 + rng.uniform(-3.0, 9.0)
        h_bar = max(4.0, min(78.0, h_bar))
        bx = hx0 + i * bw
        dist = abs(u) * 2.0
        bcol = "#ff3b1d" if dist < 0.36 else ("#d92d20" if dist < 0.68 else "#7a1f1a")
        bop = round(0.92 - dist * 0.38, 2)
        hist.append(f'<rect x="{bx:.1f}" y="{base_y - h_bar:.1f}" width="{max(1.6, bw - 1.5):.1f}" height="{h_bar:.1f}" fill="{bcol}" fill-opacity="{bop}"/>')
        hist.append(f'<rect x="{bx:.1f}" y="{base_y - h_bar - 2.0:.1f}" width="{max(1.6, bw - 1.5):.1f}" height="1.2" fill="#ffe6c7" fill-opacity="{bop * 0.85:.2f}"/>')
        if i % 3 == 0:
            env_main.append(f"{bx:.1f},{base_y - (14.0 + gauss * 56.0 + math.sin(i * 0.28) * 6.0):.1f}")
            env_cyan.append(f"{bx:.1f},{base_y - (8.0 + math.exp(-(u + 0.14) ** 2 * 14.0) * 38.0 + math.cos(i * 0.35) * 4.5):.1f}")

    # 4. Canopy background telemetry rangefinder rings & degree ticks
    rings = []
    for rr, dash in [(112, "2 5"), (188, "4 7"), (258, "1 4")]:
        rings.append(f'<circle cx="{cx}" cy="242" r="{rr}" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-dasharray="{dash}" stroke-width="0.7"/>')
    for deg in range(0, 360, 6):
        rad = math.radians(deg)
        r_a = 252 if deg % 30 == 0 else 256
        x1, y1 = cx + math.cos(rad) * r_a, 242 + math.sin(rad) * r_a
        x2, y2 = cx + math.cos(rad) * 262, 242 + math.sin(rad) * 262
        rings.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#ffffff" stroke-opacity="{0.22 if deg % 30 == 0 else 0.08}" stroke-width="0.6"/>')

    # 5. Live Mathematical Plots in Flanking Panels
    # Metallic BSDF Distribution Comparison: Beckmann vs GGX vs Multiscatter GGX
    dist_beck, dist_ggx, dist_mggx = [], [], []
    for deg in range(-76, 77, 4):
        rad = math.radians(deg)
        c = math.cos(rad)
        s = math.sin(rad)
        px = 355.0 + deg * 0.88
        yb = 144.0 - 52.0 * math.exp(-((s / max(0.15, c)) ** 2) / 0.22)
        yg = 144.0 - 44.0 * (0.28 / (math.pi * ((c * c * (0.28 - 1.0) + 1.0) ** 2))) * 0.85
        ym = 144.0 - min(54.0, (144.0 - yg) * 1.18 + 4.0)
        dist_beck.append(f"{px:.1f},{yb:.1f}")
        dist_ggx.append(f"{px:.1f},{yg:.1f}")
        dist_mggx.append(f"{px:.1f},{ym:.1f}")

    # Henyey-Greenstein 3-curve Polar Plot (g = 0.0, 0.4, 0.65)
    hg_curves = []
    for g, col, op in [(0.0, "#64748b", "0.45"), (0.4, "#00e5ff", "0.65"), (0.65, "#34d399", "0.95")]:
        pts = []
        for deg in range(0, 360, 5):
            rad = math.radians(deg)
            p = (1 - g * g) / (4 * math.pi * ((1 + g * g - 2 * g * math.cos(rad)) ** 1.5))
            rr = min(46.0, 8.0 + p * 27.0)
            pts.append(f"{284 + math.cos(rad) * rr:.1f},{122 + math.sin(rad) * rr:.1f}")
        hg_curves.append(f'<polygon points="{" ".join(pts)}" fill="{col}" fill-opacity="{0.08 if g < 0.6 else 0.18}" stroke="{col}" stroke-opacity="{op}" stroke-width="{1.3 if g > 0.5 else 0.8}"/>')

    # Bottom 7-column architectural telemetry ledger (homage to Ref 2's footer columns!)
    footer_cols = [
        ("01 PRINCIPLED", "Base Color · Metallic", "Roughness · IOR · SSS", "Coat · Sheen · Thin Film"),
        ("02 METALLIC",   "F82 Tint / Conductor",  "Beckmann · GGX · MGGX", "Anisotropy · Edge Tint"),
        ("03 VOLUME",     "Density · Anisotropy",  "Absorption · Emission", "Blackbody 1K–10K K"),
        ("04 RED (4K)",   "3840 × 2160 · OptiX",   "Refractive Ice + Can",  "6+ Area Lights + HDRI"),
        ("05 EXO (9:16)", "2160 × 3840 · 256 smp", "1.004× Cloud Shell",    "Zero Image Maps"),
        ("06 DROPLET",    "v1.4.8 · BPY Add-on",   "BVHTree + Grid Pack",   "123 Tests Passing"),
        ("07 CYCLES",     "Max 18 · Dif 6 · Gls 6","Trans 18 · Vol 2",      "AgX Color Management"),
    ]
    fc_els = []
    for fi, (head, l1, l2, l3) in enumerate(footer_cols):
        fx = 44 + fi * 222
        fc_els.append(
            f'<g transform="translate({fx}, 612)" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">'
            f'<text x="0" y="0" font-size="9.5" font-weight="700" fill="{"#ff3b1d" if fi == 0 else "#f2efea"}" letter-spacing="1">{head}</text>'
            f'<line x1="0" y1="6" x2="188" y2="6" stroke="#ffffff" stroke-opacity="0.14"/>'
            f'<text x="0" y="21" font-size="8.0" fill="#8d939e">{l1}</text>'
            f'<text x="0" y="34" font-size="8.0" fill="#6f7885">{l2}</text>'
            f'<text x="0" y="47" font-size="8.0" fill="#555e6b">{l3}</text></g>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 700" role="img" aria-label="BSDF Energy-Transport Botanical Telemetry &amp; Shader Socket Stack">
  <defs>
    <pattern id="stG" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M24 0H0V24" fill="none" stroke="#ffffff" stroke-opacity="0.022" stroke-width="0.8"/>
    </pattern>
    <radialGradient id="canGlow" cx="50%" cy="35%" r="42%">
      <stop offset="0%" stop-color="#ff3b1d" stop-opacity="0.18"/>
      <stop offset="46%" stop-color="#0a252d" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#030609" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rGlow" cx="50%" cy="100%" r="58%">
      <stop offset="0%" stop-color="#ff3b1d" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#030609" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="blackbody" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#5c0c04"/>
      <stop offset="22%" stop-color="#ff3b1d"/>
      <stop offset="48%" stop-color="#ffaa33"/>
      <stop offset="72%" stop-color="#fff8e6"/>
      <stop offset="100%" stop-color="#8ab8ff"/>
    </linearGradient>
    <filter id="nGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <rect width="1600" height="700" fill="#030609"/>
  <rect width="1600" height="700" fill="url(#stG)"/>
  <ellipse cx="800" cy="240" rx="440" ry="215" fill="url(#canGlow)"/>
  <ellipse cx="800" cy="564" rx="420" ry="125" fill="url(#rGlow)"/>

  <!-- Outer Frame -->
  <rect x="14" y="14" width="1572" height="672" rx="8" fill="none" stroke="#ffffff" stroke-opacity="0.1"/>
  <g stroke="#f2efea" stroke-opacity="0.45" stroke-width="1.2" fill="none">
    <path d="M26 40 V26 H40"/><path d="M1560 26 H1574 V40"/>
    <path d="M26 660 V674 H40"/><path d="M1560 674 H1574 V660"/>
  </g>
  <line x1="14" y1="58" x2="1586" y2="58" stroke="#ffffff" stroke-opacity="0.08"/>
  <line x1="14" y1="588" x2="1586" y2="588" stroke="#ffffff" stroke-opacity="0.08"/>

  <!-- Top Telemetry Bar -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" letter-spacing="1.8">
    <circle cx="44" cy="36" r="3.5" fill="#ff3b1d"/>
    <text x="58" y="40" fill="#f2efea">OPTICAL TRANSPORT // BSDF ENERGY TREE</text>
    <text x="800" y="40" text-anchor="middle" fill="#8d939e">BLENDER 5.2 · 3 SHADERS · 42 SOCKETS · AGX</text>
    <text x="1556" y="40" text-anchor="end" fill="#34d399">123 TESTS PASSING · CYCLES OPTIX</text>
  </g>

  <!-- Central Rangefinder Rings -->
  <g>{"".join(rings)}</g>

  <!-- Base Spectral Histogram -->
  <g stroke="#ffffff" stroke-opacity="0.07" stroke-width="0.6">
    <line x1="428" y1="486" x2="1172" y2="486"/>
    <line x1="428" y1="525" x2="1172" y2="525"/>
    <line x1="428" y1="564" x2="1172" y2="564" stroke-opacity="0.26"/>
  </g>
  <g>{"".join(hist)}</g>
  <polyline points="{" ".join(env_main)}" fill="none" stroke="#f2efea" stroke-opacity="0.62" stroke-width="1.0"/>
  <polyline points="{" ".join(env_cyan)}" fill="none" stroke="#00e5ff" stroke-opacity="0.52" stroke-width="0.85"/>

  <!-- Central Optical Tree: Braided Trunk + Capillaries + Signal Nodes -->
  <g fill="none" stroke-linecap="round">
    {"".join(trunk_fibers)}
    {"".join(bark_paths)}
    {"".join(vein_paths)}
  </g>
  <g filter="url(#nGlow)">{"".join(nodes_out)}</g>

  <!-- Precision Callout Leaders on Canopy -->
  <g font-family="ui-monospace, monospace" font-size="8.2" fill="#9aa3b2">
    <polyline points="562,158 492,118 424,118" fill="none" stroke="#00e5ff" stroke-opacity="0.45" stroke-width="0.8"/>
    <circle cx="562" cy="158" r="2.2" fill="#00e5ff"/><text x="424" y="112" fill="#00e5ff">THIN FILM [380nm]</text>

    <polyline points="1038,154 1108,118 1176,118" fill="none" stroke="#34d399" stroke-opacity="0.45" stroke-width="0.8"/>
    <circle cx="1038" cy="154" r="2.2" fill="#34d399"/><text x="1176" y="112" text-anchor="end" fill="#34d399">HG PHASE [g = 0.65]</text>

    <polyline points="598,328 492,344 424,344" fill="none" stroke="#ff3b1d" stroke-opacity="0.5" stroke-width="0.8"/>
    <circle cx="598" cy="328" r="2.2" fill="#ff3b1d"/><text x="424" y="338" fill="#ff3b1d">MULTISCATTER GGX</text>

    <polyline points="1002,328 1108,344 1176,344" fill="none" stroke="#ffe66d" stroke-opacity="0.5" stroke-width="0.8"/>
    <circle cx="1002" cy="328" r="2.2" fill="#ffe66d"/><text x="1176" y="338" text-anchor="end" fill="#ffe66d">DROPLET_MAT v4</text>
  </g>

  <!-- LEFT TELEMETRY COLUMN -->
  <g transform="translate(38, 76)">
    <!-- Mini Header KPI Strip -->
    <g font-family="ui-monospace, monospace">
      <text x="0" y="14" font-size="8.2" fill="#7f8794">SHADERS</text><text x="0" y="32" font-size="20" font-weight="700" fill="#f2efea">03</text>
      <text x="96" y="14" font-size="8.2" fill="#7f8794">SOCKETS</text><text x="96" y="32" font-size="20" font-weight="700" fill="#00e5ff">42</text>
      <text x="192" y="14" font-size="8.2" fill="#7f8794">MAX BOUNCE</text><text x="192" y="32" font-size="20" font-weight="700" fill="#ff3b1d">18</text>
      <text x="296" y="14" font-size="8.2" fill="#7f8794">COLOR</text><text x="296" y="32" font-size="20" font-weight="700" fill="#34d399">AgX</text>
    </g>

    <!-- Card 01: Principled BSDF -->
    <g transform="translate(0, 50)">
      <rect width="366" height="190" rx="6" fill="#080d12" fill-opacity="0.92" stroke="#00e5ff" stroke-opacity="0.32"/>
      <rect width="3.5" height="190" rx="1.5" fill="#00e5ff"/>
      <text x="16" y="24" font-family="ui-monospace, monospace" font-size="9.5" fill="#00e5ff" letter-spacing="1.2">01 / PRINCIPLED BSDF</text>
      <text x="16" y="48" font-family="system-ui, sans-serif" font-size="19" font-weight="700" fill="#f2efea">COAT · FRESNEL · SSS</text>
      <!-- Socket color key (authentic Blender!) -->
      <g transform="translate(16, 66)" font-family="ui-monospace, monospace" font-size="8.2" fill="#9aa3b2">
        <circle cx="4" cy="-3" r="3" fill="#facc15"/><text x="12" y="0">COLOR</text>
        <circle cx="64" cy="-3" r="3" fill="#94a3b8"/><text x="72" y="0">FLOAT</text>
        <circle cx="122" cy="-3" r="3" fill="#a78bfa"/><text x="130" y="0">VEC</text>
        <circle cx="168" cy="-3" r="3" fill="#34d399"/><text x="176" y="0">BSDF</text>
      </g>
      <g transform="translate(16, 94)" font-family="ui-monospace, monospace" font-size="9.0">
        <text x="0" y="0" fill="#7f8794">COAT IOR</text><text x="148" y="0" text-anchor="end" fill="#f2efea">1.500</text>
        <text x="0" y="18" fill="#7f8794">F0 (0°)</text><text x="148" y="18" text-anchor="end" fill="#f2efea">0.040</text>
        <text x="0" y="36" fill="#7f8794">R(90°)</text><text x="148" y="36" text-anchor="end" fill="#00e5ff">1.000</text>
        <text x="0" y="54" fill="#7f8794">THIN FILM</text><text x="148" y="54" text-anchor="end" fill="#f2efea">380nm</text>
        <text x="0" y="76" font-size="7.8" fill="#5b6675">SCHLICK: F0+(1−F0)(1−cosθ)⁵</text>
      </g>
      <!-- Live Fresnel Plot -->
      <g transform="translate(194, 84)">
        <rect width="154" height="84" rx="4" fill="#0c1219" stroke="#ffffff" stroke-opacity="0.08"/>
        <line x1="12" y1="68" x2="142" y2="68" stroke="#ffffff" stroke-opacity="0.16"/>
        <line x1="12" y1="12" x2="12" y2="68" stroke="#ffffff" stroke-opacity="0.16"/>
        <path d="M12 65 Q96 63, 142 14" fill="none" stroke="#00e5ff" stroke-width="1.6"/>
        <path d="M12 46 Q96 44, 142 14" fill="none" stroke="#ffe66d" stroke-opacity="0.45" stroke-width="1.0" stroke-dasharray="2 2"/>
        <circle cx="142" cy="14" r="2.4" fill="#00e5ff"/>
        <text x="12" y="79" font-family="ui-monospace, monospace" font-size="7.2" fill="#6f7885">0° NORM</text>
        <text x="142" y="79" text-anchor="end" font-family="ui-monospace, monospace" font-size="7.2" fill="#00e5ff">90° GRAZE</text>
      </g>
    </g>

    <!-- Card 02: Metallic BSDF -->
    <g transform="translate(0, 256)">
      <rect width="366" height="190" rx="6" fill="#080d12" fill-opacity="0.92" stroke="#ff3b1d" stroke-opacity="0.34"/>
      <rect width="3.5" height="190" rx="1.5" fill="#ff3b1d"/>
      <text x="16" y="24" font-family="ui-monospace, monospace" font-size="9.5" fill="#ff3b1d" letter-spacing="1.2">02 / METALLIC BSDF</text>
      <text x="16" y="48" font-family="system-ui, sans-serif" font-size="19" font-weight="700" fill="#f2efea">MULTISCATTER GGX</text>
      <text x="16" y="68" font-family="ui-monospace, monospace" font-size="8.6" fill="#8d939e">F82 Tint &amp; Physical Conductor (n, k)</text>
      <g transform="translate(16, 94)" font-family="ui-monospace, monospace" font-size="9.0">
        <text x="0" y="0" fill="#7f8794">AL F0</text><text x="148" y="0" text-anchor="end" fill="#f2efea">~0.91</text>
        <text x="0" y="18" fill="#7f8794">ROUGH</text><text x="148" y="18" text-anchor="end" fill="#f2efea">0.18–0.32</text>
        <text x="0" y="36" fill="#7f8794">MODEL</text><text x="148" y="36" text-anchor="end" fill="#ff3b1d">MGGX</text>
        <text x="0" y="54" fill="#7f8794">TANGENT</text><text x="148" y="54" text-anchor="end" fill="#f2efea">ANISO</text>
        <text x="0" y="76" font-size="7.8" fill="#5b6675">ENERGY RECOVERED AT HIGH α</text>
      </g>
      <!-- Distribution Curves (Beckmann / GGX / Multiscatter GGX) -->
      <g transform="translate(-84, 8)">
        <rect x="278" y="76" width="154" height="84" rx="4" fill="#0c1219" stroke="#ffffff" stroke-opacity="0.08"/>
        <polyline points="{" ".join(dist_beck)}" fill="none" stroke="#94a3b8" stroke-opacity="0.65" stroke-width="0.9" stroke-dasharray="2 2"/>
        <polyline points="{" ".join(dist_ggx)}" fill="none" stroke="#ffe66d" stroke-opacity="0.85" stroke-width="1.1"/>
        <polyline points="{" ".join(dist_mggx)}" fill="none" stroke="#ff3b1d" stroke-width="1.6"/>
        <text x="288" y="156" font-family="ui-monospace, monospace" font-size="6.8" fill="#94a3b8">BECK</text>
        <text x="330" y="156" font-family="ui-monospace, monospace" font-size="6.8" fill="#ffe66d">GGX</text>
        <text x="368" y="156" font-family="ui-monospace, monospace" font-size="6.8" fill="#ff3b1d">M-GGX</text>
      </g>
    </g>

    <!-- Bottom Mini Roughness Sparkline -->
    <g transform="translate(0, 460)" font-family="ui-monospace, monospace" font-size="7.8" fill="#6f7885">
      <text x="0" y="10">MICROFACET ENERGY RETENTION</text>
      <text x="366" y="10" text-anchor="end" fill="#ff3b1d">α 0.00 → 1.00</text>
      <rect x="0" y="18" width="366" height="4" fill="#18202a"/>
      <rect x="0" y="18" width="318" height="4" fill="#ff3b1d" fill-opacity="0.85"/>
    </g>
  </g>

  <!-- RIGHT TELEMETRY COLUMN -->
  <g transform="translate(1196, 76)">
    <g font-family="ui-monospace, monospace">
      <text x="0" y="14" font-size="8.2" fill="#7f8794">UNIT TESTS</text><text x="0" y="32" font-size="20" font-weight="700" fill="#34d399">123</text>
      <text x="96" y="14" font-size="8.2" fill="#7f8794">PRESETS</text><text x="96" y="32" font-size="20" font-weight="700" fill="#ffe66d">04</text>
      <text x="192" y="14" font-size="8.2" fill="#7f8794">DROPLET</text><text x="192" y="32" font-size="20" font-weight="700" fill="#00e5ff">1.4.8</text>
      <text x="296" y="14" font-size="8.2" fill="#7f8794">GPU</text><text x="296" y="32" font-size="20" font-weight="700" fill="#f2efea">4050</text>
    </g>

    <!-- Card 03: Refraction & Liquid Presets -->
    <g transform="translate(0, 50)">
      <rect width="366" height="190" rx="6" fill="#080d12" fill-opacity="0.92" stroke="#ffe66d" stroke-opacity="0.32"/>
      <rect x="362.5" width="3.5" height="190" rx="1.5" fill="#ffe66d"/>
      <text x="16" y="24" font-family="ui-monospace, monospace" font-size="9.5" fill="#ffe66d" letter-spacing="1.2">03 / REFRACTION &amp; PRESETS</text>
      <text x="16" y="48" font-family="system-ui, sans-serif" font-size="19" font-weight="700" fill="#f2efea">SNELL IOR MATRIX</text>
      <text x="16" y="68" font-family="ui-monospace, monospace" font-size="8.6" fill="#8d939e">droplet_generator.py + RED ice</text>
      <g transform="translate(16, 94)" font-family="ui-monospace, monospace" font-size="9.0">
        <text x="0" y="0" fill="#00e5ff">WATER</text><text x="148" y="0" text-anchor="end" fill="#f2efea">1.333</text>
        <text x="0" y="18" fill="#34d399">MORNING DEW</text><text x="148" y="18" text-anchor="end" fill="#f2efea">1.333</text>
        <text x="0" y="36" fill="#94a3b8">CLEAR ICE</text><text x="148" y="36" text-anchor="end" fill="#f2efea">1.309</text>
        <text x="0" y="54" fill="#ffe66d">AMBER OIL</text><text x="148" y="54" text-anchor="end" fill="#f2efea">1.470</text>
        <text x="0" y="72" fill="#ff3b1d">THICK SYRUP</text><text x="148" y="72" text-anchor="end" fill="#ff3b1d">1.510</text>
      </g>
      <!-- Snell bend ray diagram -->
      <g transform="translate(194, 84)">
        <rect width="154" height="84" rx="4" fill="#0c1219" stroke="#ffffff" stroke-opacity="0.08"/>
        <rect x="0" y="42" width="154" height="42" fill="#00e5ff" fill-opacity="0.07"/>
        <line x1="0" y1="42" x2="154" y2="42" stroke="#00e5ff" stroke-opacity="0.45" stroke-width="0.9"/>
        <line x1="77" y1="8" x2="77" y2="76" stroke="#ffffff" stroke-opacity="0.18" stroke-dasharray="2 3"/>
        <line x1="20" y1="10" x2="77" y2="42" stroke="#f2efea" stroke-width="1.3"/>
        <line x1="77" y1="42" x2="132" y2="14" stroke="#f2efea" stroke-opacity="0.35" stroke-dasharray="3 2"/>
        <line x1="77" y1="42" x2="112" y2="76" stroke="#00e5ff" stroke-width="1.4"/>
        <line x1="77" y1="42" x2="104" y2="76" stroke="#ffe66d" stroke-width="1.2"/>
        <line x1="77" y1="42" x2="96" y2="76" stroke="#ff3b1d" stroke-width="1.1"/>
        <text x="8" y="20" font-family="ui-monospace, monospace" font-size="6.8" fill="#8d939e">n1=1.000</text>
        <text x="8" y="76" font-family="ui-monospace, monospace" font-size="6.8" fill="#00e5ff">n2=1.33–1.51</text>
      </g>
    </g>

    <!-- Card 04: Principled Volume -->
    <g transform="translate(0, 256)">
      <rect width="366" height="190" rx="6" fill="#080d12" fill-opacity="0.92" stroke="#34d399" stroke-opacity="0.32"/>
      <rect x="362.5" width="3.5" height="190" rx="1.5" fill="#34d399"/>
      <text x="16" y="24" font-family="ui-monospace, monospace" font-size="9.5" fill="#34d399" letter-spacing="1.2">04 / PRINCIPLED VOLUME</text>
      <text x="16" y="48" font-family="system-ui, sans-serif" font-size="19" font-weight="700" fill="#f2efea">PHASE &amp; BLACKBODY</text>
      <text x="16" y="68" font-family="ui-monospace, monospace" font-size="8.6" fill="#8d939e">EXO Cloud Shell · Cold Haze</text>
      <g transform="translate(16, 94)" font-family="ui-monospace, monospace" font-size="9.0">
        <text x="0" y="0" fill="#7f8794">ANISO g</text><text x="148" y="0" text-anchor="end" fill="#34d399">0.65</text>
        <text x="0" y="18" fill="#7f8794">VOL BNS</text><text x="148" y="18" text-anchor="end" fill="#f2efea">02</text>
        <text x="0" y="36" fill="#7f8794">ABSORB</text><text x="148" y="36" text-anchor="end" fill="#f2efea">0.0–4.0</text>
        <text x="0" y="54" fill="#7f8794">SHELL</text><text x="148" y="54" text-anchor="end" fill="#f2efea">1.004×</text>
        <text x="0" y="72" font-size="7.2" fill="#8d939e">1K → 10K KELVIN</text>
      </g>
      <rect x="16" y="170" width="148" height="6" rx="2" fill="url(#blackbody)"/>
      <!-- 3-curve Polar HG Phase Plot -->
      <g transform="translate(0, 0)">
        <rect x="194" y="84" width="154" height="84" rx="4" fill="#0c1219" stroke="#ffffff" stroke-opacity="0.08"/>
        <g transform="translate(-14, 4)">{"".join(hg_curves)}</g>
        <circle cx="270" cy="126" r="2.2" fill="#f2efea"/>
        <text x="202" y="160" font-family="ui-monospace, monospace" font-size="6.8" fill="#64748b">g=0.0</text>
        <text x="242" y="160" font-family="ui-monospace, monospace" font-size="6.8" fill="#00e5ff">g=0.4</text>
        <text x="282" y="160" font-family="ui-monospace, monospace" font-size="6.8" fill="#34d399">g=0.65</text>
      </g>
    </g>

    <!-- Bottom Cycles Light Paths Budget Bar -->
    <g transform="translate(0, 460)" font-family="ui-monospace, monospace" font-size="7.8" fill="#6f7885">
      <text x="0" y="10">CYCLES LIGHT PATH BUDGET</text>
      <text x="366" y="10" text-anchor="end" fill="#34d399">D6 · G6 · T18 · V2 · TR10</text>
      <rect x="0" y="18" width="90" height="4" fill="#00e5ff"/>
      <rect x="92" y="18" width="90" height="4" fill="#ff3b1d"/>
      <rect x="184" y="18" width="118" height="4" fill="#ffe66d"/>
      <rect x="304" y="18" width="22" height="4" fill="#34d399"/>
      <rect x="328" y="18" width="38" height="4" fill="#94a3b8"/>
    </g>
  </g>

  <!-- Bottom 7-Column Architectural Telemetry Ledger -->
  {"".join(fc_els)}
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg):,} bytes, {len(vein_paths)} capillaries, {len(nodes_out)} nodes)")


if __name__ == "__main__":
    target = Path(
        r"C:\Users\yashv\.gemini\antigravity\brain\ecb3d642-c785-4202-9561-bad00e6166f7\scratch\3D-PORTFOLIO\3D-PORTFOLIO-main\assets\materials-stack.svg"
    )
    generate_materials_stack(target)
