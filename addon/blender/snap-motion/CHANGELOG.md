# Changelog — SnapMotion

## [3.8.0] — 2027-01-02 (Build Reveal v2 Upgrade)
### Improved
- **Build Reveal (`mesh_gen` v2 — `Effects → Reshape the Mesh`):**
  - **Arbitrary 3D sweep direction:** Driven by `dot(pos - eff_loc, rotate(Z, eff_rot))` — responds to **Timing → Direction** (`UP`, `DOWN`, `LEFT`, `RIGHT`, `FRONT`, `BACK`) AND interactive viewport rotation of the `MeshGen` arrow Empty!
  - **4D living shimmer noise:** Centers noise around `0` so finished geometry is bit-exact; adds auto-scaled `Noise Scale` and `Shimmer Speed`.
  - **Organic sparkle glints:** Seeded `Random Value` thinning (`Sparkle Density`), varied size (`0.35×–1.45×` × object-scaled `Sparkle Size`), and smooth sine bell-envelope fade across the active growth lip.
  - **Quadratic tuck-and-lock pop:** Smoothstep face grow + eased outward normal pop that locks completely flush behind the plane (`0` displacement).
  - **Subdivision safety & exact bounds:** Uses `quality.clamp_subdiv_level()` (max 250k faces) and `get_hierarchy_world_bbox_info()` so start is 100% hidden and end is 100% revealed.
  - **Commercial easing & UID ownership:** Uses `commercial_in_out` Bezier handles and UID-stamped effector cleanup.

## [3.7.0] — 2027-01-02 (Premium Physics Polish — Path Stream & Ring Fan)
### Improved
- **Path Stream (`path_stream` v2):**
  - Added organic **Center Slow** pacing warp (`u - (amp/τ)·sin(τ·u)`) so products glide faster at entry/exit and linger subtly in the hero center.
  - Added sculptural **Helix Offset** radial fan perpendicular to the curve (weighted by the bell taper so ends stay pinned).
  - Added **Tilt Angle** control (default ~60°) so products lean gracefully across the curved ribbon while corkscrewing.
  - Wider studio S-curve with higher resolution (`resolution_u = 48`).
  - Reversibly auto-hides the original hero object for instant one-click renders (Trash restores original `hide_viewport`/`hide_render`).
- **Ring Fan (`ring_fan` v2):**
  - Added **wave-staggered sweep (`Stagger Lag`)** so lead bottles race ahead while trailing bottles cascade behind in a card-deck accordion.
  - Replaced simple Bezier curve with **every-frame physics `Progress` curve**: cushioned damped spring unfurl (`spring(18, 0.62)` with subtle overshoot settle) → hero hold with living **Hold Drift** (`10°`) → smooth `C2` quintic fold back.
  - Added **coplanar landing** (depth micro-fan collapses flush to `Y=0` when fanned open), **launch scale swell** (`0.90 → 1.0`), and more generous default spacing (`1.48× max_dim`).
  - Reversibly auto-hides the original hero object (Trash restores it).

## [3.6.0] — 2027-01-02 (Path Stream & Ring Fan)
### Added
- **Path Stream (`path_stream` — Effects → Stage & Showcase):** Streams instances of your product continuously along a curved 3D path (auto-generated diagonal S-curve or any selected Curve) with bell-curve entry/exit scale taper and progressive helical corkscrew twist. Live controls: `Count`, `Speed`, `Twist Turns`, `Spin Speed`, `End Taper`, `Instance Scale`.
- **Ring Fan (`ring_fan` — Effects → Stage & Showcase):** Camera-facing circular product array that starts stacked at 3 o'clock, fans smoothly counter-clockwise with exponential ease-out into a full ring, holds for a hero read, and folds cleanly back into the stack (loops with Auto-Loop). Live controls: `Count`, `Radius`, `Progress`, `Spread Angle`, `Instance Scale`, `Self Spin`.
- Both presets use UID/DATA_TAG ownership, support repeat-click/Re-apply deduplication, and clean up zero-leak on Trash.

