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

# Python modules
import uuid
import time
import hashlib
import logging

# Wizard modules
from wizard.core import repository
from wizard.core import environment
from wizard.core import tools
from wizard.core import path_utils
from wizard.vars import user_vars

logger = logging.getLogger(__name__)


def get_session_token_file():
    """
    Returns the local session token file path of the current
    PostgreSQL server / repository pair.

    Each repository database has its own 'session_tokens' table, so the
    local token is stored per server and per repository: switching
    repository or server keeps every session alive.
    The server DNS contains credentials, so only a hash of it is used.
    """
    repository_name = environment.get_repository()
    if not repository_name:
        return
    server = environment.get_psql_dns() or ''
    server_key = hashlib.sha256(server.encode('utf-8')).hexdigest()[:12]
    return path_utils.join(user_vars._session_tokens_dir_,
                           f"{server_key}_{repository_name}.txt")


def write_local_session_token(token):
    token_file = get_session_token_file()
    if not token_file:
        return
    path_utils.makedirs(user_vars._session_tokens_dir_)
    with open(token_file, 'w') as f:
        f.write(token)
    return 1


def create_session_token():
    # Generate a random token
    token = uuid.uuid4().hex

    # Hash the token using SHA-256
    hashed_token = tools.hash_session_token(token)

    # Store the hashed token in the database
    repository.store_session_token(hashed_token)

    # Write the token to the current server/repository file
    write_local_session_token(token)

def flush_session_tokens():
    """
    Clears all session tokens from the 'session_tokens' table in the 'repository' database.
    """
    return repository.flush_session_tokens()

def flush_expired_session_tokens():
    """
    Clears all expired session tokens from the 'session_tokens' table in the 'repository' database.
    A session token is considered expired if it was created more than 30 days ago.
    """
    expiration_time = time.time() - (30 * 24 * 60 * 60)  # 30 days in seconds
    return repository.delete_expired_session_tokens(expiration_time)

def get_user_id_from_session_token():
    token = get_or_create_session_token()
    hashed_token = tools.hash_session_token(token)
    user_id = repository.get_user_id_from_session_token(hashed_token)
    return user_id

def get_project_id_from_session_token():
    token = get_or_create_session_token()
    hashed_token = tools.hash_session_token(token)
    project_id = repository.get_project_id_from_session_token(hashed_token)
    return project_id

def store_user_id_with_session_token(user_id):
    token = get_or_create_session_token()
    hashed_token = tools.hash_session_token(token)
    return repository.store_user_id_with_session_token(hashed_token, user_id)

def store_project_id_with_session_token(project_id):
    token = get_or_create_session_token()
    hashed_token = tools.hash_session_token(token)
    return repository.store_project_id_with_session_token(hashed_token, project_id)

def read_token_file(token_file):
    if not token_file or not path_utils.isfile(token_file):
        return None
    with open(token_file, 'r') as f:
        token = f.read().strip()
    return token or None


def migrate_legacy_session_token():
    """
    Moves the legacy single 'session_token.txt' to the current
    server/repository token file, if the token belongs to the current
    repository. The legacy file is removed in any case.
    """
    legacy_file = user_vars._session_token_file_
    token = read_token_file(legacy_file)
    if token is None:
        if path_utils.isfile(legacy_file):
            path_utils.remove(legacy_file)
        return None
    hashed_token = tools.hash_session_token(token)
    if repository.get_session_token_data(hashed_token):
        write_local_session_token(token)
        logger.info("Legacy session token migrated")
    else:
        token = None
    path_utils.remove(legacy_file)
    return token


def get_local_session_token():
    # Read the token of the current server/repository
    token = read_token_file(get_session_token_file())
    if token is None:
        token = migrate_legacy_session_token()
    return token


def get_or_create_session_token():
    flush_expired_session_tokens()
    token = get_local_session_token()
    # Check if the token exists in the database
    if token:
        hashed_token = tools.hash_session_token(token)
        repository_token = repository.get_session_token_data(hashed_token)
        if repository_token:
            # Check token integrity by checking the creation time
            creation_time = repository_token.get('creation_time')
            # check if creation time is more than 30 days ago
            if creation_time and (time.time() - creation_time) > 30 * 24 * 60 * 60:
                # Token is expired, invalidate it
                logger.info("Session token expired, creating a new one.")
                token = None
            else:
                return token
        else:
            token = None  # Invalidate the token if it doesn't exist in the database
    if token is None:
        create_session_token()
        token = get_local_session_token()
    return token