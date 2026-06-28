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

class ModelPosition(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.position_box)

    def _setup_qt(self):
        self.position_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.position_box)
        shift_group = self._qtwidgets.QGroupBox('Shift')
        shift_layout = self._qtwidgets.QGridLayout(shift_group)
        self.shift_controls = {}
        for column, axis in enumerate('XYZ'):
            shift_layout.addWidget(self._qtwidgets.QLabel(axis), 0, column)
            control = self._qtwidgets.QDoubleSpinBox()
            control.setRange(-1000000, 1000000)
            control.setDecimals(4)
            shift_layout.addWidget(control, 1, column)
            self.shift_controls[axis] = control
        shift_button = self._qtwidgets.QPushButton('Shift')
        shift_button.clicked.connect(self._shift_model)
        shift_layout.addWidget(shift_button, 1, 3)
        layout.addWidget(shift_group)
        align_group = self._qtwidgets.QGroupBox('Align')
        align_layout = self._qtwidgets.QGridLayout(align_group)
        self.align_controls = {}
        self.align_checks = {}
        for row, axis in enumerate('XYZ'):
            align_layout.addWidget(self._qtwidgets.QLabel(axis), row, 0)
            control = self._qtwidgets.QDoubleSpinBox()
            control.setRange(-1000000, 1000000)
            control.setDecimals(4)
            align_layout.addWidget(control, row, 1)
            self.align_controls[axis] = control
            for column, (suffix, label) in enumerate((('Min', 'Min'), ('Center', 'Center'), ('Max', 'Max')), 2):
                check = self._qtwidgets.QCheckBox(label)
                align_layout.addWidget(check, row, column)
                self.align_checks[axis, suffix] = check
        align_button = self._qtwidgets.QPushButton('Align')
        align_button.clicked.connect(self._align_model)
        align_layout.addWidget(align_button, 3, 0, 1, 5)
        layout.addWidget(align_group)
        self.core.register_ui('model_handling', 'Position', self.position_box, -20)
        self._event_handlers = (('model-selection-changed', self._update_position_widgets),)
        self.register_event_handlers(self._event_handlers)
        self._update_position_widgets()

    def _update_position_widgets(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.position_box.setVisible(bool(self.core.get('models').get_selected()))
            return
        if self.core.get('models').get_selected():
            widget.show()
        else:
            widget.hide()

    def _shift_model(self, widget=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            axes = [self.shift_controls[axis].value() for axis in 'XYZ']
        shift_operation = {'action': 'shift', 'shift_target': 'distance', 'axes': axes}
        for model in models:
            model.extend_value('transformations', [shift_operation])

    def _align_model(self, widget=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        transformations = []
        for obj_name_suffix, shift_target in (('Min', 'align_min'), ('Center', 'center'), ('Max', 'align_max')):
            axes = [None, None, None]
            for index, axis in enumerate('XYZ'):
                if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                    if self.align_checks[axis, obj_name_suffix].isChecked():
                        axes[index] = self.align_controls[axis].value()
            if any((axis is not None for axis in axes)):
                transformations.append({'action': 'shift', 'shift_target': shift_target, 'axes': axes})
        for model in models:
            model.extend_value('transformations', transformations)
