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
import time
from pycam.errors import PycamBaseException
import pycam.Plugins
import pycam.Utils
from pycam.Utils.progress import ProgressContext
import pycam.workspace.data_models

class Tasks(pycam.Plugins.ListPluginBase):
    CATEGORIES = ['Task']
    DEPENDS = ['Models', 'Tools', 'Processes', 'Bounds', 'Toolpaths']
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.Task

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.register_state_item('tasks', self)
        self.core.set('tasks', self)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('main', self.task_frame)
            self.core.unregister_ui('task_parameters', self.models_widget.get_widget())
            self.core.unregister_ui('task_parameters', self.components_widget.get_widget())
            self.core.unregister_ui_section('task_models')
            self.core.unregister_ui_section('task_components')
            self.core.unregister_ui_section('task_parameters')
            self.core.get('unregister_parameter_group')('task')
        self.clear_state_items()
        self.unregister_collection_update_event()
        self.clear()

    def _setup_qt(self):
        from pycam.Gui import ControlsQt
        self.task_frame = self._qtwidgets.QWidget()
        outer_layout = self._qtwidgets.QHBoxLayout(self.task_frame)
        outer_layout.setContentsMargins(8, 8, 8, 8)
        left_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(left_layout, 2)
        self._taskview = self._qtwidgets.QTableWidget()
        self._taskview.setColumnCount(1)
        self._taskview.setHorizontalHeaderLabels(('Name',))
        self._taskview.horizontalHeader().setStretchLastSection(True)
        self._taskview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._taskview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._taskview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        left_layout.addWidget(self._taskview)
        button_row = self._qtwidgets.QHBoxLayout()
        left_layout.addLayout(button_row)
        self._task_new_button = self._qtwidgets.QPushButton('New')
        self._task_new_button.clicked.connect(lambda checked=False: self._task_new(task_type=self._get_type_name() or 'milling'))
        button_row.addWidget(self._task_new_button)
        self._qt_buttons = {}
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        right_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(right_layout, 1)
        self._type_selector_box = self._qtwidgets.QWidget()
        type_layout = self._qtwidgets.QFormLayout(self._type_selector_box)
        type_layout.setContentsMargins(0, 0, 0, 0)
        self._type_selector = self._qtwidgets.QComboBox()
        self._type_selector.currentIndexChanged.connect(lambda index: self.core.emit_event('task-type-changed'))
        type_layout.addRow('Type:', self._type_selector)
        right_layout.addWidget(self._type_selector_box)
        self._parameter_container = self._qtwidgets.QWidget()
        self._parameter_layout = self._qtwidgets.QVBoxLayout(self._parameter_container)
        self._parameter_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self._parameter_container)
        right_layout.addStretch(1)
        self.core.register_ui('main', 'Tasks', self.task_frame, weight=40)
        self.set_qt_modelview(self._taskview)
        self.register_model_update(lambda: self.core.emit_event('task-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._taskview.itemSelectionChanged.connect(lambda: self.core.emit_event('task-selection-changed'))
        self._taskview.itemChanged.connect(self._qt_item_changed)
        self.core.register_ui_section('task_parameters', self._add_qt_parameter_widget, self._clear_qt_parameter_widgets)
        self.core.get('register_parameter_group')('task', changed_set_event='task-type-changed', changed_set_list_event='task-type-list-changed', get_related_parameter_names=self._get_type_parameter_names)
        self.models_widget = ControlsQt.ParameterSection()
        self.core.register_ui_section('task_models', self.models_widget.add_widget, self.models_widget.clear_widgets)
        self.core.register_ui('task_parameters', 'Collision models', self.models_widget.get_widget(), weight=20)
        self.components_widget = ControlsQt.ParameterSection()
        self.core.register_ui_section('task_components', self.components_widget.add_widget, self.components_widget.clear_widgets)
        self.core.register_ui('task_parameters', 'Components', self.components_widget.get_widget(), weight=10)
        self._event_handlers = (('task-type-list-changed', self._update_task_type_widgets), ('task-selection-changed', self._update_task_widgets), ('task-selection-changed', self._update_toolpath_buttons), ('task-changed', self._update_task_widgets), ('task-changed', self.force_qt_modelview_refresh), ('task-list-changed', self.force_qt_modelview_refresh), ('task-list-changed', self._update_toolpath_buttons), ('task-control-changed', self._transfer_controls_to_task))
        self.register_event_handlers(self._event_handlers)
        self._update_toolpath_buttons()
        self._update_task_type_widgets()
        self._update_task_widgets()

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
        return (item.get_application_value('name', 'No Name'),)

    def _qt_item_changed(self, table_item):
        task = self.get_by_path(table_item.row())
        if task and table_item.text():
            task.set_application_value('name', table_item.text())

    def _get_type_parameter_names(self):
        the_type = self._get_type()
        return set() if the_type is None else set(the_type['parameters'].keys())

    def _get_type(self, name=None):
        types = self.core.get('get_parameter_sets')('task')
        if name is None:
            type_name = self._get_type_name()
        else:
            type_name = name
        if type_name in types:
            return types[type_name]
        else:
            return None

    def _get_type_name(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._type_selector.currentData()
        model = selector.get_model()
        index = selector.get_active()
        if index < 0:
            return None
        return model[index][1]

    def select_type(self, name):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._type_selector.setCurrentIndex(self._type_selector.findData(name))
            return
        for index, row in enumerate(selector.get_model()):
            if row[1] == name:
                selector.set_active(index)
                break
        else:
            selector.set_active(-1)

    def _update_task_type_widgets(self):
        types = list(self.core.get('get_parameter_sets')('task').values())
        type_names = [one_type['name'] for one_type in types]
        for task in self.get_all():
            if task.get_value('type') not in type_names:
                self.get_collection().remove(task)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            selected = self._get_type_name()
            self._type_selector.blockSignals(True)
            self._type_selector.clear()
            for one_type in sorted(types, key=lambda item: item['weight']):
                self._type_selector.addItem(one_type['label'], one_type['name'])
            self._type_selector.blockSignals(False)
            if selected:
                self.select_type(selected)
            self._task_new_button.setEnabled(bool(types))
            self._type_selector_box.setVisible(len(types) >= 2)
            return
        model.clear()
        for one_type in sorted(types, key=lambda item: item['weight']):
            model.append((one_type['label'], one_type['name']))
        if len(model) < 2:
            selector_box.hide()
        else:
            selector_box.show()

    def _update_toolpath_buttons(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return
        selected_toolpaths = self.get_selected()
        if selected_toolpaths is None:
            selected_toolpaths = []

    def _update_task_widgets(self):
        tasks = self.get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            tasks = tasks if isinstance(tasks, list) else [] if tasks is None else [tasks]
            self._parameter_container.setVisible(len(tasks) == 1)
            if len(tasks) != 1:
                return
            task = tasks[0]
            with self.core.blocked_events({'task-control-changed'}):
                task_type = task.get_value('type').value
                self.select_type(task_type)
                self.core.get('set_parameter_values')('task', task.get_dict())
                self.core.emit_event('task-type-changed')
            return
        if len(tasks) != 1:
            control_box.hide()
        else:
            task = tasks[0]
            with self.core.blocked_events({'task-control-changed'}):
                task_type = task.get_value('type').value
                self.select_type(task_type)
                self.core.get('set_parameter_values')('task', task.get_dict())
                control_box.show()
                self.core.emit_event('task-type-changed')

    def _transfer_controls_to_task(self, widget=None):
        tasks = self.get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            tasks = tasks if isinstance(tasks, list) else [] if tasks is None else [tasks]
        if len(tasks) == 1:
            task = tasks[0]
            task_type = self._get_type()
            task.set_value('type', task_type['name'])
            for key, value in self.core.get('get_parameter_values')('task').items():
                task.set_value(key, value)

    def _task_new(self, widget=None, task_type='milling'):
        try:
            from pycam.Flow.history import merge_history_and_block_events
        except ImportError:
            history_context = contextlib.nullcontext
        else:
            history_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            params = {'type': task_type}
            params.update(self.core.get('get_default_parameter_values')('task', set_name=task_type))
            new_task = pycam.workspace.data_models.Task(None, data=params)
            new_task.set_application_value('name', self.get_non_conflicting_name('Task #%d'))
        self.select(new_task)

    def generate_toolpaths(self, tasks):
        with ProgressContext('Generate Toolpaths') as progress:
            progress.set_multiple(len(tasks), 'Toolpath')
            for task in tasks:
                if not self.generate_toolpath(task, callback=progress.update):
                    break
                progress.update_multiple()
        self.core.emit_event('toolpath-list-changed')

    def _generate_selected_toolpaths(self, widget=None):
        tasks = self.get_selected()
        self.generate_toolpaths(tasks)

    def _generate_all_toolpaths(self, widget=None):
        self.generate_toolpaths(self.get_all())

    def generate_toolpath(self, task, callback=None):
        start_time = time.time()
        if callback:
            callback(text='Preparing toolpath generation')
        self.core.set('current_tool', task.get_value('tool').get_tool_geometry())
        if callback:
            callback(text='Calculating the toolpath')
        new_toolpath = pycam.workspace.data_models.Toolpath(None, {'source': {'type': 'task', 'item': task.get_id()}})
        try:
            if new_toolpath.get_toolpath() is None:
                self.log.warning('An empty toolpath was generated.')
        except PycamBaseException as exc:
            self.log.error('Failed to generate toolpath: %s', exc)
            return False
        except Exception:
            self.log.error(pycam.Utils.get_exception_report())
            return False
        finally:
            self.core.set('current_tool', None)
            self.core.set('toolpath_in_progress', None)
        self.log.info('Toolpath generation time: %f', time.time() - start_time)
        if callback:
            return not callback()
        else:
            return True
