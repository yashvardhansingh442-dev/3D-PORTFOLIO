<div align="center">

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../../README.md)
[![Add-on](https://img.shields.io/badge/DROPLET_GEN-README-ff3b1d?style=for-the-badge)](README.md)
[![Parameters](https://img.shields.io/badge/PARAMETERS-060709?style=for-the-badge)](PARAMETERS.md)

</div>

# Developer guide

For people who want to script Droplet Generator, understand how it works, or contribute. If you just want to use the add-on, see the [README](README.md) and the [settings reference](PARAMETERS.md).

## Contents

[Scripting](#scripting) · [What the add-on creates](#what-the-add-on-creates) · [How it works](#how-it-works) · [Animation internals](#animation-internals) · [Property reference](#property-reference) · [Repository layout](#repository-layout) · [Testing](#testing) · [Contributing](#contributing)

---

## Scripting

All settings live on `bpy.context.scene.droplet_props`. The operators can run synchronously from Python (interactively they run as a modal operator with a progress bar and Esc to cancel).

```python
import bpy

p = bpy.context.scene.droplet_props
p.min_radius, p.max_radius = 0.004, 0.02
p.density = 0.25
p.seed = 7

bpy.ops.droplets.apply_look(look="COLD_GLASS")   # or "RAIN_GLASS"
bpy.ops.droplets.generate()
bpy.ops.droplets.generate_haze()
```

Select the target mesh first. Set Min/Max Radius for your scene scale before applying a look, because looks never change them.

| Operator | Purpose |
|---|---|
| `droplets.generate` | Generate droplets, plus microdroplets, flow and moisture as enabled |
| `droplets.generate_animation` | Generate droplets that form over time |
| `droplets.generate_haze` | Create the Cold Haze shell |
| `droplets.remove_haze` | Remove Cold Haze |
| `droplets.remove_moisture` | Remove the Base Moisture shell |
| `droplets.apply_look` | Apply a look (`look="COLD_GLASS"` or `"RAIN_GLASS"`) |
| `droplets.apply_material` | Build the droplet material and assign it to selected meshes |

## What the add-on creates

| Item | Name / marker |
|---|---|
| Droplets object | custom property `is_droplets_object` |
| Base Moisture shell | custom property `is_droplets_moisture`; material `Droplet_Moisture` |
| Cold Haze shell | custom property `is_droplets_coldhaze` |
| Droplet materials | `Droplet_Water`, `Droplet_Water_Micro` |
| Node groups | `DropletMat` (shader); `Droplet_Formation` and `Droplet_Flow` (Geometry Nodes) |
| Modifiers | `Droplet Formation`, `Droplet Flow` |

Generated objects are never accepted as a target, so droplets cannot be scattered on droplets. Microdroplets use material slot 1 of the droplets mesh. A flowing-droplets mesh uses slot 0 for droplet heads, slot 1 for trails and slot 2 for the trail film.

## How it works

1. **Resolve the target.** The active mesh, or a fallback plane.
2. **Sample the surface.** Points are drawn over the evaluated surface, weighted by clustering noise. With *Conform to Curvature*, each point is snapped to the nearest surface point using a BVH tree.
3. **Place droplets.** A collision grid enforces spacing. Placement runs in batches against an attempt budget; if the surface cannot fit the target, the shortfall is reported.
4. **Build geometry.** Each droplet is a deformed unit sphere (radius, height, streak) written into one shared mesh buffer, with per-face material slots for each layer.
5. **Plan flow** (Flowing mode). Movers are chosen and spaced apart, paths are traced and smoothed along the surface, merges are found and timing is assigned.
6. **Add layers.** Microdroplets pack into the space the main droplets leave free. Moisture, haze and trail-film shells are built as separate objects and materials.
7. **Animate** (optional). Attributes are baked into the mesh and a Geometry Nodes modifier plays them back from Scene Time.

Generation is time-sliced (about 35 ms per slice) so the Blender UI stays responsive.

**Merging.** A mover absorbs up to 6 stagnant droplets on its path. In the node group, an absorbed droplet slides toward the mover and shrinks while the mover's size grows. It is an animation of geometry, not a simulation.

**Trail Map.** The film is shaded with a Bump node driven by a mask. It is shader relief, not displaced geometry.

## Animation internals

- **One static mesh.** Droplets are generated once. Per-vertex attributes (start frame, duration, and for flowing droplets the path and merge timing) are written into the mesh.
- **Time-based playback.** A Geometry Nodes modifier reads Scene Time and uses those attributes to scale droplets in, or to move and merge them.
- **No handlers, no rebuilds.** There are no frame-change handlers and no per-frame mesh regeneration.
- **Baked timing.** Timing is fixed at generate time. The flow node group is keyed by the settings it was built from, so an older object keeps working with its original maths after an update.
- **EEVEE.** The code sets refraction options on both the older (screen-space) and newer (ray-traced) EEVEE properties, and warns if a Blender version exposes neither.

## Property reference

Label in the UI → Python property. Defaults and ranges are in the [settings reference](PARAMETERS.md). Some labels repeat in different sections (for example *Coverage* or *Start Frame*); the property prefix (`moisture_`, `haze_`, `micro_`, `flow_`, `film_`, `anim_`) tells you which one is meant.

| Label in the UI | `scene.droplet_props.` |
|---|---|
| Droplet Density | `density` |
| Clustering | `clustering` |
| Band Streak | `cluster_streak` |
| Band Contrast | `cluster_contrast` |
| Cluster Scale | `cluster_scale` |
| Max Droplet Cap | `max_droplet_count` |
| Conform to Curvature | `conform_surface` |
| Calculated Count | `count` |
| Seed | `seed` |
| Main Droplets | `main_enable` |
| Base Moisture | `moisture_enable` |
| Intensity | `moisture_intensity` |
| Coverage | `moisture_coverage` |
| Noise Scale | `moisture_noise_scale` |
| Enable Cold Haze | `haze_enable` |
| Haze Intensity | `haze_intensity` |
| Coverage | `haze_coverage` |
| Patch Scale | `haze_patch_scale` |
| Softness | `haze_softness` |
| Micro Texture | `haze_micro` |
| Vertical Gradient | `haze_gradient` |
| Streakiness | `haze_streak` |
| Trail Clearing | `haze_clear_strength` |
| Clear Width | `haze_clear_width` |
| Edge Softness | `haze_clear_soft` |
| Edge Frost | `haze_rim` |
| Trail Detail | `haze_detail` |
| Formation | `haze_mode` |
| Formation Time | `haze_form_time` |
| Start Frame | `haze_form_start` |
| Formation Variation | `haze_form_variation` |
| Microdroplets | `micro_enable` |
| Density | `micro_density` |
| Size | `micro_size` |
| Size Variation | `micro_size_variation` |
| Micro Cap | `micro_max_count` |
| Min Radius | `min_radius` |
| Max Radius | `max_radius` |
| Small Bias | `size_bias` |
| Behaviour | `behaviour_mode` |
| Flowing Droplets | `flow_count` |
| Flow Length | `flow_length` |
| Trail Width | `flow_width` |
| Thin Trails | `flow_thin_ratio` |
| Trail Beads | `flow_beads` |
| Bead Density | `flow_bead_density` |
| Trail Map | `film_enable` |
| Film Width | `film_width` |
| Film Strength | `film_strength` |
| Film Relief | `film_relief` |
| Flow Speed | `flow_speed` |
| Height | `height` |
| Embed | `embed` |
| Spacing | `spacing` |
| Streak | `streak` |
| Streak Jitter | `streak_jitter` |
| Segments | `segments` |
| Plane Size | `plane_size` |
| Assign Material | `add_material` |
| Preset | `preset` |
| Surface Color | `surface_color` |
| Absorption Color | `absorption_color` |
| IOR | `ior` |
| Roughness | `roughness` |
| Transmission | `transmission` |
| Absorption Density | `absorption` |
| Max Transmission Bounces | `max_ray_bounces` |
| Limit Shadows | `limit_shadows` |
| EEVEE Refraction | `eevee_setup` |
| Surface Area | `diag_surface_area` |
| Target Count | `diag_target_count` |
| Placed Count | `diag_placed_count` |
| Enable Animation | `enable_animation` |
| Mode | `anim_mode` |
| Formation | `anim_style` |
| Start Frame | `anim_start_frame` |
| Frames Per Droplet | `anim_frames_per_droplet` |
| Frame Interval | `anim_interval` |
| Random Timing | `anim_random_timing` |
| Timing Randomness | `anim_randomness` |
| Batch Size | `anim_batch_size` |
| Animation Duration | `anim_duration` |

The `Calculated Count` and the three `diag_*` properties are internal or read-only values set by the add-on.

## Repository layout

```
droplet-gen/
├── droplet_generator.py     # the add-on (single file)
├── tests/                   # unit and integration tests
├── stubs/                   # lightweight bpy / bmesh / mathutils stand-ins
├── validation/              # audits and adversarial checks
├── flow/                    # footprint corner-case scans
├── patches/                 # development diffs
├── archive/                 # earlier versions
├── docs/                    # README images, PARAMETERS.md, DEVELOPER.md
├── README.md
└── LICENSE
```

## Testing

Most of the logic (sampling, collision grid, placement, shapes, animation planning) runs outside Blender through the stubs in `stubs/`.

```bash
pip install pytest numpy
pytest tests/
```

Scripts that check materials or the UI inside a real Blender session need Blender itself.

## Contributing

Bug reports, ideas and pull requests are welcome.

### Reporting a bug

Open an issue with:
- Blender version, operating system and render engine
- Droplet Generator version (1.4.1)
- Steps to reproduce, the **Seed**, and the settings used (a screenshot of the panel works)
- The target mesh type and approximate size, if relevant
- A render or screenshot of the problem

### Submitting changes

1. Fork the repo and create a branch.
2. Keep changes focused and run `pytest tests/` before opening a pull request.
3. Describe what changed and how you checked it, including the Blender version if you tested in Blender.
