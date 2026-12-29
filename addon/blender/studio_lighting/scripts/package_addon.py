"""Reproducible packager for Smart Studio Lighting (legacy + Blender 4.2+ extension zips).

Builds flat-root archives directly from `main-file/studio_lighting.py` (single source of truth):
  - studio-lighting.zip            (Legacy add-on: Blender 3.6 - 5.x)
  - studio-lighting-extension.zip  (Extension:     Blender 4.2 - 5.x)
"""
import argparse
import hashlib
import os
import tomllib
import zipfile

ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_PY = os.path.join(ADDON_ROOT, "main-file", "studio_lighting.py")
README = os.path.join(ADDON_ROOT, "README.md")
MANIFEST = os.path.join(ADDON_ROOT, "blender_manifest.toml")


def _sha256_short(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def build_packages(out_dir: str) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    with open(MANIFEST, "rb") as f:
        manifest_data = tomllib.load(f)
    version = manifest_data.get("version", "0.0.0")
    if "permissions" not in manifest_data or "files" not in manifest_data["permissions"]:
        raise ValueError("blender_manifest.toml is missing [permissions] files declaration")

    legacy_path = os.path.join(out_dir, "studio-lighting.zip")
    ext_path = os.path.join(out_dir, "studio-lighting-extension.zip")

    with zipfile.ZipFile(legacy_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(SRC_PY, "studio_lighting/__init__.py")
        z.write(README, "studio_lighting/README.md")

    with zipfile.ZipFile(ext_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(MANIFEST, "blender_manifest.toml")
        z.write(SRC_PY, "__init__.py")
        z.write(README, "README.md")

    # Sanity verify flat roots & exact code parity
    src_hash = _sha256_short(open(SRC_PY, "rb").read())
    with zipfile.ZipFile(legacy_path) as z:
        assert z.namelist() == ["studio_lighting/__init__.py", "studio_lighting/README.md"], z.namelist()
        assert _sha256_short(z.read("studio_lighting/__init__.py")) == src_hash
    with zipfile.ZipFile(ext_path) as z:
        assert z.namelist() == ["blender_manifest.toml", "__init__.py", "README.md"], z.namelist()
        assert _sha256_short(z.read("__init__.py")) == src_hash

    print(f"Packaged Smart Studio Lighting v{version} (src sha256={src_hash}):")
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
