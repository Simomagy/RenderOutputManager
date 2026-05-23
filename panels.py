import bpy
from bpy.types import Panel, PropertyGroup, UIList
import os
from bpy.props import StringProperty, BoolProperty

from .operators import load_presets_from_json, save_presets_to_json, get_cached_custom_resolutions


class ROMUIPanelsState(PropertyGroup):
    show_presets: bpy.props.BoolProperty(name="Show Presets", default=True)
    show_resolution: bpy.props.BoolProperty(name="Show Resolution", default=True)
    show_output: bpy.props.BoolProperty(name="Show Output", default=True)
    show_actions: bpy.props.BoolProperty(name="Show Actions", default=True)
    show_batch: bpy.props.BoolProperty(name="Show Batch Render", default=True)


class RENDER_UL_resolution_queue(UIList):
    """UI List for Batch Render Queue"""
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)
            row.prop(item, "enabled", text="")
            row.label(text=item.name, icon='RENDER_STILL')
            row.prop(item, "suffix", text="")
            row.prop(item, "resolution_preset", text="")
        elif self.layout_type == 'GRID':
            layout.alignment = 'center'
            layout.label(text="", icon='RENDER_STILL')


class LayoutDemoPanel(Panel):
    bl_label = "Render Output Manager"
    bl_idname = "VIEW3D_PT_rom_main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Render Tools"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        ui_state = scene.rom_ui_panels

        # Resolution Section
        box = layout.box()
        row = box.row()
        row.prop(ui_state, "show_resolution", icon="TRIA_DOWN" if ui_state.show_resolution else "TRIA_RIGHT", emboss=False, text="Resolution", toggle=True)
        if ui_state.show_resolution:
            res_box = box.column()
            row = res_box.row(align=True)
            row.label(text=f"Current: {scene.render.resolution_x}×{scene.render.resolution_y}", icon='IMAGE')
            res_box.prop(scene, "resolution_preset", text="Preset")

            # Camera Resolutions
            cameras = [obj for obj in bpy.data.objects if obj.type == 'CAMERA']
            if cameras:
                res_box.separator()
                cam_box = res_box.box()

                header_row = cam_box.row()
                header_row.label(text="Camera Resolutions", icon='CAMERA_DATA')
                badge = header_row.row()
                badge.alignment = 'RIGHT'
                badge.label(text="Auto-apply", icon='CHECKMARK')

                for camera in cameras:
                    is_active = context.scene.camera == camera
                    row = cam_box.row(align=True)

                    icon = 'RADIOBUT_ON' if is_active else 'RADIOBUT_OFF'
                    row.label(text="", icon=icon)

                    split = row.split(factor=0.32)
                    split.label(text=camera.name)

                    right = split.row(align=True)
                    right.prop(camera, "rom_camera_resolution", text="")

                    has_res = "resolution_x" in camera and "resolution_y" in camera
                    sub = right.row(align=True)
                    sub.enabled = has_res
                    apply_op = sub.operator("camera.apply_resolution_direct", text="", icon='RENDER_STILL')
                    apply_op.camera_name = camera.name

            # Custom Resolutions Management
            res_box.separator()
            manage_box = res_box.box()
            manage_row = manage_box.row()
            manage_row.label(text="Manage Custom Resolutions", icon='PRESET')
            manage_row.operator("render.add_custom_resolution", text="", icon='ADD')

            custom_resolutions = get_cached_custom_resolutions()
            for res in custom_resolutions:
                res_id = res.get('id')
                res_name = res.get('name')
                res_x = res.get('width')
                res_y = res.get('height')

                row = manage_box.row(align=True)
                row.label(text=f"{res_name}: {res_x}×{res_y}", icon='IMAGE_DATA')

                edit_op = row.operator("render.edit_custom_resolution", text="", icon='GREASEPENCIL')
                edit_op.resolution_id = res_id

                delete_op = row.operator("render.delete_custom_resolution", text="", icon='TRASH')
                delete_op.resolution_id = res_id
                delete_op.resolution_name = res_name

        # Output Section
        box = layout.box()
        row = box.row()
        row.prop(ui_state, "show_output", icon="TRIA_DOWN" if ui_state.show_output else "TRIA_RIGHT", emboss=False, text="Output", toggle=True)
        if scene.rom_is_rendering:
            row.label(text="Rendering...", icon='RENDER_STILL')
        if ui_state.show_output:
            out_box = box.column()
            col = out_box.column(align=True)
            col.prop(scene, "base_path")
            col.separator()
            row = col.row()
            row.prop(scene, "use_scene_name", text="Use Scene Name")
            sub_row = row.row()
            sub_row.enabled = not scene.use_scene_name
            sub_row.prop(scene, "filename_prefix", text="Prefix")
            col.separator()
            row = col.row(align=True)
            row.prop(scene, "render_file_format", text="Format")
            row.prop(scene, "use_incremental_save", text="Incremental", toggle=True)

        # Batch Render Section
        box = layout.box()
        row = box.row()
        row.prop(ui_state, "show_batch", icon="TRIA_DOWN" if ui_state.show_batch else "TRIA_RIGHT", emboss=False, text="Multi-Resolution Batch", toggle=True)
        if ui_state.show_batch:
            batch_box = box.column()
            row = batch_box.row()
            row.template_list("RENDER_UL_resolution_queue", "", scene, "batch_queue", scene, "batch_queue_index", rows=5)

            col = row.column(align=True)
            col.operator("render.add_batch_item", icon='ADD', text="")
            col.operator("render.remove_batch_item", icon='REMOVE', text="")

            batch_box.separator()
            if scene.is_batch_rendering:
                batch_box.label(text=f"Rendering: {scene.batch_current_index + 1}/{len(scene.batch_queue)}", icon='TIME')
                batch_box.operator("render.cancel_batch", text="Stop Batch", icon='CANCEL')
            else:
                batch_box.operator("render.start_batch", text="Start Batch Render", icon='PLAY')

        # Actions Section
        box = layout.box()
        row = box.row()
        row.prop(ui_state, "show_actions", icon="TRIA_DOWN" if ui_state.show_actions else "TRIA_RIGHT", emboss=False, text="Actions", toggle=True)
        if ui_state.show_actions:
            actions_box = box.column()
            actions_col = actions_box.column(align=True)
            actions_col.separator()
            actions_col.operator("wm.open_output_directory", text="Open Output Directory", icon='FILE_FOLDER').filepath = scene.base_path
            actions_col.operator("render.save_current", text="Save Current Render", icon='RENDER_STILL')
            actions_col.operator("render.reset_defaults", text="Reset to Defaults", icon='FILE_REFRESH')
            actions_col.separator()
            if not ('Render Result' in bpy.data.images):
                actions_col.label(text="No render to save", icon="INFO")


