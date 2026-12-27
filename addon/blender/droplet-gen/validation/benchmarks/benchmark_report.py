"""Run all Phase 6 benchmarks inside Blender and write JSON + PERFORMANCE_REPORT.md."""
import json
import os
import sys
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import benchmark_generation
import benchmark_sampling
import benchmark_collision
import benchmark_conform
import benchmark_materials
import benchmark_geometry_nodes

WORKLOADS = {
    "small": 100,
    "medium": 1000,
    "large": 3000,
    "stress": 10000,
}


def run_workload(name, count):
    print(f"=== Running workload: {name} ({count} droplets) ===")
    data = {
        "blender_version": bpy.app.version_string,
        "workload": name,
        "target_count": count,
        "generation": benchmark_generation.run_benchmark(ROOT, count),
        "sampling": benchmark_sampling.run_benchmark(ROOT, count),
        "collision": benchmark_collision.run_benchmark(ROOT, count),
        "conform": benchmark_conform.run_benchmark(ROOT, count),
        "materials": benchmark_materials.run_benchmark(ROOT, count),
        "geometry_nodes": benchmark_geometry_nodes.run_benchmark(ROOT, count),
    }
    if name == "medium":
        data["memory_audit"] = benchmark_generation.run_memory_audit(ROOT, count, repeats=5)
    out_dir = os.path.join(HERE, "results")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"blender_5_2_{name}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Wrote {out_path}")
    return data


def write_report(all_data):
    lines = [
        "# Droplet Generator Performance Report",
        "",
        f"**Environment:** Blender `{bpy.app.version_string}` | UV Sphere (`r=1.0`, `32x16`), `min_radius=0.005`, `max_radius=0.015`, `spacing=0.8`, `segments=12`",
        "",
        "## 1. Workload Summary",
        "",
        "| Workload | Target | Placed | Gen Time (s) | Droplets/s | Sampling (s) | Collision (s) | Conform (s) | Anim Gen (s) | Avg Frame Eval (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in ("small", "medium", "large", "stress"):
        if name not in all_data:
            continue
        d = all_data[name]
        g, s, c, cf, gn = d["generation"], d["sampling"], d["collision"], d["conform"], d["geometry_nodes"]
        lines.append(
            f"| {name} | {d['target_count']} | {g['placed_count']} | {g['time_sec']} | {g['droplets_per_sec']} | "
            f"{s['total_time_sec']} | {c['time_sec']} | {cf['time_sec']} | {gn['animation_gen_sec']} | {gn['avg_frame_eval_ms']} |"
        )

    if "medium" in all_data and "memory_audit" in all_data["medium"]:
        ma = all_data["medium"]["memory_audit"]
        lines.extend([
            "",
            "## 2. Memory & Cleanup Audit (5 repeated 1,000-droplet runs)",
            "",
            f"- **Mesh datablock growth**: `{ma['mesh_growth']}` (run 1: `{ma['initial_run']['meshes']}` → run 5: `{ma['final_run']['meshes']}`)",
            f"- **Material duplication**: `{ma['material_duplication']}`",
            f"- **Node-group duplication**: `{ma['node_group_duplication']}`",
            f"- **Orphaned meshes / materials**: `{ma['final_run']['orphaned_meshes']}` / `{ma['final_run']['orphaned_materials']}`",
            f"- **Peak Python traced memory**: `{ma['peak_repeat_py_mb']} MB`",
            f"- **Failed operation rollback clean**: `{ma['rollback_clean']}`",
            f"- **Datablocks after save & reopen**: `{ma['after_reopen']}`",
        ])

    report_path = os.path.join(HERE, "PERFORMANCE_REPORT.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {report_path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    selected = argv if argv else list(WORKLOADS.keys())
    results = {}
    for w in selected:
        results[w] = run_workload(w, WORKLOADS[w])
    if len(results) == len(WORKLOADS):
        write_report(results)
