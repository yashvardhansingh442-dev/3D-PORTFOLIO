<div align="center">

![Yash Vardhan Singh — 3D Portfolio](docs/images/banner.svg)

<br>

[01 · Selected Work](#selected-work) &nbsp;&nbsp;·&nbsp;&nbsp; [02 · Procedural Lab](#procedural-lab) &nbsp;&nbsp;·&nbsp;&nbsp; [03 · Process](#process) &nbsp;&nbsp;·&nbsp;&nbsp; [04 · Notes](#notes) &nbsp;&nbsp;·&nbsp;&nbsp; [05 · Contact](#contact)

</div>

---

> **Yash Vardhan Singh** — Mechanical engineering student &amp; 3D technical artist.  
> Cycles product visualization, procedural planetary shaders, and Python (`bpy`) tooling for Blender.  
> Open to freelance 3D visualization and remote internships.

---

## Selected Work

<table>
<tr>
<td width="50%" valign="top">
<a href="projects/redbull-drink/"><img src="projects/redbull-drink/renders/thumbnail.jpg" alt="RED: energy drink on ice"></a>
<br><br>
<b>01 / RED — Energy Drink on Ice</b><br>
<sub>Product visualization · Cycles 4K · Geometry Nodes condensation.</sub><br>
<a href="projects/redbull-drink/">Open case file →</a>
</td>
<td width="50%" valign="top">
<a href="projects/exo-planet/render/"><img src="docs/images/exo-card.jpg" alt="EXO: procedural exoplanet"></a>
<br><br>
<b>02 / EXO — Procedural Exoplanet</b><br>
<sub>Procedural shading · Cycles 9:16 · Layered Noise &amp; Voronoi.</sub><br>
<a href="projects/exo-planet/render/">Open case file →</a>
</td>
</tr>
</table>

**03 / In Progress:** [**Droplet Generator**](projects/droplet-generator/) — collision-aware procedural condensation &amp; rain-trail tool.

---

## Procedural Lab

| Tool | Scope | Status |
|---|---|---|
| [**Droplet Generator**](addon/blender/) (`v1.4.1`) | Collision-aware Blender add-on for stagnant beads, micro-condensation, flowing trails, and cold haze. [`droplet_generator.py`](addon/blender/droplet-gen/main%20file/droplet_generator.py) | In progress |
| [`new_project.py`](scripts/utils/new_project.py) | Scaffolds a new project folder with standard subfolders and case-file template | Stable |
| [`check_links.py`](scripts/utils/check_links.py) | Audits all relative Markdown and HTML links across the repository | Stable |

Pure-Python Blender stubs and unit tests live under [`addon/blender/droplet-gen/`](addon/blender/droplet-gen/). Standalone pipeline utilities live in [`scripts/`](scripts/).

---

## Process

Every piece moves from **Reference → Blockout → Shading → Lighting → Compositing**, documented in [`docs/workflow.md`](docs/workflow.md).

| Stage | Tooling |
|---|---|
| 3D Creation | Blender 5.x |
| Rendering | Cycles (OptiX / CUDA · RTX 4050) |
| Color Grading | DaVinci Resolve |
| Automation | Python (`bpy`, `bmesh`, `mathutils`) |

---

## Notes

- **Blender Guides** in [`docs/MODULE/`](docs/MODULE/): [3D Modelling](docs/MODULE/blender-3d-modelling-guide.md) · [UV &amp; Texturing](docs/MODULE/blender-uv-mapping-and-texturing.md) · [Animation &amp; Motion](docs/MODULE/blender-animation-motion-design-guide.md) · [Compositing &amp; Post](docs/MODULE/blender-compositing-post-production-guide.md)
- **Shader References** in [`materials/`](materials/): [Principled BSDF](materials/Principled_BSDF.md) · [Metallic BSDF](materials/Metallic_BSDF.md) · [Principled Volume](materials/Principled-volume.md)

<details>
<summary>Repository structure &amp; quickstart</summary>

```text
3D-PORTFOLIO/
├── README.md
├── LICENSE                 # MIT (code & scripts)
├── LICENSE-ARTWORK.md      # All rights reserved (renders & scenes)
├── .gitattributes          # Git LFS rules
├── projects/               # Finished renders & case files
├── addon/blender/          # Droplet Generator add-on & test suite
├── scripts/                # Pipeline & verification utilities
├── docs/                   # Exhibition site (index.html), workflow, guides
├── materials/              # Shader reference notes
├── assets/                 # SVG plates & card artwork
└── presets/                # Render & color presets
```

```bash
git lfs install
git clone https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO.git
cd 3D-PORTFOLIO
```

</details>

---

## Contact

- **Email:** yashvardhansingh442@gmail.com
- **Behance:** https://www.behance.net/avusingh
- **GitHub:** [@yashvardhansingh442-dev](https://github.com/yashvardhansingh442-dev)

<sub>Code &amp; scripts: [MIT](LICENSE) · Renders &amp; scenes: [All Rights Reserved](LICENSE-ARTWORK.md)</sub>
