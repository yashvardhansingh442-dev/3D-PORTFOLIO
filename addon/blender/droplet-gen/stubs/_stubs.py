"""Helper stub utilities for droplet shape tests."""
import types
import blender_stubs as bs


def default_props(mod, **overrides):
    """Build a SimpleNamespace populated with DropletProps defaults."""
    d = {}
    for name, (_kind, info) in mod.DropletProps.__annotations__.items():
        if "default" in info:
            d[name] = info["default"]
    d.update(overrides)
    return types.SimpleNamespace(**d)


def make_context(props, active=None):
    """Build a minimal fake Blender context for operator execution."""
    return bs.make_context(props, active=active)
