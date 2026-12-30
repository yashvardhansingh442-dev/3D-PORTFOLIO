"""Reproducible packager for Smart Studio Lighting (legacy + Blender 4.2+ extension zips).

Builds flat-root archives directly from the `studio_lighting/` package (single source of truth):
  - studio-lighting.zip            (Legacy add-on: Blender 3.6 - 5.x)
  - studio-lighting-extension.zip  (Extension:     Blender 4.2 - 5.x)
"""
import argparse
import os
import tomllib
import zipfile

ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ADDON_ROOT, "studio_lighting")
README = os.path.join(ADDON_ROOT, "README.md")
MANIFEST = os.path.join(ADDON_ROOT, "blender_manifest.toml")


def build_packages(out_dir: str) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    with open(MANIFEST, "rb") as f:
        manifest_data = tomllib.load(f)
    version = manifest_data.get("version", "0.0.0")
    if "permissions" not in manifest_data or "files" not in manifest_data["permissions"]:
        raise ValueError("blender_manifest.toml is missing [permissions] files declaration")

    legacy_path = os.path.join(out_dir, "studio-lighting.zip")
    ext_path = os.path.join(out_dir, "studio-lighting-extension.zip")

    modules = sorted(n for n in os.listdir(SRC_DIR) if n.endswith(".py"))
    sources = [(name, os.path.join(SRC_DIR, name)) for name in modules]
    sources.append(("README.md", README))

    # Legacy zips need one top-level folder; extension zips need a flat root.
    legacy = [("studio_lighting/" + name, path) for name, path in sources]
    extension = [("blender_manifest.toml", MANIFEST)] + sources

    for zip_path, entries in ((legacy_path, legacy), (ext_path, extension)):
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for arcname, path in entries:
                z.write(path, arcname)

    print(f"Packaged Smart Studio Lighting v{version} ({len(modules)} modules):")
    print(f"  Legacy:    {legacy_path} ({os.path.getsize(legacy_path)} B)")
    print(f"  Extension: {ext_path} ({os.path.getsize(ext_path)} B)")
    return legacy_path, ext_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        default=os.path.join(ADDON_ROOT, "dist"),
        help="Output directory for zip files (default: ./dist)",
    )
    args = parser.parse_args()
    build_packages(args.out_dir)
