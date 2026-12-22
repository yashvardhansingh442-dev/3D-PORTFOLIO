[← Portfolio](../README.md) &nbsp;/&nbsp; **Materials & Shader Physics**

<div align="center">

![Material and Shader Physics Triptych](../assets/materials-study.svg)

`01 BIOFORM · SUBSURFACE & IOR` &nbsp;·&nbsp; `02 GRAVEL FILTER · LAYERED STRATA` &nbsp;·&nbsp; `03 PUSHKIN · RADIAL SCATTER`

</div>

---

# Materials &amp; Shader Library

```text
STUDY // MATERIAL PHYSICS                               BLENDER 5.2 · CYCLES
────────────────────────────────────────────────────────────────────────────
CONVENTIONS   Materials: MAT_Name  ·  Node Groups: NG_Name
WORKFLOW      File → Append → <material-name>.blend → Material / NodeTree
RENDERER      Cycles (GPU · OptiX) · Energy-Conserving BSDF Stack
```

Physical shader reference notes and reusable `.blend` material studies built around energy conservation, microfacet roughness, conductor reflectance (`F0` / edge tint), and volumetric light transport.

---

## 01 · Shader Reference Notes

| # | Shader | Physical Scope | Core Inputs | Reference |
|---|---|---|---|---|
| `01` | **Principled BSDF** | Dielectrics, glass, liquids, organic SSS | `IOR`, `Roughness`, `Coat Weight`, `Transmission`, `Subsurface` | [`Principled_BSDF.md`](Principled_BSDF.md) |
| `02` | **Metallic BSDF** | Physical conductors &amp; brushed alloys | `Base Color (F0)`, `Edge Tint`, `Roughness`, `Anisotropy` | [`Metallic_BSDF.md`](Metallic_BSDF.md) |
| `03` | **Principled Volume** | Atmospheric haze, clouds, and fog | `Density`, `Color`, `Anisotropy`, `Absorption Color` | [`Principled-volume.md`](Principled-volume.md) |

---

## 02 · Material Strata Breakdown

<div align="center">

![Light passing through the four optical layers: surface interface, microfacet, subsurface and transmission, volumetric media](../assets/materials-stack.svg)

</div>

Every physically plausible surface in this portfolio is modeled as a four-layer optical stack:

1. **Surface Interface (`Coat` &amp; `Fresnel`)**
   - Grazing-angle specular reflection and secondary clearcoat films (condensation sheen, lacquered can labels).
   - Controlled via `Coat Weight`, `Coat Roughness`, and `IOR`.
2. **Microfacet Layer (`Roughness` &amp; `Anisotropy`)**
   - Governs specular lobe width and directional brushed-metal streaks.
   - Driven by procedural `Noise Texture` + `Color Ramp` variations rather than flat scalar values.
3. **Subsurface &amp; Transmission (`IOR` &amp; `SSS`)**
   - Refractive ice caustics, water droplets, and translucent bio-organic depth.
   - Requires clean normals and calibrated `Transmission` bounces in Cycles.
4. **Volumetric Media (`Scatter` &amp; `Absorption`)**
   - Atmospheric depth, planetary cloud shells, and cold condensation haze.

---

## 03 · Physical Constants &amp; Calibration Matrix

Reference values used across [`redbull-drink`](../projects/redbull-drink/), [`exo-planet`](../projects/exo-planet/render/), and [`Droplet Generator`](../addon/blender/droplet-gen/):

| Material | Shader | IOR / F0 | Roughness | Notes |
|---|---|---|---|---|
| **Water / Condensation** | `Principled BSDF` | `IOR 1.333` | `0.00 – 0.04` | Transmission `1.0`, zero base absorption |
| **Clear Ice** | `Principled BSDF` | `IOR 1.309` | `0.05 – 0.18` | Internal bump + high transmission bounces |
| **Amber Oil** | `Principled BSDF` | `IOR 1.470` | `0.02 – 0.06` | Warm base tint, glossy dielectric specular |
| **Thick Syrup** | `Principled BSDF` | `IOR 1.510` | `0.03 – 0.08` | Deep amber volume absorption |
| **Brushed Aluminium** | `Metallic BSDF` | `F0 ~ 0.91` | `0.18 – 0.32` | Anisotropic highlight along cylinder tangent |
| **Planetary Haze** | `Principled Volume` | `Anisotropy 0.65` | `—` | Low density scatter for orbital limb softening |

---

## 04 · Reusable `.blend` Library Layout

When packaging a standalone material or node group for reuse across scenes:

```text
materials/
├── Principled_BSDF.md
├── Metallic_BSDF.md
├── Principled-volume.md
└── <material-name>/
    ├── <material-name>.blend    # Git LFS
    ├── preview.jpg              # Studio shader-ball render (800 px)
    └── notes.md                 # Inputs, outputs, and node-group notes
```

### Appending into a Scene

1. In Blender, open **File → Append…** and select `materials/<material-name>/<material-name>.blend`.
2. Open **Material** (for `MAT_*`) or **NodeTree** (for `NG_*`) and click **Append**.
3. Keep external image textures packed or stored alongside the `.blend` under Git LFS.

---

## 05 · Related Documentation

- **Workflow &amp; Lighting Passes:** [`docs/workflow.md`](../docs/workflow.md)
- **UV Mapping &amp; Texturing Guide:** [`docs/MODULE/blender-uv-mapping-and-texturing.md`](../docs/MODULE/blender-uv-mapping-and-texturing.md)
- **Compositing &amp; Color Grading Guide:** [`docs/MODULE/blender-compositing-post-production-guide.md`](../docs/MODULE/blender-compositing-post-production-guide.md)
