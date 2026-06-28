# PySide6 Conversion Plan

This document outlines a practical path for replacing PyCAM's GTK-based GUI with
PySide6 while keeping the CAD/CAM core intact.

## Progress

- Started the Qt backend in `pycam/Gui/ProjectQt.py`.
- Switched the GUI launcher to the PySide6/Qt path. `--gui-backend` now accepts
  only `qt`; `gtk` is rejected instead of used as a fallback.
- Added PySide6 dependency reporting and runtime requirement metadata.
- Added Qt control helpers in `pycam/Gui/ControlsQt.py`.
- Added Qt plugin signal/action/list helpers alongside the existing GTK helpers.
- Ported the main collection plugins far enough to load under Qt and manage
  their backing collections: `Models`, `Tools`, `Processes`, `Bounds`, `Tasks`,
  `Toolpaths`, and `ExportSettings`.
- Ported Qt parameter controls for tool, process, task, path, and G-code
  settings.
- Ported basic Qt menu/export actions for model and toolpath export.
- Ported Qt model-handling panels for scaling, rotation, position/alignment,
  axis swapping, plane mirroring, projection, and polygon direction fixes.
- Ported `ToolpathGrid` for toolpath clone-grid operations.
- Added a Qt progress bar integration and a Qt preferences page for units.
- Ported `Clipboard`, `Log`, `Console`, `MemoryAnalyzer`, and
  `PluginSelector` to native Qt widgets/actions.
- Ported `ParallelProcessing` preferences and process-pool display to Qt.
- Ported `Fonts`, LinuxCNC tool export, model extrusion, toolpath crop,
  toolpath simulation controls, and all support-model strategy panels to Qt.
- Removed the last import-time GTK dependency from `ToolpathProfiles`.
- Removed GTK Builder `UI_FILE` declarations and `QT_COMPATIBLE` markers from
  plugins; Qt plugins now build their widgets directly.
- Added a `QOpenGLWidget` path for the 3D view. The OpenGL plugin chain loads
  when PyOpenGL is importable; grid and dimension overlays register Qt controls.
  A real Windows desktop OpenGL smoke renders the default model framebuffer with
  a valid compatibility-profile context.
- Qt default-workspace loading now succeeds in an offscreen smoke test when
  PyYAML is importable.
- The launcher now adds the Python user-site directory when Python enables it,
  so `--user` installs of PyYAML/PyOpenGL are visible to the GUI path.
- Removed the GTK startup fallback from `pycam/run_gui.py`, removed eager GTK
  runtime setup from `pycam/Gui/common.py`, and stopped the plugin import bundle
  from importing `gi`/GTK during Qt startup.
- Removed the legacy GTK application shell (`pycam/Gui/Project.py`) and GTK
  control helper module (`pycam/Gui/ControlsGTK.py`).
- Removed shared GTK event-loop/log-dialog helpers and GTK Builder/action/list
  support from the plugin base classes.
- Converted parameter/control helper plugins to import `ControlsQt` directly,
  and removed the obsolete GTK `FilenameDialog` plugin. Export plugins now use
  the Qt shell's registered file dialog service directly.
- Fixed atomic preference/workspace writes on Windows by using `os.replace`
  instead of `os.rename` for overwrite-safe saves.
- The built-in default workspace now carries `pycam-qt` display metadata.
- The Qt plugin-load smoke currently loads 84 plugins, including core workflow,
  utility, and OpenGL overlay plugins, with `gi=False` in `sys.modules` and no
  `_gtk` compatibility attribute on plugin instances.
- The Qt end-to-end CAD/CAM smoke loads the default workspace, generates
  toolpaths for both built-in tasks, and exports LinuxCNC G-code
  (`plugins=84`, `models=1`, `tasks=2`, `toolpaths=2`, `bytes=72698`,
  `gi=False`, `gtk_attr=False`).
