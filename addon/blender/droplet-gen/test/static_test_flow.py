import os, sys, types, random, math
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "stubs"))
sys.path.insert(0, os.path.join(_ROOT, "main-file"))
import blender_stubs as bs
bs.install()
import numpy as np
from mathutils import Matrix, Vector
import droplet_generator as dg

R, H = 0.5, 1.0
class Cyl:
    mw = Matrix.Diagonal((1, 1, 1, 1))
    def candidates(self, rng, n):
        out = []
        for _ in range(n):
            a = rng.uniform(0, 2*math.pi); z = rng.uniform(0.02, H)
            out.append((Vector((R*math.cos(a), R*math.sin(a), z)), Vector((math.cos(a), math.sin(a), 0))))
        return out
    def nearest(self, q):
        if q.z < 0.0: return None
        xy = math.hypot(q.x, q.y) or 1e-9
        n = Vector((q.x/xy, q.y/xy, 0)); loc = Vector((R*n.x, R*n.y, min(q.z, H)))
        return loc, n, (loc - q).length

P = types.SimpleNamespace(min_radius=.008, max_radius=.025, size_bias=2.0, spacing=.85, density=.25,
    max_droplet_count=1500, clustering=0.0, cluster_scale=5.0, seed=3, height=.8, embed=.5, streak=1.0,
    segments=18, streak_jitter=.3, behaviour_mode="FLOWING", flow_count=22, flow_length=0.35, flow_speed=1.0)

def run(seed=3, **kw):
    for k, v in kw.items(): setattr(P, k, v)
    P.seed = seed
    rng = random.Random(seed); cyl = Cyl()
    area = 2*math.pi*R*H
    target = dg.calculate_target_count(area, P)
    stats = dg.PlacementStats(target); bm = dg.MeshBuffer()
    job = dg.FlowJob(cyl, 1, 250, H)
    for _ in dg.iter_build_layers(bm, lambda n: cyl.candidates(rng, n), rng, P, stats, None, None, job): pass
    return stats, bm, job

