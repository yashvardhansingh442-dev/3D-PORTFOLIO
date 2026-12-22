<div align="center">

![Tools](../../assets/tools.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../README.md)
[![Projects](https://img.shields.io/badge/ALL_PROJECTS-060709?style=for-the-badge)](../README.md)
![Category](https://img.shields.io/badge/03-PROCEDURAL_TOOLING-ff3b1d?style=for-the-badge)
[![Add-on](https://img.shields.io/badge/ADD--ON_SOURCE-060709?style=for-the-badge)](../../addon/blender/droplet-gen/)

</div>

# 03 // Droplet Generator (Blender / Cycles)

A procedural tool that scatters realistic water droplets over any mesh surface: condensation on a cold can, rain on glass, sweat on a bottle. Built as a Python script and full Blender add-on so it works on any object, with the same look every time.

<div align="center">
<img src="../../assets/graph.svg" alt="Procedural node graph" width="100%">
</div>

<!-- Add renders/thumbnail.jpg after the first demo render -->

## Goal
Replace hand-placed droplets with a repeatable generator. The condensation in [redbull-drink](../redbull-drink/) used Geometry Nodes; this project is a script version that works on any object and gives full control over size, spacing, and density.

## Tools
- Python (`bpy`, `bmesh`, `mathutils`)
- Blender 4.x / 5.x, Cycles
- Script: [`droplet_generator.py`](../../addon/blender/droplet-gen/main%20file/droplet_generator.py)

## How it works
1. Reads the evaluated target mesh and splits it into triangles in world space.
2. Picks random points on the surface, **weighted by triangle area**, so droplets are evenly spread.
3. Picks a radius with a bias toward small sizes (many small, few large).
4. Rejects any droplet that would overlap an existing one.
5. Builds every droplet as a flattened sphere, oriented along the surface normal and sunk slightly into the surface.
6. Merges all droplets into **one mesh** with a glass-like `Droplet` material (IOR 1.33, transmission 1, roughness 0).

## Settings
| Setting | What it does |
|---|---|
| `count` | Droplets to try to place |
| `min_radius` / `max_radius` | Size range |
| `size_bias` | Higher = more small droplets |
| `flatten` | Height vs width (1 = sphere, 0.5 = flat bead) |
| `sink` | How deep each droplet sits into the surface |
| `gap` | Minimum space between droplets |
| `seed` | Change for a different pattern |

## How to use
1. Open any scene (a demo `.blend` will live in `source/`) and select a mesh.
2. In the **Scripting** workspace open `addon/blender/droplet-gen/main file/droplet_generator.py`.
3. Adjust `SETTINGS`, then **Run Script**.
4. Render with **Cycles**.

## Render Settings
- Resolution:
- Samples / denoiser:
- Render time:

## Lessons Learned
- What worked:
- What I'd improve (ideas: drips and trails, drop-size variation by height, merging touching droplets):

## Files
```
droplet-generator/
├── README.md
├── source/          # demo .blend (to add)
└── renders/         # final renders, thumbnail.jpg (to add)
```

The tool itself lives in [`addon/blender/droplet-gen/main file/droplet_generator.py`](../../addon/blender/droplet-gen/main%20file/droplet_generator.py).
