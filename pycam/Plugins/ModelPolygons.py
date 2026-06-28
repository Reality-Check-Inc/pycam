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

class ModelPolygons(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.polygon_frame)

    def _setup_qt(self):
        self.polygon_frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QHBoxLayout(self.polygon_frame)
        toggle_button = self._qtwidgets.QPushButton('Toggle Directions')
        guess_button = self._qtwidgets.QPushButton('Guess Directions')
        toggle_button.clicked.connect(lambda checked=False: self._adjust_polygons(action='toggle_polygon_directions'))
        guess_button.clicked.connect(lambda checked=False: self._adjust_polygons(action='revise_polygon_directions'))
        layout.addWidget(toggle_button)
        layout.addWidget(guess_button)
        layout.addStretch(1)
        self.core.register_ui('model_handling', 'Polygons', self.polygon_frame, 0)
        self._event_handlers = (('model-change-after', self._update_polygon_controls), ('model-selection-changed', self._update_polygon_controls))
        self.register_event_handlers(self._event_handlers)
        self._update_polygon_controls()

    def _get_polygon_models(self):
        models = []
        for model in self.core.get('models').get_selected():
            if model and hasattr(model.get_model(), 'reverse_directions'):
                models.append(model)
        return models

    def _update_polygon_controls(self):
        models = self._get_polygon_models()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.polygon_frame.setVisible(bool(models))
            return
        if models:
            frame.show()
        else:
            frame.hide()

    def _adjust_polygons(self, widget=None, action=None):
        models = self._get_polygon_models()
        for model in models:
            model.extend_value('transformations', [{'action': action}])
