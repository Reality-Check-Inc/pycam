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
from io import StringIO
import pycam.Geometry.Model
import pycam.Importers
import pycam.Plugins
from pycam.Utils.locations import get_all_program_locations
CLIPBOARD_TARGETS = {'dxf': ('image/vnd.dxf',), 'ps': ('application/postscript',), 'stl': ('application/sla',), 'svg': ('image/x-inkscape-svg', 'image/svg+xml')}

class Clipboard(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['System']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.clipboard = self._qtwidgets.QApplication.clipboard()
            self.core.set('clipboard-set', self._copy_text_to_clipboard)
            self.copy_action = self._qtgui.QAction('Copy Model', self.core.get('main_window'))
            self.copy_action.setShortcut(self._qtgui.QKeySequence.StandardKey.Copy)
            self.copy_action.triggered.connect(self.copy_model_to_clipboard)
            self.core.register_ui('edit_menu', 'Copy Model', self.copy_action, 20)
            self.paste_action = self._qtgui.QAction('Paste Model', self.core.get('main_window'))
            self.paste_action.setShortcut(self._qtgui.QKeySequence.StandardKey.Paste)
            self.paste_action.triggered.connect(self.paste_model_from_clipboard)
            self.core.register_ui('edit_menu', 'Paste Model', self.paste_action, 25)
            self._qt_handlers = [(self.clipboard, 'dataChanged', self._update_clipboard_widget)]
            self.register_qt_handlers(self._qt_handlers)
            self._event_handlers = (('model-selection-changed', self._update_clipboard_widget),)
            self.register_event_handlers(self._event_handlers)
            self._update_clipboard_widget()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.unregister_qt_handlers(self._qt_handlers)
            self.core.unregister_ui('edit_menu', self.copy_action)
            self.core.unregister_ui('edit_menu', self.paste_action)
            self.core.set('clipboard-set', None)

    def _get_exportable_models(self):
        models = self.core.get('models').get_selected()
        exportable = []
        for model in models:
            if model.get_model().is_export_supported():
                exportable.append(model)
        return exportable

    def _update_clipboard_widget(self, widget=None, data=None):
        models = self._get_exportable_models()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.copy_action.setEnabled(len(models) > 0)
            data, importer = self._get_data_and_importer_from_clipboard()
            self.paste_action.setEnabled(data is not None)
            return
        data, importer = self._get_data_and_importer_from_clipboard()
        paste_button.set_sensitive(data is not None)

    def _copy_text_to_clipboard(self, text, targets=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.clipboard.setText(text)
            return

    def copy_model_to_clipboard(self, widget=None):
        models = self._get_exportable_models()
        if not models:
            return
        text_buffer = StringIO()

        def same_type(m1, m2):
            return isinstance(m1, pycam.Geometry.Model.ContourModel) == isinstance(m2, pycam.Geometry.Model.ContourModel)
        merged_model = models.pop(0).get_model()
        for model in models:
            other_model = model.get_model()
            if same_type(merged_model, other_model):
                merged_model += other_model
        merged_model.export(unit=self.core.get('unit')).write(text_buffer)
        text_buffer.seek(0)
        is_contour = isinstance(merged_model, pycam.Geometry.Model.ContourModel)
        if is_contour:
            targets = CLIPBOARD_TARGETS['svg']
        else:
            targets = CLIPBOARD_TARGETS['stl']
        self._copy_text_to_clipboard(text_buffer.read(), targets)

    def _get_data_and_importer_from_clipboard(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            text = self.clipboard.text()
            if text:
                for filename in ('foo.svg', 'foo.stl', 'foo.ps', 'foo.dxf'):
                    detected_filetype = pycam.Importers.detect_file_type(filename)
                    if detected_filetype:
                        return (_ClipboardText(text), detected_filetype.importer)
            return (None, None)
        return (None, None)

    def paste_model_from_clipboard(self, widget=None):
        data, importer = self._get_data_and_importer_from_clipboard()
        progress = self.core.get('progress')
        if data:
            progress.update(text='Loading model from clipboard')
            text_buffer = StringIO(data.data)
            model = importer(text_buffer, program_locations=get_all_program_locations(self.core), unit=self.core.get('unit'), fonts_cache=self.core.get('fonts'), callback=progress.update)
            if model:
                models = self.core.get('models')
                self.log.info('Loaded a model from clipboard')
                models.add_model(model, name_template='Pasted model #%d')
            else:
                self.log.warn('Failed to load a model from clipboard')
        else:
            self.log.warn('The clipboard does not contain suitable data')
        progress.finish()

class _ClipboardText:

    def __init__(self, data):
        self.data = data
