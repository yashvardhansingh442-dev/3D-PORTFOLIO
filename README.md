<div align="center">

# 🎬 3D Portfolio

**Blender projects, reusable tools, and the process behind them.**

![Primary Tool](https://img.shields.io/badge/Primary-Blender-orange?logo=blender&logoColor=white)
![Renderer](https://img.shields.io/badge/Render-Cycles-lightgrey)
![Python](https://img.shields.io/badge/Automation-Python-3776AB?logo=python&logoColor=white)
![Git LFS](https://img.shields.io/badge/Git%20LFS-enabled-success)
![License](https://img.shields.io/badge/Code-MIT-green)

![RED: energy drink on ice, 4K Cycles render](docs/images/hero.jpg)

</div>

---

## About

A mechanical engineering student's 3D lab: finished projects with process breakdowns, plus the Python tools I write to speed up Blender work. Every project folder has its own README covering goal, tools, settings, and lessons learned.

I'm open to freelance 3D visualization work and remote internships. See [Contact](#contact).

## Projects

| Project | Category | Tools | Status | Preview |
|---|---|---|---|---|
| [**RED**: energy drink on ice](projects/redbull-drink/) | Product visualization | Blender 5.2, Cycles, Geometry Nodes | ✅ Complete | [![RED](projects/redbull-drink/renders/thumbnail.jpg)](projects/redbull-drink/) |
| [**EXO**: procedural exoplanet](projects/exo-planet/render/) | Space / procedural shading | Blender 5.2, Cycles, shader nodes | ✅ Complete | https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/blob/101f6a21488cc1b3094b448ede013b64f2dbeba1/projects/exo-planet/render/exoplanet.png |
| [**Droplet Generator**](projects/droplet-generator/) | Procedural tool | Python (`bpy`), Cycles | 🚧 In progress | _render coming_ |

New projects are scaffolded with [`scripts/utils/new_project.py`](scripts/utils/new_project.py).

## Tools

| Tool | What it does | Status |
|---|---|---|
| [**Droplet Generator**](addon/blender/) (v1.2.1) | Blender add-on that scatters collision-aware water droplets over any mesh: stagnant, flowing, and micro-condensation layers, with a procedural water material. Source: [`droplet_generator.py`](addon/blender/droplet-gen/main%20file/droplet_generator.py) | 🚧 In progress |
| [`new_project.py`](scripts/utils/new_project.py) | Creates a project folder with the standard subfolders and README template | ✅ Stable |

The add-on has its own pure-Python test suite and Blender stubs under [`addon/blender/droplet-gen/`](addon/blender/droplet-gen/) so it can be tested without opening Blender. Script index and usage: [`scripts/`](scripts/).

## Learning notes

Long-form Blender guides I wrote while learning, in [`docs/MODULE/`](docs/MODULE/):

- [3D modelling](docs/MODULE/blender-3d-modelling-guide.md)
- [UV mapping and texturing](docs/MODULE/blender-uv-mapping-and-texturing.md)
- [Animation and motion design](docs/MODULE/blender-animation-motion-design-guide.md)
- [Compositing and post-production](docs/MODULE/blender-compositing-post-production-guide.md)

Shader reference notes are in [`materials/`](materials/) (Principled BSDF, Metallic BSDF, Principled Volume).

## Stack

| Stage | Tool |
|---|---|
| 3D creation | Blender 5.x |
| Rendering | Cycles (GPU, OptiX/CUDA) |
| Color grading | DaVinci Resolve |
| Automation | Python (`bpy`) |

**Hardware:** NVIDIA RTX 4050

## Repository structure

```
3D-PORTFOLIO/
├── README.md
├── LICENSE                 # MIT, applies to code and scripts
├── LICENSE-ARTWORK.md      # All rights reserved, applies to renders and scenes
├── .gitattributes          # Git LFS rules
│
├── projects/               # One folder per project (kebab-case)
│   ├── _template/          # README template used by new_project.py
│   ├── redbull-drink/      # README.md, renders/
│   ├── exo-planet/         # render/ (README.md + final render)
│   └── droplet-generator/  # README.md, source/, renders/
│
├── addon/blender/          # Blender add-ons
│   └── droplet-gen/        # main file/, flow/, stubs/, test/, validation/, patches/, archive/
│
├── scripts/                # Standalone automation
│   ├── resolve/
│   └── utils/
│
├── docs/                   # Workflow notes, learning guides, README images
│   ├── workflow.md
│   ├── MODULE/             # Blender guides
│   └── images/hero.jpg
│
├── materials/              # Shader reference notes
├── assets/                 # Reusable models and props (empty for now)
└── presets/                # Render, export, and color presets (empty for now)
```

Each project follows the same layout: `README.md`, `source/`, `renders/`, and, where needed, `exports/`, `references/`, `textures/`, `post/`. Large `.blend` scenes are kept out of the repo or stored with Git LFS; each project README says where to find them.

## Getting started

```bash
git lfs install
git clone https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO.git
cd 3D-PORTFOLIO
```

1. Open a project's README under [`projects/`](projects/).
2. Open the `.blend` with Blender 5.x if the project includes one.
3. If textures look missing: **File → External Data → Find Missing Files**.

> Large binaries are stored with Git LFS. If a `.blend` is a tiny text file, run `git lfs pull`.

**Running the Droplet Generator tests** (no Blender needed):

```bash
cd addon/blender/droplet-gen
pip install pytest numpy
python -m pytest test
```

## Conventions

- **Folders:** `kebab-case` (`redbull-drink`). **Scripts:** `snake_case.py`.
- **Blender objects:** `Category_Name_Variant`. **Materials:** `MAT_Name`. **Node groups:** `NG_Name`.
- **Thumbnails:** `renders/thumbnail.jpg`, 800 px wide. **README hero images:** compressed JPG, 1600 px wide.
- **Heavy binaries** (`.blend`, EXR/HDR, 4K PNG, video) go through Git LFS; see [`.gitattributes`](.gitattributes).
- **Commits:** short, present tense (`Add lighting setup for hero shot`).

Process notes: [`docs/workflow.md`](docs/workflow.md).

## Roadmap

- [ ] Fix the Droplet Generator test stubs so the full suite runs
- [ ] Render and commit the Droplet Generator demo scene and thumbnail
- [ ] Add render settings (samples, denoiser, render time) to the RED and EXO READMEs
- [ ] Add a thumbnail for EXO
- [ ] Add `batch_render.py` to `scripts/`
- [ ] Add 3–5 reusable materials to `materials/`
- [ ] Record a turntable for each project
- [ ] Add an animation or product-ad project

## License

- **Code and scripts:** [MIT](LICENSE).
- **Renders, models, and scene files:** all rights reserved, see [LICENSE-ARTWORK.md](LICENSE-ARTWORK.md). You're welcome to learn from the process; please ask before reusing the artwork.

## Contact

- **Behance:** https://www.behance.net/avusingh
- **GitHub:** [@yashvardhansingh442-dev](https://github.com/yashvardhansingh442-dev)
- **Email:** yashvardhansingh442@gmail.com
