#!/usr/bin/env python3
"""
Copyright 2026

This file is part of PyCAM.

PyCAM is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import collections
import os
import sys
import webbrowser

if sys.platform.startswith("win"):
    os.environ.setdefault("QT_OPENGL", "desktop")
    windows_font_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts")
    if os.path.isdir(windows_font_dir):
        os.environ.setdefault("QT_QPA_FONTDIR", windows_font_dir)

from PySide6 import QtCore, QtGui, QtWidgets

from pycam import DOC_BASE_URL, VERSION
from pycam.errors import PycamBaseException
import pycam.Gui
import pycam.Importers
import pycam.Utils
import pycam.Utils.log
from pycam.workspace import SourceType
from pycam.workspace.data_models import cache_source_model
from pycam.Utils.events import get_mainloop
from pycam.Utils.progress import ProgressContext
from pycam.Utils.locations import get_ui_file_location


WINDOW_ICON_FILENAMES = ["logo_%dpx.png" % pixels for pixels in (16, 32, 48, 64, 128)]

FILTER_MODEL = (("All supported model filetypes",
                 ("*.stl", "*.dxf", "*.svg", "*.eps", "*.ps")),
                ("STL models", "*.stl"),
                ("DXF contours", "*.dxf"),
                ("SVG contours", "*.svg"),
                ("PS contours", ("*.eps", "*.ps")))

QuestionResponse = collections.namedtuple("QuestionResponse", ("is_yes", "should_memorize"))

log = pycam.Utils.log.get_logger()


def _get_or_create_application():
    app = QtWidgets.QApplication.instance()
    if app is None:
        gl_format = QtGui.QSurfaceFormat()
        gl_format.setVersion(2, 1)
        gl_format.setRenderableType(QtGui.QSurfaceFormat.RenderableType.OpenGL)
        gl_format.setProfile(QtGui.QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
        gl_format.setDepthBufferSize(24)
        gl_format.setStencilBufferSize(8)
        QtGui.QSurfaceFormat.setDefaultFormat(gl_format)
        app = QtWidgets.QApplication(sys.argv[:1])
        app.setApplicationName("PyCAM")
        app.setApplicationVersion(VERSION)
        app.setOrganizationName("PyCAM")
        if sys.platform.startswith("win"):
            app.setFont(QtGui.QFont("Segoe UI", 9))
    return app


def _get_window_icon():
    icon = QtGui.QIcon()
    for icon_filename in WINDOW_ICON_FILENAMES:
        abs_filename = get_ui_file_location(icon_filename, silent=True)
        if abs_filename:
            icon.addFile(abs_filename)
    return icon


def _get_qt_name_filter(type_filter):
    filters = []
    for label, patterns in type_filter:
        if isinstance(patterns, str):
            patterns = (patterns,)
        filters.append("%s (%s)" % (label, " ".join(patterns)))
    return ";;".join(filters)


class ProjectQt(pycam.Gui.BaseUI):

    def __init__(self, event_manager):
        super().__init__(event_manager)
        self._event_handlers = []
        self._mainloop_is_running = False
        self._is_stopping = False
        self.last_dirname = None
        self.last_workspace_uri = None
        self.app = _get_or_create_application()
        self.mainloop = get_mainloop(use_qt=True)
        self.window = QtWidgets.QMainWindow()
        self.window.setWindowTitle("PyCAM")
        self.window.resize(900, 620)
        self.window.closeEvent = self._close_event
        icon = _get_window_icon()
        if not icon.isNull():
            self.window.setWindowIcon(icon)
            self.app.setWindowIcon(icon)
        self._build_window()
        self._build_preferences_dialog()
        self.settings.set("main_window", self.window)
        self.settings.set("get_filename_func", self.get_filename)
        self.settings.set("set_last_filename", self.add_to_recent_file_list)
        self._event_handlers.extend((
            ("history-changed", self._update_undo_action),
            ("gui-disable", self._disable_gui),
            ("gui-enable", self._enable_gui),
            ("notify-file-saved", self.add_to_recent_file_list),
            ("notify-file-opened", self.add_to_recent_file_list),
        ))
        for name, target in self._event_handlers:
            self.settings.register_event(name, target)
        self.window.show()
        self._register_ui_sections()

    def _build_window(self):
        self.main_container = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_tabs = QtWidgets.QTabWidget()
        self.main_tabs.addTab(self._build_welcome_page(), "Status")
        self.main_layout.addWidget(self.main_tabs, 1)
        self.main_window_extras = QtWidgets.QVBoxLayout()
        self.main_window_extras.setContentsMargins(8, 0, 8, 8)
        self.main_layout.addLayout(self.main_window_extras)
        self.window.setCentralWidget(self.main_container)
        self._build_menus()

    def _build_welcome_page(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        title = QtWidgets.QLabel("PySide6 backend")
        title_font = title.font()
        title_font.setPointSize(title_font.pointSize() + 4)
        title_font.setBold(True)
        title.setFont(title_font)
        body = QtWidgets.QLabel(
            "The Qt application shell is running with workspace-backed workflow panels, "
            "export actions, utility dialogs, and OpenGL plugin integration."
        )
        body.setWordWrap(True)
        self.status_label = QtWidgets.QLabel("Ready")
        self.status_label.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addSpacing(12)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        return page

    def _build_menus(self):
        menubar = self.window.menuBar()

        file_menu = menubar.addMenu("&File")
        self.file_menu = file_menu
        self.open_model_action = QtGui.QAction("&Open Model...", self.window)
        self.open_model_action.setShortcut(QtGui.QKeySequence.Open)
        self.open_model_action.triggered.connect(self.load_model_file)
        file_menu.addAction(self.open_model_action)

        file_menu.addSeparator()
        self.load_workspace_action = QtGui.QAction("&Load Workspace...", self.window)
        self.load_workspace_action.triggered.connect(self.load_workspace_dialog)
        file_menu.addAction(self.load_workspace_action)
        self.save_workspace_action = QtGui.QAction("&Save Workspace", self.window)
        self.save_workspace_action.setShortcut(QtGui.QKeySequence.Save)
        self.save_workspace_action.triggered.connect(
            lambda: self.save_workspace_dialog(self.last_workspace_uri))
        file_menu.addAction(self.save_workspace_action)
        self.save_workspace_as_action = QtGui.QAction("Save Workspace &As...", self.window)
        self.save_workspace_as_action.triggered.connect(self.save_workspace_dialog)
        file_menu.addAction(self.save_workspace_as_action)

        file_menu.addSeparator()
        quit_action = QtGui.QAction("&Quit", self.window)
        quit_action.setShortcut(QtGui.QKeySequence.Quit)
        quit_action.triggered.connect(self.destroy)
        file_menu.addAction(quit_action)

        edit_menu = menubar.addMenu("&Edit")
        self.edit_menu = edit_menu
        self.undo_action = QtGui.QAction("&Undo", self.window)
        self.undo_action.setShortcut(QtGui.QKeySequence.Undo)
        self.undo_action.triggered.connect(self.restore_undo_state)
        edit_menu.addAction(self.undo_action)

        view_menu = menubar.addMenu("&View")
        self.view_menu = view_menu

        settings_menu = menubar.addMenu("&Settings")
        preferences_action = QtGui.QAction("&Preferences...", self.window)
        preferences_action.setShortcut(QtGui.QKeySequence.Preferences)
        preferences_action.triggered.connect(self.toggle_preferences_window)
        settings_menu.addAction(preferences_action)

        help_menu = menubar.addMenu("&Help")
        self.help_menu = help_menu
        help_action = QtGui.QAction("&Introduction", self.window)
        help_action.setShortcut(QtGui.QKeySequence.HelpContents)
        help_action.triggered.connect(lambda: self.show_help(page="introduction"))
        help_menu.addAction(help_action)
        about_action = QtGui.QAction("&About PyCAM", self.window)
        about_action.triggered.connect(self.toggle_about_window)
        help_menu.addAction(about_action)

        self._update_undo_action()

    def _build_preferences_dialog(self):
        self.preferences_dialog = QtWidgets.QDialog(self.window)
        self.preferences_dialog.setWindowTitle("Preferences")
        self.preferences_dialog.resize(420, 260)
        layout = QtWidgets.QVBoxLayout(self.preferences_dialog)
        self.preferences_tabs = QtWidgets.QTabWidget()
        layout.addWidget(self.preferences_tabs)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.preferences_dialog.hide)
        layout.addWidget(buttons)

    def _register_ui_sections(self):
        self._dynamic_menu_actions = {
            "file_menu": [],
            "edit_menu": [],
            "view_menu": [],
            "export_menu": [],
        }
        self.settings.register_ui_section("main", self._add_main_tab_item,
                                          self._clear_main_tab_items)
        self.settings.register_ui_section("main_window", self._add_main_window_item,
                                          self._clear_main_window_items)
        self.settings.register_ui_section("preferences_general",
                                          self._add_general_preference_item,
                                          self._clear_general_preference_items)
        self.settings.register_ui_section("file_menu", self._add_file_menu_item,
                                          lambda: self._clear_menu_items("file_menu"))
        self.settings.register_ui_section("edit_menu", self._add_edit_menu_item,
                                          lambda: self._clear_menu_items("edit_menu"))
        self.settings.register_ui_section("view_menu", self._add_view_menu_item,
                                          lambda: self._clear_menu_items("view_menu"))
        self.settings.register_ui_section("export_menu", self._add_export_menu_item,
                                          lambda: self._clear_menu_items("export_menu"))

    def _clear_main_tab_items(self):
        while self.main_tabs.count() > 1:
            self.main_tabs.removeTab(1)

    def _add_main_tab_item(self, item, name, **extra_args):
        if item is None:
            return
        if hasattr(item, "get_widget"):
            item = item.get_widget()
        self.main_tabs.addTab(item, name)

    def _clear_main_window_items(self):
        while self.main_window_extras.count():
            item = self.main_window_extras.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

    def _add_main_window_item(self, item, name, **extra_args):
        if item is None:
            return
        if hasattr(item, "get_widget"):
            item = item.get_widget()
        self.main_window_extras.addWidget(item)

    def _clear_general_preference_items(self):
        while self.preferences_tabs.count():
            self.preferences_tabs.removeTab(0)

    def _add_general_preference_item(self, item, name, **extra_args):
        if item is None:
            return
        if hasattr(item, "get_widget"):
            item = item.get_widget()
        self.preferences_tabs.addTab(item, name)

    def _add_menu_item(self, menu_key, menu, item, name, **extra_args):
        if item is None:
            item = menu.addSeparator()
        elif isinstance(item, QtGui.QAction):
            menu.addAction(item)
        else:
            action = QtGui.QAction(name, self.window)
            if callable(item):
                action.triggered.connect(item)
            menu.addAction(action)
            item = action
        self._dynamic_menu_actions[menu_key].append(item)

    def _clear_menu_items(self, menu_key):
        menus = {
            "file_menu": self.file_menu,
            "edit_menu": self.edit_menu,
            "view_menu": self.view_menu,
            "export_menu": self.file_menu,
        }
        menu = menus[menu_key]
        while self._dynamic_menu_actions[menu_key]:
            action = self._dynamic_menu_actions[menu_key].pop()
            menu.removeAction(action)

    def _add_file_menu_item(self, item, name, **extra_args):
        self._add_menu_item("file_menu", self.file_menu, item, name, **extra_args)

    def _add_edit_menu_item(self, item, name, **extra_args):
        self._add_menu_item("edit_menu", self.edit_menu, item, name, **extra_args)

    def _add_view_menu_item(self, item, name, **extra_args):
        self._add_menu_item("view_menu", self.view_menu, item, name, **extra_args)

    def _add_export_menu_item(self, item, name, **extra_args):
        self._add_menu_item("export_menu", self.file_menu, item, name, **extra_args)

    def get_question_response(self, question, default_response, allow_memorize=False):
        dialog = QtWidgets.QMessageBox(self.window)
        dialog.setWindowTitle("PyCAM")
        dialog.setText(question)
        dialog.setIcon(QtWidgets.QMessageBox.Icon.Question)
        dialog.setStandardButtons(
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
        dialog.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Yes
                                if default_response
                                else QtWidgets.QMessageBox.StandardButton.No)
        memorize_choice = None
        if allow_memorize:
            memorize_choice = QtWidgets.QCheckBox("Do not ask again")
            dialog.setCheckBox(memorize_choice)
        response = dialog.exec()
        return QuestionResponse(
            response == QtWidgets.QMessageBox.StandardButton.Yes,
            memorize_choice.isChecked() if memorize_choice is not None else False)

    def show_help(self, widget=None, page="Main_Page"):
        if not page.startswith("http"):
            url = DOC_BASE_URL % page
        else:
            url = page
        webbrowser.open(url)

    def toggle_about_window(self, widget=None, state=True):
        QtWidgets.QMessageBox.about(
            self.window,
            "About PyCAM",
            "PyCAM %s\n\nPySide6 backend scaffold." % VERSION)
        return True

    def toggle_preferences_window(self, widget=None, state=True):
        self.preferences_dialog.show()
        self.preferences_dialog.raise_()
        return True

    def get_filename(self, title="", mode_load=True, type_filter=None, parent=None,
                     filename_templates=None, filename_extension=None, extra_widget=None):
        parent = parent or self.window
        dirname = self.last_dirname or os.getcwd()
        if type_filter:
            name_filter = _get_qt_name_filter(type_filter)
        else:
            name_filter = "All files (*)"
        if mode_load:
            filename, _selected_filter = QtWidgets.QFileDialog.getOpenFileName(
                parent, title, dirname, name_filter)
        else:
            filename, _selected_filter = QtWidgets.QFileDialog.getSaveFileName(
                parent, title, dirname, name_filter)
        if filename and (not mode_load) and filename_extension:
            base, ext = os.path.splitext(filename)
            if not ext:
                filename = "%s.%s" % (base, filename_extension.lstrip("."))
        return filename or None

    def load_model_file(self, widget=None, filename=None, store_filename=True):
        if callable(filename):
            filename = filename()
        if not filename:
            filename = self.get_filename("Loading model ...", mode_load=True,
                                         type_filter=FILTER_MODEL)
        if not filename:
            return False
        self.add_to_recent_file_list(filename)
        models = self.settings.get("models")
        if models is None:
            self.status_label.setText(
                "Model selected, but the Qt model plugin has not been ported yet: %s" % filename)
            log.warning("Model loading is waiting for the Qt model plugin: %s", filename)
            return False
        name_suggestion = os.path.splitext(os.path.basename(filename))[0]
        self.status_label.setText("Loading model: %s" % filename)
        self.app.processEvents()
        try:
            detected_filetype = pycam.Importers.detect_file_type(filename)
            if not detected_filetype:
                raise PycamBaseException("Unsupported model file type: %s" % filename)
            with ProgressContext("Loading model: %s" % os.path.basename(filename)) as progress:
                importer_args = {"callback": progress.update}
                if detected_filetype.extension == "stl":
                    importer_args["use_kdtree"] = False
                model = detected_filetype.importer(detected_filetype.uri, **importer_args)
            cache_source_model(SourceType.FILE, filename, model)
            model_params = {"source": {"type": "file", "location": filename}}
            models.add_model(model_params, name=name_suggestion)
        except PycamBaseException as exc:
            message = "Failed to load model: %s" % filename
            self.status_label.setText(message)
            log.warning("%s: %s", message, exc)
            QtWidgets.QMessageBox.warning(self.window, "Load Model", "%s\n\n%s" % (message, exc))
            return False
        self.status_label.setText("Loaded model: %s" % filename)
        return True

    def add_to_recent_file_list(self, filename):
        if not filename:
            return
        uri = pycam.Utils.URIHandler(filename)
        if uri.exists() and uri.is_local():
            self.last_dirname = os.path.dirname(uri.get_local_path())

    def _update_undo_action(self):
        history = self.settings.get("history")
        is_enabled = (history.get_undo_steps_count() > 0) if history else False
        self.undo_action.setEnabled(is_enabled)

    def _disable_gui(self):
        self.window.menuBar().setEnabled(False)
        self.main_tabs.setEnabled(False)

    def _enable_gui(self):
        self.window.menuBar().setEnabled(True)
        self.main_tabs.setEnabled(True)

    def run_forever(self):
        self._mainloop_is_running = True
        self.mainloop.run()
        self._mainloop_is_running = False
        if not self._is_stopping:
            self.settings.emit_event("mainloop-stop")

    def stop(self):
        if self._is_stopping:
            return
        self._is_stopping = True
        for name, target in self._event_handlers:
            self.settings.unregister_event(name, target)
        self.window.hide()
        if self._mainloop_is_running:
            self.mainloop.stop()

    def destroy(self, widget=None, data=None):
        self.settings.emit_event("mainloop-stop")

    def _close_event(self, event):
        self.destroy()
        event.ignore()
