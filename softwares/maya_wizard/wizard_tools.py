# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# Maya modules
import pymel.core as pm
import maya.OpenMaya as om
import json

# Wizard modules
import wizard_communicate
import wizard_hooks
import wizard_tags

# Python modules
import os
import logging

logger = logging.getLogger(__name__)

CAMERA_DATA_FORMAT_VERSION = 2
INCH_TO_MM = 25.4
# Maya filmFit enum -> Blender sensor_fit
# (0: Fill, 1: Horizontal, 2: Vertical, 3: Overscan)
MAYA_FILM_FIT_TO_BLENDER = {0: 'AUTO', 1: 'HORIZONTAL', 2: 'VERTICAL', 3: 'AUTO'}


def _ui_distance_to_internal(value):
    """Convert a distance from the scene UI unit to Maya internal unit (cm),
    the unit used by AbcExport for geometry."""
    return om.MDistance.uiToInternal(value)


def get_camera_static_data(camera_shape):
    """Non animated camera settings, using Blender parameter names."""
    film_fit = int(pm.getAttr(camera_shape + '.filmFit'))
    return {
        'sensor_fit': MAYA_FILM_FIT_TO_BLENDER.get(film_fit, 'AUTO'),
        'dof.use_dof': bool(pm.getAttr(camera_shape + '.depthOfField')),
    }


def get_camera_frame_data(camera_shape, orthographic, sensor_fit):
    """Camera parameters at the current frame, using Blender parameter names
    and units (mm for the sensor, sensor-relative film offset)."""
    def get(attr):
        return pm.getAttr(camera_shape + '.' + attr)

    sensor_width = get('horizontalFilmAperture') * INCH_TO_MM
    sensor_height = get('verticalFilmAperture') * INCH_TO_MM
    # Blender shift is relative to the fitted sensor dimension
    shift_reference = sensor_height if sensor_fit == 'VERTICAL' else sensor_width
    frame_data = {
        'sensor_width': sensor_width,
        'sensor_height': sensor_height,
        'shift_x': get('horizontalFilmOffset') * INCH_TO_MM / shift_reference,
        'shift_y': get('verticalFilmOffset') * INCH_TO_MM / shift_reference,
        'clip_start': _ui_distance_to_internal(get('nearClipPlane')),
        'clip_end': _ui_distance_to_internal(get('farClipPlane')),
        'dof.focus_distance': _ui_distance_to_internal(get('focusDistance')),
        'dof.aperture_fstop': get('fStop'),
    }
    if orthographic:
        frame_data['ortho_scale'] = _ui_distance_to_internal(
            get('orthographicWidth'))
    else:
        frame_data['lens'] = get('focalLength')
    return frame_data


def export_camera_data_to_json(object_list, output_file):
    """Export camera type and parameters to JSON files for each camera in the
    object list, using the Blender camera data format (version 2):

        {
            "format_version": 2,
            "camera_type": "PERSP" | "ORTHO",
            "static": {"sensor_fit": "AUTO", "dof.use_dof": false},
            "frames": {"1001": {"lens": 35.0, "shift_x": 0.0, ...}, ...}
        }

    Distances (clipping, focus distance, ortho width) are written in Maya
    internal unit (cm), like the Alembic geometry.
    """
    output_dir = os.path.dirname(output_file)
    camera_json_files = []

    # Get all objects including children
    all_objects = []
    for obj in object_list:
        all_objects.append(obj)
        all_objects += pm.listRelatives(obj, allDescendents=True, type='transform') or []
    
    # Remove duplicates
    all_objects = list(set(all_objects))
    
    # Process each camera
    for obj in all_objects:
        # Check if object is a camera transform or has camera shape
        camera_shapes = pm.listRelatives(obj, shapes=True, type='camera')
        if camera_shapes:
            camera_shape = camera_shapes[0]

            # Orthographic is not keyable in Maya, read it once
            orthographic = bool(pm.getAttr(camera_shape + '.orthographic'))
            static_data = get_camera_static_data(camera_shape)
            camera_data = {
                'format_version': CAMERA_DATA_FORMAT_VERSION,
                'camera_type': 'ORTHO' if orthographic else 'PERSP',
                'static': static_data,
                'frames': {}
            }

            # Get frame range from scene
            start_frame = int(pm.playbackOptions(query=True, minTime=True))
            end_frame = int(pm.playbackOptions(query=True, maxTime=True))

            # Store current frame to restore later
            current_frame = pm.currentTime(query=True)

            # Collect data for each frame
            for frame in range(start_frame, end_frame + 1):
                pm.currentTime(frame)
                camera_data['frames'][str(frame)] = get_camera_frame_data(
                    camera_shape, orthographic, static_data['sensor_fit'])
            
            # Restore original frame
            pm.currentTime(current_frame)
            
            # Remove namespace from object name for filename
            obj_name = obj.name().split(':')[-1]
            
            # Save to JSON file
            json_filename = f"{obj_name}.json"
            json_path = os.path.join(output_dir, json_filename)
            
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(camera_data, f, indent=2, ensure_ascii=False)
            
            camera_json_files.append(json_path)
            
            logger.info(f"Camera data exported to {json_path}")
    
    return camera_json_files

