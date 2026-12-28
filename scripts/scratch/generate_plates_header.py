"""Generate an over-engineered, Swiss-technical plates-header.svg for projects/README.md."""
import math
import random
from pathlib import Path


def generate_plates_header(out_path: Path):
    rng = random.Random(2026053)

    # Top & bottom film-gate / ruler ticks
    ticks = []
    for x in range(40, 1580, 20):
        h = 8 if x % 100 == 0 else 4
        op = "0.28" if x % 100 == 0 else "0.1"
        ticks.append(f'<line x1="{x}" y1="16" x2="{x}" y2="{16 + h}" stroke="#fff" stroke-opacity="{op}"/>')
        ticks.append(f'<line x1="{x}" y1="544" x2="{x}" y2="{544 - h}" stroke="#fff" stroke-opacity="{op}"/>')

    # Chiaroscuro halftone wave field behind left title (top-left)
    halftone = []
    for row in range(6):
        for col in range(34):
            hx = 68 + col * 16
            hy = 76 + row * 12
            wave = 0.5 + 0.5 * math.sin(col * 0.28 + row * 0.65)
            r = round(0.6 + wave * 1.4, 2)
            op = round(0.08 + wave * 0.26, 2)
            col_hex = "#ff3b1d" if (col > 24 and row < 2) else "#f2efea"
            halftone.append(f'<circle cx="{hx}" cy="{hy}" r="{r}" fill="{col_hex}" fill-opacity="{op}"/>')

    # Plate 02 (EXO) procedural Voronoi star specks + strata arcs
    exo_stars = []
    for _ in range(28):
        sx = rng.uniform(1008, 1244)
        sy = rng.uniform(108, 250)
        sr = round(rng.uniform(0.5, 1.3), 2)
        so = round(rng.uniform(0.25, 0.75), 2)
        exo_stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr}" fill="#f2efea" fill-opacity="{so}"/>')

    # Plate 03 (DEW) collision-aware droplet scatter + flow curves
    dew_dots = []
    for _ in range(32):
        dx = rng.uniform(1292, 1514)
        dy = rng.uniform(118, 252)
        dr = round(rng.uniform(1.0, 4.2), 2)
        dcol = rng.choice(["#00e5ff", "#34d399", "#a5f3fc"])
        dop = round(rng.uniform(0.35, 0.85), 2)
        dew_dots.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="{dr}" fill="none" stroke="{dcol}" stroke-opacity="{dop}" stroke-width="1"/>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 560" role="img" aria-label="Exhibition Plates — Technical Index &amp; Visual Schematics">
  <defs>
    <pattern id="dot-grid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.8" fill="#ffffff" fill-opacity="0.12"/>
    </pattern>
    <pattern id="fine-grid" width="80" height="80" patternUnits="userSpaceOnUse">
      <path d="M80 0H0V80" fill="none" stroke="#ffffff" stroke-opacity="0.045" stroke-width="1"/>
    </pattern>
    <linearGradient id="red-card-grad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ff3b1d" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#00e5ff" stop-opacity="0.12"/>
    </linearGradient>
    <radialGradient id="exo-planet-grad" cx="38%" cy="38%" r="62%">
      <stop offset="0%" stop-color="#ffe66d"/>
      <stop offset="48%" stop-color="#ff5a36"/>
      <stop offset="85%" stop-color="#45120b"/>
      <stop offset="100%" stop-color="#050608"/>
    </radialGradient>
    <radialGradient id="dew-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#00e5ff" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#050608" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Obsidian Base & Grids -->
  <rect width="1600" height="560" fill="#040507"/>
  <rect width="1600" height="560" fill="url(#dot-grid)"/>
  <rect width="1600" height="560" fill="url(#fine-grid)"/>

  <!-- Outer Registration Frame -->
  <rect x="16" y="16" width="1568" height="528" rx="6" fill="none" stroke="#ffffff" stroke-opacity="0.12"/>
  <g>{"".join(ticks)}</g>

  <!-- Corner Marks -->
  <g stroke="#f2efea" stroke-opacity="0.55" stroke-width="1.4" fill="none">
    <path d="M28 44 V28 H44"/>
    <path d="M1556 28 H1572 V44"/>
    <path d="M28 516 V532 H44"/>
    <path d="M1556 532 H1572 V516"/>
  </g>

  <!-- Vertical Structural Divider -->
  <line x1="668" y1="16" x2="668" y2="544" stroke="#ffffff" stroke-opacity="0.1"/>
  <line x1="16" y1="62" x2="1584" y2="62" stroke="#ffffff" stroke-opacity="0.08"/>
  <line x1="16" y1="498" x2="1584" y2="498" stroke="#ffffff" stroke-opacity="0.08"/>

  <!-- Top Metadata Bar -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5" letter-spacing="2" fill="#8d939e">
    <circle cx="72" cy="40" r="3.5" fill="#ff3b1d"/>
    <text x="86" y="44" fill="#f2efea">CATALOG // PLATES 01–03</text>
    <text x="644" y="44" text-anchor="end">BLENDER 5.2 · CYCLES</text>
    <text x="700" y="44">TECHNICAL SCHEMATICS &amp; ARCHIVE INDEX</text>
    <text x="1532" y="44" text-anchor="end" fill="#ff3b1d">AVU STUDIO</text>
  </g>

  <!-- LEFT COLUMN: Swiss Editorial Title & 5-Pass Pipeline -->
  <g>{"".join(halftone)}</g>

  <g font-family="system-ui, -apple-system, 'Segoe UI', sans-serif" font-weight="700">
    <!-- Wireframe ghost behind PLATES -->
    <text x="72" y="344" font-size="82" letter-spacing="-3" fill="none" stroke="#ff3b1d" stroke-opacity="0.22" stroke-width="1">PLATES.</text>
    <text x="68" y="256" font-size="82" letter-spacing="-3" fill="#f2efea">EXHIBITION</text>
    <text x="68" y="340" font-size="82" letter-spacing="-3" fill="#ff3b1d">PLATES.</text>
  </g>

  <text x="68" y="384" font-family="system-ui, -apple-system, sans-serif" font-size="15.5" fill="#9aa3b2">
    Form emerges where light meets resistance.
  </text>
  <text x="68" y="406" font-family="ui-monospace, monospace" font-size="12" fill="#7f8794">
    Still-life refraction · orbital strata · procedural dew.
  </text>

  <!-- 5-Pass Pipeline Strip -->
  <g transform="translate(68, 434)" font-family="ui-monospace, monospace" font-size="9.5">
    <rect x="0"   y="0" width="108" height="36" rx="4" fill="#0b0e14" stroke="#ffffff" stroke-opacity="0.14"/>
    <text x="10"  y="15" fill="#7f8794">01</text><text x="10" y="28" fill="#f2efea">DISCOVER</text>

    <rect x="116" y="0" width="108" height="36" rx="4" fill="#0b0e14" stroke="#ffffff" stroke-opacity="0.14"/>
    <text x="126" y="15" fill="#7f8794">02</text><text x="126" y="28" fill="#f2efea">DIRECTION</text>

    <rect x="232" y="0" width="108" height="36" rx="4" fill="#0b0e14" stroke="#00e5ff" stroke-opacity="0.35"/>
    <text x="242" y="15" fill="#00e5ff">03</text><text x="242" y="28" fill="#f2efea">SHADING</text>

    <rect x="348" y="0" width="108" height="36" rx="4" fill="#0b0e14" stroke="#ff3b1d" stroke-opacity="0.4"/>
    <text x="358" y="15" fill="#ff3b1d">04</text><text x="358" y="28" fill="#f2efea">LIGHTING</text>

    <rect x="464" y="0" width="108" height="36" rx="4" fill="#0b0e14" stroke="#34d399" stroke-opacity="0.35"/>
    <text x="474" y="15" fill="#34d399">05</text><text x="474" y="28" fill="#f2efea">GRADE</text>
  </g>

  <!-- RIGHT COLUMN: 3 Technical Plate Cards + Brutalist Telemetry -->
  <!-- PLATE 01: RED -->
  <g transform="translate(700, 86)">
    <rect x="0" y="0" width="264" height="304" rx="8" fill="#080b10" stroke="#ff3b1d" stroke-opacity="0.45"/>
    <rect x="12" y="12" width="240" height="172" rx="5" fill="url(#red-card-grad)" stroke="#ffffff" stroke-opacity="0.1"/>
    <!-- Split-lit wireframe can + ice cubes -->
    <g transform="translate(132, 98)" fill="none">
      <line x1="-90" y1="-60" x2="-35" y2="-20" stroke="#ff3b1d" stroke-opacity="0.6" stroke-dasharray="3 3"/>
      <line x1="90" y1="-60" x2="35" y2="-20" stroke="#00e5ff" stroke-opacity="0.6" stroke-dasharray="3 3"/>
      <!-- Can silhouette -->
      <ellipse cx="0" cy="-42" rx="26" ry="9" stroke="#f2efea" stroke-opacity="0.85" stroke-width="1.2"/>
      <path d="M-26 -42 V36 A26 9 0 0 0 26 36 V-42" stroke="#f2efea" stroke-opacity="0.85" stroke-width="1.2"/>
      <ellipse cx="0" cy="-2" rx="26" ry="9" stroke="#ff3b1d" stroke-opacity="0.45" stroke-dasharray="2 3"/>
      <!-- Ice cubes -->
      <rect x="-56" y="24" width="26" height="24" transform="rotate(-12 -43 36)" stroke="#00e5ff" stroke-opacity="0.7"/>
      <rect x="28" y="22" width="26" height="24" transform="rotate(14 41 34)" stroke="#ff3b1d" stroke-opacity="0.7"/>
    </g>
    <text x="16" y="210" font-family="ui-monospace, monospace" font-size="10" fill="#ff3b1d" letter-spacing="1.4">PLATE 01 // EXHIBITED</text>
    <text x="16" y="234" font-family="system-ui, sans-serif" font-size="20" font-weight="700" fill="#f2efea">RED — Still Life</text>
    <text x="16" y="256" font-family="ui-monospace, monospace" font-size="10.5" fill="#9aa3b2">3840 × 2160 · 4K UHD</text>
    <text x="16" y="274" font-family="ui-monospace, monospace" font-size="10.5" fill="#7f8794">Cycles OptiX · Geo Nodes</text>
    <rect x="16" y="286" width="110" height="4" fill="#ff3b1d"/>
    <rect x="130" y="286" width="118" height="4" fill="#00e5ff"/>
  </g>

  <!-- PLATE 02: EXO -->
  <g transform="translate(984, 86)">
    <rect x="0" y="0" width="264" height="304" rx="8" fill="#080b10" stroke="#ffe66d" stroke-opacity="0.4"/>
    <rect x="12" y="12" width="240" height="172" rx="5" fill="#040508" stroke="#ffffff" stroke-opacity="0.1"/>
    <!-- Starfield -->
    <g transform="translate(-984, -86)">{"".join(exo_stars)}</g>
    <!-- Exoplanet + 1.004x cloud shell + 250mm orbital arcs -->
    <g transform="translate(132, 98)">
      <circle cx="0" cy="0" r="62" fill="none" stroke="#ffffff" stroke-opacity="0.12" stroke-dasharray="2 5"/>
      <circle cx="0" cy="0" r="50" fill="none" stroke="#ffe66d" stroke-opacity="0.35" stroke-width="1"/>
      <circle cx="0" cy="0" r="46" fill="url(#exo-planet-grad)"/>
      <path d="M-43 -10 Q0 -26 43 -10" fill="none" stroke="#040508" stroke-opacity="0.45" stroke-width="3"/>
      <path d="M-45 8 Q0 22 45 8" fill="none" stroke="#ffe66d" stroke-opacity="0.45" stroke-width="1.5"/>
    </g>
    <text x="16" y="210" font-family="ui-monospace, monospace" font-size="10" fill="#ffe66d" letter-spacing="1.4">PLATE 02 // EXHIBITED</text>
    <text x="16" y="234" font-family="system-ui, sans-serif" font-size="20" font-weight="700" fill="#f2efea">EXO — Exoplanet</text>
    <text x="16" y="256" font-family="ui-monospace, monospace" font-size="10.5" fill="#9aa3b2">2160 × 3840 · 9:16</text>
    <text x="16" y="274" font-family="ui-monospace, monospace" font-size="10.5" fill="#7f8794">250mm · 100% Procedural</text>
    <rect x="16" y="286" width="150" height="4" fill="#ffe66d"/>
    <rect x="170" y="286" width="78" height="4" fill="#ff3b1d"/>
  </g>

  <!-- PLATE 03: DEW -->
  <g transform="translate(1268, 86)">
    <rect x="0" y="0" width="264" height="304" rx="8" fill="#080b10" stroke="#00e5ff" stroke-opacity="0.45"/>
    <rect x="12" y="12" width="240" height="172" rx="5" fill="#04070a" stroke="#ffffff" stroke-opacity="0.1"/>
    <circle cx="132" cy="98" r="78" fill="url(#dew-glow)"/>
    <!-- Spatial collision grid + flow trails -->
    <g stroke="#ffffff" stroke-opacity="0.08" stroke-width="0.8">
      <line x1="60" y1="36" x2="60" y2="164"/><line x1="108" y1="36" x2="108" y2="164"/>
      <line x1="156" y1="36" x2="156" y2="164"/><line x1="204" y1="36" x2="204" y2="164"/>
      <line x1="36" y1="68" x2="228" y2="68"/><line x1="36" y1="100" x2="228" y2="100"/><line x1="36" y1="132" x2="228" y2="132"/>
    </g>
    <path d="M84 42 C88 85, 76 115, 86 154" fill="none" stroke="#00e5ff" stroke-opacity="0.7" stroke-width="1.4"/>
    <path d="M168 38 C162 78, 178 112, 166 156" fill="none" stroke="#34d399" stroke-opacity="0.7" stroke-width="1.4"/>
    <g transform="translate(-1268, -86)">{"".join(dew_dots)}</g>
    <text x="16" y="210" font-family="ui-monospace, monospace" font-size="10" fill="#00e5ff" letter-spacing="1.4">PLATE 03 // IN STUDIO</text>
    <text x="16" y="234" font-family="system-ui, sans-serif" font-size="20" font-weight="700" fill="#f2efea">DEW — Droplet Gen</text>
    <text x="16" y="256" font-family="ui-monospace, monospace" font-size="10.5" fill="#9aa3b2">v1.4.8 · BPY Add-on</text>
    <text x="16" y="274" font-family="ui-monospace, monospace" font-size="10.5" fill="#7f8794">BVHTree · 123 Unit Tests</text>
    <rect x="16" y="286" width="140" height="4" fill="#00e5ff"/>
    <rect x="160" y="286" width="88" height="4" fill="#34d399"/>
  </g>

  <!-- Right Bottom Swiss Brutalist Summary Strip -->
  <g transform="translate(700, 408)">
    <rect x="0" y="0" width="832" height="62" rx="6" fill="#0a0d12" stroke="#ffffff" stroke-opacity="0.16"/>
    <text x="22" y="26" font-family="ui-monospace, monospace" font-size="10" fill="#7f8794" letter-spacing="1.5">ARCHIVE TELEMETRY</text>
    <text x="22" y="46" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#f2efea">02 EXHIBITED</text>
    <text x="170" y="46" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#00e5ff">01 IN STUDIO</text>
    <line x1="318" y1="14" x2="318" y2="48" stroke="#ffffff" stroke-opacity="0.12"/>
    <text x="342" y="26" font-family="ui-monospace, monospace" font-size="10" fill="#7f8794" letter-spacing="1.5">RENDER TARGET</text>
    <text x="342" y="46" font-family="ui-monospace, monospace" font-size="13" fill="#f2efea">CYCLES OPTIX · RTX 4050 · AGX</text>
    <rect x="676" y="15" width="136" height="32" rx="4" fill="#ff3b1d"/>
    <text x="744" y="35" text-anchor="middle" font-family="ui-monospace, monospace" font-size="11.5" font-weight="700" fill="#040507">INDEX 01–03</text>
  </g>

  <!-- Footer -->
  <g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" letter-spacing="2" fill="#737985">
    <text x="68" y="526">YASH VARDHAN SINGH (AVU)</text>
    <text x="1532" y="526" text-anchor="end">PROJECTS // EXHIBITION INDEX</text>
  </g>
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg):,} bytes)")


if __name__ == "__main__":
    target = Path(
        r"C:\Users\yashv\.gemini\antigravity\brain\ecb3d642-c785-4202-9561-bad00e6166f7\scratch\3D-PORTFOLIO\3D-PORTFOLIO-main\docs\images\plates-header.svg"
    )
    generate_plates_header(target)
