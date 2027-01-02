"""Closed-form physics models and material feel presets."""
from .engine import bounce, bounce_timeline, ring, settle_window, spring
from .feels import FEELS
__all__ = ["FEELS", "settle_window", "spring", "ring", "bounce_timeline", "bounce"]
