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
This module submits Wizard python commands to a Deadline render farm.

The job runs `wizard_cmd.bat` from the Wizard folder currently in use
(converted to a UNC path so the Deadline workers can reach it), with the
same arguments a local subtask gives to `wizard_cmd.py`.

The job is submitted with a job info file and a plugin info file for the
Deadline "CommandLine" plugin, which avoids any quoting issue in the
command line and gives access to all the job settings.

Functions:
    - get_deadline_command(): Returns the path of deadlinecommand.exe.
    - get_unc_path(path): Converts a mapped drive path to a UNC path.
    - get_wizard_cmd(): Returns the UNC path of the current wizard_cmd.bat.
    - get_pools(): Returns the Deadline pools.
    - get_groups(): Returns the Deadline groups.
    - get_default_settings(name): Returns the default job settings.
    - submit_job(pycmd, settings_dic): Submits a python command as a Deadline job.
"""

# Python modules
import subprocess
import tempfile
import logging
import json
import os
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


def get_deadline_list(argument):
    """
    Runs deadlinecommand with the given argument and returns its output lines.

    Args:
        argument (str): The deadlinecommand argument, e.g. '-pools'.

    Returns:
        list: The output lines, or an empty list if the command failed.
    """
    deadline_command = get_deadline_command()
    if not deadline_command:
        return []
    try:
        res = subprocess.run([deadline_command, argument], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=30)
    except subprocess.TimeoutExpired:
        logger.warning(f"Deadline didn't answer to {argument}")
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
    return get_deadline_list('-pools')


def get_groups():
    """
    Returns the Deadline groups.

    Returns:
        list: The group names.
    """
    return get_deadline_list('-groups')


def get_default_settings(name=''):
    """
    Returns the default Deadline job settings.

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
    return settings_dic


def submit_job(pycmd, settings_dic):
    """
    Submits a python command as a Deadline job.

    The python command is written in the project temp scripts folder and
    executed on the worker by the current wizard_cmd.bat.

    Args:
        pycmd (str): The python command to execute.
        settings_dic (dict): The job settings, see `get_default_settings`.

    Returns:
        str: The Deadline job id, or None if the submission failed.
    """
    deadline_command = get_deadline_command()
    if not deadline_command:
        return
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

    job_info = "Plugin=CommandLine\n"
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
    job_info += "Frames=0\n"
    if settings_dic['suspended']:
        job_info += "InitialStatus=Suspended\n"

    plugin_info = f"Executable={wizard_cmd}\n"
    plugin_info += f"Arguments={arguments}\n"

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
    logger.info(f"{settings_dic['name']} submitted to Deadline, job id : {job_id}")
    return job_id
