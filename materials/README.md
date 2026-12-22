[← Portfolio](../README.md) &nbsp;/&nbsp; **Materials**

# Materials & Shader Reference

Shader reference notes and reusable `.blend` material library.

| Note | Topic | Status |
|---|---|---|
| [`Principled_BSDF.md`](Principled_BSDF.md) | Dielectrics, roughness, specular, coat, subsurface, and transmission | Reference |
| [`Metallic_BSDF.md`](Metallic_BSDF.md) | Physical conductor shading, F0/edge tint, and anisotropy | Reference |
| [`Principled-volume.md`](Principled-volume.md) | Fog, haze, clouds, and absorption/scattering | Reference |

## Reusable `.blend` library layout

```text
materials/<material-name>/
├── <material-name>.blend    # Git LFS
├── preview.jpg
└── notes.md                 # inputs, outputs, how it works
```

Use in Blender: **File → Append** → pick the `.blend` → open `Material` or `NodeTree` → select the item.

Naming: materials `MAT_Name`, node groups `NG_Name`.
