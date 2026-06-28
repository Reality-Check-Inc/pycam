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

class ModelRotation(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.rotation_box)

    def _setup_qt(self):
        self.rotation_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.rotation_box)
        axis_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(axis_row)
        axis_row.addWidget(self._qtwidgets.QLabel('Axis'))
        self.axis_buttons = {}
        axis_group = self._qtwidgets.QButtonGroup(self.rotation_box)
        for axis in 'XYZ':
            button = self._qtwidgets.QRadioButton(axis)
            axis_group.addButton(button)
            axis_row.addWidget(button)
            self.axis_buttons[axis] = button
        self.axis_buttons['Z'].setChecked(True)
        angle_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(angle_row)
        angle_row.addWidget(self._qtwidgets.QLabel('Angle'))
        self.angle_choice = self._qtwidgets.QComboBox()
        for label, value in (('90 deg CCW', -90), ('90 deg CW', 90), ('180 deg', 180), ('Custom', None)):
            self.angle_choice.addItem(label, value)
        self.custom_angle = self._qtwidgets.QDoubleSpinBox()
        self.custom_angle.setRange(-3600, 3600)
        self.custom_angle.setDecimals(4)
        self.custom_angle.setValue(45)
        angle_row.addWidget(self.angle_choice)
        angle_row.addWidget(self.custom_angle)
        apply_button = self._qtwidgets.QPushButton('Rotate')
        apply_button.clicked.connect(self._rotate_model)
        layout.addWidget(apply_button)
        self.core.register_ui('model_handling', 'Rotation', self.rotation_box, -10)
        self._event_handlers = (('model-selection-changed', self._update_controls),)
        self.register_event_handlers(self._event_handlers)
        self._update_controls()

    def _update_controls(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.rotation_box.setVisible(bool(self.core.get('models').get_selected()))
            return
        if self.core.get('models').get_selected():
            widget.show()
        else:
            widget.hide()

    def _rotate_model(self, widget=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        center = [0, 0, 0]
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            for axis in 'XYZ':
                if self.axis_buttons[axis].isChecked():
                    break
        axis_vector = {'X': [1, 0, 0], 'Y': [0, 1, 0], 'Z': [0, 0, 1]}[axis]
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            angle = self.angle_choice.currentData()
            if angle is None:
                angle = self.custom_angle.value()
        for model in models:
            model.extend_value('transformations', [{'action': 'rotate', 'center': center, 'vector': axis_vector, 'angle': angle}])
