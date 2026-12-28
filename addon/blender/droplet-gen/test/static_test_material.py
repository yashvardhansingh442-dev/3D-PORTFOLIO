import os, sys, types, math
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "stubs"))
sys.path.insert(0, os.path.join(_ROOT, "main-file"))
import blender_stubs as bs
bs.install()
import numpy as np
import droplet_generator as dg

# ---- recording node-graph stub (checks control flow / typos, NOT socket validity)
class Sock:
    def __init__(s, node, name): s.node, s.name, s.default_value, s.is_linked = node, name, 0.0, False
class Socks(dict):
    def __init__(s, node, extra=()):
        super().__init__(); s.node = node
        for e in extra: s[e] = Sock(node, e)
    def __getitem__(s, k):
        if isinstance(k, int): return list(s.values())[k] if len(s) > k else s.setdefault(f"#{k}", Sock(s.node, f"#{k}"))
        return s.setdefault(k, Sock(s.node, k))
    def get(s, k, d=None): return s[k] if k in s else d
class Node:
    def __init__(s, kind): s.kind, s.name, s.label, s.location = kind, kind, "", (0, 0); s.inputs = Socks(s); s.outputs = Socks(s)
class Nodes(list):
    def new(s, kind): n = Node(kind); s.append(n); return n
    def get(s, name):
        for n in s:
            if n.name == name: return n
    def __getitem__(s, k): return s.get(k) if isinstance(k, str) else list.__getitem__(s, k)
    def clear(s): del s[:]
class Links(list):
    def new(s, a, b): b.is_linked = True; s.append((a, b)); return (a, b)
class Tree: 
    def __init__(s): s.nodes, s.links = Nodes(), Links()
class Mat(dict):
    def __init__(s): s.node_tree = Tree(); s.use_nodes = True; s.surface_render_method = None

def test_static_material():
    m = Mat()
    dg._build_moisture_nodes(m)
    names = [n.kind for n in m.node_tree.nodes]
    print("moisture nodes:", len(names), "| noise textures:", names.count("ShaderNodeTexNoise"))
    assert names.count("ShaderNodeTexNoise") == 3 and m.node_tree.nodes.get("MoistureOutput")
    P = types.SimpleNamespace(moisture_intensity=0.35, moisture_coverage=0.45, moisture_noise_scale=12.0)
    dg._update_moisture_inputs(m, P)
    assert m.node_tree.nodes.get("MoistIntensity").outputs[0].default_value == 0.35
    # every Value-driven control has at least one outgoing link
    for nm in ("MoistIntensity", "MoistCoverage", "MoistNoiseScale"):
        assert any(a.node.name == nm for a, b in m.node_tree.links), nm

    # micro variation: added once, idempotent, base value tracks roughness
    mm = Mat(); g = Node("grp"); g.name = "DropletGroup"; g.inputs["Roughness"]; mm.node_tree.nodes.append(g)
    dg._add_micro_variation(mm, 0.04, 0.01); n1 = len(mm.node_tree.nodes)
    dg._add_micro_variation(mm, 0.10, 0.02); n2 = len(mm.node_tree.nodes)
    assert n1 == n2 == 7, (n1, n2)
    assert mm.node_tree.nodes.get("MicroRoughBase").outputs[0].default_value == 0.10
    assert abs(mm.node_tree.nodes.get("MicroNoiseScale").outputs[0].default_value - 1/(0.02*3)) < 1e-9
    assert g.inputs["Roughness"].is_linked
    print("graph construction OK")

    # ---- numeric MODEL of the haze curve (assumes noise ~ N(0.5, sd); real Blender noise not measured)
    def smooth(x): x = np.clip(x, 0, 1); return x*x*(3-2*x)
    rng = np.random.default_rng(0)
    def model(intensity, coverage, sd=0.10, n=200000):
        n1 = np.clip(rng.normal(0.5, sd, n), 0, 1); n2 = np.clip(rng.normal(0.5, sd, n), 0, 1); n3 = np.clip(rng.normal(0.5, 0.12, n), 0, 1)
        mix = 0.7*n1 + 0.3*n2
        f = np.clip((mix - dg.MOISTURE_STRETCH[0]) / (dg.MOISTURE_STRETCH[1] - dg.MOISTURE_STRETCH[0]), 0, 1)
        lo = 1.0 - 1.3*coverage
        mask = smooth((f - lo) / 0.3)
        grain = 0.45 + 0.55*smooth((n3-0.35)/0.3)
        alpha = np.clip(mask*grain*intensity*dg.MOISTURE_MAX_ALPHA, 0, 1)
        return alpha.mean(), np.percentile(alpha, 95), (mask > 0.05).mean()
    print("\nmodelled alpha (mean / p95) and fraction of surface with any haze")
    for cov in (0.0, 0.2, 0.45, 0.8, 1.0):
        for inten in (0.15, 0.35, 0.7):
            mean, p95, frac = model(inten, cov)
            print(f" coverage {cov:.2f} intensity {inten:.2f}: mean {mean:.3f}  p95 {p95:.3f}  hazed {frac:.0%}")
    # monotonic: intensity and coverage must each increase mean alpha
    assert model(0.7, 0.45)[0] > model(0.35, 0.45)[0] > model(0.15, 0.45)[0]
    assert model(0.35, 0.8)[0] > model(0.35, 0.45)[0] > model(0.35, 0.2)[0]
    assert model(0.0, 0.5)[0] == 0
    h = {c: model(0.35, c)[2] for c in (0.0, 0.2, 0.45, 0.8, 1.0)}
    print("hazed fraction vs coverage:", {k: f"{v:.0%}" for k, v in h.items()})
    assert h[0.0] < 0.02 and h[0.2] < 0.40 and 0.30 < h[0.45] < 0.80 and h[0.8] > 0.80 and h[1.0] > 0.97
    print("\nMATERIAL STATIC OK")


if __name__ == "__main__":
    test_static_material()
