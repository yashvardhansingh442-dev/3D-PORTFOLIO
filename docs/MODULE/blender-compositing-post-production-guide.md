<div align="center">

![Notes](../images/notes.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../README.md)
![Module](https://img.shields.io/badge/04-COMPOSITING_&_POST-ff3b1d?style=for-the-badge)

</div>

# Blender Compositing and Post-Production: The Complete Research-Style Guide

Pillar 11 of the Blender Pro Journey. This guide explains how raw renders become finished images and films. It covers the theory (light, color, pixels), the tools (Blender's Compositor, Video Sequencer, DaVinci Resolve), and the habits that professionals use. It is written in simple language, with experiments you can run to learn faster.

Menu names and some nodes change between Blender versions (4.x to 5.x especially for the Compositor). If a button has moved, check the official Blender manual for your version.

---

## Table of Contents

1. [What post-production is and why it matters](#1-what-post-production-is-and-why-it-matters)
2. [How pixels and color really work](#2-how-pixels-and-color-really-work)
3. [Color management: scene-linear, view transforms, and looks](#3-color-management-scene-linear-view-transforms-and-looks)
4. [Render passes: what to save from Blender](#4-render-passes-what-to-save-from-blender)
5. [The Compositor workspace and node basics](#5-the-compositor-workspace-and-node-basics)
6. [Essential compositing nodes](#6-essential-compositing-nodes)
7. [Reading your image: scopes and measurement](#7-reading-your-image-scopes-and-measurement)
8. [Color correction and color grading](#8-color-correction-and-color-grading)
9. [Glare, bloom, and lens effects](#9-glare-bloom-and-lens-effects)
10. [Depth, fog, and atmosphere in post](#10-depth-fog-and-atmosphere-in-post)
11. [Masks, IDs, and Cryptomatte](#11-masks-ids-and-cryptomatte)
12. [Light groups and relighting in post](#12-light-groups-and-relighting-in-post)
13. [Motion blur and vector passes](#13-motion-blur-and-vector-passes)
14. [Denoising and cleaning noise](#14-denoising-and-cleaning-noise)
15. [Compositing CG into real footage](#15-compositing-cg-into-real-footage)
16. [Keying and greenscreen](#16-keying-and-greenscreen)
17. [Stylized and glitch effects](#17-stylized-and-glitch-effects)
18. [The Video Sequencer: editing in Blender](#18-the-video-sequencer-editing-in-blender)
19. [DaVinci Resolve workflow](#19-davinci-resolve-workflow)
20. [Sound design and mixing](#20-sound-design-and-mixing)
21. [Exporting and delivery](#21-exporting-and-delivery)
22. [Research methods: test your compositing like a scientist](#22-research-methods-test-your-compositing-like-a-scientist)
23. [Troubleshooting table](#23-troubleshooting-table)
24. [Shortcut cheat sheet](#24-shortcut-cheat-sheet)
25. [Practice roadmap tied to the 21 projects](#25-practice-roadmap-tied-to-the-21-projects)
26. [Reading and study list](#26-reading-and-study-list)

---

## 1. What post-production is and why it matters

**Post-production** is everything you do after the render finishes. It has two big parts:

| Part | Goal | Main tools |
|---|---|---|
| **Compositing** | Combine, fix, and enhance images | Blender Compositor, Fusion, Nuke, After Effects |
| **Editing and finishing** | Cut shots together, color grade, add sound, export | Blender Sequencer, DaVinci Resolve, Premiere |

### Why not just render perfectly?

Rendering is slow. Post is fast. If you save the right **passes** (separate layers of the render), you can:

- Fix color, contrast, and mood in seconds without re-rendering.
- Add glow, depth blur, and lens effects cheaply.
- Fix one object (change its color, hide it) with masks.
- Relight the scene by changing light intensity after the render.
- Match CG to live footage.
- Clean noise and fireflies.

**Professional rule:** render *flat and flexible*, finish in post. Time spent in compositing often improves an image more than doubling the render samples.

### The post-production mindset

1. **Non-destructive:** keep original data. Use nodes, adjustment layers, and versions.
2. **Measure, do not guess:** use scopes (histogram, waveform, vectorscope) to check.
3. **Subtle wins:** many small improvements beat one dramatic effect.
4. **Consistency:** a sequence needs the same look from shot to shot.

---

## 2. How pixels and color really work

### Pixels and channels

An image is a grid of pixels. Each pixel stores numbers for **Red, Green, Blue** (and sometimes **Alpha** for transparency).

### Bit depth

| Bit depth | Levels per channel | Typical use | Notes |
|---|---|---|---|
| **8-bit** | 256 | Web images, standard video | Can show **banding** in smooth gradients |
| **10-bit** | 1,024 | Professional video, HDR | Much smoother gradients |
| **16-bit** (half float in EXR) | Very large range | VFX, compositing | Good balance of size and quality |
| **32-bit float** | Enormous range | Heavy VFX work, data passes | Large files |

**Experiment:** render a smooth sky gradient. Save one copy as 8-bit PNG and one as 16-bit PNG or EXR. Push the contrast hard in the compositor. The 8-bit version shows visible steps (banding). This is why you grade from high bit depth files.

### Linear vs display values

Real light adds up **linearly**: two lamps give twice the light of one. But screens and our eyes do not show values linearly; display values are encoded with a curve (like gamma or sRGB).

- **Scene-linear:** math-friendly values where doubling means twice the light. Blender's render engines work here.
- **Display-referred:** values prepared for a monitor (what you see in a JPG).

Doing math (blur, glow, mix) in scene-linear gives physically believable results. This is why compositing should happen on linear data, with a view transform applied only at the end.

### High dynamic range (values above 1.0)

In scene-linear, 1.0 is not the maximum. A bright sun can be 1000 times brighter than a gray wall. This is **HDR data**. A JPG would clip it to white; an **EXR** keeps it. Post-production tools like Glare use those bright values to make realistic bloom.

### Exposure in stops

Photographers measure exposure in **stops**. One stop doubles or halves the light.

```
new value = old value × 2^(stops)
```

- +1 stop = ×2
- +2 stops = ×4
- −1 stop = ×0.5

Blender's **Exposure** node works in stops, and so does the Film > Exposure setting. This is a useful mental model: lighting changes are multiplications.

### Alpha and premultiplication

Alpha controls transparency. There are two ways to store it:

- **Straight (unassociated) alpha:** color and alpha are separate.
- **Premultiplied (associated) alpha:** color is already multiplied by alpha.

If you mix them up, you get **dark or bright edges (fringing)** around cutouts. Use the **Alpha Convert** node or set the image's alpha mode correctly. Blender's renders use premultiplied alpha internally, and **Alpha Over** expects premultiplied by default (it has a Convert Premultiplied option).

### Mixing math (blend modes)

| Blend mode | Rough math | Use |
|---|---|---|
| **Mix** | blend by a factor | General fades |
| **Add** | a + b | Glow, light, fire, sparks |
| **Multiply** | a × b | Shadows, darkening, vignettes, tinting |
| **Screen** | 1 − (1−a)(1−b) | Soft glow, light leaks (never exceeds 1) |
| **Overlay** | Contrast boost around mid-gray | Add punch, textures |
| **Difference** | abs(a − b) | Compare two images (great for testing!) |

---

## 3. Color management: scene-linear, view transforms, and looks

Color management decides how Blender's internal numbers become what you see.

### Where to find it

**Render Properties > Color Management**

| Setting | Meaning |
|---|---|
| **Display Device** | Your monitor type (usually sRGB) |
| **View Transform** | The tone mapping applied to linear data |
| **Look** | Optional creative contrast/color style |
| **Exposure** | Overall brightness in stops |
| **Gamma** | Extra gamma adjustment (usually leave at 1) |
| **Sequencer** | Color space used for the Video Sequencer |

### View transforms (what they do)

| View Transform | Behavior |
|---|---|
| **Standard** | Direct conversion. Bright values clip to white. Good for flat art, UI, data. |
| **AgX** | Default in recent Blender. Compresses bright values gracefully, keeps color from clipping harshly. |
| **Filmic** | Older filmic tone mapper, still available in many versions. |
| **Khronos PBR Neutral** | Designed to keep product colors accurate (available in newer versions). |
| **ACES / other OCIO views** | Available if you set up an OpenColorIO config. Common in film pipelines. |
| **Raw / False Color** | Raw shows unprocessed data. **False Color** colors the image by exposure level, great for checking exposure. |

**Important:** the view transform only changes how the image is *displayed* and exported to 8-bit formats. It does not change an EXR's stored linear data.

### Why images look washed out or too contrasty

- **Washed out:** a filmic or AgX look compresses contrast on purpose. Add contrast with a Look or a Curves node.
- **Too contrasty or clipped:** Standard clips highlights. Try AgX.
- **Colors differ between Blender and an exported file:** the viewer or video player is using a different color space. Make sure Rec.709 or sRGB output and the correct display setting are used.

### Experiment: compare view transforms

1. Render a scene with a bright lamp and a saturated red object.
2. Switch the view transform between Standard, AgX, and Filmic (if available), screenshot each.
3. Use **False Color** to see which areas are overexposed.
4. Write down which one keeps the red object's detail without turning pink or orange in highlights.

---

## 4. Render passes: what to save from Blender

A **pass** is one piece of the final image, saved separately. Enable them in **View Layer Properties > Passes**.

### Most useful passes

| Pass | What it contains | Common uses |
|---|---|---|
| **Combined** | The full image | Base layer of everything |
| **Z (Depth)** | Distance from camera | Depth of field, fog |
| **Mist** | 0 to 1 fog-like depth, set by the Mist settings in World properties | Atmosphere, depth fade |
| **Normal** | Surface direction | Relighting, edge detection, fake reflections |
| **Position** | 3D position of each pixel | Advanced masks, relight, effects |
| **Vector** | Motion vectors (Cycles and Eevee) | Motion blur in post |
| **UV** | UV coordinates | Re-texturing in post |
| **Diffuse (Direct, Indirect, Color)** | Matte lighting | Grade lighting without changing textures |
| **Glossy (Direct, Indirect, Color)** | Reflections | Adjust reflections separately |
| **Transmission** | Light passing through glass | Glass tuning |
| **Emission** | Self-lit parts | Control glow |
| **Environment** | World lighting seen directly | Swap or tweak the sky |
| **Ambient Occlusion (AO)** | Contact darkening | Multiply to add depth |
| **Shadow** (Cycles) | Shadow information | Shadow control |
| **Cryptomatte (Object, Material, Asset)** | Per-object or per-material masks | Perfect selections, even with motion blur |
| **Denoising Data** | Albedo and Normal for the denoiser | Higher-quality denoising |
| **Shader AOVs** | Custom passes you create in shaders | Special masks (dirt, edges) |
| **Light Groups** | Light contribution by group | Relighting |

### Passes follow a rule

For Cycles, the lighting passes recombine like this:

```
Diffuse = Diffuse Direct + Diffuse Indirect, multiplied by Diffuse Color
Glossy  = Glossy Direct + Glossy Indirect, multiplied by Glossy Color
Combined ≈ Diffuse + Glossy + Transmission + Volume + Emission + Environment
```

You can rebuild the combined image from passes and confirm it matches. If it does, you know your pass setup is correct and you can safely edit individual parts.

**Experiment (very useful):** rebuild the Combined image from passes using Add nodes, then connect a **Mix node set to Difference** between your rebuild and the real Combined. A black result means a perfect rebuild. Any brightness shows what is missing.

### Save as multilayer EXR

- **OpenEXR Multilayer** stores all passes in one file per frame.
- Use **half float (16-bit)** to save space unless you need full precision (Z, Position, and Vector often prefer full float).
- Compression: **ZIP** or **PIZ** are lossless. **DWAA** is smaller but slightly lossy (fine for color, avoid for data passes).
- Always render animations to **image sequences** (EXR or PNG), not directly to video. If the render crashes, you can resume.

### Which passes should a beginner enable?

Start small: **Combined, Z, Mist, Normal, Vector, AO, Cryptomatte Object, Denoising Data**. Add more as you need them. Each pass uses memory and disk space.

---

## 5. The Compositor workspace and node basics

### Getting started

1. Open the **Compositing** workspace.
2. Enable **Use Nodes** in the Compositor header (in some versions, the Compositor node tree is created differently; Blender 5.x reworked this).
3. You will see a **Render Layers** node and a **Composite** node.
4. Press **F12** to render. The result passes through the node tree to the **Composite** node.

### Important nodes for any setup

| Node | Purpose |
|---|---|
| **Render Layers** | Brings in the passes from your scene render |
| **Image** | Loads an image, EXR, or sequence from disk |
| **Movie Clip** | Loads video footage |
| **Viewer** | Shows the result at that point in the tree (your inspection tool) |
| **Composite** | The final output when you render |
| **File Output** | Saves chosen images or passes to disk |

### The Viewer node and backdrop

- Connect any socket to a **Viewer** node to see it in the **backdrop** (the editor's background) or in the Image Editor.
- With the **Node Wrangler** add-on, `Ctrl + Shift + left click` on a node instantly connects it to a Viewer.
- Use the **Backdrop** toggle in the header, and `V` or `Alt + V` to zoom the backdrop.
- Open the Image Editor, choose **Viewer Node** in the image list, and open the **Scopes** panel in the sidebar.

### Node editing speed tips

| Action | Key |
|---|---|
| Add node | `Shift + A` |
| Search nodes | `Shift + A` then start typing |
| Connect selected nodes | `F` |
| Cut links | `Ctrl + right mouse drag` |
| Delete node | `X` |
| Delete and reconnect | `Ctrl + X` |
| Mute / unmute | `M` |
| Hide node | `H` |
| Group nodes | `Ctrl + G` |
| Edit group | `Tab` |
| Frame nodes | `Ctrl + J` |
| Duplicate | `Shift + D` |
| Duplicate with links | `Shift + Ctrl + D` |

### Keep your node tree readable

- **Left to right** flow only.
- Use **Frames** with labels (Color, Glow, Depth, Output).
- Use **Reroute** nodes to keep wires tidy.
- Name and label nodes so you remember what they do.
- Group repeated setups (such as a Bloom look) and reuse them.
- Color-code nodes (right-click or the N panel).

### Performance tips

- Lower the **Backdrop** or Viewer resolution while working (Compositor options or the proxy resolution in newer versions).
- Use **Mute** (`M`) to turn off expensive nodes while setting up.
- Use **Crop to region** with the Viewer to test a small area.
- Keep an eye on blur and Defocus nodes; they can be heavy.
- Work on a single frame first, then check on a short range.
- If using GPU compositing (newer versions), some nodes may behave differently from older CPU versions.

---

## 6. Essential compositing nodes

### Color nodes

| Node | What it does |
|---|---|
| **Exposure** | Brightens or darkens by stops |
| **Brightness/Contrast** | Simple adjustments (limited) |
| **Hue Saturation Value** | Shift color, strength, brightness |
| **RGB Curves** | The most powerful tonal control |
| **Color Balance** | Lift, Gamma, Gain; or Offset, Power, Slope |
| **Color Correction** | Separate shadows, midtones, highlights |
| **Gamma** | Adjusts the mid-tones |
| **Tone Map** | Compresses very bright values (use with care) |
| **Mix Color** | Blend two images with a blend mode |
| **Alpha Over** | Places one image over another |
| **Set Alpha / Alpha Convert** | Edit or convert transparency |
| **Invert Color** | Flips values |

### Filter nodes

| Node | What it does |
|---|---|
| **Blur** (Gaussian, Fast Gaussian, etc.) | Softens |
| **Bilateral Blur** | Blurs while preserving edges |
| **Defocus** | Realistic depth of field using Z |
| **Bokeh Blur** | Blur with a custom bokeh shape |
| **Vector Blur** | Motion blur using the Vector pass |
| **Glare** | Bloom, streaks, ghosts, fog glow, star |
| **Denoise** | AI denoising |
| **Sun Beams** | Fake god rays from a point |
| **Pixelate** | Retro or censor effect |
| **Kuwahara** | Painterly look |
| **Filter** | Sharpen, Laplace, Sobel (edge detection) |
| **Despeckle** | Removes small noise |
| **Inpaint** | Fills small gaps |

### Distort nodes

| Node | Use |
|---|---|
| **Lens Distortion** | Barrel and pincushion, plus chromatic aberration (Dispersion) |
| **Transform / Translate / Rotate / Scale** | Reposition layers |
| **Crop** | Cut the image |
| **Corner Pin** | Put an image on a flat surface |
| **Displace** | Warp an image with a map |
| **Stabilize 2D** | Steady a shaky clip using tracking |
| **Movie Distortion** | Match camera lens distortion in footage |

### Matte and mask nodes

| Node | Use |
|---|---|
| **ID Mask** | Select by object index |
| **Cryptomatte** | Select by object, material, or asset name |
| **Keying / Chroma Key / Color Key / Difference Key** | Remove backgrounds |
| **Despill** | Remove color contamination from greenscreen |
| **Box Mask / Ellipse Mask** | Quick shapes (vignettes, power windows) |
| **Mask** | Draw custom shapes (animatable) |
| **Dilate/Erode** | Grow or shrink masks |
| **Double Edge Mask** | Create edge bands |

### Converter nodes

| Node | Use |
|---|---|
| **Math** | Calculate with values and masks |
| **Map Range / Map Value / Normalize** | Remap values (for example, turn Z into a 0 to 1 depth mask) |
| **Separate / Combine Color** | Work on channels individually |
| **Color Ramp** | Remap values to colors or masks |
| **Switch** | Toggle between two inputs (perfect for before and after) |

---

## 7. Reading your image: scopes and measurement

Your eyes lie. Screens vary and your brain adapts to what it sees. **Scopes** show the truth in numbers.

### Where to find scopes

In the **Image Editor** (or Video Sequencer preview), open the sidebar and use the **Scope** tab. You can choose:

| Scope | What it shows | Use |
|---|---|---|
| **Histogram** | How many pixels at each brightness | Check clipping and contrast |
| **Waveform** | Brightness across the image, left to right | Exposure and consistency between shots |
| **RGB Parade** | Red, green, blue waveforms side by side | Color balance and color casts |
| **Vectorscope** | Hue and saturation in a circle | Skin tones, oversaturation, color casts |

### How to read them

- **Histogram bunched at the left:** underexposed or very dark.
- **Histogram hitting the right wall:** highlights are clipped.
- **Waveform with nothing near the top:** image has no bright highlights (flat).
- **RGB Parade where red is higher than blue and green:** warm cast.
- **Vectorscope:** skin tones usually fall along a diagonal line (the "skin tone line"). Strong saturation stretches far from the center.

### Use the color picker

Click and hold in the Viewer to sample **pixel values**. Compare patches (for example, a white wall should have R, G, B roughly equal). Sampled values in scene-linear can go above 1.0, which tells you exactly how much highlight headroom you have.

### Reference matching experiment

1. Pick a real photo whose look you like.
2. Open it in the Image Editor and view its scopes.
3. Grade your render until its waveform, parade, and vectorscope resemble the photo's. Do not copy the content; match the *distribution*.
4. Note which adjustments mattered most (usually contrast curve, color balance, and saturation).

---

## 8. Color correction and color grading

These are different steps, often confused.

- **Color correction:** fix problems. Make whites white, exposure right, shots match.
- **Color grading:** make creative choices. Moods, styles, and looks.

**Always correct first, grade second.**

### The classic correction order

1. **Exposure:** set overall brightness.
2. **Contrast:** set black and white points.
3. **White balance:** neutralize color casts.
4. **Saturation:** control color strength.
5. **Match shots:** make cuts feel consistent.
6. **Creative grade:** add the final look.

### Key tools

**RGB Curves (the most useful node)**

- Drag the **S-curve** (darks down, lights up) to add contrast.
- Raise the bottom-left point to **lift blacks** for a faded film look.
- Use the **white and black level** pickers to set points from the image.
- Adjust R, G, B curves separately for color grading.

**Color Balance**

- **Lift** (shadows), **Gamma** (mid-tones), **Gain** (highlights).
- Or **Offset, Power, Slope** (the ASC CDL method used in professional work).
- Tint shadows blue and highlights orange for the popular "teal and orange" look. Use it gently.

**Hue Saturation Value**

- Lower saturation slightly for realism. Many raw renders are too saturated.
- Use masks to isolate parts of the image.

### Color theory for grading

| Idea | Meaning |
|---|---|
| **Complementary colors** | Opposites on the color wheel (teal and orange, blue and yellow). Create strong contrast. |
| **Analogous colors** | Neighbors on the wheel. Create harmony. |
| **Warm vs cool** | Warm advances and feels energetic or comfortable. Cool recedes and feels calm or tense. |
| **Value contrast** | Difference between light and dark. Controls where the eye goes. |
| **Saturation contrast** | Bright color next to muted color attracts attention. |

### Common looks and what to adjust

| Look | Recipe (starting ideas to test) |
|---|---|
| **Cinematic** | Slight S-curve, teal in shadows, warm highlights, mild vignette, subtle grain |
| **Soft dreamy** | Lifted blacks, lower contrast, gentle bloom, warm tint |
| **Dark and moody** | Lower exposure, crushed shadows, low saturation, cool tones |
| **Vibrant commercial** | High contrast, clean whites, saturated brand colors, sharp |
| **Vintage film** | Faded blacks, slight green or yellow cast, grain, reduced saturation |
| **Cyberpunk** | Magenta and cyan, high contrast, strong glow |

### Match shots for a sequence

- Place waveform and vectorscope for two shots side by side.
- Match average brightness and black level first.
- Match the dominant color cast next.
- Use the same node group (a "grade" group) across shots, then tweak per shot.

---

## 9. Glare, bloom, and lens effects

Real lenses glow, flare, and bend light. Simulating this makes CG feel photographed. **Use it with restraint.**

### The Glare node

| Type | Effect |
|---|---|
| **Bloom** (newer versions) | Soft glow around bright areas |
| **Fog Glow** | Soft, wide glow (the classic bloom) |
| **Streaks** | Light streaks like anamorphic lenses |
| **Simple Star** | Star-shaped spikes |
| **Ghosts** | Lens flare reflections |

Key settings:

- **Threshold:** only pixels brighter than this glow. Start near 1.0 so only HDR highlights bloom.
- **Mix:** how much glare to blend (−1 is only the original, 0 is equal, +1 is only the glare). Subtle usually looks better.
- **Size / Quality:** wider glow costs more time.

### Lens distortion and chromatic aberration

- **Distort:** a tiny negative or positive value gives lens curvature.
- **Dispersion:** separates red and blue channels at the edges, simulating chromatic aberration.
- Real lenses show this mostly at the edges. Apply with a mask or keep the value very small.

### Vignette

A gentle darkening at the corners focuses attention.

1. Add an **Ellipse Mask**.
2. Blur it strongly.
3. Invert if needed.
4. **Multiply** it onto the image at low strength (about 20 to 40 percent mix).

### Film grain

Grain hides banding and makes CG feel organic.

- Create it with a **Noise texture** or a grain image.
- Blend with **Overlay** or **Soft Light** at a very low amount.
- Animate the grain so it changes every frame.

### Sharpening and softening

- A tiny softening (Blur at 0.5 pixels) can make CG look less "digital".
- Sharpen only after scaling the image to final size.

### The restraint rule

If you notice the effect immediately, it is probably too strong. **Turn it on and off with a Switch node; if the viewer can spot it right away, reduce it by 30 to 50 percent.**

---

## 10. Depth, fog, and atmosphere in post

### Fake depth of field with the Z pass

1. Enable the **Z** pass.
2. Use the **Defocus** node. Choose **Use Z-buffer** and connect the Z.
3. Set the focus using the **Z** field or a camera.
4. Adjust the **F-Stop** for blur strength.

**Tip:** the Z pass has no anti-aliasing, so edges can look harsh or show halos. Blur edges slightly or use the **Mist** pass for gentler results. For high-quality depth of field, render it directly with Cycles when time allows.

### Mist-based atmosphere

1. Enable the **Mist** pass. Set **Start** and **Depth** in World properties > Mist Pass.
2. Use a **Color Ramp** to shape the mist.
3. Multiply a fog color by the mist, or use Mix to blend toward a haze color.
4. Distant objects get hazier, which instantly adds depth.

### Aerial perspective

Far objects look lighter, bluer, and lower in contrast. Mimic it by mixing a pale blue color over the far parts using the mist mask.

### Fake god rays

- Use the **Sun Beams** node from a bright source position.
- Mix with Add or Screen, at low strength.

---

## 11. Masks, IDs, and Cryptomatte

Masks tell the compositor *where* to apply an effect.

### Ways to get masks

| Method | Strengths | Weakness |
|---|---|---|
| **Object Index (ID Mask)** | Simple, fast | Edges can alias, needs index set per object |
| **Material Index** | Choose by material | Same alias issue |
| **Cryptomatte** | Pick by name, clean edges, handles motion blur and transparency | Needs the pass enabled |
| **Shader AOV** | Custom masks (dirt, edges, height) | Needs shader setup |
| **Drawn Mask node** | Anything you can draw, animatable | Manual work |
| **Luminance / Color Key** | Pick from the image itself | Can be unreliable |

### Cryptomatte workflow (very useful)

1. Enable **Cryptomatte Object** (and Material if needed) in View Layer passes.
2. Render.
3. In the Compositor, add a **Cryptomatte** node (use the V2 version).
4. Use the eyedropper to click an object. Connect the **Matte** output.
5. Use the matte to grade, blur, or recolor only that object.

### Typical mask uses

- Brighten a product without changing the background.
- Change the color of a car.
- Add glow to one lamp only.
- Blur the background while keeping the subject sharp.
- Add a different grade to the sky.

### Making masks look good

- **Dilate/Erode** by 1 to 2 pixels to cover edge halos.
- **Blur** the mask edge slightly to avoid harsh transitions.
- Apply color changes with **Mix (Color)** using the mask as the factor.
- Check at 100 percent zoom and in motion. Mask edges that look fine in a still can flicker in animation.

---

## 12. Light groups and relighting in post

Light Groups let you save each lamp's contribution separately, then adjust them in the compositor.

### Setup

1. **View Layer Properties > Light Groups:** add groups (Key, Fill, Rim, Practical).
2. For each light, set its **Light Group** (Object Data > Shading).
3. Render. Each group appears as its own pass.

### Use in post

```
Final = (Key × keyStrength × keyTint) + (Fill × ...) + (Rim × ...) + Practical
```

- Change brightness with an **Exposure** node on each group.
- Change color with a **Mix (Multiply)** tint.
- Add the groups back together with **Add** nodes.

This is excellent for client changes ("make the rim light warmer") with no re-render.

**Check:** because light is additive, the sum of light groups should equal the original lighting. Test with the Difference method from section 4.

---

## 13. Motion blur and vector passes

### Two ways to get motion blur

| Method | Pros | Cons |
|---|---|---|
| **Render motion blur** (in the Render properties) | Most accurate | Adds render time |
| **Vector Blur node** (post) | Fast, adjustable | Can show artifacts around edges |

### Using the Vector Blur node

1. Enable the **Vector** pass (and **Z** if the node asks for it).
2. Connect **Image**, **Z**, and **Speed**.
3. Adjust **Samples**, **Blur** (shutter), and **Max Speed**.
4. Do not use the Vector pass together with render motion blur for the same frame, since the Vector pass is not available with it in Cycles.

### Common problems

- **Smearing at object edges:** reduce the blur or use render motion blur on key shots.
- **Static background gets blurred:** check that the Vector pass is correct and objects are not parented strangely.
- **Too much blur:** realistic shutter is 180 degrees (half a frame). Start there.

---

## 14. Denoising and cleaning noise

Noise appears when a Cycles render has too few samples.

### Denoise options

| Where | Notes |
|---|---|
| **Render-time denoise** | Easiest, set in Render properties (OpenImageDenoise or OptiX) |
| **Compositor Denoise node** | More control; use the **Denoising Data** pass (Albedo, Normal) |

### Better denoising

- Enable the **Denoising Data** pass.
- Connect **Image**, **Albedo**, and **Normal** to the **Denoise** node.
- Denoise *before* heavy grading, since grading amplifies noise.

### Noise problems in animation

Denoising each frame separately can cause **flicker** (textures and noise shift between frames). To reduce it:

- Use more samples in difficult areas.
- Use a fixed noise seed only if grain flicker is acceptable (usually animate the seed).
- Test the denoiser on a short range before committing.

### Fireflies (bright single pixels)

- Reduce with **Clamp Indirect** and **Clamp Direct** in Light Paths (this loses some energy).
- Use the compositor **Despeckle** or a limited median filter on obviously bad pixels.
- Fix the cause (small bright lights, glossy caustic paths) when possible.

**Experiment:** render the same scene at 16, 64, and 256 samples, denoise each, and note the point where more samples stop improving visibly. That is your sample budget.

---

## 15. Compositing CG into real footage

This is core VFX. The goal: make CG look like it was in the camera.

### Checklist for believable integration

1. **Match perspective and lens:** same focal length, camera height, and tilt.
2. **Match lighting:** direction, color, softness, and brightness.
3. **Match exposure and contrast:** use scopes.
4. **Match black levels:** CG blacks are too deep. Lift them to match the footage.
5. **Add shadows:** use a **Shadow Catcher** object so CG casts shadows onto the real ground.
6. **Add reflections and bounce light** if relevant.
7. **Match camera artifacts:** grain, blur, lens distortion, chromatic aberration.
8. **Match motion blur** to the footage shutter.
9. **Edge treatment:** soften edges slightly, avoid halos.

### The shadow catcher workflow (Cycles)

1. Select the ground object. Object properties > Visibility > **Shadow Catcher**.
2. Render with **Film > Transparent** on.
3. Composite the render over the footage with **Alpha Over**.
4. The shadow darkens the real ground while the rest stays transparent.

### Camera tracking basics

Blender has a motion tracker (Movie Clip Editor):

1. Load footage in the **Motion Tracking** workspace.
2. **Detect Features**, track forward, and clean bad tracks.
3. Set the camera **Focal Length** and sensor size from real data if you know it.
4. **Solve Camera Motion**; aim for a **solve error under about 0.3 pixels** (lower is better).
5. **Set as Background**, **Set Scene Frame**, and **Set Up Tracking Scene** to create the camera and a test setup.

### Integration experiment

Place a CG sphere on a real table photo. Try ten steps one by one: add shadow, lift blacks, add grain, match color, add slight blur. After each step, flip a **Switch node** between before and after. Note which step improves believability the most.

---

## 16. Keying and greenscreen

### Good key starts on set

- Even lighting on the screen with no hot spots.
- Subject far enough from the screen to avoid **spill** (green light bouncing onto the subject).
- High-quality footage with low compression.

### Keying in Blender

1. Use the **Keying** node (best all-round) or **Chroma Key**.
2. Pick the screen color with the eyedropper.
3. Adjust thresholds for **Screen Balance**, **Clip Black / White**, and edge options.
4. Use **Despill** to remove green from edges and hair.
5. Clean the matte with **Dilate/Erode** and slight **Blur**.
6. Add a **garbage mask** (a rough shape) to remove stage equipment or edges.
7. Composite with **Alpha Over** onto a background.

### Edge quality

- **Light wrap:** slightly blend the background color onto the subject edges so they feel in the same light.
- Always inspect the key against several background colors (black, white, red) to find problems.

### Keying checklist

- [ ] Clean matte with no holes in the subject.
- [ ] No visible green edge.
- [ ] Hair details preserved.
- [ ] Motion blur edges not harsh.
- [ ] Color matched to the background.

---

## 17. Stylized and glitch effects

### Glitch effect (Project 10)

1. Separate RGB channels with **Separate Color**.
2. Use **Translate** nodes with small offsets on R and B, animated with random jumps.
3. Recombine with **Combine Color**.
4. Add horizontal slices with **Displace** or masked **Translate** nodes.
5. Add scan lines with a repeating pattern multiplied at low strength.
6. Animate on irregular timing (not smooth) so it feels electronic.

### Toon or painterly looks

- **Kuwahara** gives an oil-paint style.
- **Posterize** reduces color steps.
- Combine **Sobel** edge detection (from the Normal or Z pass) with a Multiply for outlines.

### Retro and pixel looks

- **Pixelate** and **Posterize** with a small palette.
- Add scan lines and slight color bleed.

### Day to night (Project 9)

1. Reduce exposure by 2 to 4 stops.
2. Shift the color balance toward blue, and desaturate slightly.
3. Boost lights and windows with their emission pass or a mask.
4. Add a gentle vignette.
5. Keep some detail in shadows; pure black looks fake.

This is a *fake*. For best results, relight in 3D, but post can be good enough for quick shots.

---

## 18. The Video Sequencer: editing in Blender

Blender includes a complete video editor.

### Setup

1. Open the **Video Editing** workspace.
2. Set project **fps** and **resolution** in Output properties.
3. `Shift + A > Movie / Image / Sound` to add strips.
4. Use **Image Sequence** to load rendered frame sequences.

### Basic editing

| Action | Key |
|---|---|
| Cut (split) | `K` |
| Move strip | `G` |
| Select all | `A` |
| Delete | `X` |
| Ripple delete / gap removal | use the Strip menu |
| Add marker | `M` |
| Zoom to all | `Home` |
| Meta strip (group) | `Ctrl + G` |

### Editing principles (short and useful)

- **Cut on action:** cut during movement so the cut hides.
- **Match eyeline and direction:** keep screen direction consistent.
- **Hold shots just long enough:** 2 to 6 seconds for most shots, shorter for energy, longer for mood.
- **Rhythm:** cut to the beat of the music.
- **Ease in:** open with a clear establishing shot.
- **Trim late and early:** cut late into the action and leave early.

### Transitions

- **Cross, Gamma Cross:** soft dissolves.
- **Wipe:** directional reveal (use sparingly).
- Hard cuts are the default. Use transitions with purpose.

### Color grading in the Sequencer

- Add an **Adjustment Layer** strip above your shots.
- Add **Strip Modifiers**: **Color Balance, Curves, Hue Correct, Brightness/Contrast, Tone Map**.
- Use **Scopes** in the preview.

### Speed control and time effects

- **Speed Control** strip effect for slow motion or fast motion.
- Slow motion looks best with high frame rate source footage or with rendered extra frames. Blender's **Frame Blend** or **Interpolation** can help but may smear.

### Performance

- Create **Proxies** (lower-resolution versions) for smooth playback.
- Use image sequences instead of heavy video files for playback accuracy.
- Close the Compositor when not in use.

---

## 19. DaVinci Resolve workflow

Resolve is a popular free tool for editing, color grading, effects, and sound.

### Resolve pages

| Page | Use |
|---|---|
| **Media** | Import and organize |
| **Cut / Edit** | Assemble shots |
| **Fusion** | Node-based compositing (similar to Blender's Compositor) |
| **Color** | Professional color grading |
| **Fairlight** | Audio mixing |
| **Deliver** | Export |

### Typical Blender to Resolve pipeline

1. **Render from Blender** as EXR or PNG sequences (or a high-quality intermediate like ProRes where your setup supports it).
2. **Import** the sequence into Resolve. Set the correct frame rate.
3. **Edit** shots on the timeline.
4. **Color** page: balance, match, and grade using nodes.
5. **Fusion** (optional): extra effects, titles, and compositing.
6. **Fairlight:** mix audio.
7. **Deliver:** export the final file.

### Color management in the pipeline

Decide early which color workflow you will use:

- **Simple:** render with AgX or Standard to an sRGB/Rec.709 file, then grade lightly. Easy but limited headroom.
- **Wide range:** render EXR linear, then use Resolve's color managed or ACES workflows. More flexible, requires careful setup.

Whatever you choose, **test with a single shot first** and compare the Blender view to Resolve's viewer. Mismatched color space settings are the number one source of "my colors changed" problems.

### Resolve color grading tools (simple names)

- **Primaries:** lift, gamma, gain, and offset wheels.
- **Curves:** like Blender's RGB Curves.
- **Qualifier:** select by color or luminance.
- **Power Windows:** shapes for masking (like vignettes).
- **Nodes:** serial (one after another) and parallel (combined).
- **Scopes:** waveform, parade, vectorscope, histogram.

### Grading workflow in Resolve

1. **Node 1: Correction** (exposure, contrast, white balance).
2. **Node 2: Secondary** (skin, sky, or object adjustments).
3. **Node 3: Look** (creative tint, contrast shape).
4. **Node 4: Finishing** (vignette, grain, sharpen).
5. Copy the grade to similar shots and then tweak each one.

---

## 20. Sound design and mixing

Sound is half of the experience. A great image with weak sound feels cheap.

### Layers of sound

| Layer | Meaning | Example |
|---|---|---|
| **Dialogue / narration** | Voices | Spoken lines |
| **Foley** | Body and object sounds | Footsteps, cloth, props |
| **Sound effects (SFX)** | Designed hits and whooshes | Impacts, magic, sci-fi |
| **Ambience** | Background space | Room tone, wind, city hum |
| **Music** | Emotion and pace | Score, beats |

### Building a sound design (Project 19)

1. **Start with ambience** so the world is never silent.
2. Add **key sounds**: the sounds tied to the most important visuals.
3. Add **details**: small cloth, clicks, and tiny movements.
4. Add **impacts and whooshes** just before or on motion.
5. Add **music**, then mix everything around it.
6. **Mix levels** so the important sound is always clear.

### Layering tip

One sound rarely feels rich. Combine 2 to 4 layers:

- **Low layer:** body or weight (a thump).
- **Mid layer:** the character of the sound (the material).
- **High layer:** detail (a click or sizzle).
- **Tail:** reverb or decay.

### Sync tips

- Place the sound on the exact frame of the impact, or **1 to 2 frames earlier** (sound and picture feel more in sync when the sound hits slightly early).
- Whooshes start **before** the motion.
- Fade audio in and out to avoid clicks.

### Loudness and levels

Loudness is measured in **LUFS** (Loudness Units relative to Full Scale). Targets depend on the platform, so check the latest platform specs. Commonly cited values:

| Destination | Typical target |
|---|---|
| Streaming and social platforms | Around -14 LUFS (varies by platform) |
| Broadcast TV in many regions | Around -23 LUFS (EBU R128) or -24 LKFS (ATSC) |
| True peak limit | About -1 dBTP (to avoid distortion after compression) |

Decibels (dB) are logarithmic:

```
gain in dB = 20 × log10(amplitude ratio)
```

So +6 dB roughly doubles amplitude, and -6 dB roughly halves it. Do not rely on your ears alone; use the meters.

### Tools

- **Blender Sequencer:** basic audio placement and volume.
- **Fairlight (Resolve):** full mixing, EQ, compressors, and loudness meters.
- **Audacity** (free): recording and cleanup.
- **Freesound** and other libraries: check license terms (Creative Commons types differ).
- **Record your own:** a phone and a quiet room go a long way. Record foley with household items.

### Mixing checklist

- [ ] Dialogue is clear above everything.
- [ ] Music ducks (lowers) under dialogue.
- [ ] No sudden unpleasant volume jumps.
- [ ] No clipping or distortion.
- [ ] Ambience continues through cuts so scenes feel connected.
- [ ] Listen on speakers and headphones.

---

## 21. Exporting and delivery

### Image sequences vs video

| Format | Use | Notes |
|---|---|---|
| **EXR (multilayer)** | Compositing, archival | Largest, best quality |
| **PNG (16-bit)** | High-quality stills and sequences | Lossless |
| **JPEG** | Quick previews | Lossy, avoid for finals |
| **MP4 (H.264)** | Web and social delivery | Small and compatible |
| **H.265 / AV1** | Smaller files at same quality | Check platform support |
| **ProRes / DNxHR** | Editing and mastering | Large but high quality (availability depends on your setup) |

### Blender video output (FFmpeg)

- **Container:** MPEG-4 for most uses.
- **Video codec:** H.264.
- **Output quality:** High or Perceptually Lossless for finals; use a bitrate or CRF settings as needed.
- **Audio codec:** AAC, with a bitrate such as 192 to 320 kbps.
- Enable **Mixdown** audio if you used sound in the Sequencer.

### Delivery checklist

- [ ] Resolution and aspect ratio correct (for example, 1920×1080, 16:9; vertical for shorts).
- [ ] Frame rate matches the project (no accidental conversions).
- [ ] Color space correct (usually Rec.709 or sRGB).
- [ ] Safe margins respected for text.
- [ ] Audio loudness checked.
- [ ] No black frames at the start or end.
- [ ] File plays on a different device.
- [ ] Final file named clearly with version and date.
- [ ] Master files archived (EXR sequences or ProRes).

### Compression and quality

Compression always throws away detail. Smooth gradients, dark scenes, and grain are hard to compress; they can show blocking or banding. A little grain and a high-quality export setting help reduce visible banding.

---

## 22. Research methods: test your compositing like a scientist

This section turns compositing from "making things look nice" into a repeatable process.

### Method 1: A/B testing with a Switch node

Add a **Switch** node between the original and the edited image. Toggle it (or keyframe it) to compare. If you cannot see the improvement at a glance, it is not strong enough or it is not needed.

### Method 2: Ablation testing (remove one thing at a time)

For a finished node tree, mute one effect at a time (`M`) and ask: *does the image get worse?* Keep only the nodes that clearly help. This keeps your trees lean and your renders fast.

### Method 3: Difference testing

Use **Mix (Difference)** between two versions to see exactly what changed. This reveals hidden problems such as color shifts, edge artifacts, and compression damage.

### Method 4: Numbers and logs

Record measured values, not impressions:

| Test | Result | Notes |
|---|---|---|
| Glare threshold 1.0 vs 2.0 | Bloom areas reduce by half | 2.0 keeps only the sun |
| Samples 64 vs 256 | Noise visible only in shadows | 128 is the budget |
| Export CRF settings | File size vs banding | choose the smallest with no banding |

### Method 5: Reference studies

- Take a screenshot of a professional film frame (for study only).
- Sample its black level, white level, and color balance with scopes.
- Recreate similar relationships in your own work, not the same image.

### Method 6: Blind comparison

Show two versions to a friend: "Which looks more real?" or "Which feels more expensive?" Do not explain. Their answer reveals what the image *communicates*.

### Method 7: Time and quality budget

Record:

- Render time per frame.
- Compositor time per frame.
- Number of nodes.
- Output file size.

Many studios set budgets. Practice keeping each shot within a time budget while meeting a quality target.

### Method 8: Pipeline test with a single frame

Before rendering a full animation, run **one frame** through the *entire* pipeline: render, composite, export, import into the editor, grade, final export. Check for color shifts, resolution problems, and missing passes. Fix them while it is cheap.

### Method 9: Keep a node-tree library

Save useful groups (Bloom look, vignette, grain, day-to-night, glitch, color match) in a **library .blend file**. Reuse and refine them across projects. Over time, this becomes your personal toolkit.

### Starting values to test (not rules)

| Effect | Starting idea | Then adjust by eye and scopes |
|---|---|---|
| Glare (Bloom/Fog Glow) threshold | about 1.0 | Raise to restrict glow to only the brightest areas |
| Glare mix | slightly toward the original | Increase until you just notice it, then back off |
| Vignette strength | about 20 to 40 percent | Check that the subject remains bright |
| Film grain | very low strength | Increase only until banding disappears |
| Chromatic aberration (Dispersion) | very small | Should be visible only at edges |
| Motion blur shutter | about 0.5 (180 degrees) | Match footage if compositing |
| Defocus F-Stop | start high (little blur) and lower | Stop when blur looks like a real lens |
| Color saturation | slightly lower than the raw render | Many renders look overly saturated |

---

## 23. Troubleshooting table

| Problem | Likely cause | Fix |
|---|---|---|
| Output looks different from the viewer | Color management mismatch | Check View Transform, display device, and file output color space |
| Colors look washed out | Filmic/AgX base look | Add contrast with Curves or a Look |
| Highlights are clipped to white | Standard view transform or exposure too high | Use AgX or lower exposure; check the histogram |
| Banding in gradients | 8-bit files or heavy grading | Work in 16-bit or EXR, add subtle grain, export at a higher bit depth |
| Dark halos around cutouts | Alpha mode mix-up | Use Alpha Convert or correct premultiplied settings |
| Edges look jagged in Defocus or masks | Z pass is not anti-aliased | Blur Z slightly or use Mist or render DOF |
| Compositor is slow | Heavy blur or full-resolution backdrop | Lower backdrop quality, mute heavy nodes, test on crops |
| Noise flickers after denoise | Per-frame denoise artifacts | Add samples, use Denoising Data passes, test on a range |
| ID mask edges flicker | Aliased index masks | Use Cryptomatte |
| Vector blur artifacts | Overlapping objects or fast motion | Reduce blur, render motion blur instead |
| Shadow catcher shows a color box | Alpha or Film Transparent setup | Enable Film > Transparent, use Alpha Over |
| Green edge after keying | Spill | Use Despill, clean the matte |
| EXR files are huge | Full float and no compression | Use half float and ZIP or PIZ where appropriate |
| Audio out of sync in export | Wrong fps or sample rate | Check project fps, audio sample rate, and Mixdown |
| Video looks stuttery | Wrong fps, dropped frames | Render an image sequence, then encode |
| Text unreadable on mobile | Too small or too fast | Increase size, hold longer |
| Colors change on a phone | Different display and compression | Test on multiple devices, avoid extremes |

---

## 24. Shortcut cheat sheet

### Compositor (node editor)

| Action | Key |
|---|---|
| Add node | `Shift + A` |
| Connect selected nodes | `F` |
| Cut links | `Ctrl + right mouse drag` |
| Mute / unmute | `M` |
| Hide node | `H` |
| Delete / Delete and keep links | `X` / `Ctrl + X` |
| Duplicate / with links | `Shift + D` / `Shift + Ctrl + D` |
| Group / Ungroup | `Ctrl + G` / `Ctrl + Alt + G` |
| Edit group | `Tab` |
| Frame selected nodes | `Ctrl + J` |
| Zoom backdrop | `V` / `Alt + V` |
| View all | `Home` |
| Viewer with Node Wrangler | `Ctrl + Shift + click` |
| Maximize area | `Ctrl + Space` |

### Video Sequencer

| Action | Key |
|---|---|
| Add strip | `Shift + A` |
| Cut | `K` |
| Move / Scale | `G` / `S` |
| Delete | `X` |
| Meta strip | `Ctrl + G` |
| Marker | `M` |
| Play | `Space` |
| Jump to start / end | `Shift + Left` / `Shift + Right` |

### General

| Action | Key |
|---|---|
| Render image | `F12` |
| Render animation | `Ctrl + F12` |
| Search | `F3` |
| Save | `Ctrl + S` |

---

## 25. Practice roadmap tied to the 21 projects

For each project, write a **hypothesis** and a **test** (as in the research methods). Save before-and-after images.

### Beginner (Projects 1 to 7)

| # | Project | Skills | Test question |
|---|---|---|---|
| 1 | Brightness Boost | Color balance, exposure | How many stops improves it before it looks fake? |
| 2 | Black and White | Saturation, contrast | Which curve gives the best tonal separation? |
| 3 | Vignette | Masks, multiply | At what strength does it become noticeable? |
| 4 | Glare Bloom | Glare node, threshold | What threshold keeps only the lights glowing? |
| 5 | Film Grain | Noise, blending | How little grain still hides banding? |
| 6 | Color Correct | Curves, white balance | Do the scopes agree with your eyes? |
| 7 | Depth Blur | Z pass, Defocus | Do edges stay clean? |

### Intermediate (Projects 8 to 14)

| # | Project | Skills | Test question |
|---|---|---|---|
| 8 | Lens Distortion | Chromatic aberration | How subtle can it be and still help? |
| 9 | Day to Night | Grade, masks, emission | Where does it start to look fake? |
| 10 | Glitch Effect | Channel shifts, animation | Does irregular timing feel more real? |
| 11 | Motion Blur Fix | Vector pass | Where do artifacts appear? |
| 12 | Cryptomatte Masks | Isolating objects | Does the mask stay clean in motion? |
| 13 | Object ID Recolor | ID masks vs Cryptomatte | Which is cleaner at edges? |
| 14 | Fog Pass | Mist, atmosphere | Does depth read better with fog? |

### Advanced (Projects 15 to 21)

| # | Project | Skills | Test question |
|---|---|---|---|
| 15 | Light Group Mixing | Relighting in post | Does the sum match the original? |
| 16 | Shadow Catcher Composite | VFX integration | What gives the largest realism gain? |
| 17 | Greenscreen Key | Keying, despill | Can you hold fine hair detail? |
| 18 | Resolve Color Grade | Professional grading | Do your shots match across cuts? |
| 19 | Sound Design Edit | Foley, mixing, loudness | Is it clear on phone speakers and headphones? |
| 20 | Title Sequence | Motion plus sound | Does the audio drive the pacing? |
| 21 | Final Delivery Cut | Export and QC | Does it play correctly on a different device? |

### Weekly rhythm (about 5 hours)

- **1 hour:** study a reference (scopes, frame analysis).
- **2 hours:** build and refine the project.
- **1 hour:** run tests and ablation (A/B, difference).
- **30 minutes:** export, review on a second device.
- **30 minutes:** update your log and node library.

### Mini challenges

- **One image, five moods:** grade one render into warm, cold, vintage, dark, and vibrant.
- **Fix a bad render:** deliberately render with low exposure and noise, then repair it in post.
- **Relight challenge:** change the key light color and intensity using only light groups.
- **10-minute grade:** limit yourself to three nodes.
- **Match the photo:** match a render's scopes to a real photograph.
- **Sound-off test:** watch your film with no sound, then with sound. Note what the sound adds.

---

## 26. Reading and study list

Well-known references used by compositors, editors, and colorists:

- **The Art and Science of Digital Compositing** by Ron Brinkmann: a classic on compositing theory.
- **Digital Compositing for Film and Video** by Steve Wright: practical compositing and VFX techniques.
- **The Color Correction Handbook** by Alexis Van Hurkman: color correction and grading in depth.
- **Color and Light** and **Imaginative Realism** by James Gurney: understanding light and color as an artist.
- **In the Blink of an Eye** by Walter Murch: the thinking behind film editing.
- **Sound Design** and film sound books by authors such as David Sonnenschein and Walter Murch's writings: how sound shapes emotion.
- **Blender Manual (docs.blender.org):** exact node names and settings for your version.
- **DaVinci Resolve official training (Blackmagic Design):** free training material for Resolve.
- **OpenColorIO and ACES documentation:** if you go deeper into color pipelines.

### How to study efficiently

1. Watch a film scene **three times**: for story, for color, for sound.
2. Pause on a frame and look at its color relationships and contrast.
3. Recreate the *feeling* (not the exact look) in your own render.
4. Compare scopes between your frame and the reference.
5. Write down one thing you learned.

---

## Final reminders

- **Render flexible, finish in post.** Save the passes that let you fix things later.
- **Work in linear and high bit depth,** and let the view transform handle the display.
- **Measure, do not guess.** Scopes, difference tests, and numbers beat opinions.
- **Subtle is stronger.** If viewers notice the effect first, dial it back.
- **Sound is half the film.** Plan it early, mix it carefully.
- **Test the whole pipeline on one frame** before committing to a long render.
- **Keep a log and a node library.** Skill compounds when you save your experiments.

*End of guide. Pair it with the Pillar 11 projects in the journey tracker and continue to the next pillar.*
