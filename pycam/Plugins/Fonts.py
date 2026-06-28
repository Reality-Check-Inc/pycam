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
import os
import re
from pycam.Geometry.Letters import TEXT_ALIGN_LEFT, TEXT_ALIGN_CENTER, TEXT_ALIGN_RIGHT
import pycam.Plugins
import pycam.Utils.FontCache
from pycam.Utils.locations import get_font_dir

class Fonts(pycam.Plugins.PluginBase):
    DEPENDS = ['Clipboard']
    CATEGORIES = ['Fonts']

    def setup(self):
        self._fonts_cache = pycam.Utils.FontCache.FontCache(get_font_dir(), core=self.core)
        self.core.set('fonts', self._fonts_cache)
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.font_dialog_window.hide()
            self.core.unregister_ui('edit_menu', None)
            self.unregister_qt_action('edit_menu', self.font_action)
        del self.core['fonts']

    def _setup_qt(self):
        self.font_dialog_window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self.font_dialog_window.setWindowTitle('Text From Font')
        self.font_dialog_window.resize(520, 420)
        layout = self._qtwidgets.QVBoxLayout(self.font_dialog_window)
        form = self._qtwidgets.QFormLayout()
        layout.addLayout(form)
        self.font_selector = self._qtwidgets.QComboBox()
        sorted_keys = list(self._fonts_cache.get_font_names())
        sorted_keys.sort(key=lambda x: x.upper())
        self.font_selector.addItems(sorted_keys)
        form.addRow('Font', self.font_selector)
        self.font_text = self._qtwidgets.QTextEdit()
        self.font_text.setPlainText('PyCAM')
        layout.addWidget(self.font_text)
        self.side_skew = self._qtwidgets.QDoubleSpinBox()
        self.side_skew.setRange(-1000, 1000)
        self.side_skew.setDecimals(4)
        self.character_spacing = self._qtwidgets.QDoubleSpinBox()
        self.character_spacing.setRange(0.001, 1000)
        self.character_spacing.setDecimals(4)
        self.character_spacing.setValue(1.0)
        self.line_spacing = self._qtwidgets.QDoubleSpinBox()
        self.line_spacing.setRange(0.001, 1000)
        self.line_spacing.setDecimals(4)
        self.line_spacing.setValue(1.0)
        form.addRow('Side skew', self.side_skew)
        form.addRow('Character spacing', self.character_spacing)
        form.addRow('Line spacing', self.line_spacing)
        self.align_choice = self._qtwidgets.QComboBox()
        for label, value in (('Left', TEXT_ALIGN_LEFT), ('Center', TEXT_ALIGN_CENTER), ('Right', TEXT_ALIGN_RIGHT)):
            self.align_choice.addItem(label, value)
        form.addRow('Alignment', self.align_choice)
        self.preview_label = self._qtwidgets.QLabel('')
        self.preview_label.setWordWrap(True)
        layout.addWidget(self.preview_label)
        button_row = self._qtwidgets.QHBoxLayout()
        layout.addLayout(button_row)
        import_button = self._qtwidgets.QPushButton('Import')
        export_button = self._qtwidgets.QPushButton('Export')
        copy_button = self._qtwidgets.QPushButton('Copy')
        close_button = self._qtwidgets.QPushButton('Close')
        import_button.clicked.connect(self.import_from_font_dialog)
        export_button.clicked.connect(self.export_from_font_dialog)
        copy_button.clicked.connect(self.copy_font_dialog_to_clipboard)
        close_button.clicked.connect(lambda checked=False: self.toggle_font_dialog_window(state=False))
        for button in (import_button, export_button, copy_button):
            button_row.addWidget(button)
        button_row.addStretch(1)
        button_row.addWidget(close_button)
        self.font_dialog_window.finished.connect(lambda result=0: self.toggle_font_dialog_window(state=False))
        for widget in (self.font_selector, self.side_skew, self.character_spacing, self.line_spacing, self.align_choice):
            signal = widget.currentIndexChanged if hasattr(widget, 'currentIndexChanged') else widget.valueChanged
            signal.connect(self.update_font_dialog_preview)
        self.font_text.textChanged.connect(self.update_font_dialog_preview)
        self.font_action = self._qtgui.QAction('Text From Font', self.core.get('main_window'))
        self.font_action.setShortcut(self._qtgui.QKeySequence('Ctrl+Shift+T'))
        self.font_action.triggered.connect(self.toggle_font_dialog_window)
        self.core.register_ui('edit_menu', 'ShowFontDialogSeparator', None, 55)
        self.register_qt_action('edit_menu', self.font_action, 'Text From Font', 60)
        self._font_dialog_window_visible = False
        self._font_dialog_window_position = None
        self.update_font_dialog_preview()

    def toggle_font_dialog_window(self, widget=None, event=None, state=None):
        if state is None:
            state = event
        if state is None:
            state = not self._font_dialog_window_visible
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            if state:
                if len(self._fonts_cache) > 0:
                    self.font_dialog_window.show()
                    self.font_dialog_window.raise_()
                    self._font_dialog_window_visible = True
                else:
                    self.log.error('No fonts were found on your system. Please check the Log Window for details.')
            else:
                self.font_dialog_window.hide()
                self._font_dialog_window_visible = False
            return True
        return True

    def _get_text_from_input(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self.font_text.toPlainText()
        text_buffer = input_field.get_buffer()
        text = text_buffer.get_text(text_buffer.get_start_iter(), text_buffer.get_end_iter())
        return text.decode('utf-8')

    def get_font_dialog_text_rendered(self):
        text = self._get_text_from_input()
        if text:
            if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
                skew = self.side_skew.value()
                line_space = self.line_spacing.value()
                pitch = self.character_spacing.value()
                align = self.align_choice.currentData()
                font_name = self.font_selector.currentText()
            charset = self._fonts_cache.get_font(font_name)
            return charset.render(text, skew=skew, line_spacing=line_space, pitch=pitch, align=align)
        else:
            return None

    def import_from_font_dialog(self, widget=None):
        text_model = self.get_font_dialog_text_rendered()
        name = 'Text ' + re.sub('\\W', '', self._get_text_from_input())[:10]
        model_params = {'source': {'type': 'object', 'data': text_model.get_dump()}}
        self.core.get('models').add_model(model_params, name=name)
        self.toggle_font_dialog_window()

    def export_from_font_dialog(self, widget=None):
        text_model = self.get_font_dialog_text_rendered()
        if text_model and text_model.maxx is not None:
            self.save_model(model=text_model, store_filename=False)

    def copy_font_dialog_to_clipboard(self, widget=None):
        text_model = self.get_font_dialog_text_rendered()
        if text_model and text_model.maxx is not None:
            text_buffer = StringIO()
            text_model.export(unit=self.core.get('unit')).write(text_buffer)
            text_buffer.seek(0)
            text = text_buffer.read()
            self.core.get('clipboard-set')(text, targets='svg')

    def update_font_dialog_preview(self, widget=None, event=None):
        if not self.font_selector:
            return
        if len(self._fonts_cache) == 0:
            return
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            font_name = self.font_selector.currentText()
            font = self._fonts_cache.get_font(font_name)
            text_model = self.get_font_dialog_text_rendered()
            authors = os.linesep.join(font.get_authors())
            if text_model and text_model.maxx is not None:
                size = '%g x %g' % (text_model.maxx - text_model.minx, text_model.maxy - text_model.miny)
            else:
                size = 'empty'
            self.preview_label.setText('Authors: %s%sRendered size: %s' % (authors, os.linesep, size))
            return
        font_name = self.font_selector.get_active_text()
        font = self._fonts_cache.get_font(font_name)
        final_drawing_area = preview_widget.window
        text_model = self.get_font_dialog_text_rendered()
        x, y, width, height = preview_widget.get_allocation()
        drawing_area.draw_rectangle(preview_widget.get_style().white_gc, True, 0, 0, width, height)
        if text_model and text_model.maxx is not None and (text_model.maxx > text_model.minx):
            border = 3
            x_fac = (width - 1 - 2 * border) / (text_model.maxx - text_model.minx)
            y_fac = (height - 1 - 2 * border) / (text_model.maxy - text_model.miny)
            factor = min(x_fac, y_fac)
            y_offset = int((height - 2 * border - factor * (text_model.maxy - text_model.miny)) // 2)
            gc = drawing_area.new_gc()
            if text_model.minx == 0:
                get_virtual_x = lambda x: int(x * factor) + border
            elif text_model.maxx == 0:
                get_virtual_x = lambda x: width + int(x * factor) - 1 - border
            else:
                get_virtual_x = lambda x: int(width / 2.0 + x * factor) - 1 - border
            get_virtual_y = lambda y: -y_offset + height - int((y - text_model.miny) * factor) - 1 - border
            for polygon in text_model.get_polygons():
                draw_points = []
                points = polygon.get_points()
                if polygon.is_closed:
                    points.append(points[0])
                for point in points:
                    x = get_virtual_x(point[0])
                    y = get_virtual_y(point[1])
                    draw_points.append((x, y))
                drawing_area.draw_lines(gc, draw_points)
        final_gc = final_drawing_area.new_gc()
        final_drawing_area.draw_drawable(final_gc, drawing_area, 0, 0, 0, 0, -1, -1)
