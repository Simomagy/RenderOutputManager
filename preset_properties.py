import bpy

class ROM_ResolutionPreset(bpy.types.PropertyGroup):
    x: bpy.props.IntProperty(name="Width", default=1920, min=1)
    y: bpy.props.IntProperty(name="Height", default=1080, min=1)
    percentage: bpy.props.IntProperty(name="Resolution %", default=100, min=1, max=100)

class ROM_OutputPreset(bpy.types.PropertyGroup):
    base_path: bpy.props.StringProperty(name="Base Path", default="//", subtype='DIR_PATH')
    use_scene_name: bpy.props.BoolProperty(name="Use Scene Name", default=True)
    filename_prefix: bpy.props.StringProperty(name="Filename Prefix", default="render_")
    file_format: bpy.props.EnumProperty(
        name="File Format",
        items=[
            ('PNG', "PNG", ""),
            ('JPEG', "JPEG", ""),
            ('OPEN_EXR', "OpenEXR", ""),
            ('TIFF', "TIFF", ""),
        ],
        default='PNG'
    )
    color_mode: bpy.props.EnumProperty(
        name="Color Mode",
        items=[
            ('RGB', "RGB", ""),
            ('RGBA', "RGBA", ""),
            ('BW', "BW", ""),
        ],
        default='RGBA'
    )
    compression: bpy.props.IntProperty(name="Compression", default=15, min=0, max=100)

class ROM_WatermarkPreset(bpy.types.PropertyGroup):
    enabled: bpy.props.BoolProperty(name="Enable Watermark", default=False)
    watermark_dir: bpy.props.StringProperty(name="Watermark Directory", default="", subtype='DIR_PATH')
    alpha: bpy.props.FloatProperty(name="Alpha", default=1.0, min=0.0, max=1.0)

class ROM_CompositorPreset(bpy.types.PropertyGroup):
    preset_name: bpy.props.StringProperty(name="Preset Name", default="")
    enabled: bpy.props.BoolProperty(name="Enable Compositor Preset", default=False)

class ROM_RenderPreset(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(name="Preset Name", default="New Preset")
    description: bpy.props.StringProperty(name="Description", default="")

    resolution: bpy.props.PointerProperty(type=ROM_ResolutionPreset)
    output: bpy.props.PointerProperty(type=ROM_OutputPreset)
    watermark: bpy.props.PointerProperty(type=ROM_WatermarkPreset)
    compositor: bpy.props.PointerProperty(type=ROM_CompositorPreset)

    use_custom_frame_range: bpy.props.BoolProperty(name="Use Custom Frame Range", default=False)
    frame_start: bpy.props.IntProperty(name="Frame Start", default=1)
    frame_end: bpy.props.IntProperty(name="Frame End", default=250)

    use_custom_samples: bpy.props.BoolProperty(name="Use Custom Samples", default=False)
    samples: bpy.props.IntProperty(name="Samples", default=128, min=1)

    show_details: bpy.props.BoolProperty(name="Show Details", default=False)

class ROM_PresetCollection(bpy.types.PropertyGroup):
    presets: bpy.props.CollectionProperty(type=ROM_RenderPreset)
    active_preset_index: bpy.props.IntProperty(name="Active Preset", default=-1)


# Registration
classes = (
    ROM_ResolutionPreset,
    ROM_OutputPreset,
    ROM_WatermarkPreset,
    ROM_CompositorPreset,
    ROM_RenderPreset,
    ROM_PresetCollection,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.rom_presets = bpy.props.PointerProperty(type=ROM_PresetCollection)

def unregister():
    del bpy.types.Scene.rom_presets

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
