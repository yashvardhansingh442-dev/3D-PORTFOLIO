import os
import sys
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main-file"))
import droplet_generator as dg

dg.register()
try:
    p = bpy.context.scene.droplet_props
    mat = dg.build_material(p)
    assert mat.name == dg.MATERIAL_NAME
    ng = bpy.data.node_groups.get("DropletMat")
    assert ng is not None and ng.type == 'SHADER'
    in_names = [i.name for i in ng.interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'INPUT']
    out_names = [i.name for i in ng.interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'OUTPUT']
    print("DropletMat inputs:", in_names)
    print("DropletMat outputs:", out_names)
    assert in_names == ["Base Color", "Roughness", "IOR", "Transmission",
                        "Max Transmission Bounces", "Limit Shadows", "EEVEE Fallback"]
    assert out_names == ["Shader"]
    # Also test full generate operator on a plane
    res = bpy.ops.droplets.generate()
    print("droplets.generate result:", res)
    assert res == {'FINISHED'}
finally:
    dg.unregister()
print("BLENDER 5.2 MATERIAL VERIFICATION PASSED")
