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
import pycam.Toolpath
from pycam.workspace.data_models import Boundary, BoundsSpecification, LimitSingle, ToolBoundaryMode
_RELATIVE_UNIT = ('%', 'mm')

class Bounds(pycam.Plugins.ListPluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Bounds']
    COLLECTION_ITEM_TYPE = Boundary
    CONTROL_BUTTONS = ('TypeRelativeMargin', 'TypeCustom', 'ToolLimit', 'RelativeUnit', 'BoundaryLowX', 'BoundaryLowY', 'BoundaryLowZ', 'BoundaryHighX', 'BoundaryHighY', 'BoundaryHighZ')
    CONTROL_SIGNALS = ('toggled', 'value-changed', 'changed')

    def setup(self):
        self._event_handlers = []
        self.core.set('bounds', self)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            refresh_func = self.force_qt_modelview_refresh
        for incoming_event in ('bounds-list-changed', 'bounds-changed', 'model-list-changed', 'model-changed'):
            self._event_handlers.append((incoming_event, refresh_func))
        self.register_event_handlers(self._event_handlers)
        self.register_state_item('bounds-list', self)
        self.core.register_namespace('bounds', pycam.Plugins.get_filter(self))
        return True

    def teardown(self):
        self.unregister_event_handlers(self._event_handlers)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.core.unregister_ui('main', self.bounds_box)
        self.clear_state_items()
        self.unregister_collection_update_event()
        self.core.unregister_namespace('bounds')
        self.core.set('bounds', None)
        self.clear()

    def _setup_qt(self):
        self.bounds_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.bounds_box)
        layout.setContentsMargins(8, 8, 8, 8)
        splitter = self._qtwidgets.QSplitter()
        layout.addWidget(splitter)
        left_panel = self._qtwidgets.QWidget()
        left_layout = self._qtwidgets.QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self._boundsview = self._qtwidgets.QTableWidget()
        self._boundsview.setColumnCount(2)
        self._boundsview.setHorizontalHeaderLabels(('Name', 'Size'))
        self._boundsview.horizontalHeader().setStretchLastSection(True)
        self._boundsview.setSelectionBehavior(self._qtwidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._boundsview.setSelectionMode(self._qtwidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._boundsview.setEditTriggers(self._qtwidgets.QAbstractItemView.EditTrigger.DoubleClicked | self._qtwidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
        left_layout.addWidget(self._boundsview)
        button_row = self._qtwidgets.QHBoxLayout()
        left_layout.addLayout(button_row)
        self._new_button = self._qtwidgets.QPushButton('New')
        button_row.addWidget(self._new_button)
        self._qt_buttons = {}
        for action, label in ((self.ACTION_UP, 'Move Up'), (self.ACTION_DOWN, 'Move Down'), (self.ACTION_DELETE, 'Delete')):
            button = self._qtwidgets.QPushButton(label)
            button_row.addWidget(button)
            self._qt_buttons[action] = button
        button_row.addStretch(1)
        splitter.addWidget(left_panel)
        self._details_box = self._qtwidgets.QGroupBox('Boundary')
        details_layout = self._qtwidgets.QVBoxLayout(self._details_box)
        self._type_relative = self._qtwidgets.QRadioButton('Relative Margin')
        self._type_custom = self._qtwidgets.QRadioButton('Custom Bounds')
        type_row = self._qtwidgets.QHBoxLayout()
        type_row.addWidget(self._type_relative)
        type_row.addWidget(self._type_custom)
        type_row.addStretch(1)
        details_layout.addLayout(type_row)
        self._models_group = self._qtwidgets.QGroupBox('Reference Models')
        models_layout = self._qtwidgets.QVBoxLayout(self._models_group)
        self.models_control = self._qtwidgets.QListWidget()
        models_layout.addWidget(self.models_control)
        details_layout.addWidget(self._models_group)
        unit_row = self._qtwidgets.QHBoxLayout()
        unit_row.addWidget(self._qtwidgets.QLabel('Margin Unit'))
        self._relative_unit = self._qtwidgets.QComboBox()
        for value in _RELATIVE_UNIT:
            self._relative_unit.addItem(value, value)
        unit_row.addWidget(self._relative_unit)
        unit_row.addStretch(1)
        details_layout.addLayout(unit_row)
        limits_grid = self._qtwidgets.QGridLayout()
        details_layout.addLayout(limits_grid)
        for column, text in enumerate(('', 'X', 'Y', 'Z')):
            limits_grid.addWidget(self._qtwidgets.QLabel(text), 0, column)
        self._limit_controls = {}
        for row, label, key_prefix in ((1, 'Low', 'BoundaryLow'), (2, 'High', 'BoundaryHigh')):
            limits_grid.addWidget(self._qtwidgets.QLabel(label), row, 0)
            for column, axis in enumerate('XYZ', 1):
                spin = self._qtwidgets.QDoubleSpinBox()
                spin.setRange(-1000000, 1000000)
                spin.setDecimals(4)
                spin.setSingleStep(1)
                limits_grid.addWidget(spin, row, column)
                self._limit_controls['%s%s' % (key_prefix, axis)] = spin
        tool_row = self._qtwidgets.QHBoxLayout()
        tool_row.addWidget(self._qtwidgets.QLabel('Tool Boundary'))
        self._tool_limit = self._qtwidgets.QComboBox()
        for label, value in (('Inside', ToolBoundaryMode.INSIDE), ('Along', ToolBoundaryMode.ALONG), ('Around', ToolBoundaryMode.AROUND)):
            self._tool_limit.addItem(label, value)
        tool_row.addWidget(self._tool_limit)
        tool_row.addStretch(1)
        details_layout.addLayout(tool_row)
        details_layout.addStretch(1)
        splitter.addWidget(self._details_box)
        self.core.register_ui('main', 'Bounds', self.bounds_box, 30)
        self.set_qt_modelview(self._boundsview)
        self.register_model_update(lambda: self.core.emit_event('bounds-list-changed'))
        for action, button in self._qt_buttons.items():
            self.register_qt_list_action_button(action, button)
        self._new_button.clicked.connect(self._bounds_new)
        self._boundsview.itemSelectionChanged.connect(lambda: self.core.emit_event('bounds-selection-changed'))
        self._boundsview.itemChanged.connect(self._qt_item_changed)
        for widget in (self._type_relative, self._type_custom, self._relative_unit, self._tool_limit, self.models_control, *self._limit_controls.values()):
            if isinstance(widget, self._qtwidgets.QAbstractButton):
                widget.toggled.connect(lambda checked=False: self.core.emit_event('bounds-control-changed'))
        self._event_handlers.extend((('model-list-changed', self._update_model_list), ('model-changed', self._update_model_list), ('bounds-selection-changed', self._update_bounds_widgets), ('bounds-changed', self._update_bounds_widgets), ('bounds-list-changed', self._select_first_if_non_empty), ('bounds-control-changed', self._transfer_controls_to_bounds)))
        self.set_qt_modelview(self._boundsview)
        self._update_model_list()
        self._update_bounds_widgets()

    def _get_qt_row_values(self, item):
        box = item.get_absolute_limits()
        if box is None:
            size = ''
        else:
            size = '%g x %g x %g' % tuple([box.upper[i] - box.lower[i] for i in range(3)])
        return (item.get_application_value('name', 'No Name'), size)

    def _qt_item_changed(self, table_item):
        if table_item.column() != 0:
            return
        bounds = self.get_by_path(table_item.row())
        if bounds and table_item.text():
            bounds.set_application_value('name', table_item.text())

    def get_selected_models(self, index=False):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            models = self.core.get('models')
            if models is None:
                return []
            result = []
            for row in range(self.models_control.count()):
                item = self.models_control.item(row)
                if item.checkState() == self._qtcore.Qt.CheckState.Checked:
                    model = models.get_collection()[item.data(self._qtcore.Qt.ItemDataRole.UserRole)]
                    if model is not None:
                        result.append(model.get_id() if index else model)
            return result
        return self.models_control.get_value()

    def select_models(self, models):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            selected_ids = [model if isinstance(model, str) else model.get_id() for model in models]
            self.models_control.blockSignals(True)
            for row in range(self.models_control.count()):
                item = self.models_control.item(row)
                state = self._qtcore.Qt.CheckState.Checked if item.data(self._qtcore.Qt.ItemDataRole.UserRole) in selected_ids else self._qtcore.Qt.CheckState.Unchecked
                item.setCheckState(state)
            self.models_control.blockSignals(False)
            return
        self.models_control.set_value([model.get_id() for model in models])

    def _render_bounds_size(self, column, cell, model, m_iter, data):
        bounds = self.get_by_path(model.get_path(m_iter))
        if not bounds:
            return
        box = bounds.get_absolute_limits()
        if box is None:
            text = ''
        else:
            text = '%g x %g x %g' % tuple([box.upper[i] - box.lower[i] for i in range(3)])
        cell.set_property('text', text)

    def _select_first_if_non_empty(self):
        """ automatically select a bounds item if none is selected and the list is not empty

        Without this automatic selection the bounding box would not be visible directly after
        startup.
        """
        if not self.get_selected() and len(self.get_all()) > 0:
            self.select(self.get_all()[0])

    def _update_model_list(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            selected_ids = [model.get_id() for model in self.get_selected_models()]
            self.models_control.blockSignals(True)
            self.models_control.clear()
            models = self.core.get('models')
            if models is not None:
                for model in models.get_all():
                    item = self._qtwidgets.QListWidgetItem(model.get_application_value('name', model.get_id()))
                    item.setData(self._qtcore.Qt.ItemDataRole.UserRole, model.get_id())
                    item.setFlags(item.flags() | self._qtcore.Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(self._qtcore.Qt.CheckState.Checked if model.get_id() in selected_ids else self._qtcore.Qt.CheckState.Unchecked)
                    self.models_control.addItem(item)
            self.models_control.blockSignals(False)
            return
        choices = []
        for model in self.core.get('models').get_all():
            choices.append((model.get_application_value('name', model.get_id()), model))
        self.models_control.update_choices(choices)

    def _transfer_controls_to_bounds(self):
        bounds = self.get_selected()
        if bounds:
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                bounds.set_value('reference_models', [model.get_id() for model in self.get_selected_models()])
                is_percent = self._relative_unit.currentData() == '%'
                if self._type_relative.isChecked():
                    specification = BoundsSpecification.MARGINS
                else:
                    specification = BoundsSpecification.ABSOLUTE
                    is_percent = False
                bounds.set_value('specification', specification.value)
                for name, obj_keys in (('lower', ('BoundaryLowX', 'BoundaryLowY', 'BoundaryLowZ')), ('upper', ('BoundaryHighX', 'BoundaryHighY', 'BoundaryHighZ'))):
                    limits = [LimitSingle(self._limit_controls[key].value(), is_percent).export for key in obj_keys]
                    bounds.set_value(name, limits)
                bounds.set_value('tool_boundary', self._tool_limit.currentData().value)
                self.core.emit_event('visual-item-updated')
                return
            bounds.set_value('reference_models', [model.get_id() for model in self.get_selected_models()])
            specification = BoundsSpecification.ABSOLUTE
            is_percent = False
            bounds.set_value('specification', specification.value)
            for name, obj_keys in (('lower', ('BoundaryLowX', 'BoundaryLowY', 'BoundaryLowZ')), ('upper', ('BoundaryHighX', 'BoundaryHighY', 'BoundaryHighZ'))):
                bounds.set_value(name, limits)
            bounds.set_value('tool_boundary', tool_limit_mode.value)

    def _copy_from_bounds_to_controls(self, bounds):
        self.select_models(bounds.get_value('reference_models'))
        is_percent = False
        lower = bounds.get_value('lower')
        upper = bounds.get_value('upper')
        for name, limit in (('BoundaryLowX', lower.x), ('BoundaryLowY', lower.y), ('BoundaryLowZ', lower.z), ('BoundaryHighX', upper.x), ('BoundaryHighY', upper.y), ('BoundaryHighZ', upper.z)):
            if limit.is_relative:
                is_percent = True
            factor = 100 if is_percent else 1
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                self._limit_controls[name].setValue(limit.value * factor)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            unit_index = self._relative_unit.findData('%' if is_percent else 'mm')
            if unit_index >= 0:
                self._relative_unit.setCurrentIndex(unit_index)
        is_absolute = bounds.get_value('specification') == BoundsSpecification.ABSOLUTE
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._type_custom.setChecked(is_absolute)
            self._type_relative.setChecked(not is_absolute)
        tool_border_index = {ToolBoundaryMode.INSIDE: 0, ToolBoundaryMode.ALONG: 1, ToolBoundaryMode.AROUND: 2}[bounds.get_value('tool_boundary')]
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._tool_limit.setCurrentIndex(tool_border_index)

    def _validate_bounds(self):
        """ check if any dimensions is below zero and fix these problems """
        bounds = self.get_selected()
        if bounds:
            bounds.coerce_limits()

    def _update_bounds_widgets(self, widget=None):
        bounds = self.get_selected()
        self.log.debug('Update Bounds controls: %s', bounds)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            control_box = self._details_box
        if not bounds:
            control_box.hide()
        else:
            self._validate_bounds()
            with self.core.blocked_events({'bounds-control-changed'}):
                self._copy_from_bounds_to_controls(bounds)
                self._update_bounds_widgets_visibility()
                control_box.show()

    def _update_bounds_widgets_visibility(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            is_relative = self._type_relative.isChecked()
            self._models_group.setVisible(is_relative)
            self._relative_unit.setVisible(is_relative)
            return
        relative_label.hide()
        custom_label.show()
        model_list.hide()
        percent_switch.hide()
        controls_x.hide()
        controls_y.hide()
        controls_z.hide()

    def _adjust_bounds(self, widget, axis, change_target):
        bounds = self.get_selected()
        if not bounds:
            return
        axis_index = 'XYZ'.index(axis)
        change_factor = {'0': 0, '+': 1, '-': -1}[change_target]
        change_value = change_factor * (0.1 if is_percent else 1)
        change_vector = {'lower': [0, 0, 0], 'upper': [0, 0, 0]}
        change_vector['lower'][axis_index] = change_value if is_margin else -change_value
        change_vector['upper'][axis_index] = change_value
        for key in ('lower', 'upper'):
            if change_target == '0':
                limits = [LimitSingle(0 if index == axis_index else orig.value, orig.is_relative).export for index, orig in enumerate(bounds.get_value(key))]
            else:
                limits = [LimitSingle(orig.value + change, orig.is_relative).export for orig, change in zip(bounds.get_value(key), change_vector[key])]
            bounds.set_value(key, limits)

    def _bounds_new(self, widget=None):
        try:
            from pycam.Flow.history import merge_history_and_block_events
        except ImportError:
            history_context = contextlib.nullcontext
        else:
            history_context = lambda: merge_history_and_block_events(self.core)
        with history_context():
            params = {'specification': 'margins', 'lower': [0, 0, 0], 'upper': [0, 0, 0], 'reference_models': []}
            new_bounds = Boundary(None, data=params)
            new_bounds.set_application_value('name', self.get_non_conflicting_name('Bounds #%d'))
        self.select(new_bounds)
