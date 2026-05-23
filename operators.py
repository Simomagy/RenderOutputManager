import bpy
import os
import json
import subprocess
from bpy.props import StringProperty, BoolProperty, IntProperty

from . import properties


# ==================== JSON PRESET SYSTEM ====================

_FORMAT_EXT = {
    'PNG': 'png',
    'JPEG': 'jpg',
    'TIFF': 'tif',
    'OPEN_EXR': 'exr',
}

def get_presets_file_path():
    """Return the path to the JSON presets file"""
    addon_dir = os.path.dirname(os.path.realpath(__file__))
    return os.path.join(addon_dir, "global_presets.json")

def get_all_resolutions():
    """Get all available resolutions (base + custom) as a dictionary"""
    resolutions = {
        'UHD_H': (3840, 2160),
        'UHD_V': (2160, 3840),
        'FHD_H': (1920, 1080),
        'FHD_V': (1080, 1920),
        'HD_H': (1280, 720),
        'HD_V': (720, 1280),
    }
    # Read from in-memory cache — no file I/O
    for res in _custom_resolutions_cache:
        res_id = res.get('id')
        res_x = res.get('width')
        res_y = res.get('height')
        if res_id and res_x and res_y:
            resolutions[res_id] = (res_x, res_y)
    return resolutions

_custom_resolutions_cache = []

def get_cached_custom_resolutions():
    """Returns the in-memory cache of custom resolutions (safe to call from draw())"""
    return _custom_resolutions_cache

def load_custom_resolutions_from_json(data):
    """Load custom resolutions from JSON and update RESOLUTION_ITEMS + cache"""
    global _custom_resolutions_cache

    properties.RESOLUTION_ITEMS = properties.BASE_RESOLUTION_ITEMS.copy()

    custom_resolutions = data.get('custom_resolutions', [])
    for res in custom_resolutions:
        res_id = res.get('id')
        res_name = res.get('name')
        res_x = res.get('width')
        res_y = res.get('height')
        res_desc = res.get('description', f"{res_name} - {res_x}×{res_y}")

        if res_id and res_name and res_x and res_y:
            properties.RESOLUTION_ITEMS.append((res_id, f"{res_name} ({res_x}×{res_y})", res_desc))

    _custom_resolutions_cache = list(custom_resolutions)

