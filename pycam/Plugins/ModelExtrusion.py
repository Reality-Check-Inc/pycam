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
import math
import pycam.Plugins
EXTRUSION_TYPES = (('radius_up', 'Radius (bulge)', 'ExtrusionRadiusUpIcon'), ('radius_down', 'Radius (valley)', 'ExtrusionRadiusDownIcon'), ('skewed', 'Chamfer', 'ExtrusionChamferIcon'), ('sine', 'Sine', 'ExtrusionSineIcon'), ('sigmoid', 'Sigmoid', 'ExtrusionSigmoidIcon'))

class ModelExtrusion(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.extrusion_frame)

    def _setup_qt(self):
        self.extrusion_frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QFormLayout(self.extrusion_frame)
        self.extrusion_type = self._qtwidgets.QComboBox()
        for type_key, label, icon_name in EXTRUSION_TYPES:
            self.extrusion_type.addItem(label, type_key)
        self.extrusion_height = self._qtwidgets.QDoubleSpinBox()
        self.extrusion_height.setRange(-1000000, 1000000)
        self.extrusion_height.setDecimals(4)
        self.extrusion_height.setValue(1)
        self.extrusion_width = self._qtwidgets.QDoubleSpinBox()
        self.extrusion_width.setRange(0.0001, 1000000)
        self.extrusion_width.setDecimals(4)
        self.extrusion_width.setValue(1)
        self.extrusion_grid = self._qtwidgets.QDoubleSpinBox()
        self.extrusion_grid.setRange(0.0001, 1000000)
        self.extrusion_grid.setDecimals(4)
        self.extrusion_grid.setValue(0.5)
        layout.addRow('Type', self.extrusion_type)
        layout.addRow('Height', self.extrusion_height)
        layout.addRow('Width', self.extrusion_width)
        layout.addRow('Grid', self.extrusion_grid)
        button = self._qtwidgets.QPushButton('Extrude')
        button.clicked.connect(self._extrude_model)
        layout.addRow(button)
        self.core.register_ui('model_handling', 'Extrusion', self.extrusion_frame, 5)
        self._event_handlers = (('model-change-after', self._update_extrude_widgets), ('model-selection-changed', self._update_extrude_widgets))
        self.register_event_handlers(self._event_handlers)
        self._update_extrude_widgets()

    def _get_extrudable_models(self):
        models = self.core.get('models').get_selected()
        extrudables = []
        for model in models:
            if model is not None and hasattr(model.get_model(), 'extrude'):
                extrudables.append(model)
        return extrudables

    def _update_extrude_widgets(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.extrusion_frame.setVisible(bool(self._get_extrudable_models()))
            return
        if self._get_extrudable_models():
            extrude_widget.show()
        else:
            extrude_widget.hide()

    def _extrude_model(self, widget=None):
        selected_models = self._get_extrudable_models()
        if not selected_models:
            return
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            type_string = self.extrusion_type.currentData()
            height = self.extrusion_height.value()
            width = self.extrusion_width.value()
            grid_size = self.extrusion_grid.value()
            type_active = 0
        if type_active >= 0:
            if self.core.get('gui_backend') != 'qt':
                type_string = type_model[type_active][0]
            if type_string == 'radius_up':
                func = lambda x: height * math.sqrt(width ** 2 - max(0, width - x) ** 2)
            elif type_string == 'radius_down':
                func = lambda x: height * (1 - math.sqrt(width ** 2 - min(width, x) ** 2) / width)
            elif type_string == 'skewed':
                func = lambda x: height * min(1, x / width)
            elif type_string == 'sine':
                func = lambda x: height * math.sin(min(x, width) / width * math.pi / 2)
            elif type_string == 'sigmoid':
                func = lambda x: height * ((math.sin((min(x, width) / width - 0.5) * math.pi) + 1) / 2)
            else:
                self.log.error('Unknown extrusion type selected: %s', type_string)
                return
            progress = self.core.get('progress')
            progress.update(text='Extruding models')
            progress.set_multiple(len(selected_models), 'Model')
            for model in selected_models:
                new_model = model.get_model().extrude(stepping=grid_size, func=func, callback=progress.update)
                if new_model:
                    self.core.get('models').add_model(new_model, name_template='Extruded model #%d')
                else:
                    self.log.info('Extruded model is empty')
                progress.update_multiple()
            progress.finish()
