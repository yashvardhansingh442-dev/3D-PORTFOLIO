"""Generate the standalone single-file add-on `main-file/studio_lighting.py`.

Concatenates the modular `studio_lighting/` package (single source of truth)
into a self-contained single-file Blender add-on so `main-file/studio_lighting.py`
never drifts out of sync with the package.

Usage:
    python scripts/build_main_file.py           # regenerate main-file/studio_lighting.py
    python scripts/build_main_file.py --check   # exit non-zero if out of date
"""
from __future__ import annotations

import argparse
import ast
import os
import sys

ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ADDON_ROOT, "studio_lighting")
OUT_PATH = os.path.join(ADDON_ROOT, "main-file", "studio_lighting.py")

# Topological order of modules so every symbol is defined before use at import time.
MODULE_ORDER = (
    "presets.py",
    "analysis.py",
    "world.py",
    "rig.py",
    "operators.py",
    "ui.py",
    "__init__.py",
)

HEADER = '''"""Smart Studio Lighting — One-click scene-aware studio lighting add-on for Blender.

Analyzes scene geometry scale, subject proportions, camera framing, and material
properties (metallic, glass/transmissive, roughness, albedo luminance) to place
physically calibrated studio lights, balanced HDRI / procedural world lighting,
optional cyclorama backdrop, and color management in a single click.

NOTE: Generated from the `studio_lighting/` package by `scripts/build_main_file.py`.
Edit the package modules and re-run that script to keep this file in sync.
"""

bl_info = {
    "name": "Smart Studio Lighting",
    "author": "AVU",
    "version": (1, 0, 1),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar (N) > Studio Light",
    "description": "One-click scene-aware studio lighting setup with smart HDRI and automatic exposure",
    "category": "Lighting",
}

import hashlib
import json
import logging
import math
import os
import re
import tempfile
import textwrap
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from mathutils import Euler, Matrix, Vector
'''


def _extract_bl_info_block(init_source: str) -> str:
    """Pull exact `bl_info = {...}` block from `studio_lighting/__init__.py`."""
    tree = ast.parse(init_source, filename="__init__.py")
    lines = init_source.splitlines(keepends=True)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "bl_info":
                    return "".join(lines[node.lineno - 1 : node.end_lineno])
    raise ValueError("Could not find bl_info in studio_lighting/__init__.py")


def _strip_module(source: str, filename: str) -> str:
    """Strip module docstring, top-level imports, bl_info, and nested relative imports."""
    tree = ast.parse(source, filename=filename)
    lines = source.splitlines(keepends=True)
    skip_ranges: list[tuple[int, int]] = []

    for idx, node in enumerate(tree.body):
        # Module docstring
        if (
            idx == 0
            and isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            skip_ranges.append((node.lineno, node.end_lineno))
        # Top-level imports (consolidated in HEADER)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            skip_ranges.append((node.lineno, node.end_lineno))
        # Duplicate bl_info in __init__.py (placed in HEADER)
        elif filename == "__init__.py" and isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "bl_info" for t in node.targets):
                skip_ranges.append((node.lineno, node.end_lineno))

    # Nested relative imports inside function bodies
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level > 0:
            skip_ranges.append((node.lineno, node.end_lineno))

    # Merge overlapping/duplicate skip ranges
    skip_lines: set[int] = set()
    for start, end in skip_ranges:
        for ln in range(start, end + 1):
            skip_lines.add(ln)

    kept = [line for ln, line in enumerate(lines, 1) if ln not in skip_lines]
    body = "".join(kept).strip("\n")
    return body


def build_source() -> str:
    init_path = os.path.join(SRC_DIR, "__init__.py")
    with open(init_path, "r", encoding="utf-8") as f:
        init_src = f.read()
    bl_info_src = _extract_bl_info_block(init_src).strip()

    header = HEADER.replace(
        '''bl_info = {
    "name": "Smart Studio Lighting",
    "author": "AVU",
    "version": (1, 0, 1),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar (N) > Studio Light",
    "description": "One-click scene-aware studio lighting setup with smart HDRI and automatic exposure",
    "category": "Lighting",
}''',
        bl_info_src,
    )

    sections = [header.rstrip("\n")]
    for name in MODULE_ORDER:
        path = os.path.join(SRC_DIR, name)
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        body = _strip_module(src, name)
        banner = (
            "\n\n# ---------------------------------------------------------------------------\n"
            f"# Module: studio_lighting/{name}\n"
            "# ---------------------------------------------------------------------------\n\n"
        )
        sections.append(banner + body)

    combined = "".join(sections).rstrip("\n") + "\n"
    # Verify the generated single file parses cleanly as valid Python.
    ast.parse(combined, filename=OUT_PATH)
    return combined


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify main-file/studio_lighting.py matches studio_lighting/ without modifying it",
    )
    args = parser.parse_args()

    generated = build_source()
    if args.check:
        if not os.path.isfile(OUT_PATH):
            print(f"MISSING: {OUT_PATH}", file=sys.stderr)
            return 1
        with open(OUT_PATH, "r", encoding="utf-8") as f:
            current = f.read()
        if current != generated:
            print(
                f"OUT OF SYNC: {OUT_PATH} does not match studio_lighting/. "
                "Run `python scripts/build_main_file.py` to regenerate it.",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {OUT_PATH} is in sync with studio_lighting/ ({len(generated.splitlines())} lines)")
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(generated)
    print(f"Generated {OUT_PATH} ({len(generated.splitlines())} lines, {os.path.getsize(OUT_PATH)} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