def export_object_attributes_to_json(object_list, export_file):
    # Collect all descendants
    all_objects = []
    for obj in object_list:
        all_objects.append(obj)
        all_objects += pm.listRelatives(obj, allDescendents=True)
    # Remove duplicates and ensure unique objects
    all_objects = list(set(all_objects))
    # Collect only user-defined (extra) attributes for each object
    attributes_dict = {}
    for obj in all_objects:
        obj_name = obj.name() if hasattr(obj, 'name') else str(obj)
        extra_attrs = pm.listAttr(obj, userDefined=True)
        attr_values = {}
        for attr in extra_attrs:
            try:
                val = pm.getAttr(obj + '.' + attr)
                # Only store integer or string attribute values (bool is subclass of int and will be included)
                if isinstance(val, (int, str, float)):
                    attr_values[attr] = val
                else:
                    # skip other types (lists, vectors, PyNodes, etc.)
                    continue
            except Exception:
                # ignore attributes we can't read
                continue
        attributes_dict[obj_name] = attr_values
    # Save to JSON file in same folder as export_file
    export_dir = os.path.dirname(export_file)
    json_path = os.path.join(export_dir, 'attributes.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(attributes_dict, f, indent=2, ensure_ascii=False)
    print(f"Attributes exported to {json_path}")
    return json_path

def add_USD_attribute_to_objects(object_list):
    all_objects = []
    for object in object_list:
        all_objects.append(object)
        all_objects += pm.listRelatives(object, allDescendents=True)
    for object in all_objects:
        custom_attrs = [attr for attr in pm.listAttr(object, userDefined=True)]
        if custom_attrs:
            if not pm.attributeQuery('USD_UserExportedAttributesJson', node=object, exists=True):
                pm.addAttr(object, ln='USD_UserExportedAttributesJson', dt='string')
                attr_dict = {}
                for attr in custom_attrs:
                    # Original attribute
                    attr_dict[attr] = {"usdAttrName": attr, "usdAttrType": "userProperty"}
                    # Duplicated attribute with _MAYA_USD suffix
                    maya_usd_attr = f"{attr}_MAYA_USD"
                    attr_dict[maya_usd_attr] = {"usdAttrName": "primvars:" + attr, "usdAttrType": "userProperty"}
                    # Actually duplicate the attribute and its value
                    if not pm.attributeQuery(maya_usd_attr, node=object, exists=True):
                        # Get the attribute type and value
                        attr_type = pm.getAttr(object + '.' + attr, type=True)
                        attr_value = pm.getAttr(object + '.' + attr)
                        # Add the new attribute with the same type
                        if attr_type == 'string':
                            pm.addAttr(object, ln=maya_usd_attr, dt='string')
                            pm.setAttr(object + '.' + maya_usd_attr, attr_value, type='string')
                        elif attr_type == 'double':
                            pm.addAttr(object, ln=maya_usd_attr, at='double')
                            pm.setAttr(object + '.' + maya_usd_attr, attr_value)
                        elif attr_type == 'long':
                            pm.addAttr(object, ln=maya_usd_attr, at='long')
                            pm.setAttr(object + '.' + maya_usd_attr, attr_value)
                        elif attr_type == 'bool':
                            pm.addAttr(object, ln=maya_usd_attr, at='bool')
                            pm.setAttr(object + '.' + maya_usd_attr, attr_value)
                        else:
                            # Fallback: try to add as string
                            pm.addAttr(object, ln=maya_usd_attr, dt='string')
                            pm.setAttr(object + '.' + maya_usd_attr, str(attr_value), type='string')
                json_str = json.dumps(attr_dict)
                print(json_str)
                pm.setAttr(object + '.USD_UserExportedAttributesJson', json_str, type="string")

def get_file_dir(file):
    directory = os.path.dirname(file)
    directory.replace('\\', '/')
    return directory


def maya_main_window():
    from maya import OpenMayaUI as omui
    try:
        from PySide6 import QtWidgets, QtCore, QtGui
        from shiboken6 import wrapInstance
    except ModuleNotFoundError:
        from PySide2 import QtWidgets, QtCore, QtGui
        from shiboken2 import wrapInstance
    main_window_ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(main_window_ptr), QtWidgets.QWidget)


