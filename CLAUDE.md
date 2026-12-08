# CLAUDE.md

Wizard is a desktop pipeline / production-management tool for CGI studios (PyQt6 + PostgreSQL, **Windows only**). It tracks assets, versions, exports and tasks, and launches DCCs (Maya, Blender, Houdini, Nuke, Guerilla Render, Substance Painter/Designer) with Wizard plugins injected.

## Your role: assistant, not developer

You are a helper for the maintainer, not the developer of this project. The maintainer stays in charge of the code and of every decision.

- **Always propose a plan first and wait for approval** before editing any file, running commands that change things, or starting multi-step work. Keep the plan short: what you will change, where, and why.
- Prefer small, targeted edits. Don't jump into large or multi-file changes; if a task looks big, say so and suggest splitting it into small steps.
- Don't spawn subagents, workflows or parallel agents unless the maintainer explicitly asks for it. Do the work yourself, step by step.
- When in doubt, ask instead of guessing. Answering a question or explaining code doesn't need edits.

## Fundamental rule: match the existing code

**Everything written in this repo must follow the existing style and logic of the code. This rule comes before any other consideration.** The maintainer must be able to read and understand every change without effort.

- Before writing anything, read the neighbouring code that does something similar and copy how it is done: file structure, naming, imports, error handling, return values, and how widgets are built.
- Use the patterns already in the codebase, even where a more modern or idiomatic Python alternative exists. Don't introduce new abstractions, design patterns, libraries, type hints, dataclasses, f-string or formatting styles, or clever one-liners that the surrounding code doesn't already use.
- Keep changes simple, explicit and local. Prefer a plain function in the right existing module over a new module or class hierarchy.
- Keep the existing data flow: GUI → `wizard.core` → `db_utils` / filesystem, constants in `wizard.vars`, and DCC ↔ Wizard only through `wizard_communicate`.
- Don't refactor, rename or "clean up" code unrelated to the task.
- If a task seems to need a new pattern or architecture change, stop and ask before doing it.

## Running

- `wizard.bat` is the production launcher: it mirrors the bundled interpreter `python/` to `%LOCALAPPDATA%\wizard\python` (running Python off the SMB share crashes), sets `WIZARD_PYTHON`, then runs `app.py`.
- Dev: `python app.py` from the repo root, using Python 3.12 with `requirements.txt` installed. **The working directory must be the repo root**: paths such as `binaries/ffmpeg/bin`, `ressources/...`, `softwares/` are resolved relative to cwd.
- Required binaries (git-ignored): `binaries/ffmpeg/bin/ffmpeg.exe` and `binaries/libmpv-2.dll`. `app_utils.get_app()` exits if either is missing.
- Needs a reachable PostgreSQL server. On first run, dialogs ask for the PSQL DNS, the repository, the user and the project. These are saved in `~/Documents/wizard/preferences.yaml`. Logs go to `~/Documents/wizard/main.log`.
- There is no test suite, linter config or build script in the repo. `Wizard.exe` and the `*.exe` names used in code (`wizard_cmd.exe`, `error_handler.exe`) are PyInstaller builds. Code often branches on `sys.argv[0].endswith('.py')` to pick `python x.py` or `x.exe`.

## Entry points (repo root)

| File | Purpose |
|---|---|
| `app.py` | Main GUI (`main(project_manager, log_user, change_repo, change_psql, table_viewer)`) |
| `project_manager.py`, `log_user.py`, `change_repository.py`, `change_db_server.py` | Thin wrappers that call `app.main(...)` with one flag set, to force the matching dialog |
| `create_repository.py` | GUI used to create a new repository database |
| `PyWizard.py` | Headless app + interactive Python console (`environment.set_gui(0)`) |
| `wizard_cmd.py` | Headless runner: `-psqlDns -repository -user -project -teamDns -pyfile`; `exec`s the pyfile inside a fully initialised env. Used by subtasks, batch jobs and Deadline |
| `server.py` | Standalone **team server** (TCP, port 50333). It relays refresh/notification signals between clients. Doesn't import `wizard` |
| `wapi.py` | Public scripting API (`repository`, `user`, `project`, `shelf`, `assets`, `tracking`, `launch`, `team`, `ui` classes), for shelf tools, PyWizard and user scripts. It wraps `wizard.core` |
| `error_handler.py` | Crash dialog spawned as a separate process by `app_utils.excepthook` |
| `reset_users.py`, `check_python.py` | Maintenance utilities |

## Package layout