- Removed obsolete GTK Builder XML files, the old GTK menu XML, and the Windows
  GTK runtime config from `share/ui`; shared icons/images remain.
- Added Windows Qt font-directory seeding so offscreen and normal Qt startup can
  discover system fonts. The offscreen shell screenshot renders readable text
  and the expected main workflow tabs (`Status`, `3D View`, `Models`, `Tools`,
  `Processes`, `Bounds`, `Tasks`, `Toolpaths`, `Export Settings`).
- Removed the legacy plugin fallback branches and default-workspace `pycam-gtk`
  metadata. A source audit now finds no GTK/gi/ControlsGTK/FilenameDialog
  references in application code.
- Renamed the legacy console plugin module/class to `Console`; source and path
  audits no longer expose GTK-named plugin code.

## Current Shape

The non-GUI core appears mostly reusable:

- geometry, importers, exporters, cutters, toolpaths, and flow/history code
- workspace data models
- event manager and settings storage
- plugin discovery and dependency ordering

The active GUI path is Qt. The GTK application shell, control helpers, Builder
assets, runtime setup, plugin fallback branches, direct source references,
GTK-named console plugin, and public requirement metadata have been removed or
updated. The remaining migration surface is deeper interactive OpenGL input
polishing.

## Migration Strategy

Use the PySide6 GUI path as the active application, then retire the unused GTK
files and fallback branches after the Qt path reaches feature parity.

Avoid trying to preserve GTK compatibility shims too deeply. A thin temporary
adapter can help during the transition, but the final code should use native Qt
concepts: `QApplication`, `QMainWindow`, `QAction`, Qt signals, Qt item models,
`QDialog`, `QSettings` where appropriate, and `QOpenGLWidget`.

## Step 1: Add PySide6 Runtime Checks

Update dependency reporting so the GUI entrypoint can check for PySide6.

Tasks:

- Add `PySide6` to runtime requirements.
- Add a Qt dependency report beside the current GTK report.
- Keep the CLI path independent of PySide6.
- Replace the application key `pycam-gtk` with a Qt-specific key such as
  `pycam-qt` for the new GUI path.

Checkpoint:

- Running the CLI does not import PySide6.
- Running the new GUI path reports a clear error if PySide6 is missing.

## Step 2: Create a Qt Application Shell

Create a new Qt main-window implementation, for example:

- `pycam/Gui/ProjectQt.py`
- `pycam/Gui/ControlsQt.py`

The first shell should provide:

- `QApplication` lifecycle
- main window
- menu bar
- central tab area
- preferences dialog
- about dialog
- shutdown handling through the existing event manager
- model/workspace load and save hooks
- recent-file handling
- file dialogs
- basic logging/error dialogs

Checkpoint:

- The application opens a Qt main window.
- The main loop starts and stops cleanly.
- Startup workspace loading still runs.
- Closing the window triggers the existing shutdown flow.

## Step 3: Replace GTK Control Helpers

Port `pycam/Gui/ControlsGTK.py` to Qt concepts in `ControlsQt.py`.

Suggested mappings:

- `Gtk.SpinButton` -> `QDoubleSpinBox` or `QSpinBox`
- `Gtk.Entry` -> `QLineEdit`
- `Gtk.ComboBox` -> `QComboBox`
- `Gtk.CheckButton` -> `QCheckBox`
- `Gtk.TreeView`/`Gtk.ListStore` simple selectors -> `QListView`,
  `QTableView`, `QStandardItemModel`, or custom `QAbstractTableModel`
- `Gtk.Table` parameter sections -> `QFormLayout` or `QGridLayout`

Keep the existing helper API where it is useful:

- `get_widget()`
- `get_value()`
- `set_value()`
- `set_visible()`
- `connect(...)` if it remains a useful abstraction

Checkpoint:

- Tool, process, task, path, and G-code parameter widgets can be constructed
  without GTK.
- Existing parameter registration code needs minimal changes.
- Completed for the primary parameter plugins used by the default workspace.