def draw_header_button(self, context):
    layout = self.layout
    scene = context.scene

    if context.space_data.type == 'VIEW_3D':
        layout.separator()
        layout.operator("view3d.camera_from_view", text="Camera From View", icon='OUTLINER_OB_CAMERA')
        layout.operator("view3d.move_camera_to_view", text="Move Camera To View", icon='CAMERA_DATA')

    if not hasattr(scene, "rom_ui_panels") or not scene.rom_ui_panels.show_batch:
        return

    layout.separator()

    if scene.is_batch_rendering:
        layout.operator("render.cancel_batch", text="Stop Batch", icon='CANCEL')
        layout.label(text=f"Rendering: {scene.batch_current_index + 1}/{len(scene.batch_queue)}")
    else:
        if len(scene.batch_queue) > 0:
            layout.operator("render.start_batch", text="Batch Render", icon='PLAY')


# Registration
classes = (
    RENDER_UL_resolution_queue,
    LayoutDemoPanel,
)


def register():
    bpy.utils.register_class(ROMUIPanelsState)
    bpy.types.Scene.rom_ui_panels = bpy.props.PointerProperty(type=ROMUIPanelsState)
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.VIEW3D_HT_header.append(draw_header_button)

def unregister():
    bpy.types.VIEW3D_HT_header.remove(draw_header_button)

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.rom_ui_panels
    bpy.utils.unregister_class(ROMUIPanelsState)
