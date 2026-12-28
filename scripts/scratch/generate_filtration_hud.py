"""Generate a Control-AI-inspired filtration-hud.svg for Droplet Generator."""
import math
from pathlib import Path


def generate_filtration_hud(out_path: Path):
    # Canvas: 1400 x 660
    # Left core: (165, 345)
    # Tier 1 cards: x=315..495
    # Tier 2 fan arc: centered around x=495..880
    # Right Inspector panel: x=945..1355

    cx, cy = 165.0, 345.0

    # Tier 1 cards: (y_center, num, title, subtitle, accent, is_active)
    tier1 = [
        (165, "01", "Surface Beads",   "Area-weighted + Grid",  "#00e5ff", False),
        (255, "02", "Microdroplets",   "3-tier mist packing",   "#38bdf8", False),
        (345, "03", "Flowing Trails",  "Gravity + bead merge",  "#ffe66d", True),
        (435, "04", "Cold Haze",       "Wiped frost shell",     "#34d399", False),
        (525, "05", "Base Moisture",   "Cloudy film layer",     "#ff9ecb", False),
    ]

    # Connections from Core Orb -> Tier 1 cards
    core_links = []
    tier1_cards = []
    for yc, num, title, sub, acc, active in tier1:
        x_end = 315.0
        stroke_col = "#ffe66d" if active else "#00e5ff"
        stroke_op = "0.75" if active else "0.24"
        stroke_w = "1.6" if active else "1.0"
        core_links.append(
            f'<path d="M{cx + 52:.1f} {cy:.1f} C{cx + 105:.1f} {cy:.1f},{x_end - 55:.1f} {yc:.1f},{x_end:.1f} {yc:.1f}" '
            f'fill="none" stroke="{stroke_col}" stroke-opacity="{stroke_op}" stroke-width="{stroke_w}"/>'
        )
        bg = "#14181f" if active else "#0a0e14"
        border = "#ffe66d" if active else "#ffffff"
        b_op = "0.75" if active else "0.14"
        glow_attr = ' filter="url(#amber-glow)"' if active else ""
        tier1_cards.append(f'''
        <g{glow_attr}>
          <rect x="315" y="{yc - 32}" width="185" height="64" rx="8" fill="{bg}" fill-opacity="0.92" stroke="{border}" stroke-opacity="{b_op}" stroke-width="{1.4 if active else 1}"/>
          <circle cx="333" cy="{yc - 11}" r="5" fill="{acc}" fill-opacity="0.22" stroke="{acc}" stroke-width="1.2"/>
          <text x="346" y="{yc - 6}" fill="#f2efea" font-family="system-ui, -apple-system, sans-serif" font-size="16" font-weight="700">{num}</text>
          <text x="374" y="{yc - 7}" fill="{acc}" font-family="ui-monospace, monospace" font-size="10" letter-spacing="0.8">{title.upper()}</text>
          <text x="329" y="{yc + 17}" fill="#7f8794" font-family="ui-monospace, monospace" font-size="10">{sub}</text>
        </g>''')

    # Tier 2: 16 nodes fanning out in a sweeping vertical arc from active card (500, 345)
    tier2_items = [
        ("droplets.generate",     "Modal 35ms",     ["#00e5ff", "#34d399"]),
        ("droplets.apply_look",   "Cold / Rain",    ["#00e5ff", "#ffe66d"]),
        ("droplets.generate_haze","Wiped Mask",     ["#34d399", "#00e5ff"]),
        ("PRESET // Water",       "IOR 1.333",      ["#00e5ff", "#a5f3fc"]),
        ("PRESET // Morning Dew", "IOR 1.333",      ["#34d399", "#ffe66d"]),
        ("PRESET // Amber Oil",   "IOR 1.470",      ["#ffe66d", "#fb923c"]),
        ("PRESET // Thick Syrup", "IOR 1.510",      ["#ff3b1d", "#ffe66d"]),
        ("DropletMat v4",         "Shader Group",   ["#00e5ff", "#ff9ecb"]),
        ("Droplet_Formation",     "Geo Nodes",      ["#38bdf8", "#34d399"]),
        ("Droplet_Flow",          "Geo Nodes",      ["#ffe66d", "#ff3b1d"]),
        ("FAST_MESH_BUILD",       "NumPy Buffer",   ["#34d399", "#00e5ff"]),
        ("CONFORM_BVH",           "Curvature Snap", ["#00e5ff", "#818cf8"]),
        ("MICRO_PACK_MAX",        "0.50 Packing",   ["#38bdf8", "#f2efea"]),
        ("TRAIL_MAP",             "Bump Relief",    ["#ffe66d", "#ff9ecb"]),
        ("GEOM_SEG_BOOST",        "8–40 Segs",      ["#818cf8", "#00e5ff"]),
        ("pytest // 123 passed",  "Pure-Py Stubs",  ["#34d399", "#34d399"]),
    ]

    fan_links = []
    fan_nodes = []
    n_items = len(tier2_items)
    arc_cx, arc_cy = 500.0, 345.0
    for i, (label, meta, pips) in enumerate(tier2_items):
        # Angle from -68 deg to +68 deg
        t = i / (n_items - 1)
        ang = math.radians(-68.0 + t * 136.0)
        # Elliptical arc so top/bottom curve gracefully toward the center column
        tx = 555.0 + math.cos(ang) * 215.0
        ty = 345.0 + math.sin(ang) * 265.0

        # Smooth S-curve from active card right edge (500, 345)
        c1x = 500.0 + 95.0
        c1y = 345.0
        c2x = tx - 85.0
        c2y = ty
        mid_dist = abs(t - 0.5)
        op = round(0.58 - mid_dist * 0.28, 2)
        col = "#ffe66d" if 0.28 <= t <= 0.72 else "#7dd3fc"
        fan_links.append(
            f'<path d="M500.0 345.0 C{c1x:.1f} {c1y:.1f},{c2x:.1f} {c2y:.1f},{tx:.1f} {ty:.1f}" '
            f'fill="none" stroke="{col}" stroke-opacity="{op}" stroke-width="1.05"/>'
        )
        fan_nodes.append(
            f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="3.2" fill="#060a0e" stroke="{pips[0]}" stroke-width="1.4"/>'
            f'<text x="{tx + 10:.1f}" y="{ty - 2:.1f}" fill="#e6edf3" font-family="ui-monospace, monospace" font-size="10.5">{label}</text>'
            f'<text x="{tx + 10:.1f}" y="{ty + 10:.1f}" fill="#6e7785" font-family="ui-monospace, monospace" font-size="8.5">{meta}</text>'
            f'<rect x="{tx + 148:.1f}" y="{ty - 6:.1f}" width="6" height="4" rx="1" fill="{pips[0]}"/>'
            f'<rect x="{tx + 157:.1f}" y="{ty - 6:.1f}" width="6" height="4" rx="1" fill="{pips[1]}"/>'
        )

    # Bar histogram inside Inspector (matching reference Sentiment Rate bars)
    bars = []
    bar_heights = [10, 14, 18, 24, 34, 42, 48, 44, 38, 30, 26, 22, 28, 34, 24, 18, 12, 16, 12, 8]
    for idx, bh in enumerate(bar_heights):
        bx = 1170 + idx * 8
        by = 304 - bh
        bcol = "#00e5ff" if idx < 8 else ("#ffe66d" if idx < 15 else "#ff3b1d")
        bars.append(f'<rect x="{bx}" y="{by}" width="4.5" height="{bh}" rx="1.5" fill="{bcol}" fill-opacity="0.82"/>')

    # Core orbital speckles
    orb_dots = []
    for k in range(36):
        a = math.radians(k * 10)
        rr = 36 + (k % 3) * 5
        dx = cx + math.cos(a) * rr
        dy = cy + math.sin(a) * rr
        dcol = "#00e5ff" if k % 2 == 0 else "#a855f7"
        orb_dots.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="1.2" fill="{dcol}" fill-opacity="0.65"/>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 660" role="img" aria-label="Droplet Generator BPY Node Topology &amp; Telemetry HUD">
  <defs>
    <pattern id="hud-grid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" fill="none" stroke="#ffffff" stroke-opacity="0.025" stroke-width="1"/>
    </pattern>
    <radialGradient id="bg-teal" cx="26%" cy="52%" r="55%">
      <stop offset="0%" stop-color="#0b2830" stop-opacity="0.55"/>
      <stop offset="55%" stop-color="#061218" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#030508" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb-core" cx="40%" cy="35%" r="60%">
      <stop offset="0%" stop-color="#e0f2fe"/>
      <stop offset="38%" stop-color="#38bdf8"/>
      <stop offset="75%" stop-color="#6366f1"/>
      <stop offset="100%" stop-color="#1e1b4b"/>
    </radialGradient>
    <radialGradient id="emit-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffe66d" stop-opacity="0.55"/>
      <stop offset="45%" stop-color="#ffe66d" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#030508" stop-opacity="0"/>
    </radialGradient>
    <filter id="amber-glow" x="-15%" y="-25%" width="130%" height="150%">
      <feGaussianBlur stdDeviation="5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="orb-blur" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="12"/>
    </filter>
  </defs>

  <!-- Background -->
  <rect width="1400" height="660" fill="#030508"/>
  <rect width="1400" height="660" fill="url(#hud-grid)"/>
  <rect width="1400" height="660" fill="url(#bg-teal)"/>
  <rect x="12" y="12" width="1376" height="636" rx="12" fill="none" stroke="#ffffff" stroke-opacity="0.1"/>

  <!-- Top Control Bar (Control AI Style) -->
  <g transform="translate(28, 26)">
    <circle cx="14" cy="14" r="10" fill="#0b1116" stroke="#00e5ff" stroke-opacity="0.5"/>
    <circle cx="14" cy="14" r="3.5" fill="#00e5ff"/>
    <text x="34" y="12" fill="#f2efea" font-family="system-ui, sans-serif" font-size="12" font-weight="600">Droplet Generator</text>
    <text x="34" y="25" fill="#7f8794" font-family="ui-monospace, monospace" font-size="10">BPY Node Platform · v1.4.8</text>

    <!-- Center Toolbar Pills -->
    <g transform="translate(505, 0)" font-family="ui-monospace, monospace" font-size="11" fill="#9aa3b2">
      <rect x="0" y="0" width="210" height="30" rx="8" fill="#0a0f14" stroke="#ffffff" stroke-opacity="0.12"/>
      <rect x="6" y="4" width="28" height="22" rx="5" fill="#141c24" stroke="#00e5ff" stroke-opacity="0.4"/>
      <text x="20" y="19" text-anchor="middle" fill="#00e5ff">◈</text>
      <text x="52" y="19" text-anchor="middle">⊞</text>
      <text x="84" y="19" text-anchor="middle">+</text>
      <text x="112" y="19" text-anchor="middle">−</text>
      <line x1="130" y1="6" x2="130" y2="24" stroke="#ffffff" stroke-opacity="0.1"/>
      <text x="154" y="19" text-anchor="middle" fill="#34d399">●4</text>
      <text x="188" y="19" text-anchor="middle" fill="#ffe66d">⚙</text>
    </g>

    <!-- Top-Right Pill -->
    <g transform="translate(1155, 0)">
      <rect x="0" y="0" width="185" height="30" rx="8" fill="#0d141b" stroke="#00e5ff" stroke-opacity="0.35"/>
      <text x="92" y="19" text-anchor="middle" fill="#f2efea" font-family="ui-monospace, monospace" font-size="11">+ Generate Droplets</text>
    </g>
  </g>

  <!-- Left Core Node: Target Mesh -->
  <g>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="118" fill="#081318" fill-opacity="0.55" stroke="#ffffff" stroke-opacity="0.06"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="82" fill="none" stroke="#00e5ff" stroke-opacity="0.14" stroke-dasharray="3 5"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="54" fill="none" stroke="#ffffff" stroke-opacity="0.12"/>
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="30" fill="#38bdf8" fill-opacity="0.28" filter="url(#orb-blur)"/>
    {"".join(orb_dots)}
    <circle cx="{cx:.0f}" cy="{cy:.0f}" r="22" fill="url(#orb-core)" stroke="#a5f3fc" stroke-opacity="0.65" stroke-width="1"/>
    <text x="{cx:.0f}" y="{cy - 58:.0f}" text-anchor="middle" fill="#e6edf3" font-family="system-ui, sans-serif" font-size="12" font-weight="600">Target Mesh</text>
    <text x="{cx:.0f}" y="{cy - 43:.0f}" text-anchor="middle" fill="#7f8794" font-family="ui-monospace, monospace" font-size="9.5">EVALUATED BVH</text>
    <rect x="{cx - 34:.0f}" y="{cy + 46:.0f}" width="68" height="16" rx="4" fill="#0b1218" stroke="#ffffff" stroke-opacity="0.15"/>
    <text x="{cx:.0f}" y="{cy + 57:.0f}" text-anchor="middle" fill="#9aa3b2" font-family="ui-monospace, monospace" font-size="8.5">NON-DESTR</text>
  </g>

  <!-- Core -> Tier 1 Links -->
  <g>{"".join(core_links)}</g>

  <!-- Tier 1 Branch Cards -->
  <g>{"".join(tier1_cards)}</g>

  <!-- Emitter Flare on Active Card Right Edge -->
  <circle cx="500" cy="345" r="38" fill="url(#emit-glow)"/>

  <!-- Tier 2 Radial Fan-Out Links & Nodes -->
  <g>{"".join(fan_links)}</g>
  <g>{"".join(fan_nodes)}</g>

  <!-- Right-Side Inspector Drawer (Control AI Panel) -->
  <g transform="translate(955, 78)">
    <rect x="0" y="0" width="405" height="552" rx="14" fill="#090e14" fill-opacity="0.92" stroke="#ffffff" stroke-opacity="0.14"/>

    <!-- Panel Header -->
    <text x="22" y="34" fill="#00e5ff" font-family="ui-monospace, monospace" font-size="10.5" letter-spacing="1.2">BPY // PROCEDURAL SURFACE SYSTEM</text>
    <text x="22" y="62" fill="#f2efea" font-family="system-ui, sans-serif" font-size="20" font-weight="700">Droplet Generator v1.4.8</text>
    <text x="22" y="84" fill="#7f8794" font-family="system-ui, sans-serif" font-size="12">Collision-aware water beads &amp; condensation</text>

    <!-- Status Badge & Action Button -->
    <rect x="22" y="98" width="64" height="20" rx="4" fill="#06281e" stroke="#34d399" stroke-opacity="0.5"/>
    <text x="54" y="112" text-anchor="middle" fill="#34d399" font-family="ui-monospace, monospace" font-size="10">ACTIVE</text>
    <text x="98" y="112" fill="#7f8794" font-family="ui-monospace, monospace" font-size="10">Blender 5.2 LTS · Cycles &amp; EEVEE</text>

    <!-- Coverage & Packing Histogram Card -->
    <g transform="translate(22, 134)">
      <rect x="0" y="0" width="361" height="114" rx="10" fill="#0d131a" stroke="#ffffff" stroke-opacity="0.1"/>
      <text x="16" y="24" fill="#9aa3b2" font-family="ui-monospace, monospace" font-size="10">MAX COVERAGE FRACTION</text>
      <rect x="275" y="12" width="70" height="18" rx="4" fill="#1e1b10" stroke="#ffe66d" stroke-opacity="0.45"/>
      <text x="310" y="24" text-anchor="middle" fill="#ffe66d" font-family="ui-monospace, monospace" font-size="9">3-TIER</text>

      <text x="16" y="72" fill="#f2efea" font-family="system-ui, sans-serif" font-size="36" font-weight="700">65%</text>
      <text x="94" y="58" fill="#34d399" font-family="ui-monospace, monospace" font-size="10">0.50 micro</text>
      <text x="94" y="72" fill="#7f8794" font-family="ui-monospace, monospace" font-size="9.5">packing cap</text>
      <text x="16" y="98" fill="#7f8794" font-family="ui-monospace, monospace" font-size="9.5">Fine 58% · Med 32% · Large 10%</text>
    </g>
    <!-- Bars rendered in absolute SVG coords inside the card -->
    <g transform="translate(-955, -78)">{"".join(bars)}</g>

    <!-- 2x2 KPI Grid -->
    <g transform="translate(22, 264)">
      <rect x="0" y="0" width="174" height="82" rx="10" fill="#0d131a" stroke="#ffffff" stroke-opacity="0.09"/>
      <text x="16" y="34" fill="#f2efea" font-family="system-ui, sans-serif" font-size="24" font-weight="700">123</text>
      <text x="16" y="54" fill="#9aa3b2" font-family="system-ui, sans-serif" font-size="11">Unit Tests Passing</text>
      <text x="16" y="69" fill="#34d399" font-family="ui-monospace, monospace" font-size="9">pytest · 0 failed</text>

      <rect x="187" y="0" width="174" height="82" rx="10" fill="#0d131a" stroke="#ffffff" stroke-opacity="0.09"/>
      <text x="203" y="34" fill="#f2efea" font-family="system-ui, sans-serif" font-size="24" font-weight="700">4</text>
      <text x="203" y="54" fill="#9aa3b2" font-family="system-ui, sans-serif" font-size="11">Liquid Presets</text>
      <text x="203" y="69" fill="#00e5ff" font-family="ui-monospace, monospace" font-size="9">Water · Dew · Oil · Syrup</text>

      <rect x="0" y="94" width="174" height="82" rx="10" fill="#0d131a" stroke="#ffffff" stroke-opacity="0.09"/>
      <text x="16" y="128" fill="#f2efea" font-family="system-ui, sans-serif" font-size="24" font-weight="700">35ms</text>
      <text x="16" y="148" fill="#9aa3b2" font-family="system-ui, sans-serif" font-size="11">Modal Slice Budget</text>
      <text x="16" y="163" fill="#ffe66d" font-family="ui-monospace, monospace" font-size="9">Esc-cancellable UI</text>

      <rect x="187" y="94" width="174" height="82" rx="10" fill="#0d131a" stroke="#ffffff" stroke-opacity="0.09"/>
      <text x="203" y="128" fill="#f2efea" font-family="system-ui, sans-serif" font-size="24" font-weight="700">6</text>
      <text x="203" y="148" fill="#9aa3b2" font-family="system-ui, sans-serif" font-size="11">Max Flow Merges</text>
      <text x="203" y="163" fill="#ff9ecb" font-family="ui-monospace, monospace" font-size="9">Geo Nodes playback</text>
    </g>

    <!-- Bottom Shader & Engine Analysis Strip -->
    <g transform="translate(22, 456)">
      <rect x="0" y="0" width="361" height="76" rx="10" fill="#0d131a" stroke="#00e5ff" stroke-opacity="0.22"/>
      <text x="16" y="22" fill="#00e5ff" font-family="ui-monospace, monospace" font-size="10">◈ SHADER &amp; ARCHITECTURE</text>
      <text x="16" y="42" fill="#f2efea" font-family="system-ui, sans-serif" font-size="12" font-weight="600">DropletMat v4 + Fast NumPy Mesh Build</text>
      <text x="16" y="60" fill="#7f8794" font-family="ui-monospace, monospace" font-size="10">foreach_set() · BVHTree · No base mesh edits</text>
    </g>
  </g>
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg):,} bytes)")


if __name__ == "__main__":
    target = Path(
        r"C:\Users\yashv\.gemini\antigravity\brain\ecb3d642-c785-4202-9561-bad00e6166f7\scratch\3D-PORTFOLIO\3D-PORTFOLIO-main\assets\filtration-hud.svg"
    )
    generate_filtration_hud(target)
