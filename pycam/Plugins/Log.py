"""
Copyright 2011 Lars Kruse <devel@sumpfralle.de>

This file is part of PyCAM.

PyCAM is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

PyCAM is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with PyCAM.  If not, see <http://www.gnu.org/licenses/>.
"""
import datetime
import os
import re
import pycam.Plugins
import pycam.Utils

class Log(pycam.Plugins.PluginBase):
    DEPENDS = ['Clipboard']
    CATEGORIES = ['System']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.log_window.hide()
            self.unregister_qt_action('view_menu', self.log_action)
            self.core.unregister_ui('main_window', self.status_button)

    def _setup_qt(self):
        self.log_action = self._qtgui.QAction('Log Window', self.core.get('main_window'))
        self.log_action.setCheckable(True)
        self.log_action.setShortcut(self._qtgui.QKeySequence('Ctrl+L'))
        self.log_action.toggled.connect(lambda checked=False: self.toggle_log_window(value=checked))
        self.register_qt_action('view_menu', self.log_action, 'Log Window', 100)
        self.status_button = self._qtwidgets.QPushButton('Ready')
        self.status_button.clicked.connect(lambda checked=False: self.toggle_log_window(value=True))
        self.core.register_ui('main_window', 'Status', self.status_button, 100)
        self.log_window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self.log_window.setWindowTitle('PyCAM Log')
        self.log_window.resize(500, 400)
        layout = self._qtwidgets.QVBoxLayout(self.log_window)
        self.log_model = self._qtwidgets.QTableWidget()
        self.log_model.setColumnCount(3)
        self.log_model.setHorizontalHeaderLabels(('Time', 'Level', 'Message'))
        self.log_model.horizontalHeader().setStretchLastSection(True)
        self.log_model.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.log_model)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        copy_button = self._qtwidgets.QPushButton('Copy')
        clear_button = self._qtwidgets.QPushButton('Clear')
        close_button = self._qtwidgets.QPushButton('Close')
        copy_button.clicked.connect(self.copy_log_to_clipboard)
        clear_button.clicked.connect(self.clear_log_window)
        close_button.clicked.connect(lambda checked=False: self.toggle_log_window(value=False))
        button_row.addWidget(copy_button)
        button_row.addWidget(clear_button)
        button_row.addStretch(1)
        button_row.addWidget(close_button)
        self.log_window.finished.connect(lambda result=0: self.toggle_log_window(value=False))
        self._log_window_position = None
        pycam.Utils.log.add_hook(self.add_log_message)

    def add_log_message(self, title, message, record=None):
        created = record.created if record is not None else datetime.datetime.now().timestamp()
        timestamp = datetime.datetime.fromtimestamp(created).strftime('%H:%M')
        message = ' '.join(message.splitlines())
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            row = self.log_model.rowCount()
            self.log_model.insertRow(row)
            for column, value in enumerate((timestamp, title, message)):
                self.log_model.setItem(row, column, self._qtwidgets.QTableWidgetItem(value))
            self.status_button.setText(message or title)
            if record and record.levelno > 20:
                self.status_button.setStyleSheet('font-weight: bold;')
            return
        self.log_model.append((timestamp, title, message))

    def copy_log_to_clipboard(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            content = []
            for row in range(self.log_model.rowCount()):
                columns = []
                for column in range(self.log_model.columnCount()):
                    item = self.log_model.item(row, column)
                    columns.append(item.text() if item else '')
                content.append(' '.join(columns))
            self.core.get('clipboard-set')(os.linesep.join(content))
            self.status_button.setStyleSheet('')
            return

        def copy_row(model, path, it, content):
            columns = []
            for column in range(model.get_n_columns()):
                columns.append(model.get_value(it, column))
            content.append(' '.join(columns))
        content = []
        self.log_model.foreach(copy_row, content)
        self.core.get('clipboard-set')(os.linesep.join(content))

    def clear_log_window(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.log_model.setRowCount(0)
            self.status_button.setText('Ready')
            self.status_button.setStyleSheet('')
            return
        self.log_model.clear()

    def toggle_log_window(self, widget=None, value=None, action=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            current_state = self.log_window.isVisible()
            if value is None:
                new_state = not current_state
            elif action is None:
                new_state = value
            else:
                new_state = action
            self.log_action.blockSignals(True)
            self.log_action.setChecked(bool(new_state))
            self.log_action.blockSignals(False)
            if new_state:
                self.log_window.show()
                self.log_window.raise_()
            else:
                self.log_window.hide()
            self.status_button.setStyleSheet('')
            return True
        checkbox_state = toggle_log_checkbox.get_active()
        if value is None:
            new_state = checkbox_state
        elif action is None:
            new_state = value
        else:
            new_state = action
        if new_state:
            if self._log_window_position:
                self.log_window.move(*self._log_window_position)
            self.log_window.show()
        else:
            self._log_window_position = self.log_window.get_position()
            self.log_window.hide()
        toggle_log_checkbox.set_active(new_state)
        return True
