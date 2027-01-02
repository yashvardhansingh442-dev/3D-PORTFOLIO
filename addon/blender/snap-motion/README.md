# SnapMotion

**SnapMotion** is a live, procedural motion and real-physics toolkit for Blender (`4.2+` through `5.2 LTS`). It ships with **52 curated, distinct presets** across **5 sidebar tabs**—combining one-click Geometry Nodes VFX rigs with a non-destructive, real-time ODE physics engine and automatic live-update workflow.

---

## Table of Contents

1. [Highlights](#highlights)
2. [Installation](#installation)
3. [Quick Start](#quick-start)
4. [Preset Catalogue (52 Total)](#preset-catalogue-52-total)
   - [Effects (17)](#effects-17)
   - [In / Out (10)](#in--out-10)
   - [Loops (11)](#loops-11)
   - [Paths (8)](#paths-8)
   - [Camera (6)](#camera-6)
5. [Live Procedural Workflow](#live-procedural-workflow)
6. [Sidebar Panels & Controls](#sidebar-panels--controls)
7. [Real Physics Engine & SI Materials](#real-physics-engine--si-materials)
8. [Non-Destructive Rig, Ownership & Data Safety](#non-destructive-rig-ownership--data-safety)
9. [Architecture Overview](#architecture-overview)
10. [Compatibility & Verification](#compatibility--verification)
11. [License](#license)

---

## Highlights

- **52 Curated Presets:** Every button produces a distinct motion or effect—no bloated duplicate variants.
- **Live Procedural Updates:** Toggle **Live** (ON by default) to scrub timing, direction, easing, and physics sliders while the active motion regenerates in place—preserving its original start frame.
- **Real Physics Engine:** Pure-Python, zero-dependency engine featuring an exact 3-regime analytical damped harmonic oscillator, classic RK4 with sub-stepping, RK4 bisection contact root-finding, symplectic Velocity Verlet with 2nd-order drag corrector, Gauss AGM complete elliptic integral, and 3D Euler rigid-body tumble with body-frame `r × J` contact impulses.
- **SI Material Library:** 8 real-world materials (`Soft`, `Snappy`, `Bouncy`, `Heavy`, `Jelly`, `Glass`, `Wood`, `Metal`) with authentic density, restitution, damping ratio, Coulomb friction, and aerodynamic drag coefficients.
- **Non-Destructive Rigging:** Animates clean world-aligned wrapper Empties (`SM_Rig_*`) with parent-inverse splicing so original object transforms, hierarchy, and user-created Actions stay untouched.
- **Blender 4.2–5.2+ Ready:** Single compatibility layer bridging legacy Actions/ID-props (4.2) and layered Action slots/typed Geometry Nodes sockets (4.4+/5.x).

---

## Installation

1. If an older SnapMotion version is installed, remove it from Blender first and restart Blender.
2. Choose the package matching your Blender installation tab:
   - **Blender 4.2+ Extensions (Recommended):** Download **`snap-motion.zip`**, open **Edit → Preferences → Get Extensions → ▾ → Install from Disk...**, select `snap-motion.zip`, and enable **SnapMotion**.
   - **Legacy Add-ons Tab:** Download **`snap-motion-legacy.zip`**, open **Edit → Preferences → Add-ons → Install from Disk...**, select `snap-motion-legacy.zip`, and enable **SnapMotion**.
3. Open the 3D Viewport sidebar (`N`) and click the **SnapMotion** tab.

---

## Quick Start

### Animate a Single Object or Multi-Part Product
1. Select your object (or parented product hierarchy).
2. Open **View3D > Sidebar (`N`) > SnapMotion**.
3. Choose a tab (**Effects**, **In / Out**, **Loops**, **Paths**, or **Camera**) and click any preset button.
4. Adjust sliders in **Timing** or **Spring & Bounce**—with **Live** enabled, the motion updates automatically.
5. Click the **Trash** icon in the header bar at any time to cleanly remove the SnapMotion rig/FX and restore original transforms.

### Animate Multiple Objects with Stagger
1. Select 2 or more objects.
2. Expand **Delay Between Objects** and pick **Fixed (f)** or **Overlap** mode plus an **Order** (`Left → Right`, `Center Out`, `From 3D Cursor`, `Random`, etc.).
3. Click any preset in **In / Out**, **Loops**, or **Paths**.

### Animate the Camera
1. Switch to the **Camera** tab (select a camera or rely on the active scene camera).
2. Optionally select your hero object(s) so **Orbit 360**, **Push In**, and **Crane Up** frame the subject center automatically.
3. Click any camera preset. Clicking **Trash** on the **Camera** tab clears the active scene camera even if it is unselected.

---

## Preset Catalogue (52 Total)

### Effects (17)
Procedural Geometry Nodes rigs and studio staging tools. Live modifier inputs appear automatically under **Effect Settings** when the product or FX object is selected.

#### Around the Object
| Preset | Description |
| :--- | :--- |
| **Orbiting Spheres** | Soft matte clay spheres that orbit and cushion around your hero object. |
| **Tornado** | Swirling procedural vortex funnel with orbiting debris/object integration. |
| **Bubble Stream** | Rising, flowing bubbles along a procedural curve path. |
| **Motion Trail** | Tapered trail geometry generated along animated object motion. |
| **Dot Wall** | Procedural dot matrix projecting your product's silhouette. |

#### Reshape the Mesh
| Preset | Description |
| :--- | :--- |
| **Proximity Bumps** | Noise bump morph driven by a live effector object (with subdivision face-count clamping). |
| **Ice Shatter** | Fractured crystalline shell that cracks and bursts away from the product. |
| **Build Reveal** | Arbitrary 3D sweep reveal with living shimmer noise, organic sparkle glints, and flush locking. |
| **Uncurl** | Smooth procedural curl/unfold reveal deformation. |
| **Twist Wobble** | Live animated torsional twist deformer. |

#### Stage & Showcase
| Preset | Description |
| :--- | :--- |
| **Display Wheel** | Rotating star showcase platform carrying copies of your product. |
| **Product Slideshow** | Dynamic diagonal product slideshow rail. |
| **Product Wave Grid** | Animated multi-copy wave grid of your hero object. |
| **Ripple Floor** | Outward travelling 2nd-order Stokes wave floor following the product's top-down silhouette (`ka ≤ 0.5` flat-trough cap, `1/√r` decay, calm contact line, rename-safe live `OBJECT_INFO` re-selection). |
| **Wave Terrain** | Undulating studio wave landscape backdrop. |
| **Path Stream** | Tight 13-copy arched diagonal product ribbon with smooth-tip Tukey plateau taper, tip culling, flip-free tangent alignment, and curve-locked corkscrew tumble (supports multi-part hierarchies and custom curves). |
| **Ring Fan** | 7-copy camera-facing ring array that unrolls, sweeps, settles, and mirrors back with BVH overlap-safe radius and multi-part product support. |

### In / Out (10)
| Group | Preset | Highlights |
| :--- | :--- | :--- |
| **Enter** | **Pop In** | Weighted scale pop with restrained overshoot. |
| **Enter** | **Slide In** | Directional arrival with tilt and configurable easing. |
| **Enter** | **Drop & Bounce** | Newtonian ballistic drop with quadratic air drag, RK4 bisection contact root-finding, volume-preserving squash, and SI material controls. |
| **Enter** | **Spin In** | Rotational arrival preserving non-unit/mirrored scale. |
| **Enter** | **Flip In** | Axis-aware card flip arrival. |
| **Enter** | **Swing In** | Damped nonlinear pendulum ODE swing-down settle. |
| **Enter** | **Rise & Reveal** | Restrained commercial rise, twist, and scale reveal. |
| **Exit** | **Pop Out** | Anticipation bulge followed by crisp vanish. |
| **Exit** | **Slide Out** | Pullback whip slide off-screen. |
| **Exit** | **Tumble Out** | Full 3D Euler rigid-body tumble exit with body-frame `r × J` contact impulses, Coulomb friction, and resting-contact jitter suppression. |

### Loops (11)
- **Float**, **Turntable**, **Swing** *(true nonlinear large-angle pendulum ODE with exact AGM elliptic period)*, **Heartbeat**, **Breathing**, **Tumble**, **90° Ticks**, **Spring Settle** *(3-regime analytical spring)*, **Random Drift** *(seeded Lissajous loop)*, **Shake** *(inertia-tensor modal frequencies)*, and **Squash Jump** *(ballistic drag jump with physical phase timing and spring recovery)*.

### Paths (8)
- **Roll In**, **Orbit Circle**, **Wave Line**, **Radial Burst**, **Arc Cascade**, **Follow Curve**, **Pull to Center** *(Kepler-tuned Plummer-softened inverse-square attractor ODE with capture clamping)*, and **Spiral In**.

### Camera (6)
- **Push In**, **Orbit 360**, **Dolly Zoom** *(rest-lens preserved and restored on Trash)*, **Crane Up**, **Whip Pan**, and **Handheld Shake**.

---

## Live Procedural Workflow

- **Geometry Nodes FX** are live modifiers at all times—adjust counts, wave height, wavelength, twist, taper, and speed directly inside **Effect Settings**.
- **Motion Presets** (`In / Out`, `Loops`, `Paths`, `Camera`) support **Live Update** (`props.live_procedural`, ON by default):
  - Rapid slider drags are debounced (`0.08s`) into a single update via `bpy.app.timers`.
  - Updates happen in place while preserving the motion's original start frame and `Auto-Play` state.
  - Re-entrancy guarded and automatically disabled during **Add on Top** (`stack_layer`) layering.
  - Queued timers are cleanly cancelled on add-on unregister/reload.

---

## Sidebar Panels & Controls

- **Main Panel (`SnapMotion`):** Selection status bar, **Trash** clear button, 5 category tabs, grouped 2-column preset grid, live **Effect Settings** modifier sliders, and **Re-apply** button (automatically disabled when **Add on Top** is active).
- **Timing:** **Length**, recommended duration chip, **Strength**, **Direction**, **Easing**, **Start at Playhead**, **Auto-Play**, **Live** toggle, **Keep Original**, **Add on Top**, and **Auto-Loop**.
- **Spring & Bounce:** **Material** dropdown (`physics_material`), 8 SI **Material Presets** quick buttons, **World Physics** (`Gravity`, `Air Drag`, `Friction`), **Spring** (`Stiffness`, `Damping`, `Overshoot`), **Bounce Settings** (`Bounciness`, `Bounces`), **Wave & Movement** (`Axis`, `Amplitude`, `Frequency`, `Phase`), **Loop Motion**, **Reverse**, and **Reset**. Unused controls are contextually greyed out using a single shared metadata resolver across classic and Pro presets.
- **Delay Between Objects:** **Mode** (`Fixed` / `Overlap`), **Delay (f)** / **Overlap**, **Order** (9 modes), and **Seed** (when `Random`).
- **Saved Settings:** Save, load, duplicate, and confirm-delete custom JSON control presets (with blank-name validation, `mtime + size` cache invalidation, and safe handling for empty/read-only config paths).
- **Playback & Keyframes:** **Play / Stop**, **Reverse**, **Loop Keys**, **Faster** (`0.72×`), **Slower** (`1.4×`), and **Bake Keys**. Active playback is paused cleanly before mutating keyframes.

---

## Real Physics Engine & SI Materials

Located in `core/physics/`:

| Module | Responsibility |
| :--- | :--- |
| `integrators.py` | Classic RK4 with sub-stepping, symplectic Velocity Verlet (2nd-order fixed-point drag corrector), semi-implicit Euler, exact 3-regime analytical damped harmonic oscillator (`1e-3` critical band), and Gauss AGM elliptic integral `K(k)`. |
| `materials.py` | 8 SI material presets, `estimate_mass()` (solid fill `0.55` for `≤ 1 m`, thin-shell `3 cm` wall for `> 1 m`, `1 g` minimum), and principal cuboid `estimate_inertia_tensor()`. |
| `rigid_body.py` | `solve_pendulum()` (damped & undamped AGM period), `solve_ballistic_drop()` (RK4 bisection contact root-finding down to `1e-10 s`, drag-aware squash reference), `solve_squash_jump()` (drag-compensated launch + physical phase boundaries), `solve_rigid_kick()` (`half_height` support plane, body-frame `r × J` contact impulses, resting-contact threshold `v_rest = 5·g·dt`, `max_omega` clamp), `solve_attractor()` (capture clamping), and `inertia_modal_frequencies()`. |
| `engine.py` | Backward-compatible `spring()`, `ring()`, `settle_window()`, and visual `bounce_timeline()` / `bounce()`. |
| `feels.py` | `FEELS` UI tuple map + `get_feel()` returning full SI material dicts. |

---

## Non-Destructive Rig, Ownership & Data Safety

- **Wrapper Rigs (`SM_Rig_*`):** Keeps original object transforms intact and splices cleanly using `matrix_parent_inverse` (preserving static unkeyed location, rotation, and scale edits on layer removal).
- **Ownership & Rollback:** Datablocks are tagged with UIDs (`_lm_uid`, `_lm_fx_data`, `_lm_gn_id`) and verified local (`is_local()`) before deletion—never deleting based on name prefix alone. Failed applies roll back via `ownership.Transaction`.
- **User Action Protection:** F-curve fingerprinting protects Actions modified by artists, and layered Action slots on Blender 4.4+/5.x are keyed by `(action, library, slot_id)` across retime, reverse, and loop operations.
- **Safe Baking:** Preflight checks constraints (including on `SM_Rig_*` ancestors) and parent shear before mutating datablocks; preserves `QUATERNION`, `AXIS_ANGLE`, and camera `lens` keyframes natively and tags baked lens Actions as SnapMotion-owned.

---

## Architecture Overview

```text
snap_motion/
├── __init__.py                 # Add-on entry point, rollback-safe register/unregister
├── blender_manifest.toml       # Blender 4.2+ Extension manifest
├── catalogue/                  # Extensible metadata & registry layer
├── core/
│   ├── animation/              # anim_utils, motion_tokens, live_procedural
│   ├── composition/            # layers (parent-inverse splicing), stagger
│   ├── geometry_nodes/         # gn_utils (sockets, FX cache, safe cleanup, materials)
│   ├── physics/                # integrators, materials, rigid_body, engine, feels
│   ├── presets/                # preset_store (validated JSON + safe caching)
│   └── scene/                  # compatibility (4.2–5.2+), ownership, quality
├── operators/                  # apply, bake, clear, physics_controls, preset_management, preview, retime, update
├── presets/                    # curated_50, magic_fx, entrances, exits, motion_loops, path_array, emphasis, camera_rigs, pro_library
├── properties/                 # Composed Scene.snap_motion PropertyGroup mixins
└── ui/                         # main, timing, physics, stagger, preset, playback, catalogue panels
```

---

## Compatibility & Verification

- **Minimum declared:** Blender `4.2.0` (`blender_manifest.toml` / `bl_info`).
- **Verified runtime:** Windows **Blender `5.2.0 LTS`** (`56/56` headless regression tests covering registration/reload, all categories, classic & Pro physics presets, Path Stream v3, Ring Fan, Ripple Floor, multi-object bake/retime/reverse/loop, rename/clear safety, custom preset store, empty-catalogue/missing-ID panel draws, and live procedural timer lifecycle).
- **Standalone physics suite:** Verified RK4 vs analytical 3-regime harmonic oscillator (`≤ 2.24e-04` near-critical), 110° pendulum energy drift (`2.56e-11`), ballistic rebound law (`2.29e-05` error), torque-free 3D tumble energy drift (`2.59e-15`), quaternion norm error (`4.44e-16`), and zero resting-contact jitter (`0.0000 m`).
- **Interactive GUI note:** Please verify interactive confirmation dialog click on `Saved Settings` deletion and live viewport playback toggle feel directly in Blender.

---

## License

`SPDX:GPL-3.0-or-later`
