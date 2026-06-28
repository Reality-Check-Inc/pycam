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
import csv
from io import StringIO
import pycam.Plugins
import pycam.Utils.log
_log = pycam.Utils.log.get_logger()

class MemoryAnalyzer(pycam.Plugins.PluginBase):
    DEPENDS = ['Clipboard']
    CATEGORIES = ['System']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.window.hide()
            self.unregister_qt_action('view_menu', self.toggle_action)

    def _setup_qt(self):
        self.toggle_action = self._qtgui.QAction('Memory Analyzer', self.core.get('main_window'))
        self.toggle_action.setCheckable(True)
        self.toggle_action.toggled.connect(lambda checked=False: self.toggle_window(value=checked))
        self.register_qt_action('view_menu', self.toggle_action, 'Memory Analyzer', 80)
        self.window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self.window.setWindowTitle('Memory Analyzer')
        self.window.resize(500, 400)
        layout = self._qtwidgets.QVBoxLayout(self.window)
        self.info_label = self._qtwidgets.QLabel()
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)
        self.model = self._qtwidgets.QTableWidget()
        self.model.setColumnCount(4)
        self.model.setHorizontalHeaderLabels(('Type', 'Count', 'Size (all) [kB]', 'Average size [B]'))
        self.model.horizontalHeader().setStretchLastSection(True)
        self.model.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.model)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        self.refresh_button = self._qtwidgets.QPushButton('Refresh')
        self.copy_button = self._qtwidgets.QPushButton('Copy')
        close_button = self._qtwidgets.QPushButton('Close')
        self.refresh_button.clicked.connect(self.refresh_memory_analyzer)
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        close_button.clicked.connect(lambda checked=False: self.toggle_window(value=False))
        button_row.addWidget(self.refresh_button)
        button_row.addWidget(self.copy_button)
        button_row.addStretch(1)
        button_row.addWidget(close_button)
        self.window.finished.connect(lambda result=0: self.toggle_window(value=False))
        self._window_position = None
        try:
            import guppy
        except ImportError:
            self._guppy = None
            self.info_label.setText('The optional guppy package is not installed.')
            self.model.hide()
            self.refresh_button.setEnabled(False)
            self.copy_button.setEnabled(False)
        else:
            self._guppy = guppy
            self.info_label.hide()

    def toggle_window(self, widget=None, value=None, action=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            checkbox_state = self.window.isVisible()
            if value is None:
                new_state = checkbox_state
            elif action is None:
                new_state = value
            else:
                new_state = action
            self.toggle_action.blockSignals(True)
            self.toggle_action.setChecked(bool(new_state))
            self.toggle_action.blockSignals(False)
            if new_state:
                self.refresh_memory_analyzer()
                self.window.show()
                self.window.raise_()
            else:
                self.window.hide()
            return True
        checkbox_state = self.toggle_action.get_active()
        if value is None:
            new_state = checkbox_state
        elif action is None:
            new_state = value
        else:
            new_state = action
        if new_state:
            if self._window_position:
                self.window.move(*self._window_position)
            self.refresh_memory_analyzer()
            self.window.show()
        else:
            self._window_position = self.window.get_position()
            self.window.hide()
        self.toggle_action.set_active(new_state)
        return True

    def refresh_memory_analyzer(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.model.setRowCount(0)
            if not self._guppy:
                return
            self.info_label.setText('Loading...')
            self.info_label.show()
            self.refresh_button.setEnabled(False)
            self.copy_button.setEnabled(False)
            self._qtcore.QTimer.singleShot(0, self._refresh_data_in_background)
            return
        self.model.clear()
        self._gobject.idle_add(self._refresh_data_in_background)

    def _refresh_data_in_background(self):
        if not self._guppy:
            return
        memory_state = self._guppy.hpy().heap()
        for row in memory_state.stat.get_rows():
            item = (row.name, row.count, row.size / 1024, row.size / row.count)
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                row_index = self.model.rowCount()
                self.model.insertRow(row_index)
                for column, value in enumerate(item):
                    self.model.setItem(row_index, column, self._qtwidgets.QTableWidgetItem(str(value)))
                continue
            self.model.append(item)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.refresh_button.setEnabled(True)
            self.copy_button.setEnabled(True)
            self.info_label.hide()
            return

    def copy_to_clipboard(self, widget=None):
        text_buffer = StringIO()
        writer = csv.writer(text_buffer)
        writer.writerow(('Type', 'Count', 'Size (all) [kB]', 'Average size [B]'))
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            for row in range(self.model.rowCount()):
                writer.writerow([self.model.item(row, column).text() if self.model.item(row, column) else '' for column in range(self.model.columnCount())])
        self.core.get('clipboard-set')(text_buffer.getvalue())
        text_buffer.close()
