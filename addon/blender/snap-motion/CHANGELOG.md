# Changelog — SnapMotion

## 2.0.1
- Path Stream: seamless loop (`Slots Per Loop` + `Loop Frames` replace `Speed`), correct alignment on any path, `Center Slow` now slows the centre, path-relative `Helix Offset`, proportional sizing for small products, path kept on re-apply, thick curves work as products.
- Physics: floor friction spin direction fixed, drop squash peaks are keyed, gravity now changes drop duration.

## 2.0.1 (UI Audit Remediation & Hardening)
- **Live Procedural Motion Mode (`core/animation/live_procedural.py`, `properties/`, `ui/timing_panel.py`):** Added debounced (`0.08s`) `Live` toggle (`live_procedural`, default ON) so tweaking any timing, direction, easing, or physics slider automatically regenerates the active motion in place while preserving its exact start frame—making classic & Pro presets behave procedurally alongside the Geometry Nodes FX. Safely skips during `Add on Top`, cancels pending timers on `unregister()`, and preserves `Auto-Play` state.
- **Physics Core Audit fixes (`core/physics/`):**
  - `rigid_body.py:solve_rigid_kick`: Added `half_height` support plane (eliminates COM floor sinking), true body-frame rotational contact impulse $\Delta\omega = I^{-1}(r \times (J_n + J_t))$ removing the hardcoded `0.25` lever arm, resting-contact threshold (`v_rest = 5*g*dt`) to kill micro-bounce jitter, linear contact-time backtracking, and `max_omega` sanity clamp.
  - `materials.py:estimate_mass`: Switched objects > 1 m to a thin-shell volume model (3 cm wall) so 5 m furniture isn't 50+ tonnes, and lowered `min_mass` from `50 g` to `1 g`.
  - `integrators.py:harmonic_oscillator`: Widened critical-damping tolerance from `1e-4` to `1e-3` to prevent `1/(r2-r1)` cancellation.
  - `engine.py`: Fixed `settle_window(start=1.0)` divide-by-zero, unified default `start=0.72`, removed `ring()` phase discontinuity and raised damping factor, lowered `bounce_timeline()` default `contact` from `0.07` to `0.015`, smoothed `bounce()` air/hit boundary transitions, and documented abstract `stiffness`.
  - `feels.py`: Exported `get_feel()` returning full SI material dict (density, friction, drag).
  - `rigid_body.py`: Damped pendulum period $T_d = T_0/\sqrt{1-\zeta^2}$; `solve_ballistic_drop` preserves `sz_air` on contact entry; `solve_squash_jump` removes redundant `norm_scale` cancellation and derives physical phase durations.
  - `presets/exits.py`: Wired `floor_z` and `half_height` in `kick_away`.
  - Added RK4 bisection contact root-finding (`_bisect_contact_rk4`) and drag-aware reference impact velocity in `solve_ballistic_drop` (M5), attractor capture clamping (M10), 2nd-order fixed-point drag corrector in `verlet_step` (L5), and safe viewport playback pause before `bake_rigs`, `retime`, `reverse_motion`, and `toggle_loop`.
- **Crash prevention (`ui/main_panel.py`, `presets/__init__.py`):** Guarded `by_id.get()` for missing preset IDs and empty categories; centralized FX modifier display label normalization (`_fx_display_label`); returned `()` for unknown categories instead of falling back silently to `MAGIC_15`.
- **Unified metadata gating (`presets/__init__.py`, `ui/timing_panel.py`, `ui/physics_panel.py`):** Added shared `resolve_timing_controls()` and `get_physics_controls()` helpers plus `CLASSIC_PHYSICS_CONTROLS` so classic physics presets (`swing_in`, `pendulum`, `impact_shake`, `squash_jump`, `kick_away`) and Pro motions (`prd_drop_settle`, `pos_mag_attract`, `pos_mag_repulse`) accurately enable/disable `Material Presets`, `physics_material`, `World Physics` (`gravity`, `air_drag`, `friction`), `Spring`, `Bounce Settings`, `Loop Motion`, and `Reverse`.
- **Safe preset management (`operators/preset_management.py`, `core/presets/preset_store.py`):** Added confirmation dialog (`invoke_confirm`) on `snap_motion.delete_preset`, rejected blank names on `save_preset`, included `st_size` in the `list_presets()` cache signature, and guarded empty `bpy.utils.user_resource("CONFIG")` paths in `get_preset_dir()` / `list_presets()` (caught by Blender 5.2 LTS headless testing).
- **Property labels & UI consistency (`properties/`, `ui/main_panel.py`):** Aligned `auto_loop` label (`Auto-Loop`), `loop` label (`Loop Motion`), generalized `reverse` tooltip, and disabled `Re-apply` button when `Add on Top` (`stack_layer`) is enabled to match `poll()`.
- **Registration hardening (`__init__.py`, `properties/__init__.py`, `operators/__init__.py`, `ui/__init__.py`):** Added partial-registration rollback and idempotent `unregister()`.

