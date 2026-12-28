"""Test support for Chunk 4: fake bpy.data, node trees and an evaluator for
the generated Geometry Nodes graph.  Not production code, and NOT Blender: the
evaluator implements the documented semantics of the few node types used."""
import types
import blender_stubs as bs

SOCKETS = {   # idname: (inputs, outputs)
    'NodeGroupInput': ([], ['Geometry', '']),
    'NodeGroupOutput': (['Geometry', ''], []),
    'GeometryNodeInputPosition': ([], ['Position']),
    'GeometryNodeInputSceneTime': ([], ['Seconds', 'Frame']),
    'GeometryNodeInputNamedAttribute': (['Name'], ['Attribute', 'Exists']),
    'ShaderNodeMath': (['Value', 'Value', 'Value'], ['Value']),
    'ShaderNodeVectorMath': (['Vector', 'Vector', 'Vector', 'Scale'],
                             ['Vector', 'Value']),
    'GeometryNodeSetPosition': (['Geometry', 'Selection', 'Position',
                                 'Offset'], ['Geometry']),
}


class Socks(list):
    def __getitem__(self, k):
        if isinstance(k, str):
            for s in self:
                if s.name == k:
                    return s
            raise KeyError(k)
        return list.__getitem__(self, k)


class Sock:
    def __init__(self, node, name, is_output):
        self.node, self.name, self.is_output = node, name, is_output
        self.enabled, self.default_value = True, 0.0


class Node:
    def __init__(self, idname):
        self.idname = idname
        ins, outs = SOCKETS[idname]
        self.inputs = Socks(Sock(self, n, False) for n in ins)
        self.outputs = Socks(Sock(self, n, True) for n in outs)
        self.operation = None
        self.use_clamp = False
        self.data_type = None


class Nodes(list):
    def __init__(self, tree): super().__init__(); self.tree = tree
    def new(self, idname):
        if self.tree.fail_on == idname:
            raise RuntimeError("node creation failed: " + idname)
        n = Node(idname); self.append(n); return n


class Links(list):
    def new(self, frm, to): self.append((frm, to)); return (frm, to)


class Iface:
    def __init__(self, log): self.log = log
    def new_socket(self, name, in_out, socket_type):
        self.log.append(("interface", name, in_out, socket_type))


class Legacy:
    def __init__(self, log, kind): self.log, self.kind = log, kind
    def new(self, socket_type, name): self.log.append((self.kind, name, socket_type))


class Tree:
    def __init__(self, name, new_api=True, fail_on=None):
        self.name, self.fail_on = name, fail_on
        self.nodes, self.links = Nodes(self), Links()
        self.sockets_log = []
        self._props = {}
        if new_api:
            self.interface = Iface(self.sockets_log)
        else:
            self.inputs = Legacy(self.sockets_log, "inputs")
            self.outputs = Legacy(self.sockets_log, "outputs")

    def __setitem__(self, key, value):
        self._props[key] = value

    def __getitem__(self, key):
        return self._props[key]

    def get(self, key, default=None):
        return self._props.get(key, default)


class Coll:
    def __init__(self, factory=None):
        self.items, self.factory = [], factory
    def new(self, *a, **k):
        item = self.factory(*a, **k); self.items.append(item); return item
    def remove(self, item, **k):
        if item in self.items:
            self.items.remove(item)
    def get(self, name, default=None):
        for item in self.items:
            if getattr(item, "name", None) == name:
                return item
        return default
    def __len__(self): return len(self.items)
    def __iter__(self): return iter(self.items)


class Attr:
    def __init__(self, name, type_, domain):
        self.name, self.type, self.domain = name, type_, domain
        self.stored = {}
        self.data = types.SimpleNamespace(
            foreach_set=lambda key, data: self.stored.__setitem__(key, list(data)))


class MeshData:
    def __init__(self, name):
        self.name, self.vertices, self.materials = name, [], []
        self.polygons = bs._PropList()
        self.attributes = types.SimpleNamespace(new=self._new_attr)
        self.attr_list = []
    def _new_attr(self, name, type, domain):
        a = Attr(name, type, domain); self.attr_list.append(a); return a
    def from_pydata(self, verts, edges, faces):
        self.vertices = [types.SimpleNamespace(co=v) for v in verts]
        self.polygons = bs._PropList(faces)
    def update(self):
        pass


