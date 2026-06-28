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
import os
import pycam.Plugins
import pycam.Utils

class ModelExport(pycam.Plugins.PluginBase):
    DEPENDS = ['Models']
    CATEGORIES = ['Model', 'Export']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.save_action = self._qtgui.QAction('Save Model', None)
            self.save_action.setShortcut(self._qtgui.QKeySequence.StandardKey.Save)
            self.save_action.triggered.connect(self.save_model)
            self.save_as_action = self._qtgui.QAction('Save Model As...', None)
            self.save_as_action.setShortcut(self._qtgui.QKeySequence.StandardKey.SaveAs)
            self.save_as_action.triggered.connect(self.save_as_model)
            self.core.register_ui('file_menu', 'SaveModel', self.save_action, 20)
            self.core.register_ui('file_menu', 'SaveAsModel', self.save_as_action, 25)
            self._event_handlers = (('model-selection-changed', self._update_widgets),)
            self.register_event_handlers(self._event_handlers)
            self._update_widgets()
        self.core.register_chain('model_export', self._fallback_model_export, weight=1000)
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('file_menu', self.save_action)
            self.core.unregister_ui('file_menu', self.save_as_action)
        self.core.unregister_chain('model_export', self._fallback_model_export)

    def _fallback_model_export(self, models):
        if models:
            self.log.info('Failed to export %d model(s)', len(models))

    def save_model(self, widget=None):
        pass

    def save_as_model(self, widget=None, filename=None):
        selected = self.core.get('models').get_selected(force_list=True)
        self.core.call_chain('model_export', selected)

    def _update_widgets(self):
        models = self.core.get('models').get_selected()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            if models is None:
                models = []
            elif not isinstance(models, (list, tuple)):
                models = [models]
            save_as_possible = len(models) > 0
            self.save_as_action.setEnabled(save_as_possible)
            self.save_action.setEnabled(False)
            return
        save_as_possible = len(models) > 0
        save_possible = False and bool(self.core.last_model_uri and save_as_possible and self.core.last_model_uri.is_writable())
        if save_possible:
            extension = os.path.splitext(self.core.last_model_uri.get_path())[-1].lower()
            if extension[1:] in ('eps', 'ps', 'dxf'):
                save_possible = False

class ModelExportTrimesh(pycam.Plugins.PluginBase):
    DEPENDS = ['ModelExport']

    def setup(self):
        self.core.register_chain('model_export', self.export_trimesh, weight=30)
        return True

    def teardown(self):
        self.core.unregister_chain('model_export', self.export_trimesh)

    def export_trimesh(self, models):
        removal_list = []
        for index, model in enumerate(models):
            if not hasattr(model.get_model(), 'triangles'):
                continue
            type_filter = [('STL models', '*.stl')]
            model_name = model['name']
            filename = self.core.get('get_filename_func')("Save model '%s' to ..." % model_name, mode_load=False, type_filter=type_filter, filename_templates=[])
            if not filename:
                continue
            uri = pycam.Utils.URIHandler(filename)
            if not uri:
                continue
            if not uri.is_local():
                self.log.error('Unable to write file to a non-local destination: %s', uri)
                continue
            try:
                file_in = open(uri.get_local_path(), 'w')
                model.get_model().export(unit=self.core.get('unit')).write(file_in)
                file_in.close()
                removal_list.append(index)
            except IOError as err_msg:
                self.log.error('Failed to save model file: %s', err_msg)
            else:
                self.log.info("Successfully stored '%s' as '%s'.", filename, model_name)
        removal_list.reverse()
        for index in removal_list:
            models.pop(index)

class ModelExportContour(pycam.Plugins.PluginBase):
    DEPENDS = ['ModelExport']

    def setup(self):
        self.core.register_chain('model_export', self.export_contour, weight=40)
        return True

    def teardown(self):
        self.core.unregister_chain('model_export', self.export_contour)

    def export_contour(self, models):
        removal_list = []
        for index, model in enumerate(models):
            if not hasattr(model.get_model(), 'get_polygons'):
                continue
            type_filter = [('SVG models', '*.svg')]
            filename = self.core.get('get_filename_func')("Save model '%s' to ..." % model['name'], mode_load=False, type_filter=type_filter, filename_templates=[])
            if not filename:
                continue
            uri = pycam.Utils.URIHandler(filename)
            if not uri:
                continue
            if not uri.is_local():
                self.log.error('Unable to write file to a non-local destination: %s', uri)
                continue
            try:
                file_in = open(uri.get_local_path(), 'w')
                model.get_model().export(unit=self.core.get('unit')).write(file_in)
                file_in.close()
                removal_list.append(index)
            except IOError as err_msg:
                self.log.error('Failed to save model file: %s', err_msg)
            else:
                self.log.info("Successfully stored '%s' as '%s'.", filename, model['name'])
        removal_list.reverse()
        for index in removal_list:
            models.pop(index)
