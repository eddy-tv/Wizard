# Plan: stages as project data

Status: **draft v5, some decisions still open** (see "Decisions" and "Open questions" at the end).
No code has been changed. Progress is tracked with the checkboxes in section 6.

## 1. Goal

Stages stop being hard-coded. Every stage of a project, including the 15 current ones, is
a **stage definition** row in the project database, plus one **export script** per software
in the project folder:

- At project creation, the **default stages** are written into the project: database rows and
  export scripts, with today's settings and behaviour.
- An admin can then add stages (`blendshape`, `animation_2D`...), edit them, or disable them.
- After the transition, no code checks `stage_name == 'modeling'`. Behaviour comes from the
  stage row (Wizard side) and the stage's export scripts (DCC side). Default and custom stages
  are handled the same way.

## 2. What the code needs to know about a stage today

Every hard-coded check in the code answers one of these questions. Each one becomes a column
(section 3) or moves into an export script (section 4).

| Question the code asks | Where it is hard-coded today | Becomes |
|---|---|---|
| Which stages exist, in which order? | `assets_vars._all_stages_`, `tree_widget.py:431` | `name`, `position` |
| In which domains can it be created? | `assets_vars._stages_list_`, `assets.create_stage` (491), `tree_widget.py` (705, 848) | `domains` |
| Which icon and color? | `ressources._stage_icons_dic_`, `_stages_colors_`, about 20 GUI call sites | `icon`, `color` |
| Which softwares can work on it? | `_stage_softwares_rules_dic_`, `context_widget.py:145` | `stages_softwares` rows |
| Which export extensions are allowed, and which is the default? | `_ext_dic_`, `assets.add_export_version` (1449), `extensions` table | `extensions`, `default_extension` |
| Is the export extension chosen per work env? | `custom` only, `assets.create_work_env` (912) | `export_extension_per_work_env` |
| When referencing it, only the first export? | `modeling`/`layout`, `assets.py:973`, `assets.py:2653` | `single_reference` |
| How does each DCC export it? | `if/elif` in each `wizard_plugin.export()` / `batch_startup.py`, `export/<stage>.py` modules | **export script** in the project folder |
| Does the export need a frame range? | `export_settings_widget.stages_with_frange`, `batch_settings_widget.py:33` | `frame_range` |
| Does it export from references in the scene? From which stages? | `export_settings_widget.stages_relations_dic`, `get_rig_nspaces()` | `export_from_references` |
| How does each DCC import a reference of it? | one `reference_<stage>`/`update_<stage>` pair per stage in every DCC | one generic function + `reference_mode`, `apply_tags` |
| Does it produce a camera used for playblasts? | `_camera_export_stages_`, `versions_widget.py` (134, 656), `video_settings_widget.py` | `camera_export` |
| Does it produce renders? | `exports_widget.py:534`, `stats.py:263` | `render_output` |
| Is it needed to launch a software? | Substance Painter needs a `modeling` reference, `launch.py:374` | `launch_reference` |
| Special plugin logic | Xgen/Yeti hooks: `stage_name == 'grooming'` | *(Q6)* |

### Finding: references are already generic

In every DCC, the `reference_<stage>` functions are **the same code**. They import by file
extension (`import_from_extension`, `import_file`, `create_reference`) and only differ by:
- the parent group name (`'MODELING'`, `'RIGGING'`...), which is just the stage name in upper case,
- whether Wizard tags are applied after import (Guerilla),
- a few special import modes: camera (Houdini `reference_abc_camera`), textures (Guerilla `import_texturing`).

They become **one** `reference`/`update` pair per DCC, driven by the row.

### Finding: exports are a few operations with different settings

The ~40 `export/<stage>.py` modules repeat a small number of operations. Only the settings change:

| Operation | Today in | What changes between stages |
|---|---|---|
| Export each `<name>_GRP[_<export>]` group/collection found in the scene | modeling, rigging, grooming, custom, camrig, layout, shading, lighting | group name, extra set to include (`render_set` for rigging), apply tags or not, rename to asset name or not |
| Export one cache per referenced namespace, with a frame range | animation, cfx, camera, xgen/yeti caches | which referenced stages, which objects inside the namespace (`render_set`, camera, fur nodes) |
| Export a frame range from the scene / an output node | fx (Maya, Houdini), compositing (Nuke) | node name |
| Export the whole work file | Substance Designer (`sbsar`), Nuke/Guerilla custom | nothing |
| Render image sequences | rendering, compositing, lighting/shading (Guerilla, Blender) | render type, farm |

