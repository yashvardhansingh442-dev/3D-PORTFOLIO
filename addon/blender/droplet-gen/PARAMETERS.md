<div align="center">

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../../README.md)
[![Add-on](https://img.shields.io/badge/DROPLET_GEN-README-ff3b1d?style=for-the-badge)](README.md)
[![Dev Guide](https://img.shields.io/badge/DEV_GUIDE-060709?style=for-the-badge)](DEVELOPER.md)

</div>

# Settings reference

Every setting in Droplet Generator, in the order it appears in the **Droplets** sidebar panel (3D Viewport → **N** → **Droplets**).

Back to the [README](README.md). For Python property names, see the [developer guide](DEVELOPER.md#property-reference).

**Reading the tables:** *Range* is the slider limit. Settings marked ◇ only appear when a related option is turned on.

## Contents

[Droplets (main)](#droplets-main) · [Size](#size) · [Condensation](#condensation-base-moisture) · [Cold Haze](#cold-haze) · [Microdroplets](#microdroplets) · [Behaviour & Shape](#behaviour--shape) · [Materials](#materials) · [Animation](#animation) · [Advanced Settings](#advanced-settings)

---

## Droplets (main)

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Looks** | One-click presets (Cold Glass, Rain Glass). They change many settings at once, but never the radii. | | |
| **Main Droplets** | Turns the main droplets on or off. Turn off for microdroplets or moisture only. | On | |
| **Droplet Density** | How wet the surface is. Based on surface area, droplet size and spacing. | 0.35 | 0.01 – 1 |
| **Spacing** | How much droplets may overlap. 1 means just touching; lower allows overlap. | 0.9 | 0 – 1.5 |
| **Clustering** | Groups droplets into natural patches. 0 is an even spread. | 0 | 0 – 1 |
| **Cluster Scale** ◇ | Size of the patches. Higher means smaller patches. | 5 | 0.1 – 100 |
| **Band Streak** ◇ | Stretches patches into vertical bands with clear glass between. | 0 | 0 – 1 |
| **Band Contrast** ◇ | Makes bands denser with sharper gaps. | 0 | 0 – 1 |
| **Seed** | Changes the random arrangement. Same seed, same result. | 1 | 0+ |
| **Plane Size** ◇ | Size of the plane used when no mesh is selected. | 2 | 0.01+ |
| **Generate Droplets** | Creates the droplets. Press **Esc** to cancel. | | |

## Size

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Min Radius** | Smallest droplet, in scene units. Must not exceed Max Radius. | 0.01 | 0.0001+ |
| **Max Radius** | Largest droplet, in scene units. | 0.05 | 0.0001+ |
| **Small Bias** | Higher values give many small droplets and few large ones. | 2 | 1 – 6 |

## Condensation (Base Moisture)

A faint cloudy film that follows your object's surface. It is a separate layer and never changes your object's material. Tick the box in the section header to turn it on. **Remove Moisture** deletes it.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Intensity** | Strength of the film. Keep it low so it only supports the droplets. | 0.3 | 0 – 1 |
| **Coverage** | How much of the surface is cloudy. | 0.6 | 0 – 1 |
| **Noise Scale** | Patch size. Higher means smaller, finer patches. | 15 | 0.5 – 500 |

## Cold Haze

A frosted fog layer on its own object and material. Tick the box in the section header, then click **Generate Cold Haze**. **Remove Cold Haze** deletes it.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Haze Intensity** | Overall strength. It stays see-through even at 1. | 0.35 | 0 – 1 |
| **Coverage** | How much of the surface is foggy. | 0.3 | 0 – 1 |
| **Patch Scale** | Size of the cloudy shapes, relative to your object. | 0.25 | 0.02 – 2 |
| **Softness** | How gently fog fades into clear areas. | 0.5 | 0 – 1 |
| **Micro Texture** | Fine variation inside the fog. 0 is a smooth veil. | 0.5 | 0 – 1 |
| **Streakiness** | Stretches the frost into vertical streaks. 0 is round patches. | 0.5 | 0 – 1 |
| **Vertical Gradient** | Thicker fog at the bottom, clearer at the top. Generate the haze again after changing your object. | 0 | 0 – 1 |

**Wiped by flowing droplets.** These need flowing droplets. Generate them first, then generate the haze again.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Trail Clearing** | How completely a flowing droplet wipes the fog from its path. | 0.9 | 0 – 1 |
| **Clear Width** | Extra width of the wiped strip. Updates live. | 0.004 | 0 – 0.1 |
| **Edge Softness** | How softly the wiped strip fades back into fog. Updates live. | 0.006 | 0.001 – 0.1 |
| **Edge Frost** | Frost along the edges of wiped strips. | 0.5 | 0 – 1 |
| **Trail Detail** | Sharpness of wiped edges. Higher is crisper but heavier. | 2 | 1 – 3 |

**Formation**

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Formation** | **Static**: fully formed at every frame. **Animated**: forms gradually. | Static | |
| **Formation Time** ◇ | Frames the haze takes to develop. | 120 | 1+ |
| **Start Frame** ◇ | Frame where it starts forming. | 1 | 0+ |
| **Formation Variation** ◇ | 0 fades in everywhere together. 1 forms patches at clearly different times. | 0.6 | 0 – 1 |

## Microdroplets

Many tiny, flat droplets between the main ones. Tick the box in the section header to turn them on.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Density** | How much of the free surface is covered. | 0.6 | 0.01 – 1 |
| **Size** | Largest microdroplet, as a fraction of your main **Min Radius**. | 0.55 | 0.05 – 1 |
| **Size Variation** | Difference between the smallest and largest. About 30% are medium-sized, the rest are fine. | 0.75 | 0 – 0.95 |

The cap on microdroplets is in [Advanced Settings](#advanced-settings).

## Behaviour & Shape

### Behaviour

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Behaviour** | **Stagnant**: droplets stay put. **Flowing**: some droplets run down, merge with others and leave trails. | Stagnant | |

The settings below appear when Behaviour is **Flowing**.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Flowing Droplets** | How many droplets move. | 60 | 0 – 500 |
| **Flow Length** | How far they travel, as a fraction of your object's height. Varies per droplet. | 0.35 | 0.05 – 1 |
| **Flow Speed** | How fast they move. Higher is faster. | 1 | 0.2 – 4 |
| **Trail Width** | Overall thickness of the trails. | 1 | 0.3 – 2.5 |
| **Thin Trails** | Share of trails that are long and thin instead of wide and wobbly. | 0.35 | 0 – 1 |
| **Trail Beads** | Small droplets along the edges of each trail. | On | |
| **Bead Density** ◇ | How many beads each trail leaves. | 0.5 | 0 – 2 |
| **Trail Map** | A soft wet look beneath each trail, in its own material. | On | |
| **Film Width** ◇ | Width of the wet look compared with the trail. | 1 | 0.5 – 2.5 |
| **Film Strength** ◇ | How visible the wet look is. Updates live. | 0.5 | 0 – 1 |
| **Film Relief** ◇ | How strongly the wet look catches light at its edges. Updates live. | 0.7 | 0 – 1 |

### Shape

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Height** | How tall droplets are. 1 is round; lower is flatter. | 1 | 0.5 – 1.25 |
| **Embed** | How deep droplets sink into the surface. | 0.5 | 0 – 1 |
| **Streak** | Stretches larger droplets downward as if running. 1 is off. | 1 | 1 – 3 |

## Materials

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Assign Material** | Gives droplets the water material when generating. | On | |
| **Preset** | Water, Morning Dew, Oil, Syrup or Custom. Changing the values below by hand switches to Custom. | Water | |
| **Surface Color** | Tint of the droplet surface. Keep white for clear liquids. | White | |
| **Absorption Color** | Colour the liquid takes on as light passes through (Cycles). | Pale blue | |
| **Absorption Density** | How strongly the liquid tints light. Depends on droplet size and scene scale (Cycles). | 0 | 0 – 100 |
| **IOR** | How strongly the liquid bends light. Water is 1.333. | 1.333 | 1 – 2.5 |
| **Roughness** | 0 is perfectly clear, higher is frosted. | 0 | 0 – 1 |
| **Transmission** | How see-through the droplets are. | 1 | 0 – 1 |
| **Max Transmission Bounces** | Limits how deep light bounces inside droplets, to reduce dark droplets in busy scenes. 0 means no limit. Does not change your render settings. | 5 | 0 – 32 |
| **Limit Shadows** | How much refractive shadow is kept. 0 is clear, 1 is full shadow. | 0.102 | 0 – 1 |
| **Apply to Selected** | Builds the droplet material and applies it to other selected meshes. | | |

## Animation

Tick **Enable Animation**, adjust the settings, then click **Generate Animation**.

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Mode** | **Sequential**: one after another. **Batch**: in groups. **Progressive**: a wave sweeps across the surface. | Sequential | |
| **Formation** | **Instant**: pops in. **Scale Up**: grows quickly, then settles. **Gradual**: slow start and end. **Randomized**: gradual, each at its own pace. | Scale Up | |
| **Start Frame** | Frame of the first droplet. | 1 | 0+ |
| **Frames Per Droplet** | How long a droplet takes to grow. 0 is instant. | 12 | 0 – 10000 |
| **Frame Interval** ◇ | Frames between droplets (Sequential) or between groups (Batch). | 2 | 0 – 10000 |
| **Batch Size** ◇ | Droplets that appear together (Batch). | 10 | 1+ |
| **Animation Duration** ◇ | Frames for the whole surface to get wet (Progressive). | 120 | 0+ |
| **Random Timing** | Varies when each droplet appears. Same seed gives the same result. | On | |
| **Timing Randomness** ◇ | How far timing may drift. 0 is regular, 1 is loose. | 0.5 | 0 – 1 |
| **Animation Seed** ◇ | Seed for the timing variation. | 1 | 0+ |

## Advanced Settings

| Setting | What it does | Default | Range |
|---|---|---|---|
| **Placement Diagnostics** | Read-only: surface area, droplets targeted and droplets placed in the last run. | | |
| **Max Droplet Cap** | Upper limit on droplets, to keep Blender responsive on large or dense surfaces. | 3000 | 1 – 50000 |
| **Micro Cap** | Upper limit on microdroplets. | 6000 | 100 – 50000 |
| **Conform to Curvature** | Makes droplets follow curved surfaces. Turn off for faster results on flat surfaces. | On | |
| **Segments** | Droplet smoothness. Higher looks better up close but is heavier. | 16 | 6 – 64 |
| **Streak Jitter** | Random rotation of the streak direction, in radians. | 0.3 | 0 – π |
| **EEVEE Refraction** | Applies the EEVEE settings needed for see-through droplets. | On | |
