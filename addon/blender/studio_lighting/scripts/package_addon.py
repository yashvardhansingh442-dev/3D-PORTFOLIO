"""Reproducible packager for Smart Studio Lighting (legacy + Blender 4.2+ extension zips).

Builds flat-root archives directly from the modular `studio_lighting/` package:
  - studio-lighting.zip            (Legacy add-on: Blender 3.6 - 5.x)
  - studio-lighting-extension.zip  (Extension:     Blender 4.2 - 5.x)
"""
import argparse
import hashlib
import os
import tomllib
import zipfile

ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG_DIR = os.path.join(ADDON_ROOT, "studio_lighting")
README = os.path.join(ADDON_ROOT, "README.md")
MANIFEST = os.path.join(ADDON_ROOT, "blender_manifest.toml")


def _sha256_short(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def _pkg_py_files() -> list[tuple[str, str]]:
    files = []
    for fn in sorted(os.listdir(PKG_DIR)):
        if fn.endswith(".py"):
            files.append((fn, os.path.join(PKG_DIR, fn)))
    return files


def build_packages(out_dir: str) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    with open(MANIFEST, "rb") as f:
        manifest_data = tomllib.load(f)
    version = manifest_data.get("version", "0.0.0")
    if "permissions" not in manifest_data or "files" not in manifest_data["permissions"]:
        raise ValueError("blender_manifest.toml is missing [permissions] files declaration")

    py_files = _pkg_py_files()
    assert any(fn == "__init__.py" for fn, _ in py_files), "Missing studio_lighting/__init__.py"

    legacy_path = os.path.join(out_dir, "studio-lighting.zip")
    ext_path = os.path.join(out_dir, "studio-lighting-extension.zip")

    with zipfile.ZipFile(legacy_path, "w", zipfile.ZIP_DEFLATED) as z:
        for fn, fp in py_files:
            z.write(fp, f"studio_lighting/{fn}")
        z.write(README, "studio_lighting/README.md")

    with zipfile.ZipFile(ext_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(MANIFEST, "blender_manifest.toml")
        for fn, fp in py_files:
            z.write(fp, fn)
        z.write(README, "README.md")

    # Sanity verify flat roots & exact code parity across every module
    with zipfile.ZipFile(legacy_path) as zl, zipfile.ZipFile(ext_path) as ze:
        assert "blender_manifest.toml" in ze.namelist()
        assert "__init__.py" in ze.namelist()
        assert "studio_lighting/__init__.py" in zl.namelist()
        for fn, fp in py_files:
            with open(fp, "rb") as f:
                src_hash = _sha256_short(f.read())
            assert _sha256_short(zl.read(f"studio_lighting/{fn}")) == src_hash, fn
            assert _sha256_short(ze.read(fn)) == src_hash, fn

    print(f"Packaged Smart Studio Lighting v{version} ({len(py_files)} modules):")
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
