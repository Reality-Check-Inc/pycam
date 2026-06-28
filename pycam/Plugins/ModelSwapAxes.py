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

class ModelSwapAxes(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.swap_box)

    def _setup_qt(self):
        self.swap_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QHBoxLayout(self.swap_box)
        layout.addWidget(self._qtwidgets.QLabel('Swap'))
        self.swap_choice = self._qtwidgets.QComboBox()
        for label, value in (('X/Y', 'XY'), ('X/Z', 'XZ'), ('Y/Z', 'YZ')):
            self.swap_choice.addItem(label, value)
        layout.addWidget(self.swap_choice)
        button = self._qtwidgets.QPushButton('Apply')
        button.clicked.connect(self._swap_axes)
        layout.addWidget(button)
        self.core.register_ui('model_handling', 'Swap axes', self.swap_box, 0)
        self._event_handlers = (('model-selection-changed', self._update_controls),)
        self.register_event_handlers(self._event_handlers)
        self._update_controls()

    def _update_controls(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.swap_box.setVisible(bool(self.core.get('models').get_selected()))
            return
        if self.core.get('models').get_selected():
            box.show()
        else:
            box.hide()

    def _swap_axes(self, widget=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        selected = self.swap_choice.currentData()
        matrices = {
            'XY': [[0, 1, 0], [1, 0, 0], [0, 0, 1]],
            'XZ': [[0, 0, 1], [0, 1, 0], [1, 0, 0]],
            'YZ': [[1, 0, 0], [0, 0, 1], [0, 1, 0]],
        }
        matrix = matrices.get(selected)
        if matrix is None:
            assert False, 'No axis selected'
        for model in models:
            model.extend_value('transformations', [{'action': 'multiply_matrix', 'matrix': matrix}])
