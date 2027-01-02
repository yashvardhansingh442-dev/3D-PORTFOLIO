bl_info = {
    "name": "SnapMotion",
    "author": "SnapMotion",
    "version": (2, 0, 1),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > SnapMotion",
    "description": "52 curated live procedural motion & real-physics presets for Blender",
    "category": "Animation",
}

from . import catalogue, core, operators, presets, properties, ui


def register():
    registered = []
    try:
        for mod in (properties, operators, ui):
            mod.register()
            registered.append(mod)
    except Exception:
        for mod in reversed(registered):
            try:
                mod.unregister()
            except Exception:
                pass
        raise


def unregister():
    try:
        core.animation.live_procedural.cancel_pending()
    except Exception:
        pass
    for mod in (ui, operators, properties):
        try:
            mod.unregister()
        except Exception:
            pass


if __name__ == "__main__":
    register()
