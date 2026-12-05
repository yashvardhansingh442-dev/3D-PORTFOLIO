# Droplet Generator

**A procedural water droplet generation add-on for Blender.**

Droplet Generator is a Blender add-on designed to create realistic water droplets on 3D surfaces using procedural geometry generation.

Whether you're creating condensation on a cold beverage can, water droplets on glass, or wet surfaces for product visualization, the add-on aims to make the process faster, more flexible, and easier to control.

---

## Preview

<!-- Add your rendered images and GIFs here -->

<p align="center">
  <img src="assets/preview.png" alt="Droplet Generator Preview" width="85%">
</p>

<p align="center">
  <i>Procedurally generated water droplets using Droplet Generator.</i>
</p>

---

## Features

- **Procedural Droplet Generation** – Generate water droplets directly on the surface of selected objects.
- **Density-Based Distribution** – Control droplet distribution using density rather than manually specifying a fixed droplet count.
- **Surface-Aware Placement** – Distribute droplets across mesh surfaces with collision-aware placement.
- **Stagnant Droplets** – Create naturally distributed water droplets with variations in size and appearance.
- **Flowing Droplets** – Create selected flowing droplets for a more natural water-running effect.
- **Droplet Merging** – Support for combining droplets as they interact during flowing animations.
- **Micro Condensation** – Generate smaller droplets to help create the appearance of fine surface condensation.
- **Material System** – Procedural water materials designed for realistic droplet appearance.

*Features and animation behavior are under active development.*

---

## Installation

### Method 1 – Install from ZIP

1. Download the latest release from the [Releases](../../releases) section.
2. Open Blender.
3. Navigate to **Edit → Preferences → Add-ons** (or Get Extensions, depending on your Blender version).
4. Select **Install from Disk**.
5. Choose the downloaded ZIP file.
6. Enable **Droplet Generator**.

### Method 2 – Manual Installation

1. Download or clone this repository.
2. Locate the add-on folder.
3. Install it through Blender Preferences using the installation instructions above.

---

## How to Use

1. Open a Blender project.
2. Select the mesh object on which you want to generate droplets.
3. Open the 3D Viewport sidebar using `N`.
4. Navigate to the Droplet Generator panel.
5. Adjust the available generation settings.
6. Generate droplets and customize the result.

<!-- Add a screenshot of the add-on interface here -->

<p align="center">
  <img src="assets/interface.png" alt="Droplet Generator Interface" width="70%">
</p>

---

## Compatibility

| Requirement | Version |
|---|---|
| Blender | [Add supported versions] |
| Operating System | Windows / Linux / macOS |
| Renderer | [Add tested render engines] |

---

## Project Structure

```text
Droplet-Generator/
│
├── __init__.py
├── droplet_generator.py
├── assets/
│   ├── preview.png
│   └── interface.png
│
├── README.md
└── LICENSE
```

*The structure above is illustrative. Update it to match the actual repository.*

---

## Development Status

Droplet Generator is an actively developed project.

Current development focuses on:

- Improving droplet geometry and surface realism.
- Refining the water material system.
- Improving condensation and microdroplet generation.
- Developing more natural flowing and merging behavior.
- Improving the user interface and workflow.
- Optimizing generation performance and reliability.

Contributions, suggestions, and bug reports are welcome.

---

## Reporting Issues

If you encounter a bug or unexpected behavior:

1. Check whether you're using a supported Blender version.
2. Make sure the issue is reproducible.
3. Open an issue in the [GitHub Issues](../../issues) section.
4. Include your Blender version, operating system, steps to reproduce, and screenshots or error logs when possible.

---

## Roadmap

- [ ] Refine procedural droplet geometry.
- [ ] Improve water material realism.
- [ ] Enhance condensation and microdroplet effects.
- [ ] Improve flowing droplet animation.
- [ ] Implement more natural droplet merging.
- [ ] Optimize performance for large-scale generation.
- [ ] Improve UI and user experience.
- [ ] Publish stable releases.

---

## Contributing

Contributions and feedback are appreciated!

If you have ideas, suggestions, or improvements, feel free to open an issue or submit a pull request.

---

## License

This project is licensed under the [MIT License](LICENSE).

---

<p align="center">
  <b>Droplet Generator</b><br>
  Made with Blender and Python.<br><br>
  <i>Procedural water effects, made easier.</i>
</p>
