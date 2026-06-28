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

class ModelProjection(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.projection_frame)

    def _setup_qt(self):
        self.projection_frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QHBoxLayout(self.projection_frame)
        layout.addWidget(self._qtwidgets.QLabel('Z level'))
        self.projection_choice = self._qtwidgets.QComboBox()
        for label, value in (('Top', 'top'), ('Middle', 'middle'), ('Bottom', 'bottom'), ('Custom', 'custom')):
            self.projection_choice.addItem(label, value)
        self.projection_z = self._qtwidgets.QDoubleSpinBox()
        self.projection_z.setRange(-1000000, 1000000)
        self.projection_z.setDecimals(4)
        button = self._qtwidgets.QPushButton('Project')
        button.clicked.connect(self._projection)
        layout.addWidget(self.projection_choice)
        layout.addWidget(self.projection_z)
        layout.addWidget(button)
        self.core.register_ui('model_handling', 'Projection', self.projection_frame, 10)
        self._event_handlers = (('model-change-after', self._update_controls), ('model-selection-changed', self._update_controls))
        self.register_event_handlers(self._event_handlers)
        self._update_controls()

    def _get_projectable_models(self):
        models = self.core.get('models').get_selected()
        projectables = []
        for model in models:
            if model is not None and hasattr(model.get_model(), 'get_waterline_contour'):
                projectables.append(model)
        return projectables

    def _update_controls(self):
        models = self._get_projectable_models()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.projection_frame.setVisible(bool(models))
            return
        if models:
            control.show()
        else:
            control.hide()

    def _projection(self, widget=None):
        models = self._get_projectable_models()
        if not models:
            return
        for model_obj in models:
            model = model_obj.get_model()
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                choice = self.projection_choice.currentData()
                z_level = {'top': model.maxz, 'middle': (model.minz + model.maxz) / 2.0, 'bottom': model.minz, 'custom': self.projection_z.value()}[choice]
                center = [0, 0, z_level]
                vector = [0, 0, 1]
            model_obj.extend_value('transformations', [{'action': 'projection', 'center': center, 'vector': vector}])
