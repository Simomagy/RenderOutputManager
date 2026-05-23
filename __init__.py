bl_info = {
    "name": "!Render Output Manager",
    "author": "Prysma Studio",
    "version": (2, 0, 0),
    "blender": (5, 0, 0),
    "location": "View3D > Sidebar > Render Tools",
    "description": "Manages automatic render saving with presets and batch rendering",
    "warning": "",
    "doc_url": "",
    "category": "Render",
}

import bpy
import importlib
import sys
from . import properties
from . import operators
from . import panels
from . import handlers

from . import preset_properties
from . import preset_operators
from . import preset_panels

def register():
    preset_properties.register()
    preset_operators.register()
    preset_panels.register()

    properties.register()
    operators.register()
    panels.register()
    handlers.register()


def unregister():
    handlers.unregister()
    panels.unregister()
    operators.unregister()
    properties.unregister()

    preset_panels.unregister()
    preset_operators.unregister()
    preset_properties.unregister()