So the DCC side becomes:
1. A **generic export API** in each DCC, named after what the operations do, never after a stage.
2. One small **export script** per stage and software in the project, which calls that API with
   the stage's settings.

## 3. Database: what a stage definition contains

Two new tables in the **project** database. This matches the existing `softwares` +
`extensions` split.

### 3.1 `stages_definitions`: one row per stage of the project

| Column | Type | Example (`rigging`) | Example (`blendshape`) | Replaces |
|---|---|---|---|---|
| `id` | serial PK | | | |
| `name` | text, unique, not null | `rigging` | `blendshape` | the `_xxx_` constants. Folder name, `stages.name`, script file name. **Never renamed.** |
| `label` | text | `Rigging` | `Blendshape` | (new) display name, editable *(Q4)* |
| `domains` | text (json list) | `["assets", "library"]` | `["assets", "library"]` | `_stages_list_`, `_stages_rules_dic_` |
| `position` | integer | `2` | `3` | `_all_stages_` order |
| `icon` | text | `rigging` | `rigging` | `_stage_icons_dic_` *(Q5)* |
| `color` | text | `#ffb562` | `#ffd28a` | `_stages_colors_` |
| `export_from_references` | text (json list) | `[]` | `[]` | `stages_relations_dic`. animation: `["rigging"]`, cfx: `["rigging", "grooming"]`, camera: `["camrig"]` |
| `frame_range` | integer (0/1) | `0` | `0` | `stages_with_frange` |
| `single_reference` | integer (0/1) | `0` | `0` | modeling/layout "first export only" |
| `export_extension_per_work_env` | integer (0/1) | `0` | `0` | `custom` special case |
| `camera_export` | integer (0/1) | `0` | `0` | `_camera_export_stages_`, video settings |
| `render_output` | integer (0/1) | `0` | `0` | `rendering`/`compositing` checks |
| `enabled` | integer (0/1) | `1` | `1` | (new) 0 = hidden from creation menus. Existing stages are kept |
| `creation_time` | double precision | | | same as other tables |
| `creation_user` | text | | | same as other tables |

`frame_range` and `export_from_references` stay in the row (and not only in the script)
because Wizard needs them **before** the script runs: the export settings dialog in the DCC
and the Batcher settings in Wizard ask for frames and namespaces, then pass them to the script.

### 3.2 `stages_softwares`: one row per (stage, software) allowed

| Column | Type | Example (`rigging`, maya) | Example (`blendshape`, maya) | Replaces |
|---|---|---|---|---|
| `id` | serial PK | | | |
| `stage_definition_id` | integer FK | | | |
| `software_id` | integer FK → `softwares` | maya | maya | `_stage_softwares_rules_dic_` (row exists = allowed) |
| `extensions` | text (json list) | `["ma"]` | `["ma", "abc"]` | `_ext_dic_[stage][software]` |
| `default_extension` | text | `ma` | `abc` | the current `extensions` table *(Q2)* |
| `reference_mode` | text | `default` | `default` | `default` / `camera` / `textures` |
| `apply_tags` | integer (0/1) | `0` | `0` | Guerilla/Maya tags after import |
| `launch_reference` | integer (0/1) | `0` | `0` | Substance Painter "needs a modeling reference" *(Q7)* |

There is no "exporter" column: the export script path follows from the stage and software
names (section 4).

### 3.3 Existing tables

- `stages` (stage instances on assets): unchanged. `name` keeps the stage name as text, so
  existing data and folders don't move. *(Q3: also add `stage_definition_id`?)*
- `references.stage`, `grouped_references.stage`: unchanged.
- `extensions`: replaced by `stages_softwares.default_extension` *(Q2)*.

## 4. Export scripts

### 4.1 Where they live

