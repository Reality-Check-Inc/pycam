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

class Units(pycam.Plugins.PluginBase):
    CATEGORIES = ['System']

    def setup(self):
        self._last_unit = 'mm'
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._unit_pref_box = self._qtwidgets.QWidget()
            layout = self._qtwidgets.QFormLayout(self._unit_pref_box)
            layout.setContentsMargins(8, 8, 8, 8)
            self._unit_field = self._qtwidgets.QComboBox()
            self._unit_field.addItems(('mm', 'inch'))
            self._unit_field.currentIndexChanged.connect(self.change_unit_init)
            layout.addRow('Unit:', self._unit_field)
            self.core.register_ui('preferences_general', 'Units', self._unit_pref_box, 20)

            def set_unit(text):
                self._unit_field.setCurrentIndex(0 if text == 'mm' else 1)
                self._last_unit = text

            def get_unit_text():
                return self._unit_field.currentText() or self._last_unit
            self.core.add_item('unit', get_unit_text, set_unit)
            self.core.add_item('unit_string', get_unit_text)
        self.register_state_item('settings/unit', lambda: self.core.get('unit'), lambda value: self.core.set('unit', value))
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.core.unregister_ui('preferences_general', self._unit_pref_box)
        self.clear_state_items()

    def change_unit_init(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._last_unit = self._unit_field.currentText()
            self.core.emit_event('model-change-after')
            return
        model = widget.get_model()
        self._last_unit = model[widget.get_active()][0]
        self.core.emit_event('model-change-after')
