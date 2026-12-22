<div align="center">

![Projects](../assets/projects.svg)

[![Portfolio](https://img.shields.io/badge/←_PORTFOLIO-060709?style=for-the-badge)](../README.md)
[![01 RED](https://img.shields.io/badge/01-RED_ON_ICE-ff3b1d?style=for-the-badge)](redbull-drink/)
[![02 EXO](https://img.shields.io/badge/02-EXOPLANET-060709?style=for-the-badge)](exo-planet/render/)
[![03 DROPLETS](https://img.shields.io/badge/03-DROPLET_GEN-060709?style=for-the-badge)](droplet-generator/)

</div>

---

<table>
<tr>
<td width="50%" valign="top">
<a href="redbull-drink/"><img src="redbull-drink/renders/thumbnail.jpg" alt="RED: energy drink on ice"></a>
<br><br>
<b>01 / RED — Energy Drink on Ice</b><br>
<sub>Product visualization · Cycles 4K · Geometry Nodes condensation.</sub><br><br>
<a href="redbull-drink/"><code>Open case file →</code></a>
</td>
<td width="50%" valign="top">
<a href="exo-planet/render/"><img src="../docs/images/exo-card.jpg" alt="EXO: procedural exoplanet"></a>
<br><br>
<b>02 / EXO — Procedural Exoplanet</b><br>
<sub>Procedural shading · Cycles 9:16 · Layered Noise &amp; Voronoi.</sub><br><br>
<a href="exo-planet/render/"><code>Open case file →</code></a>
</td>
</tr>
</table>

| # | Project | Category | Status |
|---|---|---|---|
| `01` | [redbull-drink](redbull-drink/) | Product visualization | ✅ Complete |
| `02` | [exo-planet](exo-planet/render/) | Space / procedural shading | ✅ Complete |
| `03` | [droplet-generator](droplet-generator/) | Procedural Python tool | 🚧 In progress |

---

![Process](../assets/process.svg)

## Add a new project

```bash
python scripts/utils/new_project.py my-project-name
```

Scaffolds `source/`, `renders/`, `exports/`, `references/`, `textures/`, `post/`, and a Swiss-editorial README copied from [`_template/`](_template/). Delete any unused subfolder, then add a row to the index above and to the main [README](../README.md).
