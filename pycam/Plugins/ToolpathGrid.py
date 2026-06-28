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

class ToolpathGrid(pycam.Plugins.PluginBase):
    DEPENDS = ['Toolpaths']
    CATEGORIES = ['Toolpath']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.core.unregister_event('toolpath-selection-changed', self._update_widgets)
            self.core.unregister_ui('toolpath_handling', self._frame)

    def _setup_qt(self):
        self._frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QGridLayout(self._frame)
        self.grid_controls = {}
        for row, (name, label, default, minimum, decimals) in enumerate((('GridXCount', 'X count', 1, 1, 0), ('GridXDistance', 'X spacing', 0, -1000000, 4), ('GridYCount', 'Y count', 1, 1, 0), ('GridYDistance', 'Y spacing', 0, -1000000, 4))):
            layout.addWidget(self._qtwidgets.QLabel(label), row, 0)
            if decimals:
                control = self._qtwidgets.QDoubleSpinBox()
                control.setDecimals(decimals)
            else:
                control = self._qtwidgets.QSpinBox()
            control.setRange(minimum, 1000000)
            control.setValue(default)
            control.valueChanged.connect(self._update_widgets)
            layout.addWidget(control, row, 1)
            self.grid_controls[name] = control
        self.x_width_label = self._qtwidgets.QLabel('')
        self.y_width_label = self._qtwidgets.QLabel('')
        layout.addWidget(self._qtwidgets.QLabel('X width'), 4, 0)
        layout.addWidget(self.x_width_label, 4, 1)
        layout.addWidget(self._qtwidgets.QLabel('Y width'), 5, 0)
        layout.addWidget(self.y_width_label, 5, 1)
        button = self._qtwidgets.QPushButton('Create Grid')
        button.clicked.connect(self.create_toolpath_grid)
        layout.addWidget(button, 6, 0, 1, 2)
        self.core.register_ui('toolpath_handling', 'Clone grid', self._frame, 30)
        self.core.register_event('toolpath-selection-changed', self._update_widgets)
        self._update_widgets()

    def _get_toolpaths_dim(self, toolpaths):
        """ calculate the maximum dimensions for x and y of all toolpaths """
        paths = [path for path in (tp.get_toolpath() for tp in toolpaths) if path]
        if paths:
            maxx = max([path.maxx for path in paths])
            minx = min([path.minx for path in paths])
            maxy = max([path.maxy for path in paths])
            miny = min([path.miny for path in paths])
            return (maxx - minx, maxy - miny)
        else:
            return (None, None)

    def _update_widgets(self, widget=None):
        toolpaths = self.core.get('toolpaths').get_selected()
        if toolpaths:
            x_dim, y_dim = self._get_toolpaths_dim(toolpaths)
        if toolpaths and x_dim is not None and (y_dim is not None):
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                x_count = self.grid_controls['GridXCount'].value()
                x_space = self.grid_controls['GridXDistance'].value()
                y_count = self.grid_controls['GridYCount'].value()
                y_space = self.grid_controls['GridYDistance'].value()
            x_width = x_dim * x_count + x_space * (x_count - 1)
            y_width = y_dim * y_count + y_space * (y_count - 1)
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                self.x_width_label.setText('%g%s' % (x_width, self.core.get('unit_string')))
                self.y_width_label.setText('%g%s' % (y_width, self.core.get('unit_string')))
            self._frame.show()
        else:
            self._frame.hide()

    def create_toolpath_grid(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            x_count = int(self.grid_controls['GridXCount'].value())
            y_count = int(self.grid_controls['GridYCount'].value())
            x_space = self.grid_controls['GridXDistance'].value()
            y_space = self.grid_controls['GridYDistance'].value()
        for toolpath in self.core.get('toolpaths').get_selected():
            toolpath.append_transformation({'action': 'clone', 'offset': [x_space, 0, 0], 'clone_count': x_count})
            toolpath.append_transformation({'action': 'clone', 'offset': [0, y_space, 0], 'clone_count': y_count})
