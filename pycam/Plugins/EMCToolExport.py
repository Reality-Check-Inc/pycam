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
import pycam.Exporters.LinuxCNCToolExporter
import pycam.workspace.data_models
FILTER_LINUXCNC_TOOL = (('LinuxCNC tool files', '*.tbl'),)

class LinuxCNCToolExport(pycam.Plugins.PluginBase):
    DEPENDS = ['Tools']
    CATEGORIES = ['Export']

    def setup(self):
        self._last_emc_tool_file = None
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.export_action = self._qtgui.QAction('Export LinuxCNC Tool Table', self.core.get('main_window'))
            self.export_action.triggered.connect(self.export_emc_tools)
            self.core.register_ui('export_menu', 'Export LinuxCNC Tool Table', self.export_action, 80)
            self._event_handlers = (('tool-selection-changed', self._update_emc_tool_button), ('tool-list-changed', self._update_emc_tool_button))
            self.register_event_handlers(self._event_handlers)
            self._update_emc_tool_button()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            self.core.unregister_ui('export_menu', self.export_action)

    def _update_emc_tool_button(self, widget=None):
        exportable = len(pycam.workspace.data_models.Tool.get_collection()) > 0
        if hasattr(self.export_action, 'set_sensitive'):
            self.export_action.set_sensitive(exportable)
        else:
            self.export_action.setEnabled(exportable)

    def export_emc_tools(self, widget=None, filename=None):
        if callable(filename):
            filename = filename()
        if not filename:
            filename = self.core.get('get_filename_func')('Save toolpath to ...', mode_load=False, type_filter=FILTER_LINUXCNC_TOOL, filename_templates=(self._last_emc_tool_file, self.core.get('last_model_filename')))
        if filename:
            self._last_emc_tool_file = filename
            tools_dict = []
            tools = self.core.get('tools')
            for tool in tools:
                tools_dict.append({'name': tool['name'], 'id': tool['id'], 'radius': tool['parameters'].get('radius', 1)})
            export = pycam.Exporters.LinuxCNCToolExporter.LinuxCNCToolExporter(tools_dict)
            text = export.get_tool_definition_string()
            try:
                out = open(filename, 'w')
                out.write(text)
                out.close()
                self.log.info('LinuxCNC tool file written: %s', filename)
            except IOError as err_msg:
                self.log.error('Failed to save LinuxCNC tool file: %s', err_msg)
            else:
                self.core.get('set_last_filename')(filename)
