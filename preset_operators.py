import bpy
import os

class ROM_OT_SavePreset(bpy.types.Operator):
    """Save current render settings as a new preset"""
    bl_idname = "rom.save_preset"
    bl_label = "Save Preset"
    bl_description = "Save current render settings as a new preset"
    bl_options = {'REGISTER', 'UNDO'}

    preset_name: bpy.props.StringProperty(
        name="Preset Name",
        default="New Preset",
        description="Name for the new preset"
    )

    preset_description: bpy.props.StringProperty(
        name="Description",
        default="",
        description="Optional description for this preset"
    )

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "preset_name")
        layout.prop(self, "preset_description")

    def execute(self, context):
        scene = context.scene
        preset_collection = scene.rom_presets

        new_preset = preset_collection.presets.add()
        new_preset.name = self.preset_name
        new_preset.description = self.preset_description

        new_preset.resolution.x = scene.render.resolution_x
        new_preset.resolution.y = scene.render.resolution_y
        new_preset.resolution.percentage = scene.render.resolution_percentage

        new_preset.output.base_path = scene.base_path if hasattr(scene, 'base_path') else "//"
        new_preset.output.use_scene_name = scene.use_scene_name if hasattr(scene, 'use_scene_name') else True
        new_preset.output.filename_prefix = scene.filename_prefix if hasattr(scene, 'filename_prefix') else "render_"
        new_preset.output.file_format = scene.render_file_format if hasattr(scene, 'render_file_format') else 'PNG'
        new_preset.output.color_mode = scene.render.image_settings.color_mode
        new_preset.output.compression = scene.render.image_settings.compression

        new_preset.frame_start = scene.frame_start
        new_preset.frame_end = scene.frame_end
        new_preset.use_custom_frame_range = True

        if scene.render.engine == 'CYCLES':
            new_preset.samples = scene.cycles.samples
            new_preset.use_custom_samples = True
        elif scene.render.engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
            try:
                new_preset.samples = scene.eevee.taa_render_samples
                new_preset.use_custom_samples = True
            except AttributeError:
                pass

        self.report({'INFO'}, f"Preset '{self.preset_name}' saved successfully")
        return {'FINISHED'}

class ROM_OT_LoadPreset(bpy.types.Operator):
    """Load and apply preset settings"""
    bl_idname = "rom.load_preset"
    bl_label = "Load Preset"
    bl_description = "Load and apply preset settings"
    bl_options = {'REGISTER', 'UNDO'}

    preset_index: bpy.props.IntProperty()

    def execute(self, context):
        scene = context.scene
        preset_collection = scene.rom_presets

        if self.preset_index < 0 or self.preset_index >= len(preset_collection.presets):
            self.report({'ERROR'}, "Invalid preset index")
            return {'CANCELLED'}

        preset = preset_collection.presets[self.preset_index]
        preset_collection.active_preset_index = self.preset_index

        scene.render.resolution_x = preset.resolution.x
        scene.render.resolution_y = preset.resolution.y
        scene.render.resolution_percentage = preset.resolution.percentage

        if hasattr(scene, 'base_path'):
            scene.base_path = preset.output.base_path
        if hasattr(scene, 'use_scene_name'):
            scene.use_scene_name = preset.output.use_scene_name
        if hasattr(scene, 'filename_prefix'):
            scene.filename_prefix = preset.output.filename_prefix
        if hasattr(scene, 'render_file_format'):
            scene.render_file_format = preset.output.file_format

        scene.render.image_settings.color_mode = preset.output.color_mode
        scene.render.image_settings.compression = preset.output.compression

        if preset.use_custom_frame_range:
            scene.frame_start = preset.frame_start
            scene.frame_end = preset.frame_end

        if preset.use_custom_samples:
            if scene.render.engine == 'CYCLES':
                scene.cycles.samples = preset.samples
            elif scene.render.engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
                try:
                    scene.eevee.taa_render_samples = preset.samples
                except AttributeError:
                    pass

        self.report({'INFO'}, f"Preset '{preset.name}' loaded successfully")
        return {'FINISHED'}

class ROM_OT_DeletePreset(bpy.types.Operator):
    """Delete this preset"""
    bl_idname = "rom.delete_preset"
    bl_label = "Delete Preset"
    bl_description = "Delete this preset"
    bl_options = {'REGISTER', 'UNDO'}

    preset_index: bpy.props.IntProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        scene = context.scene
        preset_collection = scene.rom_presets

        if self.preset_index < 0 or self.preset_index >= len(preset_collection.presets):
            self.report({'ERROR'}, "Invalid preset index")
            return {'CANCELLED'}

        preset_name = preset_collection.presets[self.preset_index].name
        preset_collection.presets.remove(self.preset_index)

        if preset_collection.active_preset_index >= len(preset_collection.presets):
            preset_collection.active_preset_index = len(preset_collection.presets) - 1

        self.report({'INFO'}, f"Preset '{preset_name}' deleted")
        return {'FINISHED'}

