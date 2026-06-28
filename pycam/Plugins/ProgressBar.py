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

class ProgressBar(pycam.Plugins.PluginBase):
    CATEGORIES = ['System']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._box = self._qtwidgets.QWidget()
            layout = self._qtwidgets.QHBoxLayout(self._box)
            layout.setContentsMargins(0, 0, 0, 0)
            self._progress_bar = self._qtwidgets.QProgressBar()
            self._progress_bar.setTextVisible(True)
            self._progress_bar.hide()
            self._cancel_button = self._qtwidgets.QPushButton('Cancel')
            self._cancel_button.hide()
            layout.addWidget(self._progress_bar, 1)
            layout.addWidget(self._cancel_button)
            self.core.register_ui('main_window', 'Progress', self._box, 50)
            self.core.add_item('progress', lambda: ProgressQt(self.core, self._progress_bar, self._cancel_button, self.log))
            self.core.add_item('show_toolpath_progress', lambda: True, lambda value: None)
            return True
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.core.unregister_ui('main_window', self._box)
        self.core.set('progress', None)

class ProgressQt:
    _PROGRESS_STACK = []

    def __init__(self, core, progress_bar, cancel_button, log):
        ProgressQt._PROGRESS_STACK.append(self)
        self.core = core
        self.log = log
        self._progress_bar = progress_bar
        self._cancel_button = cancel_button
        self._cancel_requested = False
        self._finished = False
        self._multi_maximum = 0
        self._multi_counter = 0
        self._multi_base_text = ''
        self._last_text = ''
        self._last_percent = None
        self._cancel_button.clicked.connect(self.cancel)
        self._cancel_button.setEnabled(True)
        self._cancel_button.show()
        self._progress_bar.setRange(0, 0)
        self._progress_bar.setFormat('')
        self._progress_bar.show()
        self.core.emit_event('gui-disable')

    def set_multiple(self, count, base_text=None):
        self._multi_base_text = base_text or ''
        self._multi_counter = 0
        self._multi_maximum = count if count > 1 else 0
        if self._multi_maximum:
            self.update_multiple(increment=False)

    def update_multiple(self, increment=True):
        if self._multi_maximum <= 1:
            return
        if increment:
            self._multi_counter += 1
        text = '%s %d/%d' % (self._multi_base_text, self._multi_counter + 1, self._multi_maximum)
        self._progress_bar.setFormat(text)

    def disable_cancel(self):
        self._cancel_button.setEnabled(False)

    def cancel(self, widget=None):
        self._cancel_requested = True

    def finish(self):
        if self._finished:
            self.log.debug("Called progressbar 'finish' twice: %s" % self)
            return
        try:
            ProgressQt._PROGRESS_STACK.remove(self)
        except ValueError:
            pass
        if ProgressQt._PROGRESS_STACK:
            current = ProgressQt._PROGRESS_STACK[-1]
            current.update(text=current._last_text, percent=current._last_percent)
            current.update_multiple(increment=False)
        else:
            self._progress_bar.hide()
            self._cancel_button.hide()
            self.core.emit_event('gui-enable')
        try:
            self._cancel_button.clicked.disconnect(self.cancel)
        except (RuntimeError, TypeError):
            pass
        self._finished = True

    def __del__(self):
        if not self._finished:
            self.finish()

    def update(self, text=None, percent=None):
        if text is not None:
            self._last_text = text
        if percent is not None:
            self._last_percent = percent
            self._progress_bar.setRange(0, 100)
            self._progress_bar.setValue(int(min(max(percent, 0.0), 100.0)))
        elif self._last_percent is None:
            self._progress_bar.setRange(0, 0)
        if text is not None:
            self._progress_bar.setFormat(text)
        self._progress_bar.repaint()
        return self._cancel_requested