```
<project>/
    hooks/                       (exists)
    export_scripts/              (new, project_vars._export_scripts_folder_)
        maya/
            modeling.py
            rigging.py
            blendshape.py
        blender/
            modeling.py
            blendshape.py
        houdini/ ...
```

One file per stage and software: `export_scripts/<software>/<stage name>.py`.
They are loaded by file path with `importlib`, like the project hooks
(`wizard_hooks.load_module`). No change to the DCC's script path is needed.

### 4.2 Contract

Every export script has the same entry point:

```python
def main(comment='', frange=None, nspace_list=None, **kwargs):
    ...
```

- `**kwargs` is required: Wizard can add arguments later without breaking the scripts already
  copied into projects.
- `main()` doesn't receive the stage name, and the script never triggers hooks: the API does it
  (section 4.4).
- `wizard_plugin.export()` and `batch_startup.py` stop branching on the stage. They:
  1. read the stage row (`wizard_communicate.get_stage_definition(work_env_id)`),
  2. if `frame_range` or `export_from_references` is set, show the export settings dialog
     (GUI) or read the Batcher settings (batch),
  3. load `export_scripts/<software>/<stage>.py` and call `main(...)`.
- No script for this stage/software: clear warning (`No export script for blendshape in maya`).
- The script never hard-codes the stage name: the API reads it from `wizard_stage_name`, so a
  script can be copied from one stage to another as is.
- Rendering uses the same script: it can define an optional
  `render(render_type, frange, farm=0, **kwargs)`. The render menu/button and the render batch call it
  when it exists; when it doesn't, the stage has no render action.
- Scripts import the DCC's module with its package name: `from maya_wizard import wizard_export`,
  `from blender_wizard import wizard_export`... as the existing code does.

### 4.3 The generic export API

Same function names and same arguments in every DCC's `wizard_export.py`, so a script looks
almost the same in Maya, Blender or Houdini. No stage names in the API.

| Function | What it does | Replaces the code in |
|---|---|---|
| `get_stage_name()` | current stage name (from env), for scripts that need it | literals `'modeling'`, `'rigging'`... |
| `export_groups(group_name=None, include_sets=[], rename_to_asset=True, apply_tags=False, comment='')` | finds every `<group_name>[_<export>]` group/collection in the scene (default `<stage>_GRP`) and exports each one; the suffix becomes the export name (`main` without suffix) | modeling, rigging, grooming, custom, camrig, layout, shading, lighting |
| `export_from_references(stages, nspace_list, frange, objects_set=None, target_stage=None, comment='')` | for each selected namespace referenced from `stages`, exports the objects of `objects_set` (or the whole namespace) as `<asset>[_<count>]`. With `target_stage`, exports into that stage's work env (created if needed) instead of the current one | animation, cfx, camera (`target_stage='camera'`) |
| `export_nodes(nodes, export_name, frange=None, work_env_id=None, exported_string_asset=None, comment='')` | exports a given list of nodes into `work_env_id` (default: current); runs the export hooks (section 4.4) | the core of all the above, and `wizard_export.export()` today; for custom scripts |
| `export_scene(export_name='main', comment='')` | exports the whole work file in the stage's default extension | Substance Designer, Nuke/Guerilla custom |
| `render(render_type, frange, farm=0)` | runs the before render hooks, then renders image sequences into the stage's export folder | rendering, compositing |
| `get_references(stages=None)` | references of the work env, optionally filtered by stage | `get_rig_nspaces()`, `get_camrig_nspaces()`... |

DCC-specific helpers stay DCC-specific and are named after the tool, not the stage
(`export_xgen_cache`, `export_yeti_cache`, `export_fur`, Houdini `export_output_node`).
The existing low-level functions (`export_by_extension`, `export_abc`, `default_abc_command`...)
don't change.

Example scripts:

```python
# <project>/export_scripts/maya/modeling.py
from maya_wizard import wizard_export

def main(comment='', frange=None, nspace_list=None, **kwargs):
    wizard_export.export_groups(apply_tags=True, comment=comment)
```

```python
# <project>/export_scripts/maya/rigging.py  (and blendshape.py: same file)
from maya_wizard import wizard_export

def main(comment='', frange=None, nspace_list=None, **kwargs):
    wizard_export.export_groups(include_sets=['render_set'], comment=comment)
```