class ROM_OT_RenamePreset(bpy.types.Operator):
    """Rename this preset"""
    bl_idname = "rom.rename_preset"
    bl_label = "Rename Preset"
    bl_description = "Rename this preset"
    bl_options = {'REGISTER', 'UNDO'}

    preset_index: bpy.props.IntProperty()
    new_name: bpy.props.StringProperty(name="New Name", default="")

    def invoke(self, context, event):
        preset_collection = context.scene.rom_presets
        if self.preset_index >= 0 and self.preset_index < len(preset_collection.presets):
            self.new_name = preset_collection.presets[self.preset_index].name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        preset_collection = context.scene.rom_presets

        if self.preset_index < 0 or self.preset_index >= len(preset_collection.presets):
            return {'CANCELLED'}

        preset_collection.presets[self.preset_index].name = self.new_name
        self.report({'INFO'}, f"Preset renamed to '{self.new_name}'")
        return {'FINISHED'}

class ROM_OT_OverwritePreset(bpy.types.Operator):
    """Update this preset with current settings"""
    bl_idname = "rom.overwrite_preset"
    bl_label = "Overwrite Preset"
    bl_description = "Update this preset with current settings"
    bl_options = {'REGISTER', 'UNDO'}

    preset_index: bpy.props.IntProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        scene = context.scene
        preset_collection = scene.rom_presets

        if self.preset_index < 0 or self.preset_index >= len(preset_collection.presets):
            return {'CANCELLED'}

        preset = preset_collection.presets[self.preset_index]

        preset.resolution.x = scene.render.resolution_x
        preset.resolution.y = scene.render.resolution_y
        preset.resolution.percentage = scene.render.resolution_percentage

        preset.output.base_path = scene.base_path if hasattr(scene, 'base_path') else "//"
        preset.output.use_scene_name = scene.use_scene_name if hasattr(scene, 'use_scene_name') else True
        preset.output.filename_prefix = scene.filename_prefix if hasattr(scene, 'filename_prefix') else "render_"
        preset.output.file_format = scene.render_file_format if hasattr(scene, 'render_file_format') else 'PNG'
        preset.output.color_mode = scene.render.image_settings.color_mode
        preset.output.compression = scene.render.image_settings.compression

        preset.frame_start = scene.frame_start
        preset.frame_end = scene.frame_end

        if scene.render.engine == 'CYCLES':
            preset.samples = scene.cycles.samples
            preset.use_custom_samples = True
        elif scene.render.engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
            try:
                preset.samples = scene.eevee.taa_render_samples
                preset.use_custom_samples = True
            except AttributeError:
                pass

        self.report({'INFO'}, f"Preset '{preset.name}' updated with current settings")
        return {'FINISHED'}

class ROM_OT_DuplicatePreset(bpy.types.Operator):
    """Create a copy of this preset"""
    bl_idname = "rom.duplicate_preset"
    bl_label = "Duplicate Preset"
    bl_description = "Create a copy of this preset"
    bl_options = {'REGISTER', 'UNDO'}

    preset_index: bpy.props.IntProperty()

    def execute(self, context):
        preset_collection = context.scene.rom_presets

        if self.preset_index < 0 or self.preset_index >= len(preset_collection.presets):
            return {'CANCELLED'}

        source = preset_collection.presets[self.preset_index]
        new_preset = preset_collection.presets.add()

        new_preset.name = source.name + " Copy"
        new_preset.description = source.description

        new_preset.resolution.x = source.resolution.x
        new_preset.resolution.y = source.resolution.y
        new_preset.resolution.percentage = source.resolution.percentage

        new_preset.output.base_path = source.output.base_path
        new_preset.output.use_scene_name = source.output.use_scene_name
        new_preset.output.filename_prefix = source.output.filename_prefix
        new_preset.output.file_format = source.output.file_format
        new_preset.output.color_mode = source.output.color_mode
        new_preset.output.compression = source.output.compression

        new_preset.watermark.enabled = source.watermark.enabled
        new_preset.watermark.watermark_dir = source.watermark.watermark_dir
        new_preset.watermark.alpha = source.watermark.alpha

        new_preset.use_custom_frame_range = source.use_custom_frame_range
        new_preset.frame_start = source.frame_start
        new_preset.frame_end = source.frame_end
        new_preset.use_custom_samples = source.use_custom_samples
        new_preset.samples = source.samples

        self.report({'INFO'}, f"Preset '{source.name}' duplicated")
        return {'FINISHED'}


# Registration
classes = (
    ROM_OT_SavePreset,
    ROM_OT_LoadPreset,
    ROM_OT_DeletePreset,
    ROM_OT_RenamePreset,
    ROM_OT_OverwritePreset,
    ROM_OT_DuplicatePreset,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
