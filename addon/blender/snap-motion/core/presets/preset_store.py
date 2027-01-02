"""Validated JSON custom preset manager (save, load, duplicate, delete, reset)."""

import json
import os
import re

import bpy

SCHEMA_VERSION = 1
_SAFE_RE = re.compile(r"[^a-zA-Z0-9_\- ]+")
_LIST_CACHE = {}


def invalidate_preset_cache():
    _LIST_CACHE.clear()


def get_preset_dir(addon_folder="snap_motion", override_dir=None):
    if override_dir:
        os.makedirs(override_dir, exist_ok=True)
        return override_dir
    base = bpy.utils.user_resource("CONFIG", path=os.path.join(addon_folder, "presets"), create=True)
    if not base:
        return ""
    try:
        os.makedirs(base, exist_ok=True)
    except OSError:
        return ""
    return base


def _sanitize_name(name):
    cleaned = _SAFE_RE.sub("", (name or "").strip()).strip()
    return cleaned or "CustomPreset"


def _preset_path(name, addon_folder="snap_motion", override_dir=None):
    safe = _sanitize_name(name).replace(" ", "_").lower()
    return os.path.join(get_preset_dir(addon_folder, override_dir), f"{safe}.json")


def serialize_props(props, keys):
    data = {}
    for k in keys:
        if hasattr(props, k):
            val = getattr(props, k)
            if isinstance(val, (bool, int, float, str)):
                data[k] = val
    return data


def apply_serialized_props(props, data):
    """Apply saved dict gracefully, skipping unknown or type-incompatible keys."""
    applied = []
    skipped = []
    for k, v in data.items():
        if not hasattr(props, k):
            skipped.append(k)
            continue
        try:
            setattr(props, k, v)
            applied.append(k)
        except Exception:
            skipped.append(k)
    return applied, skipped


def save_preset(name, props, keys, category="CUSTOM", addon_folder="snap_motion", override_dir=None):
    safe_name = _sanitize_name(name)
    path = _preset_path(safe_name, addon_folder, override_dir)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "product": addon_folder,
        "name": safe_name,
        "category": category,
        "values": serialize_props(props, keys),
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    invalidate_preset_cache()
    return path


def load_preset(name, props, addon_folder="snap_motion", override_dir=None):
    path = _preset_path(name, addon_folder, override_dir)
    if not os.path.exists(path):
        return False, f"Preset '{name}' not found.", ([], [])
    try:
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except Exception as exc:
        return False, f"Invalid preset JSON: {exc}", ([], [])
    if not isinstance(payload, dict) or "values" not in payload or not isinstance(payload["values"], dict):
        return False, "Preset file missing valid 'values' object.", ([], [])
    applied, skipped = apply_serialized_props(props, payload["values"])
    msg = f"Loaded '{payload.get('name', name)}' ({len(applied)} params"
    if skipped:
        msg += f", skipped {len(skipped)} outdated"
    msg += ")"
    return True, msg, (applied, skipped)


def list_presets(addon_folder="snap_motion", override_dir=None):
    folder = get_preset_dir(addon_folder, override_dir)
    if not folder:
        return []
    try:
        entries = sorted(fn for fn in os.listdir(folder) if fn.endswith(".json"))
        sig = tuple(
            (fn, st.st_mtime_ns, st.st_size)
            for fn in entries
            for st in (os.stat(os.path.join(folder, fn)),)
        )
    except OSError:
        return []
    cached = _LIST_CACHE.get(folder)
    if cached is not None and cached[0] == sig:
        return list(cached[1])
    out = []
    for fn in entries:
        fp = os.path.join(folder, fn)
        try:
            with open(fp, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            if isinstance(payload, dict) and "name" in payload:
                out.append((payload["name"], payload.get("category", "CUSTOM"), fp))
        except Exception:
            continue
    _LIST_CACHE[folder] = (sig, tuple(out))
    return out


def duplicate_preset(name, new_name=None, addon_folder="snap_motion", override_dir=None):
    src = _preset_path(name, addon_folder, override_dir)
    if not os.path.exists(src):
        return False, f"Preset '{name}' not found."
    with open(src, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    dup_name = _sanitize_name(new_name or f"{payload.get('name', name)} Copy")
    payload["name"] = dup_name
    dst = _preset_path(dup_name, addon_folder, override_dir)
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    invalidate_preset_cache()
    return True, dup_name


def delete_preset(name, addon_folder="snap_motion", override_dir=None):
    path = _preset_path(name, addon_folder, override_dir)
    if not os.path.exists(path):
        return False, f"Preset '{name}' not found."
    os.remove(path)
    invalidate_preset_cache()
    return True, f"Deleted preset '{name}'."


def reset_props(props, exclude=("rna_type", "name")):
    for prop_id in props.bl_rna.properties.keys():
        if prop_id in exclude:
            continue
        try:
            props.property_unset(prop_id)
        except Exception:
            pass