## 2.0.0
- Re-numbered as **SnapMotion 2.0.0** (consolidates the `3.x` history below, including Ring Fan 3.9.0 rebuild and Ripple Floor 3.8.1 fixes).
- **Path Stream v3 (rebuilt from `motion-path.webm` reference):**
  - Replaced wiggly S-curve with a sleek diagonal arched ribbon (bottom-left → top-right) sized tightly so 13 overlapping instances read as a continuous sculpted ribbon.
  - Replaced stubby `sin(pi·u)` bell taper with a smooth-tip Tukey plateau (`0.0` at both ends with tip culling and a broad full-scale hero center).
  - Locked corkscrew tumble directly to curve factor `u` (`Twist Turns = 1.25`, `Twist Start = -0.35`, `Tilt Angle = 0.26`, `Spin Speed = 0.0`, `Helix Offset = 0.0`) with flip-free `pivot_axis='Y'` tangent alignment so every bottle glides seamlessly through the previous bottle's exact pose.
  - Added full multi-part product support (children, caps, labels, text), rename-safe live `OBJECT_INFO` re-selection, and `ownership.is_local()` cleanup.
- **Hardcore Real Physics Engine (`core/physics/`):**
  - Added `integrators.py` (classic RK4 with sub-stepping, symplectic Velocity Verlet, semi-implicit Euler, exact 3-regime analytical damped harmonic oscillator, Gauss AGM complete elliptic integral $K(k)$).
  - Added `materials.py` (8 SI physical material presets with real density, restitution, damping ratio, Coulomb friction & drag coefficient + solid-cuboid mass and inertia tensor estimators).
  - Added `rigid_body.py` (nonlinear large-angle pendulum with exact AGM elliptic period, Newtonian ballistic drop with quadratic air drag & volume-preserving contact squash, squash jump with drag & spring recovery, 3D Euler rigid-body tumble with unit-quaternion RK4 & Coulomb floor bounce, Plummer-softened inverse-square attractor/repulsor ODE, and inertia-tensor modal vibration frequencies).
  - Added World Physics controls (`gravity`, `air_drag`, `friction`, `physics_material`) and wired real ODE solvers into `Swing In`, `Swing` (Pendulum), `Impact Shake`, `Squash Jump`, `Tumble Out` (`kick_away`), `Drop & Bounce`, `Pull to Center`, and `Magnetic Repulsion`.
  - Fixed all 10 code review findings (version/metadata alignment, Ring Fan `is_local()`/validation/rename-safety, native `AXIS_ANGLE` + camera lens Action tagging in bake, layered Action slot deduplication in retime/reverse/loop, static rotation edit preservation in `layers.py`, `clear_all_sm_motion` cleanup, `gn_utils.py` consistency, Ripple Floor rename deduplication, dead check & unused imports).
- Ripple Floor fixes:
  - Re-apply now uses `gu.clear_fx_on_object()` with `ownership.is_local()` so orphaned meshes and node groups are cleaned up.
  - Set positive `min_val=0.001` on `Wavelength`, `Period`, and `Reach` sockets to avoid divide-by-zero / degenerate smoothstep at `0.0`.
  - Lowered Wave Height cap from `0.1` to `0.078` wavelengths (2nd-order Stokes flat-trough limit, $ka \le 0.5$).
  - Wavelength heuristic now uses the largest middle dimension across all parts (floored at `0.08 * footprint`) so thin straps/wires don't collapse spacing.
  - Re-selecting a ripple surface reads live `OBJECT_INFO` references first so renamed product parts are not dropped.
- Ring Fan fix:
  - Collect Ring Fan Actions from removed helper objects in `clear_fx_on_object()` (guarded by `ownership.is_local()`) so deleting a child part does not orphan the Action.

## 3.9.0
- Ring Fan rebuilt from a frame-by-frame reference: 7 copies unroll from one stack, the ring sweeps and decelerates, then mirrors back (5.28 s loop at default Duration). Radius follows product height and widens if neighbours would touch.
- Multi-part products (all children of the product root, including text) are copied as one unit. Object scale and rotation are now respected.
- Modifier inputs: removed Stagger Lag and Hold Drift; added Start Angle and Closed Scale. Duration now scales the loop length. Re-apply rings made with older versions.

## 3.8.1
- Ripple Floor rewritten: rings follow the product's top-down outline (all parts and child meshes), finer spacing, 1/sqrt(r) decay, calm contact line, sharper crests, 1.43 s loop, sand-water material.
- Modifier inputs are now Wave Height, Wavelength, Period and Reach.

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
