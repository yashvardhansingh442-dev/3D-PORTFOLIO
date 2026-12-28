import os, sys
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "stubs"))
sys.path.insert(0, os.path.join(_ROOT, "main-file"))
import blender_stubs as bs
bs.install()
import droplet_generator as dg

NAMES = ['Attribute','Position','Frame','Vector','Value','Geometry','X','Y','Z','Normal']
class Sock:
    def __init__(s,node,name): s.node,s.name,s.default_value,s.enabled = node,name,0.0,True
class Socks(list):
    def __init__(s,node,names): super().__init__(Sock(node,n) for n in names); s.node=node
    def __getitem__(s,k):
        if isinstance(k,str):
            for x in s:
                if x.name==k: return x
            x=Sock(s.node,k); s.append(x); return x
        while len(s)<=k: s.append(Sock(s.node,f"#{k}"))
        return list.__getitem__(s,k)
class Node:
    def __init__(s,kind): s.kind=kind; s.name=kind; s.inputs=Socks(s,['Geometry','Position','Selection','Name']); s.outputs=Socks(s,NAMES)
class Nodes(list):
    def new(s,kind): n=Node(kind); s.append(n); return n
class Links(list):
    def new(s,a,b): s.append((a,b)); return (a,b)
class NG(dict):
    def __init__(s): s.nodes=Nodes(); s.links=Links()
created=[]
class NodeGroups(list):
    def get(s,n): return None
    def new(s,name,kind): g=NG(); created.append(g); s.append(g); return g
    def remove(s,g): pass
def test_static_flow_gn():
    _sentinel = object()
    old_ngs = getattr(dg.bpy.data, "node_groups", _sentinel)
    old_gs = dg._group_socket
    dg.bpy.data.node_groups = NodeGroups()
    dg._group_socket = lambda *a, **k: None
    try:
        ng = dg.ensure_flow_group()
        print("nodes:", len(ng.nodes), "links:", len(ng.links))
        assert ng.get("_droplet_flow_gn")
        kinds = [n.kind for n in ng.nodes]
        for k in ("GeometryNodeSetPosition", "GeometryNodeDeleteGeometry", "GeometryNodeInputSceneTime", "NodeGroupInput", "NodeGroupOutput"):
            assert k in kinds, k
        named = sum(1 for n in ng.nodes if n.kind == 'GeometryNodeInputNamedAttribute')
        # every attribute the writer produces is read once by the group (7 vec + 10 d + c + 4 + absdir ... )
        expected = len(dg.FLOW_ATTRS_VEC) + len(dg.FLOW_ATTRS_FLOAT)
        print("named attribute reads:", named, "attributes written:", expected)
        assert named == expected, (named, expected)
        print("FLOW GN BUILD OK (control flow only; socket names unverified without Blender)")
    finally:
        if old_ngs is _sentinel:
            delattr(dg.bpy.data, "node_groups")
        else:
            dg.bpy.data.node_groups = old_ngs
        dg._group_socket = old_gs


if __name__ == "__main__":
    test_static_flow_gn()
