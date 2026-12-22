<div align="center">

![Yash Vardhan Singh — Portfolio](assets/cover.svg)

<br>

[![Projects](https://img.shields.io/badge/01-PROJECTS-060709?style=for-the-badge)](#projects)
[![Tools](https://img.shields.io/badge/02-TOOLS-060709?style=for-the-badge)](#tools)
[![Process](https://img.shields.io/badge/03-PROCESS-ff3b1d?style=for-the-badge)](#process)
[![Materials](https://img.shields.io/badge/04-MATERIALS-060709?style=for-the-badge)](#learning-notes)
[![Contact](https://img.shields.io/badge/05-CONTACT-060709?style=for-the-badge)](#contact)

</div>

---

![About](assets/bio.svg)

> A mechanical engineering student's 3D lab — finished Cycles product renders, procedural planetary worlds, and the Python (`bpy`) tools I build to make Blender work faster and more expressive.

Open to **freelance 3D visualization** and **remote technical-art internships**. Reach out via [Contact](#contact).

---

![Projects](assets/projects.svg)

<table>
<tr>
<td width="50%" valign="top">
<a href="projects/redbull-drink/">
<img src="projects/redbull-drink/renders/thumbnail.jpg" alt="RED: energy drink on ice">
</a>
<br><br>
<b>01 / RED — Energy Drink on Ice</b><br>
<sub>4K product visualization split between a hot red key and a cold cyan key. Cycles GPU, refractive ice, and Geometry Nodes condensation.</sub>
<br><br>
<a href="projects/redbull-drink/"><code>Read breakdown →</code></a>
</td>
<td width="50%" valign="top">
<a href="projects/exo-planet/render/">
<img src="docs/images/exo-card.jpg" alt="EXO: procedural exoplanet">
</a>
<br><br>
<b>02 / EXO — Procedural Exoplanet</b><br>
<sub>9:16 orbital study built with layered Noise, Voronoi, and Layer Weight shader nodes. Zero image textures on the planet surface.</sub>
<br><br>
<a href="projects/exo-planet/render/"><code>Read breakdown →</code></a>
</td>
</tr>
</table>

**03 / In Progress:** [**Droplet Generator**](projects/droplet-generator/) — a collision-aware procedural condensation &amp; rain-trail add-on for Blender.

---

![Process](assets/process.svg)

> *Order first, expression second.* Every piece moves from **Reference → Block out → Shade → Light → Render**, documented in [`docs/workflow.md`](docs/workflow.md).

---

![Tools](assets/tools.svg)

| Tool | What it does | Status |
|---|---|---|
<<<<<<< HEAD
| [**Droplet Generator**](addon/blender/) (`v1.4.1`) | Collision-aware Blender add-on for stagnant beads, micro-condensation, flowing trails, and cold haze. Source: [`droplet_generator.py`](addon/blender/droplet-gen/main%20file/droplet_generator.py) | 🚧 In progress |
| [`new_project.py`](scripts/utils/new_project.py) | Scaffolds a new project folder with standard subfolders and README template | ✅ Stable |
| [`check_links.py`](scripts/utils/check_links.py) | Verifies all relative Markdown &amp; HTML links across the repo | ✅ Stable |
=======
| [**Droplet Generator**](addon/blender/) (v1.4.1) | Blender add-on that scatters collision-aware water droplets over any mesh: stagnant, flowing, and micro-condensation layers, with a procedural water material. Source: [`droplet_generator.py`](addon/blender/droplet-gen/main%20file/droplet_generator.py) | 🚧 In progress |
| [`new_project.py`](scripts/utils/new_project.py) | Creates a project folder with the standard subfolders and README template | ✅ Stable |
>>>>>>> d513487eb94f85216629b8270c2aafacd7f33797

<div align="center">
<img src="assets/graph.svg" alt="Procedural node graph" width="48%">
<img src="assets/tree.svg" alt="Procedural branching telemetry" width="48%">
</div>

The add-on includes pure-Python Blender stubs and unit tests under [`addon/blender/droplet-gen/`](addon/blender/droplet-gen/). See [`scripts/`](scripts/) for standalone pipeline utilities.

---

![Materials](assets/materials.svg)

- **Shader Reference Notes** in [`materials/`](materials/): [Principled BSDF](materials/Principled_BSDF.md) · [Metallic BSDF](materials/Metallic_BSDF.md) · [Principled Volume](materials/Principled-volume.md)
- **Long-form Blender Guides** in [`docs/MODULE/`](docs/MODULE/):
  - [01 · 3D Modelling](docs/MODULE/blender-3d-modelling-guide.md)
  - [02 · UV Mapping &amp; Texturing](docs/MODULE/blender-uv-mapping-and-texturing.md)
  - [03 · Animation &amp; Motion Design](docs/MODULE/blender-animation-motion-design-guide.md)
  - [04 · Compositing &amp; Post-Production](docs/MODULE/blender-compositing-post-production-guide.md)

---

![Stack](assets/stack.svg)

| Stage | Tool | Hardware |
|---|---|---|
| 3D Creation | Blender 5.x | NVIDIA RTX 4050 |
| Rendering | Cycles (GPU, OptiX/CUDA) | |
| Color Grading | DaVinci Resolve | |
| Automation | Python (`bpy`, `bmesh`, `mathutils`) | |

<details>
<summary>Repository structure &amp; getting started</summary>

```text
3D-PORTFOLIO/
├── README.md
├── LICENSE                 # MIT, applies to code and scripts
├── LICENSE-ARTWORK.md      # All rights reserved, applies to renders and scenes
├── .gitattributes          # Git LFS rules
├── projects/               # One folder per project (kebab-case)
├── addon/blender/          # Blender add-ons (droplet-gen)
├── scripts/                # Standalone automation & link checker
├── docs/                   # GitHub Pages site (index.html), guides, images
├── materials/              # Shader reference notes
<<<<<<< HEAD
├── assets/                 # Bespoke SVG art headers & card artwork
└── presets/                # Render, export, and color presets
=======
├── assets/                 # Visual SVG badges, section headers, and card artwork
└── presets/                # Render, export, and color presets (empty for now)
>>>>>>> d513487eb94f85216629b8270c2aafacd7f33797
```

```bash
git lfs install
git clone https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO.git
cd 3D-PORTFOLIO
```

</details>

---

<div align="center">
<img src="assets/ascii.svg" alt="ASCII art motif" width="100%">
</div>

![Contact](assets/contact.svg)

- **Behance:** https://www.behance.net/avusingh
- **GitHub:** [@yashvardhansingh442-dev](https://github.com/yashvardhansingh442-dev)
- **Email:** yashvardhansingh442@gmail.com

---

<sub>**License:** Code and scripts are [MIT](LICENSE). Renders, models, and scene files are all rights reserved ([LICENSE-ARTWORK.md](LICENSE-ARTWORK.md)).</sub>
