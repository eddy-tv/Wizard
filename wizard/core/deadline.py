# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# This file is part of Wizard

# MIT License

# Copyright (c) 2021 Leo brunel

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""
This module submits jobs to a Deadline render farm.

Two kinds of jobs are submitted, both with a job info file and a plugin
info file, which avoids any quoting issue in the command line and gives
access to all the job settings:

- Wizard python commands, with the Deadline "CommandLine" plugin. The job
  runs `wizard_cmd.bat` from the Wizard folder currently in use (converted
  to a UNC path so the Deadline workers can reach it), with the same
  arguments a local subtask gives to `wizard_cmd.py`.
- Blender renders, with the studio "Blender" plugin (custom/plugins/Blender
  in the Deadline repository). The Blender version is the suffix of one of
  the [Blender_RenderExecutable<suffix>] sections of its Blender.param file.

Functions:
    - get_deadline_command(): Returns the path of deadlinecommand.exe.
    - get_unc_path(path): Converts a mapped drive path to a UNC path.
    - get_wizard_cmd(): Returns the UNC path of the current wizard_cmd.bat.
    - get_pools(): Returns the Deadline pools.
    - get_groups(): Returns the Deadline groups.
    - get_blender_versions(): Returns the Blender versions of the Deadline plugin.
    - get_default_settings(name): Returns the default job settings.
    - submit_job(pycmd, settings_dic, dependency): Submits a python command as a Deadline job.
    - submit_blender_render(...): Submits a Blender render job, and its video job.
