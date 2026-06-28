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

class Tools(pycam.Plugins.ListPluginBase):
    DEPENDS = ['ParameterGroupManager']
    CATEGORIES = ['Tool']
    COLLECTION_ITEM_TYPE = pycam.workspace.data_models.Tool

    def setup(self):
        self.core.set('tools', self)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.core.register_namespace('tools', pycam.Plugins.get_filter(self))
        self.register_state_item('tools', self)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('main', self.tool_frame)
            self.core.unregister_ui_section('tool_speed')
            self.core.unregister_ui_section('tool_size')
            self.core.unregister_ui('tool_parameters', self.size_widget.get_widget())
            self.core.unregister_ui('tool_parameters', self.speed_widget.get_widget())
            self.core.unregister_ui('tool_parameters', self.spindle_widget.get_widget())
            self.core.unregister_ui_section('tool_parameters')
            self.core.get('unregister_parameter_group')('tool')
        self.clear_state_items()
        self.unregister_collection_update_event()
        self.core.unregister_namespace('tools')
        self.core.set('tools', None)
        self.clear()
        return True

    def _setup_qt(self):
        from pycam.Gui import ControlsQt
        self.tool_frame = self._qtwidgets.QWidget()
        outer_layout = self._qtwidgets.QHBoxLayout(self.tool_frame)
        outer_layout.setContentsMargins(8, 8, 8, 8)
        left_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(left_layout, 2)
        self._modelview = self._qtwidgets.QTableWidget()
        self._modelview.setColumnCount(3)
        self._modelview.setHorizontalHeaderLabels(('ID', 'Name', 'Shape'))
        self._modelview.horizontalHeader().setStretchLastSection(True)
        self._modelview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._modelview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._modelview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        left_layout.addWidget(self._modelview)
        button_row = self._qtwidgets.QHBoxLayout()
        left_layout.addLayout(button_row)
        self._qt_buttons = {}
        new_button = self._qtwidgets.QPushButton('New')
        new_button.clicked.connect(lambda checked=False: self._tool_new(shape=self._get_selected_shape_name() or 'flat_bottom'))
        button_row.addWidget(new_button)
        self._tool_new_button = new_button
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        right_layout = self._qtwidgets.QVBoxLayout()
        outer_layout.addLayout(right_layout, 1)
        self._shape_selector_box = self._qtwidgets.QWidget()
        shape_layout = self._qtwidgets.QFormLayout(self._shape_selector_box)
        shape_layout.setContentsMargins(0, 0, 0, 0)
        self._shape_selector = self._qtwidgets.QComboBox()
        self._shape_selector.currentIndexChanged.connect(lambda index: self.core.emit_event('tool-control-changed'))
        shape_layout.addRow('Shape:', self._shape_selector)
        right_layout.addWidget(self._shape_selector_box)
        self._parameter_container = self._qtwidgets.QWidget()
        self._parameter_layout = self._qtwidgets.QVBoxLayout(self._parameter_container)
        self._parameter_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self._parameter_container)
        right_layout.addStretch(1)
        self.core.register_ui('main', 'Tools', self.tool_frame, weight=10)
        self.set_qt_modelview(self._modelview)
        self.register_model_update(lambda: self.core.emit_event('tool-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._modelview.itemSelectionChanged.connect(lambda: self.core.emit_event('tool-selection-changed'))
        self._modelview.itemChanged.connect(self._qt_item_changed)
        self.core.register_ui_section('tool_parameters', self._add_qt_parameter_widget, self._clear_qt_parameter_widgets)
        self.core.get('register_parameter_group')('tool', changed_set_event='tool-shape-changed', changed_set_list_event='tool-shape-list-changed', get_related_parameter_names=self._get_selected_shape_parameter_names)
        self.size_widget = ControlsQt.ParameterSection()
        self.core.register_ui('tool_parameters', 'Size', self.size_widget.get_widget(), weight=10)
        self.core.register_ui_section('tool_size', self.size_widget.add_widget, self.size_widget.clear_widgets)
        self.speed_widget = ControlsQt.ParameterSection()
        self.core.register_ui('tool_parameters', 'Speed', self.speed_widget.get_widget(), weight=20)
        self.core.register_ui_section('tool_speed', self.speed_widget.add_widget, self.speed_widget.clear_widgets)
        self.spindle_widget = ControlsQt.ParameterSection()
        self.core.register_ui('tool_parameters', 'Spindle', self.spindle_widget.get_widget(), weight=30)
        self.core.register_ui_section('tool_spindle', self.spindle_widget.add_widget, self.spindle_widget.clear_widgets)
        self._event_handlers = (('tool-shape-list-changed', self._update_shape_widgets), ('tool-selection-changed', self._update_tool_widgets), ('tool-changed', self._update_tool_widgets), ('tool-changed', self.force_qt_modelview_refresh), ('tool-list-changed', self.force_qt_modelview_refresh), ('tool-control-changed', self._transfer_controls_to_tool))
        self.register_event_handlers(self._event_handlers)
        self._update_shape_widgets()
        self._update_tool_widgets()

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
        return (item.get_value('tool_id'), item.get_application_value('name', 'No Name'), '%g%s' % (item.diameter, self.core.get('unit')))

    def _qt_item_changed(self, table_item):
        tool = self.get_by_path(table_item.row())
        if tool is None:
            return
        if table_item.column() == 0:
            try:
                new_value = int(table_item.text())
            except ValueError:
                self._update_model()
            else:
                tool.set_value('tool_id', new_value)
        elif table_item.column() == 1 and table_item.text():
            tool.set_application_value('name', table_item.text())

    def _render_tool_info(self, column, cell, model, m_iter, key):
        tool = self.get_by_path(model.get_path(m_iter))
        if key in ('tool_id',):
            text = tool.get_value(key)
        else:
            text = tool.get_application_value(key)
        cell.set_property('text', str(text))

    def _render_tool_shape(self, column, cell, model, m_iter, data):
        tool = self.get_by_path(model.get_path(m_iter))
        text = '%g%s' % (tool.diameter, self.core.get('unit'))
        cell.set_property('text', text)

    def _edit_tool_id(self, cell, path, new_text):
        tool = self.get_by_path(path)
        try:
            new_value = int(new_text)
        except ValueError:
            return
        if tool and new_value != tool.get_value('tool_id'):
            tool.set_value('tool_id', new_value)

    def _get_selected_shape_parameter_names(self):
        shape = self._get_selected_shape()
        return set() if shape is None else set(shape['parameters'].keys())

    def _get_selected_shape(self, name=None):
        shapes = self.core.get('get_parameter_sets')('tool')
        if name is None:
            shape_name = self._get_selected_shape_name()
        else:
            shape_name = name
        if shape_name in shapes:
            return shapes[shape_name]
        else:
            return None

    def _get_selected_shape_name(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._shape_selector.currentData()
        model = selector.get_model()
        index = selector.get_active()
        if index < 0:
            return None
        return model[index][1]

    def select_shape(self, name):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            index = self._shape_selector.findData(name)
            self._shape_selector.setCurrentIndex(index)
            return
        for index, row in enumerate(selector.get_model()):
            if row[1] == name:
                selector.set_active(index)
                break
        else:
            selector.set_active(-1)

    def _update_shape_widgets(self):
        """update controls that depend on the list of available shapes"""
        shapes = list(self.core.get('get_parameter_sets')('tool').values())
        shapes.sort(key=lambda item: item['weight'])
        shape_names = [shape['name'] for shape in shapes]
        for tool in self.get_all():
            if not tool.get_value('shape').value in shape_names:
                self.get_collection().remove(tool)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            selected = self._get_selected_shape_name()
            self._shape_selector.blockSignals(True)
            self._shape_selector.clear()
            for shape in shapes:
                self._shape_selector.addItem(shape['label'], shape['name'])
            self._shape_selector.blockSignals(False)
            if selected:
                self.select_shape(selected)
            self._tool_new_button.setEnabled(bool(shapes))
            self._shape_selector_box.setVisible(len(shapes) >= 2)
            return
        model.clear()
        for shape in shapes:
            model.append((shape['label'], shape['name']))
        if len(model) < 2:
            selector_box.hide()
        else:
            selector_box.show()

    def _update_tool_widgets(self, widget=None):
        """transfer the content of the currently selected tool to the related widgets"""
        tool = self.get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._parameter_container.setVisible(tool is not None)
            if tool is None:
                return
            with self.core.blocked_events({'tool-control-changed'}):
                shape_name = tool.get_value('shape').value
                self.select_shape(shape_name)
                self.core.get('set_parameter_values')('tool', tool.get_dict())
                self.core.emit_event('tool-shape-changed')
            return
        if tool is None:
            control_box.hide()
        else:
            with self.core.blocked_events({'tool-control-changed'}):
                shape_name = tool.get_value('shape').value
                self.select_shape(shape_name)
                self.core.get('set_parameter_values')('tool', tool.get_dict())
                control_box.show()
                self.core.emit_event('tool-shape-changed')

    def _transfer_controls_to_tool(self):
        """the value of a tool-related control was changed by by the user

        The changed value needs to be transferred to the currently selected tool.
        """
        tool = self.get_selected()
        shape = self._get_selected_shape()
        if tool and shape:
            tool.set_value('shape', shape['name'])
            for key, value in self.core.get('get_parameter_values')('tool').items():
                tool.set_value(key, value)

    def _tool_new(self, widget=None, shape='flat_bottom'):
        existing_tool_ids = [tool.get_value('tool_id') for tool in self.get_all()]
        tool_id = 1
        while tool_id in existing_tool_ids:
            tool_id += 1
        try:
            from pycam.Flow.history import merge_history_and_block_events
        except ImportError:
            history_context = contextlib.nullcontext
        else:
            history_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            params = {'shape': shape, 'tool_id': tool_id}
            params.update(self.core.get('get_default_parameter_values')('tool', set_name=shape))
            new_tool = pycam.workspace.data_models.Tool(None, data=params)
            new_tool.set_application_value('name', self.get_non_conflicting_name('Tool #%d'))
        self.select(new_tool)
