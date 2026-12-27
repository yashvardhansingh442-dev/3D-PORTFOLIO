# Droplet Generator Performance Report

**Environment:** Blender `5.2.0 LTS` | UV Sphere (`r=1.0`, `32x16`), `min_radius=0.005`, `max_radius=0.015`, `spacing=0.8`, `segments=12`

## 1. Workload Summary

| Workload | Target | Placed | Gen Time (s) | Droplets/s | Sampling (s) | Collision (s) | Conform (s) | Anim Gen (s) | Avg Frame Eval (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| small | 100 | 100 | 0.4608 | 216.99 | 0.0014 | 0.0011 | 0.044 | 0.0485 | 0.25 |
| medium | 1000 | 1000 | 17.0019 | 58.82 | 0.0311 | 0.0409 | 3.033 | 1.9192 | 1.8 |
| large | 3000 | 3000 | 58.0185 | 51.71 | 0.0915 | 0.2202 | 7.5868 | 7.1215 | 3.05 |
| stress | 10000 | 10000 | 138.3077 | 72.3 | 0.1989 | 0.6651 | 18.3894 | 22.6083 | 8.72 |

## 2. Memory & Cleanup Audit (5 repeated 1,000-droplet runs)

- **Mesh datablock growth**: `4` (run 1: `2` → run 5: `6`)
- **Material duplication**: `0`
- **Node-group duplication**: `0`
- **Orphaned meshes / materials**: `0` / `0`
- **Peak Python traced memory**: `9.714 MB`
- **Failed operation rollback clean**: `True`
- **Datablocks after save & reopen**: `{'objects': 6, 'meshes': 6, 'materials': 1, 'node_groups': 1}`