class Mods:
    def __init__(self): self.items = []
    def new(self, name, type_):
        m = types.SimpleNamespace(name=name, type=type_, node_group=None)
        self.items.append(m); return m


class Obj:
    def __init__(self, name, data):
        self.name, self.data, self.modifiers = name, data, Mods()
        self.linked = False
        self.selected = False
        self.users_collection = ()
        self._props = {}
    def select_set(self, v): self.selected = v
    def __setitem__(self, k, v): self._props[k] = v
    def __getitem__(self, k): return self._props[k]
    def get(self, k, d=None): return self._props.get(k, d)


class Data:
    def __init__(self, new_api=True, fail_group_on=None):
        self.node_groups = Coll(lambda name, type_: Tree(name, new_api,
                                                         fail_group_on))
        self.meshes = Coll(MeshData)
        self.objects = Coll(Obj)


class Collection:
    def __init__(self): self.linked = []
    @property
    def objects(self): return self
    def link(self, o): o.linked = True; self.linked.append(o)


FakeBVHTree = bs.FakeBVHTree


class VertColl(bs._VertColl):
    def __init__(self):
        super().__init__()
        self._stale = False

    def new(self, co):
        self._stale = True
        return super().new(co)

    def ensure_lookup_table(self):
        self._stale = False

    def __getitem__(self, idx):
        if self._stale:
            raise IndexError("BMElemSeq[index]: outdated internal index table, "
                             "run ensure_lookup_table()")
        return super().__getitem__(idx)


class BM(bs.FakeBM):
    """FakeBM with the bmesh calls generate_animation needs."""
    freed = 0
    def __init__(self):
        super().__init__()
        self.verts = VertColl()
        self.faces = FaceColl()
    def to_mesh(self, me): me.vertices = [tuple(v.co) for v in self.verts]
    def free(self): BM.freed += 1


class Face:
    smooth = False
    def __init__(self, verts): self.verts = verts


class FaceColl(bs._Coll):
    def __init__(self): super().__init__("f")
    def new(self, verts):
        f = Face(tuple(verts)); self.items.append(f); return f


# ----------------------------------------------------------------- evaluator
def _val(sock, tree, ctx):
    for frm, to in tree.links:
        if to is sock:
            return _out(frm, tree, ctx)
    return sock.default_value


def _out(sock, tree, ctx):
    n = sock.node
    t = n.idname
    if t == 'GeometryNodeInputPosition':
        return list(ctx["pos"])
    if t == 'GeometryNodeInputSceneTime':
        return ctx["frame"]
    if t == 'GeometryNodeInputNamedAttribute':
        return ctx[n.inputs['Name'].default_value]
    if t == 'ShaderNodeMath':
        a = _val(n.inputs[0], tree, ctx)
        b = _val(n.inputs[1], tree, ctx)
        if n.operation == 'SUBTRACT': r = a - b
        elif n.operation == 'MULTIPLY': r = a * b
        elif n.operation == 'DIVIDE': r = a / b if b != 0 else 0.0
        elif n.operation == 'MAXIMUM': r = max(a, b)
        else: raise NotImplementedError(n.operation)
        return min(max(r, 0.0), 1.0) if n.use_clamp else r
    if t == 'ShaderNodeVectorMath':
        a = _val(n.inputs[0], tree, ctx)
        if n.operation == 'SCALE':
            k = _val(n.inputs[3], tree, ctx)
            return [x * k for x in a]
        b = _val(n.inputs[1], tree, ctx)
        if n.operation == 'SUBTRACT': return [x - y for x, y in zip(a, b)]
        if n.operation == 'ADD': return [x + y for x, y in zip(a, b)]
        raise NotImplementedError(n.operation)
    raise NotImplementedError(t)


def evaluate_position(tree, pos, center, start, duration, frame):
    """Set Position's 'Position' input for one vertex."""
    ctx = {"pos": pos, "frame": frame, "drop_center": center,
           "drop_start": start, "drop_duration": duration}
    (setp,) = [n for n in tree.nodes if n.idname == 'GeometryNodeSetPosition']
    return _val(setp.inputs['Position'], tree, ctx)
