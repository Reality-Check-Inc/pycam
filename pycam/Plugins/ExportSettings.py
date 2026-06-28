"""
Copyright 2017 Lars Kruse <devel@sumpfralle.de>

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
import contextlib
import pycam.Plugins
import pycam.workspace.data_models
from pycam.workspace.data_models import ToolpathFilter

class ExportSettings(pycam.Plugins.ListPluginBase):
    DEPENDS = ['Toolpaths', 'ParameterGroupManager']
    CATEGORIES = ['Toolpath', 'Export']
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.ExportSettings

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            from pycam.Gui.ControlsQt import InputChoice, ParameterSection
            self.list_box = self._qtwidgets.QWidget()
            layout = self._qtwidgets.QVBoxLayout(self.list_box)
            layout.setContentsMargins(8, 8, 8, 8)
            splitter = self._qtwidgets.QSplitter()
            layout.addWidget(splitter)
            left_panel = self._qtwidgets.QWidget()
            left_layout = self._qtwidgets.QVBoxLayout(left_panel)
            left_layout.setContentsMargins(0, 0, 0, 0)
            self._modelview = self._qtwidgets.QTableWidget()
            self._modelview.setColumnCount(1)
            self._modelview.setHorizontalHeaderLabels(('Name',))
            self._modelview.horizontalHeader().setStretchLastSection(True)
            self._modelview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
            self._modelview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.SingleSelection)
            self._modelview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
            left_layout.addWidget(self._modelview)
            button_row = self._qtwidgets.QHBoxLayout()
            left_layout.addLayout(button_row)
            self._new_button = self._qtwidgets.QPushButton('New')
            button_row.addWidget(self._new_button)
            self._qt_buttons = {}
            for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete'), (self.ACTION_CLEAR, 'Delete All')):
                button = self._qtwidgets.QPushButton(label)
                button_row.addWidget(button)
                self._qt_buttons[action] = button
            button_row.addStretch(1)
            splitter.addWidget(left_panel)
            self.item_details_container = self._qtwidgets.QTabWidget()
            splitter.addWidget(self.item_details_container)
            self.core.register_ui('main', 'Export Settings', self.list_box, weight=50)
            self.set_qt_modelview(self._modelview)
            self.register_model_update(lambda: self.core.emit_event('export-settings-list-changed'))
            for action, button in self._qt_buttons.items():
                self.register_qt_list_action_button(action, button)
            self._new_button.clicked.connect(self._export_setting_new)
            self._modelview.itemSelectionChanged.connect(lambda: self.core.emit_event('export-settings-selection-changed'))
            self._modelview.itemChanged.connect(self._qt_item_changed)
            self._profile_selector = InputChoice([], change_handler=lambda widget=None: self.core.emit_event('export-settings-control-changed'))
            self._gcode_general_widget = ParameterSection()
            self.core.register_ui_section('export_settings_handling', self._add_qt_export_settings_widget, self._clear_qt_export_settings_widgets)
            self.core.register_ui_section('gcode_preferences', lambda item, name: self.core.register_ui('export_settings_handling', name, item), lambda: self.core.clear_ui_section('export_settings_handling'))
            self.core.register_ui_section('gcode_general_parameters', self._gcode_general_widget.add_widget, self._gcode_general_widget.clear_widgets)
            self.core.register_ui('gcode_preferences', 'General', self._gcode_general_widget.get_widget())
            self.core.register_ui('gcode_general_parameters', 'GCode Profile', self._profile_selector.get_widget())
            self.core.get('register_parameter_group')('toolpath_profile', changed_set_event='toolpath-profiles-selection-changed', changed_set_list_event='toolpath-profiles-list-changed', get_related_parameter_names=self._get_selected_profile_parameter_names)
            self._event_handlers = (('toolpath-profiles-list-changed', self._update_profiles), ('export-settings-selection-changed', self._transfer_settings_to_controls), ('export-settings-selection-changed', 'visual-item-updated'), ('export-settings-changed', self._transfer_settings_to_controls), ('export-settings-changed', self.force_qt_modelview_refresh), ('export-settings-changed', 'visual-item-updated'), ('export-settings-list-changed', self.force_qt_modelview_refresh), ('export-settings-list-changed', 'visual-item-updated'), ('export-settings-control-changed', self._transfer_controls_to_settings))
            self.register_event_handlers(self._event_handlers)
            self._transfer_settings_to_controls()
        self.core.set('export_settings', self)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.get('unregister_parameter_group')('toolpath_profile')
            self.core.unregister_ui('gcode_general_parameters', self._profile_selector.get_widget())
            self.core.unregister_ui('gcode_preferences', self._gcode_general_widget.get_widget())
            self.core.unregister_ui('main', self.list_box)
            self.core.unregister_ui_section('gcode_general_parameters')
            self.core.unregister_ui_section('gcode_preferences')
            self.core.unregister_ui_section('export_settings_handling')
            self.unregister_collection_update_event()
        self.core.set('export_settings', None)

    def _add_qt_export_settings_widget(self, item, name, **extra_args):
        if hasattr(item, 'get_widget'):
            item = item.get_widget()
        if not isinstance(item, self._qtwidgets.QWidget):
            self.log.debug('Skipping non-Qt export settings widget: %s', item)
            return
        self.item_details_container.addTab(item, name)

    def _clear_qt_export_settings_widgets(self):
        while self.item_details_container.count():
            self.item_details_container.removeTab(0)

    def _qt_item_changed(self, table_item):
        if table_item.column() != 0:
            return
        settings = self.get_by_path(table_item.row())
        if settings and table_item.text():
            settings.set_application_value('name', table_item.text())

    def _export_setting_new(self, widget=None):
        try:
            from pycam.Flow.history import merge_history_and_block_events
        except ImportError:
            history_context = contextlib.nullcontext
        else:
            history_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            params = {'gcode': self.core.get('get_default_parameter_values')('toolpath_profile')}
            new_item = pycam.workspace.data_models.ExportSettings(None, data=params)
            new_item.set_application_value('name', self.get_non_conflicting_name('Settings #%d'))
        self.select(new_item)

    def _transfer_settings_to_controls(self, widget=None):
        """transfer the content of the currently selected setting item to the related widgets"""
        settings = self.get_selected()
        if settings is None:
            self.item_details_container.hide()
        else:
            with self.core.blocked_events({'export-settings-control-changed'}):
                gcode_settings = settings.get_settings_by_type('gcode')
                if not gcode_settings or ToolpathFilter.SAFETY_HEIGHT.value in gcode_settings:
                    profile = 'milling'
                else:
                    profile = 'laser'
                self.select_profile(profile)
                self.core.get('set_parameter_values')('toolpath_profile', gcode_settings)
                self.item_details_container.show()

    def _transfer_controls_to_settings(self):
        """the value of a control related to export settings was changed by by the user

        The changed value needs to be transferred to the currently selected export settings.
        """
        settings = self.get_selected()
        profile = self.get_selected_profile()
        if settings and profile:
            gcode_settings = settings.get_settings_by_type('gcode')
            for key, value in self.core.get('get_parameter_values')('toolpath_profile').items():
                gcode_settings[key] = value
            settings.set_settings_by_type('gcode', gcode_settings)

    def _update_profiles(self):
        selected = self.get_selected_profile()
        profiles = list(self.core.get('get_parameter_sets')('toolpath_profile').values())
        choices = []
        for profile in sorted(profiles, key=lambda item: item['weight']):
            choices.append((profile['label'], profile['name']))
        self._profile_selector.update_choices(choices)
        if selected:
            self.select_profile(selected)
        elif profiles:
            self.select_profile(None)
        else:
            pass

    def _get_selected_profile_parameter_names(self):
        profile = self.get_selected_profile()
        return set() if profile is None else set(profile['parameters'].keys())

    def get_selected_profile(self):
        all_profiles = self.core.get('get_parameter_sets')('toolpath_profile')
        current_name = self._profile_selector.get_value()
        return all_profiles.get(current_name, None)

    def select_profile(self, item=None):
        if isinstance(item, str):
            profile_name = item
        elif item is None:
            profile_name = None
        else:
            profile_name = item['name']
        self._profile_selector.set_value(profile_name)