```python
# <project>/export_scripts/maya/animation.py
from maya_wizard import wizard_export

def main(comment='', frange=None, nspace_list=None, **kwargs):
    wizard_export.export_from_references(['rigging'], nspace_list, frange,
                                         objects_set='render_set', comment=comment)
```

```python
# <project>/export_scripts/maya/camera.py
# Also run by the "Export camera" action of the stages with `camera_export` (layout, animation):
# target_stage sends the export to the shot's camera stage, so hooks receive 'camera'.
from maya_wizard import wizard_export

def main(comment='', frange=None, nspace_list=None, **kwargs):
    wizard_export.export_from_references(['camrig'], nspace_list, frange,
                                         objects_set='render_set', target_stage='camera',
                                         comment=comment)
```

```python
# <project>/export_scripts/blender/rendering.py
from blender_wizard import wizard_export

def main(comment='', frange=None, nspace_list=None, **kwargs):
    pass

def render(render_type, frange, farm=0, **kwargs):
    wizard_export.render(render_type, frange, farm=farm)
```

### 4.4 Export hooks (sanity, before export, after export, before render)

Today each `export/<stage>.py` passes its own stage name as a literal to the hooks
(`trigger_before_export_hook('modeling', ...)`, `wizard_export.export('modeling', ...)`).
In the new design the hooks move **into the API**:

- `export_nodes()` triggers `before_export`, `sanity` and `after_export`. Every higher-level
  function (`export_groups`, `export_from_references`, `export_scene`) goes through it, so a
  script can't skip the hooks or pass a wrong stage name.
- `render()` triggers `before_render`.
- **The stage name given to the hooks is the stage of the work env being exported to**, read
  with `wizard_communicate.get_stage_definition(work_env_id)['name']`. It is not
  `wizard_stage_name`: these differ when a layout or animation scene exports its camera into
  the `camera` stage (`target_stage`), and the hooks must receive `'camera'`, as they do today.
- `exported_string_asset` is the asset being exported (the referenced asset for
  `export_from_references`); `string_asset` stays the current work env's asset.
- **Same order as today**: `before_export`, then `sanity` (today `export()` runs sanity after the
  module called `before_export`), then file export, `add_export_version`, `after_export`. Sanity
  runs once per export (per group / per namespace), not once per script run.

```python
def export_nodes(nodes, export_name, frange=None, work_env_id=None,
                 exported_string_asset=None, comment=''):
    work_env_id = work_env_id or int(os.environ['wizard_work_env_id'])
    stage_name = wizard_communicate.get_stage_definition(work_env_id)['name']
    exported_string_asset = exported_string_asset or \
        wizard_communicate.get_string_variant_from_work_env_id(work_env_id)
    nodes += trigger_before_export_hook(stage_name, exported_string_asset)
    if not trigger_sanity_hook(stage_name, exported_string_asset):
        return
    # export_by_extension, add_export_version (same as wizard_export.export() today)
    trigger_after_export_hook(stage_name, export_dir, exported_string_asset)
```

