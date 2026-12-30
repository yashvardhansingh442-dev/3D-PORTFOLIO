<div align="center">

![Exhibition Plates — AVU Studio](../docs/images/plates-header.svg)

<br>

[← Exhibition](../README.md) &nbsp;·&nbsp; [01 · RED](#plate-01--red--still-life-on-ice) &nbsp;·&nbsp; [02 · EXO](#plate-02--exo--rust--salt-orbit) &nbsp;·&nbsp; [03 · DEW](#plate-03--dew--generative-condensation) &nbsp;·&nbsp; [04 · LIGHT](#plate-04--light--smart-studio-lighting) &nbsp;·&nbsp; [05 · Index](#exhibition-index)

</div>

---

```text
METHOD // FIVE PASSES                                   KODAK / CYCLES
──────────────────────────────────────────────────────────────────────
01  DISCOVER       Physical observation — frost, refraction & shadow
02  DIRECTION      Scale, silhouette & locked focal length
03  MATERIALITY    Procedural Noise, Voronoi & BSDF light response
04  CHIAROSCURO    Thermal warm/cool keying & hard-sun rim separation
05  GRADE          OptiX denoising, subtle glare & DaVinci Resolve
```

---

## Curated Plates

### PLATE 01 / RED — Still Life on Ice

<table>
<tr>
<td width="54%" valign="top">
<a href="redbull-drink/"><img src="redbull-drink/renders/thumbnail.jpg" alt="Plate 01 — RED: Still Life on Ice"></a>
</td>
<td width="46%" valign="top">

```text
PLATE 01 // EXHIBITED
────────────────────────────────────────
FORMAT      3840 × 2160 (4K UHD)
ENGINE      Blender 5.2 · Cycles (OptiX)
LIGHTING    Vermilion Key × Cyan Fill
SURFACE     Refractive Ice · Anisotropic Metal
```

A study in thermal contrast: a brushed aluminium vessel resting on crystal ice cubes, split-lit to pit hot vermilion against cold cyan while Geometry Nodes condensation catches the rim light.

<br>

[**Open Plate 01 Case File →**](redbull-drink/)

</td>
</tr>
</table>

---

### PLATE 02 / EXO — Rust &amp; Salt Orbit

<table>
<tr>
<td width="46%" valign="top">

```text
PLATE 02 // EXHIBITED
────────────────────────────────────────
FORMAT      2160 × 3840 (9:16 Portrait)
ENGINE      Blender 5.2 · Cycles (GPU)
LENS        250 mm Telephoto Orbital Framing
TEXTURES    Zero Image Maps (100% Procedural)
```

Eroded iron-oxide strata, salt-ice ridges, a `1.004×` cloud shell, and a Voronoi star field—sculpted entirely from shader math and lit by a single hard sun against deep space.

<br>

[**Open Plate 02 Case File →**](exo-planet/)

</td>
<td width="54%" valign="top">
<a href="exo-planet/"><img src="../docs/images/exo-card.jpg" alt="Plate 02 — EXO: Rust & Salt Orbit"></a>
</td>
</tr>
</table>

---

### PLATE 03 / DEW — Generative Condensation

<a href="droplet-generator/"><img src="../docs/images/plate-03-dew.svg" alt="Plate 03 — Generative Condensation Study"></a>

> **Medium:** `bpy` Generative Instrument (`v1.4.1`) &nbsp;·&nbsp; **Status:** `In Studio` &nbsp;·&nbsp; [**Open Plate 03 Study →**](droplet-generator/)

Translating physical condensation into a reusable sculptural brush—area-weighted triangle sampling, spatial collision avoidance, micro-mist scatter, and gravity-driven flow trails that wipe cold haze clean.

---

### PLATE 04 / LIGHT — Smart Studio Lighting

> **Medium:** `bpy` Extension (`v1.0.1`) &nbsp;·&nbsp; **Target:** `Blender 3.6+` &nbsp;·&nbsp; **Status:** `Complete` &nbsp;·&nbsp; [**Open Plate 04 Add-on Docs →**](../addon/blender/studio-lighting/README.md)

One-click scene-aware studio lighting and HDRI rig—reads object scale, proportions, camera angle, and area-weighted materials to build calibrated commercial rigs across 7 presets (`Showreel Master`, `Soft Product`, `Dramatic Hero`, `Glass & Liquid`, `High-Key Clean`, `Dark Luxe`, `Split Cinema`), with auto camera framing, auto exposure metering, look-comparison contact sheets, and clean scene restoration.

---

## Exhibition Index

| Plate | Folder | Discipline &amp; Focus | Target | State |
|---|---|---|---|---|
| `01` | [**redbull-drink**](redbull-drink/) | Still life · Refractive ice, condensation, split key | `3840 × 2160` | Exhibited |
| `02` | [**exo-planet**](exo-planet/) | Procedural world · Orbital strata, cloud shell, rim light | `2160 × 3840` | Exhibited |
| `03` | [**droplet-generator**](droplet-generator/) | Generative medium · Collision-aware water &amp; frost haze | `bpy` Add-on | In Studio |
| `04` | [**smart-studio-lighting**](../addon/blender/studio-lighting/) | Lighting rig · Scene-aware HDRI, exposure &amp; framing | `Blender 3.6+` | Complete |

<details>
<summary>Start a New Plate</summary>

```bash
python scripts/utils/new_project.py my-study-name
```

Scaffolds `source/`, `renders/`, `exports/`, `references/`, `textures/`, `post/`, and a case-file `README.md` from [`_template/`](_template/).

</details>
