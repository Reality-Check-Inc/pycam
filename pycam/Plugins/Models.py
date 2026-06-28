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
import copy
import contextlib
import random
import pycam.Plugins
import pycam.workspace.data_models

class Models(pycam.Plugins.ListPluginBase):
    CATEGORIES = ['Model']
    ICONS = {'visible': 'visible.svg', 'hidden': 'visible_off.svg'}
    FALLBACK_COLOR = {'red': 0.5, 'green': 0.5, 'blue': 1.0, 'alpha': 1.0}
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.Model

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.core.set('models', self)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui_section('model_handling')
            self.core.unregister_ui('main', self.model_frame)
        self.clear_state_items()
        self.unregister_collection_update_event()
        self.core.set('models', None)
        self.clear()
        return True

    def _setup_qt(self):
        self.model_frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.model_frame)
        layout.setContentsMargins(8, 8, 8, 8)
        self._modelview = self._qtwidgets.QTableWidget()
        self._modelview.setColumnCount(2)
        self._modelview.setHorizontalHeaderLabels(('Visible', 'Name'))
        self._modelview.horizontalHeader().setStretchLastSection(True)
        self._modelview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._modelview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.MultiSelection)
        self._modelview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        layout.addWidget(self._modelview)
        self._model_handling_tabs = self._qtwidgets.QTabWidget()
        layout.addWidget(self._model_handling_tabs)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        self._qt_buttons = {}
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete'), (self.ACTION_CLEAR, 'Delete All')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        self.core.register_ui('main', 'Models', self.model_frame, weight=-50)
        self.core.register_ui_section('model_handling', self._add_qt_model_handling_item, self._clear_qt_model_handling_items)
        self.set_qt_modelview(self._modelview)
        self.register_model_update(lambda: self.core.emit_event('model-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._modelview.itemSelectionChanged.connect(lambda: self.core.emit_event('model-selection-changed'))
        self._modelview.itemDoubleClicked.connect(self._qt_item_double_clicked)
        self._modelview.itemChanged.connect(self._qt_item_changed)
        self._event_handlers = (('model-list-changed', self.force_qt_modelview_refresh),)
        self.register_event_handlers(self._event_handlers)
        self.core.emit_event('model-list-changed')

    def _add_qt_model_handling_item(self, item, name, **extra_args):
        if hasattr(item, 'get_widget'):
            item = item.get_widget()
        if isinstance(item, self._qtwidgets.QWidget):
            self._model_handling_tabs.addTab(item, name)

    def _clear_qt_model_handling_items(self):
        while self._model_handling_tabs.count():
            self._model_handling_tabs.removeTab(0)

    def _get_qt_row_values(self, item):
        visible = 'yes' if item.get_application_value('visible', True) else 'no'
        name = item.get_application_value('name', 'No Name')
        return (visible, name)

    def _qt_item_double_clicked(self, table_item):
        if table_item.column() != 0:
            return
        model = self.get_by_path(table_item.row())
        if model:
            model.set_application_value('visible', not model.get_application_value('visible'))
            self.core.emit_event('visual-item-updated')
            self._update_model()

    def _qt_item_changed(self, table_item):
        if table_item.column() != 1:
            return
        model = self.get_by_path(table_item.row())
        if model and table_item.text():
            model.set_application_value('name', table_item.text())

    def _get_or_create_model_application_color(self, model):
        color = model.get_application_value('color')
        if color is None:
            color = {'red': random.random(), 'green': random.random(), 'blue': random.random(), 'alpha': 0.8}
            model.set_application_value('color', color)
        return color

    def add_model(self, model_params, name=None, color=None, name_template='Model #%d'):
        """

        @param model_params: a dictionary describing the model, e.g.:
            {"source": {"type": "object", "data": FOO}}
        """
        self.log.info('Adding new model: %s', name)
        if not color:
            color = self.core.get('color_model')
        if not color:
            color = self.FALLBACK_COLOR.copy()
        if name is None:
            name = self.get_non_conflicting_name(name_template)
        try:
            from pycam.Flow.history import merge_history_and_block_events, rollback_history_on_failure
        except ImportError:
            history_context = contextlib.nullcontext
            event_context = contextlib.nullcontext
        else:
            history_context = lambda: rollback_history_on_failure(self.core)
            event_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            with event_context():
                new_model = pycam.workspace.data_models.Model(None, copy.deepcopy(model_params))
                new_model.set_application_value('name', name)
                new_model.set_application_value('color', color)
                new_model.set_application_value('visible', True)
