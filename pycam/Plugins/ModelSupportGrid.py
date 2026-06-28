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
from pycam.Geometry import Box3D, Point3D
import pycam.Geometry.Model
import pycam.Plugins
import pycam.Toolpath.SupportGrid
from pycam.workspace import SupportBridgesLayout, SourceType
import pycam.workspace.data_models

class ModelSupportGrid(pycam.Plugins.PluginBase):
    DEPENDS = ['Models', 'ModelSupport']
    CATEGORIES = ['Model', 'Support bridges']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        self.core.register_chain('get_support_models', self._get_support_models)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_chain('get_support_models', self._get_support_models)
            self.core.unregister_ui('support_model_type_selector', 'grid')
            self.core.unregister_ui('support_model_settings', self.grid_box)

    def _setup_qt(self):
        self.grid_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QFormLayout(self.grid_box)
        self.grid_distance_x = self._qtwidgets.QDoubleSpinBox()
        self.grid_distance_x.setRange(0, 1000000)
        self.grid_distance_x.setDecimals(4)
        self.grid_distance_x.setValue(10.0)
        self.grid_distance_square = self._qtwidgets.QCheckBox('Use same distance for Y')
        self.grid_distance_square.setChecked(True)
        self.grid_distance_y = self._qtwidgets.QDoubleSpinBox()
        self.grid_distance_y.setRange(0, 1000000)
        self.grid_distance_y.setDecimals(4)
        self.grid_distance_y.setValue(10.0)
        self.grid_offset_x = self._qtwidgets.QDoubleSpinBox()
        self.grid_offset_x.setRange(-1000000, 1000000)
        self.grid_offset_x.setDecimals(4)
        self.grid_offset_y = self._qtwidgets.QDoubleSpinBox()
        self.grid_offset_y.setRange(-1000000, 1000000)
        self.grid_offset_y.setDecimals(4)
        layout.addRow('Distance X', self.grid_distance_x)
        layout.addRow('', self.grid_distance_square)
        layout.addRow('Distance Y', self.grid_distance_y)
        layout.addRow('Offset X', self.grid_offset_x)
        layout.addRow('Offset Y', self.grid_offset_y)

        def support_model_changed(value=None):
            if self.grid_distance_square.isChecked():
                self.grid_distance_y.blockSignals(True)
                self.grid_distance_y.setValue(self.grid_distance_x.value())
                self.grid_distance_y.blockSignals(False)
            self.core.emit_event('support-model-changed')
        for control in (self.grid_distance_x, self.grid_distance_y, self.grid_offset_x, self.grid_offset_y):
            control.valueChanged.connect(support_model_changed)
        self.grid_distance_square.toggled.connect(self.update_support_controls)

        def get_support_grid_distance_y():
            if self.grid_distance_square.isChecked():
                return self.core.get('support_grid_distance_x')
            return self.grid_distance_y.value()
        self.grid_adjustments_x = []
        self.grid_adjustments_y = []
        self.core.register_ui('support_model_type_selector', 'Grid', 'grid', weight=-10)
        self.core.register_ui('support_model_settings', 'Grid settings', self.grid_box)
        self.core.add_item('support_grid_distance_x', self.grid_distance_x.value, self.grid_distance_x.setValue)
        self.core.add_item('support_grid_distance_y', get_support_grid_distance_y, self.grid_distance_y.setValue)
        self.core.add_item('support_grid_offset_x', self.grid_offset_x.value, self.grid_offset_x.setValue)
        self.core.add_item('support_grid_offset_y', self.grid_offset_y.value, self.grid_offset_y.setValue)
        self.core.set('support_grid_distance_x', 10.0)
        self.core.set('support_grid_distance_y', 10.0)
        self.core.set('support_grid_offset_x', 0.0)
        self.core.set('support_grid_offset_y', 0.0)
        self._event_handlers = (('support-model-changed', self.update_support_controls),)
        self.register_event_handlers(self._event_handlers)

    def _get_support_models(self, models, support_models):
        grid_type = self.core.get('support_model_type')
        if grid_type == 'grid' and models:
            s = self.core
            box = self._get_bounds(models)
            if box is not None and s.get('support_grid_thickness') > 0 and (s.get('support_grid_distance_x') > 0 or s.get('support_grid_distance_y') > 0) and (s.get('support_grid_distance_x') == 0 or s.get('support_grid_distance_x') > s.get('support_grid_thickness')) and (s.get('support_grid_distance_y') == 0 or s.get('support_grid_distance_y') > s.get('support_grid_thickness')) and (s.get('support_grid_height') > 0):
                bridge_length = max(s.get('support_grid_thickness'), s.get('support_grid_height'))
                model_definition = {'source': {'type': SourceType.SUPPORT_BRIDGES, 'layout': SupportBridgesLayout.GRID, 'models': tuple((model.get_id() for model in models)), 'grid': {'distances': {'x': s.get('support_grid_distance_x'), 'y': s.get('support_grid_distance_y')}, 'offsets': {'x': [s.get('support_grid_offset_x')], 'y': [s.get('support_grid_offset_y')]}}, 'shape': {'height': s.get('support_grid_height'), 'width': s.get('support_grid_thickness'), 'length': bridge_length}}}
                support_models.append(pycam.workspace.data_models.Model('support', model_definition, add_to_collection=False))
            models.clear()

    def update_support_controls(self, widget=None):
        grid_type = self.core.get('support_model_type')
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            if self.grid_distance_square.isChecked():
                self.grid_distance_y.blockSignals(True)
                self.grid_distance_y.setValue(self.core.get('support_grid_distance_x'))
                self.grid_distance_y.blockSignals(False)
            self.grid_distance_y.setEnabled(not self.grid_distance_square.isChecked())
            self.grid_box.setVisible(grid_type == 'grid')
            return

    def switch_support_grid_manual_selector(self, widget=None):
        """ Event handler for a switch between the x and y axis selector for
        manual adjustment. Final goal: update the adjustment combobox with the
        current values for that axis.
        """
        old_axis_was_x = self.grid_adjustment_axis_x_last
        self.grid_adjustment_axis_x_last = self.grid_adjustment_axis_x.get_active()
        if self.grid_adjustment_axis_x.get_active():
            if not old_axis_was_x:
                self.update_support_grid_manual_model()
            max_distance = self.core.get('support_grid_distance_x')
        else:
            if old_axis_was_x:
                self.update_support_grid_manual_model()
            max_distance = self.core.get('support_grid_distance_y')
        max_distance /= 1.5
        if hasattr(self.grid_adjustment_value, 'set_lower'):
            self.grid_adjustment_value.set_lower(-max_distance)
            self.grid_adjustment_value.set_upper(max_distance)
        if self.grid_adjustment_value.get_value() != self.core.get('support_grid_adjustment_value'):
            self.grid_adjustment_value.set_value(self.core.get('support_grid_adjustment_value'))

    def update_support_grid_manual_adjust(self, widget=None, data1=None, data2=None):
        """ Update the current entry in the manual adjustment combobox after
        a manual change. Additionally the slider and the numeric control are
        synched.
        """
        if self._block_manual_adjust_update:
            return
        self._block_manual_adjust_update = True
        new_value = self.grid_adjustment_value.get_value()
        self.core.set('support_grid_adjustment_value', new_value)
        tree_iter = self.grid_adjustment_selector.get_active_iter()
        if tree_iter is not None:
            value_string = '(%+.1f)' % new_value
            self.grid_adjustment_model.set(tree_iter, 1, value_string)
        self.core.emit_event('support-model-changed')
        self._block_manual_adjust_update = False

    def reset_support_grid_manual(self, widget=None, reset_all=False):
        if reset_all:
            self.grid_adjustments_x = []
            self.grid_adjustments_y = []
        else:
            self.core.set('support_grid_adjustment_value', 0)
        self.update_support_grid_manual_model()
        self.switch_support_grid_manual_selector()
        self.core.emit_event('support-model-changed')

    def update_support_grid_manual_model(self):
        old_index = self.grid_adjustment_selector.get_active()
        model = self.grid_adjustment_model
        model.clear()
        s = self.core
        box = self._get_bounds()
        base_x, base_y = pycam.Toolpath.SupportGrid.get_support_grid_locations(box.lower.x, box.upper.x, box.lower.y, box.upper.y, s.get('support_grid_distance_x'), s.get('support_grid_distance_y'), offset_x=s.get('support_grid_offset_x'), offset_y=s.get('support_grid_offset_y'))
        while len(self.grid_adjustments_x) < len(base_x):
            self.grid_adjustments_x.append(0)
        while len(self.grid_adjustments_y) < len(base_y):
            self.grid_adjustments_y.append(0)
        if self.grid_adjustment_axis_x.get_active():
            base = base_x
            adjustments = self.grid_adjustments_x
        else:
            base = base_y
            adjustments = self.grid_adjustments_y
        for index, base_value in enumerate(base):
            position = '%.2f%s' % (base_value, s.get('unit'))
            if 0 <= index < len(adjustments) and adjustments[index] != 0:
                diff = '(%+.1f)' % adjustments[index]
            else:
                diff = ''
            model.append((position, diff))
        if old_index < len(base):
            self.grid_adjustment_selector.set_active(old_index)
        else:
            self.grid_adjustment_selector.set_active(-1)

    def _get_bounds(self, models=None):
        if not models:
            models = self.core.get('models').get_selected()
        models = [m.get_model() for m in models]
        box = pycam.Geometry.Model.get_combined_bounds(models)
        if box is None:
            return None
        else:
            margin = 5
            return Box3D(Point3D(box.lower.x - margin, box.lower.y - margin, box.lower.z), Point3D(box.upper.x + margin, box.upper.y + margin, box.upper.z))
