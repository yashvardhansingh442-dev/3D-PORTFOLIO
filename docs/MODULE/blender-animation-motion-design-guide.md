<div align="center">

![Notes](../images/notes.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../../README.md)
![Module](https://img.shields.io/badge/03-ANIMATION_&_MOTION-ff3b1d?style=for-the-badge)

</div>

# Blender Animation and Motion Design: The Complete Research-Style Guide

Pillar 7 of the Blender Pro Journey. This guide explains how animation works, why it works, and how to do it in Blender, in simple language. It mixes practical steps with the science and physics behind motion, so you can *test* ideas instead of guessing.

Shortcuts assume Blender 4.x with the default keymap. Blender changes between versions, so treat menu names as guides and check the official manual if a button has moved.

---

## Table of Contents

1. [What animation really is](#1-what-animation-really-is)
2. [The science: why still images look like motion](#2-the-science-why-still-images-look-like-motion)
3. [Timing, spacing, and frame math](#3-timing-spacing-and-frame-math)
4. [Blender's animation workspace and editors](#4-blenders-animation-workspace-and-editors)
5. [Keyframes: the basics](#5-keyframes-the-basics)
6. [The Dope Sheet and Timeline](#6-the-dope-sheet-and-timeline)
7. [The Graph Editor in depth](#7-the-graph-editor-in-depth)
8. [The 12 principles of animation in Blender](#8-the-12-principles-of-animation-in-blender)
9. [A professional animation workflow](#9-a-professional-animation-workflow)
10. [Object animation recipes with real physics](#10-object-animation-recipes-with-real-physics)
11. [Camera animation](#11-camera-animation)
12. [Motion graphics and typography](#12-motion-graphics-and-typography)
13. [Looping and cycles](#13-looping-and-cycles)
14. [Constraints, drivers, modifiers, shape keys](#14-constraints-drivers-modifiers-shape-keys)
15. [Animating with Geometry Nodes and shaders](#15-animating-with-geometry-nodes-and-shaders)
16. [Character animation basics: walk, run, acting](#16-character-animation-basics-walk-run-acting)
17. [Sound and rhythm](#17-sound-and-rhythm)
18. [The NLA Editor: reusing and layering animation](#18-the-nla-editor-reusing-and-layering-animation)
19. [Research methods: study real motion like a scientist](#19-research-methods-study-real-motion-like-a-scientist)
20. [Troubleshooting table](#20-troubleshooting-table)
21. [Shortcut cheat sheet](#21-shortcut-cheat-sheet)
22. [Practice roadmap tied to the 21 projects](#22-practice-roadmap-tied-to-the-21-projects)
23. [Reading and study list](#23-reading-and-study-list)

---

## 1. What animation really is

Animation is **change over time**. Anything that can change can be animated: position, rotation, scale, color, light strength, shape, camera focus, even a material's roughness.

In Blender, almost every number you can see in the interface can be animated. A field that turns **yellow** has a keyframe on the current frame. A field that turns **green** has animation, but no keyframe on this exact frame.

### The three jobs of an animator

1. **Decide what moves** (the idea and the design).
2. **Decide when it moves** (timing).
3. **Decide how it moves** (spacing and style).

Beginners spend all their time on the first job and get stuck. Professionals spend most of their effort on timing and spacing.

### Two big families

| Type | Goal | Examples |
|---|---|---|
| **Character and object animation** | Believable life and weight | Bouncing ball, walk cycle, acting shot |
| **Motion design (motion graphics)** | Clear communication and style | Logo reveal, kinetic type, product ads, loops |

They use the same tools. The difference is the goal: *life* versus *message*.

---

## 2. The science: why still images look like motion

You do not need to memorize this, but knowing it helps you make smart choices.

### Persistence of vision and the phi phenomenon

When you see a quick series of still images, your brain fills the gaps and perceives motion. Researchers describe this mainly through the **phi phenomenon** (apparent movement between flashes) and **beta movement**. The old idea of "persistence of vision" alone is now considered an incomplete explanation, but the practical result is the same: show images fast enough with small enough changes, and the brain builds smooth motion.

### Frame rate (frames per second, fps)

| fps | Common use |
|---|---|
| **24** | Film standard, "cinematic" feel, most animated films |
| **25** | PAL television regions |
| **30** | Web video, some TV |
| **60** | Smooth screen motion, games, UI, sports |

**Rule of thumb:** pick the frame rate first and never change it halfway. Changing fps after animating changes every timing.

### Animating "on ones" and "on twos"

- **On ones:** a new drawing or pose every frame. Very smooth, used for fast action and camera moves.
- **On twos:** a new pose every two frames (12 poses per second at 24 fps). This is common in hand-drawn and stylized animation. It has a distinct look.
- Many modern stylized 3D productions use twos on purpose for style. In Blender you can get this with **Stepped** interpolation or a Stepped Movement F-curve modifier.

### Motion blur

Real cameras blur moving objects because the shutter stays open for part of each frame. Adding motion blur in render settings makes fast motion look natural and hides small timing jumps. Too much blur makes things muddy.

### Persistence of attention

Viewers notice **change**. A still object that suddenly moves grabs attention. Use this on purpose: the thing that moves first or most is what the viewer looks at.

---

## 3. Timing, spacing, and frame math

These two words are the heart of animation.

- **Timing:** *how many frames* an action takes.
- **Spacing:** *how far apart* the object is on each of those frames.

The same motion with different timing or spacing feels completely different.

### Frame math

```
frames = seconds × fps
seconds = frames ÷ fps
```

At 24 fps: 1 second = 24 frames, half a second = 12 frames, a blink ≈ 4 to 6 frames.

### Spacing patterns

| Spacing | Looks like | When to use |
|---|---|---|
| **Even (linear)** | Robotic, constant speed | Conveyors, spinning wheels, mechanical loops |
| **Ease out (slow at the end)** | Object settles or stops gently | Things coming to rest |
| **Ease in (slow at the start)** | Object builds speed | Things starting up, falling |
| **Ease in and out** | Natural start and stop | Most movement of living or heavy things |
| **Fast then sudden stop** | Impact, snap | Hits, stingers |

### Speed teaches weight

- **Heavy objects:** slow to start, slow to stop, less bounce.
- **Light objects:** quick to start and stop, more bounce, more overshoot.

### A tiny math lab: real physics gives you real timing

Instead of guessing, use physics to start from believable numbers.

**Falling object (ignoring air):** time to fall a height `h`:

```
t = √(2h ÷ g)     where g ≈ 9.81 m/s²
```

- Drop from 1 m: t ≈ 0.45 s ≈ **11 frames** at 24 fps.
- Drop from 2 m: t ≈ 0.64 s ≈ **15 frames**.
- Drop from 4 m: t ≈ 0.90 s ≈ **22 frames**.

**Pendulum period** for length `L`:

```
T = 2π √(L ÷ g)
```

- L = 1 m: T ≈ 2.0 s ≈ **48 frames** for a full swing back and forth.
- L = 0.25 m: T ≈ 1.0 s ≈ **24 frames**.
- Longer pendulum = slower swing. This is why a tall grandfather clock ticks slowly.

**Bouncing ball energy loss:** each bounce reaches a fraction of the previous height. A tennis ball keeps about 55 to 75 percent of its *height* on a hard floor (varies with surface). If bounce 1 reaches 1 m, bounce 2 reaches about 0.6 m, bounce 3 about 0.36 m. This is a **geometric sequence**, and the time between bounces shrinks by the square root of the same ratio.

**Experiment:** build a 3-bounce ball with these numbers, then build one with random numbers. Show both to a friend. Most people can feel which one is "right" without knowing why. That is the point of using physics.

---

## 4. Blender's animation workspace and editors

Open the **Animation** workspace tab at the top of Blender. It gives you a camera view, a 3D viewport, a Dope Sheet, and a Timeline.

### Key editors

| Editor | What it does | Use it for |
|---|---|---|
| **3D Viewport** | See and pose objects | Making poses |
| **Timeline** | Play, scrub, and set start/end | Quick navigation |
| **Dope Sheet** | See all keyframes as dots | Moving and timing keys |
| **Graph Editor** | See motion as curves | Fixing spacing and polish |
| **NLA Editor** | Stack and reuse actions | Cycles, layers, game clips |
| **Video Sequencer** | Edit and add sound | Audio sync and final edits |
| **Properties Editor** | Frame range, fps, render | Project settings |

### Set up the project first

1. Go to **Output Properties**. Set **Frame Rate** (24 is a good default).
2. Set **Frame Start** and **Frame End**. Use the Timeline's range fields.
3. Choose **Resolution** (for example 1920 by 1080).
4. Save the file with a clear name.

### Useful playback controls

| Action | Key |
|---|---|
| Play / pause | `Space` |
| Jump to start / end | `Shift + Left` / `Shift + Right` |
| Next / previous frame | `Right` / `Left` |
| Next / previous keyframe | `Up` / `Down` |
| Reverse play | `Shift + Ctrl + Space` |
| Scrub | click and drag in the Timeline |

**Tip:** In Timeline > Playback, set **Sync** to *Sync to Audio* only when working with sound. For checking motion, *Play Every Frame* gives accurate timing on slower computers.

---

## 5. Keyframes: the basics

A **keyframe** stores a value at a specific frame. Blender calculates ("interpolates") everything in between.

### Inserting keyframes

| Method | How |
|---|---|
| **Quick key** | Hover over the 3D viewport, press `I` (Blender 4.1 and later inserts by your keying set preference, default Location, Rotation, Scale and others) |
| **Single property** | Hover over a field in the Properties panel and press `I` |
| **Remove key** | Hover and press `Alt + I` |
| **Auto Keying** | Click the record button in the Timeline. Every change now inserts a keyframe automatically |

### Auto Keying: helpful but risky

- Helps you work fast because you just move things.
- Dangerous because you can accidentally key unwanted changes.
- Turn it off when you only want to adjust the scene layout.

### Keying sets

You can choose *what* gets keyed: Location, Rotation, Scale, Location & Rotation, Visual Transform, and more. Setting this in the Timeline's Keying popover saves time and keeps animation clean.

### Your first animation: sliding box (Project 2)

1. Add a cube. Set frame 1. Press `I` and choose Location.
2. Go to frame 24. Move the cube along X. Press `I` again.
3. Press `Space` to play.
4. The cube slides with the default **Bezier** interpolation (it eases in and out).
5. Open the **Graph Editor** to see the smooth S-curve. That curve *is* the motion.

### Interpolation modes

| Mode | Behavior | Typical use |
|---|---|---|
| **Constant (stepped)** | Holds value until the next key, then jumps | Blocking poses, stop-motion look |
| **Linear** | Constant speed | Mechanical, loops |
| **Bezier** | Smooth with adjustable handles | Almost everything natural |
| **Sine, Quad, Cubic, Quart, Quint, Expo, Circ** | Easing curves of different strength | Motion graphics easing |
| **Back, Bounce, Elastic** | Overshoot, bounce, spring | Playful motion graphics (use gently) |

Change interpolation: select keys, press `T` in the Dope Sheet or Graph Editor.

---

## 6. The Dope Sheet and Timeline

The Dope Sheet shows a row for each animated property and a diamond for each keyframe. It is the best place to work on **timing**.

### What you can do

- **Move keys in time:** select and press `G`. Hold `Ctrl` to snap to whole frames.
- **Scale timing:** select several keys and press `S` to stretch or squeeze the action around the current frame.
- **Copy and paste poses:** `Ctrl + C` and `Ctrl + V`. Paste with *Flipped* to mirror a pose (very useful for walk cycles).
- **Duplicate keys:** `Shift + D`.
- **Hold a pose:** copy the same key a few frames later, so the object stays still.
- **Delete keys:** `X`.
- **Insert a keyframe at the current frame:** `I` while the cursor is in the Dope Sheet (it keys selected channels).

### Handy view options

- **Only Show Selected:** shows channels only for selected objects. Keep it on.
- **Show Sliders:** lets you change values right in the channel list.
- **Markers (`M`):** flag key moments such as "impact", "beat", or "camera cut".
- **Action Editor mode:** manages different actions (animation clips) on one object.

### Pose-to-pose habit

Work in the Dope Sheet to place key poses, adjust timing by moving keys, and only then open the Graph Editor to refine the curves.

---

## 7. The Graph Editor in depth

The Graph Editor turns animation into **curves**. Time is horizontal, value is vertical. A steep curve means fast motion. A flat curve means slow or still.

### Reading curves

| Curve shape | Motion |
|---|---|
| Straight diagonal | Constant speed |
| S-shape | Ease in and out |
| Flat line | Holding still |
| Peaks and valleys | Back-and-forth motion |
| Sharp corner | Sudden change of direction (bounces and impacts) |
| Smooth hill | Natural arc or swing |

### Handle types (`V`)

| Handle | What it does |
|---|---|
| **Automatic Clamped** | Default. Smooth and avoids overshoot. |
| **Automatic** | Smooth, may overshoot. |
| **Vector** | Points toward neighbors. Makes sharp, linear-ish corners. |
| **Aligned** | Handles stay in a straight line. Smooth but adjustable. |
| **Free** | Handles move independently. Full control, risky. |

### Everyday Graph Editor moves

- `Home`: frame everything. `Numpad .`: frame selected.
- `Shift + H`: hide other channels (isolate one curve). `Alt + H`: reveal.
- `Ctrl + click` on the eye icons or use channel visibility to compare curves.
- `Shift + E`: set **extrapolation** (Constant, Linear, Make Cyclic).
- `Shift + T` or the **Normalize** option: scale curves to the same range so you can compare them.
- Use **Only Selected Keyframe Handles** to stop clutter.

### Shaping motion with curves

**Making something feel heavy:** make the curve slow at the start and sharp when it lands.
**Making something snappy:** steep curve in the middle, flat at both ends.
**Adding overshoot:** let the curve rise slightly above the final value, then settle back (the object passes its target and returns).
**Settling:** use a decaying wave. Each swing is smaller than the last.

### Graph Editor tricks

- **Fix floaty feel:** tighten the ease-out; put the strongest speed right before impact.
- **Remove jitter:** use **Key > Clean Keyframes** or **Smooth Keys** (in Key > Smooth).
- **Reduce keyframes:** **Key > Clean Channels** or **Decimate** after baking motion.
- **Bake motion:** **Key > Bake Action** (in the Object menu in the 3D viewport) converts constraints or physics into plain keys.

### F-curve modifiers

Select a curve, open the **Modifiers** tab in the sidebar (`N`), and add one:

| Modifier | Use |
|---|---|
| **Cycles** | Repeats animation forever. Needed for loops. |
| **Noise** | Adds natural shake, handheld camera, flickering. |
| **Generator** | Make a mathematical curve. |
| **Built-in Function** | Sine waves for floating, breathing, pulsing. |
| **Limits** | Cap the min and max value. |
| **Stepped Interpolation** | Makes motion step on twos or threes for style. |

**Quick trick:** For a floating object, add a **Built-in Function** (Sine) to the Z location curve. Change amplitude (how high) and phase multiplier (speed).

---

## 8. The 12 principles of animation in Blender

These come from the classic animation book *The Illusion of Life* by Frank Thomas and Ollie Johnston (Disney animators), 1981. They apply to 2D, 3D, and motion graphics.

### 1. Squash and stretch

Shapes deform to show flexibility and speed. Keep **volume** roughly constant: if it gets taller, it gets thinner.

**In Blender:** scale the ball in Z and inversely in X and Y. For a 2:1 stretch use scale Z = 1.4 and X and Y = about 0.85. Do not squash rigid objects such as metal.

### 2. Anticipation

A small opposite movement before the main action. A jump begins with a crouch.

**In Blender:** add a key where the object moves slightly backwards or down 3 to 6 frames before the action. Bigger action needs bigger anticipation.

### 3. Staging

Present the idea so it is clear. One main action at a time.

**In Blender:** use camera framing, lighting contrast, and silhouette. If two things move at once, the viewer misses one.

### 4. Straight ahead and pose to pose

- **Straight ahead:** animate frame by frame in order. Good for fluid, chaotic things (fire, hair, splashes).
- **Pose to pose:** plan key poses, then fill in. Good for acting and control.

**In Blender:** most animators use pose to pose with the Dope Sheet. Simulations are straight ahead by nature.

### 5. Follow-through and overlapping action

Parts keep moving after the main body stops, and different parts move at different speeds.

**In Blender:** offset keys on tails, ears, antennas, cloth, and hair by 2 to 4 frames. Use the Dope Sheet to slide those channels later.

### 6. Slow in and slow out (ease in and ease out)

More frames near the start and end of an action, fewer in the middle.

**In Blender:** Bezier interpolation does this by default. Adjust handles in the Graph Editor.

### 7. Arcs

Natural motion follows curved paths.

**In Blender:** turn on **Motion Paths** (Object Properties > Motion Paths > Calculate). Check that paths are smooth arcs, not zig-zags.

### 8. Secondary action

Small actions that support the main one. A character walking while swinging arms.

**In Blender:** add them on separate channels and keep them subtle so they do not compete.

### 9. Timing

Frame count decides weight, mood, and speed.

**In Blender:** test alternate versions by scaling keys with `S` in the Dope Sheet. Compare 12-frame and 16-frame versions.

### 10. Exaggeration

Push poses and timing further than reality to read clearly.

**In Blender:** try increasing the key pose by 20 percent. If it still feels natural on playback, keep it.

### 11. Solid drawing (solid posing in 3D)

Good volume, weight, balance, and silhouette.

**In Blender:** check poses from multiple angles and in a plain silhouette view. Avoid "twins" (both sides of the body doing the same thing).

### 12. Appeal

Characters and motion that people enjoy watching. Clear shapes, readable design, and personality.

**In Blender:** simplify. Remove random movement. Make every motion say something.

---

## 9. A professional animation workflow

Professional animators follow stages. Each stage fixes one type of problem.

### Stage 1: Plan (idea, reference, thumbnails)

- Write the action in one sentence: "A heavy box is dropped and tips over."
- Record **video reference** of yourself doing it or find real footage.
- Sketch 3 to 6 key poses on paper.
- Decide frame count and fps.

### Stage 2: Blocking (key poses only)

- Set key poses on the **extremes**: start, end, highest point, lowest point, impact.
- Switch all keys to **Constant (stepped)** interpolation: select all, `T` > Constant. This shows poses without smoothing hiding problems.
- Check silhouettes and timing.

**Why stepped?** Smooth curves hide bad poses and weak timing. If it reads well while stepped, it will read great when smooth.

### Stage 3: Blocking Plus

- Add breakdowns (in-between poses that define the path) and key overlapping poses.
- Add holds where needed.
- Refine timing by moving whole groups of keys.

### Stage 4: Splining (smooth interpolation)

- Switch to Bezier.
- Open the Graph Editor. Fix curves one channel at a time.
- Remove floating, popping, and sliding.

### Stage 5: Polish

- Add overlap, secondary motion, subtle details (blinks, small shifts).
- Check **arcs** with motion paths.
- Add camera polish.

### Stage 6: Final checks

- Play at real speed many times.
- Watch with the sound off, then with sound on.
- Watch it mirrored and at half speed to expose errors.
- Render a quick Eevee preview.

### Stage 7: Render and deliver

(See Rendering pillar for settings. Save a version before the final render.)

### Feedback habit

Show work early. Ask "What is the character thinking?" or "What is the message?" If viewers describe something different from your intent, adjust timing or staging.

---

## 10. Object animation recipes with real physics

Practice these in order. They map directly to your project list.

### Recipe A: Bouncing ball (Project 1)

Goal: weight, spacing, squash and stretch.

1. Make a ball with a floor.
2. Key frames at 24 fps: start at the top (frame 1), contact with the floor (frame 12), top of the first bounce (frame 22).
3. Make the up motion ease out and the down motion ease in, with the contact frame sharp.
4. Each bounce is lower and shorter: use the geometric sequence from section 3.
5. Add squash at the contact frame and stretch just before and after.
6. Check the arc of motion; the horizontal motion should be constant while vertical eases.
7. Test as a *heavy bowling ball* (little bounce) and a *beach ball* (slow, floaty). Only timing and heights change.

### Recipe B: Pendulum with overlap (Project 3)

1. Parent a weight to an Empty at the pivot. Rotate the Empty only.
2. Key left extreme, center, right extreme using the pendulum period for your chosen length.
3. Each swing is slightly smaller (damping).
4. For overlap, add a second weight on a rope child with a 3 to 4 frame delay.

### Recipe C: Flag wave loop (Project 4)

1. Use a subdivided plane with a Wave modifier, or animate a Simple Deform (Bend) with the Cycles F-curve modifier.
2. Animate the wave **offset** from 0 to a full cycle over the loop length.
3. Set linear interpolation so the wave moves constantly.
4. Match first and last frame by using Cycles.

### Recipe D: Door slam with follow-through

1. Key the door closing quickly with ease-out.
2. Add a tiny bounce back (2 to 3 degrees) after impact.
3. Make the handle lag behind by 2 frames.
4. Add a small camera shake using Noise on the camera's location.

### Recipe E: Pop-in logo (Project 5)

1. Scale from 0 to 1.15, then settle to 1.0 over about 10 to 14 frames.
2. Add a little rotation on the way (5 to 10 degrees).
3. Use **Back** or **Elastic** interpolation, or draw the overshoot manually in the Graph Editor.

---

## 11. Camera animation

The camera is a character. How it moves tells the audience how to feel.

### Basic camera moves

| Move | What it is | Blender method |
|---|---|---|
| **Pan** | Camera rotates left or right | Rotate Z |
| **Tilt** | Camera rotates up or down | Rotate X |
| **Dolly** | Camera moves forward or back | Move along its view axis |
| **Truck** | Camera moves sideways | Move along X |
| **Pedestal** | Camera moves up or down | Move along Z |
| **Orbit** | Camera circles the subject | Parent camera to an Empty at the subject and rotate the Empty |
| **Zoom** | Lens changes | Animate **Focal Length** |
| **Dolly zoom** | Camera moves while the lens counter-zooms | Animate both position and focal length |

### Camera rigs that make life easier

- **Orbit rig:** Empty at the center, camera parented to it. Rotating the Empty orbits the camera. Perfect for turntables (Project 6).
- **Follow Path:** add a Curve, give the camera a **Follow Path** constraint, and animate Offset.
- **Track To:** constrain the camera to always look at an Empty. Move the Empty to steer where it looks.
- **Damped Track:** like Track To but softer.

### Focus and depth of field

- Enable **Depth of Field** in the camera data.
- Pick a **Focus Object** (an Empty) or animate the **Focus Distance** for rack focus.
- Lower **F-Stop** gives a blurrier background. Keep numbers realistic.

### Switching cameras

1. Add multiple cameras.
2. Place a **marker** (`M`) at the frame where the cut should happen.
3. Select the camera, then in the Timeline use **Marker > Bind Camera to Markers** (`Ctrl + B`).

### Camera animation tips

- **Slow camera moves feel professional.** Fast, random movement feels amateur.
- **Add subtle noise** for handheld style, but keep it small.
- **Ease camera moves** just like object motion.
- **Match the move to the emotion:** slow push-in builds tension, quick whip pan creates energy.
- **Avoid moving camera and subject unpredictably at once.** One clear motion at a time.

---

## 12. Motion graphics and typography

Motion graphics communicate. Clean timing, strong contrast, and simple shapes matter more than complex geometry.

### Design rules for motion graphics

1. **Hierarchy:** the most important element moves first and is biggest.
2. **Rhythm:** use consistent timing (for example, every element enters 4 frames after the last).
3. **Easing:** never use linear for entrances. Use ease-out for things entering and ease-in for things leaving.
4. **Breathing room:** hold the final frame long enough to read (a rule of thumb is about 0.3 seconds per word, plus extra time for the eye to settle).
5. **Limit the palette:** 2 to 4 colors.
6. **Consistency:** reuse the same easing style across the whole piece.

### Kinetic typography (Project 10)

1. Add text: `Shift + A > Text`. Edit with `Tab`.
2. Convert to mesh if you want per-letter animation (`Object > Convert > Mesh`, then separate by loose parts `P > By Loose Parts`).
3. Animate letters with staggered offsets. Select letter keys in the Dope Sheet and move each by 1 to 2 frames.
4. Better: use **Geometry Nodes** to split text into instances and offset animation by index (see section 15).
5. Add motion variety: scale pop, slide, rotate, then settle.

### Logo reveal ideas (Project 5 and beyond)

- **Scale pop with overshoot.**
- **Mask reveal:** animate a plane moving across the logo, using material transparency or a Boolean.
- **Particle assemble:** use Geometry Nodes to move points to the final shape.
- **Light sweep:** animate an emission strip across a glossy logo.

### Easy motion-graphics building blocks

- **Shape layers:** circles, rounded rectangles, and lines built from simple meshes or curves.
- **Curve drawing animation:** on a curve object, animate **Bevel > Start/End Factor** to draw the line along its length.
- **Wipes and transitions:** animate an object's scale or a mask.
- **Counters:** use drivers or a Python expression to show changing numbers.

### Easing cheat sheet for motion design

| Element | Interpolation |
|---|---|
| Entrance (slides in) | Ease-out (Cubic or Quint) |
| Exit (leaves) | Ease-in |
| Emphasis pop | Back or custom overshoot |
| Looping ambient motion | Sine or linear |
| Playful spring | Elastic, softly |

### Pace and length

- Social media loops: 3 to 10 seconds.
- Logo stingers: 2 to 5 seconds.
- Product shots: 5 to 15 seconds.
- Keep it **short and tight** until the idea works.

---

## 13. Looping and cycles

A perfect loop has the first and last frame matching so the animation can repeat without a jump.

### Rules of a loop

1. **The last frame equals the first frame in pose, but you do not render both.** Render frames 1 to N-1 (or set the end frame to one before the repeat) to avoid a duplicate frame that causes a stutter.
2. **Match velocity, not only position.** Use the Graph Editor so the curve has the same slope at the end and the start.
3. **Use the Cycles modifier:** `Shift + E > Make Cyclic` on the curves. Blender repeats the pattern automatically.

### Types of loops

- **Turntable (rotation 0 to 360 degrees):** use **Linear** interpolation so speed is constant.
- **Walk cycle:** the pose at the end equals the pose at the start; the body moves forward over the cycle.
- **Float and bob:** sine wave on position.
- **Texture scroll loop:** animate a texture's mapping location by exactly one tile.
- **Particle loops:** simulations need special care. Use a cached sim with a seamless blend, or design the loop with Geometry Nodes.

### Seamless loop checklist (Project 18)

- [ ] Frame range is exact (for example, 1 to 240 for a 10 second loop at 24 fps).
- [ ] All animated channels have matching start and end values and slopes.
- [ ] Cycles modifier applied to each channel.
- [ ] Light and material animations also loop.
- [ ] No simulation drift.
- [ ] Preview with the playback set to loop.

---

## 14. Constraints, drivers, modifiers, shape keys

These are the "smart" tools. They let one thing control another.

### Parenting

Parent objects when they should move together. Parent a wheel to a car body, or a lamp head to its arm. Move the parent and all children follow. Use an **Empty** as a control object to keep things organized.

### Constraints (Object Constraints tab)

| Constraint | Use |
|---|---|
| **Track To / Damped Track** | Aim a camera, light, or eye |
| **Copy Rotation/Location/Scale** | Make one object follow another |
| **Child Of** | Temporary parenting (grab and release) |
| **Follow Path** | Move along a curve |
| **Limit Location/Rotation/Scale** | Keep movement in bounds (doors, hinges) |
| **Stretch To** | Squash and stretch for tails, tentacles |
| **Floor** | Keep objects above a floor |
| **Transformation** | Link one property to another |

### Drivers

A **driver** controls one property using another or a math formula.

**To add one:** right-click a property > **Add Driver**.

Examples:

- A gear rotating at one-third the speed of another: use `var * 3` or `var / 3`.
- A door light turning on when the door angle is more than 20 degrees.
- A simple mechanism: one slider controls a piston and a gear together.

Drivers are essential for **rigs**, **gears**, and **procedural motion**.

### Modifiers that animate

| Modifier | Animation use |
|---|---|
| **Wave** | Flags, water surfaces |
| **Simple Deform** | Bend and twist motion |
| **Displace** | Animated textures create moving surfaces |
| **Cast** | Morph shape toward a sphere |
| **Array with Object Offset** | Spirals and repetition |
| **Build** | Reveal geometry over time |
| **Mask** | Show or hide parts using vertex groups |

### Shape keys

Shape keys store different shapes of one mesh. Animate the **value slider** from 0 to 1 to morph between shapes.

- Use them for smiles, blinks, muscle bulges, and morphing logos.
- Combine with drivers (for example, a bone rotation triggers a bulge).

### Relative vs absolute thinking

If something should happen in the same way every time (gear ratios, linked motion), use **constraints or drivers**. If it should be artistic and timed, use **keyframes**. Mix both.

---

## 15. Animating with Geometry Nodes and shaders

### Geometry Nodes animation

- **Scene Time** node outputs the current frame and seconds. Plug it into nodes for continuous animation.
- **Index-based delays:** use the `Index` node, multiply by an offset, and subtract from time. Each instance then animates slightly later (great for waves and text).
- **Noise texture with time:** animate the W input for flowing, organic motion.
- **Simulation Zones:** store state frame to frame for particles, growth, and trails. Remember to bake to disk for repeatability.
- **Keyframing inputs:** you can keyframe group input values from the modifier panel (hover and press `I`).

### Shader animation

Animate:

- **Emission strength** for pulsing lights and neon flicker.
- **Texture mapping location** for flowing water, scrolling patterns, and energy effects.
- **Mix factors** for reveals, color changes, and burn-in.
- **Noise W value** for evolving 4D textures (lava, plasma, smoke).

### Driver-free quick tip

In the shader or geometry node editor, use the **Value** node and keyframe it. It becomes your "animation knob" for the entire node tree.

---

## 16. Character animation basics: walk, run, acting

You do not need a rig to learn the ideas, but you need one to animate characters in practice (see the Rigging pillar). Use a simple rig such as a Rigify human or a free rig.

### Walk cycle key poses

A walk is built from four main poses per step, repeated for each leg.

| Pose | What happens |
|---|---|
| **Contact** | Front heel touches the ground, legs at widest stride |
| **Down (recoil)** | Body lowers, weight settles on the front leg |
| **Passing** | Back leg swings past, body at a middle height |
| **Up (high point)** | Body pushes up and forward over the leg |

Then mirror to the other leg.

**Typical timing at 24 fps:** about **24 frames for a full cycle (two steps)** gives a normal walk. Fewer frames is faster (a brisk walk), more is slower (a tired walk). Each step is half the cycle.

### Walk cycle steps in Blender (Project 7)

1. Key the **contact pose** at frame 1, copy it to frame 13 (mirrored, using paste flipped) and frame 25 (same as frame 1).
2. Add the **passing pose** at frames 7 and 19.
3. Add **down** and **up** poses between contacts and passings.
4. Make the body move **up and down** twice in a cycle (once per step).
5. Add **hip rotation**, **shoulder counter-rotation**, and **arm swing** (arms swing opposite to the legs).
6. Add **head stability** (the head moves less than the hips).
7. Apply **Cycles modifier**. Move the character forward using a Path or by animating the root (see below).

### In-place vs moving walks

- **In place:** the character stays on the spot and the feet slide backward on the floor in the cycle. Needed for games and the NLA.
- **Moving:** the character actually travels. Check for **foot sliding**: the planted foot must not slide. Adjust the forward speed so the foot stays fixed while in contact.

### Run cycle (Project 15)

- Faster, more extreme poses.
- Includes a **flight phase** where both feet are off the ground.
- Typical cycle is about **16 to 20 frames at 24 fps** for a moderate run.
- Lean the body forward more as speed increases.

### Acting shots (Project 14)

- Start from **reference video** of yourself performing the line.
- **Eyes lead:** the eyes move first, then the head, then the body.
- **Thinking takes frames:** add pauses and small shifts.
- **Blink** to mark thought changes (about 4 to 6 frames).
- **Hold poses** for clarity. Avoid constant motion.
- Use **contrast**: fast action next to still moments.

### Lip sync (Project 12)

- Animate **mouth shapes** (phonemes) on major sounds. Beginners can start with about 5 to 7 basic shapes.
- Key the jaw first, then lips and corners.
- Mouth poses **lead the sound slightly** (a frame or two early).
- Do not over-animate. Hit the strong consonants and open vowels.

### Parkour and heavy action (Project 16)

- Plan the **center of mass** path. A good arc makes the jump believable.
- Use strong **anticipation**, **extremes**, and a sharp **landing** with recoil.
- Add **overlapping action** for clothing and loose parts.

---

## 17. Sound and rhythm

Sound and motion belong together. Good sync can make average animation feel great.

### Adding audio

1. Switch to the **Video Editing** workspace or any **Video Sequencer** area.
2. `Shift + A > Sound`, and pick your file.
3. Turn on **Sync > Sync to Audio** in the Timeline's Playback popover.
4. Use **Scrubbing** to hear individual frames while dragging.

### Syncing animation to beats

- Find the **frame of each beat** by scrubbing. Place markers (`M`).
- Place keyframes or **impacts** exactly on those markers.
- In motion graphics, a visual hit lands **on the beat or one frame before** (the ear and the eye perceive sync better when the picture is slightly early or exactly at the sound).

### Bake sound to curves (Project 19: Music visualizer)

1. Add a property to animate (for example scale).
2. Keyframe it, then in the **Graph Editor** choose **Key > Bake Sound to F-Curves** (location of the command can vary by version).
3. Choose a **frequency range** (bass, mid, high) so each bake reacts to a different part of the music.
4. Link the baked curve to scale, emission, or geometry nodes using **drivers**.
5. Use the **Limits** and **Smooth** options so motion is not jittery.

### Sound design pairing

- Match **material and weight** with sound (metal hit, soft thud, whoosh).
- Add **whoosh sounds** a few frames before fast movement.
- Layer **ambience** under everything to avoid dead silence.

---

## 18. The NLA Editor: reusing and layering animation

**NLA** stands for Non-Linear Animation. Think of it as a video editor for animation clips.

### Core ideas

- An **Action** is one animation clip (for example, "Walk", "Wave").
- You can **push down** an action into an NLA strip, then create a new action on top.
- Strips can be moved, scaled, repeated, blended, and layered.

### Typical uses

- **Walk cycle repeated:** push down a walk action, repeat the strip many times.
- **Layering:** a base idle plus a wave on top using **Combine** or **Add** blending.
- **Game clips:** export several actions (Idle, Walk, Run) as separate clips.
- **Changing speed:** scale a strip to change timing without editing keys.

### Basic steps

1. Make an animation (action).
2. In the **Dope Sheet > Action Editor**, click **Push Down**.
3. Open the NLA Editor. Your action is now a strip.
4. Use `Shift + A` to add more actions as strips.
5. Adjust strip **blend mode**, **influence**, **repeat**, and **scale** in the sidebar.

**Note:** newer Blender versions (4.4 and later) introduced **slotted actions**, which change how animation data is organized. If you work in a recent version and a panel looks different, check the release notes in the manual.

---

## 19. Research methods: study real motion like a scientist

This section is what makes your animation *informed* instead of random. Treat each animation as a small experiment.

### Method 1: Reference capture

- **Film yourself** performing the action with a phone. Shoot from the side and front, tripod if possible, at 30 or 60 fps.
- Import the video into Blender as a **Background Image** or into the Video Sequencer.
- Step through frame by frame and note the **frame numbers of key poses**.
- Count the frames of each action to find the true timing.

### Method 2: Frame-by-frame analysis

Create a small table for each shot:

| Frame | Pose or event | Notes (weight, arc, overlap) |
|---|---|---|
| 1 | Start | Standing still |
| 8 | Anticipation | Crouch, weight back |
| 12 | Takeoff | Fast push |
| ... | ... | ... |

This is your **animation log**. Use it to copy timing, not poses blindly.

### Method 3: Trace the arc

Draw the path of a key point (a hand, head, or ball) over the reference frames. Compare that arc to Blender's **Motion Path**. If they do not match, adjust.

### Method 4: Controlled experiments

Change **one variable at a time** and compare:

- Timing: 10 vs 14 vs 18 frames.
- Easing: linear vs Bezier vs strong ease-out.
- Overshoot: none vs small vs large.
- Anticipation: none vs 4 frames vs 8 frames.

Render each as a small preview and save them as clearly named files. Watch them in sequence and write down which feels right and **why**.

### Method 5: Measure and compare

- Use the physics formulas from section 3 as baselines.
- Measure real objects: drop a ball from a known height and film it. How many frames did it take? How close is that to the formula?
- Keep a **notebook of numbers**: "tennis ball bounce ratio about 0.6", "my walk cycle takes about 26 frames".

### Method 6: Blind feedback

Show two versions to someone and ask which looks heavier, faster, or happier. Do not explain your intent first. Their answer shows what the motion really communicates.

### Method 7: Study professional work

- Watch a favorite shot **frame by frame** (use a video player that steps frames).
- Write down the number of frames of each major action.
- Look for **holds**, **overshoot**, **anticipation**, and **timing contrasts**.
- Learn from it, but do not copy it exactly. Build your own version.

### Method 8: Keep a growth log

For every finished project, record:

1. Goal of the project.
2. What went well.
3. What went wrong.
4. One thing to try next time.
5. Time spent.

After 10 projects, patterns appear, and your weak points become obvious.

### Useful data to collect (starting values)

| Action | Starting frame count at 24 fps |
|---|---|
| Blink | 4 to 6 |
| Quick head turn | 6 to 10 |
| Casual wave (one cycle) | 12 to 16 |
| Walk cycle (two steps) | about 24 |
| Run cycle (two steps) | about 16 to 20 |
| Door slam | 6 to 10 |
| UI element entrance | 8 to 14 |
| Logo settle after overshoot | 10 to 20 |

These are **starting points to test**, not laws. Real timing depends on character, mood, and style. Verify with your own reference.

---

## 20. Troubleshooting table

| Problem | Likely cause | Fix |
|---|---|---|
| Animation looks floaty | Even spacing, weak impacts | Tighten ease-in before impact, add a hard stop |
| Motion looks robotic | Linear interpolation or no overlap | Use Bezier, offset secondary parts by a few frames |
| Object jitters | Too many tiny keys or noisy curves | Clean Keyframes, Smooth Keys, delete extras |
| Movement pops | Gimbal lock or wrong rotation mode | Change rotation mode, use Euler Filter in the Graph Editor |
| Rotation spins the wrong way | Euler interpolation takes the long path | Change rotation mode to Quaternion, or add an in-between key |
| Keys do not appear | Wrong keying set or property not keyed | Check the keying set and use the property's keyframe button |
| Loop has a hiccup | Duplicate frame at the end | Render one frame fewer, match the slope |
| Foot sliding | Root movement speed does not match stride | Adjust root speed per frame, or use constraints on the planted foot |
| Camera shake looks fake | Noise too strong or uniform | Lower strength, use different noise on each axis |
| Animation plays slowly | Heavy scene or high viewport settings | Lower viewport quality, use Solid mode, simplify |
| Sound out of sync | Wrong fps or sync mode | Set Sync to Audio, check the project fps |
| Keyframes are all over the place | Auto Key left on | Turn off Auto Keying, undo the changes |
| Object slides at the end | Ease-out too weak | Add a longer settle or a hold |
| Everything moves at once | Poor staging | Stagger timings, assign a lead action |
| Curves are messy | Many keys on every frame | Bake only when needed, decimate or clean |

---

## 21. Shortcut cheat sheet

### Playback and navigation

| Action | Key |
|---|---|
| Play / pause | `Space` |
| Next / previous frame | `Right` / `Left` |
| Next / previous keyframe | `Up` / `Down` |
| Start / end of range | `Shift + Left` / `Shift + Right` |
| Jump to a marker | use the Timeline's marker jump options |
| Add marker | `M` |

### Keyframes

| Action | Key |
|---|---|
| Insert keyframe | `I` |
| Delete keyframe | `Alt + I` |
| Select all keys | `A` |
| Move / scale keys | `G` / `S` |
| Duplicate keys | `Shift + D` |
| Delete keys | `X` |
| Interpolation menu | `T` |
| Handle type | `V` |
| Extrapolation | `Shift + E` |
| Frame all | `Home` |
| Copy / paste | `Ctrl + C` / `Ctrl + V` |
| Paste flipped | Edit menu in the Dope Sheet or Graph Editor |

### Helpful extras

| Action | Key |
|---|---|
| Search tools | `F3` |
| Camera view | `Numpad 0` |
| Toggle sidebar | `N` |
| Hide other channels | `Shift + H` (Graph Editor) |
| Bind camera to markers | `Ctrl + B` (Timeline) |
| Maximize area | `Ctrl + Space` |

---

## 22. Practice roadmap tied to the 21 projects

Use this order with your journey tracker. For each project, write one **hypothesis** ("This will feel heavy if the impact is 2 frames and the ease-in is strong") and test it.

### Beginner (Projects 1 to 7)

| # | Project | Skills to learn | Test question |
|---|---|---|---|
| 1 | Bouncing Ball | Squash and stretch, spacing, arcs | Does the bounce ratio feel right? |
| 2 | Sliding Box | Keyframes, easing | What does linear vs Bezier change? |
| 3 | Pendulum Swing | Overlap, damping, physics timing | Does the formula timing feel natural? |
| 4 | Flag Wave | Modifiers, loops | Is the loop seamless? |
| 5 | Logo Reveal | Overshoot, scale, rotate | How much overshoot is too much? |
| 6 | Camera Orbit | Parenting, rig, turntable | Is the speed constant and smooth? |
| 7 | Walk Cycle | Key poses, cycles | Does the foot slide? |

### Intermediate (Projects 8 to 14)

| # | Project | Skills to learn | Test question |
|---|---|---|---|
| 8 | Blinking Eye | Small timing, shape keys | How many frames feel alive? |
| 9 | Jump with Anticipation | Principles, weight | How big should the crouch be? |
| 10 | Kinetic Typography | Stagger, rhythm, easing | Is the message readable? |
| 11 | Gear Train Loop | Drivers, ratios | Do the ratios match exactly? |
| 12 | Lip Sync Line | Phonemes, timing | Which sounds need a key? |
| 13 | Cinematic Camera Move | Dolly, focus pull | What emotion does the move create? |
| 14 | Acting Shot | Reference, eyes, holds | Does the thought read clearly? |

### Advanced (Projects 15 to 21)

| # | Project | Skills to learn | Test question |
|---|---|---|---|
| 15 | Run Cycle | Flight phase, weight | How does speed change posture? |
| 16 | Parkour Move | Center of mass, impact | Does the landing carry weight? |
| 17 | Product Commercial | Camera plus motion plus lighting | Does the motion guide the eye? |
| 18 | Seamless Loop | Perfect cycling | Can you find the loop point? |
| 19 | Music Visualizer | Baking sound, drivers | Does it feel locked to the beat? |
| 20 | Short Film Shot | Blocking, staging, full workflow | Is the story clear without sound? |
| 21 | Animation Showreel | Polish, selection, editing | Is every shot your best work? |

### Weekly rhythm (about 5 hours)

- **1 hour:** study real motion (video reference, analysis).
- **2 hours:** blocking and timing.
- **1 hour:** graph editor polish.
- **30 minutes:** render, review, compare with reference.
- **30 minutes:** update the growth log.

### Mini challenges

- **1-second challenge:** make one second of animation (24 frames) feel perfect.
- **Same action, three weights:** animate a box that is light, medium, and heavy.
- **Ten blinks:** make ten different blinks showing different emotions.
- **Speed variations:** a walk at 20, 24, and 32 frames. Describe each character.
- **Remove frames:** take your best shot, remove half the keys, and see what you can simplify without losing the feel.

---

## 23. Reading and study list

Well-known references that animators return to again and again:

- **The Illusion of Life: Disney Animation** by Frank Thomas and Ollie Johnston: the source of the 12 principles.
- **The Animator's Survival Kit** by Richard Williams: timing, spacing, walks, runs, and acting, with practical drawings.
- **Timing for Animation** by Harold Whitaker and John Halas: classic reference on timing.
- **Cartoon Animation** by Preston Blair: simple, clear examples of poses and cycles.
- **Character Animation Crash Course** by Eric Goldberg: stylization, appeal, and design thinking.
- **Motion graphics:** study title sequences, UI animations, and brand motion systems. Look for repeating easing, rhythm, and hierarchy.
- **Blender Manual (docs.blender.org):** the official manual for the Dope Sheet, Graph Editor, NLA, drivers, and constraints. Always the most accurate place for exact button names in your version.

### How to study efficiently

1. Watch a short animation **three times**: once for story, once for timing, once for details.
2. Pause and write one sentence on **why** the motion works.
3. Recreate a tiny piece of it in Blender.
4. Compare your version with the original frame by frame.

---

## Final reminders

- **Timing and spacing are everything.** Master them before fancy tools.
- **Reference beats imagination.** Real motion contains details you would never guess.
- **Block first, polish last.** Stepped poses reveal problems early.
- **Change one thing at a time** and observe the result. That is how animators learn quickly.
- **Finish small, loop often, and keep a growth log.** Skill grows from many short, finished experiments.

*End of guide. Pair it with the Pillar 7 projects in the journey tracker and the modelling guide, then continue to the next pillar.*
