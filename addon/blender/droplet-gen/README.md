[← Portfolio](../../../README.md) &nbsp;/&nbsp; [Add-ons](../README.md) &nbsp;/&nbsp; **Droplet Generator**

<h1 align="center">Droplet Generator</h1>
<p align="center"><b>Procedural water droplets and condensation for Blender.</b></p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.4.8-blue">
  <img alt="Blender" src="https://img.shields.io/badge/Blender-5.2%20tested-orange">
  <img alt="Python" src="https://img.shields.io/badge/Python-add--on-3776AB">
  <img alt="Geometry Nodes" src="https://img.shields.io/badge/Geometry%20Nodes-animation-4c9a2a">
</p>

<!-- HERO: add a high-quality render once exported -->

**Jump to:** [Introduction](#01--introduction) · [Getting started](#02--getting-started) · [Features](#03--understanding-the-add-on) · [Looks](#04--create-different-looks) · [Settings](#05--customize-your-results) · [Animation](#06--animation) · [Help](#07--help) · [Developers](#08--developer-documentation)

---

## 01 · Introduction

### What is Droplet Generator?

Droplet Generator is a Blender add-on that covers any object in realistic water: scattered droplets, fine condensation, droplets that run down the surface leaving wet trails, and a cold frosty haze. You control everything from one panel in the 3D Viewport, and your original object is never changed. The droplets are created as separate objects.

Use it for cold drink bottles, rainy windows, morning dew, steamy mirrors, wet cosmetics and product shots.

<!-- GIF: pressing Generate, then droplets forming -> docs/generate.gif -->

---

## 02 · Getting started

### Install

Requires **Blender 4.0** or later (declared minimum: Blender 4.0; tested on **Blender 5.2 LTS** only).

1. Open the **[v1.4.8 release page](https://github.com/yashvardhansingh442-dev/3D-PORTFOLIO/releases/tag/droplet-gen-v1.4.8)** and download `droplet_generator.py` from **Assets** (not "Source code (zip)").
2. In Blender, go to **Edit → Preferences → Add-ons**, open the drop-down menu at the top right, and choose **Install from Disk**.
3. Select the downloaded `droplet_generator.py` file and make sure **Droplet Generator** is enabled.
4. In the 3D Viewport press **N**, open the **Droplets** tab, select a mesh, and click **Generate Droplets**.

**Upgrading from an older version:** disable and remove the old version in **Edit → Preferences → Add-ons**, restart Blender, then install the new `droplet_generator.py`.

### Make your first droplets

1. Click the object you want to cover (a bottle, a window pane, any mesh).
2. In the 3D Viewport press **N** to open the sidebar and click the **Droplets** tab.
3. Open the **Size** section and set **Min Radius** and **Max Radius** to suit your object. Sizes are in scene units, so a large object needs larger droplets than a small one.
4. Click **Generate Droplets**.

A progress bar appears while droplets are created. Press **Esc** to cancel. If nothing is selected, the add-on makes droplets on a flat plane so you can try it out.

Not happy with the result? Change **Droplet Density**, or change the **Seed** for a different arrangement, and click **Generate Droplets** again.

---

## 03 · Understanding the add-on

Each feature below follows the same pattern: what it does, when to use it, and the settings that matter most. Every setting is explained in the [settings reference](PARAMETERS.md).

### Surface droplets

**What it does.** Scatters water beads over your object. Droplets automatically follow the shape of your object, so they sit naturally on curves instead of floating above them.

**When to use it.** Always. This is the base of every look.

| Setting | What it does |
|---|---|
| Droplet Density | How wet the surface is. Low is a light sprinkle, high is soaked. |
| Min / Max Radius | The smallest and largest droplet. |
| Small Bias | More small droplets and fewer big ones. |
| Spacing | How much droplets may overlap or touch. |
| Clustering | Groups droplets into natural patches, with clear areas between. |
| Band Streak | Stretches the patches into vertical bands, like condensation on glass. |

**Base Moisture** (optional) adds a faint cloudy film under the droplets. It sits on its own layer and never touches your object's material.

### Microdroplets

**What it does.** Adds a second layer of many tiny droplets, like fine mist between the larger beads.

**When to use it.** For condensation and fog. It makes a surface feel convincingly wet up close.

| Setting | What it does |
|---|---|
| Microdroplets (checkbox) | Turns the layer on. |
| Density | How much of the free surface is covered. |
| Size | How large the biggest microdroplets are, compared with your main droplets. |
| Size Variation | How different the smallest and largest are. |

### Flowing droplets

**What it does.** Lets some droplets run down your object, leaving wet trails behind them. The others stay still.

**When to use it.** Rain on glass, cold bottles, anything that looks like it has been wet for a while.

Set **Behaviour** to **Flowing** in the *Behaviour & Shape* section to see these settings.

| Setting | What it does |
|---|---|
| Flowing Droplets | How many droplets move. |
| Flow Length | How far they travel. |
| Flow Speed | How quickly they move. |
| Trail Width | How thick the water trails are. |
| Thin Trails | How many trails are long and thin instead of wide and wobbly. |
| Trail Beads | Adds small droplets along the edges of each trail. |
| Trail Map | Adds a subtle wet look under each trail. |

**Merging.** A moving droplet can pick up still droplets along its path. The ones it absorbs slide into it and fade away while it grows. This is a visual effect, not a fluid simulation.

### Cold haze

**What it does.** Adds a frosted, foggy layer, like a cold window or a chilled can. Flowing droplets wipe clean paths through it.

**When to use it.** For cold-glass and foggy-mirror looks, combined with flowing droplets.

Turn it on in the **Cold Haze** section, then click **Generate Cold Haze**.

| Setting | What it does |
|---|---|
| Haze Intensity | How strong the fog is. It always stays see-through. |
| Coverage | How much of the surface is foggy. |
| Vertical Gradient | Thicker fog at the bottom, clearer at the top. |
| Streakiness | Stretches the frost into vertical streaks. |
| Trail Clearing | How completely flowing droplets wipe the fog away. |
| Edge Frost | Frost building up along the edges of wiped paths. |

The wiped paths come from flowing droplets, so generate those first and then generate the haze.

---

## 04 · Create different looks

### One-click looks

In the main panel, under **Looks**, pick a starting point. A look sets the droplet, microdroplet, flow and haze settings for you. It leaves your **Min / Max Radius** alone, so set those first.

| Look | Result | After clicking it |
|---|---|---|
| **Cold Glass** | Fogged glass with banded condensation and wiped trails | Click **Generate Droplets**, then **Generate Cold Haze** |
| **Rain Glass** | Sparse rain on clear glass with a few long runs | Click **Generate Droplets** |

### Other things to try

- **Condensation only.** Untick **Main Droplets**, then turn on **Microdroplets** and/or **Base Moisture**.
- **Plain droplets.** Keep Behaviour on **Stagnant** and leave Microdroplets, Base Moisture and Cold Haze off.
- **More runs.** On Rain Glass, raise **Flowing Droplets** and **Flow Length**.
- **Other liquids.** In the **Materials** section, choose a **Preset** before generating.

| Preset | Look |
|---|---|
| Water | Clear water |
| Morning Dew | Water with a slight haze |
| Oil | Amber oil |
| Syrup | Thick, deep amber |
| Custom | Your own values |

---

## 05 · Customize your results

You rarely need every slider. Start here:

| I want… | Try this |
|---|---|
| More or fewer droplets | **Droplet Density** |
| Bigger or smaller droplets | **Min / Max Radius** |
| A different arrangement | **Seed** |
| Droplets in natural patches | **Clustering** |
| Flatter, lens-like droplets | Lower **Height** |
| Droplets sunk into the surface | Raise **Embed** |
| Droplets that look like they're running | Raise **Streak** |
| Foggier glass | **Haze Intensity** and **Coverage** |
| Thicker or thinner trails | **Trail Width** |
| Smoother or lighter results | Lower **Segments**, or use fewer droplets |

Droplet Density changes the count, and the numbers in **Advanced Settings → Placement Diagnostics** show how many droplets were targeted and how many were placed.

**Full list of every setting:** [PARAMETERS.md](PARAMETERS.md)

---

## 06 · Animation

You can make droplets appear over time, like condensation forming on a cold surface. The animation plays smoothly when you scrub the timeline and when you render.

1. Open the **Animation** section and tick **Enable Animation**.
2. Pick a **Mode**:

   | Mode | Effect |
   |---|---|
   | Sequential | Droplets appear one after another |
   | Batch | Droplets appear in groups |
   | Progressive | A wave of wetness sweeps across the surface |

3. Pick a **Formation** style:

   | Style | Effect |
   |---|---|
   | Instant | Droplets pop in |
   | Scale Up | Grow quickly, then settle |
   | Gradual | Slow start and end, no popping |
   | Randomized | Gradual, each droplet at its own pace |

4. Set the **Start Frame** and timing, then click **Generate Animation**.

**Good to know**
- Timing is set when you generate. If you change timing settings, generate again.
- Make sure your scene's frame range is long enough. The add-on warns you if it isn't.
- Flowing droplets move over time on their own (see [Flowing droplets](#flowing-droplets)). Cold Haze can also form gradually if you set its **Formation** to **Animated**.

---

## 07 · Help

### Something went wrong

| Problem | What to try |
|---|---|
| The Generate buttons are greyed out | Make sure **Min Radius** is not larger than **Max Radius**, and that a normal mesh is selected, not a droplets object you generated earlier. |
| "Select Target Mesh (Not Droplets)" | Click your original object, not the generated droplets. |
| There are fewer droplets than I expected | Raise the **Max Droplet Cap**, lower **Spacing**, or narrow the radius range in **Advanced Settings**. |
| Droplets are far too big or too small | Adjust **Min / Max Radius** for the size of your object. |
| Haze doesn't clear along the trails | Generate your flowing droplets first, then generate the haze again. |
| Droplets look solid, not see-through | Use Cycles, or turn on **EEVEE Refraction** in Advanced Settings. |
| Blender feels slow | Lower **Segments** and the droplet caps, or use fewer droplets. |

### Compatibility

- **Tested:** Blender 5.2 LTS only.
- **Declared minimum:** Blender 4.0. Versions 4.0 – 5.1 have not been tested yet (Cold Haze and Base Moisture require Blender 4.0+ `NodeTree.interface`).
- Works with Cycles and EEVEE. No extra software is needed.
- Operating systems tested: _add yours here_.

### Limitations

- Very large or very dense surfaces hit the droplet caps. Raise them if you need more.
- Animation and flow timing are fixed when you generate, so generate again after changing them.
- Performance on very complex meshes and heavy scenes hasn't been measured yet. If you try it, please tell us how it went.

Found a bug? See [how to report one](DEVELOPER.md#reporting-a-bug).

---

## 08 · Developer documentation

For people who want to script the add-on, understand how it works or contribute:

- **[Developer guide](DEVELOPER.md):** Python scripting, internals, repository layout, testing and contributing.
- **[Settings reference](PARAMETERS.md):** every setting with its default and range.
- **[v1.4.8 release notes](RELEASE_NOTES_v1.4.8.md):** changes, install steps, and known limitations.

## License

See [LICENSE](../../../LICENSE).

---

<p align="center">Made by AVU</p>
