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

class ModelPlaneMirror(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.mirror_box)

    def _setup_qt(self):
        self.mirror_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QHBoxLayout(self.mirror_box)
        layout.addWidget(self._qtwidgets.QLabel('Mirror plane'))
        self.plane_choice = self._qtwidgets.QComboBox()
        for plane in ('XY', 'XZ', 'YZ'):
            self.plane_choice.addItem(plane, plane)
        layout.addWidget(self.plane_choice)
        button = self._qtwidgets.QPushButton('Mirror')
        button.clicked.connect(self._plane_mirror)
        layout.addWidget(button)
        self.core.register_ui('model_handling', 'Mirror', self.mirror_box, 0)
        self._event_handlers = (('model-selection-changed', self._update_plane_widgets),)
        self.register_event_handlers(self._event_handlers)
        self._update_plane_widgets()

    def _update_plane_widgets(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.mirror_box.setVisible(bool(self.core.get('models').get_selected()))
            return
        if self.core.get('models').get_selected():
            plane_widget.show()
        else:
            plane_widget.hide()

    def _plane_mirror(self, widget=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        selected = self.plane_choice.currentData()
        matrices = {
            'XY': [[1, 0, 0], [0, 1, 0], [0, 0, -1]],
            'XZ': [[1, 0, 0], [0, -1, 0], [0, 0, 1]],
            'YZ': [[-1, 0, 0], [0, 1, 0], [0, 0, 1]],
        }
        matrix = matrices.get(selected)
        if matrix is None:
            assert False, 'No mirror plane selected'
        for model in models:
            model.extend_value('transformations', [{'action': 'multiply_matrix', 'matrix': matrix}])
