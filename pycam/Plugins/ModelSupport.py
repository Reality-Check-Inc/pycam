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
import pycam.Geometry.Model
import pycam.Plugins
import pycam.workspace.data_models

class ModelSupport(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model', 'Support bridges']
    MODEL_NAME_TEMPLATE = 'Support Model #%d'

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_chain('get_draw_dimension', self.get_draw_dimension)
            self.core.unregister_ui('model_handling', self._support_frame)
            self.core.unregister_ui('support_model_type_selector', 'none')
            self.core.unregister_ui_section('support_model_settings')
            self.core.unregister_ui_section('support_model_type_selector')

    def _setup_qt(self):
        self._support_frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self._support_frame)
        type_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(type_row)
        type_row.addWidget(self._qtwidgets.QLabel('Support type'))
        self.support_model_type_selector = self._qtwidgets.QComboBox()
        self.support_model_type_selector.currentIndexChanged.connect(lambda index=0: self.core.emit_event('support-model-changed'))
        type_row.addWidget(self.support_model_type_selector)
        self.support_settings_box = self._qtwidgets.QWidget()
        self.support_settings_layout = self._qtwidgets.QVBoxLayout(self.support_settings_box)
        layout.addWidget(self.support_settings_box)
        common_grid = self._qtwidgets.QFormLayout()
        layout.addLayout(common_grid)
        self.grid_thickness = self._qtwidgets.QDoubleSpinBox()
        self.grid_thickness.setRange(0.001, 1000000)
        self.grid_thickness.setDecimals(4)
        self.grid_thickness.setValue(0.5)
        self.grid_height = self._qtwidgets.QDoubleSpinBox()
        self.grid_height.setRange(0.001, 1000000)
        self.grid_height.setDecimals(4)
        self.grid_height.setValue(0.5)
        common_grid.addRow('Thickness', self.grid_thickness)
        common_grid.addRow('Height', self.grid_height)
        for control in (self.grid_thickness, self.grid_height):
            control.valueChanged.connect(lambda value=0: self.core.emit_event('support-model-changed'))
        self.create_button = self._qtwidgets.QPushButton('Create Support Model')
        self.create_button.clicked.connect(self._add_support_model)
        layout.addWidget(self.create_button)
        self.core.register_ui('model_handling', 'Support', self._support_frame, 0)

        def add_support_model_type(obj, name, **extra_args):
            self.support_model_type_selector.addItem(name, obj)
            if self.support_model_type_selector.count() == 1:
                self.support_model_type_selector.setCurrentIndex(0)

        def clear_support_model_type_selector():
            self.support_model_type_selector.clear()

        def get_support_model_type():
            return self.support_model_type_selector.currentData()

        def set_support_model_type(model_type):
            index = self.support_model_type_selector.findData(model_type)
            self.support_model_type_selector.setCurrentIndex(index)
        self.core.register_ui_section('support_model_type_selector', add_support_model_type, clear_support_model_type_selector)
        self.core.register_ui('support_model_type_selector', 'none', 'none', weight=-100)

        def add_support_model_settings(obj, name, **extra_args):
            if hasattr(obj, 'get_widget'):
                obj = obj.get_widget()
            if isinstance(obj, self._qtwidgets.QWidget):
                self.support_settings_layout.addWidget(obj)

        def clear_support_model_settings():
            while self.support_settings_layout.count():
                item = self.support_settings_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)
        self.core.register_ui_section('support_model_settings', add_support_model_settings, clear_support_model_settings)
        self.core.add_item('support_model_type', get_support_model_type, set_support_model_type)
        self.core.add_item('support_grid_thickness', self.grid_thickness.value, self.grid_thickness.setValue)
        self.core.add_item('support_grid_height', self.grid_height.value, self.grid_height.setValue)
        self.core.set('support_grid_thickness', 0.5)
        self.core.set('support_grid_height', 0.5)
        self.core.set('support_grid_type', 'none')
        self.core.register_chain('get_draw_dimension', self.get_draw_dimension)
        self._event_handlers = (('model-change-after', 'support-model-changed'), ('bounds-changed', 'support-model-changed'), ('model-selection-changed', 'support-model-changed'), ('support-model-changed', self.update_support_model))
        self.register_event_handlers(self._event_handlers)
        self._update_widgets()

    def _update_widgets(self):
        models = self.core.get('models').get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._support_frame.setVisible(bool(models))
            grid_type = self.core.get('support_model_type')
            self.support_settings_box.setVisible(grid_type != 'none')
            self.create_button.setEnabled(grid_type != 'none')
            return
        if models:
            self._support_frame.show()
        else:
            self._support_frame.hide()
        grid_type = self.core.get('support_model_type')
        if grid_type == 'none':
            details_box.hide()
            create_button.set_sensitive(False)
        else:
            details_box.show()
            create_button.set_sensitive(True)

    def _add_support_model(self, widget=None):
        for model_object in self.core.get('current_support_models'):
            self.core.get('models').add_model(model_object.get_dict(), name_template=self.MODEL_NAME_TEMPLATE, color=self.core.get('color_support_preview'))
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.support_model_type_selector.setCurrentIndex(0)

    def get_draw_dimension(self, low, high):
        if not self.core.get('show_support_preview'):
            return
        support_model_objects = self.core.get('current_support_models', [])
        support_models = []
        for model_object in support_model_objects:
            support_model = model_object.get_model()
            if support_model:
                support_models.append(support_model)
        model_box = pycam.Geometry.Model.get_combined_bounds(support_models)
        if model_box is None:
            return
        for index, (mlow, mhigh) in enumerate(zip(model_box.lower, model_box.upper)):
            if low[index] is None or mlow < low[index]:
                low[index] = mlow
            if high[index] is None or mhigh > high[index]:
                high[index] = mhigh

    def update_support_model(self, widget=None):
        old_support_model_objects = self.core.get('current_support_models')
        selected_models = self.core.get('models').get_selected()
        grid_type = self.core.get('support_model_type')
        new_support_model_objects = []
        if grid_type == 'none' or not selected_models:
            new_support_model_objects = []
        else:
            self.core.call_chain('get_support_models', selected_models, new_support_model_objects)
        if old_support_model_objects != new_support_model_objects:
            self.core.set('current_support_models', new_support_model_objects)
            self.core.emit_event('visual-item-updated')
        self._update_widgets()
