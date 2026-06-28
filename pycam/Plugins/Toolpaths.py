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
import pycam.Plugins
import pycam.Toolpath
import pycam.workspace.data_models

class Toolpaths(pycam.Plugins.ListPluginBase):
    CATEGORIES = ['Toolpath']
    ICONS = {'visible': 'visible.svg', 'hidden': 'visible_off.svg'}
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.Toolpath

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.core.set('toolpaths', self)
        self.core.register_namespace('toolpaths', pycam.Plugins.get_filter(self))
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui_section('toolpath_handling')
            self.core.unregister_ui('main', self.tp_box)
        self.unregister_collection_update_event()
        self.core.unregister_namespace('toolpaths')
        self.core.set('toolpaths', None)

    def _setup_qt(self):
        self.tp_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.tp_box)
        layout.setContentsMargins(8, 8, 8, 8)
        self._modelview = self._qtwidgets.QTableWidget()
        self._modelview.setColumnCount(3)
        self._modelview.setHorizontalHeaderLabels(('Visible', 'Name', 'Machine Time'))
        self._modelview.horizontalHeader().setStretchLastSection(True)
        self._modelview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._modelview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.MultiSelection)
        self._modelview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        layout.addWidget(self._modelview)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        self._qt_buttons = {}
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete'), (self.ACTION_CLEAR, 'Delete All')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        self._toolpath_handling_tabs = self._qtwidgets.QTabWidget()
        layout.addWidget(self._toolpath_handling_tabs)
        self.core.register_ui('main', 'Toolpaths', self.tp_box, weight=50)
        self.set_qt_modelview(self._modelview)
        self.register_model_update(lambda: self.core.emit_event('toolpath-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._modelview.itemSelectionChanged.connect(lambda: self.core.emit_event('toolpath-selection-changed'))
        self._modelview.itemDoubleClicked.connect(self._qt_item_double_clicked)
        self._modelview.itemChanged.connect(self._qt_item_changed)
        self.core.register_ui_section('toolpath_handling', self._add_qt_toolpath_handling_item, self._clear_qt_toolpath_handling_items)
        self._event_handlers = (('toolpath-list-changed', self._update_toolpath_tab_visibility), ('toolpath-list-changed', self.force_qt_modelview_refresh))
        self.register_event_handlers(self._event_handlers)
        self._update_toolpath_tab_visibility()
        self.core.emit_event('toolpath-list-changed')

    def _add_qt_toolpath_handling_item(self, item, name, **extra_args):
        self._toolpath_handling_tabs.addTab(item, name)

    def _clear_qt_toolpath_handling_items(self):
        while self._toolpath_handling_tabs.count():
            self._toolpath_handling_tabs.removeTab(0)

    def _update_toolpath_tab_visibility(self):
        has_toolpaths = len(self.get_all()) > 0
        self.tp_box.setVisible(has_toolpaths)

    def _get_machine_time_string(self, toolpath):

        def get_time_string(minutes):
            if minutes > 180:
                return '%d hours' % int(round(minutes / 60))
            elif minutes > 3:
                return '%d minutes' % int(round(minutes))
            else:
                return '%d seconds' % int(round(minutes * 60))
        path = toolpath.get_toolpath()
        if path:
            return get_time_string(path.get_machine_time())
        return 'empty'

    def _get_qt_row_values(self, item):
        visible = 'yes' if item.get_application_value('visible', True) else 'no'
        name = item.get_application_value('name', 'No Name')
        return (visible, name, self._get_machine_time_string(item))

    def _qt_item_double_clicked(self, table_item):
        if table_item.column() != 0:
            return
        toolpath = self.get_by_path(table_item.row())
        if toolpath:
            toolpath.set_application_value('visible', not toolpath.get_application_value('visible', True))
            self.core.emit_event('toolpath-changed')
            self.core.emit_event('visual-item-updated')
            self._update_model()

    def _qt_item_changed(self, table_item):
        if table_item.column() != 1:
            return
        toolpath = self.get_by_path(table_item.row())
        if toolpath and table_item.text():
            toolpath.set_application_value('name', table_item.text())
            self.core.emit_event('toolpath-changed')

    def _render_machine_time(self, column, cell, model, m_iter, data):
        toolpath = self.get_by_path(model.get_path(m_iter))
        cell.set_property('text', self._get_machine_time_string(toolpath))
