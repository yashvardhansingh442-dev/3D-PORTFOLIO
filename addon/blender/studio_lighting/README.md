# Smart Studio Lighting

**One-click, scene-aware studio lighting and HDRI setup for Blender.**

![Version](https://img.shields.io/badge/version-1.0.1-blue)
![Blender](https://img.shields.io/badge/Blender-3.6%2B-orange)
![License](https://img.shields.io/badge/license-GPL--3.0--or--later-green)

Smart Studio Lighting reads your scene's size, shape, camera angle and materials,
then builds a matching light rig, world environment and color setup.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [The sidebar panel](#the-sidebar-panel)
- [Presets](#presets)
- [HDRI and backdrop](#hdri-and-backdrop)
- [How scene sensing works](#how-scene-sensing-works)
- [Settings reference](#settings-reference)
- [Scripting](#scripting)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [License](#license)

## Features

- **One-click setup:** builds lights, world and color management together.
- **Scene sensing:** adapts power, size and placement to your subject.
- **Seven looks:** choose one, or let Auto pick for you.
- **Live controls:** adjust intensity, warmth and HDRI without rebuilding.
- **Per-light control:** change power, color and EV offset, toggle or solo each light.
- **Per-product rigs:** light each selected product separately, with its own exposure.
- **Auto camera:** frames your subject from three angles.
- **Auto exposure:** meters a small test render and sets the exposure.
- **Look comparison:** renders all seven presets into a contact sheet.
- **Custom presets:** save, load and delete your own rigs.
- **Clean removal:** restores your previous world, camera, lights and color settings.

## Requirements

| Item | Requirement |
|---|---|
| Blender | 3.6 or newer (extension package: 4.2 or newer) |
| External Python packages | None for normal use |
| Built-in HDRIs | The studio HDRIs bundled with Blender |

Integration tests pass on Blender 4.2.0 and 5.0.1. Blender 3.6 is supported by
design but has not been tested for this release.

## Installation

| Package | Use it for |
|---|---|
| `studio-lighting.zip` | Legacy add-on, Blender 3.6 or newer |
| `studio-lighting-extension.zip` | Extension, Blender 4.2 or newer |

Install only one of the two.

### Legacy add-on

1. Download `studio-lighting.zip`. Do not unzip it.
2. In Blender, open **Edit > Preferences > Add-ons**.
3. Choose **Install from Disk** (called **Install** in older versions).
4. Select the zip file.
5. Enable **Smart Studio Lighting**.

### Extension

1. Download `studio-lighting-extension.zip`. Do not unzip it.
2. In Blender 4.2 or newer, open **Edit > Preferences > Get Extensions**.
3. Open the drop-down menu at the top right and choose **Install from Disk**.
4. Select the zip file and check that the add-on is enabled.

The panel appears in the 3D Viewport sidebar under **Studio Light**.

To update, remove the old version first, restart Blender, then install the new zip.

## Quick start

1. Open a scene and select your main object. This step is optional.
2. Press **N** in the 3D Viewport and open the **Studio Light** tab.
3. Click **One-Click Studio Light**.
4. Switch the viewport to **Rendered** shading to see the result.
5. Adjust **Intensity** and **Warmth** to taste.

If nothing is selected, the add-on analyzes the visible objects in the scene.

To undo the setup, click **Remove All Studio Lights** or the trash icon.

## The sidebar panel

### Main panel

| Control | What it does |
|---|---|
| One-Click Studio Light | Builds or rebuilds the rig |
| Showreel Master | Builds the product animation look |
| Look | Selects a preset or Auto |
| Intensity | Scales the power of the rig lights |
| Warmth | Shifts color cooler or warmer |
| Contrast | Changes fill against key and rim, live |
| Keep Light Positions | Keeps moved or rotated lights when rebuilding (shown once a rig exists) |
| Per-Product Rigs | Builds a separate key and rim setup around each selected product |
| Auto Expose | Meters the scene and sets exposure |
| Compare | Renders every preset for side-by-side review |
| Frame Cam | Creates or repositions the auto camera |
| Scene Sense | Shows what was detected and why a look was chosen |

### Sub-panels

- **Compare Looks:** thumbnails with buttons to apply a look.
- **Rig Lights:** power, color, EV offset, visibility and solo for each light, plus
  exposure offsets per product.
- **Auto Camera:** angle, lens and framing margin.
- **HDRI & Backdrop:** environment source, rotation, background and cyclorama.
- **Saved Presets:** save, load and delete custom rigs.
- **Settings & Cleanup:** build options, preview quality, re-aim and removal.

## Per-product rigs

1. Select the product objects.
2. Enable **Per-Product Rigs**, then click **One-Click Studio Light**.
3. In **Rig Lights**, use **All** to change a product's exposure, or **Key** to
   change only its key light.

Offsets are in stops and do not compound: each stop doubles or halves the base power.

## Presets

| Preset | Best for | Character |
|---|---|---|
| Showreel Master | Turntables and product animation | Six-light commercial rig |
| Soft Product | General products and props | Balanced, soft three-point light |
| Dramatic Hero | Metals, tech and hero assets | Focused side key with cool rim |
| Glass & Liquid | Bottles and glassware | Backlight and tall side strips |
| High-Key Clean | Bright objects and e-commerce | Airy, even and bright |
| Dark Luxe | Black or dark matte finishes | Warm low key with crisp rims |
| Split Cinema | Stylized shots | Opposing warm and cool keys |

**Auto (Sense Scene)** picks one of these from the analysis.
Choose a preset yourself if you want a fixed style.

## HDRI and backdrop

| Mode | Behavior |
|---|---|
| Auto built-in | Uses the HDRI matched to the preset |
| Chosen built-in | Uses the Blender HDRI you select |
| Procedural studio dome | Builds a softbox environment from nodes |
| Custom file | Loads an `.hdr`, `.exr` or equirectangular image |
| Lights only | Uses a plain world with the area lights |

Built-in choices are Studio, City, Courtyard, Forest, Interior, Night,
Sunrise and Sunset.

- **Clean Camera Background** keeps HDRI lighting and reflections while the
  camera sees a plain color. It is on by default.
- **Studio Cyclorama Backdrop** adds a seamless backdrop. It is off by default.
- A missing custom file falls back to the procedural dome.

## How scene sensing works

| Signal | What is measured | Effect on the rig |
|---|---|---|
| Scale | World-space bounding box | Light distance, size and power |
| Proportions | Height against footprint | Taller or wider softboxes |
| Camera | Viewing direction and elevation | Orientation of the lights |
| Materials | Metallic, roughness, transmission, color | Preset choice and exposure |
| Ground plane | Large, flat, horizontal meshes | Ignored when framing the subject |

Material values are weighted by surface area, so small details do not
dominate the result. Linked textures and common shader nodes are sampled.

Meshes, curves, text, surfaces, metaballs and collection instances are supported.

These are estimates. Use **Scene Sense** to check them and override the preset
when your artistic goal differs.

## Settings reference

| Setting | Default | Notes |
|---|---|---|
| Selected Objects Only | On | Falls back to visible objects |
| Mute Existing Lights | On | Restored when the rig is removed |
| Configure Color Management | On | Original values are restored on removal |
| Auto Exposure on Setup | Off | Requires a scene camera |
| Target Brightness | 0.22 | Range 0.05 to 0.65 |
| Camera angle | Three-Quarter | Also Front and Top-Down |
| Lens | 85 mm | Range 18 to 200 mm |
| Margin | 1.22 | Higher values leave more space |
| Preview Size | 192 px | Range 64 to 512 |
| Preview Samples | 8 | Range 2 to 64 |

### Saved presets and previews

Custom presets are JSON files in a `studio_lighting_presets` folder inside
Blender's user configuration directory. Repeated names get a numeric suffix.

Look previews go to `studio_lighting_previews` in your system's temporary folder.
Copy the contact sheet elsewhere if you want to keep it.

## Scripting

```python
import bpy

props = bpy.context.scene.studio_light_props
props.preset = "AUTO"        # or "SOFT_PRODUCT", "DRAMATIC_HERO", ...
props.hdri_mode = "AUTO"
props.add_backdrop = True

bpy.ops.studio_light.setup()
bpy.ops.studio_light.frame_camera()

# Restore the scene when finished
bpy.ops.studio_light.remove()
```

## Development

The source code is in `studio_lighting/`. Run the unit tests without Blender
(tests that need Blender are skipped):

```bash
pip install pytest numpy
python -m pytest test -q
```

Run the integration tests inside Blender:

```bash
blender --background --factory-startup --python test/test_blender_bpy.py
```

To run the whole pytest suite against real Blender, use Python 3.11:

```bash
pip install bpy==4.2.0 pytest
python -m pytest test -q
```

Build both zip packages into `dist/` (needs Python 3.11 or newer):

```bash
python scripts/package_addon.py
```

## Troubleshooting

| Problem | What to try |
|---|---|
| No Studio Light tab | Enable the add-on, then press **N** in the 3D Viewport |
| Nothing changes visually | Use Rendered or Material Preview with scene lights |
| Lighting fits the wrong object | Select the subject, then rebuild |
| Exposure looks wrong | Run Auto Expose again or adjust Target Brightness |
| Auto Exposure does nothing on setup | Add a scene camera or click Frame Cam |
| Blender pauses during Compare | Lower Preview Size and Preview Samples |
| Install fails | Use the add-on zip, not a source code archive |
| Loading a preset shows a Python error | The JSON file has an invalid value; save the preset again |

### Known issue: linked scene copies

A scene made with **New Scene > Linked Copy** shares the original scene's rig.
Removing or rebuilding the rig there also changes the original. Use **Full Copy**
instead.

## License

GPL-3.0-or-later. Maintained by **AVU**.