## Step 4: Add Qt-Aware Plugin Base

Update the plugin framework to support Qt without forcing every plugin to know
about application-wide setup.

Tasks:

- Add Qt imports to the plugin import bundle, or create a Qt-specific base.
- Replace `register_gtk_handlers` with a Qt signal registration helper.
- Replace `register_gtk_accelerator` with `QAction` registration.
- Replace GTK action groups and `Gtk.UIManager` integration with Qt menus.
- Add plugin UI registration hooks that accept `QWidget` instances.
- Keep plugin dependency ordering unchanged.

Possible naming:

- `register_qt_handlers`
- `unregister_qt_handlers`
- `register_qt_action`
- `unregister_qt_action`
- `set_qt_modelview`

Checkpoint:

- Plugins can be imported without GTK.
- Non-visual plugins still load.
- A simple visual plugin can add a widget to the main Qt tab area.
- Completed for the main Qt backend and core collection plugins.

## Step 5: Port the Main Data Plugins First

Port the plugins that expose the core workflow before polishing smaller dialogs.

Recommended order:

1. `Models`
2. `Tools`
3. `Processes`
4. `Tasks`
5. `Toolpaths`
6. `Bounds`
7. `ExportSettings`
8. `ToolpathExport`
9. `ModelExport`

These plugins exercise the key UI patterns:

- editable lists
- selection changes
- parameter panels
- menu actions
- save/export dialogs
- event-driven refresh

Checkpoint:

- A model can be loaded.
- Tools/processes/tasks can be edited.
- Toolpaths can be generated and exported.
- Collection editing and default-workspace restore are working for the main
  data plugins. An offscreen Qt end-to-end smoke now loads the default STL
  workspace, generates both toolpaths, and exports LinuxCNC G-code without
  importing `gi`.
- Model transform panels now load under Qt for common scale, rotate, position,
  swap, mirror, projection, and polygon-direction workflows.

## Step 6: Port Dialog and Utility Plugins

After the main workflow works, port smaller UI pieces:

- `PluginSelector`
- `ProgressBar`
- `Log`
- `Console`
- `Fonts`
- `Units`
- `Clipboard`
- `MemoryAnalyzer`
- `ParallelProcessing`

Checkpoint:

- Preferences and utility windows behave correctly.
- Progress reporting stays responsive during long operations.
- Error dialogs are visible and non-blocking where appropriate.
- Completed for `PluginSelector`, `ProgressBar`, `Log`, `Console`, `Units`,
  `Clipboard`, `MemoryAnalyzer`, and `ParallelProcessing` at the offscreen
  smoke-test level.
- `FilenameDialog` was removed because `ProjectQt` now owns the file-dialog
  service registered in `get_filename_func`.
- `Fonts` now has a native Qt dialog at the offscreen smoke-test level.
- Remaining utility/dialog work is behavior that requires a real interactive
  window.

## Step 7: Port OpenGL Visualization

Move the 3D view from GTK GL widgets to `QOpenGLWidget`.

Tasks:

- Create a Qt OpenGL widget that owns context initialization, resize, paint, and
  input events.
- Reuse existing drawing functions in `pycam/Gui/OpenGLTools.py` where possible.
- Keep compatibility-profile needs in mind because current drawing code uses
  fixed-function OpenGL.
- Replace GTK mouse/keyboard event handling with Qt event methods.
- Reconnect view plugins such as axes, bounds, model, tool, toolpath, grid, and
  dimension overlays.

Checkpoint:

- The OpenGL view renders a loaded model.
- Pan, rotate, and zoom work.
- Toolpaths and bounds overlays render correctly.
- The view survives resize, minimize, and reopening.
- The OpenGL plugin chain loads when PyOpenGL is available. Grid and dimension
  overlays register Qt controls. A short real-window Windows smoke renders the
  default STL model to `C:\Tmp\pycam_qt_gl_real_window.png`
  (`initialized=True`, `valid=True`, OpenGL 4.6 compatibility profile,
  `gi=False`). The Qt offscreen platform cannot create a valid
  `QOpenGLWidget` context on this machine, so framebuffer rendering must be
  tested with a real desktop context.