- `wizard/core/`: business logic, no widgets (a few modules use `QThread`/signals).
  - `db_core.py`: `db_access_singleton` holds two psycopg2 connections: **`'repository'`** level (one DB shared by the studio: users, projects, session_tokens, quotes, artefacts…) and **`'project'`** level (one DB per project). All SQL goes through `db_utils.execute_sql(sql, level, as_dict, data, fetch)` (`fetch`: 2=all, 1=first value, 0=none→1).
  - `repository.py` / `project.py`: CRUD and table creation for each DB (`project.py` is ~8k lines; the `create_*_table` functions are at the bottom).
  - `assets.py`: higher-level asset operations with filesystem side-effects. Hierarchy: **domain → category → asset → stage → variant → work_env (one per software) → work_version**. Exports: **stage → export → export_version**. Plus references, groups, videos and playlists.
  - `environment.py`: runtime state is kept in `os.environ` (user, project name/path, psql DNS, team DNS, server ports, gui flag) to avoid DB round-trips. Child processes inherit it.
  - `user.py`: local user preferences (`preferences.yaml`) and the login/session logic.
  - `launch.py` / `launch_batch.py`: build the command and environment, then `Popen` a DCC for a work version. `softwares_server` tracks running DCC processes.
  - `communicate.py`: local socket server that DCC plugins call (`add_version`, `request_export`, `add_export_version`, `get_references`…), dispatched on `signal_dic['function']`.
  - `subtask.py`: background jobs that run `wizard_cmd` in a subprocess. Progress is parsed from stdout lines `wizard_task_name:` / `wizard_task_percent:`.
  - `hooks.py`: loads user hook modules (from `ressources/hooks` templates and the project's hooks folder) via `importlib`.
  - `version_database_modification.py`: **schema migrations**, run at startup (`main()`, `token_migration()`). Add new idempotent `ALTER TABLE ... IF NOT EXISTS`-style migrations here.
  - `team_client.py`, `socket_utils.py`: client side of the team server. Messages are length-prefixed JSON.
- `wizard/gui/`: PyQt6 widgets, one `*_widget.py` per panel. `main_widget.py` assembles the UI. `app_utils.py` handles bootstrapping (Qt app, fonts, stylesheet, init_* dialogs, excepthook). `gui_server.py` is a local socket server that lets core/other processes ask the GUI to refresh, show popups or focus items. `video_manager/` holds the mpv-based player.
- `wizard/vars/`: constants only. Names use the `_name_` convention (e.g. `assets_vars._modeling_`, `user_vars._user_prefs_file_`, `ressources._stylesheet_`). Stage/domain lists and software names are defined in `assets_vars.py` / `softwares_vars.py`.

## DCC integrations (`softwares/`)

- These run **inside the DCC's own Python**, not Wizard's. They must not import the `wizard` package. They talk to Wizard only through `softwares/wizard_communicate.py` (socket calls to the communicate server, with the port taken from env) and also use `wizard_hooks.py`, `wizard_tags.py` and `wizard_widgets/`.
- `launch.build_env` puts `softwares/` (and `softwares/<dcc>_wizard`) on the DCC's script path (`PYTHONPATH`, `SUBSTANCE_PAINTER_PLUGINS_PATH`, `HOUDINI_MENU_PATH`, `NUKE_PATH`…; see `softwares_vars._script_env_dic_` / `_plugins_path_`).
- Each `<dcc>_wizard/` package follows the same structure: `startup.py` / `batch_startup.py`, `wizard_plugin.py` (save/export/reference entry points), `wizard_export.py`, `wizard_reference.py`, `wizard_tools.py`, `wizard_video.py`, and `export/<stage>.py` with one module per stage.
- Adding a DCC or stage usually touches: `wizard/vars/softwares_vars.py` (commands, env, paths), `wizard/vars/assets_vars.py` (stages, extensions), `wizard/core/softwares_search.py`, a new `softwares/<dcc>_wizard/`, and a hook template in `ressources/hooks/`.

## Resources

- `ressources/`: `stylesheet.css` (global Qt stylesheet; widgets get styled via `setObjectName('blue_button')` etc.), icons, fonts, `hooks/` (default hook templates copied into projects), `plugins/` (Xgen/Yeti hook plugins), `batcher_scripts/` (Batcher tools: each module has `name`, `icon`, `description`, a `widget` class, and a `main(...)` that runs in a subtask), `version.yaml` (version/build numbers) and `whatsnew.yaml`.
- `batch_sequences/`: JSON presets for the batcher.
- `sbox/`: design sandbox (PSD/SVG/PNG mockups, a benchmark). Not shipped code.
- `python/` (bundled interpreter) and `binaries/` are git-ignored.

## Conventions

- Each `.py` file starts with the MIT header (`# coding: utf-8`, author, license block), followed by a module docstring.
- Imports are grouped under the comments `# Python modules`, `# Wizard modules`, `# Wizard gui modules`, and modules are imported as `from wizard.core import x` and called as `x.func()`.
- Classes are lowercase snake_case (`class main_widget(QtWidgets.QWidget)`). Widgets usually implement `build_ui()`, `connect_functions()` and `refresh()`.
- Core functions return `1` (or the row/id) on success and `None` on failure, logging the reason through `logger = logging.getLogger(__name__)` rather than raising. In the GUI, log records also show up as warning tooltips (`app_utils.init_warning_tooltip`).
- SQL uses psycopg2 parameter binding (`%s` with `data=(...)`). Rows come back as dicts (`RealDictCursor`).
- Every entry point imports `OpenEXR` first, before PyQt6. Keep that order (most likely a DLL load-order workaround).
