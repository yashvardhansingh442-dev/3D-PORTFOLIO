<div align="center">

![Material and Shader Physics Triptych](../assets/materials-study.svg)

<br>

[← Exhibition](../README.md) &nbsp;·&nbsp; [01 · Shaders](#01--shader-reference-notes) &nbsp;·&nbsp; [02 · Optical Stack](#02--material-strata-breakdown) &nbsp;·&nbsp; [03 · Constants](#03--physical-constants--calibration-matrix) &nbsp;·&nbsp; [04 · Library](#04--reusable-blend-library-layout) &nbsp;·&nbsp; [05 · Guides](#05--related-documentation)

</div>

---

# Materials &amp; Shader Physics

```text
STUDY // MATERIALITY                                     BLENDER 5.2 · CYCLES
────────────────────────────────────────────────────────────────────────────
CONVENTIONS   Materials: MAT_Name  ·  Node Groups: NG_Name
WORKFLOW      File → Append → <material-name>.blend → Material / NodeTree
RENDERER      Cycles (GPU · OptiX) · Energy-Conserving BSDF Stack
```

Surface studies and physical shader notes exploring how light behaves across translucent lattices, brushed conductors, refractive ice, and atmospheric volumes.

---

## 01 · Shader Reference Notes

| Study | Shader | Physical Scope | Core Inputs | Reference |
|---|---|---|---|---|
| `01` | **Principled BSDF** | Dielectrics, glass, liquids, organic SSS | `IOR`, `Roughness`, `Coat Weight`, `Transmission`, `Subsurface` | [`Principled_BSDF.md`](Principled_BSDF.md) |
| `02` | **Metallic BSDF** | Physical conductors &amp; brushed alloys | `Base Color (F0)`, `Edge Tint`, `Roughness`, `Anisotropy` | [`Metallic_BSDF.md`](Metallic_BSDF.md) |
| `03` | **Principled Volume** | Atmospheric haze, clouds, and fog | `Density`, `Color`, `Anisotropy`, `Absorption Color` | [`Principled-volume.md`](Principled-volume.md) |

---

## 02 · Material Strata Breakdown

<div align="center">

![Four-Layer Optical Stack: Surface Interface, Microfacet Scatter, Subsurface and Refraction, Volumetric Media](../assets/materials-stack.svg)

</div>

Every physically plausible surface in this archive is authored as a four-layer optical stack:

| Layer | Optical Role | Artistic Control |
|---|---|---|
| `01` **Surface Interface** | Grazing-angle Fresnel &amp; clearcoat films | `Coat Weight`, `Coat Roughness`, `IOR` |
| `02` **Microfacet Scatter** | Specular lobe width &amp; brushed anisotropy | Procedural `Noise` + `Color Ramp` roughness maps |
| `03` **Subsurface &amp; Refraction** | Ice caustics, water beads &amp; translucent depth | Clean normals + calibrated `Transmission` bounces |
| `04` **Volumetric Media** | Orbital cloud shells &amp; cold condensation haze | `Density`, `Phase Anisotropy`, `Absorption` |

---

## 03 · Physical Constants &amp; Calibration Matrix

Reference values calibrated across [`redbull-drink`](../projects/redbull-drink/), [`exo-planet`](../projects/exo-planet/render/), and [`droplet-generator`](../addon/blender/droplet-gen/README.md):

| Material | Shader | IOR / F0 | Roughness | Visual Behavior |
|---|---|---|---|---|
| **Water / Condensation** | `Principled BSDF` | `IOR 1.333` | `0.00 – 0.04` | Transmission `1.0`, zero base absorption |
| **Clear Ice** | `Principled BSDF` | `IOR 1.309` | `0.05 – 0.18` | Internal bump + high transmission bounces |
| **Amber Oil** | `Principled BSDF` | `IOR 1.470` | `0.02 – 0.06` | Warm base tint, glossy dielectric specular |
| **Thick Syrup** | `Principled BSDF` | `IOR 1.510` | `0.03 – 0.08` | Deep amber volume absorption |
| **Brushed Aluminium** | `Metallic BSDF` | `F0 ~ 0.91` | `0.18 – 0.32` | Anisotropic highlight along cylinder tangent |
| **Planetary Haze** | `Principled Volume` | `Anisotropy 0.65` | `—` | Low-density scatter for orbital limb softening |

---

## 04 · Reusable `.blend` Library Layout

<details>
<summary>Packaging &amp; appending standalone material studies</summary>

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

1. In Blender, open **File → Append…** and select `materials/<material-name>/<material-name>.blend`.
2. Open **Material** (`MAT_*`) or **NodeTree** (`NG_*`) and click **Append**.
3. Keep external image textures packed or stored alongside the `.blend` under Git LFS.

</details>

---

## 05 · Related Documentation

- **Workflow &amp; Lighting Passes:** [`docs/workflow.md`](../docs/workflow.md)
- **UV Mapping &amp; Texturing Guide:** [`docs/MODULE/blender-uv-mapping-and-texturing.md`](../docs/MODULE/blender-uv-mapping-and-texturing.md)
- **Compositing &amp; Color Grading Guide:** [`docs/MODULE/blender-compositing-post-production-guide.md`](../docs/MODULE/blender-compositing-post-production-guide.md)
