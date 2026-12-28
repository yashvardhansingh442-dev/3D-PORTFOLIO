bl_info = {
    "name": "Droplet Generator",
    "author": "AVU",
    "version": (1, 4, 7),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar (N) > Droplets",
    "description": "Scatter realistic water droplets over a mesh surface",
    "category": "Add Mesh",
}

from . import droplet_generator


def register():
    droplet_generator.register()


def unregister():
    droplet_generator.unregister()