## [3.5.1] — 2027-01-02 (Bugfix & Polish Release)
### Fixed
- **Camera tab Trash:** Clears the active scene camera even when no camera is selected.
- **Dolly Zoom cleanup:** `clear_all_sm_motion()` now removes SnapMotion-owned `camera.data` lens Actions and restores the original focal length.
- **Tornado Trash:** Selecting and deleting Tornado via Trash now also unwraps/clears the owner object's SnapMotion rig.
- **Repeat-click / Re-apply deduplication:** Bubble Stream, Tornado, and Wave Terrain now replace their own copy (or owner's copy) cleanly instead of duplicating, without deleting FX belonging to other objects.
- **Spring & Bounce contextual gating:** Greyed out unused sliders, Material Presets, Loop Motion, and Reverse when the last preset doesn't use them (fixes `Pop In`, `Float`, `Roll In`, etc.).
- **Distinct labels:** Renamed the three `"Repeat"` controls to **Auto-Loop** (Timing), **Loop Motion** (Spring & Bounce), and **Loop Keys** (Playback & Keyframes). Changed **Bounce (Drop & Bounce)** to **Bounce Settings**.
- **Saved Settings caching:** `preset_store.list_presets()` caches by filename/mtime signature instead of re-reading every JSON file on every redraw.
- **README rewrite:** Updated to match 3.5.1 names, controls, and zip contents.

## 3.5.0
- Buttons, tabs and panels renamed to describe what they do (preset IDs unchanged).
- Tabs in two rows with icons; Effects and In / Out grouped under headings.

## [3.4.0] — 2027-01-02 (Curated 50-Preset Catalogue)
### Changed
- **50 Exact Distinct Presets (`presets/curated_50.py`):** Audited all 109 legacy active presets, removed 59 duplicate/overlapping/weak entries from the active UI & registry, and consolidated into 5 crisp tabs:
  - `Magic FX` (**15**): removed `auto_animate` (superseded by `Organic Float`)
  - `In / Out` (**10**): kept `Drop & Settle` (physics bounce sliders) over hardcoded `drop_bounce`, kept `Luxury Reveal`, removed duplicate slide/scale/reveal/exit variants
  - `Loops` (**11**): kept best single loop per motion family + `Spring Motion` (Material Feels), `Organic Float`, `Impact Shake`, `Squash Jump`
  - `Flow` (**8**): `Roll In`, `Orbit Ring`, `Wave Line`, `Pop-Up Radial`, `Cascade Arc`, `On Curve`, `Magnetic Pull`, `Spiral Entry`
  - `Cam` (**6**): `Push-In`, `Orbit 360`, `Dolly Zoom`, `Crane Sweep`, `Whip Pan`, `Handheld`
- **Unified UI:** Removed redundant `Pro 56` tab; `Physics` panel now shows (collapsed by default) on `In / Out`, `Loops`, and `Flow` so Material Feels and spring/bounce sliders work natively for `Drop & Settle`, `Spring Motion`, and `Organic Float`.
- **Backward Compatibility:** Kept internal fallback mappings for legacy `.blend` enum IDs (`EXIT`/`EMPHASIS`/`PRO56`) and `apply_preset` / `apply_pro_motion` operators.

## [3.3.0] — 2027-01-02 (Phase 1 Foundation Hardening)
### Fixed (P0 Data Safety & Correctness)
- **Quaternion bake preservation (`operators/bake.py`):** Baked `QUATERNION` objects now keyframe `rotation_quaternion` directly with hemisphere sign continuity instead of inserting `rotation_euler` and flipping modes back. Also preserves rigged camera `lens` keyframes.
- **Zero-mutation cancelled bake (`operators/bake.py`):** Moved `use_fake_user = True` after preflight constraint and shear validation; preflight now also checks constraints on `SM_Rig_*` ancestors.
- **`AXIS_ANGLE` rotation preservation (`core/animation/anim_utils.py`):** `ensure_euler_mode()` now converts `AXIS_ANGLE` losslessly to `XYZ` Euler.
- **`USER_OWNED` Action protection (`core/animation/anim_utils.py`):** `clear_object_animation()` no longer detaches Actions flagged as `"USER_OWNED"`.
- **`PRO56` loop control (`operators/apply.py`):** `cfg["loop"] = bool(props.loop)` — stops hidden `auto_loop` default from forcing loops on Pro 56 motions.

### Fixed (P1 Ownership, Geometry Nodes & Presets)
- **Camera quality:** Restricted `Noise` range on `cam_handheld` (plus exposed missing `duration` control), continuous `prev_euler` unwrapping on `cam_crane`, rest-lens preservation + focal/clip clamps on `cam_dolly_zoom`.
- **Instance-scoped Magic FX:** Removed scene-wide `_remove_fx_by_id()` singletons from `bubbles_on_path`, `wave_landscape`, and `soft_balls`. Added `UID_TAG` + `DATA_TAG` datablock ownership across `follow_curve`, `bubbles_on_path`, `the_tornado`, `ripples`, `wave_landscape`, `soft_balls`, `projector`, `easy_grid`, and `trail_gen`.
- **Subdivision safety (`core/scene/quality.py`):** Added `clamp_subdiv_level()` (max 250k faces) and replaced hardcoded `Subdiv Level = 5` in `good_shapekeys`.
- **Safe empty selection:** `auto_animate` now warns instead of silently animating an entire active collection.
- **GN versioning & local safety:** `new_gn_group(reuse=True)` validates `GN_VER_TAG`; `remove_gear()` and `clear_fx_on_object()` guard with `ownership.is_local()`.
- **Core unification:** Deduplicated `get_action_fcurves`/`find_fcurve` (`anim_utils.py`), GN socket helpers (`gn_utils.py`), and `pro_library.py` helpers; integrated `ownership.Transaction` (with property/parent journaling) and `layers.get_stage_insertion_target()` into `apply.py`; expanded `ownership.is_action_in_nla()`, Action fingerprinting (Bezier handles & modifier params), and single foreign-slot detection; added hierarchy-aware `get_hierarchy_world_bbox_info()` and `get_foot_offset()`.
- **Preset refinements:** Every-frame `LINEAR` sampling for `wave_line` and `auto_animate`; `orbit_ring` preserves `rest_rot.z` and respects `direction`; `radial_burst`, `flip_in`, `spin_in`, and exits preserve non-unit and mirrored `rest_scale`; `drop_bounce`, `squash_jump`, and `prd_drop_settle` use hierarchy-aware `foot`.
- **UI & Undo:** Cached live FX discovery in `ui/main_panel.py`, removed silent `[:8]` custom preset truncation and added total count in `ui/preset_panel.py`, routed `play_preview` through `compat.play_animation_safe()`, added `UNDO` to `load_preset`, and warned on non-SM Actions in `retime`/`reverse_motion`/`toggle_loop`.

### Preserved
- `id = "snap_motion"`, all 16 public operators, all 7 UI panels, all 109 active presets, all 15 unregistered functions, all 9 `core/*.py` shims, deprecated UI toggle properties, and custom JSON preset compatibility.

## [3.2.0] — 2027-01-02
### Architecture
- Reorganized `core/` into responsibility-based subpackages: `core/animation/`, `core/physics/`, `core/scene/`, `core/composition/`, `core/geometry_nodes/`, `core/presets/` (backward-compatible shims retained at every original `core/*.py` path).
- Split `properties.py` into `properties/` (`animation`, `physics`, `stagger`, `preset`, `scene` mixins composed into `SnapMotionSettings` with identical identifiers).
- Split `operators.py` into `operators/` (`apply`, `update`, `clear`, `preview`, `bake`, `retime`, `preset_management`, `physics_controls`) preserving all public `snap_motion.*` operator IDs.
- Split `ui.py` into `ui/` (`main_panel`, `timing_panel`, `physics_panel`, `stagger_panel`, `preset_panel`, `playback_panel`, `catalogue_panel`).
- Added `catalogue/` (`metadata.py`, `registry.py`) ready for future 4-category catalogue expansion without adding unapproved placeholder entries.
- Cleaned up root `__init__.py` entry point and added `scripts/` build/validation tools + `docs/`.

### Fixed
- **PRO56 Timing & Feel controls:** `ui/timing_panel.py` now accurately exposes and contextually enables `Direction` and `Ease` for Pro 56 motions instead of falling back to Magic FX controls.
- **`Update` start-frame drift:** `operators/apply.py` records `last_start_frame` and `operators/update.py` (`snap_motion.reapply`) preserves it (falling back to the active rig's `min_frame`) even when `Playhead` is ON.

### Preserved
- Original SnapMotion identity, `id = "snap_motion"`, all `Scene.snap_motion` properties, all custom JSON presets, all 53 classic/Magic FX presets, all 56 Pro motion behaviours, all 15 unregistered preset functions, and all 3.1.0 physics & data-loss protections.

## [3.1.0] — 2027-01-02
- Closed-form `core/physics.py` engine (spring, ring, bounce_timeline, bounce), Material Feels (`Soft`, `Snappy`, `Bouncy`, `Heavy`, `Jelly`), every-frame linear sampling for Pro physics, loop wave rounding, `Update` (`snap_motion.reapply`), classic `OVERLAP` stagger, and modular sub-panels.
