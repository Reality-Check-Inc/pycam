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
import os
import pycam.Plugins

class PluginSelector(pycam.Plugins.PluginBase):
    CATEGORIES = ['Plugins']
    COLUMN_NAME, COLUMN_DESCRIPTION, COLUMN_ENABLED, COLUMN_DEPENDS, COLUMN_DEPENDS_OK, COLUMN_SOURCE = range(6)

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.plugin_window.hide()
            self.unregister_qt_action('view_menu', self.toggle_action)
            self.core.unregister_event('plugin-list-changed', self._update_plugin_model)

    def _setup_qt(self):
        self.plugin_window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self.plugin_window.setWindowTitle('Plugins')
        self.plugin_window.resize(700, 450)
        layout = self._qtwidgets.QVBoxLayout(self.plugin_window)
        filter_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(filter_row)
        filter_row.addWidget(self._qtwidgets.QLabel('Status'))
        self.status_filter = self._qtwidgets.QComboBox()
        for label, value in (('All plugins', None), ('Enabled', 'enabled'), ('Disabled', 'disabled'), ('Missing dependencies', 'dep_missing'), ('Can be disabled', 'not_required')):
            self.status_filter.addItem(label, value)
        filter_row.addWidget(self.status_filter)
        filter_row.addWidget(self._qtwidgets.QLabel('Category'))
        self.category_filter = self._qtwidgets.QComboBox()
        filter_row.addWidget(self.category_filter)
        filter_row.addStretch(1)
        self.plugin_table = self._qtwidgets.QTableWidget()
        self.plugin_table.setColumnCount(5)
        self.plugin_table.setHorizontalHeaderLabels(('Enabled', 'Name', 'Category', 'Dependencies', 'Required'))
        self.plugin_table.horizontalHeader().setStretchLastSection(True)
        self.plugin_table.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.plugin_table)
        close_button = self._qtwidgets.QPushButton('Close')
        close_button.clicked.connect(lambda checked=False: self.toggle_plugin_window(value=False))
        button_row = self._qtwidgets.QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(close_button)
        layout.addLayout(button_row)
        self.toggle_action = self._qtgui.QAction('Plugins', self.core.get('main_window'))
        self.toggle_action.setCheckable(True)
        self.toggle_action.toggled.connect(lambda checked=False: self.toggle_plugin_window(value=checked))
        self.register_qt_action('view_menu', self.toggle_action, 'Plugins', 60)
        self.plugin_window.finished.connect(lambda result=0: self.toggle_plugin_window(value=False))
        self.status_filter.currentIndexChanged.connect(lambda index=0: self._update_plugin_model())
        self.category_filter.currentIndexChanged.connect(lambda index=0: self._update_plugin_model(rebuild_categories=False))
        self.plugin_table.itemChanged.connect(self._qt_plugin_item_changed)
        self.core.register_event('plugin-list-changed', self._update_plugin_model)
        self._update_plugin_model()

    def toggle_plugin_window(self, widget=None, value=None, action=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            checkbox_state = self.plugin_window.isVisible()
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
                self._update_plugin_model()
                self.plugin_window.show()
                self.plugin_window.raise_()
            else:
                self.plugin_window.hide()
            return True
        checkbox_state = toggle_plugin_button.get_active()
        if value is None:
            new_state = checkbox_state
        elif action is None:
            new_state = value
        else:
            new_state = action
        if new_state:
            self.plugin_window.show()
        else:
            self.plugin_window.hide()
        toggle_plugin_button.set_active(new_state)
        return True

    def _qt_plugin_item_changed(self, item):
        if item.column() != 0:
            return
        plugin_name = item.data(self._qtcore.Qt.ItemDataRole.UserRole)
        if not plugin_name:
            return
        manager = self.core.get('plugin-manager')
        enabled = manager.get_plugin_state(plugin_name)
        should_enable = item.checkState() == self._qtcore.Qt.CheckState.Checked
        if enabled == should_enable:
            return
        if should_enable:
            manager.enable_plugin(plugin_name)
        else:
            manager.disable_plugin(plugin_name)
        self._update_plugin_model()

    def _qt_filter_accepts(self, name):
        manager = self.core.get('plugin-manager')
        plugin = manager.get_plugin(name)
        category = self.category_filter.currentData()
        if category and category not in plugin.CATEGORIES:
            return False
        status = self.status_filter.currentData()
        if status is None:
            return True
        is_enabled = manager.get_plugin_state(name)
        missing = manager.get_plugin_missing_dependencies(name)
        is_required = manager.is_plugin_required(name)
        if status == 'enabled':
            return is_enabled
        if status == 'disabled':
            return not is_enabled
        if status == 'dep_missing':
            return bool(missing)
        if status == 'not_required':
            return is_enabled and (not is_required) and (name != 'PluginSelector')
        return True

    def _update_plugin_model_qt(self, rebuild_categories=True):
        manager = self.core.get('plugin-manager')
        names = sorted(manager.get_plugin_names())
        if rebuild_categories:
            selected_category = self.category_filter.currentData()
            categories = sorted({category for name in names for category in manager.get_plugin(name).CATEGORIES})
            self.category_filter.blockSignals(True)
            self.category_filter.clear()
            self.category_filter.addItem('All categories', None)
            for category in categories:
                self.category_filter.addItem(category, category)
            if selected_category in categories:
                self.category_filter.setCurrentIndex(categories.index(selected_category) + 1)
            self.category_filter.blockSignals(False)
        self.plugin_table.blockSignals(True)
        self.plugin_table.setRowCount(0)
        for name in names:
            if not self._qt_filter_accepts(name):
                continue
            plugin = manager.get_plugin(name)
            row = self.plugin_table.rowCount()
            self.plugin_table.insertRow(row)
            enabled_item = self._qtwidgets.QTableWidgetItem()
            enabled_item.setFlags(enabled_item.flags() | self._qtcore.Qt.ItemFlag.ItemIsUserCheckable)
            enabled_item.setCheckState(self._qtcore.Qt.CheckState.Checked if manager.get_plugin_state(name) else self._qtcore.Qt.CheckState.Unchecked)
            enabled_item.setData(self._qtcore.Qt.ItemDataRole.UserRole, name)
            if manager.is_plugin_required(name) or name == 'PluginSelector':
                enabled_item.setFlags(enabled_item.flags() & ~self._qtcore.Qt.ItemFlag.ItemIsEnabled)
            self.plugin_table.setItem(row, 0, enabled_item)
            values = (name, ', '.join(plugin.CATEGORIES), os.linesep.join(plugin.DEPENDS), 'yes' if manager.is_plugin_required(name) else '')
            for column, value in enumerate(values, 1):
                self.plugin_table.setItem(row, column, self._qtwidgets.QTableWidgetItem(value))
        self.plugin_table.blockSignals(False)

    def _filter_set_visible(self, model, m_iter, data):
        manager = self.core.get('plugin-manager')
        status_index = status_filter.get_active()
        if status_index > 0:
            status_name = status_filter.get_model()[status_index][1]
        cat_index = cat_filter.get_active()
        if cat_index > 0:
            cat_name = cat_filter.get_model()[cat_index][0]
        plugin_name = model.get_value(m_iter, 0)
        if not plugin_name:
            return False
        plugin = manager.get_plugin(plugin_name)
        if cat_index > 0 and cat_name not in plugin.CATEGORIES:
            return False
        elif status_index > 0:
            if status_name == 'enabled' and (not manager.get_plugin_state(plugin_name)):
                return False
            elif status_name == 'disabled' and manager.get_plugin_state(plugin_name):
                return False
            elif status_name == 'dep_missing' and (not manager.get_plugin_missing_dependencies(plugin_name)):
                return False
            elif status_name == 'dep_satisfied' and (manager.get_plugin_state(plugin_name) or manager.get_plugin_missing_dependencies(plugin_name)):
                return False
            elif status_name == 'not_required' and (not manager.get_plugin_state(plugin_name) or manager.is_plugin_required(plugin_name) or plugin_name == 'PluginSelector'):
                return False
        return True

    def _update_plugin_model(self, rebuild_categories=True):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._update_plugin_model_qt(rebuild_categories=rebuild_categories)
            return
        manager = self.core.get('plugin-manager')
        names = manager.get_plugin_names()
        model = self._treemodel
        model.clear()
        categories = {}
        for name in names:
            plugin = manager.get_plugin(name)
            for cat_name in plugin.CATEGORIES:
                categories[cat_name] = True
            enabled = manager.get_plugin_state(name)
            depends_missing = manager.get_plugin_missing_dependencies(name)
            is_required = manager.is_plugin_required(name)
            satisfied = not (bool(depends_missing) or is_required)
            if plugin == self:
                satisfied = False
            depends_markup = []
            for depend in plugin.DEPENDS:
                if depend in depends_missing:
                    depends_markup.append('<span foreground="red">%s</span>' % depend)
                else:
                    depends_markup.append(depend)
            model.append((name, 'Beschreibung', enabled, os.linesep.join(depends_markup), satisfied, 'Hint'))
        categories = list(categories.keys())
        categories.sort()
        categories.insert(0, 'All categories')
        if cat_index >= 0:
            cat_selection = model[cat_index][0]
        else:
            cat_selection = None
        model.clear()
        for cat_name in categories:
            model.append((cat_name,))
        if cat_selection in categories:
            cat_index = categories.index(cat_selection)
        else:
            cat_index = 0
        if status_selector.get_active() < 0:
            status_selector.set_active(0)

    def toggle_plugin_state(self, cell, path):
        plugin_name = filter_model[int(path)][self.COLUMN_NAME]
        manager = self.core.get('plugin-manager')
        enabled = manager.get_plugin_state(plugin_name)
        if enabled:
            manager.disable_plugin(plugin_name)
        else:
            manager.enable_plugin(plugin_name)
        self._update_plugin_model()
