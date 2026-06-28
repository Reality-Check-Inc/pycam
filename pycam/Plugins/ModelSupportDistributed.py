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
from pycam.workspace import DistributionStrategy, SupportBridgesLayout, SourceType
import pycam.workspace.data_models

class ModelSupportDistributed(pycam.Plugins.PluginBase):
    DEPENDS = ['Models', 'ModelSupport']
    CATEGORIES = ['Model', 'Support bridges']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_chain('get_support_models', self._get_support_models)
            self.core.unregister_ui('support_model_type_selector', 'distributed_edges')
            self.core.unregister_ui('support_model_type_selector', 'distributed_corners')
            self.core.unregister_ui('support_model_settings', self.support_widget)

    def _setup_qt(self):
        self.support_widget = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QFormLayout(self.support_widget)
        self.grid_length = self._qtwidgets.QDoubleSpinBox()
        self.grid_length.setRange(0.001, 1000000)
        self.grid_length.setDecimals(4)
        self.grid_length.setValue(5)
        self.average_distance = self._qtwidgets.QDoubleSpinBox()
        self.average_distance.setRange(0.001, 1000000)
        self.average_distance.setDecimals(4)
        self.average_distance.setValue(30)
        self.minimum_bridges = self._qtwidgets.QSpinBox()
        self.minimum_bridges.setRange(1, 1000000)
        self.minimum_bridges.setValue(2)
        layout.addRow('Length', self.grid_length)
        layout.addRow('Average distance', self.average_distance)
        layout.addRow('Minimum bridges', self.minimum_bridges)
        for control in (self.grid_length, self.average_distance, self.minimum_bridges):
            signal = control.valueChanged
            signal.connect(lambda value=0: self.core.emit_event('support-model-changed'))
        self.core.register_ui('support_model_type_selector', 'Distributed (edges)', 'distributed_edges', weight=0)
        self.core.register_ui('support_model_type_selector', 'Distributed (corners)', 'distributed_corners', weight=10)
        self.core.register_ui('support_model_settings', 'Grid settings', self.support_widget)
        self.core.add_item('support_grid_length', self.grid_length.value, self.grid_length.setValue)
        self.core.add_item('support_grid_average_distance', self.average_distance.value, self.average_distance.setValue)
        self.core.add_item('support_grid_minimum_bridges', self.minimum_bridges.value, self.minimum_bridges.setValue)
        self.core.set('support_grid_average_distance', 30)
        self.core.set('support_grid_minimum_bridges', 2)
        self.core.set('support_grid_length', 5)
        self.core.register_chain('get_support_models', self._get_support_models)
        self._event_handlers = (('support-model-changed', self.update_support_controls),)
        self.register_event_handlers(self._event_handlers)
        self.update_support_controls()

    def update_support_controls(self):
        grid_type = self.core.get('support_model_type')
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.support_widget.setVisible(grid_type in ('distributed_edges', 'distributed_corners'))
            return

    def _get_support_models(self, models, support_models):
        grid_type = self.core.get('support_model_type')
        if grid_type in ('distributed_edges', 'distributed_corners'):
            s = self.core
            for model in models:
                if model.get_model() and s.get('support_grid_thickness') > 0 and (s.get('support_grid_height') > 0) and (s.get('support_grid_average_distance') > 0) and (s.get('support_grid_minimum_bridges') > 0):
                    if grid_type == 'distributed_corners':
                        distribution = DistributionStrategy.CORNERS
                    else:
                        distribution = DistributionStrategy.EVENLY
                    model_definition = {'source': {'type': SourceType.SUPPORT_BRIDGES, 'layout': SupportBridgesLayout.DISTRIBUTED, 'models': tuple((model.get_id() for model in models)), 'average_distance': s.get('support_grid_average_distance'), 'shape': {'height': s.get('support_grid_height'), 'width': s.get('support_grid_thickness'), 'length': s.get('support_grid_length')}, 'minimum_count': s.get('support_grid_minimum_bridges'), 'distribution': distribution}}
                    support_models.append(pycam.workspace.data_models.Model('support', model_definition, add_to_collection=False))
            models.clear()
