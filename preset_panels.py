import bpy

class ROM_PT_PresetPanel(bpy.types.Panel):
    bl_label = "Render Presets"
    bl_idname = "ROM_PT_preset_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Render Tools"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        preset_collection = scene.rom_presets

        header_row = layout.row(align=True)
        header_row.scale_y = 1.3
        header_row.operator("rom.save_preset", text="Save Current as Preset", icon='FILE_TICK')

        layout.separator()

        if len(preset_collection.presets) == 0:
            box = layout.box()
            box.label(text="No presets saved yet", icon='INFO')
            box.label(text="Save your current settings")
        else:
            layout.label(text=f"Saved Presets ({len(preset_collection.presets)}):", icon='PRESET')

            for i, preset in enumerate(preset_collection.presets):
                self.draw_preset_item(layout, context, preset, i, preset_collection)

    def draw_preset_item(self, layout, context, preset, index, preset_collection):
        is_active = (preset_collection.active_preset_index == index)

        box = layout.box()
        header_row = box.row(align=True)

        if is_active:
            header_row.label(text="▶", icon='NONE')
        else:
            header_row.label(text="  ", icon='BLANK1')

        icon = 'TRIA_DOWN' if preset.show_details else 'TRIA_RIGHT'
        header_row.prop(preset, "show_details", text="", icon=icon, emboss=False)
        header_row.label(text=preset.name)

        load_op = header_row.operator("rom.load_preset", text="", icon='PLAY' if not is_active else 'CHECKMARK')
        load_op.preset_index = index

        actions_row = header_row.row(align=True)
        actions_row.scale_x = 0.8

        rename_op = actions_row.operator("rom.rename_preset", text="", icon='OUTLINER_DATA_FONT')
        rename_op.preset_index = index

        overwrite_op = actions_row.operator("rom.overwrite_preset", text="", icon='FILE_REFRESH')
        overwrite_op.preset_index = index

        duplicate_op = actions_row.operator("rom.duplicate_preset", text="", icon='DUPLICATE')
        duplicate_op.preset_index = index

        delete_op = actions_row.operator("rom.delete_preset", text="", icon='X')
        delete_op.preset_index = index

        if preset.show_details:
            details_box = box.box()

            if preset.description:
                details_box.label(text=preset.description, icon='TEXT')
                details_box.separator()

            res_row = details_box.row()
            res_row.label(text="📐 Resolution:", icon='NONE')
            res_row.label(text=f"{preset.resolution.x}×{preset.resolution.y} ({preset.resolution.percentage}%)")

            out_row = details_box.row()
            out_row.label(text="💾 Format:", icon='NONE')
            out_row.label(text=f"{preset.output.file_format} ({preset.output.color_mode})")

            if preset.use_custom_frame_range:
                frame_row = details_box.row()
                frame_row.label(text="🎬 Frames:", icon='NONE')
                frame_row.label(text=f"{preset.frame_start}-{preset.frame_end}")

            if preset.use_custom_samples:
                samples_row = details_box.row()
                samples_row.label(text="🎯 Samples:", icon='NONE')
                samples_row.label(text=f"{preset.samples}")

            if preset.watermark.enabled:
                wm_row = details_box.row()
                wm_row.label(text="💧 Watermark:", icon='NONE')
                wm_row.label(text=f"Enabled (α={preset.watermark.alpha:.2f})")

class ROM_UL_PresetList(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        preset = item
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)
            row.label(text=preset.name, icon='PRESET')
            row.label(text=f"{preset.resolution.x}×{preset.resolution.y}")
        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text=preset.name)


# Registration
classes = (
    ROM_PT_PresetPanel,
    ROM_UL_PresetList,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
