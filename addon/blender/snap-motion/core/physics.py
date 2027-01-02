"""Compatibility shim — canonical package lives at core.physics."""
from .physics.engine import bounce, bounce_timeline, ring, settle_window, spring  # noqa: F401
from .physics.feels import FEELS  # noqa: F401
