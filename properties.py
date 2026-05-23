import bpy
from bpy.props import StringProperty, BoolProperty, FloatProperty, EnumProperty, CollectionProperty, IntProperty, PointerProperty
from bpy.types import PropertyGroup, AddonPreferences


# Base resolution items (always available)
BASE_RESOLUTION_ITEMS = [
    ('CUSTOM', "Custom", "Use custom resolution"),
    ('UHD_H', "4K (3840×2160)", "4K UHD horizontal - 3840×2160"),
    ('UHD_V', "4K Vertical (2160×3840)", "4K UHD vertical - 2160×3840"),
    ('FHD_H', "1080p (1920×1080)", "Full HD horizontal - 1920×1080"),
    ('FHD_V', "1080p Vertical (1080×1920)", "Full HD vertical - 1080×1920"),
    ('HD_H', "720p (1280×720)", "HD horizontal - 1280×720"),
    ('HD_V', "720p Vertical (720×1280)", "HD vertical - 720×1280"),
]

# Populated dynamically with custom resolutions
RESOLUTION_ITEMS = BASE_RESOLUTION_ITEMS.copy()

def get_resolution_items(self, context):
    return RESOLUTION_ITEMS

def get_camera_resolution_items(self, context):
    items = [('NONE', "— None —", "No resolution assigned to this camera")]
    for res_id, res_label, res_desc in RESOLUTION_ITEMS:
        if res_id != 'CUSTOM':
            items.append((res_id, res_label, res_desc))
    return items

def update_camera_resolution(self, context):
    """Called when the user picks a preset from the camera dropdown"""
    if self.type != 'CAMERA':
        return
    preset = self.rom_camera_resolution
    if preset == 'NONE':
        if "resolution_x" in self:
            del self["resolution_x"]
        if "resolution_y" in self:
            del self["resolution_y"]
        return
    try:
        from .operators import get_all_resolutions
        resolutions = get_all_resolutions()
        if preset in resolutions:
            w, h = resolutions[preset]
            self["resolution_x"] = w
            self["resolution_y"] = h
    except Exception as e:
        print(f"⚠️ Camera resolution update failed: {e}")

def update_resolution_scene(self, context):
    """Apply the selected preset to render settings immediately"""
    try:
        from .operators import get_all_resolutions
        resolutions = get_all_resolutions()
        if self.resolution_preset in resolutions:
            w, h = resolutions[self.resolution_preset]
            self.render.resolution_x = w
            self.render.resolution_y = h
    except Exception as e:
        print(f"⚠️ Scene resolution update failed: {e}")

def update_render_file_format(self, context):
    """Sync the addon file format choice with Blender's render image settings"""
    self.render.image_settings.file_format = self.render_file_format

def update_resolution_suffix(self, context):
    """Update suffix based on selected resolution"""
    if self.resolution_preset == 'CUSTOM':
        self.suffix = f"_{self.custom_x}x{self.custom_y}"
        if self.name == "Render Job" or self.name.startswith("Custom "):
             self.name = f"Custom {self.custom_x}x{self.custom_y}"
    else:
        suffix_map = {
            'UHD_H': '_4k',
            'FHD_H': '_1080p', 'FHD_V': '_1080p_vert',
            'HD_H': '_720p', 'HD_V': '_720p_vert',
        }
        self.suffix = suffix_map.get(self.resolution_preset, f"_{self.resolution_preset.lower()}")

        for res_id, res_label, _ in RESOLUTION_ITEMS:
            if res_id == self.resolution_preset:
                self.name = res_label
                break

def get_addon_name():
    """Dynamically find the correct addon name"""
    current_module = __name__.split('.')[0] if '.' in __name__ else __name__

    possible_names = [
        current_module,
        "RenderOutputManager",
        "render_output_manager"
    ]

    for addon_key in bpy.context.preferences.addons.keys():
        if addon_key in possible_names:
            return addon_key

        if any(word in addon_key.lower() for word in ["render", "output", "manager"]):
            prefs = bpy.context.preferences.addons.get(addon_key)
            if prefs and hasattr(prefs, 'preferences') and prefs.preferences:
                if hasattr(prefs.preferences, 'global_render_presets'):
                    return addon_key

    return current_module


