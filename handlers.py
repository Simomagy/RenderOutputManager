import bpy
import os
from bpy.app.handlers import persistent

# Tracks the active camera per scene to detect changes
_last_active_camera = {}

_FORMAT_EXT = {
    'PNG': 'png',
    'JPEG': 'jpg',
    'TIFF': 'tif',
    'OPEN_EXR': 'exr',
}


def process_next_batch_item(scene):
    """Process the next item in the batch queue"""
    if not scene.is_batch_rendering:
        return

    # Skip disabled items iteratively (avoids recursion stack overflow)
    while scene.batch_current_index < len(scene.batch_queue):
        if scene.batch_queue[scene.batch_current_index].enabled:
            break
        scene.batch_current_index += 1

    if scene.batch_current_index >= len(scene.batch_queue):
        scene.is_batch_rendering = False
        print("✅ Batch Rendering Completed")
        return

    item = scene.batch_queue[scene.batch_current_index]
    print(f"🎬 Batch Render: Processing {item.name} ({scene.batch_current_index + 1}/{len(scene.batch_queue)})")

    # Apply resolution
    try:
        from .operators import get_all_resolutions
        resolutions = get_all_resolutions()
    except Exception as e:
        print(f"⚠️ Could not load resolutions for batch: {str(e)}")
        resolutions = {
            'UHD_H': (3840, 2160),
            'UHD_V': (2160, 3840),
            'FHD_H': (1920, 1080),
            'FHD_V': (1080, 1920),
            'HD_H': (1280, 720),
            'HD_V': (720, 1280),
        }

    if item.resolution_preset == 'CUSTOM':
        scene.render.resolution_x = item.custom_x
        scene.render.resolution_y = item.custom_y
    elif item.resolution_preset in resolutions:
        w, h = resolutions[item.resolution_preset]
        scene.render.resolution_x = w
        scene.render.resolution_y = h

    bpy.app.timers.register(trigger_render, first_interval=0.1)

def trigger_render():
    """Timer callback to start render"""
    try:
        # write_still=False because render_complete_handler handles saving
        bpy.ops.render.render('INVOKE_DEFAULT', write_still=False)
    except Exception as e:
        print(f"❌ Batch Render Error: {e}")
        bpy.context.scene.is_batch_rendering = False
    return None

@persistent
def depsgraph_update_handler(scene, depsgraph):
    """Auto-applies camera resolution when the active scene camera changes"""
    # Only run when scene data itself changed — filters out mesh edits, transforms, etc.
    if not depsgraph.id_type_updated('SCENE'):
        return

    current_camera = scene.camera
    scene_name = scene.name

    last_name = _last_active_camera.get(scene_name)
    current_name = current_camera.name if current_camera else None

    if current_name == last_name:
        return

    _last_active_camera[scene_name] = current_name

    if current_camera is None:
        return

    res_x = current_camera.get("resolution_x")
    res_y = current_camera.get("resolution_y")

    if res_x is not None and res_y is not None:
        if scene.render.resolution_x != res_x or scene.render.resolution_y != res_y:
            scene.render.resolution_x = res_x
            scene.render.resolution_y = res_y
            print(f"📷 Auto-applied resolution from '{current_name}': {res_x}×{res_y}")

@persistent
def render_begin_handler(scene):
    """Called when a render begins"""
    scene.rom_is_rendering = True

