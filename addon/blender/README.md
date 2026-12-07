<h1 align="center">Droplet Generator</h1>
<p align="center"><b>Procedural water droplets and condensation for Blender.</b></p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.4.1-blue">
  <img alt="Blender" src="https://img.shields.io/badge/Blender-5.2%20tested-orange">
  <img alt="Python" src="https://img.shields.io/badge/Python-bpy%20%2B%20NumPy-3776AB">
  <img alt="Geometry Nodes" src="https://img.shields.io/badge/Geometry%20Nodes-animation-4c9a2a">
</p>

<!-- HERO: one high-quality render
<p align="center"><img src="docs/hero.png" alt="Cold glass look" width="900"></p>
-->

Droplet Generator scatters water droplets over any mesh and layers condensation, microdroplets, flowing rivulets with wet trails, and cold haze on top. Everything is driven from one sidebar panel, results are separate objects (your source mesh is never modified), and animation runs through Geometry Nodes without per-frame geometry rebuilds.

## Contents

1. [Preview](#preview)
2. [Install](#install)
3. [Quick start](#quick-start)
4. [The three systems](#the-three-systems)
5. [Looks (one-click presets)](#looks-one-click-presets)
6. [Workflows](#workflows)
7. [Parameter reference](#parameter-reference)
8. [Animation](#animation)
9. [Materials](#materials)
10. [What gets created in your scene](#what-gets-created-in-your-scene)
11. [How it works](#how-it-works)
12. [Scripting](#scripting)
13. [Troubleshooting](#troubleshooting)
14. [Compatibility](#compatibility)
15. [Known issues and limitations](#known-issues-and-limitations)
16. [Repository layout](#repository-layout)
17. [Development](#development)
18. [Contributing](#contributing)
19. [License](#license)

---

## Preview

<!-- Keep to 3-4 strong visuals:
1. GIF: pressing Generate, then droplets forming over time   -> docs/generate.gif
2. Close-up: microdroplets                                   -> docs/microdroplets.png
3. Close-up: flowing droplets with wet trails                -> docs/flow.png
4. Close-up: cold haze with trails wiping it clear           -> docs/haze.png
-->

## Install

1. Download `droplet_generator.py` from the **[latest release](../../releases/latest)**.
2. In Blender: **Edit → Preferences → Add-ons → Install…** and select the file.
3. Enable **Add Mesh: Droplet Generator**.

The panel appears in **3D Viewport → Sidebar (N) → Droplets**.

## Quick start

1. Select the mesh to cover (not a previously generated droplets object). With nothing selected, the add-on falls back to a plane (set *Plane Size*).
2. Set **Min Radius / Max Radius** in the *Size* panel for your scene scale. Sizes depend on your object, and Looks never change them.
3. Optionally click **Cold Glass** or **Rain Glass** under *Looks*.
4. Click **Generate Droplets**. For Cold Glass, then click **Generate Cold Haze**.
5. Adjust density, clustering and size, then generate again. Change the **Seed** for a different arrangement.

Generation runs as a modal operator with a progress bar. Press **Esc** or right-click to cancel.

---

## The three systems

The add-on is built from three layers you can combine freely.

### 1. Surface condensation
What sits on the surface.

| Layer | What it is |
|---|---|
| **Main droplets** | Beads scattered by density. The count is derived from surface area, droplet size and spacing, up to a safety cap. |
| **Clustering** | 3D-noise patches that group droplets. Optional vertical banding leaves clear glass between bands. |
| **Microdroplets** | A finer second layer of tiny, flat-capped droplets with a two-tier (fine / medium) size distribution. Own material slot. |
| **Base Moisture** | A thin offset shell with its own material: a faint cloudy film that follows the surface. Never touches the host material. |
| **Conform to Curvature** | Droplet undersides snap to the nearest point on the target surface via a BVH tree. |

### 2. Droplet behaviour
How droplets move.

| Layer | What it is |
|---|---|
| **Stagnant** | Droplets stay where they land. |
| **Flowing** | A chosen number of droplets slide down along traced paths. The rest stay put. |
| **Merging** | A flowing droplet can absorb stagnant droplets in its path (up to 6 per mover). The absorbed droplet slides into the mover and shrinks away while the mover grows. This is an animated merge of the geometry, not a fluid simulation. |
| **Wet trails** | Each run leaves a trail, optionally with beads along its edges. |
| **Trail Map** | A soft wet film under each trail in its own material, shaded with a Bump node (lit edges, soft relief). Shader relief, not displaced geometry. |

### 3. Atmospheric effects
What happens to the glass around the droplets.

| Layer | What it is |
|---|---|
| **Cold Haze** | A frosted fog shell, separate from Base Moisture, with coverage, patch scale, softness, micro texture, vertical gradient and streakiness. |
| **Trail Clearing** | Flowing droplets wipe clear paths through the haze, with adjustable strength, width and edge softness. |
| **Edge Frost** | Frost that builds up along the edges of wiped strips so marks read clearly. |
| **Formation** | The haze can be fully formed (Static) or develop over time (Animated). |

---

## Looks (one-click presets)

**Looks** set droplet, microdroplet, flow and haze controls in one click. They never touch Min/Max Radius. After applying one, press **Generate Droplets** and, if the look uses haze, **Generate Cold Haze**.

| Setting | Cold Glass | Rain Glass |
|---|---|---|
| Intent | Fog gradient, banded condensation, wiped trails | Sparse rain on clear glass with a few long wobbly runs |
| Density / Spacing | 0.22 / 0.75 | 0.12 / 0.90 |
| Small Bias | 3.0 | 2.5 |
| Clustering (scale / streak / contrast) | 0.9 (6.0 / 0.8 / 0.6) | 0.3 (8.0 / 0.5 / 0.0) |
| Height / Embed | 0.9 / 0.45 | 0.9 / 0.4 |
| Microdroplets (density / size / variation / cap) | 0.85 / 0.7 / 0.7 / 12000 | 0.35 / 0.5 / 0.8 / 6000 |
| Behaviour | Flowing | Flowing |
| Flowing droplets / length / speed | 14 / 0.45 / 1.0 | 3 / 0.7 / 0.8 |
| Trail width / thin ratio | 1.3 / 0.3 | 1.6 / 0.0 |
| Beads (on / density) | on / 0.6 | on / 0.4 |
| Trail Map | on | on |
| Cold Haze | on, Static, intensity 0.55, coverage 0.6, gradient 0.7, trail clearing 0.95 | off |

---

## Workflows

### Cold bottle or window (Cold Glass)
1. Select the mesh and set Min/Max Radius.
2. Click **Cold Glass**.
3. **Generate Droplets**, then **Generate Cold Haze**.
4. Adjust Haze Gradient, Coverage and Trail Clearing to taste. Clear Width and Edge Softness update live.

### Light rain on glass (Rain Glass)
1. Click **Rain Glass**, then **Generate Droplets**.
2. Increase *Flowing Droplets* and *Flow Length* for more or longer runs.

### Droplets only, no extras
Leave Behaviour on *Stagnant*, keep Microdroplets and Base Moisture off, and use Density, Spacing and Size.

### Fine mist or moisture only
Turn **Main Droplets** off and enable **Microdroplets** and/or **Base Moisture**.

### Droplets forming over time
Enable *Animation* in the Animation panel, choose a mode and formation style, then click **Generate Animation**. See [Animation](#animation).

### Non-water liquids
Pick *Oil* or *Syrup* in the Materials panel before generating, or use *Custom* and set IOR and absorption yourself.

---

## Parameter reference

Ranges are the slider limits in the add-on. All properties live on `scene.droplet_props`.

### Generation

| Property | Default | Range | Description |
|---|---|---|---|
| Main Droplets (`main_enable`) | on | | Generate the main beads. Turn off for moisture or microdroplets only. |
| Droplet Density (`density`) | 0.35 | 0.01 – 1.0 | Target surface coverage relative to mesh area, droplet size and spacing. |
| Spacing (`spacing`) | 0.9 | 0 – 1.5 | Overlap control. 1 = touching, below 1 allows overlap. |
| Clustering (`clustering`) | 0.0 | 0 – 1 | Modulates density with 3D noise. 0 = uniform. |
| Cluster Scale (`cluster_scale`) | 5.0 | 0.1 – 100 | Noise frequency. Higher = smaller patches. |
| Band Streak (`cluster_streak`) | 0.0 | 0 – 1 | Stretches clusters vertically into bands. Needs Clustering > 0. |
| Band Contrast (`cluster_contrast`) | 0.0 | 0 – 1 | Sharpens clusters into dense bands and clear gaps. Needs Clustering > 0. |
| Seed (`seed`) | 1 | ≥ 0 | Random seed. |
| Plane Size (`plane_size`) | 2.0 | ≥ 0.01 | Area used when no mesh is selected. |

### Size and shape

| Property | Default | Range | Description |
|---|---|---|---|
| Min Radius (`min_radius`) | 0.01 | ≥ 0.0001 | Smallest droplet radius. Must be ≤ Max Radius. |
| Max Radius (`max_radius`) | 0.05 | ≥ 0.0001 | Largest droplet radius. |
| Small Bias (`size_bias`) | 2.0 | 1 – 6 | Higher = many small droplets, few large. |
| Height (`height`) | 1.0 | 0.5 – 1.25 | Height relative to radius. 1 = round, lower = flatter. |
| Embed (`embed`) | 0.5 | 0 – 1 | How deep droplets sink into the surface. |
| Streak (`streak`) | 1.0 | 1 – 3 | Stretches bigger droplets downward. 1 = off. No droplet is more than 3× longer than thick. |
| Streak Jitter (`streak_jitter`) | 0.3 | 0 – π | Random rotation of the streak direction (radians). |
| Segments (`segments`) | 16 | 6 – 64 | Droplet mesh resolution. |

### Microdroplets

| Property | Default | Range | Description |
|---|---|---|---|
| Microdroplets (`micro_enable`) | off | | Add many tiny flat-capped droplets. |
| Density (`micro_density`) | 0.6 | 0.01 – 1 | Coverage of the free surface; scales the count linearly. |
| Size (`micro_size`) | 0.55 | 0.05 – 1 | Largest microdroplet radius as a fraction of the main Min Radius. |
| Size Variation (`micro_size_variation`) | 0.75 | 0 – 0.95 | Spread between smallest and largest. About 30% are medium-sized, the rest fine. |
| Micro Cap (`micro_max_count`) | 6000 | 100 – 50000 | Upper limit on microdroplets (each is about 50 faces). |

### Base Moisture

| Property | Default | Range | Description |
|---|---|---|---|
| Base Moisture (`moisture_enable`) | off | | Separate shell object with a faint cloudy haze. |
| Intensity (`moisture_intensity`) | 0.3 | 0 – 1 | Keep low so it only supports the droplets. |
| Coverage (`moisture_coverage`) | 0.6 | 0 – 1 | How much of the surface is hazy. |
| Noise Scale (`moisture_noise_scale`) | 15.0 | 0.5 – 500 | Higher = smaller, finer patches. |

### Behaviour, flow and trails

| Property | Default | Range | Description |
|---|---|---|---|
| Behaviour (`behaviour_mode`) | Stagnant | Stagnant / Flowing | Flowing makes a subset slide, absorb droplets and leave trails. |
| Flowing Droplets (`flow_count`) | 60 | 0 – 500 | How many droplets slide, spread across the surface. |
| Flow Length (`flow_length`) | 0.35 | 0.05 – 1 | Run distance as a fraction of target height (varies per droplet). |
| Flow Speed (`flow_speed`) | 1.0 | 0.2 – 4 | Higher = faster. Frames per run = 100 / speed. |
| Trail Width (`flow_width`) | 1.0 | 0.3 – 2.5 | Overall trail width. |
| Thin Trails (`flow_thin_ratio`) | 0.35 | 0 – 1 | Share of trails that are long, thin and straight; the rest are wide and wobbly. |
| Trail Beads (`flow_beads`) | on | | Small beads along trail edges. |
| Bead Density (`flow_bead_density`) | 0.5 | 0 – 2 | How many beads each trail leaves. |
| Trail Map (`film_enable`) | on | | Wet film under each trail, in its own material. |
| Film Width (`film_width`) | 1.0 | 0.5 – 2.5 | Film width relative to the trail. |
| Film Strength (`film_strength`) | 0.5 | 0 – 1 | How visible the film is (live). |
| Film Relief (`film_relief`) | 0.7 | 0 – 1 | How strongly the film bends light at its edges (live). |

### Cold Haze

| Property | Default | Range | Description |
|---|---|---|---|
| Enable Cold Haze (`haze_enable`) | off | | Connected condensation layer in its own shell and material. |
| Haze Intensity (`haze_intensity`) | 0.35 | 0 – 1 | Overall strength. Stays see-through even at 1. |
| Coverage (`haze_coverage`) | 0.3 | 0 – 1 | How much of the surface is hazy. |
| Patch Scale (`haze_patch_scale`) | 0.25 | 0.02 – 2 | Cloud size as a fraction of the target's largest dimension. |
| Softness (`haze_softness`) | 0.5 | 0 – 1 | How gently haze fades between clear and hazy. |
| Micro Texture (`haze_micro`) | 0.5 | 0 – 1 | Fine moisture variation inside the haze. |
| Vertical Gradient (`haze_gradient`) | 0.0 | 0 – 1 | Thicker toward the bottom, clearer toward the top. Regenerate after changing the target. |
| Streakiness (`haze_streak`) | 0.5 | 0 – 1 | Stretches frost patterns vertically. |
| Trail Clearing (`haze_clear_strength`) | 0.9 | 0 – 1 | How completely flowing droplets wipe the haze. Needs Flowing droplets. |
| Clear Width (`haze_clear_width`) | 0.004 | 0 – 0.1 | Extra width of the wiped strip (live). |
| Edge Softness (`haze_clear_soft`) | 0.006 | 0.001 – 0.1 | How softly the wiped strip fades back into frost (live). |
| Edge Frost (`haze_rim`) | 0.5 | 0 – 1 | Frost along the edges of wiped strips. |
| Trail Detail (`haze_detail`) | 2 | 1 – 3 | Shell resolution around trails. Higher = crisper edges, heavier scene. |
| Formation (`haze_mode`) | Static | Static / Animated | Static is fully formed at every frame; Animated develops with the scene frame. |
| Formation Time (`haze_form_time`) | 120 | 1+ | Frames to develop (Animated). |
| Start Frame (`haze_form_start`) | 1 | 0+ | Frame where it begins forming (Animated). |
| Formation Variation (`haze_form_variation`) | 0.6 | 0 – 1 | 0 = fades in everywhere together; 1 = patches form at clearly different times. |

### Animation

| Property | Default | Range | Description |
|---|---|---|---|
| Enable Animation (`enable_animation`) | off | | Unlocks Generate Animation. |
| Mode (`anim_mode`) | Sequential | Sequential / Batch / Progressive | Order in which droplets appear. |
| Formation (`anim_style`) | Scale Up | Instant / Scale Up / Gradual / Randomized | How each droplet appears. |
| Start Frame (`anim_start_frame`) | 1 | 0+ | Frame of the first droplet. |
| Frames Per Droplet (`anim_frames_per_droplet`) | 12 | 0 – 10000 | Frames to grow to full size. 0 = instant. |
| Frame Interval (`anim_interval`) | 2.0 | 0 – 10000 | Frames between droplets (Sequential) or batches (Batch). |
| Batch Size (`anim_batch_size`) | 10 | 1+ | Droplets that appear together (Batch). |
| Animation Duration (`anim_duration`) | 120 | 0+ | Frames over which the surface is wetted (Progressive). |
| Random Timing (`anim_random_timing`) | on | | Vary start frames, reproducible from the Animation Seed. |
| Timing Randomness (`anim_randomness`) | 0.5 | 0 – 1 | How far start frames drift. |
| Animation Seed (`anim_seed`) | 1 | ≥ 0 | Seed for timing variation. |

### Materials and render

| Property | Default | Range | Description |
|---|---|---|---|
| Assign Material (`add_material`) | on | | Assign the droplet material when generating. |
| Preset (`preset`) | Water | Water / Morning Dew / Oil / Syrup / Custom | Sets the values below. Editing them by hand switches to Custom. |
| Surface Color (`surface_color`) | white | | Keep white for clear liquids. |
| Absorption Color (`absorption_color`) | (0.95, 0.99, 1.0) | | Colour absorbed as light travels through the droplet (Cycles). |
| Absorption Density (`absorption`) | 0.0 | 0 – 100 | Volume absorption in scene units; depends on droplet size and scene scale. |
| IOR (`ior`) | 1.333 | 1 – 2.5 | Index of refraction. |
| Roughness (`roughness`) | 0.0 | 0 – 1 | |
| Transmission (`transmission`) | 1.0 | 0 – 1 | |
| Max Transmission Bounces (`max_ray_bounces`) | 5 | 0 – 32 | Artistic workaround: transmission rays past this count blend to neutral transparent. 0 = unlimited. Does not change Blender's render bounce settings. |
| Limit Shadows (`limit_shadows`) | 0.102 | 0 – 1 | How much refractive shadow is kept. |
| EEVEE Refraction (`eevee_setup`) | on | | Apply EEVEE material and scene refraction settings. |

### Limits and diagnostics (Advanced Settings)

| Property | Default | Range | Description |
|---|---|---|---|
| Max Droplet Cap (`max_droplet_count`) | 3000 | 1 – 50000 | Safety cap against memory exhaustion and UI freezes. |
| Conform to Curvature (`conform_surface`) | on | | BVH projection onto curved surfaces. Disable for speed on flat surfaces. |
| Surface Area / Target Count / Placed Count | read-only | | Results of the last run, for checking whether the target was reached. |

---

## Animation

Animated formation and flowing motion are driven by **Geometry Nodes**, not by regenerating geometry each frame.

- **One static mesh.** Droplets are generated once. Per-vertex attributes (start frame, duration, and for flowing droplets the path and merge timing) are written into the mesh.
- **Time-based playback.** A Geometry Nodes modifier reads **Scene Time** and uses those attributes to scale droplets in, or to move and merge them. There are no frame-change handlers and no per-frame mesh rebuild, so scrubbing and rendering behave consistently.
- **Modes:** *Sequential* (one after another), *Batch* (groups), *Progressive* (a wetting front sweeps across the surface).
- **Formation styles:** *Instant*, *Scale Up* (grows quickly, then settles), *Gradual* (slow start and end), *Randomized* (gradual, each with its own growth time).
- **Timing is baked at generate time.** Regenerate after changing timing settings. The add-on warns if the animation does not fit the scene's frame range.

## Materials

- **Presets:** Water, Morning Dew, Oil (amber, volume absorption), Syrup (thick, deep amber) and Custom.
- Droplet shading lives in a shared **node group** (`DropletMat`) so every droplet material updates together.
- **Apply to Selected** builds the droplet material and assigns it to other selected meshes.
- Microdroplets use their own material (slightly rougher, with subtle variation). Flowing droplets, trails and the Trail Map each get their own slot.
- **EEVEE:** with *EEVEE Refraction* on, the add-on sets refraction options on the material and scene. It handles both the older (screen-space) and newer (ray-traced) property names, and reports a warning if a Blender version does not expose them.

## What gets created in your scene

| Item | Name / marker |
|---|---|
| Droplets object | flagged `is_droplets_object` |
| Base Moisture shell | flagged `is_droplets_moisture`, material `Droplet_Moisture` |
| Cold Haze shell | flagged `is_droplets_coldhaze` |
| Droplet materials | `Droplet_Water`, `Droplet_Water_Micro` |
| Node groups | `DropletMat` (shader); `Droplet_Formation`, `Droplet_Flow` (Geometry Nodes) |
| Modifiers | `Droplet Formation`, `Droplet Flow` |
| Scene settings | `scene.droplet_props` |

The add-on will not use a generated object as a target, so you cannot accidentally scatter droplets on droplets. Use **Remove Moisture** and **Remove Cold Haze** to clear those layers.

## How it works

1. **Resolve the target.** The active mesh, or a fallback plane.
2. **Sample the surface.** Points are drawn over the evaluated surface, weighted by clustering noise, and (with *Conform to Curvature*) snapped to the mesh through a BVH tree.
3. **Place droplets.** A collision grid enforces spacing so droplets do not overlap unintentionally. Placement is done in batches against an attempt budget; if the surface cannot fit the target, the shortfall is reported.
4. **Build geometry.** Each droplet is a deformed unit sphere (radius, height, streak), written into a single shared mesh buffer with per-face material slots per layer.
5. **Plan flow (Flowing mode).** Movers are chosen and spaced apart, paths are traced and smoothed along the surface, merges are found, and timing is assigned.
6. **Add layers.** Microdroplets pack into the space the main droplets leave free. Moisture, haze and trail film shells are built as separate objects and materials.
7. **Animate (optional).** Attributes are baked into the mesh and a Geometry Nodes modifier plays them back from Scene Time.

Generation runs in time-sliced batches so Blender's UI stays responsive, with a progress bar and Esc to cancel.

## Scripting

The operators also work synchronously from Python.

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

| Operator | Purpose |
|---|---|
| `droplets.generate` | Generate droplets (and microdroplets, flow, moisture as enabled) |
| `droplets.generate_animation` | Generate droplets that form over time |
| `droplets.generate_haze` / `droplets.remove_haze` | Create or remove Cold Haze |
| `droplets.remove_moisture` | Remove the Base Moisture shell |
| `droplets.apply_look` | Apply a Look (`look="COLD_GLASS"` or `"RAIN_GLASS"`) |
| `droplets.apply_material` | Build the droplet material and assign it to selected meshes |

Select the target mesh first. Set Min/Max Radius for your scene scale before scripting, because Looks leave them alone.

## Troubleshooting

| Problem | What to check |
|---|---|
| Generate buttons are greyed out | Min Radius must be ≤ Max Radius, and the active object must be a valid mesh that is not a generated droplets object. |
| "Select Target Mesh (Not Droplets)" | A generated object is active. Select the original mesh. |
| Fewer droplets than expected | Check *Placement Diagnostics* in Advanced Settings. Raise the cap, lower Spacing, or narrow the radius range. |
| Droplets are far too big or small | Min/Max Radius are in scene units. Set them for your object first. |
| Haze does not clear along trails | Trail Clearing needs Flowing droplets. Generate them first, then regenerate the haze. |
| Haze gradient looks wrong after moving or resizing the target | Regenerate the haze. |
| Droplets look opaque or lack refraction | Transmission needs Cycles, or EEVEE with *EEVEE Refraction* enabled. If a warning says the property is not exposed, check your Blender version. |
| Slow viewport or heavy scene | Lower Segments, the droplet and microdroplet caps, or Trail Detail. Disable *Conform to Curvature* on flat surfaces. |
| Animation ends too early or too late | Make sure the scene frame range covers the timeline. The add-on warns when it does not fit. |

## Compatibility

| | Status |
|---|---|
| Blender 5.2 LTS | Developed and tested by the author |
| Blender 3.0 – 5.1 | **Not yet tested.** 3.0 is the minimum declared in the add-on. The code has fallbacks for the 3.x and 4.0+ node group API and for older and newer EEVEE properties |
| Render engines | Cycles and EEVEE |
| Operating systems | _List the systems you have tested on_ |
| Dependencies | NumPy as bundled with Blender. No extra packages |

## Known issues and limitations

- **Caps:** main droplets (default 3000) and microdroplets (default 6000) are capped, so very large or dense surfaces will not reach the requested density unless you raise the caps.
- **Tight packing:** if spacing and the radius range leave no room, fewer droplets are placed than targeted.
- **Timing is baked:** animation and flow timing are fixed at generate time and do not update live.
- **Merging is visual:** absorption animates geometry. It is not a physical simulation, and merged volume is a visual approximation.
- **Not yet characterised:** behaviour and performance on very complex meshes, very high droplet counts and heavy scenes have not been systematically measured. Please report what you find.
- **Version coverage:** see [Compatibility](#compatibility).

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
├── docs/                    # images and GIFs used in this README
├── README.md
└── LICENSE
```

## Development

Most of the logic (sampling, collision grid, placement, shapes, animation planning) runs outside Blender through the stubs in `stubs/`.

```bash
pip install pytest numpy
pytest tests/
```

Scripts that check materials or the UI inside a real Blender session need Blender itself.

## Contributing

Bug reports, ideas and pull requests are welcome.

**Reporting a bug**, open an issue with:
- Blender version, OS and render engine
- Droplet Generator version (1.4.1)
- Steps to reproduce, the **Seed**, and the settings used (a screenshot of the panel works)
- The target mesh type and approximate size, if relevant
- A render or screenshot of the problem

**Submitting changes**
1. Fork the repo and create a branch.
2. Keep changes focused, and run `pytest tests/` before opening a pull request.
3. Describe what changed and how you checked it, including the Blender version if you tested in Blender.

## License

See [LICENSE](LICENSE).

---

<p align="center">Made by AVU</p>
