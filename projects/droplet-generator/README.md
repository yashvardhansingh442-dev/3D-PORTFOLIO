[← Portfolio](../../README.md) &nbsp;/&nbsp; [Projects](../README.md) &nbsp;/&nbsp; **03 — Droplet Generator**

# 03 / Droplet Generator

![ASCII study of water droplets on glass](../../assets/ascii.svg)

A Blender add-on that scatters water droplets over any mesh: condensation on a cold can, rain on glass, sweat on a bottle. Your original object is left unchanged.

## Goal
Replace hand-placed droplets with a repeatable generator. [RED](../redbull-drink/) used Geometry Nodes for its condensation; this tool works on any object and gives control over size, spacing and density.

## Tools
- Python (`bpy`, `bmesh`, `mathutils`)
- Blender and Cycles (add-on 1.4.1, tested on 5.2)
- Source: [`droplet_generator.py`](../../addon/blender/droplet-gen/main%20file/droplet_generator.py)

## Main settings
| Setting | What it does |
|---|---|
| Droplet Density | How many droplets cover the surface |
| Min Radius / Max Radius | Size range, in scene units |
| Seed | Changes the arrangement |

## How to use
1. In Blender, open **Edit → Preferences → Add-ons → Install…**, choose `droplet_generator.py` and enable it.
2. Select the object you want to cover.
3. Press **N** in the 3D Viewport and open the **Droplets** tab.
4. Set the size range and click **Generate Droplets**.
5. Render with **Cycles**.

See the [full add-on guide](../../addon/blender/droplet-gen/README.md).
