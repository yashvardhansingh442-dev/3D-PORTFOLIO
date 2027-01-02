<div align="center">

![Yash Vardhan Singh — 3D Portfolio](docs/images/banner.svg)

<br>

`00 ENTRANCE` &nbsp;·&nbsp; [01 · Portfolio](#01--portfolio-dossier) &nbsp;·&nbsp; [02 · Selected Work](#02--selected-work) &nbsp;·&nbsp; [03 · Add-ons &amp; Lab](#03--blender-add-ons--node-lab) &nbsp;·&nbsp; [04 · Pipeline](#04--pipeline--stack) &nbsp;·&nbsp; [05 · Archive](#05--shader-library--notes) &nbsp;·&nbsp; [06 · Architecture](#06--repository-architecture--quickstart) &nbsp;·&nbsp; [07 · Contact](#07--contact--licensing)

</div>

---

## 01 · Portfolio Dossier

```text
CASE FILE // 2026                                          INDEX 01–05
──────────────────────────────────────────────────────────────────────
ARTIST      Yash Vardhan Singh (AVU)
DISCIPLINE  3D Visualization · Procedural Shading · Python (bpy) Lab
ENGINE      Blender 5.2 · Cycles (OptiX / CUDA) · DaVinci Resolve
HARDWARE    NVIDIA RTX 4050
STATUS      Open to freelance 3D visualization & remote internships
```

A mechanical engineering student's 3D lab: finished product renders and planetary studies built with Cycles, paired with the Python automation tools I write to make surface storytelling repeatable. Every project folder carries its own case file covering intent, lighting architecture, node setups, and lessons learned.

> **Live Exhibition:** [`docs/index.html`](docs/index.html) — interactive dark-grid gallery, 3D wireframe strata projection, and live droplet simulation.

---

## 02 · Selected Work

<table>
<tr>
<td width="50%" valign="top">
<a href="projects/redbull-drink/"><img src="projects/redbull-drink/renders/thumbnail.jpg" alt="RED: energy drink on ice"></a>
<br><br>
<b>01 / RED — Energy Drink on Ice</b><br>
<sub>Product visualization · 3840 × 2160 (4K) · Cycles GPU</sub>
<br><br>
<sub>Split-lit with a hot red key and cold cyan fill over refractive ice cubes and Geometry Nodes condensation.</sub>
<br><br>
<a href="projects/redbull-drink/"><code>Open case file →</code></a>
</td>
<td width="50%" valign="top">
<a href="projects/exo-planet/"><img src="docs/images/exo-card.jpg" alt="EXO: procedural exoplanet"></a>
<br><br>
<b>02 / EXO — Procedural Exoplanet</b><br>
<sub>Procedural shading · 2160 × 3840 (9:16) · Cycles GPU</sub>
<br><br>
<sub>Rust-and-salt strata, cloud shell, and Voronoi star field built from shader nodes with zero image textures.</sub>
<br><br>
<a href="projects/exo-planet/"><code>Open case file →</code></a>
</td>
</tr>
</table>

| # | Case File | Focus | Resolution / Target | Status |
|---|---|---|---|---|
| `01` | [**redbull-drink**](projects/redbull-drink/) | Refractive ice, anisotropic metal, condensation | `3840 × 2160` · Cycles | Complete |
| `02` | [**exo-planet**](projects/exo-planet/) | Procedural world · Layered Noise, Layer Weight rim, 250 mm framing | `2160 × 3840` · Cycles | Complete |
| `03` | [**droplet-generator**](projects/droplet-generator/) | Collision-aware procedural water &amp; rain trails | Blender `5.2` Add-on | In progress |
| `04` | [**smart-studio-lighting**](addon/blender/studio_lighting/) | One-click scene-aware studio lighting rig &amp; HDRI | Blender `3.6+` Add-on / `4.2+` Ext. | Complete |
| `05` | [**snap-motion**](addon/blender/snap-motion/) | 52 procedural motion &amp; real-physics presets | Blender `4.2+` Add-on | Complete |

---

## 03 · Blender Add-ons &amp; Node Lab

<div align="center">

![Droplet Generator Volumetric Strata and BPY Node Topology](assets/filtration-hud.svg)

</div>

### 03.1 · Droplet Generator (`v1.4.8`)

[**Droplet Generator**](addon/blender/droplet-gen/) is a procedural Blender add-on that scatters collision-aware water layers over any mesh without altering the base object.

#### Layer Architecture

| Node | Layer | Behaviour | Reference |
|---|---|---|---|
| `01` | **Surface Droplets** | Area-weighted triangle sampling with spatial collision grid &amp; clustering | [`droplet_generator.py`](addon/blender/droplet-gen/main-file/droplet_generator.py) |
| `02` | **Microdroplets** | High-density fine mist filling gaps between primary beads | [`PARAMETERS.md`](addon/blender/droplet-gen/PARAMETERS.md) |
| `03` | **Flowing Trails** | Gravity-driven paths with trail beads, wet maps, and bead merging | [`DEVELOPER.md`](addon/blender/droplet-gen/DEVELOPER.md) |
| `04` | **Cold Haze** | Frosted condensation layer wiped clean along flowing droplet paths | [`addon/blender/droplet-gen/`](addon/blender/droplet-gen/README.md) |

#### Material Presets &amp; One-Click Looks

| Look / Preset | Surface Behaviour | Liquid Preset |
|---|---|---|
| **Cold Glass** | Fogged glass, banded condensation &amp; wiped trails | `Water (IOR 1.333)` |
| **Rain Glass** | Sparse rain drops with long gravity-driven runs | `Water (IOR 1.333)` |
| **Organic / Viscous** | Custom thickness, amber tint, and high refraction | `Morning Dew` · `Amber Oil` · `Thick Syrup` |

---

### 03.2 · Smart Studio Lighting (`v1.0.1`)

[**Smart Studio Lighting**](addon/blender/studio_lighting/) is a one-click Blender add-on/extension (`3.6+` legacy add-on / `4.2+` extension, GPL-3.0-or-later) that reads your scene's scale, proportions, camera angle, and materials, then builds a calibrated studio light rig, world environment, and color management setup automatically.

#### Core Capabilities

| Capability | Description | Reference |
|---|---|---|
| **Scene Sensing** | Analyzes world bounding box, proportions, camera angle, and area-weighted materials (metallic, roughness, transmission, color) | [`analysis.py`](addon/blender/studio_lighting/studio_lighting/analysis.py) |
| **7 Lighting Presets + Auto** | Picks a look automatically or lets you switch between commercial studio rigs with live intensity, warmth, contrast, and per-light solo controls | [`presets.py`](addon/blender/studio_lighting/studio_lighting/presets.py) |
| **HDRI &amp; Cyclorama** | Auto/chosen built-in HDRIs, procedural studio dome, custom `.hdr`/`.exr`, clean camera background, and optional seamless cyclorama | [`world.py`](addon/blender/studio_lighting/studio_lighting/world.py) |
| **Auto Camera &amp; Exposure** | Frames subjects from three angles (`Three-Quarter`, `Front`, `Top-Down`), meters test renders for exposure, and generates look-comparison contact sheets | [`rig.py`](addon/blender/studio_lighting/studio_lighting/rig.py) |
| **Custom Presets &amp; Cleanup** | Save/load/delete custom JSON rigs and cleanly restore original world, camera, lights, and color management | [`README.md`](addon/blender/studio_lighting/README.md) |

#### Lighting Presets

| Preset | Best For | Character |
|---|---|---|
| **Showreel Master** | Turntables and product animation | Six-light commercial rig |
| **Soft Product** | General products and props | Balanced, soft three-point light |
| **Dramatic Hero** | Metals, tech and hero assets | Focused side key with cool rim |
| **Glass &amp; Liquid** | Bottles and glassware | Backlight and tall side strips |
| **High-Key Clean** | Bright objects and e-commerce | Airy, even and bright |
| **Dark Luxe** | Black or dark matte finishes | Warm low key with crisp rims |
| **Split Cinema** | Stylized shots | Opposing warm and cool keys |

- **Packaging &amp; Manifest:** [`blender_manifest.toml`](addon/blender/studio_lighting/blender_manifest.toml) · [`scripts/package_addon.py`](addon/blender/studio_lighting/scripts/package_addon.py)

---

### 03.3 · Snap Motion (`v2.0.1`)

[**SnapMotion**](addon/blender/snap-motion/) is a Blender sidebar toolkit (`4.2+` through `5.2 LTS`, GPL-3.0-or-later) with 52 live procedural motion and real-physics presets for product visuals, motion graphics, and camera work without manual keyframing.

| Tab | Presets | Examples |
|---|---|---|
| **Effects** | 17 | Tornado, Ice Shatter, Product Slideshow |
| **In / Out** | 10 | Pop In, Drop & Bounce, Tumble Out |
| **Loops** | 11 | Float, Turntable, Heartbeat |
| **Paths** | 8 | Roll In, Follow Curve, Spiral In |
| **Camera** | 6 | Orbit 360, Dolly Zoom, Handheld Shake |

Sidebar controls cover timing, spring and bounce, stagger between objects, saved settings, and keyframe baking. Details in the [add-on README](addon/blender/snap-motion/README.md).

---

### Pipeline Utilities &amp; Testing

- **Pipeline Utilities** ([`scripts/`](scripts/)):
  - [`new_project.py`](scripts/utils/new_project.py) — scaffolds a new project folder from [`projects/_template/`](projects/_template/)
  - [`check_links.py`](scripts/utils/check_links.py) — verifies all relative Markdown and HTML links across the repository

```bash
# Run pure-Python unit tests (no Blender required)
pip install pytest numpy
python -m pytest addon/blender/droplet-gen/test -q
python -m pytest addon/blender/studio_lighting/test -q

# Package Smart Studio Lighting release & Blender extension zips
python addon/blender/studio_lighting/scripts/package_addon.py
```

---

## 04 · Pipeline &amp; Stack

Every piece follows a five-pass discipline documented in [`docs/workflow.md`](docs/workflow.md):

| Pass | Stage | Focus |
|---|---|---|
| `01` | **Reference** | Physical condensation, refractive behavior, and lighting boards |
| `02` | **Blockout** | True-to-scale geometry and locked camera focal length |
| `03` | **Shading** | Procedural Noise, Voronoi, Principled / Metallic BSDF networks |
| `04` | **Lighting** | High-contrast warm/cool keying and hard-sun rim separation |
| `05` | **Post** | Cycles OptiX denoising, compositor glare, and DaVinci Resolve grade |

| Layer | Tooling |
|---|---|
| **3D Creation** | Blender 5.x |
| **Rendering** | Cycles (GPU · OptiX / CUDA · NVIDIA RTX 4050) |
| **Color Grading** | DaVinci Resolve |
| **Automation** | Python (`bpy`, `bmesh`, `mathutils`) |

---

## 05 · Shader Library &amp; Notes

### Shader Reference Notes ([`materials/`](materials/))

- [**Principled BSDF**](materials/Principled_BSDF.md) — dielectrics, roughness response, coat, subsurface, and transmission
- [**Metallic BSDF**](materials/Metallic_BSDF.md) — physical conductor shading, F0/edge tint, and anisotropic highlights
- [**Principled Volume**](materials/Principled-volume.md) — fog, atmospheric haze, clouds, and scattering

### Long-Form Blender Guides ([`docs/MODULE/`](docs/MODULE/))

- [`01` · **3D Modelling**](docs/MODULE/blender-3d-modelling-guide.md) — topology, bevels, booleans, and hard-surface cleanup
- [`02` · **UV Mapping &amp; Texturing**](docs/MODULE/blender-uv-mapping-and-texturing.md) — seams, texel density, PBR baking
- [`03` · **Animation &amp; Motion Design**](docs/MODULE/blender-animation-motion-design-guide.md) — keyframing, graph editor curves, camera rigs
- [`04` · **Compositing &amp; Post-Production**](docs/MODULE/blender-compositing-post-production-guide.md) — render passes, glare, AgX color, Resolve grading

---

## 06 · Repository Architecture &amp; Quickstart

<details>
<summary>Directory map &amp; conventions</summary>

```text
3D-PORTFOLIO/
├── README.md
├── LICENSE                 # MIT (code & scripts)
├── LICENSE-ARTWORK.md      # All rights reserved (renders & scenes)
├── .gitattributes          # Git LFS rules (.blend, EXR/HDR, 4K PNG, video)
├── .github/workflows/      # Automated link checker & test CI
│
├── projects/               # Case files (kebab-case)
│   ├── _template/          # Template used by new_project.py
│   ├── redbull-drink/      # 01 / Product visualization
│   ├── exo-planet/         # 02 / Procedural exoplanet
│   └── droplet-generator/  # 03 / Procedural tool case file
│
├── addon/blender/          # Blender add-ons
│   ├── droplet-gen/        # Source, flow modules, Blender stubs, pytest suite
│   ├── snap-motion/        # SnapMotion motion-preset toolkit
│   └── studio_lighting/    # Smart Studio Lighting extension, packaging & tests
│
├── scripts/                # Standalone Python & Resolve automation
├── docs/                   # Exhibition site (index.html), workflow, guides
├── materials/              # Shader reference notes
├── assets/                 # Dark-mode HUD diagrams & artwork
└── presets/                # Render, export, and color presets
```

- **Folders:** `kebab-case` (`redbull-drink`) · **Scripts:** `snake_case.py`
- **Blender Naming:** Objects `Category_Name_Variant` · Materials `MAT_Name` · Node Groups `NG_Name`
- **Thumbnails:** `renders/thumbnail.jpg` (`800 px` wide) · **Hero Frames:** compressed JPG (`1600 px` wide)

</details>

```bash
git lfs install
git clone https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO.git
cd 3D-PORTFOLIO
python scripts/utils/check_links.py
```

### Roadmap

- [x] Fix Droplet Generator test stubs and relative repository links
- [ ] Render and commit the Droplet Generator demo scene and thumbnail
- [ ] Record render timings for the RED and EXO case files
- [ ] Add `batch_render.py` to [`scripts/`](scripts/) and turntable renders per project

---

## 07 · Contact &amp; Licensing

- **Email:** yashvardhansingh442@gmail.com
- **Behance:** https://www.behance.net/avusingh
- **GitHub:** [@yashvardhansingh442-dev](https://github.com/yashvardhansingh442-dev)

> **License:** Code and scripts are [MIT](LICENSE). Renders, models, and `.blend` scenes are all rights reserved ([LICENSE-ARTWORK.md](LICENSE-ARTWORK.md)).
