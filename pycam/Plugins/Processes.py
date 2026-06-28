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
import contextlib
import pycam.Plugins
import pycam.workspace.data_models

class Processes(pycam.Plugins.ListPluginBase):
    DEPENDS = ['ParameterGroupManager']
    CATEGORIES = ['Process']
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.Process

    def setup(self):
        self.core.set('processes', self)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.register_state_item('processes', self)
        self.core.register_namespace('processes', pycam.Plugins.get_filter(self))
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('main', self.process_frame)
            self.core.unregister_ui_section('process_path_parameters')
            self.core.unregister_ui('process_parameters', self.parameter_widget.get_widget())
            self.core.unregister_ui_section('process_parameters')
            self.core.get('unregister_parameter_group')('process')
        self.clear_state_items()
        self.unregister_collection_update_event()
        self.core.unregister_namespace('processes')
        self.core.set('processes', None)
        self.clear()
        return True

    def _setup_qt(self):
        from pycam.Gui import ControlsQt
        self.process_frame = self._qtwidgets.QWidget()
        outer_layout = self._qtwidgets.QHBoxLayout(self.process_frame)
        outer_layout.setContentsMargins(8, 8, 8, 8)
        left_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(left_layout, 2)
        self._modelview = self._qtwidgets.QTableWidget()
        self._modelview.setColumnCount(2)
        self._modelview.setHorizontalHeaderLabels(('Name', 'Description'))
        self._modelview.horizontalHeader().setStretchLastSection(True)
        self._modelview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._modelview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._modelview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        left_layout.addWidget(self._modelview)
        button_row = self._qtwidgets.QHBoxLayout()
        left_layout.addLayout(button_row)
        self._process_new_button = self._qtwidgets.QPushButton('New')
        self._process_new_button.clicked.connect(lambda checked=False: self._process_new(strategy=self._get_selected_strategy_name() or 'slice'))
        button_row.addWidget(self._process_new_button)
        self._qt_buttons = {}
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        right_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(right_layout, 1)
        self._strategy_selector_box = self._qtwidgets.QWidget()
        strategy_layout = self._qtwidgets.QFormLayout(self._strategy_selector_box)
        strategy_layout.setContentsMargins(0, 0, 0, 0)
        self._strategy_selector = self._qtwidgets.QComboBox()
        self._strategy_selector.currentIndexChanged.connect(lambda index: self.core.emit_event('process-control-changed'))
        strategy_layout.addRow('Strategy:', self._strategy_selector)
        right_layout.addWidget(self._strategy_selector_box)
        self._parameter_container = self._qtwidgets.QWidget()
        self._parameter_layout = self._qtwidgets.QVBoxLayout(self._parameter_container)
        self._parameter_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self._parameter_container)
        right_layout.addStretch(1)
        self.core.register_ui('main', 'Processes', self.process_frame, weight=20)
        self.set_qt_modelview(self._modelview)
        self.register_model_update(lambda: self.core.emit_event('process-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._modelview.itemSelectionChanged.connect(lambda: self.core.emit_event('process-selection-changed'))
        self._modelview.itemChanged.connect(self._qt_item_changed)
        self.core.register_ui_section('process_parameters', self._add_qt_parameter_widget, self._clear_qt_parameter_widgets)
        self.core.get('register_parameter_group')('process', changed_set_event='process-strategy-changed', changed_set_list_event='process-strategy-list-changed', get_related_parameter_names=self._get_selected_strategy_parameter_names)
        self.parameter_widget = ControlsQt.ParameterSection()
        self.core.register_ui_section('process_path_parameters', self.parameter_widget.add_widget, self.parameter_widget.clear_widgets)
        self.core.register_ui('process_parameters', 'Path parameters', self.parameter_widget.get_widget(), weight=10)
        self._event_handlers = (('process-strategy-list-changed', self._update_strategy_widgets), ('process-selection-changed', self._update_process_widgets), ('process-changed', self._update_process_widgets), ('process-changed', self.force_qt_modelview_refresh), ('process-list-changed', self.force_qt_modelview_refresh), ('process-control-changed', self._transfer_controls_to_process))
        self.register_event_handlers(self._event_handlers)
        self.select_strategy(None)
        self._update_strategy_widgets()
        self._update_process_widgets()

    def _clear_qt_parameter_widgets(self):
        while self._parameter_layout.count():
            item = self._parameter_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

    def _add_qt_parameter_widget(self, item, name, **extra_args):
        label = self._qtwidgets.QLabel(name)
        label.setStyleSheet('font-weight: bold;')
        self._parameter_layout.addWidget(label)
        self._parameter_layout.addWidget(item)

    def _get_qt_row_values(self, item):
        return (item.get_application_value('name', 'No Name'), 'TODO')

    def _qt_item_changed(self, table_item):
        if table_item.column() != 0:
            return
        process = self.get_by_path(table_item.row())
        if process and table_item.text():
            process.set_application_value('name', table_item.text())

    def _render_process_description(self, column, cell, model, m_iter, data):
        text = 'TODO'
        cell.set_property('text', text)

    def _update_strategy_widgets(self):
        strategies = list(self.core.get('get_parameter_sets')('process').values())
        strategies.sort(key=lambda item: item['weight'])
        removal = []
        strat_names = [strategy['name'] for strategy in strategies]
        for index, process in enumerate(self.get_all()):
            if not process.get_value('strategy').value in strat_names:
                removal.append(index)
        removal.reverse()
        collection = self.get_collection()
        for index in removal:
            del collection[index]
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            selected = self._get_selected_strategy_name()
            self._strategy_selector.blockSignals(True)
            self._strategy_selector.clear()
            for strategy in strategies:
                self._strategy_selector.addItem(strategy['label'], strategy['name'])
            self._strategy_selector.blockSignals(False)
            if selected:
                self.select_strategy(selected)
            self._process_new_button.setEnabled(bool(strategies))
            self._strategy_selector_box.setVisible(len(strategies) >= 2)
            return
        model.clear()
        for strategy in strategies:
            model.append((strategy['label'], strategy['name']))
        if len(model) < 2:
            selector_box.hide()
        else:
            selector_box.show()

    def _get_selected_strategy_parameter_names(self):
        strategy = self._get_selected_strategy()
        return set() if strategy is None else set(strategy['parameters'].keys())

    def _get_selected_strategy(self, name=None):
        """ get a strategy object - either based on the given name or the currently selected one
        """
        strategies = self.core.get('get_parameter_sets')('process')
        if name is None:
            strategy_name = self._get_selected_strategy_name()
        else:
            strategy_name = name
        if strategy_name in strategies:
            return strategies[strategy_name]
        else:
            return None

    def _get_selected_strategy_name(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._strategy_selector.currentData()
        model = selector.get_model()
        index = selector.get_active()
        if index < 0:
            return None
        return model[index][1]

    def select_strategy(self, name):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            index = self._strategy_selector.findData(name)
            self._strategy_selector.setCurrentIndex(index)
            return
        for index, row in enumerate(selector.get_model()):
            if row[1] == name:
                selector.set_active(index)
                break
        else:
            selector.set_active(-1)

    def _transfer_controls_to_process(self):
        process = self.get_selected()
        strategy = self._get_selected_strategy()
        if process and strategy:
            process.set_value('strategy', strategy['name'])
            value_set = self.core.get('get_parameter_values')('process')
            if 'path_pattern' in value_set:
                value_set.update(self.core.get('get_parameter_values')('path_pattern'))
            for key, value in value_set.items():
                process.set_value(key, value)

    def _update_process_widgets(self, widget=None, data=None):
        process = self.get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._parameter_container.setVisible(process is not None)
            if process is None:
                return
            with self.core.blocked_events({'process-control-changed', 'process-strategy-changed', 'process-path-pattern-changed'}):
                strategy_name = process.get_value('strategy').value
                self.select_strategy(strategy_name)
                data_dict = process.get_dict()
                self.core.get('set_parameter_values')('process', data_dict)
                if 'path_pattern' in data_dict:
                    self.core.get('set_parameter_values')('path_pattern', data_dict)
            self.core.emit_event('process-strategy-changed')
            self.core.emit_event('process-changed')
            return
        if process is None:
            control_box.hide()
        else:
            with self.core.blocked_events({'process-control-changed', 'process-strategy-changed', 'process-path-pattern-changed'}):
                strategy_name = process.get_value('strategy').value
                self.select_strategy(strategy_name)
                data_dict = process.get_dict()
                self.core.get('set_parameter_values')('process', data_dict)
                if 'path_pattern' in data_dict:
                    self.core.get('set_parameter_values')('path_pattern', data_dict)
                control_box.show()
            self.core.emit_event('process-strategy-changed')
            self.core.emit_event('process-changed')

    def _process_new(self, widget=None, strategy='slice'):
        try:
            from pycam.Flow.history import merge_history_and_block_events
        except ImportError:
            history_context = contextlib.nullcontext
        else:
            history_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            params = {'strategy': strategy}
            params.update(self.core.get('get_default_parameter_values')('process', set_name=strategy))
            new_process = pycam.workspace.data_models.Process(None, data=params)
            new_process.set_application_value('name', self.get_non_conflicting_name('Process #%d'))
        self.select(new_process)