"""

# Python modules
import subprocess
import tempfile
import logging
import json
import os
import re
import win32wnet
import win32netcon
import pywintypes

# Wizard modules
from wizard.core import environment
from wizard.core import tools
from wizard.core import project
from wizard.core import path_utils

logger = logging.getLogger(__name__)

_default_deadline_path_ = "C:/Program Files/Thinkbox/Deadline10/bin"
_blender_param_file_ = "custom/plugins/Blender/Blender.param"


def get_deadline_command():
    """
    Returns the path of deadlinecommand.exe.

    The Deadline installer sets the DEADLINE_PATH environment variable,
    if it is not set the default installation path is used.

    Returns:
        str: The path of deadlinecommand.exe, or None if it doesn't exist.
    """
    deadline_path = os.environ.get('DEADLINE_PATH', _default_deadline_path_)
    deadline_command = path_utils.join(deadline_path, 'deadlinecommand.exe')
    if not path_utils.isfile(deadline_command):
        logger.warning(f"Deadline command not found : {deadline_command}")
        return
    return deadline_command


def get_unc_path(path):
    """
    Converts a path on a mapped network drive to a UNC path.

    The Deadline workers may not have the same network drives mapped,
    so every path given to a job must be a UNC path.
    Backslashes are kept because the executable path is run through cmd.exe.

    Args:
        path (str): The path to convert.

    Returns:
        str: The UNC path, or the given path if it is not on a mapped drive.
    """
    path = os.path.normpath(os.path.abspath(path))
    try:
        unc_path = win32wnet.WNetGetUniversalName(
            path, win32netcon.UNIVERSAL_NAME_INFO_LEVEL)
    except pywintypes.error:
        if not path.startswith('\\\\'):
            logger.warning(
                f"{path} is not on a network share, Deadline workers may not reach it")
        return path
    return unc_path


def get_wizard_cmd():
    """
    Returns the UNC path of the wizard_cmd.bat of the Wizard currently in use.

    Wizard always runs from its own folder (see wizard.bat), so the
    current working directory is the Wizard folder.

    Returns:
        str: The UNC path of wizard_cmd.bat, or None if it doesn't exist.
    """
    wizard_cmd = path_utils.join(os.getcwd(), 'wizard_cmd.bat')
    if not path_utils.isfile(wizard_cmd):
        logger.warning(f"wizard_cmd.bat not found : {wizard_cmd}")
        return
    return get_unc_path(wizard_cmd)


def get_deadline_list(arguments):
    """
    Runs deadlinecommand with the given arguments and returns its output lines.

    Args:
        arguments (list): The deadlinecommand arguments, e.g. ['-pools'].

    Returns:
        list: The output lines, or an empty list if the command failed.
    """
    deadline_command = get_deadline_command()
    if not deadline_command:
        return []
    try:
        res = subprocess.run([deadline_command] + arguments, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=30)
    except subprocess.TimeoutExpired:
        logger.warning(f"Deadline didn't answer to {(' ').join(arguments)}")
        return []
    out = res.stdout.decode('utf-8', errors='ignore')
    lines = []
    for line in out.split('\n'):
        line = line.strip()
        if line == '':
            continue
        lines.append(line)
    return lines


def get_pools():
    """
    Returns the Deadline pools.

    Returns:
        list: The pool names.
    """
    return get_deadline_list(['-pools'])


def get_groups():
    """
    Returns the Deadline groups.

    Returns:
        list: The group names.
    """
    return get_deadline_list(['-groups'])


def get_blender_versions():
    """
    Returns the Blender versions available in the Deadline Blender plugin.

    The studio plugin declares one [Blender_RenderExecutable<suffix>] section
    per Blender version in its Blender.param file, and resolves the executable
    with the "Version" plugin info entry, so the suffix is the version to submit.

    Returns:
        list: The Blender versions, e.g. ['5_2_aces', '5_2'].
    """
    lines = get_deadline_list(['-GetRepositoryPath', _blender_param_file_])
    if len(lines) == 0:
        return []
    param_file = lines[-1]
    if not path_utils.isfile(param_file):
        logger.warning(f"Deadline Blender plugin config not found : {param_file}")
        return []
    versions = []
    with open(param_file, 'r', encoding='utf-8', errors='replace') as f:
        for line in f.readlines():
            match = re.match(
                r"^\[Blender_RenderExecutable([^\]]+)\]$", line.strip())
            if not match:
                continue
            versions.append(match.group(1))
    return versions


def get_default_settings(name=''):
    """
    Returns the default Deadline job settings.

    The render settings are only used by Blender render jobs.

    Args:
        name (str, optional): The job name. Defaults to ''.

    Returns:
        dict: The job settings.
    """
    settings_dic = dict()
    settings_dic['name'] = name
    settings_dic['batch_name'] = ''
    settings_dic['comment'] = ''
    settings_dic['pool'] = 'none'
    settings_dic['secondary_pool'] = ''
    settings_dic['group'] = 'none'
    settings_dic['priority'] = 50
    settings_dic['machine_limit'] = 0
    settings_dic['suspended'] = False
    # Render settings
    settings_dic['blender_version'] = ''
    settings_dic['chunk_size'] = 1
    settings_dic['threads'] = 0
    settings_dic['gpu_script'] = ''
    settings_dic['video'] = False
    settings_dic['video_ics'] = 'ACES - ACEScg'
    settings_dic['video_ocs'] = 'out_srgb'
    return settings_dic


def build_job_info(settings_dic, plugin, frames='0', dependency=None):
    """
    Builds the content of a job info file with the common job settings.

    Args:
        settings_dic (dict): The job settings, see `get_default_settings`.
        plugin (str): The Deadline plugin, e.g. 'CommandLine' or 'Blender'.
        frames (str, optional): The frame list, e.g. '1001-1100'. Defaults to '0'.
        dependency (str, optional): The id of a job to wait for. Defaults to None.

    Returns:
        str: The job info file content.
    """
    job_info = f"Plugin={plugin}\n"
    job_info += f"Name={settings_dic['name']}\n"
    if settings_dic['batch_name'] != '':
        job_info += f"BatchName={settings_dic['batch_name']}\n"
    if settings_dic['comment'] != '':
        comment = settings_dic['comment'].replace('\n', ' ')
        job_info += f"Comment={comment}\n"
    job_info += f"Pool={settings_dic['pool']}\n"
    if settings_dic['secondary_pool'] != '':
        job_info += f"SecondaryPool={settings_dic['secondary_pool']}\n"
    job_info += f"Group={settings_dic['group']}\n"
    job_info += f"Priority={settings_dic['priority']}\n"
    job_info += f"MachineLimit={settings_dic['machine_limit']}\n"
    job_info += f"Frames={frames}\n"
    if dependency:
        job_info += f"JobDependencies={dependency}\n"
    if settings_dic['suspended']:
        job_info += "InitialStatus=Suspended\n"
    return job_info


def submit_job_files(job_info, plugin_info, name):
    """
    Writes the job info and plugin info files and submits them to Deadline.

    Args:
        job_info (str): The job info file content.
        plugin_info (str): The plugin info file content.
        name (str): The job name, for the logs.

    Returns:
        str: The Deadline job id, or None if the submission failed.
    """
    deadline_command = get_deadline_command()
    if not deadline_command:
        return

    tempdir = tempfile.mkdtemp()
    job_info_file = path_utils.join(tempdir, 'job_info.job')
    plugin_info_file = path_utils.join(tempdir, 'plugin_info.job')
    with open(job_info_file, 'w', encoding='utf-8') as f:
        f.write(job_info)
    with open(plugin_info_file, 'w', encoding='utf-8') as f:
        f.write(plugin_info)

    try:
        res = subprocess.run([deadline_command, job_info_file, plugin_info_file],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    except subprocess.TimeoutExpired:
        logger.error("Deadline didn't answer to the job submission")
        path_utils.rmtree(tempdir)
        return
    path_utils.rmtree(tempdir)

    out = res.stdout.decode('utf-8', errors='ignore')
    job_id = None
    for line in out.split('\n'):
        if line.startswith('JobID='):
            job_id = line.split('=')[-1].strip()
    if job_id is None:
        logger.error(f"Deadline job not submitted :\n{out}")
        return
    logger.info(f"{name} submitted to Deadline, job id : {job_id}")
    return job_id


def submit_job(pycmd, settings_dic, dependency=None):
    """
    Submits a python command as a Deadline job.

    The python command is written in the project temp scripts folder and
    executed on the worker by the current wizard_cmd.bat.

    Args:
        pycmd (str): The python command to execute.
        settings_dic (dict): The job settings, see `get_default_settings`.
        dependency (str, optional): The id of a job to wait for. Defaults to None.

    Returns:
        str: The Deadline job id, or None if the submission failed.
    """
    wizard_cmd = get_wizard_cmd()
    if not wizard_cmd:
        return

    pyfile = tools.shared_temp_file_from_pycmd(
        pycmd, project.get_temp_scripts_folder())
    pyfile = get_unc_path(pyfile)

    arguments = f'-psqlDns "{environment.get_psql_dns()}" '
    arguments += f'-repository "{environment.get_repository()[11:]}" '
    arguments += f'-user "{environment.get_user()}" '
    arguments += f'-project "{environment.get_project_name()}" '
    team_dns = environment.get_team_dns()
    if team_dns is not None:
        team_dns = json.dumps(team_dns).replace('"', '\\"')
        arguments += f'-teamDns "{team_dns}" '
    arguments += f'-pyfile "{pyfile}"'

    job_info = build_job_info(settings_dic, 'CommandLine',
                              dependency=dependency)

    plugin_info = f"Executable={wizard_cmd}\n"
    plugin_info += f"Arguments={arguments}\n"

    return submit_job_files(job_info, plugin_info, settings_dic['name'])


def submit_blender_render(scene_file, output_file, frames, export_version_id, ocio, settings_dic):
    """
    Submits a Blender render job, and its video job if asked.

    The scene is rendered as it is saved: output path, image format and
    frame step come from the scene. The video job waits for the render job
    to finish, then creates the video of the render export version.

    Args:
        scene_file (str): The Blender scene to render.
        output_file (str): The render output path, e.g. '.../name.####.exr'.
        frames (str): The Deadline frame list, e.g. '1001-1100' or '1001-1100x49'.
        export_version_id (int): The render export version, for the video job.
        ocio (str): The OCIO config file given to the render, or ''.
        settings_dic (dict): The job settings, see `get_default_settings`.

    Returns:
        str: The Deadline render job id, or None if the submission failed.
    """
    # Group the render and its video in the Deadline monitor
    if settings_dic['video'] and settings_dic['batch_name'] == '':
        settings_dic['batch_name'] = settings_dic['name']

    job_info = build_job_info(settings_dic, 'Blender', frames)
    job_info += f"ChunkSize={settings_dic['chunk_size']}\n"
    job_info += f"OutputFilename0={get_unc_path(output_file)}\n"
    if ocio:
        job_info += f"EnvironmentKeyValue0=OCIO={get_unc_path(ocio)}\n"

    # The output file is left to the scene, which was set up by Wizard
    plugin_info = f"SceneFile={get_unc_path(scene_file)}\n"
    plugin_info += f"Threads={settings_dic['threads']}\n"
    if settings_dic['blender_version'] != '':
        plugin_info += f"Version={settings_dic['blender_version']}\n"
    gpu_script = settings_dic['gpu_script']
    if gpu_script != '':
        gpu_script = get_unc_path(gpu_script)
    plugin_info += f"AdditionalArguments={gpu_script}\n"

    job_id = submit_job_files(job_info, plugin_info, settings_dic['name'])
    if not job_id:
        return

    if settings_dic['video']:
        if not export_version_id:
            logger.warning("Render export version not found, video job not submitted")
            return job_id
        submit_render_video_job(export_version_id, job_id, settings_dic)
    return job_id


def submit_render_video_job(export_version_id, render_job_id, settings_dic):
    """
    Submits the job that creates the video of a render when it is finished.

    Deadline starts this job only once the render job is completed.

    Args:
        export_version_id (int): The render export version.
        render_job_id (str): The Deadline render job id to wait for.
        settings_dic (dict): The render job settings.

    Returns:
        str: The Deadline job id, or None if the submission failed.
    """
    video_settings_dic = dict(settings_dic)
    video_settings_dic['name'] = f"{settings_dic['name']} - video"
    video_settings_dic['machine_limit'] = 0

    command = "# coding: utf-8\n"
    command += "from wizard.core import video\n"
    command += "from wizard.core import team_client\n"
    command += "from wizard.core import environment\n"
    command += f"video.video_from_render({export_version_id}, '{settings_dic['video_ics']}', "
    command += f"'{settings_dic['video_ocs']}', None, {project.get_frame_rate()}, "
    command += f"comment='''{settings_dic['comment']}''')\n"
    command += "team_client.refresh_team(environment.get_team_dns())\n"
    return submit_job(command, video_settings_dic, dependency=render_job_id)