def load_presets_from_json(sync_scene=True):
    """Load presets from the JSON file"""
    try:
        presets_file = get_presets_file_path()

        if not os.path.exists(presets_file):
            default_data = {
                "global_presets": [],
                "active_preset_index": 0,
                "custom_resolutions": [],
                "default_settings": {
                    "base_path": "//renders/",
                    "filename_prefix": "render_",
                    "use_scene_name": False,
                    "use_incremental_save": True,
                    "render_file_format": "PNG",
                }
            }
            save_presets_to_json(default_data)
            return default_data

        with open(presets_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

            load_custom_resolutions_from_json(data)

            if sync_scene and 'batch_queue' in data and bpy.context.scene:
                scene = bpy.context.scene
                scene.batch_queue.clear()
                for item_data in data['batch_queue']:
                    item = scene.batch_queue.add()
                    item.name = item_data.get('name', 'Render Job')
                    item.resolution_preset = item_data.get('resolution_preset', 'FHD_H')
                    item.custom_x = item_data.get('custom_x', 1920)
                    item.custom_y = item_data.get('custom_y', 1080)
                    item.suffix = item_data.get('suffix', '')
                    item.enabled = item_data.get('enabled', True)

            return data

    except Exception as e:
        print(f"❌ Error loading presets: {str(e)}")
        return {
            "global_presets": [],
            "active_preset_index": 0,
            "custom_resolutions": [],
            "default_settings": {}
        }

def save_presets_to_json(data):
    """Save presets to the JSON file"""
    try:
        presets_file = get_presets_file_path()
        os.makedirs(os.path.dirname(presets_file), exist_ok=True)

        if bpy.context.scene:
            scene = bpy.context.scene
            batch_data = []
            for item in scene.batch_queue:
                batch_data.append({
                    'name': item.name,
                    'resolution_preset': item.resolution_preset,
                    'custom_x': item.custom_x,
                    'custom_y': item.custom_y,
                    'suffix': item.suffix,
                    'enabled': item.enabled
                })
            data['batch_queue'] = batch_data

        with open(presets_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        print(f"✅ Saved {len(data.get('global_presets', []))} presets to JSON")
        return True

    except Exception as e:
        print(f"❌ Error saving presets: {str(e)}")
        return False

def get_current_scene_settings():
    """Return current scene settings as a dict"""
    scene = bpy.context.scene

    return {
        "base_path": getattr(scene, 'base_path', ''),
        "filename_prefix": getattr(scene, 'filename_prefix', ''),
        "use_scene_name": getattr(scene, 'use_scene_name', False),
        "use_incremental_save": getattr(scene, 'use_incremental_save', True),
        "render_file_format": getattr(scene, 'render_file_format', 'PNG'),
    }

def apply_settings_to_scene(settings):
    """Apply a settings dict to the current scene"""
    scene = bpy.context.scene

    scene.base_path = settings.get('base_path', '')
    scene.filename_prefix = settings.get('filename_prefix', '')
    scene.use_scene_name = settings.get('use_scene_name', False)
    scene.use_incremental_save = settings.get('use_incremental_save', True)
    if 'render_file_format' in settings:
        scene.render_file_format = settings['render_file_format']


# ==================== OPERATORS ====================

class SavePreset(bpy.types.Operator):
    """Save current settings as a global preset"""
    bl_idname = "render.save_preset"
    bl_label = "Save Preset"

    preset_name: StringProperty(name="Preset Name", default="New Preset")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "preset_name")

    def execute(self, context):
        try:
            print(f"\n📝 Saving preset '{self.preset_name}'...")

            data = load_presets_from_json()
            current_settings = get_current_scene_settings()
            current_settings["name"] = self.preset_name

            for i, preset in enumerate(data["global_presets"]):
                if preset.get("name") == self.preset_name:
                    data["global_presets"][i] = current_settings
                    data["active_preset_index"] = i
                    save_presets_to_json(data)
                    self.report({'INFO'}, f"✅ Preset '{self.preset_name}' updated!")
                    return {'FINISHED'}

            data["global_presets"].append(current_settings)
            data["active_preset_index"] = len(data["global_presets"]) - 1

            if save_presets_to_json(data):
                self.report({'INFO'}, f"✅ Preset '{self.preset_name}' saved! ({len(data['global_presets'])} total)")
                return {'FINISHED'}
            else:
                self.report({'ERROR'}, "❌ Error saving preset")
                return {'CANCELLED'}

        except Exception as e:
            print(f"❌ Error saving preset: {str(e)}")
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}


