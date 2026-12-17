# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

"""
Executes the Python code of a batcher "Code in software" block, inside the
software (maya, blender, houdini, nuke, guerilla render), after the scene of
the work version has been opened in batch mode.

The code runs with these names available:
    software      -> name of the running software ('maya', 'blender', ...)
    version_id    -> id of the opened work version
    work_env_id   -> id of the work environment
    scene_path    -> path of the opened scene file
    settings      -> the batch settings dict sent by wizard
    logger        -> a logger writing into the batch log
    wizard_communicate, wizard_plugin -> wizard modules of this software
"""

# Python modules
import os
import logging
import traceback

# Wizard modules
import wizard_communicate

logger = logging.getLogger('batch_code')


def execute(code, software, settings_dic, wizard_plugin=None):
    """Run ``code`` in a fresh namespace. Return True on success."""
    if not code or not code.strip():
        logger.warning("Code block is empty, nothing to execute")
        return False
    version_id = os.environ.get('wizard_version_id')
    work_env_id = os.environ.get('wizard_work_env_id')
    scene_path = ''
    try:
        scene_path = wizard_communicate.get_file(version_id)
    except Exception:
        pass
    namespace = {
        '__name__': '__wizard_batch_code__',
        'software': software,
        'version_id': version_id,
        'work_env_id': work_env_id,
        'scene_path': scene_path,
        'settings': settings_dic,
        'logger': logger,
        'wizard_communicate': wizard_communicate,
        'wizard_plugin': wizard_plugin,
    }
    logger.info("Executing code block in {0}".format(software))
    try:
        exec(compile(code, '<wizard batch code>', 'exec'), namespace)
    except Exception:
        logger.error("Code block failed:")
        logger.error(traceback.format_exc())
        return False
    logger.info("Code block executed")
    return True
