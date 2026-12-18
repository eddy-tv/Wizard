# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# Blender modules
import bpy

# Python modules
import traceback
import os
import logging
logger = logging.getLogger(__name__)

# Wizard modules
from blender_wizard import wizard_export
from blender_wizard import wizard_render
import wizard_communicate

def main(render_type, frange, farm=0, deadline_settings_dic=None):
    # frange is the [inframe, outframe] list of the batch settings,
    # setup_frame_range reads a [preroll, inframe, outframe, postroll] list
    frame_range = None
    if frange:
        frame_range = [0, frange[0], frange[1], 0]
    try:
        if render_type in ['FML', 'LD', 'HD']:

            export_name = "render_{0}".format(render_type)

            wizard_render.setup_frame_range(render_type, frame_range)
            wizard_render.setup_image_format(render_type)

            string_asset = wizard_communicate.get_string_variant_from_work_env_id(int(os.environ['wizard_work_env_id']))
            exported_string_asset = string_asset

            if wizard_export.trigger_sanity_hook('rendering', exported_string_asset):
                wizard_export.trigger_before_export_hook('rendering', exported_string_asset)
                render_directory = wizard_render.setup_render_directory('rendering', export_name)
                wizard_export.trigger_after_export_hook('rendering', render_directory, exported_string_asset)
                # Save the scene with the render settings, the render
                # (local or on the farm) uses this file
                scene = wizard_export.save_or_save_increment()
                if not farm:
                    batch()
                else:
                    deadline(scene, render_directory, deadline_settings_dic)
        else:
            logger.warning("Unkown render type : {0}".format(render_type))
    except:
        logger.error(str(traceback.format_exc()))

def setup_render_directory(render_type, frange):
    if render_type in ['FML', 'LD', 'HD']:
        export_name = "render_{0}".format(render_type)
        render_directory = wizard_render.setup_render_directory('lighting', export_name)
        wizard_render.setup_frame_range(render_type, frange)
        wizard_render.setup_image_format(render_type)
        return render_directory

def batch():
    bpy.ops.render.render(animation=True, use_viewport=True)


def deadline(scene, render_directory, deadline_settings_dic):
    # Wizard submits the saved scene to Deadline, the frame list
    # follows the scene frame range and step (FML renders 3 frames)
    if not render_directory:
        logger.error("No render directory, the render is not submitted to Deadline")
        return
    frame_start = bpy.context.scene.frame_start
    frame_end = bpy.context.scene.frame_end
    frame_step = bpy.context.scene.frame_step
    frames = "{0}-{1}".format(frame_start, frame_end)
    if frame_step > 1:
        frames += "x{0}".format(frame_step)
    job_id = wizard_communicate.submit_render_to_deadline(
        wizard_render.get_rendering_work_env_id(),
        scene,
        render_directory,
        frames,
        bpy.context.scene.render.filepath,
        os.environ.get('OCIO', ''),
        deadline_settings_dic)
    if job_id:
        logger.info("Render submitted to Deadline, job id : {0}".format(job_id))
    else:
        logger.error("Render not submitted to Deadline")