def test_static_flow():
    stats, bm, job = run()
    plan = job.plan
    print("droplets", stats.placed, "movers", len(plan.movers), "absorbed", len(plan.absorbed),
          "merges", sum(len(m.events) for m in plan.movers))
    assert len(plan.movers) == 22, len(plan.movers)

    # A: selection - spread out, deterministic, only sloped (cylinder is vertical so all qualify)
    cent = np.array([job.records[m.rec].center for m in plan.movers])
    dmin = min(np.linalg.norm(a-b) for i,a in enumerate(cent) for b in cent[i+1:])
    print("min distance between movers: %.4f (3x max radius = %.4f)" % (dmin, 3*P.max_radius))
    assert dmin > 0.5*3*P.max_radius
    _, _, job2 = run()
    assert [m.rec for m in job2.plan.movers] == [m.rec for m in plan.movers], "not deterministic"

    # B: paths go down, stay on the surface, keep length and meander modest
    for m in plan.movers:
        z = m.pts[:, 2]
        assert np.all(np.diff(z) < 1e-9), "path must only go downhill"
        rad = np.hypot(m.pts[:, 0], m.pts[:, 1]); assert np.allclose(rad, R, atol=1e-6)
        assert m.total <= P.flow_length*H*1.2*1.15 + 0.01
    lens = [m.total for m in plan.movers]; print("path lengths: min %.3f max %.3f" % (min(lens), max(lens)))

    # C: timing varies, starts spread, nothing starts before frame 1
    st = np.array([m.start for m in plan.movers]); du = np.array([m.dur for m in plan.movers])
    print("start spread %.1f..%.1f  durations %.0f..%.0f" % (st.min(), st.max(), du.min(), du.max()))
    assert st.min() >= 1 and st.max() > st.min() + 10 and du.max() > du.min()*1.2

    # D: merges conserve volume, absorbed droplets are unique and not movers
    seen = set(); mv = {m.rec for m in plan.movers}
    for m in plan.movers:
        r = m.r0
        for u, f, j, rb, ra in m.events:
            assert abs(rb - r) < 1e-12 and abs(ra**3 - (rb**3 + job.records[j].radius**3)) < 1e-15
            assert j not in seen and j not in mv; seen.add(j); r = ra
            assert m.start <= f <= m.start + m.dur
    assert seen == set(plan.absorbed)
    print("volume conservation OK; unique absorbed:", len(seen))

    # E: speed profile consistent
    for u in np.linspace(0, 1, 21):
        assert abs(dg.flow_u_of_t(dg.flow_t_of_u(u)) - u) < 1e-9
    ts = np.linspace(0, 1, 50); us = [dg.flow_u_of_t(t) for t in ts]
    assert all(np.diff(us) >= 0) and abs(us[-1]-1) < 1e-9 and us[1] < us[2]*0.5   # starts slow
    print("acceleration profile OK")

    # F: buffers, attributes
    static, flow, attrs, ribbons = dg.build_flow_buffers(bm, job, random.Random(1))
    moved = len(plan.movers) + len(plan.absorbed)
    n_static_droplets = sum(len(b) for t,b,l in static._groups.values())
    n_flow_heads = sum(len(b) for t,b,l in flow._groups.values()) - len(ribbons)
    print("static droplets", n_static_droplets, "flow heads", n_flow_heads, "ribbons", len(ribbons))
    assert n_static_droplets + moved == stats.placed and n_flow_heads == moved
    assert all(a.shape[0] == flow.vert_count for a in attrs.values())
    assert set(attrs) == set(dg.FLOW_ATTRS_VEC) | set(dg.FLOW_ATTRS_FLOAT) | {"trail_mask"}

    # G: rivulets - faces point away from glass, thin, tapering, connected to start, reveal monotone
    co_all = np.concatenate(flow._chunks)
    base = flow.vert_count - sum(len(rv.co) for rv in ribbons); at = base
    for m, rv in zip(plan.movers, ribbons):
        co, topo, rev, pts, half = rv.co, rv.topo, rv.reveal, rv.pts, rv.half
        rings = len(co)//dg.FLOW_PROFILE_VERTS
        assert np.all(np.diff(rev[::dg.FLOW_PROFILE_VERTS]) >= -1e-9)
        assert abs(rev[0] - m.start) < 1e-9 and abs(rev[-1] - (m.start + m.dur)) < 1e-5
        q = topo.quads[(dg.FLOW_PROFILE_VERTS-1)//2]; v = co[q]; nrm = np.cross(v[1]-v[0], v[3]-v[0])
        out = np.array([v[:,0].mean(), v[:,1].mean(), 0]); out /= np.linalg.norm(out)
        assert np.dot(nrm/np.linalg.norm(nrm), out) > 0.5, "ribbon faces point into the glass"
        rf = m.events[-1][4] if m.events else m.r0
        assert np.all(np.isfinite(half)) and (half > 0).all()
        assert half.max() < 3.0 * rf, (half.max(), rf)
        assert np.linalg.norm(pts[0] - job.records[m.rec].center) < 1e-6   # starts at its droplet
        assert np.allclose(np.hypot(co[:,0], co[:,1]), R, atol=rf)         # lies on the surface
        assert half[-1] > half[0]*1.1                                      # thicker toward the head
    print("rivulets OK")

    # H: emulate the node group maths for a mover, check head path, growth, absorption
    F = dg.FLOW_EVENT_FRAMES
    def smooth(x): x = min(max(x,0),1); return x*x*(3-2*x)
    def eval_vert(i, P0, f):
        t = min(max((f-attrs["flow_start"][i])/attrs["flow_dur"][i],0),1)
        c = dg.FLOW_ACCEL; v = 1/(1-c/2)
        u = v*(min(t,c)**2/(2*c) + max(t-c,0))
        us = u*dg.FLOW_SEGMENTS
        disp = sum(min(max(us-k,0),1)*attrs[f"flow_d{k}"][i] for k in range(dg.FLOW_SEGMENTS))
        grow = 1.0
        for e,d in (("flow_ef0","flow_ds0"),("flow_ef1","flow_ds1")):
            for a in range(3): grow += attrs[d][i][a]*smooth((f-attrs[e][i][a])/F)
        a_t = smooth((f-attrs["flow_abs"][i])/F)
        sc = grow*max(1-a_t, dg.ANIM_MIN_SCALE)
        c0 = attrs["flow_c"][i]
        return c0 + (P0-c0)*sc + disp + attrs["flow_absdir"][i]*a_t
    m = max(plan.movers, key=lambda m: len(m.events)); rec = job.records[m.rec]
    # find the mover's head vertex range: first vertex whose flow_start equals m.start
    idx = np.where(np.isclose(attrs["flow_start"], m.start))[0]; assert len(idx) > 10
    P0 = co_all[idx].astype(np.float64)
    before = np.array([eval_vert(i, co_all[i].astype(float), m.start-5) for i in idx])
    assert np.allclose(before, P0, atol=1e-6), "must be still before its start frame"
    end = np.array([eval_vert(i, co_all[i].astype(float), m.start+m.dur+50) for i in idx])
    shift = end.mean(0) - P0.mean(0)
    assert np.linalg.norm(shift - (m.pts[-1] - np.array(rec.center))) < 0.35*m.r0*max(1, len(m.events)), (shift, m.pts[-1]-np.array(rec.center))
    size0 = np.ptp(P0, axis=0).max(); size1 = np.ptp(end, axis=0).max()
    print("mover with %d merges: head grew x%.2f (expected ~x%.2f)" % (len(m.events), size1/size0, m.events[-1][4]/m.r0 if m.events else 1))
    if m.events: assert abs(size1/size0 - m.events[-1][4]/m.r0) < 0.25*m.events[-1][4]/m.r0
    mid = np.array([eval_vert(i, co_all[i].astype(float), m.start+0.5*m.dur) for i in idx])
    assert 0 < np.linalg.norm(mid.mean(0)-P0.mean(0)) < np.linalg.norm(shift)
    # absorbed droplet: shrinks to ~nothing at target
    j = next(iter(plan.absorbed)); fj, tgt = plan.absorbed[j]
    ids = np.where(np.isclose(attrs["flow_abs"], fj))[0]
    fin = np.array([eval_vert(i, co_all[i].astype(float), fj+F+1) for i in ids])
    assert np.ptp(fin, axis=0).max() < 0.02*np.ptp(co_all[ids], axis=0).max()
    assert np.linalg.norm(fin.mean(0)-tgt) < 0.01
    pre = np.array([eval_vert(i, co_all[i].astype(float), fj-1) for i in ids]); assert np.allclose(pre, co_all[ids], atol=1e-6)
    print("absorbed droplet slides in and vanishes OK")

    # I: stagnant behaviour is unchanged when not flowing
    P.behaviour_mode = "STAGNANT"
    s2, bm2, job2 = run(); assert s2.placed == stats.placed
    P.behaviour_mode = "FLOWING"
    print("FLOW STATIC OK")


if __name__ == "__main__":
    test_static_flow()
