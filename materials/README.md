<div align="center">

![Materials](../assets/materials.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../README.md)
[![Principled BSDF](https://img.shields.io/badge/PRINCIPLED_BSDF-060709?style=for-the-badge)](Principled_BSDF.md)
[![Metallic BSDF](https://img.shields.io/badge/METALLIC_BSDF-060709?style=for-the-badge)](Metallic_BSDF.md)
[![Principled Volume](https://img.shields.io/badge/VOLUME-ff3b1d?style=for-the-badge)](Principled-volume.md)

</div>

# Materials & Shader Reference

Shader reference notes and reusable `.blend` material library.

| Note | Topic | Status |
|---|---|---|
| [`Principled_BSDF.md`](Principled_BSDF.md) | Dielectrics, roughness, specular, coat, subsurface, and transmission | ✅ Reference |
| [`Metallic_BSDF.md`](Metallic_BSDF.md) | Physical conductor shading, F0/edge tint, and anisotropy | ✅ Reference |
| [`Principled-volume.md`](Principled-volume.md) | Fog, haze, clouds, and absorption/scattering | ✅ Reference |

## Reusable `.blend` library layout

```text
materials/<material-name>/
├── <material-name>.blend    # Git LFS
├── preview.jpg
└── notes.md                 # inputs, outputs, how it works
```

Use in Blender: **File → Append** → pick the `.blend` → open `Material` or `NodeTree` → select the item.

Naming: materials `MAT_Name`, node groups `NG_Name`.