**Hook signatures don't change** (`sanity(stage_name, string_asset, exported_string_asset)`...).
`stage_name` is the `name` column, which is never renamed, so existing hooks testing
`== 'modeling'` keep working on default stages; a custom stage passes its own name
(`'blendshape'`). Hooks that need more than the name (e.g. "does this stage export from
rigging?") can call `wizard_communicate.get_stage_definition()`; no argument is added to the
hooks, because that would break every existing user hook.

### 4.5 Templates and maintenance

- `ressources/export_scripts/<software>/` holds **templates named after the operation**:
  `groups.py`, `groups_with_tags.py`, `groups_with_render_set.py`, `from_references.py`,
  `scene.py`, `render.py`, `empty.py`.
- `_default_stages_` says which template each default stage gets per software. At project creation
  they are copied to `export_scripts/<software>/<stage>.py`.
- In the Stages tab, creating a stage offers "create export script from template" per software.
- Scripts are edited in Wizard, like hooks (`script_editor_widget`), with **"Reset to template"**.
- Checks Wizard can do without the DCC: the file exists for each software of the stage, and the
  syntax is valid (`ast.parse`). Shown as warnings in the Stages tab.
- **Rule that keeps this maintainable:** scripts stay short and only call the API. Bug fixes go
  into the API (shipped with Wizard), so they reach every project. Changing an API function
  signature is a breaking change, treated like a hook signature change.

## 5. Default stages

- `assets_vars.py` keeps the 15 stages as **one seed dictionary** (`_default_stages_`): row values
  (section 3) and the template to use per software. Nothing else in the code reads it.
- `create_project.init_project()` writes the rows and copies the scripts, like it does today
  for softwares, extensions and hooks.
- **Existing projects**: a startup migration in `version_database_modification.main()` creates
  the tables, writes the same defaults if the table is empty, and copies the default scripts if
  `export_scripts/` doesn't exist. It reads the project's current `extensions` table so default
  extensions changed by admins are kept. Pattern: `add_work_version_extension_to_work_envs()`.

## 6. Phases

Each phase can be reviewed and shipped on its own. Phases 1 to 6 must give **no visible change**
for artists: same stages, same exports, same references.

Tick a box when the change is done **and** its test passed. A phase is done when all its
boxes are ticked.

### Phase 0: decisions
- [x] Stages are project data, no hard-coded stages, no stage "type"
- [x] DCC export behaviour lives in project export scripts calling a generic API
- [x] API names: `export_groups`, `export_from_references`, `export_nodes`, `export_scene`, `render`, `get_references`, `get_stage_name`
- [x] Scripts import with the software package name (`from maya_wizard import wizard_export`)
- [x] Rendering: optional `render()` in the same export script
- [ ] Answer the remaining open questions (section 8)

### Phase 1: tables, seed, read functions
- [ ] `project.py`: `create_stages_definitions_table`
- [ ] `project.py`: `create_stages_softwares_table`
- [ ] `project.py`: `add_stage_definition`, `add_stage_software`
- [ ] `project.py`: `get_stages_definitions(domain=None)`, `get_stage_definition_by_name(name, column='*')`, `get_stage_softwares(stage_name)`
- [ ] `assets_vars._default_stages_` (row values + template per software for the 15 stages)
- [ ] `create_project.init_project()`: create tables and write default rows
- [ ] `version_database_modification`: migration for existing projects (rows only, keep the current `extensions` values)
- [ ] Test: existing project and new project, compare table content with `assets_vars`

### Phase 2: core reads definitions
- [ ] `assets.create_stage`: allowed domains from `domains`
- [ ] `assets.create_work_env`: `export_extension_per_work_env` instead of `custom`
- [ ] `assets.add_export_version`: allowed extensions from `stages_softwares`
- [ ] `assets.get_default_extension` and `extensions` table users: `default_extension`
- [ ] `assets.create_references_from_stage_id` + grouped version: `single_reference`
- [ ] `launch.py`: Substance Painter reference from `launch_reference`
- [ ] `stats.py`: stage lists per domain, `render_output`
- [ ] `batcher.py`: `frame_range` / `export_from_references` instead of `animation`/`cfx`
- [ ] `communicate.py`: `get_stage_definition(work_env_id)` for the DCCs
- [ ] `wizard_communicate.py` (DCC side): matching `get_stage_definition`
- [ ] Test: create stages/work envs/exports/references on the 3 domains, launch every DCC

### Phase 3: GUI reads definitions
- [ ] Shared helper for stage icon/color from the row, with fallback icon/color
- [ ] `tree_widget`: creation menu, order, "all stages created" check, `enabled`
- [ ] `context_widget`: softwares and extensions
- [ ] `export_preferences_widget`: stages, softwares, extensions
- [ ] `exports_widget`: `render_output`
- [ ] `versions_widget`, `video_settings_widget`: `camera_export`
- [ ] `batch_settings_widget`: `frame_range`, `export_from_references`
- [ ] `overview_widget`, `filter_sets_editor_widget`, `search_reference_widget`
- [ ] `references_widget`, `production_table_widget`, `production_calendar_widget`, `splash_screen_widget`
- [ ] `video_manager/timeline_widget`, `video_manager/video_browser_widget`
- [ ] Test: every panel, overview, production table/calendar, video manager

### Phase 4: generic references (one DCC per commit)
- [ ] `get_references_files`: add `reference_mode` / `apply_tags` to each reference dict
- [ ] Maya: one `reference` / `update` in `wizard_reference.py`, loop in `wizard_plugin.py`
- [ ] Blender: same
- [ ] Houdini: same (camera mode)
- [ ] Guerilla Render: same (tags, textures mode)
- [ ] Nuke: same
- [ ] Substance Painter: same
- [ ] Substance Designer: same (if it references anything)
- [ ] Test per DCC: reference + update for each default stage

### Phase 5: generic export API (one DCC per commit)
For each DCC: add the section 4.3 functions to `wizard_export.py`, then rewrite each
`export/<stage>.py` to call them. The `if/elif` still calls these modules: behaviour must stay
identical (same files, same export names, same hooks).
- [ ] Maya: API functions in `wizard_export.py`, hooks triggered inside `export_nodes` / `render` (section 4.4)
- [ ] Maya: rewrite `modeling`, `rigging`, `grooming`, `custom`, `camrig`, `layout`
- [ ] Maya: rewrite `animation`, `cfx`, `camera`, `fx` (+ xgen/yeti/fur helpers)
- [ ] Maya: test export + batch export per stage, compare with a previous export
- [ ] Maya: test hooks with a logging test hook: same calls, same order, same `stage_name` /
      `exported_string_asset` as before, including the camera export from layout/animation (`'camera'`)
      and a sanity hook returning `False`
- [ ] Blender: API functions in `wizard_export.py`
- [ ] Blender: rewrite `modeling`, `rigging`, `grooming`, `custom`, `camrig`, `layout`, `shading`, `lighting`
- [ ] Blender: rewrite `animation`, `camera`, `rendering`, `compositing`
- [ ] Blender: test export + batch export + render per stage
- [ ] Houdini: API functions in `wizard_export.py` (+ `export_output_node`)
- [ ] Houdini: rewrite `modeling`, `rigging`, `grooming`, `custom`, `layout`, `cfx`, `fx`
- [ ] Houdini: test export + batch export per stage
- [ ] Guerilla Render: API functions in `wizard_export.py`
- [ ] Guerilla Render: rewrite `shading`, `lighting`, `custom`, `rendering`
- [ ] Guerilla Render: test export + render (local and Deadline)
- [ ] Nuke: API functions + rewrite `compositing`, `custom`, test
- [ ] Substance Designer: API functions + rewrite `texturing`, test
- [ ] Substance Painter: API functions + move `substance_painter_export` behind the API, test
- [ ] Every DCC: same hook test as Maya
- [ ] Freeze the API (no signature change after this point without a migration note)

### Phase 6: export scripts in the project
- [ ] `project_vars._export_scripts_folder_` + `project.get_export_scripts_folder()`
- [ ] Templates in `ressources/export_scripts/<software>/` (`groups.py`, `groups_with_tags.py`, `groups_with_render_set.py`, `from_references.py`, `scene.py`, `render.py`, `empty.py`)
- [ ] `create_project`: copy the default scripts
- [ ] Migration: copy the default scripts into existing projects if `export_scripts/` doesn't exist
- [ ] Shared loader in the DCC side (load `export_scripts/<software>/<stage>.py` by path, clear warning if missing, traceback if broken)
- [ ] `export_settings_widget`: `frame_range` / `export_from_references` from the row
- [ ] Maya: `wizard_plugin.export()` + `batch_startup.py` call the script
- [ ] Blender: same + `render()`
- [ ] Houdini: same
- [ ] Guerilla Render: same + `render()`
- [ ] Nuke: same + `render()`
- [ ] Substance Designer, Substance Painter: same
- [ ] Test per DCC: same as Phase 5, plus Batcher and Deadline jobs

### Phase 7: admin "Stages" tab
- [ ] `assets.create_stage_definition(...)`: admin only, name validation (lowercase, `[a-z0-9_]`, unique), default rows per software
- [ ] `assets.edit_stage_definition(...)`, `assets.disable_stage_definition(...)`
- [ ] `assets.create_export_script(stage, software, template)`, `reset_export_script(...)`, `check_export_scripts(stage)` (exists + `ast.parse`)
- [ ] `stages_preferences_widget.py`: list of stages, create / edit / disable
- [ ] Per software: extensions, default extension, reference mode, tags, launch reference
- [ ] Per software: export script (create from template, edit in `script_editor_widget`, reset, warnings)
- [ ] Add the tab in `project_preferences_widget`
- [ ] `gui_server.refresh_team_ui()` after each change
- [ ] Test: create `blendshape` (Maya + Blender, `groups_with_render_set`), create it on an asset, export, reference it in an animation work env, check overview/stats

### Phase 8: cleanup and docs
- [ ] Remove the old `export/<stage>.py` modules
- [ ] Remove the `reference_<stage>` / `update_<stage>` functions
- [ ] Remove the stage constants and dictionaries nothing reads anymore in `assets_vars.py` / `ressources.py` (keep `_default_stages_`)
- [ ] `wapi.py`: list / create stage definitions
- [ ] `Wizard-Documentation`: stages admin page
- [ ] `Wizard-Documentation`: export scripts + export API reference
- [ ] `Wizard-Documentation`: hooks note (custom stage names)
- [ ] `whatsnew.yaml`

## 7. Risks and points to watch

- **API stability**: once projects contain scripts, renaming or changing an API function breaks
  them. Settle the API in Phase 5 before shipping Phase 6.
- **Scripts edited badly by users**: a broken script only breaks exports of that stage in that DCC.
  Errors must be logged clearly in the DCC (script path + traceback). "Reset to template" fixes it.
- **Batch and Deadline**: the render nodes must read `<project>/export_scripts/`; they already
  access the project folder for work files.
- **User hooks** that test `stage_name == 'rigging'` won't run for `blendshape`. To document,
  with `get_stage_definition()` as the way to test behaviour instead of names. Same for the
  Xgen/Yeti plugin hooks that test `'grooming'` (Q6).
- **Hooks bypassed**: a script that writes files itself instead of calling the API skips the hooks
  and `add_export_version`. Documented rule: always export through the API.
- **Old DCC plugin versions** during the rollout: ship the DCC side and the core side of each
  phase together.
- **Renaming/deleting** a stage with instances would orphan folders, references, stats and
  scripts: forbid it, only `label` and disabling are allowed.
- **Library domain**: today it's the union of all stages; the seed must reproduce it exactly.
- **Workload**: Phases 4-6 touch 7 DCCs. Mechanical, but each needs testing in the DCC.

## 8. Decisions and open questions

### Decisions
- Stages are project data: default stages are written at project creation, no hard-coded
  stages, no stage "type".
- DCC export behaviour lives in project export scripts (`export_scripts/<software>/<stage>.py`)
  that call a generic API.
- API names: `export_groups`, `export_from_references`, `export_nodes`, `export_scene`,
  `render`, `get_references`, `get_stage_name`.
- Scripts import with the software package name (`from maya_wizard import wizard_export`).
- Rendering: optional `render(render_type, frange, farm=0, **kwargs)` in the same export script.
- Export hooks are triggered by the API, never by scripts, with the stage of the target work env.
  Hook signatures don't change (section 4.4).

### Open questions

2. **`extensions` table**: merge it into `stages_softwares.default_extension` (proposed), or keep it?
3. **`stages.stage_definition_id`**: link stage instances to their definition, or keep matching by
   name (names are never renamed)?
4. **Label**: a display label separate from the name, or is the name enough?
5. **Icons**: pick from the existing stage icons + free color, or allow an SVG per stage?
6. **Xgen/Yeti plugins**: their hooks test `grooming` (e.g. `wizard_yeti/maya_hook.py` writes fur
   caches in `after_export` only for `grooming`), so a custom fur stage gets no caches. Move that
   logic into the grooming/cfx export scripts with `export_yeti_cache` / `export_xgen_cache`
   (proposed), or keep it in the plugin hooks and have them test the stage definition through
   `get_stage_definition()`?
7. **Substance Painter**: per-stage flag `launch_reference` (proposed), or a project setting?
9. **Scope**: stage definitions and scripts per project only, or also a studio-wide preset
   (repository level) used to fill new projects instead of `_default_stages_`?

(Questions keep their original numbers, because sections 3 and 4 refer to them.)
