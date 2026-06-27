# PySide6 Conversion Plan

This document outlines a practical path for replacing PyCAM's GTK-based GUI with
PySide6 while keeping the CAD/CAM core intact.

## Current Shape

The non-GUI core appears mostly reusable:

- geometry, importers, exporters, cutters, toolpaths, and flow/history code
- workspace data models
- event manager and settings storage
- plugin discovery and dependency ordering

The GTK dependency is concentrated in the application shell and plugin UI layer:

- `pycam/run_gui.py`
- `pycam/Gui/Project.py`
- `pycam/Gui/ControlsGTK.py`
- `pycam/Gui/common.py`
- `pycam/Plugins/__init__.py`
- most files under `pycam/Plugins/`
- GTK Builder files under `share/ui/*.ui`
- GTK menu definition in `share/ui/menubar.xml`

The conversion should treat these as the main migration surface.

## Migration Strategy

Use a parallel PySide6 GUI path first, then retire GTK after the Qt path reaches
feature parity. This keeps the existing application runnable while each feature
slice is ported.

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

## Step 6: Port Dialog and Utility Plugins

After the main workflow works, port smaller UI pieces:

- `FilenameDialog`
- `PluginSelector`
- `ProgressBar`
- `Log`
- `GtkConsole` renamed to a Qt console plugin
- `Fonts`
- `Units`
- `Clipboard`
- `MemoryAnalyzer`
- `ParallelProcessing`

Checkpoint:

- Preferences and utility windows behave correctly.
- Progress reporting stays responsive during long operations.
- Error dialogs are visible and non-blocking where appropriate.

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

## Step 8: Replace GTK UI Assets

The files in `share/ui/*.ui` are GTK Builder XML and cannot be used directly by
PySide6.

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
- `share/ui/menubar.xml` is replaced by Qt menu/action construction.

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
- Packaging no longer includes GTK runtime files.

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
