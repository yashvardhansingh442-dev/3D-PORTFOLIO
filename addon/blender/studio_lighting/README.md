[← Portfolio](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO#readme) &nbsp;/&nbsp; [Add-ons](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/tree/main/addon/blender) &nbsp;/&nbsp; **Smart Studio Lighting**

<h1 align="center">Smart Studio Lighting</h1>
<p align="center"><b>One-click scene-aware studio lighting and smart HDRI setup for Blender.</b></p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.1-blue">
  <img alt="Blender" src="https://img.shields.io/badge/Blender-4.2%2B%20%7C%205.2%20tested-orange">
  <img alt="Python" src="https://img.shields.io/badge/Python-add--on-3776AB">
</p>

**Jump to:** [Introduction](#01--introduction) · [Getting started](#02--getting-started) · [How scene sensing works](#03--how-scene-sensing-works) · [Presets](#04--presets) · [HDRI modes](#05--hdri-modes) · [Developers & testing](#06--developers--testing)

---

## 01 · Introduction

**Smart Studio Lighting** lights any Blender scene in a single click. Instead of dropping fixed 100 W area lights that blow out a watch or barely touch a car, it quickly reads your scene first — subject scale, shape proportions, camera framing, and material response (including linked image textures and packed ORM maps) — then builds a physically calibrated studio rig with matched HDRI reflections and color management.

**Non-destructive by design:** each scene owns its own isolated `Studio_Light_Rig` collection, world, camera, and backdrop material. Clicking **Remove All Studio Lights** (or the trash icon next to **One-Click Studio Light**) evacuates any user objects safely out of the rig collection, deletes unused managed datablocks, unmutes your existing lights, restores your original world (protected with a live pointer and `use_fake_user` so it survives `.blend` save & reload), restores your original camera, and restores your original `view_transform`, `look`, and `exposure`.

---

## 02 · Getting started

### Install

Pick **one** of the two zip files (both contain the exact same code — do **not** install both at once):

| File | Blender versions | How to install |
|---|---|---|
| `studio-lighting-extension.zip` | **4.2+ / 5.x** (recommended) | **Edit → Preferences → Get Extensions → ▾ → Install from Disk…** |
| `studio-lighting.zip` | **3.6 – 5.x** (legacy add-on) | **Edit → Preferences → Add-ons → ▾ → Install from Disk…** *(or **Install…** in older Blender)* |
| [`studio_lighting.py`](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/blob/main/addon/blender/studio-lighting/main%20file/studio_lighting.py) | **3.6 – 5.x** (single file) | **Edit → Preferences → Add-ons → Install…** |

Then enable **Smart Studio Lighting**.

> **For contributors / GitHub:** Only `main file/studio_lighting.py` is kept as the single source of truth (so there is never a stale duplicate `__init__.py` in the repo). Run `python scripts/package_addon.py` to build clean flat-root zips for **GitHub Releases** — do not commit `.zip` files to git.

### Light a scene in one click

1. Optionally select your hero object(s) (if nothing is selected, the add-on analyzes all visible meshes, curves, text, surfaces, metaballs, and collection instances, and automatically ignores giant ground planes).
2. Press **N** in the 3D Viewport and open the **Studio Light** tab.
3. Click **One-Click Studio Light** (or **Showreel Master (Product Animation)** for a 360° turntable rig).

- **Live controls** (update immediately without rebuilding): **Intensity**, **Warmth**, **HDRI Strength**, **HDRI Rotation**, custom camera BG / backdrop colors, and **per-light Rig Lights controls** (power, color, on/off, and solo). Live HDRI controls stay locked to the built preset, and manual per-light colors are preserved across slider changes.
- **Auto Camera Framing** (non-destructive): pick **Three-Quarter**, **Front**, or **Top-Down** with an **85 mm** default lens and click **Frame Camera**. Creates `StudioLight_Camera` fitted to your subject's bounding box with margin; rebuilding keeps it, and **Remove All Studio Lights** restores your original active camera.
- **Auto Exposure**: renders a tiny linear HDR probe frame (handles Blender 5.x `VIDEO`/`FFMPEG` output safely), computes scene-referred EV with highlight protection, and applies it to `view_settings.exposure`.
- **Try All Looks**: renders a small thumbnail of all 7 curated presets plus a labeled contact sheet PNG, displays an inline comparison grid with one-click **Apply** buttons, and fully restores your previous scene state (including manual light edits and unrigged scenes).
- **Custom Presets**: save and load your tweaked rig (settings, HDRI, color management, exposure, and per-light overrides including manual colors) as collision-safe JSON files in Blender's user config directory.
- **Rebuild controls** (apply next time you click **One-Click Studio Light**): **Preset**, **Contrast**, **HDRI Mode**, **Add Studio Cyclorama**, **Mute Existing Lights**, **Configure Color Management**, and **Auto Exposure on Setup**.
- **Re-aim to Selection** moves `StudioLight_Target` and rescales each light's vertical aim offset to match the newly selected object's height.

---

## 03 · How scene sensing works

| Signal | What it measures | How the rig adapts |
|---|---|---|
| **Scale** | World-space bounding box (`Macro`, `Product`, `Furniture`, `Large`) | Scales light distances, softbox dimensions, and uses inverse-square calibration (`P = E · π · d²`) so exposure stays consistent from centimeters to tens of meters. |
| **Proportions** | Height vs. horizontal footprint (`Tall`, `Wide`, `Compact`) | Elongates softboxes vertically for bottles/characters or widens them for cars/furniture. |
| **Camera framing** | Active camera direction and elevation angle (or viewport/front fallback) | Anchors Key, Fill, Rim, and Back lights relative to the camera axis, with per-light vertical aim offsets tracked to `StudioLight_Target`. |
| **Materials** | Surface-area-weighted Principled BSDF Metallic, Roughness, Transmission Weight, and Base Color luminance — including linked image textures (anti-aliased 2D R2 sampling), packed ORM (`Separate Color`), `ColorRamp`, `Mix`, `Hue/Sat`, `Map Range`, `Math`, and `Mix Shader` trees | Prevents tiny metal screws from skewing a matte body, detects glass/liquids, metals, dark/bright subjects, and displays a clear **Why:** explanation (e.g., `68% metallic surface`). |
| **Geometry types** | Meshes, curves, 3D text (`FONT`), surfaces, metaballs, and collection instances (`EMPTY` with collection instancing) | Evaluates modifiers, bevels, and instanced transforms via the depsgraph so non-mesh hero assets are framed and weighed accurately. |
| **Ground plane** | Flat horizontal meshes much larger than the subject | Skipped when framing the hero rig so a huge studio floor never ruins light placement, while keeping its height for the optional cyclorama. |

---

## 04 · Presets

Set **Preset** to **Auto (Sense Scene)** to let the add-on pick automatically, or choose any curated look:

| Preset | Best for | Key characteristics |
|---|---|---|
| **Showreel Master** | Product animation & 360° turntables | 6-light commercial rig: sculpted key, cool fill, dual silhouette rims (`RIM_L` / `RIM_R`), overhead sweep strip, and subtle low bevel kicker |
| **Soft Product** | General props & products | Balanced 3-point softbox setup with neutral studio HDRI |
| **Dramatic Hero** | Metals, tech, hero assets | Focused narrow-spread side key, cool rim, top accent, dark city reflections |
| **Glass & Liquid** | Bottles, glassware, refraction | Bright backlight + tall side strip lights for crisp transparent edges |
| **High-Key Clean** | Bright objects, e-commerce | Airy wrap fill, overhead softbox, bright daylight HDRI |
| **Dark Luxe** | Black/dark matte finishes | Low-key warm key with dual crisp rims and balanced exposure compensation |
| **Split Cinema** | Stylized product shots | Opposing warm/cool split keys with overhead accent and punchy contrast |

---

## 05 · HDRI modes

| Mode | Description |
|---|---|
| **Auto Built-in HDRI** | Picks the best bundled Blender HDRI (`studio.exr`, `city.exr`, `courtyard.exr`, `interior.exr`, `night.exr`, etc.) for the chosen preset. |
| **Choose Built-in HDRI** | Manually select any of Blender's 8 built-in world HDRIs. |
| **Procedural Studio Dome** | Zero-dependency node-based softbox dome with soft key lobe and Z rotation — works anywhere at infinite resolution. |
| **Custom HDRI File** | Load any `.hdr`, `.exr`, or equirectangular image from disk (safely falls back to the procedural dome if missing). |
| **Keep Lights Only** | Clean solid world background with area lights only. |

**Clean Camera Background** (enabled by default) uses a Light Path mix node so your objects receive full HDRI lighting and specular reflections while the camera sees a clean, distraction-free studio color.

---

## 06 · Developers & testing

### Scripting

```python
import bpy

props = bpy.context.scene.studio_light_props
props.preset = "AUTO"            # or "SHOWREEL_MASTER", "SOFT_PRODUCT", "DRAMATIC_HERO", ...
props.hdri_mode = "AUTO"         # or "BUILTIN", "PROCEDURAL", "CUSTOM", "NONE"
props.add_backdrop = True
bpy.ops.studio_light.setup()
bpy.ops.studio_light.remove()    # restores world, camera, lights, and color management
```

### Build clean release zips

```bash
cd addon/blender/studio-lighting
python scripts/package_addon.py
# Outputs ./dist/studio-lighting.zip and ./dist/studio-lighting-extension.zip
```

### Pure-Python unit tests (no Blender required)

```bash
cd addon/blender/studio-lighting
python -m pytest test -q
```

### Real Blender (`bpy`) integration tests

```bash
blender --background --factory-startup --python addon/blender/studio-lighting/test/test_blender_bpy.py
```

### Repository layout

```text
studio-lighting/
├── blender_manifest.toml        # Blender 4.2+ / 5.x Extension manifest (with files permission)
├── main file/
│   └── studio_lighting.py       # Single self-contained source of truth
├── scripts/
│   └── package_addon.py         # Builds flat-root legacy + extension release zips
├── stubs/
│   └── blender_stubs.py         # Single lightweight bpy stub module for pure-Python CI
├── test/
│   ├── conftest.py              # Auto-selects real bpy or CI stubs
│   ├── test_auto_camera.py
│   ├── test_blender_bpy.py      # Real Blender 4.2+ / 5.x integration tests
│   ├── test_lighting_math.py
│   ├── test_phase1_blockers.py
│   ├── test_phase3_sensing.py
│   ├── test_phase4_features.py
│   ├── test_scene_analysis.py
│   └── test_ui_registration.py
└── README.md
```
