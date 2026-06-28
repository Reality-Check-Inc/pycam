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

class ModelScaling(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('model_handling', self.scale_box)

    def _setup_qt(self):
        self.scale_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.scale_box)
        percent_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(percent_row)
        percent_row.addWidget(self._qtwidgets.QLabel('Scale'))
        self.scale_percent = self._qtwidgets.QDoubleSpinBox()
        self.scale_percent.setRange(0.0001, 1000000)
        self.scale_percent.setDecimals(4)
        self.scale_percent.setValue(100)
        self.scale_percent.setSuffix('%')
        percent_row.addWidget(self.scale_percent)
        percent_button = self._qtwidgets.QPushButton('Apply')
        percent_button.clicked.connect(self._scale_model)
        percent_row.addWidget(percent_button)
        convert_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(convert_row)
        inch_mm = self._qtwidgets.QPushButton('inch -> mm')
        mm_inch = self._qtwidgets.QPushButton('mm -> inch')
        inch_mm.clicked.connect(lambda checked=False: self._scale_model(percent=100 * 25.4))
        mm_inch.clicked.connect(lambda checked=False: self._scale_model(percent=100 / 25.4))
        convert_row.addWidget(inch_mm)
        convert_row.addWidget(mm_inch)
        size_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(size_row)
        size_row.addWidget(self._qtwidgets.QLabel('Target size'))
        self.scale_axis = self._qtwidgets.QComboBox()
        for axis in 'XYZ':
            self.scale_axis.addItem(axis)
        self.scale_axis.currentIndexChanged.connect(lambda index=0: self.core.emit_event('model-change-after'))
        self.scale_dimension_value = self._qtwidgets.QDoubleSpinBox()
        self.scale_dimension_value.setRange(0, 1000000)
        self.scale_dimension_value.setDecimals(4)
        size_row.addWidget(self.scale_axis)
        size_row.addWidget(self.scale_dimension_value)
        proportional_button = self._qtwidgets.QPushButton('All Axes')
        selected_button = self._qtwidgets.QPushButton('Selected Axis')
        proportional_button.clicked.connect(lambda checked=False: self._scale_model_axis_fit(proportionally=True))
        selected_button.clicked.connect(lambda checked=False: self._scale_model_axis_fit(proportionally=False))
        size_row.addWidget(proportional_button)
        size_row.addWidget(selected_button)
        self._axis_fit_controls = (self.scale_dimension_value, proportional_button, selected_button)
        self.core.register_ui('model_handling', 'Scale', self.scale_box, -5)
        self._event_handlers = (('model-selection-changed', self._update_scale_controls), ('model-change-after', self._update_scale_controls))
        self.register_event_handlers(self._event_handlers)
        self._update_scale_controls()

    def _update_scale_controls(self):
        models = self.core.get('models').get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.scale_box.setVisible(bool(models))
            if not models:
                return
            index = self.scale_axis.currentIndex()
            value = 0
            enable_controls = False
            for model_dict in models:
                model = model_dict.get_model()
                dims = (model.maxx - model.minx, model.maxy - model.miny, model.maxz - model.minz)
                value = dims[index]
                enable_controls = enable_controls or dims[index] > 0
            self.scale_dimension_value.setEnabled(enable_controls)
            for control in self._axis_fit_controls[1:]:
                control.setEnabled(enable_controls)
            self.scale_dimension_value.setValue(value)
            return

    def _scale_model(self, widget=None, percent=None):
        models = self.core.get('models').get_selected()
        if not models:
            return
        if percent is None:
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                percent = self.scale_percent.value()
        factor = percent / 100.0
        if factor <= 0 or factor == 1:
            return
        axes = [factor] * 3
        for model in models:
            model.extend_value('transformations', [{'action': 'scale', 'scale_target': 'factor', 'axes': axes}])

    def _scale_model_axis_fit(self, widget=None, proportionally=False):
        models = self.core.get('models').get_selected()
        if not models:
            return
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            value = self.scale_dimension_value.value()
            index = self.scale_axis.currentIndex()
        if proportionally:
            axes = [value] * 3
        else:
            axes = [None, None, None]
            axes[index] = value
        for model in models:
            model.extend_value('transformations', [{'action': 'scale', 'scale_target': 'size', 'axes': axes}])
