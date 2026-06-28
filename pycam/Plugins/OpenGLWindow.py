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
import math
from pycam.Geometry import number, sqrt
from pycam.Geometry.PointUtils import pcross, pmul, pnormalized
import pycam.Geometry.Matrix as Matrix
import pycam.Plugins
VIEWS = {'reset': {'distance': (-1.0, -1.0, 1.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 0.0, 1.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'top': {'distance': (0.0, 0.0, 1.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 1.0, 0.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'bottom': {'distance': (0.0, 0.0, -1.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 1.0, 0.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'left': {'distance': (-1.0, 0.0, 0.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 0.0, 1.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'right': {'distance': (1.0, 0.0, 0.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 0.0, 1.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'front': {'distance': (0.0, -1.0, 0.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 0.0, 1.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}, 'back': {'distance': (0.0, 1.0, 0.0), 'center': (0.0, 0.0, 0.0), 'up': (0.0, 0.0, 1.0), 'znear': 0.01, 'zfar': 10000.0, 'fovy': 30.0}}

class OpenGLWindow(pycam.Plugins.PluginBase):
    CATEGORIES = ['Visualization', 'OpenGL']

    def setup(self):
        if not self._GL:
            self.log.error("Failed to initialize the interactive 3D model view.\nPlease verify that all requirements (especially the Python package for 'OpenGL' - e.g. 'python3-opengl') are installed.")
            return False
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            return self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.core.unregister_ui('main', self.window)
            self.core.unregister_ui('view_menu', self.toggle_3d_action)
            self.core.unregister_ui_section('opengl_window')
            self.unregister_event_handlers(self._event_handlers)
            for name in ('color_background', 'color_tool', 'color_material'):
                self.unregister_color_setting(name)
            for name in ('show_directions',):
                self.unregister_display_item(name)
            self.core.set('register_color', None)
            self.core.set('unregister_color', None)
            self.core.set('register_display_item', None)
            self.core.set('unregister_display_item', None)
        self.clear_state_items()

    def _setup_qt(self):
        from PySide6 import QtOpenGLWidgets

        class PycamOpenGLWidget(QtOpenGLWidgets.QOpenGLWidget):

            def __init__(qt_self, owner):
                super().__init__()
                qt_self.owner = owner
                qt_self.setFormat(owner._get_qt_surface_format())
                qt_self.setMinimumSize(480, 320)

            def initializeGL(qt_self):
                qt_self.owner.glsetup()

            def resizeGL(qt_self, width, height):
                qt_self.owner._resize_qt_window(width, height)

            def paintGL(qt_self):
                qt_self.owner.paint_qt()
        self.window = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QVBoxLayout(self.window)
        layout.setContentsMargins(8, 8, 8, 8)
        self.area = PycamOpenGLWidget(self)
        layout.addWidget(self.area)
        self._qt_controls_box = self._qtwidgets.QGroupBox('3D View Options')
        self._qt_controls_layout = self._qtwidgets.QVBoxLayout(self._qt_controls_box)
        layout.addWidget(self._qt_controls_box)
        self._qt_controls_box.hide()
        self.camera = Camera(self.core, lambda: (self.area.width(), self.area.height()), self._GL, self._GLU)
        self.initialized = False
        self.is_visible = True
        self._last_view = VIEWS['reset']
        self._display_items = {}
        self._color_settings = {}
        self.core.register_ui('main', '3D View', self.window, weight=-100)
        self.toggle_3d_action = self._qtgui.QAction('3D View', None)
        self.toggle_3d_action.setCheckable(True)
        self.toggle_3d_action.setChecked(True)
        self.toggle_3d_action.triggered.connect(self.toggle_3d_view)
        self.core.register_ui('view_menu', 'ViewOpenGL', self.toggle_3d_action, -20)
        for name, default in (('view_light', True), ('view_shadow', True), ('view_polygon', True), ('view_perspective', True), ('opengl_cache_enable', True)):
            self.core.add_item(name)
            self.core.set(name, default)
        self.core.add_item('tool_progress_max_fps')
        self.core.set('tool_progress_max_fps', 30.0)
        self.core.set('register_color', self.register_color_setting)
        self.core.set('unregister_color', self.unregister_color_setting)
        self.core.set('register_display_item', self.register_display_item)
        self.core.set('unregister_display_item', self.unregister_display_item)
        self.core.register_ui_section('opengl_window', self._add_qt_opengl_control, self._clear_qt_opengl_controls)
        for name, label, weight in (('color_background', 'Background', 10), ('color_material', 'Material', 80)):
            self.register_color_setting(name, label, weight)
        self.register_display_item('show_directions', 'Show Directions', 80)
        self._event_handlers = (('visual-item-updated', self.update_view), ('visualization-state-changed', self._update_widgets), ('model-list-changed', self._restore_latest_view))
        self.register_event_handlers(self._event_handlers)
        self.core.emit_event('visual-item-updated')
        return True

    def _get_qt_surface_format(self):
        gl_format = self._qtgui.QSurfaceFormat()
        gl_format.setVersion(2, 1)
        gl_format.setRenderableType(self._qtgui.QSurfaceFormat.RenderableType.OpenGL)
        gl_format.setProfile(self._qtgui.QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
        gl_format.setDepthBufferSize(24)
        gl_format.setStencilBufferSize(8)
        return gl_format

    def _add_qt_opengl_control(self, item, name, **extra_args):
        if hasattr(item, 'get_widget'):
            item = item.get_widget()
        if not isinstance(item, self._qtwidgets.QWidget):
            return
        self._qt_controls_layout.addWidget(item)
        self._qt_controls_box.show()

    def _clear_qt_opengl_controls(self):
        while self._qt_controls_layout.count():
            item = self._qt_controls_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        self._qt_controls_box.hide()

    def update_view(self, widget=None, data=None):
        if self.is_visible:
            self.trigger_rendering()

    def _update_widgets(self):
        self.toggle_3d_action.setChecked(self.is_visible)

    def register_display_item(self, name, label, weight=100):
        if name in self._display_items:
            self.log.debug("Tried to register display item '%s' twice", name)
            return
        self._display_items[name] = {'name': name, 'label': label, 'weight': weight}
        self.core.add_item(name)
        if self.core.get(name) is None:
            self.core.set(name, True)
        self.register_state_item(
            'settings/view/items/%s' % name,
            lambda name=name: self.core.get(name),
            lambda value, name=name: self.core.set(name, value))

    def unregister_display_item(self, name):
        if name not in self._display_items:
            self.log.info('Failed to unregister unknown display item: %s', name)
            return
        self.unregister_state_item(
            'settings/view/items/%s' % name,
            lambda name=name: self.core.get(name),
            lambda value, name=name: self.core.set(name, value))
        del self._display_items[name]

    def _rebuild_display_items(self):
        pass

    def register_color_setting(self, name, label, weight=100):
        if name in self._color_settings:
            self.log.debug("Tried to register color '%s' twice", name)
            return
        default = self.core.get(name) or {'red': 0.0, 'green': 0.0, 'blue': 0.0, 'alpha': 1.0}
        self._color_settings[name] = {'name': name, 'label': label, 'weight': weight}
        self.core.add_item(name)
        self.core.set(name, default)
        self.register_state_item(
            'settings/view/colors/%s' % name,
            lambda name=name: self.core.get(name),
            lambda value, name=name: self.core.set(name, value))

    def unregister_color_setting(self, name):
        if name not in self._color_settings:
            self.log.debug('Failed to unregister unknown color item: %s', name)
            return
        self.unregister_state_item(
            'settings/view/colors/%s' % name,
            lambda name=name: self.core.get(name),
            lambda value, name=name: self.core.set(name, value))
        del self._color_settings[name]

    def _rebuild_color_settings(self):
        pass

    def toggle_3d_view(self, widget=None, value=None):
        current_state = self.is_visible
        if value is None:
            new_state = not current_state
        else:
            new_state = value
        if new_state == current_state:
            return
        elif new_state:
            if self.is_visible:
                self.reset_view()
            else:
                self.show()
        else:
            self.hide()

    def show(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.is_visible = True
            self.window.show()
            return
        self.is_visible = True
        self.window.move(*self._position)
        self.window.show()

    def hide(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.is_visible = False
            self.window.hide()
            return
        self.is_visible = False
        self._position = self.window.get_position()
        self.window.hide()

    def key_handler(self, widget=None, event=None):
        if event is None:
            return
        try:
            keyval = getattr(event, 'keyval')
            get_state = getattr(event, 'get_state')
            key_string = getattr(event, 'string')
        except AttributeError:
            return
        if key_string and key_string in '1234567':
            self._last_view = None
            names = ['reset', 'front', 'back', 'left', 'right', 'top', 'bottom']
            index = '1234567'.index(key_string)
            self.rotate_view(view=VIEWS[names[index]])
            self.trigger_rendering()
        elif key_string in ('i', 'm', 's', 'p'):
            if key_string == 'i':
                key = 'view_light'
            elif key_string == 'm':
                key = 'view_polygon'
            elif key_string == 's':
                key = 'view_shadow'
            elif key_string == 'p':
                key = 'view_perspective'
            else:
                key = None
            self.core.set(key, not self.core.get(key))
            self.glsetup()
            self.trigger_rendering()
        elif key_string in ('+', '-'):
            self._last_view = None
            if key_string == '+':
                self.camera.zoom_in()
            else:
                self.camera.zoom_out()
            self.trigger_rendering()
        elif keyval in move_keys_dict.keys():
            self._last_view = None
            move_x, move_y = move_keys_dict[keyval]
            self.camera.shift_view(x_dist=move_x, y_dist=move_y)
            self.trigger_rendering()
        else:
            self.log.debug('Unhandled key pressed: %s (%s)', keyval, get_state())

    def glsetup(self, widget=None):
        GL = self._GL
        GLUT = self._GLUT
        if self.core.get('gui_backend') != 'qt' and (not GLUT.glutInit):
            self.log.error("Failed to execute 'GLUT.glutInit': probably you need to install theC library providing GLUT functions (e.g. 'freeglut3-dev' or 'freeglut-devel'). OpenGL visualization is disabled.")
            return
        if self.core.get('gui_backend') != 'qt':
            GLUT.glutInit()
            GLUT.glutInitDisplayMode(GLUT.GLUT_RGBA | GLUT.GLUT_DOUBLE | GLUT.GLUT_DEPTH | GLUT.GLUT_MULTISAMPLE | GLUT.GLUT_ALPHA | GLUT.GLUT_ACCUM)
        if self.core.get('view_shadow'):
            pass
        GL.glShadeModel(GL.GL_SMOOTH)
        bg_col = self.core.get('color_background')
        GL.glClearColor(bg_col['red'], bg_col['green'], bg_col['blue'], 1.0)
        GL.glHint(GL.GL_PERSPECTIVE_CORRECTION_HINT, GL.GL_NICEST)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDepthFunc(GL.GL_LESS)
        GL.glCullFace(GL.GL_BACK)
        GL.glEnable(GL.GL_CULL_FACE)
        GL.glEnable(GL.GL_LINE_SMOOTH)
        GL.glHint(GL.GL_LINE_SMOOTH_HINT, GL.GL_NICEST)
        GL.glHint(GL.GL_POLYGON_SMOOTH_HINT, GL.GL_NICEST)
        GL.glLineWidth(0.8)
        GL.glEnable(GL.GL_POLYGON_OFFSET_FILL)
        GL.glPolygonOffset(1.0, 1.0)
        GL.glMaterial(GL.GL_FRONT_AND_BACK, GL.GL_SPECULAR, (1.0, 1.0, 1.0, 1.0))
        GL.glMaterial(GL.GL_FRONT_AND_BACK, GL.GL_SHININESS, 100.0)
        if self.core.get('view_polygon'):
            GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_FILL)
        else:
            GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_LINE)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        if self.core.get('gui_backend') == 'qt':
            width, height = (self.area.width(), self.area.height())
        GL.glViewport(0, 0, width, height)
        GL.glLightModeli(GL.GL_LIGHT_MODEL_LOCAL_VIEWER, GL.GL_TRUE)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_AMBIENT, (0.3, 0.3, 0.3, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, (0.8, 0.8, 0.8, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_SPECULAR, (0.1, 0.1, 0.1, 1.0))
        GL.glEnable(GL.GL_LIGHT0)
        v = self.camera.view
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_SPOT_DIRECTION, (v['center'][0], v['center'][1], v['center'][2]))
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_AMBIENT, (0.3, 0.3, 0.3, 1.0))
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_DIFFUSE, (0.9, 0.9, 0.9, 1.0))
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_SPECULAR, (1.0, 1.0, 1.0, 1.0))
        GL.glEnable(GL.GL_LIGHT1)
        if self.core.get('view_light'):
            GL.glEnable(GL.GL_LIGHTING)
        else:
            GL.glDisable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_NORMALIZE)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_SPECULAR)
        GL.glEnable(GL.GL_COLOR_MATERIAL)

    def destroy(self, widget=None, data=None):
        self.hide()
        self.core.emit_event('visualization-state-changed')
        return True

    def _restore_latest_view(self):
        """ this function is called whenever the model list changes

        The function will restore the latest selected view - including
        automatic distance adjustment. The latest view is always reset to
        None, if any manual change (e.g. panning via mouse or keyboard)
        occurred.
        """
        if self._last_view:
            self.rotate_view(view=self._last_view)

    def context_menu_handler(self, widget, event):
        if event.button == self.mouse['pressed_button'] == self.BUTTON_RIGHT and self.context_menu and (event.get_time() - self.mouse['pressed_timestamp'] < 300) and (abs(event.x - self.mouse['pressed_pos'][0]) < 3) and (abs(event.y - self.mouse['pressed_pos'][1]) < 3):
            self.context_menu.popup(None, None, None, None, event.button, int(event.get_time()))

    def scroll_handler(self, widget, event):
        """ handle events of the scroll wheel

        shift key: horizontal pan instead of vertical
        control key: zoom
        """
        remember_last_view = self._last_view
        self._last_view = None
        try:
            modifier_state = event.get_state()
        except AttributeError:
            return
        self._last_view = remember_last_view
        return
        self.trigger_rendering()

    def mouse_press_handler(self, widget, event):
        self.mouse['pressed_timestamp'] = event.get_time()
        self.mouse['pressed_button'] = event.button
        self.mouse['pressed_pos'] = (event.x, event.y)
        self.mouse_handler(widget, event)

    def mouse_handler(self, widget, event):
        x, y, state = (event.x, event.y, event.state)
        if self.mouse['button'] is None:
            if state & self.BUTTON_ZOOM or state & self.BUTTON_ROTATE or state & self.BUTTON_MOVE:
                self.mouse['button'] = state
                self.mouse['start_pos'] = [x, y]
        elif event.get_time() - self.mouse['event_timestamp'] < 40:
            return
        elif state & self.mouse['button'] & self.BUTTON_ZOOM:
            self._last_view = None
            start_x, start_y = self.mouse['start_pos']
            self.mouse['start_pos'] = [x, y]
            scale = 1 - 0.01 * (x - start_x + (start_y - y))
            if scale < 0.01:
                scale = 0.01
            elif scale > 100:
                scale = 100
            self.camera.scale_distance(scale)
            self.trigger_rendering()
        elif state & self.mouse['button'] & self.BUTTON_MOVE or state & self.mouse['button'] & self.BUTTON_ROTATE:
            self._last_view = None
            start_x, start_y = self.mouse['start_pos']
            self.mouse['start_pos'] = [x, y]
            if state & self.BUTTON_MOVE:
                low, high = ([None, None, None], [None, None, None])
                self.core.call_chain('get_draw_dimension', low, high)
                max_dim = max(((v_high or 0) - (v_low or 0) for v_high, v_low in zip(high, low)))
                if max_dim == 0:
                    max_dim = 10
                self.camera.move_camera_by_screen(x - start_x, y - start_y, max_dim)
            else:
                self.camera.rotate_camera_by_screen(start_x, start_y, x, y)
            self.trigger_rendering()
        else:
            self.mouse['button'] = None
            self.trigger_rendering()
        self.mouse['event_timestamp'] = event.get_time()

    def rotate_view(self, widget=None, view=None):
        if view:
            self._last_view = view.copy()
        self.camera.set_view(view)
        self.trigger_rendering()

    def reset_view(self):
        self.rotate_view(view=None)
        self.trigger_rendering()

    def _resize_window(self, widget, width, height, data=None):
        self.trigger_rendering()

    def _resize_qt_window(self, width, height):
        self.trigger_rendering()

    def paint_qt(self):
        if not self.initialized:
            self.glsetup()
            self.initialized = True
        GL = self._GL
        prev_mode = GL.glGetIntegerv(GL.GL_MATRIX_MODE)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        bg_col = self.core.get('color_background')
        GL.glClearColor(bg_col['red'], bg_col['green'], bg_col['blue'], 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        self.camera.position_camera()
        v = self.camera.view
        lightpos = (v['center'][0] + v['distance'][0], v['center'][1] + v['distance'][1], v['center'][2] + v['distance'][2])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, lightpos)
        self.core.emit_event('visualize-items')
        GL.glMatrixMode(prev_mode)
        GL.glFlush()

    def paint(self, widget=None, data=None):
        if not self.initialized:
            self.glsetup()
            self.initialized = True
        GL = self._GL
        prev_mode = GL.glGetIntegerv(GL.GL_MATRIX_MODE)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        bg_col = self.core.get('color_background')
        GL.glClearColor(bg_col['red'], bg_col['green'], bg_col['blue'], 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        self.camera.position_camera()
        v = self.camera.view
        lightpos = (v['center'][0] + v['distance'][0], v['center'][1] + v['distance'][1], v['center'][2] + v['distance'][2])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, lightpos)
        self.core.emit_event('visualize-items')
        GL.glMatrixMode(prev_mode)
        GL.glFlush()
        return True

    def trigger_rendering(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.area.update()

class Camera:

    def __init__(self, core, get_dim_func, import_gl, import_glu):
        self._GL = import_gl
        self._GLU = import_glu
        self.view = None
        self.core = core
        self._get_dim_func = get_dim_func
        self.set_view(self.view)

    def set_view(self, view=None):
        if view is None:
            self.view = VIEWS['reset'].copy()
        else:
            self.view = view.copy()
        self.center_view()
        self.auto_adjust_distance()

    def _get_low_high_dims(self):
        low, high = ([None, None, None], [None, None, None])
        self.core.call_chain('get_draw_dimension', low, high)
        return (low, high)

    def center_view(self):
        center = []
        low, high = self._get_low_high_dims()
        if None in low or None in high:
            center = [0, 0, 0]
        else:
            for index in range(3):
                center.append((low[index] + high[index]) / 2)
        self.view['center'] = center

    def auto_adjust_distance(self):
        v = self.view
        low_high = list(zip(*self._get_low_high_dims()))
        if (None, None) in low_high:
            return
        max_dim = max([high - low for low, high in low_high])
        distv = pnormalized((v['distance'][0], v['distance'][1], v['distance'][2]))
        distv = pmul(distv, max_dim * 1.25 / number(math.sin(v['fovy'] / 2)))
        self.view['distance'] = distv
        self.view['zfar'] = 100 * max_dim

    def scale_distance(self, scale):
        if scale != 0:
            scale = number(scale)
            dist = self.view['distance']
            self.view['distance'] = (scale * dist[0], scale * dist[1], scale * dist[2])

    def get(self, key, default=None):
        if self.view is not None and key in self.view:
            return self.view[key]
        else:
            return default

    def set(self, key, value):
        self.view[key] = value

    def move_camera_by_screen(self, x_move, y_move, max_model_shift):
        """ move the camera according to a mouse movement
        @type x_move: int
        @value x_move: movement of the mouse along the x axis
        @type y_move: int
        @value y_move: movement of the mouse along the y axis
        @type max_model_shift: float
        @value max_model_shift: maximum shifting of the model view (e.g. for
            x_move == screen width)
        """
        factors_x, factors_y = self._get_axes_vectors()
        width, height = self._get_screen_dimensions()
        win_x_rel = -2 * x_move / float(width) / math.sin(self.view['fovy'])
        win_y_rel = -2 * y_move / float(height) / math.sin(self.view['fovy'])
        distance_vector = self.get('distance')
        distance = float(sqrt(sum([dim ** 2 for dim in distance_vector])))
        win_x_rel *= math.cos(win_x_rel / distance) ** 20
        win_y_rel *= math.cos(win_y_rel / distance) ** 20
        old_center = self.view['center']
        new_center = []
        for i in range(3):
            new_center.append(old_center[i] + max_model_shift * (number(win_x_rel) * factors_x[i] + number(win_y_rel) * factors_y[i]))
        self.view['center'] = tuple(new_center)

    def rotate_camera_by_screen(self, start_x, start_y, end_x, end_y):
        factors_x, factors_y = self._get_axes_vectors()
        width, height = self._get_screen_dimensions()
        rot_x_factor = 2.0 * start_x / width - 1
        rot_y_factor = 2.0 * start_y / height - 1
        xdiff = end_x - start_x
        ydiff = end_y - start_y
        if rot_x_factor < 0:
            ydiff = -ydiff
        if rot_y_factor > 0:
            xdiff = -xdiff
        rot_x_angle = rot_x_factor * math.pi * ydiff / height
        rot_y_angle = rot_y_factor * math.pi * xdiff / width
        original_distance = self.view['distance']
        original_up = self.view['up']
        y_rot_matrix = Matrix.get_rotation_matrix_axis_angle(factors_y, rot_y_angle)
        new_distance = Matrix.multiply_vector_matrix(original_distance, y_rot_matrix)
        new_up = Matrix.multiply_vector_matrix(original_up, y_rot_matrix)
        x_rot_matrix = Matrix.get_rotation_matrix_axis_angle(factors_x, rot_x_angle)
        new_distance = Matrix.multiply_vector_matrix(new_distance, x_rot_matrix)
        new_up = Matrix.multiply_vector_matrix(new_up, x_rot_matrix)
        self.view['distance'] = new_distance
        self.view['up'] = new_up

    def position_camera(self):
        GL = self._GL
        GLU = self._GLU
        width, height = self._get_screen_dimensions()
        prev_mode = GL.glGetIntegerv(GL.GL_MATRIX_MODE)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        v = self.view
        light_pos = [0, 0, 0]
        low, high = self._get_low_high_dims()
        if None not in low and None not in high:
            for index in range(3):
                light_pos[index] = 2 * (high[index] - low[index])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (light_pos[0], light_pos[1], light_pos[2], 0.0))
        camera_position = (v['center'][0] + v['distance'][0], v['center'][1] + v['distance'][1], v['center'][2] + v['distance'][2])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, (camera_position[0], camera_position[1], camera_position[2], 0.0))
        if self.core.get('view_perspective'):
            GLU.gluPerspective(v['fovy'], (0.0 + width) / height, v['znear'], v['zfar'])
        else:
            distance = math.sqrt(sum([d ** 2 for d in v['distance']]))
            distance *= math.log(math.sqrt(width * height)) / math.log(10)
            sin_factor = math.sin(v['fovy'] / 360.0 * math.pi) * distance
            left = v['center'][0] - sin_factor
            right = v['center'][0] + sin_factor
            top = v['center'][1] + sin_factor
            bottom = v['center'][1] - sin_factor
            near = v['center'][2] - 2 * sin_factor
            far = v['center'][2] + 2 * sin_factor
            GL.glOrtho(left, right, bottom, top, near, far)
        GLU.gluLookAt(camera_position[0], camera_position[1], camera_position[2], v['center'][0], v['center'][1], v['center'][2], v['up'][0], v['up'][1], v['up'][2])
        GL.glMatrixMode(prev_mode)

    def shift_view(self, x_dist=0, y_dist=0):
        obj_dim = []
        low, high = self._get_low_high_dims()
        if None in low or None in high:
            return
        for index in range(3):
            obj_dim.append(high[index] - low[index])
        max_dim = max(obj_dim)
        factor = 50
        self.move_camera_by_screen(x_dist * factor, y_dist * factor, max_dim)

    def zoom_in(self):
        self.scale_distance(sqrt(0.5))

    def zoom_out(self):
        self.scale_distance(sqrt(2))

    def _get_screen_dimensions(self):
        return self._get_dim_func()

    def _get_axes_vectors(self):
        """calculate the model vectors along the screen's x and y axes"""
        v_up = self.view['up']
        factors_y = (number(v_up[0]), number(v_up[1]), number(v_up[2]))
        distv = self.view['distance']
        distv = pnormalized((distv[0], distv[1], distv[2]))
        factors_x = pnormalized(pcross(distv, (v_up[0], v_up[1], v_up[2])))
        return (factors_x, factors_y)