class LoadPreset(bpy.types.Operator):
    """Load settings from global preset (directly or from active selection)"""
    bl_idname = "render.load_preset"
    bl_label = "Load Preset"

    preset_index: bpy.props.IntProperty(default=-1, description="Index of preset to load directly. If -1, use active preset")

    def execute(self, context):
        try:
            data = load_presets_from_json()
            presets = data.get("global_presets", [])

            if not presets:
                self.report({'ERROR'}, "❌ No presets available")
                return {'CANCELLED'}

            if self.preset_index >= 0:
                if self.preset_index >= len(presets):
                    self.report({'ERROR'}, f"❌ Invalid preset index: {self.preset_index}")
                    return {'CANCELLED'}
                target_index = self.preset_index
                data["active_preset_index"] = target_index
                save_presets_to_json(data)
            else:
                target_index = data.get("active_preset_index", 0)
                if target_index >= len(presets):
                    target_index = 0
                    data["active_preset_index"] = 0
                    save_presets_to_json(data)

            preset = presets[target_index]
            apply_settings_to_scene(preset)

            preset_name = preset.get("name", f"Preset {target_index}")
            if self.preset_index >= 0:
                self.report({'INFO'}, f"✅ Loaded preset: {preset_name}")
                print(f"✅ Direct loaded preset '{preset_name}'")
            else:
                self.report({'INFO'}, f"✅ Loaded active preset: {preset_name}")

            return {'FINISHED'}

        except Exception as e:
            print(f"❌ Error loading preset: {str(e)}")
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class DeletePreset(bpy.types.Operator):
    """Delete the currently active global preset"""
    bl_idname = "render.delete_preset"
    bl_label = "Delete Active Preset"
    bl_description = "Delete the currently active global preset (cannot be undone)"

    def invoke(self, context, event):
        try:
            data = load_presets_from_json()
            presets = data.get("global_presets", [])
            active_index = data.get("active_preset_index", 0)

            if not presets:
                self.report({'ERROR'}, "❌ No presets to delete")
                return {'CANCELLED'}

            if active_index >= len(presets):
                self.report({'ERROR'}, "❌ Invalid active preset")
                return {'CANCELLED'}

            preset_name = presets[active_index].get("name", f"Preset {active_index}")
            return context.window_manager.invoke_confirm(self, event, message=f"Delete preset '{preset_name}'?")

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

    def execute(self, context):
        try:
            data = load_presets_from_json()
            presets = data.get("global_presets", [])
            active_index = data.get("active_preset_index", 0)

            if not presets:
                self.report({'ERROR'}, "❌ No presets available")
                return {'CANCELLED'}

            if active_index >= len(presets):
                self.report({'ERROR'}, "❌ Invalid selected preset")
                return {'CANCELLED'}

            preset_name = presets[active_index].get("name", f"Preset {active_index}")
            del presets[active_index]

            if len(presets) == 0:
                data["active_preset_index"] = 0
            elif active_index >= len(presets):
                data["active_preset_index"] = len(presets) - 1
            else:
                data["active_preset_index"] = active_index

            save_presets_to_json(data)

            self.report({'INFO'}, f"🗑️ Deleted preset: {preset_name}")
            print(f"🗑️ Deleted preset '{preset_name}', remaining: {len(presets)}")
            return {'FINISHED'}

        except Exception as e:
            print(f"❌ Error deleting preset: {str(e)}")
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class SetActivePreset(bpy.types.Operator):
    """Set the active global preset"""
    bl_idname = "render.set_active_preset"
    bl_label = "Set Active Preset"

    preset_index: bpy.props.IntProperty()

    def execute(self, context):
        try:
            data = load_presets_from_json()
            presets = data.get("global_presets", [])

            if self.preset_index < 0 or self.preset_index >= len(presets):
                self.report({'ERROR'}, f"❌ Invalid preset index: {self.preset_index}")
                return {'CANCELLED'}

            data["active_preset_index"] = self.preset_index
            save_presets_to_json(data)

            preset_name = presets[self.preset_index].get("name", f"Preset {self.preset_index}")
            self.report({'INFO'}, f"✅ Selected preset: {preset_name}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class TestJsonPresets(bpy.types.Operator):
    """Test the JSON preset system"""
    bl_idname = "render.test_json_presets"
    bl_label = "Test JSON System"
    bl_description = "Test loading and saving of JSON presets"

    def execute(self, context):
        try:
            print("\n🧪 TESTING JSON PRESET SYSTEM")

            data = load_presets_from_json()
            presets = data.get("global_presets", [])
            active_index = data.get("active_preset_index", 0)

            print(f"✅ Loaded JSON data:")
            print(f"   • Presets found: {len(presets)}")
            print(f"   • Active index: {active_index}")
            print(f"   • JSON file path: {get_presets_file_path()}")

            for i, preset in enumerate(presets):
                name = preset.get("name", f"Preset {i}")
                print(f"   • [{i}] {name}")

            self.report({'INFO'}, f"✅ JSON system working! {len(presets)} presets found")
            return {'FINISHED'}

        except Exception as e:
            print(f"❌ JSON test failed: {str(e)}")
            self.report({'ERROR'}, f"❌ Test failed: {str(e)}")
            return {'CANCELLED'}


# ------------------------------------------------------------------------
# Utility Operators
# ------------------------------------------------------------------------

class OpenOutputPath(bpy.types.Operator):
    """Opens the output path in the explorer"""
    bl_idname = "wm.open_output_directory"
    bl_label = "Open Output Directory"

    filepath: StringProperty(subtype='DIR_PATH')

    def execute(self, context):
        filepath = os.path.normpath(self.filepath)
        if os.path.exists(filepath):
            if os.name == 'nt':
                subprocess.Popen(['explorer', filepath])
            elif os.name == 'posix':
                subprocess.Popen(['xdg-open', filepath])
        return {'FINISHED'}

class SaveCurrentRender(bpy.types.Operator):
    """Saves the current render result manually"""
    bl_idname = "render.save_current"
    bl_label = "Save Current Render"

    @classmethod
    def poll(cls, context):
        return 'Render Result' in bpy.data.images

    def execute(self, context):
        scene = context.scene
        base_dir = bpy.path.abspath(scene.base_path)

        if not os.path.exists(base_dir):
            os.makedirs(base_dir)

        if scene.use_scene_name:
            prefix = scene.name + "_"
        else:
            prefix = scene.filename_prefix

        index = 0
        for filename in os.listdir(base_dir):
            if filename.startswith(prefix):
                try:
                    num = int(filename[len(prefix):filename.rfind('.')])
                    index = max(index, num)
                except ValueError:
                    pass

        index += 1

        file_ext = _FORMAT_EXT.get(scene.render_file_format, 'png')
        file_path = os.path.join(base_dir, f"{prefix}{index:04d}.{file_ext}")

        scene.render.filepath = file_path

        try:
            img = bpy.data.images['Render Result']
            img.save_render(filepath=file_path)
            self.report({'INFO'}, f"Render saved to {file_path}")
        except KeyError:
            self.report({'ERROR'}, "No render result available to save")
            return {'CANCELLED'}

        return {'FINISHED'}

class ResetToDefaults(bpy.types.Operator):
    """Resets all settings to default values"""
    bl_idname = "render.reset_defaults"
    bl_label = "Reset to Defaults"

    _FACTORY_DEFAULTS = {
        "base_path": "//renders/",
        "filename_prefix": "render_",
        "use_scene_name": False,
        "use_incremental_save": True,
        "render_file_format": "PNG",
    }

    def execute(self, context):
        try:
            data = load_presets_from_json()
            raw = data.get("default_settings", {})
            default_settings = {k: raw[k] for k in self._FACTORY_DEFAULTS if k in raw} or self._FACTORY_DEFAULTS

            apply_settings_to_scene(default_settings)

            self.report({'INFO'}, "✅ Settings reset to defaults")
            return {'FINISHED'}

        except Exception as e:
            print(f"❌ Error resetting to defaults: {str(e)}")
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class ApplyResolution(bpy.types.Operator):
    """Apply selected resolution preset to render settings"""
    bl_idname = "render.apply_resolution_preset"
    bl_label = "Apply Resolution"

    def execute(self, context):
        scene = context.scene
        render = scene.render

        resolutions = get_all_resolutions()

        if scene.resolution_preset in resolutions:
            width, height = resolutions[scene.resolution_preset]
            render.resolution_x = width
            render.resolution_y = height
            self.report({'INFO'}, f"Resolution set to {width}x{height}")
        else:
            self.report({'INFO'}, "Using custom resolution")

        return {'FINISHED'}


class SavePreferencesSafe(bpy.types.Operator):
    """Safely save user preferences outside of drawing context"""
    bl_idname = "render.save_preferences_safe"
    bl_label = "Save Preferences"
    bl_description = "Safely save user preferences to persist global presets"

    def execute(self, context):
        try:
            def save_delayed():
                try:
                    bpy.ops.wm.save_userpref()
                    print("✅ User preferences saved successfully")
                    return None
                except Exception as e:
                    print(f"❌ Failed to save user preferences: {str(e)}")
                    return None

            bpy.app.timers.register(save_delayed, first_interval=0.1)

            self.report({'INFO'}, "💾 Preferences save scheduled")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error scheduling save: {str(e)}")
            return {'CANCELLED'}

class AddBatchItem(bpy.types.Operator):
    """Add current settings to batch queue"""
    bl_idname = "render.add_batch_item"
    bl_label = "Add to Queue"

    def execute(self, context):
        scene = context.scene
        item = scene.batch_queue.add()
        item.resolution_preset = scene.resolution_preset

        res_name = item.resolution_preset
        for res_id, res_label, _ in properties.RESOLUTION_ITEMS:
            if res_id == item.resolution_preset:
                res_name = res_label
                break

        item.name = res_name

        if item.resolution_preset == 'CUSTOM':
            item.suffix = f"_{scene.render.resolution_x}x{scene.render.resolution_y}"
            item.name = f"Custom {scene.render.resolution_x}x{scene.render.resolution_y}"
            item.custom_x = scene.render.resolution_x
            item.custom_y = scene.render.resolution_y
        else:
            suffix_map = {
                'UHD_H': '_4k', 'UHD_V': '_4k_vert',
                'CINEMATIC_4K_H': '_4k_dci', 'CINEMATIC_4K_V': '_4k_dci_vert',
                'FHD_H': '_1080p', 'FHD_V': '_1080p_vert',
                'HD_H': '_720p', 'HD_V': '_720p_vert',
            }
            item.suffix = suffix_map.get(item.resolution_preset, f"_{item.resolution_preset}")

        data = load_presets_from_json(sync_scene=False)
        save_presets_to_json(data)

        return {'FINISHED'}

class RemoveBatchItem(bpy.types.Operator):
    """Remove selected item from batch queue"""
    bl_idname = "render.remove_batch_item"
    bl_label = "Remove from Queue"

    def execute(self, context):
        scene = context.scene
        index = scene.batch_queue_index
        scene.batch_queue.remove(index)

        if index >= len(scene.batch_queue):
            scene.batch_queue_index = max(0, len(scene.batch_queue) - 1)

        data = load_presets_from_json(sync_scene=False)
        save_presets_to_json(data)

        return {'FINISHED'}

class StartBatchRender(bpy.types.Operator):
    """Start the batch rendering process"""
    bl_idname = "render.start_batch"
    bl_label = "Start Batch"

    def execute(self, context):
        scene = context.scene
        if len(scene.batch_queue) == 0:
            self.report({'WARNING'}, "Batch queue is empty")
            return {'CANCELLED'}

        scene.is_batch_rendering = True
        scene.batch_current_index = 0

        from .handlers import process_next_batch_item
        process_next_batch_item(scene)

        return {'FINISHED'}

class CancelBatchRender(bpy.types.Operator):
    """Stop the batch rendering process"""
    bl_idname = "render.cancel_batch"
    bl_label = "Stop Batch"

    def execute(self, context):
        context.scene.is_batch_rendering = False
        self.report({'INFO'}, "Batch rendering cancelled")
        return {'FINISHED'}

class CameraFromView(bpy.types.Operator):
    """Create a camera from the current viewport view"""
    bl_idname = "view3d.camera_from_view"
    bl_label = "Camera From View"
    bl_description = "Add a camera at the current viewport position and rotation"

    @classmethod
    def poll(cls, context):
        return context.space_data.type == 'VIEW_3D'

    def execute(self, context):
        try:
            region_3d = context.space_data.region_3d

            if region_3d is None:
                self.report({'ERROR'}, "❌ Cannot access 3D view")
                return {'CANCELLED'}

            camera_data = bpy.data.cameras.new(name="Camera")
            camera_object = bpy.data.objects.new(name="Camera", object_data=camera_data)

            context.scene.collection.objects.link(camera_object)

            view_matrix = region_3d.view_matrix.inverted()

            camera_object.location = view_matrix.to_translation()
            camera_object.rotation_euler = view_matrix.to_euler()
            camera_object.scale = (0.2, 0.2, 0.2)

            for obj in context.selected_objects:
                obj.select_set(False)

            camera_object.select_set(True)
            context.view_layer.objects.active = camera_object

            self.report({'INFO'}, f"✅ Camera created: {camera_object.name}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class MoveCameraToView(bpy.types.Operator):
    """Move selected camera to current viewport view"""
    bl_idname = "view3d.move_camera_to_view"
    bl_label = "Move Camera To View"
    bl_description = "Move the selected camera to the current viewport position and rotation"

    @classmethod
    def poll(cls, context):
        if context.space_data.type != 'VIEW_3D':
            return False
        if context.active_object is None:
            return False
        return context.active_object.type == 'CAMERA'

    def execute(self, context):
        try:
            region_3d = context.space_data.region_3d

            if region_3d is None:
                self.report({'ERROR'}, "❌ Cannot access 3D view")
                return {'CANCELLED'}

            camera_object = context.active_object

            if camera_object.type != 'CAMERA':
                self.report({'ERROR'}, "❌ Selected object is not a camera")
                return {'CANCELLED'}

            view_matrix = region_3d.view_matrix.inverted()

            camera_object.location = view_matrix.to_translation()
            camera_object.rotation_euler = view_matrix.to_euler()

            self.report({'INFO'}, f"✅ Camera moved: {camera_object.name}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class SaveResolutionToCamera(bpy.types.Operator):
    """Save current render resolution to selected camera"""
    bl_idname = "camera.save_resolution"
    bl_label = "Save Resolution to Camera"
    bl_description = "Save the current render resolution as custom properties on this camera"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'CAMERA'

    def execute(self, context):
        try:
            camera_object = context.active_object
            render = context.scene.render

            camera_object["resolution_x"] = render.resolution_x
            camera_object["resolution_y"] = render.resolution_y

            self.report({'INFO'}, f"✅ Resolution saved to {camera_object.name}: {render.resolution_x}x{render.resolution_y}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class ApplyCameraResolution(bpy.types.Operator):
    """Apply saved resolution from camera to render settings"""
    bl_idname = "camera.apply_resolution"
    bl_label = "Apply Camera Resolution"
    bl_description = "Apply the resolution saved on this camera to render settings"

    @classmethod
    def poll(cls, context):
        if context.active_object is None or context.active_object.type != 'CAMERA':
            return False
        camera = context.active_object
        return "resolution_x" in camera and "resolution_y" in camera

    def execute(self, context):
        try:
            camera_object = context.active_object
            render = context.scene.render

            res_x = camera_object.get("resolution_x")
            res_y = camera_object.get("resolution_y")

            if res_x is None or res_y is None:
                self.report({'ERROR'}, "❌ No resolution saved on this camera")
                return {'CANCELLED'}

            render.resolution_x = res_x
            render.resolution_y = res_y

            self.report({'INFO'}, f"✅ Resolution applied: {res_x}x{res_y}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class ClearCameraResolution(bpy.types.Operator):
    """Clear saved resolution from camera"""
    bl_idname = "camera.clear_resolution"
    bl_label = "Clear Camera Resolution"
    bl_description = "Remove the saved resolution from this camera"

    @classmethod
    def poll(cls, context):
        if context.active_object is None or context.active_object.type != 'CAMERA':
            return False
        camera = context.active_object
        return "resolution_x" in camera or "resolution_y" in camera

    def execute(self, context):
        try:
            camera_object = context.active_object

            if "resolution_x" in camera_object:
                del camera_object["resolution_x"]
            if "resolution_y" in camera_object:
                del camera_object["resolution_y"]

            self.report({'INFO'}, f"✅ Resolution cleared from {camera_object.name}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class SaveResolutionToCameraDirect(bpy.types.Operator):
    """Save current render resolution to specified camera"""
    bl_idname = "camera.save_resolution_direct"
    bl_label = "Save Resolution to Camera"
    bl_description = "Save the current render resolution to this camera"

    camera_name: StringProperty(name="Camera Name")

    def execute(self, context):
        try:
            camera_object = bpy.data.objects.get(self.camera_name)

            if not camera_object or camera_object.type != 'CAMERA':
                self.report({'ERROR'}, f"❌ Camera '{self.camera_name}' not found")
                return {'CANCELLED'}

            render = context.scene.render

            camera_object["resolution_x"] = render.resolution_x
            camera_object["resolution_y"] = render.resolution_y

            self.report({'INFO'}, f"✅ Resolution saved to {camera_object.name}: {render.resolution_x}x{render.resolution_y}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class ApplyCameraResolutionDirect(bpy.types.Operator):
    """Apply saved resolution from specified camera to render settings"""
    bl_idname = "camera.apply_resolution_direct"
    bl_label = "Apply Camera Resolution"
    bl_description = "Apply the resolution saved on this camera to render settings"

    camera_name: StringProperty(name="Camera Name")

    def execute(self, context):
        try:
            camera_object = bpy.data.objects.get(self.camera_name)

            if not camera_object or camera_object.type != 'CAMERA':
                self.report({'ERROR'}, f"❌ Camera '{self.camera_name}' not found")
                return {'CANCELLED'}

            render = context.scene.render

            res_x = camera_object.get("resolution_x")
            res_y = camera_object.get("resolution_y")

            if res_x is None or res_y is None:
                self.report({'ERROR'}, f"❌ No resolution saved on {camera_object.name}")
                return {'CANCELLED'}

            render.resolution_x = res_x
            render.resolution_y = res_y

            self.report({'INFO'}, f"✅ Resolution applied from {camera_object.name}: {res_x}x{res_y}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class ClearCameraResolutionDirect(bpy.types.Operator):
    """Clear saved resolution from specified camera"""
    bl_idname = "camera.clear_resolution_direct"
    bl_label = "Clear Camera Resolution"
    bl_description = "Remove the saved resolution from this camera"

    camera_name: StringProperty(name="Camera Name")

    def execute(self, context):
        try:
            camera_object = bpy.data.objects.get(self.camera_name)

            if not camera_object or camera_object.type != 'CAMERA':
                self.report({'ERROR'}, f"❌ Camera '{self.camera_name}' not found")
                return {'CANCELLED'}

            if "resolution_x" in camera_object:
                del camera_object["resolution_x"]
            if "resolution_y" in camera_object:
                del camera_object["resolution_y"]

            self.report({'INFO'}, f"✅ Resolution cleared from {camera_object.name}")
            return {'FINISHED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class SetCameraResolutionPreset(bpy.types.Operator):
    """Set resolution preset for camera"""
    bl_idname = "camera.set_resolution_preset"
    bl_label = "Set Camera Resolution"
    bl_description = "Choose a resolution preset for this camera"

    camera_name: StringProperty(name="Camera Name")
    resolution_preset: StringProperty(name="Resolution Preset")

    def invoke(self, context, event):
        context.window_manager.popup_menu(self.draw_menu, title=f"Resolution for {self.camera_name}")
        return {'FINISHED'}

    def draw_menu(self, menu, context):
        layout = menu.layout

        from . import properties

        for res_id, res_label, res_desc in properties.RESOLUTION_ITEMS:
            if res_id != 'CUSTOM':
                op = layout.operator("camera.apply_resolution_preset_to_camera", text=res_label)
                op.camera_name = self.camera_name
                op.resolution_preset = res_id

    def execute(self, context):
        return {'FINISHED'}

class ApplyResolutionPresetToCamera(bpy.types.Operator):
    """Apply resolution preset to camera"""
    bl_idname = "camera.apply_resolution_preset_to_camera"
    bl_label = "Apply Resolution Preset"
    bl_description = "Apply this resolution preset to the camera"

    camera_name: StringProperty(name="Camera Name")
    resolution_preset: StringProperty(name="Resolution Preset")

    def execute(self, context):
        try:
            camera_object = bpy.data.objects.get(self.camera_name)

            if not camera_object or camera_object.type != 'CAMERA':
                self.report({'ERROR'}, f"❌ Camera '{self.camera_name}' not found")
                return {'CANCELLED'}

            resolutions = get_all_resolutions()

            if self.resolution_preset in resolutions:
                width, height = resolutions[self.resolution_preset]
                camera_object["resolution_x"] = width
                camera_object["resolution_y"] = height
                self.report({'INFO'}, f"✅ {camera_object.name}: {width}×{height}")
                return {'FINISHED'}
            else:
                self.report({'ERROR'}, f"❌ Preset '{self.resolution_preset}' not found")
                return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class AddCustomResolution(bpy.types.Operator):
    """Add a new custom resolution preset"""
    bl_idname = "render.add_custom_resolution"
    bl_label = "Add Custom Resolution"
    bl_description = "Add a new custom resolution to the presets list"

    name: StringProperty(name="Name", default="New Resolution")
    width: IntProperty(name="Width", default=1920, min=1, max=16384)
    height: IntProperty(name="Height", default=1080, min=1, max=16384)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "name")
        layout.prop(self, "width")
        layout.prop(self, "height")

    def execute(self, context):
        try:
            data = load_presets_from_json(sync_scene=False)

            if 'custom_resolutions' not in data:
                data['custom_resolutions'] = []

            res_id = f"CUSTOM_{self.name.upper().replace(' ', '_')}"

            for res in data['custom_resolutions']:
                if res.get('id') == res_id:
                    self.report({'ERROR'}, f"❌ A resolution named '{self.name}' already exists")
                    return {'CANCELLED'}

            new_resolution = {
                'id': res_id,
                'name': self.name,
                'width': self.width,
                'height': self.height,
                'description': f"{self.name} - {self.width}×{self.height}"
            }

            data['custom_resolutions'].append(new_resolution)

            if save_presets_to_json(data):
                load_custom_resolutions_from_json(data)
                self.report({'INFO'}, f"✅ Resolution '{self.name}' added!")
                return {'FINISHED'}
            else:
                self.report({'ERROR'}, "❌ Error saving")
                return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class EditCustomResolution(bpy.types.Operator):
    """Edit an existing custom resolution preset"""
    bl_idname = "render.edit_custom_resolution"
    bl_label = "Edit Custom Resolution"
    bl_description = "Edit an existing custom resolution"

    resolution_id: StringProperty(name="Resolution ID")
    name: StringProperty(name="Name", default="")
    width: IntProperty(name="Width", default=1920, min=1, max=16384)
    height: IntProperty(name="Height", default=1080, min=1, max=16384)

    def invoke(self, context, event):
        try:
            data = load_presets_from_json(sync_scene=False)
            custom_resolutions = data.get('custom_resolutions', [])

            for res in custom_resolutions:
                if res.get('id') == self.resolution_id:
                    self.name = res.get('name', '')
                    self.width = res.get('width', 1920)
                    self.height = res.get('height', 1080)
                    break

        except Exception as e:
            print(f"❌ Error loading resolution: {str(e)}")

        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "name")
        layout.prop(self, "width")
        layout.prop(self, "height")

    def execute(self, context):
        try:
            data = load_presets_from_json(sync_scene=False)
            custom_resolutions = data.get('custom_resolutions', [])

            for res in custom_resolutions:
                if res.get('id') == self.resolution_id:
                    res['name'] = self.name
                    res['width'] = self.width
                    res['height'] = self.height
                    res['description'] = f"{self.name} - {self.width}×{self.height}"
                    break

            if save_presets_to_json(data):
                load_custom_resolutions_from_json(data)
                self.report({'INFO'}, f"✅ Resolution '{self.name}' updated!")
                return {'FINISHED'}
            else:
                self.report({'ERROR'}, "❌ Error saving")
                return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}

class DeleteCustomResolution(bpy.types.Operator):
    """Delete a custom resolution preset"""
    bl_idname = "render.delete_custom_resolution"
    bl_label = "Delete Custom Resolution"
    bl_description = "Delete a custom resolution from the presets list"

    resolution_id: StringProperty(name="Resolution ID")
    resolution_name: StringProperty(name="Resolution Name")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event,
            message=f"Delete resolution '{self.resolution_name}'?"
        )

    def execute(self, context):
        try:
            data = load_presets_from_json(sync_scene=False)
            custom_resolutions = data.get('custom_resolutions', [])

            data['custom_resolutions'] = [
                res for res in custom_resolutions
                if res.get('id') != self.resolution_id
            ]

            if save_presets_to_json(data):
                load_custom_resolutions_from_json(data)
                self.report({'INFO'}, f"✅ Resolution '{self.resolution_name}' deleted!")
                return {'FINISHED'}
            else:
                self.report({'ERROR'}, "❌ Error saving")
                return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"❌ Error: {str(e)}")
            return {'CANCELLED'}


# Registration
classes = (
    SavePreset,
    LoadPreset,
    DeletePreset,
    SetActivePreset,
    TestJsonPresets,
    OpenOutputPath,
    SaveCurrentRender,
    ResetToDefaults,
    ApplyResolution,
    AddBatchItem,
    RemoveBatchItem,
    StartBatchRender,
    CancelBatchRender,
    SavePreferencesSafe,
    CameraFromView,
    MoveCameraToView,
    SaveResolutionToCamera,
    ApplyCameraResolution,
    ClearCameraResolution,
    SaveResolutionToCameraDirect,
    ApplyCameraResolutionDirect,
    ClearCameraResolutionDirect,
    SetCameraResolutionPreset,
    ApplyResolutionPresetToCamera,
    AddCustomResolution,
    EditCustomResolution,
    DeleteCustomResolution,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