def get_new_objects(old_objects):
    new_objects = []
    all_objects = pm.ls()
    for object in all_objects:
        if object not in old_objects:
            new_objects.append(object)
    return new_objects


def rename_render_set(obj):
    if obj.name() == 'render_set':
        obj.rename('render_set')
        return
    else:
        if not pm.objExists('render_set'):
            obj.rename('render_set')
            return
        else:
            main_set = pm.PyNode('render_set')
            main_set.rename('render_set_main')
            obj.rename('render_set')
            return main_set


def reassign_old_name_to_objects(objects_dic):
    for object in objects_dic.keys():
        pm.rename(object.name(), objects_dic[object])


def get_selection_nspace_list():
    namespaces_list = []
    selection = pm.ls(sl=True)
    for object in selection:
        if object.namespace() not in namespaces_list:
            namespaces_list.append(object.namespace().replace(':', ''))
    return namespaces_list


def check_obj_list_existence(object_list):
    success = True
    for obj_name in object_list:
        if not pm.objExists(obj_name):
            logger.warning("'{}' not found".format(obj_name))
            success = False
    return success


def save_increment(comment=''):
    file_path, version_id = wizard_communicate.add_version(
        int(os.environ['wizard_work_env_id']), comment=comment)
    if file_path and version_id:
        logger.info("Saving file {}".format(file_path))
        pm.saveAs(file_path)
        os.environ['wizard_version_id'] = str(version_id)
        trigger_after_save_hook(file_path)
        return file_path
    else:
        logger.warning("Can't save increment")


def trigger_after_save_hook(scene_path):
    stage_name = os.environ['wizard_stage_name']
    string_asset = wizard_communicate.get_string_variant_from_work_env_id(
        int(os.environ['wizard_work_env_id']))
    return wizard_hooks.after_save_hooks('maya', stage_name, string_asset, scene_path)


def trigger_after_scene_openning_hook():
    stage_name = os.environ['wizard_stage_name']
    string_asset = wizard_communicate.get_string_variant_from_work_env_id(
        int(os.environ['wizard_work_env_id']))
    return wizard_hooks.after_scene_openning_hooks('maya', stage_name, string_asset)


def apply_tags(object_list):
    all_objects = []
    for object in object_list:
        all_objects.append(object)
        all_objects += pm.listRelatives(object, allDescendents=True)
    for object in all_objects:
        # Set the tag on the object itself
        if pm.attributeQuery('wizardTags', node=object, exists=True) == 0:
            pm.addAttr(object, ln="wizardTags", dt="string")
        tags = []
        if (_ := pm.getAttr(object + '.wizardTags')):
            tags = wizard_tags.read_tags(_)
        
        obj_name = object.name().split(':')[-1].split('|')[-1]
        tags += [f"OBJECT={obj_name}"]

        tags_string = wizard_tags.generate_tags(tags)
        pm.setAttr(object + '.wizardTags', tags_string, type="string")


def by_frame_progress_script(frange, percent_factor):
    command = 'range = {} - {}\\n'.format(frange[1], frange[0])
    command += 'if range != 0:\\n'
    command += '    frame = #FRAME#-{}\\n'.format(frange[0])
    command += '    to_add = ({}/{})*100\\n'.format(
        percent_factor[0], percent_factor[1])
    command += '    factor = 1/{}\\n'.format(percent_factor[1])
    command += '    percent = (frame/range)*100.0*factor+to_add\\n'
    command += '    print("wizard_task_percent:{}".format(percent))\\n'
    return command


def get_export_grps(base_name):
    grp_dic = dict()
    tokens_len = len(base_name.split('_'))
    for obj in pm.ls(tr=1):
        object_name = obj.name()
        short_object_name = object_name.split('|')[-1]
        if base_name in short_object_name:
            object_name_tokens = object_name.split('_')
            if len(object_name_tokens) == tokens_len:
                export_name = 'main'
            elif len(object_name_tokens) > tokens_len:
                export_name = object_name_tokens[-1]
            if export_name in grp_dic.values():
                logger.warning(f'{object_name} already found.')
                continue
            grp_dic[object_name] = export_name
    return grp_dic
