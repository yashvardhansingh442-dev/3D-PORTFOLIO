# SnapMotion 3.6.0

**SnapMotion** is a Blender sidebar toolkit with **52 curated, distinct procedural motion presets** organized across 5 tabs — built for fast product visuals, motion graphics, and commercial camera work without manual keyframing.

## Presets (52 Total)

### Effects (17)
- **Around the Object:** Orbiting Spheres, Tornado, Bubble Stream, Motion Trail, Dot Wall
- **Reshape the Mesh:** Proximity Bumps, Ice Shatter, Build Reveal, Uncurl, Twist Wobble
- **Stage & Showcase:** Display Wheel, Product Slideshow, Product Wave Grid, Ripple Floor, Wave Terrain, **Path Stream**, **Ring Fan**

### In / Out (10)
- **Enter:** Pop In, Slide In, Drop & Bounce, Spin In, Flip In, Swing In, Rise & Reveal
- **Exit:** Pop Out, Slide Out, Tumble Out

### Loops (11)
Float, Turntable, Swing, Heartbeat, Breathing, Tumble, 90° Ticks, Spring Settle, Random Drift, Shake, Squash Jump

### Paths (8)
Roll In, Orbit Circle, Wave Line, Radial Burst, Arc Cascade, Follow Curve, Pull to Center, Spiral In

### Camera (6)
Push In, Orbit 360, Dolly Zoom, Crane Up, Whip Pan, Handheld Shake

## Sidebar Panels
- **Timing** — Length, Strength, Direction, Easing, Start at Playhead, Auto-Play, Keep Original, Add on Top, Auto-Loop.
- **Spring & Bounce** — Material Presets (`Soft`, `Snappy`, `Bouncy`, `Heavy`, `Jelly`), Spring, Bounce Settings, Wave & Movement, Loop Motion, Reverse. Controls not used by the active preset are greyed out.
- **Delay Between Objects** — Fixed or Overlap stagger modes with 9 ordering options.
- **Saved Settings** — Save, load, duplicate, and delete custom JSON control presets (with mtime-cached listing).
- **Playback & Keyframes** — Play/Stop, Reverse, Loop Keys, Faster, Slower, Bake Keys.

## What's Fixed in 3.5.1
- Trash on the **Camera** tab now clears the active scene camera even if unselected.
- **Dolly Zoom** Trash now removes `camera.data` lens keyframes and restores the original focal length.
- **Tornado** Trash now clears the owner object's SnapMotion rig as well as deleting the tornado mesh.
- Re-clicking or clicking **Re-apply** on **Bubble Stream**, **Tornado**, and **Wave Terrain** replaces the existing copy instead of duplicating it.
- **Spring & Bounce** sliders, Material Presets, Loop Motion, and Reverse now grey out cleanly when unused by the last preset.
- Distinct loop labels across panels (**Auto-Loop**, **Loop Motion**, **Loop Keys**) and cleaner **Bounce Settings** heading.
- Cached `Saved Settings` JSON scanning to avoid re-reading preset files on every sidebar redraw.

## Installation
1. Remove any older SnapMotion version.
2. Open Blender → **Edit → Preferences → Get Extensions** (`snap_motion-3.5.1.zip` for Blender 4.2+) or **Add-ons** (`snap_motion-3.5.1-legacy.zip`) → **Install from Disk...**
3. Enable **SnapMotion** and open `View3D > Sidebar (N) > SnapMotion`.

## Compatibility
- **Minimum declared:** Blender `4.2.0` (`blender_manifest.toml` / `bl_info`).
- **Verified in this release:** Windows **Blender `5.2.0 LTS`** (headless automated test suite covering all 50 presets, repeat clicks, Re-apply, Trash, ownership, and baking).
- **License:** `SPDX:GPL-3.0-or-later`.