@persistent
def render_complete_handler(scene):
    """Called when a render completes"""
    if scene.use_scene_name:
        prefix = scene.name.replace(" ", "_") + "_"
    else:
        prefix = scene.filename_prefix.replace(" ", "_")
        if not prefix.endswith("_"):
            prefix += "_"

    # === BATCH LOGIC: Append Suffix ===
    if scene.is_batch_rendering:
        try:
            if scene.batch_current_index < len(scene.batch_queue):
                item = scene.batch_queue[scene.batch_current_index]
                if item.suffix:
                    if prefix.endswith("_"):
                        prefix = prefix[:-1]
                    prefix += item.suffix + "_"
        except Exception as e:
            print(f"Warning building batch prefix: {e}")
    # ==================================

    render_dir = bpy.path.abspath(scene.base_path)
    use_incremental = scene.use_incremental_save
    file_ext = _FORMAT_EXT.get(scene.render_file_format, 'png')
    is_batch = scene.is_batch_rendering

    # Defer save_render() outside the handler stack to avoid freezing Blender
    def do_save():
        if not os.path.exists(render_dir):
            os.makedirs(render_dir)

        index = 1
        if use_incremental:
            for fname in os.listdir(render_dir):
                if fname.startswith(prefix) and os.path.isfile(os.path.join(render_dir, fname)):
                    try:
                        part = fname[len(prefix):]
                        if '.' in part:
                            file_index = int(part.split('.')[0])
                            index = max(index, file_index + 1)
                    except (ValueError, IndexError):
                        pass

        final_render_path = os.path.join(render_dir, f"{prefix}{index:04d}.{file_ext}")

        try:
            img = bpy.data.images['Render Result']
            img.save_render(filepath=final_render_path)
            print(f"💾 Render saved to: {final_render_path}")
        except KeyError:
            print("⚠️ No Render Result found to save")

        scene.rom_is_rendering = False

        # === BATCH LOGIC: Trigger Next ===
        if is_batch:
            scene.batch_current_index += 1
            bpy.app.timers.register(lambda: process_next_batch_item(scene) or None, first_interval=0.5)

        return None

    bpy.app.timers.register(do_save, first_interval=0.1)

@persistent
def render_cancel_handler(scene):
    """Called when a render is cancelled"""
    scene.rom_is_rendering = False
    if scene.is_batch_rendering:
        scene.is_batch_rendering = False
        print("🛑 Batch Rendering Cancelled by User")

@persistent
def load_post_handler(dummy):
    """Called after a .blend file is loaded"""
    _last_active_camera.clear()
    try:
        from .operators import load_presets_from_json, get_all_resolutions
        load_presets_from_json(sync_scene=True)

        # Migrate cameras that have resolution custom properties but rom_camera_resolution == 'NONE'
        resolutions = get_all_resolutions()
        res_by_size = {(w, h): res_id for res_id, (w, h) in resolutions.items()}
        for obj in bpy.data.objects:
            if obj.type != 'CAMERA':
                continue
            res_x = obj.get("resolution_x")
            res_y = obj.get("resolution_y")
            if res_x is None or res_y is None:
                continue
            if obj.rom_camera_resolution != 'NONE':
                continue
            preset_id = res_by_size.get((int(res_x), int(res_y)))
            if preset_id:
                obj.rom_camera_resolution = preset_id

        print("✅ Custom resolutions loaded")
    except Exception as e:
        print(f"⚠️ Could not load custom resolutions on startup: {str(e)}")

def register():
    bpy.app.handlers.render_pre.append(render_begin_handler)
    bpy.app.handlers.render_complete.append(render_complete_handler)
    bpy.app.handlers.render_cancel.append(render_cancel_handler)
    bpy.app.handlers.load_post.append(load_post_handler)
    bpy.app.handlers.depsgraph_update_post.append(depsgraph_update_handler)

    try:
        from .operators import load_presets_from_json
        load_presets_from_json(sync_scene=False)
    except Exception as e:
        print(f"⚠️ Could not load custom resolutions on register: {str(e)}")

def unregister():
    if render_begin_handler in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.remove(render_begin_handler)
    if render_complete_handler in bpy.app.handlers.render_complete:
        bpy.app.handlers.render_complete.remove(render_complete_handler)
    if render_cancel_handler in bpy.app.handlers.render_cancel:
        bpy.app.handlers.render_cancel.remove(render_cancel_handler)
    if load_post_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(load_post_handler)
    if depsgraph_update_handler in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(depsgraph_update_handler)
