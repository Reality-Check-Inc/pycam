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
import datetime
import pycam.Gui.common
import pycam.Plugins

class ToolpathSimulation(pycam.Plugins.PluginBase):
    DEPENDS = ['Toolpaths', 'OpenGLViewToolpath']
    CATEGORIES = ['Toolpath']

    def setup(self):
        self._running = None
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.unregister_event_handlers(self._event_handlers)
            del self.core['show_simulation']
            self.core.unregister_ui('toolpath_handling', self._frame)

    def _setup_qt(self):
        self._frame = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self._frame)
        speed_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(speed_row)
        speed_row.addWidget(self._qtwidgets.QLabel('Speed'))
        self._speed_factor_widget = self._qtwidgets.QDoubleSpinBox()
        self._speed_factor_widget.setRange(0.01, 1000)
        self._speed_factor_widget.setDecimals(2)
        self._speed_factor_widget.setValue(1.0)
        self._speed_factor_widget.valueChanged.connect(self._update_speed_factor_step)
        speed_row.addWidget(self._speed_factor_widget)
        self._progress = self._qtwidgets.QSlider(self._qtcore.Qt.Orientation.Horizontal)
        self._progress.setRange(0, 0)
        self._progress.valueChanged.connect(self._update_toolpath)
        layout.addWidget(self._progress)
        self._timer_widget = self._qtwidgets.QLabel('')
        layout.addWidget(self._timer_widget)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        self._start_button = self._qtwidgets.QPushButton('Start')
        self._pause_button = self._qtwidgets.QPushButton('Pause')
        self._stop_button = self._qtwidgets.QPushButton('Stop')
        self._start_button.clicked.connect(self._start_simulation)
        self._pause_button.clicked.connect(self._pause_simulation)
        self._stop_button.clicked.connect(self._stop_simulation)
        button_row.addWidget(self._start_button)
        button_row.addWidget(self._pause_button)
        button_row.addWidget(self._stop_button)
        self.core.register_ui('toolpath_handling', 'Simulation', self._frame, 25)
        self.core.set('show_simulation', False)
        self._toolpath_moves = None
        self._event_handlers = (('toolpath-selection-changed', self._update_visibility),)
        self.register_event_handlers(self._event_handlers)
        self._update_visibility()
        self._pause_button.setEnabled(False)
        self._stop_button.setEnabled(False)

    def _update_visibility(self):
        toolpaths = self.core.get('toolpaths').get_selected()
        if toolpaths and len(toolpaths) == 1:
            self._frame.show()
        else:
            self._frame.hide()

    def _update_speed_factor_step(self, widget):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            value = self._speed_factor_widget.value()
            new_step = max(0.25, value / 10)
            if self._speed_factor_widget.singleStep() != new_step:
                self._speed_factor_widget.setSingleStep(new_step)
            return
        new_step = max(0.25, widget.get_value() / 10)
        if widget.get_step_increment() != new_step:
            widget.set_step_increment(new_step)

    def _set_progress_upper(self, value):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._progress.setMaximum(int(max(0, round(value * 1000))))

    def _get_progress_upper(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._progress.maximum() / 1000.0
        return self._progress.get_upper()

    def _set_progress_value(self, value):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._progress.setValue(int(max(0, round(value * 1000))))

    def _get_progress_value(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._progress.value() / 1000.0
        return self._progress.get_value()

    def _set_timer_text(self, text):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._timer_widget.setText(text)

    def _start_simulation(self, widget=None):
        if self._running is None:
            toolpaths = self.core.get('toolpaths').get_selected()
            if not toolpaths:
                return
            self._toolpath = toolpaths[0].get_toolpath()
            self._duration = 60 * self._toolpath.get_machine_move_distance_and_time()[1]
            self._set_progress_upper(self._duration)
            self._set_progress_value(0)
            self._toolpath_moves = None
            self.core.set('show_simulation', True)
            self.core.set('current_tool', self._toolpath.tool.get_tool_geometry())
            self._running = True
            interval_ms = int(1000 / self.core.get('tool_progress_max_fps'))
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                self._frame.setEnabled(False)
                for button in (self._start_button, self._pause_button, self._stop_button):
                    button.setEnabled(True)
                self._qtcore.QTimer.singleShot(interval_ms, self._next_timestep_qt)
        else:
            self._running = True
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._start_button.setEnabled(False)
            self._pause_button.setEnabled(True)
            self._stop_button.setEnabled(True)

    def _pause_simulation(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._start_button.setEnabled(True)
            self._pause_button.setEnabled(False)
        self._running = False

    def _stop_simulation(self, widget=None):
        self._running = None
        self.core.set('show_simulation', False)
        self.core.set('toolpath_in_progress', None)
        self.core.set('current_tool', None)
        self._toolpath_moves = None
        self._set_timer_text('')
        self._set_progress_value(0)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._frame.setEnabled(True)
            self._start_button.setEnabled(True)
            self._pause_button.setEnabled(False)
            self._stop_button.setEnabled(False)
        self.core.emit_event('visual-item-updated')

    def _next_timestep_qt(self):
        should_continue = self._next_timestep()
        if should_continue:
            interval_ms = int(1000 / self.core.get('tool_progress_max_fps'))
            self._qtcore.QTimer.singleShot(interval_ms, self._next_timestep_qt)

    def _next_timestep(self):
        if self._running is None:
            return False
        if not self._running:
            return True
        current_value = self._get_progress_value()
        upper_value = self._get_progress_upper()
        if current_value < upper_value:
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                speed_factor = self._speed_factor_widget.value()
            time_step = speed_factor / self.core.get('tool_progress_max_fps')
            new_time = current_value + time_step
            new_time = min(new_time, upper_value)
            if new_time != current_value:
                self._set_progress_value(new_time)
        return True

    def _update_toolpath(self, widget=None):
        upper_value = self._get_progress_upper()
        current_value = self._get_progress_value()
        if self._running is not None and upper_value > 0:
            fraction = current_value / upper_value
            current = datetime.timedelta(seconds=int(current_value))
            complete = datetime.timedelta(seconds=int(upper_value))
            self._set_timer_text('%s / %s' % (current, complete))
            moves = self._toolpath.get_moves(max_time=self._duration * fraction / 60)
            if moves:
                tool = self.core.get('current_tool')
                if tool:
                    last_position = moves[-1][1]
                    tool.moveto(last_position)
            self.core.set('toolpath_in_progress', moves)
            self.core.emit_event('visual-item-updated')