class RenderPreset(PropertyGroup):
    name: StringProperty(name="Preset Name", default="New Preset")
    base_path: StringProperty(name="Path")
    filename_prefix: StringProperty(name="Prefix")
    use_scene_name: BoolProperty(name="Use Scene Name")
    render_file_format: StringProperty(name="File Format")
    use_incremental_save: BoolProperty(name="Use Incremental Save")

class ResolutionQueueItem(PropertyGroup):
    """Item for the batch render queue"""
    name: StringProperty(name="Name", default="Render Job")
    resolution_preset: EnumProperty(
        name="Resolution",
        items=get_resolution_items,
        update=update_resolution_suffix
    )
    custom_x: IntProperty(name="Width", default=1920, min=1)
    custom_y: IntProperty(name="Height", default=1080, min=1)
    suffix: StringProperty(name="Suffix", default="_1080p", description="Suffix appended to filename")
    enabled: BoolProperty(name="Enabled", default=True)

class RenderOutputManagerPreferences(AddonPreferences):
    bl_idname = "RenderOutputManager"

    def draw(self, context):
        layout = self.layout
        layout.label(text="🌍 Render Output Manager - Nebula Studios")


# Registration
classes = (
    ResolutionQueueItem,
    RenderPreset,
    RenderOutputManagerPreferences,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.base_path = StringProperty(
        name="Path",
        default="//renders/",
        subtype='DIR_PATH',
        description="Base directory for saving renders"
    )

    bpy.types.Scene.filename_prefix = StringProperty(
        name="Prefix",
        default="render_",
        description="Fixed part of the filename"
    )

    bpy.types.Scene.use_scene_name = BoolProperty(
        name="Use Scene Name",
        default=False,
        description="Use the scene name as the prefix instead of custom text"
    )

    bpy.types.Scene.use_incremental_save = BoolProperty(
        name="Enable Incremental Save",
        default=True,
        description="Automatically increment the filename index on each render"
    )

    bpy.types.Scene.render_file_format = EnumProperty(
        name="File Format",
        items=[
            ('PNG', "PNG", "Portable Network Graphics"),
            ('JPEG', "JPEG", "Joint Photographic Experts Group"),
            ('TIFF', "TIFF", "Tagged Image File Format"),
            ('OPEN_EXR', "EXR", "OpenEXR"),
        ],
        default='PNG',
        update=update_render_file_format,
        description="Choose the render output file format"
    )

    bpy.types.Scene.rom_is_rendering = BoolProperty(
        name="Is Rendering",
        default=False,
        description="True while a render is in progress"
    )

    bpy.types.Scene.resolution_preset = EnumProperty(
        name="Resolution Preset",
        items=get_resolution_items,
        update=update_resolution_scene,
        description="Choose from predefined resolution presets"
    )

    bpy.types.Object.rom_camera_resolution = EnumProperty(
        name="Camera Resolution",
        items=get_camera_resolution_items,
        update=update_camera_resolution,
        description="Resolution preset assigned to this camera (auto-applied when active)"
    )

    bpy.types.Scene.batch_queue = CollectionProperty(type=ResolutionQueueItem)
    bpy.types.Scene.batch_queue_index = IntProperty(name="Active Queue Item", default=0)
    bpy.types.Scene.is_batch_rendering = BoolProperty(name="Is Batch Rendering", default=False)
    bpy.types.Scene.batch_current_index = IntProperty(name="Current Render Index", default=0)


def unregister():
    del bpy.types.Scene.base_path
    del bpy.types.Scene.filename_prefix
    del bpy.types.Scene.use_scene_name
    del bpy.types.Scene.use_incremental_save
    del bpy.types.Scene.render_file_format
    del bpy.types.Scene.rom_is_rendering
    del bpy.types.Scene.resolution_preset
    del bpy.types.Object.rom_camera_resolution
    del bpy.types.Scene.batch_queue
    del bpy.types.Scene.batch_queue_index
    del bpy.types.Scene.is_batch_rendering
    del bpy.types.Scene.batch_current_index

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
