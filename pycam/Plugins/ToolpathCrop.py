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
import pycam.Gui.ControlsQt as controls

class ToolpathCrop(pycam.Plugins.PluginBase):
    DEPENDS = ['Models', 'Toolpaths']
    CATEGORIES = ['Toolpath']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('toolpath_handling', self._frame)

    def _setup_qt(self):
        self._frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self._frame)
        self.models_widget = controls.InputTable([], change_handler=self._update_widgets)
        layout.addWidget(self.models_widget.get_widget())
        self.info_label = self._qtwidgets.QLabel('')
        layout.addWidget(self.info_label)
        self.crop_button = self._qtwidgets.QPushButton('Crop Toolpath')
        self.crop_button.clicked.connect(self.crop_toolpath)
        layout.addWidget(self.crop_button)
        self.core.register_ui('toolpath_handling', 'Crop', self._frame, 40)
        self._event_handlers = (('model-list-changed', self._update_models_list), ('toolpath-selection-changed', self._update_visibility))
        self.register_event_handlers(self._event_handlers)
        self._update_models_list()
        self._update_widgets()
        self._update_visibility()

    def _update_models_list(self):
        choices = []
        for model in self.core.get('models').get_all():
            if hasattr(model.get_model(), 'get_polygons'):
                choices.append((model.get_application_value('name', model.get_id()), model))
        self.models_widget.update_choices(choices)

    def _update_visibility(self):
        if self.core.get('toolpaths').get_selected():
            self._frame.show()
        else:
            self._frame.hide()

    def _update_widgets(self, widget=None):
        models = [m.get_model() for m in self.models_widget.get_value()]
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            if not models:
                self.info_label.setText('Hint: select a model')
                self.info_label.show()
                self.crop_button.setEnabled(False)
            else:
                self.info_label.hide()
                self.crop_button.setEnabled(True)
            return
        if not models:
            info_box.show()
            info_label.set_label('Hint: select a model')
            button.set_sensitive(False)
        else:
            info_box.hide()
            button.set_sensitive(True)

    def crop_toolpath(self, widget=None):
        model_ids = [model.get_id() for model in self.models_widget.get_value()]
        for toolpath in self.core.get('toolpaths').get_selected():
            toolpath.append_transformation({'action': 'crop', 'models': model_ids})
