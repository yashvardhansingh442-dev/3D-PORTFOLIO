<div align="center">

![Notes](../images/notes.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../README.md)
![Module](https://img.shields.io/badge/02-UV_&_TEXTURING-ff3b1d?style=for-the-badge)

</div>

# Blender UV Mapping and Texturing: The Complete Research-Style Guide

Pillar 3 of the Blender Pro Journey. This guide explains how flat images wrap onto 3D models, how to paint and bake surface detail, and how to keep textures sharp, accurate, and efficient. It is written in simple language and includes small experiments you can run to learn the rules by testing them.

Menu names and some shortcuts differ a little between Blender versions (4.x especially). When a button has moved, search for it with `F3` or check the official manual for your version.

---

## Table of Contents

1. [What UVs and textures are](#1-what-uvs-and-textures-are)
2. [The math behind textures: pixels, texel density, and memory](#2-the-math-behind-textures-pixels-texel-density-and-memory)
3. [Texture coordinates in Blender](#3-texture-coordinates-in-blender)
4. [UV unwrapping step by step](#4-uv-unwrapping-step-by-step)
5. [Seams: where to cut and how to hide them](#5-seams-where-to-cut-and-how-to-hide-them)
6. [The UV Editor toolbox](#6-the-uv-editor-toolbox)
7. [Checking UV quality](#7-checking-uv-quality)
8. [Packing UVs and using space well](#8-packing-uvs-and-using-space-well)
9. [Special layouts: mirrored, tiled, trim sheets, atlases, UDIMs](#9-special-layouts-mirrored-tiled-trim-sheets-atlases-udims)
10. [Image texture basics and color spaces](#10-image-texture-basics-and-color-spaces)
11. [PBR textures explained](#11-pbr-textures-explained)
12. [Texture painting in Blender](#12-texture-painting-in-blender)
13. [Procedural textures and their limits](#13-procedural-textures-and-their-limits)
14. [Texture baking](#14-texture-baking)
15. [Normal maps, bump, and height](#15-normal-maps-bump-and-height)
16. [Stylized and hand-painted workflows](#16-stylized-and-hand-painted-workflows)
17. [Pixel-art and low-resolution textures](#17-pixel-art-and-low-resolution-textures)
18. [Weathering: rust, dirt, and edge wear](#18-weathering-rust-dirt-and-edge-wear)
19. [Optimization and game-ready textures](#19-optimization-and-game-ready-textures)
20. [Saving, packing, and exporting textures](#20-saving-packing-and-exporting-textures)
21. [Research methods: test your textures like a scientist](#21-research-methods-test-your-textures-like-a-scientist)
22. [Troubleshooting table](#22-troubleshooting-table)
23. [Shortcut cheat sheet](#23-shortcut-cheat-sheet)
24. [Practice roadmap tied to the 21 projects](#24-practice-roadmap-tied-to-the-21-projects)
25. [Reading and study list](#25-reading-and-study-list)

---

## 1. What UVs and textures are

A 3D model lives in 3D space (X, Y, Z). An image lives in 2D space. To put the image on the model, every point on the model's surface needs an address on the image. That address is the **UV coordinate**.

- **U** is the horizontal direction of the image (like X).
- **V** is the vertical direction (like Y).
- The letters U and V are used because X, Y, and Z are already taken by 3D space.

### The UV square

By default, the image occupies the square from **(0, 0)** at the bottom-left to **(1, 1)** at the top-right. This is called **0-to-1 UV space**. Each vertex of your mesh gets a position in this square.

### A helpful picture

Imagine a cardboard box. Cut along some edges and unfold it flat. The flat shape is the UV layout. Print a picture on the flat cardboard, fold it back, and the picture covers the box. **Seams** are the cuts you make when unfolding.

### Why UVs matter

| Without good UVs | With good UVs |
|---|---|
| Texture stretches or squeezes | Texture looks natural |
| Visible seams in odd places | Seams hidden or planned |
| Wasted texture space | Efficient use of pixels |
| Different parts look blurrier | Even sharpness |
| Painting is frustrating | Painting is easy |

### The texturing pipeline in one line

**Model > Seams > Unwrap > Check > Pack > Texture (paint, procedural, or bake) > Test > Export.**

---

## 2. The math behind textures: pixels, texel density, and memory

Knowing a few numbers saves you from guessing.

### Texel density

A **texel** is one pixel of a texture as it appears on a model. **Texel density** says how many texture pixels cover each meter of surface.

```
texel density (px/m) = texture size in pixels ÷ real-world size the texture covers (m)
```

Examples:

- A 2048 px texture covering a 2 m wall: 2048 ÷ 2 = **1024 px/m** (about 10 px per cm).
- A 1024 px texture covering a 0.1 m coin: 1024 ÷ 0.1 = **10,240 px/m** (very high).

**Rule:** objects in the same scene should have **similar texel density**, otherwise one object looks blurry and another looks razor sharp. A hero prop can have more; a distant building can have less.

### Common texture sizes

Sizes are usually powers of two because GPUs and game engines like them.

| Size | Pixels | Typical use |
|---|---|---|
| 256 | 65,536 | Tiny props, icons, UI |
| 512 | 262,144 | Small props, mobile |
| 1024 (1K) | 1,048,576 | Standard props |
| 2048 (2K) | 4,194,304 | Hero props, characters |
| 4096 (4K) | 16,777,216 | Hero characters, vehicles, close-ups |
| 8192 (8K) | 67,108,864 | Special cases, film |

Each step up in size multiplies the pixel count by **four**.

### Memory math (this matters a lot)

An uncompressed RGBA image with 8 bits per channel uses 4 bytes per pixel.

```
memory (bytes) = width × height × bytes per pixel
```

- 1024 × 1024 × 4 = about **4 MB**
- 2048 × 2048 × 4 = about **16 MB**
- 4096 × 4096 × 4 = about **64 MB**

Mipmaps (smaller copies used at a distance) add about one third more. A PBR material with 4 maps at 4K can use **hundreds of megabytes** uncompressed. GPU texture compression (such as BC1, BC5, and BC7 formats) can reduce this by 4 to 8 times, at some quality cost.

### How big should a texture be?

Match the texture to how big the object appears on screen.

```
needed resolution ≈ pixels the object covers on screen (at the final render size)
```

If a prop covers about 600 pixels of a 1920 pixel wide render, a 1024 texture is plenty. A 4096 texture would be wasted.

**Experiment:** render the same prop with 512, 1024, 2048, and 4096 textures at your final render size. Zoom to 100 percent and find the smallest size that looks identical. That is your budget for that kind of shot.

---

## 3. Texture coordinates in Blender

Blender can generate coordinates in several ways. In the Shader Editor, the **Texture Coordinate** node offers:

| Output | What it does | Best for |
|---|---|---|
| **UV** | Uses the mesh's UV map | Hand-painted, baked, and exact textures |
| **Generated** | Automatic coordinates from the object's bounding box (0 to 1) | Quick procedural textures |
| **Object** | Uses the object's own 3D position | Procedural textures that must not stretch |
| **Normal** | Uses surface direction | Effects based on direction |
| **Camera** | Position relative to the camera | Screen-style effects |
| **Window** | Screen position | Backgrounds, overlays |
| **Reflection** | Reflection direction | Fake environment effects |

### The Mapping node

Place a **Mapping** node after Texture Coordinate to move, rotate, and scale the texture without touching the UVs.

- **Location:** slides the texture.
- **Rotation:** rotates it.
- **Scale:** tiles it (a larger scale number means more repeats and smaller details).

### Box (triplanar) projection

In the **Image Texture** node, change **Projection** from Flat to **Box**. Blender projects the image from three directions and blends them. Use the **Blend** slider to smooth the transitions.

- Great for rocks, terrain, and objects where you do not want to unwrap.
- Works with **Object** coordinates.
- Blurrier for fine details and cannot be painted or baked as easily.

### When to use which

| Situation | Choice |
|---|---|
| Hand-painted character | UV |
| Tileable wall or floor | UV (or Object with Box) |
| Quick rock | Object + Box |
| Procedural noise on a plane | Generated or Object |
| Game-ready asset | UV |
| Texture that must follow deforming mesh | UV |

---

## 4. UV unwrapping step by step

### Setup

1. Select your object and enter **Edit Mode** (`Tab`).
2. Switch to the **UV Editing** workspace. The left side shows the 3D view and the right side shows the UV Editor.
3. Make sure the model has clean geometry, applied scale, and reasonable topology. Bad geometry makes bad UVs.

### The basic workflow

1. **Mark seams** on edges where the model should be cut (select edges, then `Ctrl + E > Mark Seam`).
2. Select all faces (`A`).
3. Press `U` and choose **Unwrap**.
4. Check the result in the UV Editor.
5. Adjust, pin, and relax as needed.
6. Pack the islands.

### Unwrap methods (press `U` in Edit Mode)

| Method | What it does | Best for |
|---|---|---|
| **Unwrap** (Angle Based or Conformal) | Follows your seams and flattens with low distortion | Almost everything, the main method |
| **Smart UV Project** | Automatically cuts by angle and flattens | Quick results, hard-surface props, bake-only UVs |
| **Cube Projection** | Projects from six sides | Simple boxy shapes |
| **Cylinder Projection** | Wraps around an axis | Bottles, cans, pillars |
| **Sphere Projection** | Wraps around a point | Balls, planets |
| **Project from View** | Projects from the current view | Quick decals and planar details |
| **Follow Active Quads** | Straightens a strip of quads to match one active face | Rails, tubes, boards, belts |
| **Lightmap Pack** | Packs every face as separate islands | Lightmaps for games |
| **Reset** | Resets each face to a unit square | Starting over |

### Angle Based vs Conformal

- **Angle Based:** keeps the angles of faces close to the original. Good general choice.
- **Conformal:** preserves shapes locally and can handle some organic surfaces cleanly.
- If one gives bad stretching, try the other. Test both and compare using a checker texture.

### Unwrap options

- **Fill Holes:** helps with open boundaries.
- **Correct Aspect:** corrects for non-square images.
- **Use Subdivision Surface:** unwraps as if subdivided (useful if your model uses a Subdivision modifier).
- **Margin:** the space between islands. Increase it for textures that will shrink in mipmaps.

### Working with multiple objects

- Select all objects and enter Edit Mode together (multi-object editing). Unwrap and pack them together on one shared layout.
- Use **UV Sync Selection** (a toggle in the UV Editor header) to select the same faces in both the 3D view and the UV Editor.

### Mirror modifiers and UVs

If you model half and use a **Mirror** modifier, the mirror shares one half of the UV layout and creates **overlapping** islands. This is great for saving texture space and for symmetric painted textures. For baking or unique details, use the modifier's **Mirror U** or **Mirror V** offset options to move the mirrored half to a different tile, or apply the modifier and unwrap the full mesh.

---

## 5. Seams: where to cut and how to hide them

Seams decide the quality of your UVs more than any other step.

### What a seam does

A seam tells Blender: "cut the mesh here before flattening". More seams mean less stretching but more visible breaks in the texture. Fewer seams mean fewer breaks but more stretching.

### Where to put seams

1. **Hidden places:** the underside, behind, inside edges, where the surface goes out of view.
2. **Sharp edges:** hard edges naturally hide a texture break (a box corner, panel line).
3. **Material changes:** places where the texture or paint already changes.
4. **Natural cuts:** where a real object would have stitching or joins (sleeves, shoe seams, pipe joints).
5. **Along length for tubes:** one seam running down the length of a cylinder, hidden at the back.

### Where to avoid seams

- Across the middle of a face or smooth visible surface.
- Through important details such as eyes, logos, or text.
- Across areas with strong lighting or reflections.

### Seam commands

| Action | How |
|---|---|
| Mark seam | Select edges, `Ctrl + E > Mark Seam` |
| Clear seam | `Ctrl + E > Clear Seam` |
| Select a seam loop | `Alt + click` an edge |
| Select seams | `Select > Select All by Trait` or use `Select Similar > Seam` (`Shift + G`) |
| Seam from islands | `UV > Seams from Islands` (in the UV Editor) |
| Mark seam from sharp edges | Select sharp edges, then mark seams |

### Seam placement by shape

| Shape | Seam recipe |
|---|---|
| Cube or crate | Cut along 7 of 12 edges for a clean cross layout, or unwrap each face separately |
| Cylinder (can, pillar) | One seam along the length, plus cut around the top and bottom caps |
| Sphere | One seam from pole to pole, like a globe's meridian |
| Character head | Behind the ear and around the neck, down the back of the head |
| Shoe | Along the sole edge and the back centerline |
| Bottle | Cut the neck, body, and base into islands; hide the body seam behind the label |

### Experiment: seam placement test

1. Take a sphere. Place the seam at the front, then at the back.
2. Apply a checker texture and a text-based texture.
3. Compare. The only difference is where you can see the break. This shows why seam placement is a visual design decision.

### Hiding seams in texturing

- **Paint across seams** using 3D projection painting, then check results.
- **Texture bleed:** extend colors beyond the island edge (margin) so mipmaps and filtering do not show a line.
- **Use matching details** on both sides of the seam, or let the seam sit in a panel line.
- **Use Box/Object projection** for tileable materials like rock so seams vanish.

---

## 6. The UV Editor toolbox

### Selection

| Action | How |
|---|---|
| Select all | `A` |
| Select island under the cursor | `L` (or `Ctrl + L` for linked) |
| Box select | `B` or drag |
| Switch select mode | `1`, `2`, `3` (vertex, edge, face) in the UV Editor |
| UV Sync Selection | Toggle in the header |

### Transform tools

`G` (move), `R` (rotate), `S` (scale), exactly like the 3D view. Use `Shift` for precision and `Ctrl` for snapping.

### Pin tools

- **Pin (`P`):** locks selected UV vertices so they do not move during unwrapping.
- **Unpin (`Alt + P`).**
- Pin a few vertices, then run **Unwrap** again to straighten the rest around them. Very useful for controlling stretching.

### Cleanup tools (UV menu)

| Tool | What it does |
|---|---|
| **Minimize Stretch** | Relaxes UVs to reduce stretching (run it for a few iterations) |
| **Average Islands Scale** | Makes all islands equal in texel density |
| **Pack Islands** | Arranges islands efficiently inside the UV square |
| **Straighten / Align** | Straightens or lines up selected edges |
| **Stitch / Weld** | Joins islands or matching vertices together |
| **Rip** | Cuts the UVs apart (`V`) |
| **Snap to pixels** | Aligns UVs to the pixel grid (important for pixel art) |
| **Rotate / Flip** | Orient islands |
| **Seams from Islands** | Creates seams from current UV islands |
| **Copy / Paste UV** | Move UVs between objects with identical topology |

### Useful options and overlays

- **Display Stretch:** colors the UVs by stretching (blue is fine, red is heavily stretched).
- **Show Overlap:** highlights overlapping UVs.
- **Grid overlay:** gives a reference for placing islands.
- **Show Modified Edges:** displays edges from modifiers.
- **UV Smooth and Fill options:** change how islands display.

---

## 7. Checking UV quality

Never trust a UV layout without testing it.

### Step 1: Use a test grid

In the Image Editor, **Image > New** and choose **UV Grid** or **Color Grid** as the generated type. Assign it to the model in a material (Image Texture node, UV coordinates).

What to look for:

- **Squares should look square** on the model, not stretched into rectangles or diamonds.
- **Squares should be similar in size** across the model (even texel density).
- **Lines should flow continuously** across surfaces where they should.
- **Text or numbers should read the right way round** and not mirrored (unless a mirrored design is planned).

### Step 2: Check stretch with the overlay

Turn on **Display Stretch** in the UV Editor overlays. Mostly blue is good. Green, yellow, and red indicate stretching to fix.

### Step 3: Check overlap

Overlapping UVs mean two parts share the same pixels. This is good for tiling or mirrored areas but **wrong** for unique painting and baking. Use the overlap overlay.

### Step 4: Check texel density

Compare checker square sizes between objects and between parts of one object. Faces and hands, for example, often need *higher* density than the back of a leg.

### Step 5: Check seams from every angle

Orbit around the model with the checker texture on. Note seams in highly visible places.

### UV quality checklist

- [ ] No heavy stretching.
- [ ] Even texel density (or intentionally varied).
- [ ] No unwanted overlap.
- [ ] All islands inside the 0-to-1 square (unless using UDIMs or tiling).
- [ ] Enough margin between islands.
- [ ] Straight edges are straight (important for hard-surface and tiling).
- [ ] Islands rotated sensibly (text and wood grain run the right direction).
- [ ] Seams placed in hidden locations.
- [ ] Mirrored parts are intentional.

---

## 8. Packing UVs and using space well

**Packing** means fitting all islands into the UV square so little space is wasted.

### Basic packing steps

1. Select all UVs.
2. Run **Average Islands Scale** (unless you want different densities).
3. Run **Pack Islands** (UV menu). Adjust **Margin** and options such as rotation and scale.
4. Check how much of the square is covered. Aim for efficient use, usually 70 to 90 percent coverage for complex objects.

### Margin (padding) rules

Mipmaps and filtering blend nearby pixels. If islands are too close, colors **bleed** from one island to another and create visible lines.

A common guideline: leave a margin of **at least 4 pixels at the final resolution**, and **8 to 16 pixels** if the texture will be mipmapped heavily or baked at 2K to 4K. Margin in UV units is `pixels ÷ texture size`. For 8 pixels on a 2048 texture: 8 ÷ 2048 = about 0.004.

### Giving important areas more space

Scale up islands that need detail (face, logo, hands) and scale down islands that are hidden or plain. This is **variable texel density** and is common in professional work. Keep the difference reasonable (for example, 2 to 4 times, not 20 times).

### Pack tips

- Keep **straight islands aligned to the grid** to avoid blurry edges.
- Rotate islands in steps of 90 degrees when textures have directional detail such as wood grain or text.
- Group related islands (all the metal parts) together to simplify painting and masking.
- Leave room for later changes if the design might still evolve.

### The packing experiment

Pack the same model three ways: a default pack, a tuned manual pack, and a pack with a larger margin. Bake the same texture to each. Compare sharpness and bleeding at a distance. Write down the winning combination.

---

## 9. Special layouts: mirrored, tiled, trim sheets, atlases, UDIMs

### Mirrored layouts

- Stack matching left and right islands on top of each other.
- Saves up to half of the texture space.
- Do **not** use for text, unique damage, or asymmetric details unless you offset the mirrored half.
- Normal maps with mirrored UVs must be handled carefully; mirrored tangent space usually works correctly in Blender, but test in your target engine.

### Tileable textures

A **tileable (seamless) texture** repeats without visible edges.

- UV island fills 0 to 1 and repeats using Repeat extension in the Image Texture node.
- Use **Mapping** scale to repeat (for example 4×4).
- Tiling shows repetition. Break it using **noise-driven variation**, multiple scales, and decals (dirt, stains).

**Tiling test:** put a checker tile of 8×8 on a plane. If the details line up across tile edges, the layout is correct. Then, view your real texture at large scale to hunt for obvious repeating patterns.

### Trim sheets

A **trim sheet** is one texture containing many strips of reusable detail (metal edges, panel lines, rivets, wood trim). You unwrap parts of a model so their UVs sit on the right strips.

- Great for architecture, modular kits, sci-fi corridors, and hard-surface props.
- Saves texture memory because many objects share one texture.
- Needs careful planning of strip widths (often powers of two) and consistent texel density.

### Texture atlases

An **atlas** combines the textures of many objects into a single image.

- Fewer materials means fewer draw calls, which is faster in games.
- Each object's UVs occupy a different area of the same atlas.
- Used for props, foliage, UI, and stylized scenes.

### UDIM tiles

**UDIM** uses many UV tiles, each with its own texture. Great for film-quality characters.

| UDIM number | Tile location |
|---|---|
| 1001 | U 0 to 1, V 0 to 1 (the default tile) |
| 1002 | U 1 to 2, V 0 to 1 |
| 1003 | U 2 to 3, V 0 to 1 |
| 1011 | U 0 to 1, V 1 to 2 |
| 1012 | U 1 to 2, V 1 to 2 |

The pattern: tile number = 1001 + U tile + 10 × V tile. Move islands into different tiles to give each its own texture. Blender supports UDIM image sets (named like `skin.1001.png`, `skin.1002.png`).

- Use for heads, hands, and bodies that need very high detail.
- In the Image Texture node, set the source to **UDIM Tiles**.
- Remember: more tiles means more memory.

---

## 10. Image texture basics and color spaces

### The Image Texture node

| Setting | Meaning |
|---|---|
| **Interpolation** | **Linear** (smooth), **Closest** (crisp pixels, for pixel art), **Cubic** (smoother) |
| **Projection** | Flat (UV) or Box (triplanar) |
| **Extension** | **Repeat**, **Extend** (stretches edge pixels), **Clip**, **Mirror** |
| **Color Space** | How Blender interprets the pixel values |
| **Alpha** | Straight, Premultiplied, Channel Packed, or None |

### The most important rule: color space

Images store numbers. Some numbers are *colors* and some are *data*.

| Texture type | Color space |
|---|---|
| Base color (albedo), emission color | **sRGB** |
| Roughness, metallic, ambient occlusion, height, opacity masks | **Non-Color** |
| Normal map | **Non-Color** |
| HDRI or EXR lighting | **Linear** or the file's own space |

If you set a roughness map to sRGB, Blender converts its values as if they were colors and your material looks wrong (usually too shiny or too dull). This is one of the most common beginner mistakes.

**Experiment:** load a roughness map twice, once as sRGB and once as Non-Color. Compare the shine. Only one is correct.

### Image file formats

| Format | Good for | Notes |
|---|---|---|
| **PNG** | Most textures | Lossless, supports 8 and 16 bit and alpha |
| **JPEG** | Photos, web, quick tests | Lossy, no alpha, avoid for data maps |
| **TGA** | Games | Lossless, alpha, simple |
| **EXR** | Height, displacement, HDR data | Floating-point, large |
| **TIFF** | Archival, 16-bit | Large |
| **WebP** | Small web files | Check engine support |

---

## 11. PBR textures explained

**PBR** (Physically Based Rendering) describes materials using properties that behave consistently under different lighting. Most modern engines and Blender's Principled BSDF use this approach.

### The main maps

| Map | What it stores | Color space | Notes |
|---|---|---|---|
| **Base Color (Albedo)** | The color of the surface, without lighting or shadow | sRGB | No baked shadows or highlights |
| **Roughness** | How blurry reflections are (0 = mirror, 1 = matte) | Non-Color | Biggest source of realism |
| **Metallic** | 0 for non-metal, 1 for metal | Non-Color | Mostly black or white, few gray values |
| **Normal** | Fine surface direction for small details | Non-Color | Fakes bumps without extra geometry |
| **Height / Displacement** | Surface height | Non-Color | Can really move geometry |
| **Ambient Occlusion (AO)** | Contact shadowing | Non-Color | Often used as a multiplier in game engines |
| **Emission** | Self-lit areas | sRGB | |
| **Opacity (Alpha)** | Transparency | Non-Color | |
| **Subsurface / Transmission masks** | Skin, wax, glass areas | Non-Color | Optional |

### Principled BSDF in Blender

Connect maps like this:

- Base Color map to **Base Color**.
- Roughness map to **Roughness**.
- Metallic map to **Metallic**.
- Normal map through a **Normal Map** node to **Normal**.
- Height map through a **Displacement** or **Bump** node.

### Realistic values (guidelines to test, not strict laws)

- **Base color:** avoid pure black and pure white. Very dark materials such as charcoal are around sRGB 30 to 50, and very bright materials such as fresh snow are around sRGB 230 to 245. Pure values break energy balance and look fake.
- **Metals:** very bright, colored base color (for example gold is yellow-orange), metallic = 1.
- **Non-metals (dielectrics):** metallic = 0, and reflections come from the IOR and roughness.
- **Metallic map:** mostly 0 or 1. Gray values should only appear on thin transitions such as dust over metal.
- **Roughness:** almost nothing is perfectly smooth (0) or perfectly rough (1). Use variation: fingerprints, scratches, wear.

### Why roughness variation matters

If you could use only one trick to make a texture more real, it would be this: **vary the roughness**. Real surfaces have smudges, wear patterns, and uneven polish. A uniform roughness looks like plastic.

### The metal/rust example

Rust is not metal. So where rust sits, **metallic = 0**, with orange-brown albedo and high roughness. The clean steel next to it has **metallic = 1**, grayish albedo, low roughness. The mask between them decides all three maps. This is why PBR textures are driven by **masks**.

---

## 12. Texture painting in Blender

### Setting up

1. Make sure the object is unwrapped.
2. Switch to the **Texture Paint** workspace (or Texture Paint mode).
3. In the tool settings, click the **Texture Slots** panel and **+** to add a **Base Color** paint slot. Choose a size (start with 1024 or 2048) and a starting color.
4. Blender creates an image and connects it to your material for you.

**Very important: images are not saved automatically.** Save every painted image: in the Image Editor, **Image > Save All Images** (or `Alt + S` on a selected image). If you close Blender without saving, the paint is lost. You can also pack images into the .blend file.

### Brushes and tools

| Tool | Use |
|---|---|
| **Draw** | Normal painting |
| **Soften** | Blurs paint |
| **Smear** | Pushes paint |
| **Clone** | Copies from one place to another |
| **Fill** | Floods color or gradients |
| **Mask** | Paints a mask for the stencil or brush |

### Brush settings

- **Radius (`F`)** and **Strength (`Shift + F`)** change brush size and opacity.
- **Blend mode:** Mix, Multiply, Overlay, Add, and others, just like in 2D paint software.
- **Falloff curve:** soft or hard edges.
- **Texture and Stencil:** paint with an image pattern or project an image onto the model.
- **Symmetry:** paint on both sides using X mirroring.
- **Sample color (`S`):** pick a color from the model.
- **Swap colors (`X`).**

### Projection painting tips

- Blender paints by projecting the brush from the view onto the surface. Paint from the direction that faces the surface for the cleanest results.
- Use **Occlusion** and **Backface culling** options to avoid painting through the model.
- Use **Stencil Textures** to put a logo or image on the model cleanly.
- **Margin / Bleed** in the paint settings extends color slightly past seams, hiding seam lines.

### Painting multiple channels

Add more paint slots (**Roughness**, **Metallic**, **Normal**) and paint each one. For roughness, paint in grayscale where white is rough and black is glossy.

### Layered workflow (use Mix nodes)

Blender has no built-in layer stack in the paint mode, so use nodes:

- One image for the base color, one for dirt, one for edge wear, combined with **Mix Color** nodes.
- Use masks to blend.
- This keeps changes reversible and flexible.

### Painting in the Image Editor (2D)

Switch the Image Editor to **Paint** mode and paint directly on the UV layout. This is better for precise lines, text, and tileable textures. Use the UV outline as a guide.

### Texture painting checklist

- [ ] Images created at the right size and bit depth.
- [ ] Color spaces set correctly.
- [ ] Margins painted past seams.
- [ ] All images saved or packed.
- [ ] Test the object under different lighting.

---

## 13. Procedural textures and their limits

A **procedural texture** is generated by math instead of by an image. It has infinite resolution, uses almost no memory, and can be adjusted easily.

### Core nodes

| Node | Creates |
|---|---|
| **Noise Texture** | Cloud-like patterns, dirt, bumps (Musgrave features are included in newer versions) |
| **Voronoi Texture** | Cells, cracks, scales, stones |
| **Wave Texture** | Wood grain, stripes, marble |
| **Brick Texture** | Bricks and tiles |
| **Checker / Gradient / Magic** | Patterns and masks |
| **Color Ramp** | Turns values into colors or sharpens masks |
| **Map Range / Math / Curves** | Shapes the pattern |
| **Bump / Displacement** | Turns a pattern into surface detail |
| **Mix / MixRGB** | Combines patterns |
| **Bevel / Geometry (Pointiness) / Ambient Occlusion** | Create wear masks based on shape |

### A recipe: simple procedural wood

1. **Wave Texture** (Bands) with Object coordinates.
2. Add **Noise Texture** to distort it (connect to the wave's Distortion or add to the vector).
3. Use a **Color Ramp** to turn the pattern into two brown colors.
4. Use the same pattern, remapped, for roughness.
5. Use **Bump** from the pattern for subtle grain.

### Advantages and limits

| Advantage | Limit |
|---|---|
| No seams or stretching | Harder to export to game engines |
| Infinite resolution | Can be slow to render |
| Easy to tweak | Hard to control exact art direction |
| Tiny file size | Different engines handle nodes differently |

### The bridge: bake your procedurals

You can build with procedural nodes, then **bake** them into image textures for use in games or other software (see section 14). This gives you procedural flexibility and portable results.

---

## 14. Texture baking

**Baking** converts something calculated (lighting, procedural patterns, high-poly detail) into an image texture.

### Why bake?

- Transfer detail from a high-poly model to a low-poly model (normal maps).
- Convert procedural materials into image textures for game engines.
- Store ambient occlusion, curvature, or lighting for speed.
- Create lightmaps and shadow textures.
- Combine many materials into one atlas.

### Important facts

- Baking works in **Cycles** (switch the render engine to Cycles).
- The object needs a **UV map** with **no overlapping islands** (unless you intentionally want shared results).
- The material needs an **Image Texture node** with a blank image created for the bake result. That node must be **selected (active)** in the node tree, but does not need to be connected.

### Bake setup, step by step

1. Select the object and make sure it has a good UV layout.
2. Create a new image (**Image > New**). For normal and data maps, use **32-bit float** if you see banding. Turn off Alpha unless needed.
3. In the material, add an **Image Texture** node, load that image, and **click on it to make it active**.
4. Go to **Render Properties > Bake** and choose the **Bake Type**.
5. Set the options (see below).
6. Click **Bake**. Wait. Save the image.

### Bake types

| Bake type | Gives you | Notes |
|---|---|---|
| **Combined** | Everything in the final look | Includes lighting |
| **Diffuse** | Color (turn off Direct and Indirect for pure base color) | Useful for flattening materials |
| **Glossy / Transmission** | Reflection data | Advanced |
| **Normal** | Normal map | Needs high to low setup |
| **Roughness** | Roughness values | Good for exporting procedurals |
| **Emit** | Emission | |
| **Ambient Occlusion** | Contact shadows | Needs an image set to Non-Color |
| **Shadow** | Shadow mask | |
| **UV** | UV coordinates | Utility |
| **Environment** | World lighting | |

### Baking from high-poly to low-poly (normal map workflow)

1. Prepare a **high-poly** model (sculpt or detailed mesh) and a **low-poly** model with clean UVs.
2. Place them in the same position (the low-poly should enclose or match the high-poly closely).
3. Select the **high-poly first**, then the **low-poly** (so the low-poly is active).
4. In Bake settings, enable **Selected to Active**.
5. Choose **Normal** (Space: **Tangent**).
6. Set **Extrusion** (a small distance such as 0.01 to 0.05 m, depending on scale) and **Max Ray Distance**. They decide how far rays search for the high-poly surface.
7. Optional: use a **Cage** object for precise control.
8. Set **Margin** (padding) to something like 8 to 16 px and **Margin Type** to **Extend**.
9. Bake into a Non-Color image and save it.

### Common bake problems

| Problem | Cause | Fix |
|---|---|---|
| Black result | No active image node or wrong setup | Select the Image Texture node |
| Skewed or spiky normals | Extrusion too small or too large | Adjust Extrusion and Max Ray Distance, use a cage |
| Seam lines | Small margin or mismatched smoothing | Increase Margin, shade smooth the low-poly |
| Wrong colors | Wrong color space | Normal and data maps must be Non-Color |
| Waves or artifacts on flat areas | Low-poly shading or triangulation | Use smooth shading, consistent triangulation |
| Overlapping errors | Overlapping UVs | Separate overlapping islands |
| Noise in AO bake | Too few samples | Increase samples, then denoise or bake at higher resolution |

### Bake settings that matter

- **Samples:** more reduces noise in AO and lighting bakes.
- **Margin:** protects against bleeding at island edges.
- **Clear Image:** keep on for fresh bakes. Turn off to accumulate.
- **Bake from multires:** for sculpts using the Multiresolution modifier, there is a separate bake option.

### Bake test experiment

Bake the same normal map with three extrusion values (too small, just right, too large). Compare them on the low-poly in a rendered view with a strong side light. You will see exactly what each setting does.

### Batch baking and packing

If many objects share an atlas, bake each into its own area of the same image (use the same UV map and the same target image). Always keep a copy of the original materials.

---

## 15. Normal maps, bump, and height

These all fake or create surface detail. They differ in how they work.

| Technique | How it works | Cost | Silhouette changes? |
|---|---|---|---|
| **Bump map** | Uses a grayscale height to tilt lighting | Cheap | No |
| **Normal map** | Stores surface direction in RGB | Cheap | No |
| **Displacement** | Really moves geometry | Expensive | Yes |
| **Real modeling** | Actual geometry | Most expensive | Yes |

### Normal map basics

- The typical blue-purple color. Flat areas are (0.5, 0.5, 1.0), which is that purple-blue.
- Always set the image to **Non-Color**.
- Use the **Normal Map** node (**Tangent Space** for most uses), connect it to the Normal input.
- **Strength** controls how strong the effect is.

### OpenGL vs DirectX normal maps

The two conventions differ in the **green channel direction**. Blender uses **OpenGL** (Y up). Some game engines use DirectX (Y down). If lighting on your bumps looks inverted (bumps look like dents), **flip the green channel** (use a **Separate Color**, invert G, **Combine Color**), or export in the correct format.

### Bump vs Normal in practice

- Use **Bump** for procedural details (noise, scratches, fabric) because you can generate them live.
- Use **Normal maps** for baked high-poly details and for export to other software.
- Combine both: a baked normal map for the large details and a bump node for micro details.

### Height and displacement

- **Displacement in Cycles:** set the material's displacement method to **Displacement Only** or **Displacement and Bump**, and use adaptive subdivision (experimental option, depending on version) for efficiency.
- Needs enough geometry to show detail.
- **Height maps** are best stored as 16-bit or 32-bit images to avoid stair-step artifacts.

### Normal map quality tips

- Avoid sharp, noisy normal maps at low resolution. They create shimmering when the camera moves.
- Bake with **smooth shading** and a matching low-poly mesh.
- For hard-surface props, **bevel** edges (the high-poly edges should be rounded) so the normal map has soft transitions that catch light well.

---

## 16. Stylized and hand-painted workflows

Stylized textures rely on *painting decisions*, not photorealism. They are common in games like Fortnite, WoW, and Zelda-style art.

### Principles of hand-painted textures

1. **Value first:** the pattern of light and dark must read clearly in grayscale. Check by desaturating.
2. **Simple shapes:** big, clear forms, little noise.
3. **Hue shifting:** shadows shift toward cool or saturated hues, highlights shift warm, instead of simply darkening or lightening a color.
4. **Painted light:** bake gentle highlights and shadows into the albedo (on purpose) for stylized looks.
5. **Edge highlights:** a thin light line along edges creates a "bevel" feel.
6. **Limited palette:** 5 to 8 main colors for an object keeps it unified.

### Hand-painted workflow

1. **Block in base colors** on the UV or in 3D.
2. **Add shadow shapes** with a darker, hue-shifted color.
3. **Add highlights** with a lighter, warmer color.
4. **Add texture details**: wood grain, stone cracks, cloth folds as simple strokes.
5. **Add edge highlights** and a few accents.
6. **Squint test:** blur your eyes or reduce the image size. The main shapes should still read.

### Gradients and light baking

- Use **vertex color** or a baked **AO** map multiplied into the albedo for soft contact shadows.
- A simple **gradient** from dark at the bottom to light at the top helps characters and props feel grounded.

### Stylized shading

Pair painted textures with a **toon shader** (Shader to RGB plus Color Ramp in Eevee) or leave the material simple and let the paint do the work.

### Paint-over texture trick

Bake a clean AO or curvature map, put it as a layer in your 2D paint software or Blender's Image Editor, and paint over it. The baked information helps you place shadows and edges accurately.

---

## 17. Pixel-art and low-resolution textures

Pixel-art textures keep a chunky, retro look.

### Setup rules

1. **Interpolation: Closest** in the Image Texture node so pixels stay sharp.
2. Use a **small texture** (for example 16×16, 32×32, 64×64).
3. Keep **texel density constant** across the model, so every pixel looks the same size.
4. Align UV islands to the **pixel grid** (use **Snap to Pixels** in the UV Editor).
5. Turn off texture filtering and mipmaps in game engines (Point or Nearest filtering).
6. Use **Standard** view transform, not a filmic one, so colors stay exact.

### Painting pixel art

- Use the **Pencil** brush with hard edges and no anti-aliasing, or paint in dedicated pixel-art software (Aseprite, Pixelorama, or free alternatives).
- Use a **limited palette**: 8 to 32 colors.
- Use **dithering** (checker patterns) for gradients instead of blends.

### Pixel texel density

If a 16-pixel texture covers a 1 m wide face, the density is **16 px/m**. For a character that is 2 m tall, keep all body parts at the same px/m for a unified look.

### Pixel-art checklist

- [ ] Closest interpolation.
- [ ] Islands snapped to the pixel grid.
- [ ] Consistent texel density.
- [ ] Palette limited.
- [ ] Rendered with exact color management.

---

## 18. Weathering: rust, dirt, and edge wear

Realism comes from imperfection. Wear patterns tell a story about how an object was used.

### Common wear types

| Wear | Where it appears | How to make a mask |
|---|---|---|
| **Edge wear** | On sharp edges where paint chips | **Bevel** node, **Pointiness** (Geometry node), or baked curvature |
| **Dirt in crevices** | In cracks and corners | **Ambient Occlusion** node or baked AO |
| **Dust** | On top-facing surfaces | **Normal** or Geometry node (Z direction) |
| **Rust** | On exposed metal, near moisture | Noise combined with edge or AO masks |
| **Scratches** | On exposed surfaces, in direction of use | Noise stretched in one direction, or painted |
| **Fingerprints and smudges** | Where hands touch | Painted or image-based roughness variation |
| **Drips and streaks** | Beneath edges and over surfaces | Stretched noise or painted gradients |
| **Sun fade** | On exposed top surfaces | Gradient masks |

### The mask-based weathering recipe

1. Build a **clean base material** (albedo, roughness, metallic).
2. Create masks (edge, AO, noise).
3. Combine masks with **Math** (Multiply) and **Color Ramp** to control hardness.
4. Use masks to mix in the weathered version of each property: rusty albedo, rough roughness, zero metallic, plus bump.
5. Add small variation in every property so no area is perfectly uniform.

### Layer order (real-world logic)

1. Raw material (metal).
2. Primer and paint.
3. Dirt and grime.
4. Dust.
5. Scratches and chips cut through the layers above.

Build in the order that would make physical sense. Chips expose the *layer underneath*, so edge wear should reveal primer or bare metal, not just a lighter color.

### Weathering tips

- Do not wear everything evenly. Concentrate on **high-touch** and **high-impact** areas.
- Wear should have a **cause**: handles are polished, corners are chipped, undersides are dirty.
- Add **large, medium, and small** variations (three noise scales).
- Bake the weathering to an image if you need a game-ready result.

---

## 19. Optimization and game-ready textures

### Budgets

Always decide your texture budget before you start:

- How many materials per object?
- Which resolution per object?
- Which maps?
- How much memory for the whole scene?

### Optimization techniques

| Technique | What it does |
|---|---|
| **Texture atlas** | Fewer materials, fewer draw calls |
| **Trim sheets** | Share one texture among many objects |
| **Tiling textures** | Cover large areas with small images |
| **Channel packing** | Store three grayscale maps in one RGB image |
| **Lower resolution for small or distant objects** | Save memory |
| **Shared materials** | One material on many objects |
| **Texture compression (BC/ASTC)** | Reduces GPU memory |
| **Mipmaps** | Smaller copies for distance, reduce shimmering |
| **Removing hidden faces and unused UV space** | Wasted pixels |

### Channel packing (ORM)

Many engines expect one image containing:

- **R:** Ambient Occlusion
- **G:** Roughness
- **B:** Metallic

This is often called **ORM** (Occlusion, Roughness, Metallic) and matches the glTF standard layout. In Blender, use **Separate Color** and **Combine Color** nodes (or bake and combine in an image editor).

One 2K ORM texture replaces three separate 2K textures and saves memory and loads.

### Mipmaps and distance

As an object gets farther, the GPU uses smaller versions of the texture. Without enough margin between UV islands, colors from one island blend into others at small mip levels. That is why margins matter (see section 8).

### Material count

Every unique material on an object is usually a separate draw call. A character with 10 materials is slower than one with 2. Combine materials through atlases whenever you can.

### Game-ready checklist

- [ ] UVs have no overlap (unless intentional) and are packed with margin.
- [ ] Texel density matches the target.
- [ ] Textures in a power-of-two size.
- [ ] Maps named consistently (`Prop_BaseColor`, `Prop_Normal`, `Prop_ORM`).
- [ ] Normal map format (OpenGL or DirectX) matches the engine.
- [ ] sRGB and linear flags set correctly in the engine.
- [ ] Materials combined where reasonable.
- [ ] No unused maps or channels.
- [ ] Tested in the target engine.

---

## 20. Saving, packing, and exporting textures

### Saving images

- Painted or baked images exist only in memory until you **save** them.
- In the Image Editor: **Image > Save As** to a texture folder. Use clear names.
- **Image > Save All Images** to save everything modified.
- Use consistent folders such as `textures/`, `bakes/`, and `source/`.

### Packing into the .blend

**File > External Data > Pack Resources** embeds images inside the .blend file. This makes the file portable but larger. Packed images can be unpacked later.

### Relative paths

Use **File > External Data > Make Paths Relative** so textures still load when the project folder moves.

### Finding missing textures

If textures appear pink, Blender cannot find the file. Use **File > External Data > Find Missing Files** or relink in the Image Texture node.

### Exporting to other software

| Target | Notes |
|---|---|
| **glTF / GLB** | Exports PBR materials well. Use the Principled BSDF with image textures only. Optionally pack textures inside GLB. |
| **FBX** | Set **Path Mode** to **Copy** and enable **Embed Textures** to include images. Material support is limited. |
| **USD** | Supports materials and textures for pipelines. |
| **Unity / Unreal** | Export textures separately and rebuild materials, or use packed maps like ORM. Check the engine's normal map convention. |

### Exporting baked textures

- Bake, save, and then **replace procedural nodes** with image texture nodes if exporting. Exporters read image textures, not procedural nodes.
- Check the exported file in the target viewer.

### File naming convention (example)

```
AssetName_Material_BaseColor_2k.png
AssetName_Material_Normal_2k.png
AssetName_Material_ORM_2k.png
AssetName_Material_Emissive_1k.png
```

Clear naming prevents mistakes with hundreds of textures.

---

## 21. Research methods: test your textures like a scientist

Turn texturing into measurable experiments.

### Method 1: The checker test

Always apply a UV grid or color grid before real textures. Record stretch, density, and orientation problems and fix them before painting.

### Method 2: Texel density measurement

Pick a known object, measure real-world size in meters, and compute:

```
texel density = (island width in UV units × texture pixels) ÷ real width in meters
```

Compare across objects. Create a target (for example 1024 px/m for props) and write down which assets break it.

### Method 3: Resolution A/B test

Render at final size using textures at 512, 1K, 2K, and 4K. Compare side by side at 100 percent zoom. Use the **Difference** blend (in the compositor) to find where details actually change. Choose the smallest resolution that makes no visible difference.

### Method 4: Color space test

Plug a roughness map in as sRGB and as Non-Color. Compare highlights. Record what changes. This builds intuition about data vs color.

### Method 5: Bake parameter sweeps

Change one value at a time (extrusion, max ray distance, margin, samples) and bake. Save each result with the setting in the name (`normal_ext002.png`, `normal_ext010.png`). Compare. Keep a table of the best settings per asset type.

### Method 6: Procedural vs baked comparison

Render a procedural material and its baked version under identical lighting. Use a **Difference** node. A black image means a perfect bake. Anything bright shows what was lost (often fine detail, or view-dependent effects).

### Method 7: Lighting robustness test

Preview your material in at least three lighting setups: a bright sun, a soft overcast HDRI, and a dark room with a single lamp. A good PBR texture looks believable in all of them. If it only looks good in one, it may have baked-in lighting or wrong values.

### Method 8: Real-world reference measurement

- Photograph real materials in even light (overcast day or shade).
- Compare their brightness and color to your albedo using scopes or the color picker.
- Look at **how roughness varies** across real surfaces (edges are polished, flat areas are dull, recesses are dirty).
- Use free scanned material libraries (such as ambientCG and Poly Haven, whose assets are CC0, check their current licenses) as a *benchmark* of what real albedo, roughness, and normal values look like.

### Method 9: Memory budget log

Record for every asset:

| Asset | Maps | Resolution | Estimated memory | Time to bake |
|---|---|---|---|---|

Compare actual memory use with your budget. Practice cutting 50 percent of the memory with minimal visible loss.

### Method 10: Seam visibility test

Render the model at 3 angles with and without textures that stress seams (bold stripes, noise). Count visible seams. Move seams, repeat, and keep the layout with the fewest visible breaks.

### Method 11: Mipmap and distance test

Render the object at 1, 5, and 20 meters from the camera. Look for bleeding at island edges and shimmering on normal maps. Adjust margins and normal strength.

### Method 12: Keep a material library

Save good materials and node groups (rust, painted metal, wood, fabric, edge wear) in a library .blend file with the Asset Browser. Each project adds to your toolkit.

### Starting values to test (not rules)

| Setting | Starting idea | Adjust by testing |
|---|---|---|
| UV margin | 4 to 8 px (16 for heavy mipmapping or 4K bakes) | Bleeding at distance |
| Bake margin | 8 to 16 px, Extend | Seam lines |
| Prop texel density | about 512 to 1024 px/m | Scene needs |
| Hero or close-up texel density | 2048 px/m or higher | Camera closeness |
| Normal map extrusion | small fraction of the object's size | Spikes or missing details |
| AO bake samples | 64 to 256 | Noise |
| Edge wear mask width | a few millimeters (real scale) | Looks like chips, not paint stripes |
| Roughness variation | a few tenths of range | Obvious smudges or plastic look |

---

## 22. Troubleshooting table

| Problem | Likely cause | Fix |
|---|---|---|
| Texture looks stretched | Bad seams or unwrap | Add seams, use Minimize Stretch, Pin, rerun unwrap |
| Texture mirrored or upside down | Mirrored UVs or flipped island | Flip island, check text direction |
| Pink material | Missing image file | Find Missing Files, relink |
| Painted texture disappears | Image not saved | Save All Images, or pack |
| Material looks too shiny or too matte | Roughness set as sRGB | Set Non-Color |
| Normal map looks inverted | OpenGL vs DirectX mismatch | Flip the green channel |
| Seam line visible across the surface | Small margin, mismatched shading, or paint not extended | Increase margin, paint across seam, shade smooth |
| Bake is black | No active image node, wrong engine | Use Cycles, select the Image Texture node |
| Bake has spikes or holes | Bad extrusion or cage | Adjust extrusion, ray distance, use a cage |
| Blurry details | Low texel density or wrong filtering | Increase resolution or scale the UV island |
| Shimmering in animation | High-frequency normal map or no mipmaps | Soften map, enable filtering, enable mipmaps in engine |
| Banding in gradients or height | 8-bit image | Use 16-bit or 32-bit float |
| Exported model has no textures | Procedural nodes or wrong path mode | Bake to images, embed textures |
| Color looks washed out | View transform or wrong color space | Check View Transform and image color space |
| Tiling is obvious | Repeating pattern | Add variation, use multiple scales, break with decals |
| Texture changes size after scaling object | Scale not applied | Apply scale (`Ctrl + A`) |
| Overlapping UVs cause baking errors | Mirrored or stacked islands | Offset or separate the islands |
| UVs outside 0-to-1 repeat unexpectedly | Extension set to Repeat | Move islands inside, or set extension intentionally |

---

## 23. Shortcut cheat sheet

### 3D view (Edit Mode)

| Action | Key |
|---|---|
| Unwrap menu | `U` |
| Mark / clear seam | `Ctrl + E`, then choose |
| Select edge loop | `Alt + click` |
| Select linked | `L` / `Ctrl + L` |
| Select similar | `Shift + G` |
| Toggle X-Ray | `Alt + Z` |
| Maximize area | `Ctrl + Space` |

### UV Editor

| Action | Key |
|---|---|
| Select all | `A` |
| Move / Rotate / Scale | `G` / `R` / `S` |
| Pin / Unpin | `P` / `Alt + P` |
| Select linked island | `L` |
| Rip | `V` |
| Weld or Align menu | `W` (check the UV menu in your version) |
| Frame selected | `Numpad .` |
| Pack and Minimize Stretch | UV menu |

### Texture paint

| Action | Key |
|---|---|
| Brush radius | `F` |
| Brush strength | `Shift + F` |
| Rotate brush texture | `Ctrl + F` |
| Sample color | `S` |
| Swap colors | `X` |
| Save image | `Alt + S` (in the Image Editor) |
| Toggle X-Ray | `Alt + Z` |

### Shader Editor

| Action | Key |
|---|---|
| Add node | `Shift + A` |
| Group nodes | `Ctrl + G` |
| Duplicate node | `Shift + D` |
| Mute node | `M` |
| Connect selected | `F` |
| Search | `F3` |

---

## 24. Practice roadmap tied to the 21 projects

For every project, write a **hypothesis** ("A 6 px margin will bleed at 20 m") and run a **test** from section 21. Save before-and-after images.

### Beginner (Projects 1 to 7)

| # | Project | Skills | Test question |
|---|---|---|---|
| 1 | Dice Unwrap | Seams, unwrap, checker | Which seam layout hides breaks best? |
| 2 | Candy Box | Flat UV for a label | Is the label aligned and undistorted? |
| 3 | Wooden Crate | Tileable planks | Can you spot the tile repeat? |
| 4 | Brick Wall | Image tiling, mapping scale | What scale looks right at real brick size? |
| 5 | Book Cover | UV alignment, text | Does the text read correctly everywhere? |
| 6 | Soda Can | Cylindrical unwrap | Where does the seam hide? |
| 7 | Painted Mushroom | Texture paint basics | Does the paint cross seams cleanly? |

### Intermediate (Projects 8 to 14)

| # | Project | Skills | Test question |
|---|---|---|---|
| 8 | Stylized Barrel | Hand-painted wood and metal | Does it read in grayscale? |
| 9 | Vinyl Record | Label and grooves | How does roughness change the look? |
| 10 | Treasure Map | Aged paper painting | Do edges and stains look natural? |
| 11 | Pixel-Art Character | Closest filtering, pixel grid | Is the density identical everywhere? |
| 12 | Stylized Sword | Gradients, edge wear | Do edge highlights sell the form? |
| 13 | Baked AO Room | AO baking | How many samples remove noise? |
| 14 | Rusty Robot | Full PBR set | Does it work in three lighting setups? |

### Advanced (Projects 15 to 21)

| # | Project | Skills | Test question |
|---|---|---|---|
| 15 | Trim Sheet Kit | Reusable detail strips | Can one sheet texture many parts? |
| 16 | Texel Density Town | Consistent scale | Does any asset look blurrier than its neighbors? |
| 17 | UDIM Character | Multiple tiles | Where do tiles need more or less density? |
| 18 | Normal-Baked Props | High to low bake | Which extrusion setting is cleanest? |
| 19 | Atlas Optimizer | Merge textures, fewer draw calls | How much memory did you save? |
| 20 | Game-Ready Vehicle | Complete PBR export | Does it look the same in the engine? |
| 21 | Texture Pipeline Capstone | Full pipeline to Unity or Unreal | Can a stranger open the project and find everything? |

### Weekly rhythm (about 5 hours)

- **1 hour:** study references (real materials, game assets).
- **2 hours:** unwrap, paint, or bake the project.
- **1 hour:** run tests (checker, A/B, difference).
- **30 minutes:** export and check in another viewer or engine.
- **30 minutes:** update your log and material library.

### Mini challenges

- **Unwrap in 10 minutes:** unwrap a simple prop with the fewest seams that still has no stretching.
- **One object, three styles:** realistic PBR, hand-painted, and pixel art on the same model.
- **Resolution diet:** reduce a 4K texture set to the smallest size with no visible loss.
- **Bake your procedural:** convert a procedural material to image maps and match the original.
- **Wear story:** texture a single crate to show a clear history (shipped, stacked, dropped, rained on).
- **Channel pack:** combine AO, roughness, and metallic into one ORM texture.
- **Blind test:** show a friend your texture set under different light and ask them to name the material.

---

## 25. Reading and study list

Well-known references for texturing and material theory:

- **Real-Time Rendering** by Tomas Akenine-Möller, Eric Haines, and Naty Hoffman: the standard reference for textures, shading, and GPU concepts.
- **Physically Based Rendering: From Theory to Implementation** by Matt Pharr, Wenzel Jakob, and Greg Humphreys: deep theory of materials and light (free online edition available).
- **The Substance and Adobe PBR guides:** practical explanations of albedo, roughness, metallic, and value ranges.
- **Marmoset Toolbag learning articles on baking and PBR:** clear articles on cages, tangent space, and baking problems.
- **Polycount wiki:** community reference for game art workflows, normal maps, and texel density.
- **Color and Light** by James Gurney: helps with painted and stylized color decisions.
- **Blender Manual (docs.blender.org):** exact settings for UV tools, baking, and shader nodes in your version.
- **Poly Haven and ambientCG:** free, CC0-licensed (check current terms) material and HDRI libraries to study how professional-quality maps look.
- **Blender Artists and other community forums:** real-world troubleshooting for specific bake and UV problems.

### How to study efficiently

1. Download a free PBR material and open each map separately. Study the **roughness** map the most: where is it bright, and where is it dark?
2. Recreate a simple version of it in Blender using procedural nodes.
3. Bake your version to images and compare side by side with the original.
4. Note three differences, then improve your version.
5. Repeat with a different material (wood, metal, fabric, stone).

---

## Final reminders

- **UVs are the foundation.** Bad UVs make every later step harder, so test with a checker before painting.
- **Seams are design decisions.** Place them where the eye will not look.
- **Keep texel density consistent** unless you have a clear reason to vary it.
- **Color space is critical.** Color maps are sRGB, data maps are Non-Color.
- **Roughness variation sells realism** more than almost anything else.
- **Bake to bridge worlds:** procedural flexibility for creating, image textures for exporting.
- **Match resolution to screen size.** Bigger is not always better.
- **Save your images.** Unsaved paint and bakes disappear when Blender closes.
- **Test in the real destination** (a render, a game engine, a web viewer) early and often.

*End of guide. Pair it with the Pillar 3 projects in the journey tracker and continue to the next pillar.*
