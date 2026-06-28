"""
Copyright 2012 Lars Kruse <devel@sumpfralle.de>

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
import code
from io import StringIO
import os
import sys
import pycam.Plugins

class Console(pycam.Plugins.PluginBase):
    DEPENDS = ['Clipboard']
    CATEGORIES = ['System']
    PROMPT_PS1 = '>>> '
    PROMPT_PS2 = '... '

    def setup(self):
        self._history = []
        self._history_position = None
        self._setup_qt()
        return True

    def teardown(self):
        self._set_window_visibility(value=False)
        sys.stdout = self._original_stdout
        sys.stdin = self._original_stdin
        self.unregister_qt_action('view_menu', self.console_action)

    def _setup_qt(self):
        console_plugin = self

        class CommandInput(self._qtwidgets.QLineEdit):

            def keyPressEvent(qt_self, event):
                if event.key() in (console_plugin._qtcore.Qt.Key.Key_Up, console_plugin._qtcore.Qt.Key.Key_Down):
                    if console_plugin._scroll_history_qt(event.key()):
                        return
                super().keyPressEvent(event)
        self._console = code.InteractiveConsole(locals=self.core.get_namespace(), filename='PyCAM')
        self._original_stdout = sys.stdout
        self._original_stdin = sys.stdin
        sys.stdout = StringIO()
        sys.stdin = StringIO()
        sys.stdin.fileno = lambda: -1
        self._window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self._window.setWindowTitle('PyCAM Console')
        self._window.resize(600, 420)
        layout = self._qtwidgets.QVBoxLayout(self._window)
        self._console_view = self._qtwidgets.QTextEdit()
        self._console_view.setReadOnly(True)
        layout.addWidget(self._console_view)
        input_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(input_row)
        self._command_input = CommandInput()
        execute_button = self._qtwidgets.QPushButton('Execute')
        input_row.addWidget(self._command_input, 1)
        input_row.addWidget(execute_button)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        copy_button = self._qtwidgets.QPushButton('Copy')
        wipe_button = self._qtwidgets.QPushButton('Clear')
        close_button = self._qtwidgets.QPushButton('Close')
        button_row.addWidget(copy_button)
        button_row.addWidget(wipe_button)
        button_row.addStretch(1)
        button_row.addWidget(close_button)
        execute_button.clicked.connect(self._execute_command)
        self._command_input.returnPressed.connect(self._execute_command)
        copy_button.clicked.connect(self._copy_to_clipboard)
        wipe_button.clicked.connect(self._clear_console)
        close_button.clicked.connect(lambda checked=False: self._set_window_visibility(value=False))
        self._window.finished.connect(lambda result=0: self._set_window_visibility(value=False))
        self.console_action = self._qtgui.QAction('Console', self.core.get('main_window'))
        self.console_action.setCheckable(True)
        self.console_action.toggled.connect(lambda checked=False: self._set_window_visibility(value=checked))
        self.register_qt_action('view_menu', self.console_action, 'Console', 90)

        def console_write(data):
            self._console_view.moveCursor(self._qtgui.QTextCursor.MoveOperation.End)
            self._console_view.insertPlainText(data)
            self._console_view.moveCursor(self._qtgui.QTextCursor.MoveOperation.End)
        self._console.write = console_write
        self._window_position = None
        self._clear_console()

    def _clear_console(self, widget=None):
        self._console_view.clear()
        self._console.write(self.PROMPT_PS1)

    def _execute_command(self, widget=None):
        input_control = self._command_input
        text = input_control.text()
        set_text = input_control.setText
        if not text:
            return
        set_text('')
        self._console.write(text + os.linesep)
        if not self._console.push(text):
            sys.stdout.seek(0)
            for line in sys.stdout.readlines():
                self._console.write(line)
            sys.stdout.truncate(0)
            self._console.write(self.PROMPT_PS1)
        else:
            self._console.write(self.PROMPT_PS2)
        if not self._history or text != self._history[-1]:
            self._history.append(text)
        self._history_position = None

    def _copy_to_clipboard(self, widget=None):
        self.core.get('clipboard-set')(self._console_view.toPlainText())

    def _set_window_visibility(self, widget=None, value=None, action=None):
        checkbox_state = self._window.isVisible()
        if value is None:
            new_state = checkbox_state
        elif action is None:
            new_state = value
        else:
            new_state = action
        self.console_action.blockSignals(True)
        self.console_action.setChecked(bool(new_state))
        self.console_action.blockSignals(False)
        if new_state:
            self._window.show()
            self._window.raise_()
            self._command_input.setFocus()
        else:
            self._window.hide()
        return True

    def _scroll_history_qt(self, key):
        input_control = self._command_input
        if key == self._qtcore.Qt.Key.Key_Up:
            if self._history_position is None:
                self._history_lastline_backup = input_control.text()
                self._history_position = len(self._history) - 1
            elif self._history_position > 0:
                self._history_position -= 1
            else:
                return True
        elif key == self._qtcore.Qt.Key.Key_Down:
            if self._history_position is None:
                return True
            self._history_position += 1
        else:
            return False
        if self._history_position >= len(self._history):
            input_control.setText(self._history_lastline_backup)
            self._history_position = None
        else:
            input_control.setText(self._history[self._history_position])
        input_control.setCursorPosition(len(input_control.text()))
        input_control.setFocus()
        return True