## Step 8: Replace GTK UI Assets

The previous files in `share/ui/*.ui` were GTK Builder XML and could not be used
directly by PySide6.

Options:

- Rebuild layouts directly in Python.
- Recreate important screens as Qt Designer `.ui` files.
- Use a mixed approach: direct Python for dynamic plugin panels, `.ui` files for
  larger static dialogs.

Recommendation:

- Use direct Python for plugin parameter panels and simple dialogs.
- Use Qt Designer `.ui` files only where the layout is large and mostly static.

Checkpoint:

- No runtime path depends on GTK Builder files.
- GTK Builder files and `share/ui/menubar.xml` have been removed; Qt plugins
  build widgets directly and register menus/actions through the Qt shell.

## Step 9: Remove GTK Runtime Setup

Once the Qt GUI is feature-complete, remove GTK-specific runtime setup.

Remove or replace:

- `configure_windows_gtk_runtime`
- `import_gtk_carefully`
- GTK dependency reporting
- GTK registry/path setup in `run_gui.py`
- GTK icon loading paths that rely on `GdkPixbuf`
- `pycam.Utils.log.add_gtk_gui`
- GTK-specific documentation and install instructions

Checkpoint:

- GUI startup does not import `gi`.
- Windows startup no longer needs GTK DLL path configuration.
- Completed for the `run_gui.py` Qt startup path: launcher and plugin smokes
  report `gi=False`, and `--gui-backend gtk` is rejected.
- Completed for shared GUI modules: the legacy `Project.py`/`ControlsGTK.py`
  files are removed, and shared event/log/plugin-base helpers no longer import
  GTK.
- Completed for direct GTK imports: Python source no longer imports `gi`,
  `Gtk`, `Gdk`, `GObject`, or `ControlsGTK`.
- Completed for plugin fallbacks and source references: application code no
  longer contains GTK/gi/ControlsGTK/FilenameDialog references.
- Completed for packaging/documentation metadata: `setup.py` now lists PySide6
  and advertises Qt, while `docs/requirements.md` lists PySide6/OpenGL/YAML
  package requirements instead of GTK/GI packages.

## Step 10: Update Packaging and Documentation

Tasks:

- Update `requirements.txt`.
- Update `INSTALL.md`.
- Update `docs/requirements.md`.
- Update PyInstaller configuration.
- Update screenshots after the Qt UI is stable.
- Update troubleshooting docs, especially OpenGL notes.

Checkpoint:

- Fresh install instructions work on Windows, Linux, and macOS.
- Packaged builds include PySide6 and launch without external GTK installs.

## Verification Plan

At each stage, run focused checks:

- CLI import and command-line behavior still work.
- GUI starts and exits cleanly.
- Workspace load/save still works.
- Loading sample STL/DXF/SVG files works.
- Tool/process/task editing works.
- Toolpath generation still works.
- G-code export still works.
- OpenGL view renders and responds to input.
- Preferences persist across restarts.

## Main Risks

- Existing plugins are tightly coupled to GTK widgets, signals, action groups,
  and tree models.
- GTK Builder files have to be rebuilt rather than mechanically converted.
- OpenGL may need compatibility-profile handling because existing rendering uses
  fixed-function OpenGL.
- Long-running calculations must keep the Qt event loop responsive.
- Packaging PySide6 increases binary size, especially for standalone builds.

## Suggested First Milestone

The first milestone should be a minimal Qt GUI that can:

- start from `run_gui.py`
- open a main window
- load preferences and workspace state
- show an empty main tab area
- provide File, Edit, View, Settings, and Help menus
- load a model through a Qt file dialog
- shut down through the existing event manager

This proves the application lifecycle before the plugin port begins.
