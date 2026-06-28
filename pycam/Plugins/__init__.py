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
import importlib.util
import inspect
import os
import sys
import uuid
import ctypes
from pycam.Utils import get_non_conflicting_name
from pycam.Utils.events import get_event_handler
import pycam.Utils.log
_log = pycam.Utils.log.get_logger()

def _get_plugin_imports():
    result = {key: None for key in ('qtcore', 'qtgui', 'qtwidgets', 'GL', 'GLU', 'GLUT')}
    try:
        from PySide6 import QtCore, QtGui, QtWidgets
        result['qtcore'] = QtCore
        result['qtgui'] = QtGui
        result['qtwidgets'] = QtWidgets
    except ImportError:
        _log.debug('Failed to import PySide6 module.')
    try:
        import OpenGL.GL
        import OpenGL.GLU
        result['GL'] = OpenGL.GL
        result['GLU'] = OpenGL.GLU
    except ImportError:
        _log.warning("Failed to import OpenGL module.  Maybe you want to install 'python3-opengl' for the 3D visualization.")
    else:
        try:
            if pycam.Utils.get_platform() == pycam.Utils.OSPlatform.WINDOWS:
                import OpenGL.platform
                for prefix in (sys.prefix, getattr(sys, 'base_prefix', sys.prefix)):
                    freeglut_path = os.path.join(prefix, 'bin', 'libfreeglut.dll')
                    if os.path.exists(freeglut_path):
                        OpenGL.platform.PLATFORM.GLUT = ctypes.WinDLL(freeglut_path)
                        break
            import OpenGL.GLUT
        except ImportError:
            pass
        else:
            result['GLUT'] = OpenGL.GLUT
    return result

class PluginBase:
    DEPENDS = []
    CATEGORIES = []
    ICONS = {}
    ICON_SIZE = 23
    _imports = _get_plugin_imports()

    def __init__(self, core, name):
        self.enabled = True
        self.name = name
        self.core = core
        self.log = _log
        for key, value in self._imports.items():
            setattr(self, '_' + key, value)
        self._func_cache = {}
        self._qt_handler_id_cache = []
        self._qt_action_cache = []
        self.enabled = True
        self._state_items = []

    def register_state_item(self, path, get_func, set_func=None):
        group = (path, get_func, set_func)
        if group in self._state_items:
            self.log.debug('Trying to register a state item twice: %s', path)
        else:
            self._state_items.append(group)

    def clear_state_items(self):
        self._state_items = []

    def unregister_state_item(self, path, get_func, set_func=None):
        group = (path, get_func, set_func)
        if group in self._state_items:
            self._state_items.remove(group)
        else:
            self.log.debug('Trying to unregister an unknown state item: %s', path)

    def dump_state(self, result):
        for path, get_func, set_func in self._state_items:
            if callable(get_func):
                value = get_func()
            else:
                value = get_func
            result.append((path, value))

    def __get_handler_func(self, func, params=None):
        if params is None:
            params = []
        params = tuple(params)
        try:
            key = (hash(func), repr(params))
        except TypeError:
            key = (id(func), repr(params))
        if key not in self._func_cache:
            if callable(func):
                if not params:
                    result = func
                else:
                    result = lambda *args, **kwargs: func(*args + params, **kwargs)
            else:
                result = lambda *args: self.core.emit_event(func, *params)
            self._func_cache[key] = result
        return self._func_cache[key]

    def register_event_handlers(self, event_handlers):
        for name, target in event_handlers:
            self.core.register_event(name, self.__get_handler_func(target))

    def unregister_event_handlers(self, event_handlers):
        for name, target in event_handlers:
            self.core.unregister_event(name, self.__get_handler_func(target))

    def setup(self):
        raise NotImplementedError("Module %s (%s) does not implement 'setup'" % (self.name, __file__))

    def teardown(self):
        raise NotImplementedError("Module %s (%s) does not implement 'teardown'" % (self.name, __file__))

    def register_qt_handlers(self, qt_widget_handlers):
        for data in qt_widget_handlers:
            obj, signal, func = data[:3]
            params = data[3:] if len(data) > 3 else []
            handler = self.__get_handler_func(func, params)
            qt_signal = getattr(obj, signal)
            qt_signal.connect(handler)
            self._qt_handler_id_cache.append((qt_signal, handler))

    def unregister_qt_handlers(self, qt_widget_handlers=None):
        while self._qt_handler_id_cache:
            qt_signal, handler = self._qt_handler_id_cache.pop()
            try:
                qt_signal.disconnect(handler)
            except (RuntimeError, TypeError):
                pass

    def register_qt_action(self, menu_key, action, name=None, weight=0):
        if name is None:
            name = action.text()
        self.core.register_ui(menu_key, name, action, weight)
        self._qt_action_cache.append((menu_key, action))

    def unregister_qt_action(self, menu_key, action):
        self.core.unregister_ui(menu_key, action)
        if (menu_key, action) in self._qt_action_cache:
            self._qt_action_cache.remove((menu_key, action))

class PluginManager:

    def __init__(self, core):
        self.core = core
        self.modules = {}
        self.core.set('plugin-manager', self)

    def import_plugins(self, directory=None, ignore_names=None):
        if ignore_names is None:
            ignore_names = []
        if directory is None:
            directory = os.path.dirname(__file__)
        try:
            files = os.listdir(directory)
        except OSError:
            return
        plugins = []
        for filename in files:
            if filename.endswith('.py') and filename.lower() != '__init__.py' and os.path.isfile(os.path.join(directory, filename)):
                mod_name = filename[0:-len('.py')]
                if mod_name in ignore_names:
                    _log.info("Skipping plugin %s (marked as 'ignore')", mod_name)
                    continue
                mod_filename = os.path.join(directory, filename)
                full_mod_name = 'pycam.Plugins.%s' % mod_name
                try:
                    mod_spec = importlib.util.spec_from_file_location(full_mod_name, mod_filename)
                    if mod_spec is None or mod_spec.loader is None:
                        raise ImportError('Failed to create module spec')
                    mod = importlib.util.module_from_spec(mod_spec)
                    sys.modules[full_mod_name] = mod
                    mod_spec.loader.exec_module(mod)
                except ImportError as exc:
                    sys.modules.pop(full_mod_name, None)
                    _log.info('Skipping plugin %s: %s', os.path.join(directory, filename), exc)
                    continue
                for attr in dir(mod):
                    item = getattr(mod, attr)
                    if inspect.isclass(item) and issubclass(item, PluginBase):
                        plugins.append((item, mod_filename, attr))
        try_again = True
        while try_again:
            try_again = False
            postponed_plugins = []
            for plugin, filename, name in plugins:
                for dep in plugin.DEPENDS:
                    if dep not in self.modules:
                        postponed_plugins.append((plugin, filename, name))
                        break
                else:
                    self._load_plugin(plugin, filename, name)
                    try_again = True
            plugins = postponed_plugins
        for plugin, filename, name in plugins:
            missing = []
            for depend in plugin.DEPENDS:
                try:
                    self.get_plugin(depend)
                except KeyError:
                    missing.append(depend)
            _log.info("Skipping plugin '%s' due to missing dependencies: %s", name, ', '.join(missing))

    def _load_plugin(self, obj, filename, plugin_name):
        if plugin_name in self.modules:
            _log.debug('Cleaning up module %s', plugin_name)
            self.modules[plugin_name].teardown()
        _log.debug('Initializing module %s (%s)', plugin_name, filename)
        new_plugin = obj(self.core, plugin_name)
        try:
            if not new_plugin.setup():
                _log.info("Failed to setup plugin '%s'", str(plugin_name))
            else:
                self.modules[plugin_name] = new_plugin
                self.core.emit_event('plugin-list-changed')
        except NotImplementedError as err_msg:
            _log.info("Skipping incomplete plugin '%s': %s", plugin_name, err_msg)
        except Exception:
            _log.exception("Failed to setup plugin '%s'", str(plugin_name))

    def disable_all_plugins(self):
        _log.info('Disabling all plugins')
        for plugin_name in self.modules:
            if self.get_plugin_state(plugin_name):
                self.disable_plugin(plugin_name, recursively=True)

    def get_plugin(self, name):
        if name in self.modules:
            return self.modules[name]
        else:
            raise KeyError("Plugin '%s' is not available" % name)

    def enable_plugin(self, name):
        plugin = self.get_plugin(name)
        if plugin.enabled:
            _log.debug('Refused to enable an active plugin: %s' % name)
            return
        else:
            plugin.enabled = plugin.setup()

    def disable_plugin(self, name, recursively=False):
        plugin = self.get_plugin(name)
        if not plugin.enabled:
            _log.debug('Refused to disable an disabled plugin: %s' % name)
            return
        else:
            if recursively and self.is_plugin_required(name):
                for dep_name in self.get_dependent_plugins(name):
                    if self.get_plugin_state(dep_name):
                        self.disable_plugin(dep_name, recursively=True)
            if self.is_plugin_required(name):
                _log.warning('Refusing to disable plugin: %s (dependent plugins: %s)', name, ' '.join(self.get_dependent_plugins(name)))
            else:
                _log.debug('Disabling plugin: %s', name)
                plugin.teardown()
                plugin.enabled = False

    def get_plugin_state(self, name):
        plugin = self.get_plugin(name)
        return plugin.enabled

    def get_plugins(self):
        return list(self.modules.values())

    def get_plugin_names(self):
        names = self.modules.keys()
        return sorted(names)

    def get_dependent_plugins(self, name):
        return {plugin.name for plugin in self.modules.values() if plugin.enabled and name in plugin.DEPENDS}

    def is_plugin_required(self, name):
        return len(self.get_dependent_plugins(name)) > 0

    def get_plugin_missing_dependencies(self, name):
        plugin = self.get_plugin(name)
        missing = []
        for depend in plugin.DEPENDS:
            if depend in self.modules and self.modules[depend].enabled:
                continue
            else:
                missing.append(depend)
        return missing

class ListPluginBase(PluginBase):
    ACTION_UP, ACTION_DOWN, ACTION_DELETE, ACTION_CLEAR = range(4)
    COLLECTION_ITEM_TYPE = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._update_model_funcs = []
        self._qt_modelview = None
        self._collection_update_event = self.COLLECTION_ITEM_TYPE.list_changed_event
        get_event_handler().register_event(self._collection_update_event, self._update_model)

    def __del__(self):
        try:
            unregister = get_event_handler().unregister_event
        except AttributeError:
            pass
        unregister(self._collection_update_event, self._update_model)

    def unregister_collection_update_event(self):
        get_event_handler().unregister_event(self._collection_update_event, self._update_model)

    def get_all(self):
        return tuple(self.get_collection())

    def clear(self):
        self.get_collection().clear()

    def get_selected(self, **kwargs):
        if self._qt_modelview:
            return self._get_qt_selected(**kwargs)
        else:
            return None

    def select(self, selected):
        if not isinstance(selected, (list, tuple)):
            selected = [selected]
        if self._qt_modelview:
            self._select_qt(selected)

    def set_qt_modelview(self, modelview):
        self._qt_modelview = modelview

    def _get_qt_selected(self, index=False, force_list=False):
        modelview = self._qt_modelview
        selected_rows = sorted({item.row() for item in modelview.selectedIndexes()})
        if index:
            get_result = lambda row: row
        else:
            get_result = lambda row: self.get_collection()[self._get_qt_row_uuid(row)]
        if modelview.selectionMode() == self._qtwidgets.QAbstractItemView.SelectionMode.MultiSelection or force_list:
            return [item for item in (get_result(row) for row in selected_rows) if item is not None]
        if not selected_rows:
            return None
        return get_result(selected_rows[0])

    def _select_qt(self, selected_objs):
        modelview = self._qt_modelview
        selected_uuids = [item.get_id() for item in selected_objs]
        modelview.clearSelection()
        for row in range(modelview.rowCount()):
            if self._get_qt_row_uuid(row) in selected_uuids:
                modelview.selectRow(row)

    def _get_qt_row_uuid(self, row):
        item = self._qt_modelview.item(row, 0)
        if item is None:
            return None
        return item.data(self._qtcore.Qt.ItemDataRole.UserRole)

    def force_qt_modelview_refresh(self):
        self._update_qt_model()

    def get_by_path(self, path):
        if self._qt_modelview:
            row = int(path[0] if isinstance(path, (list, tuple)) else path)
            this_uuid = self._get_qt_row_uuid(row)
            return self.get_collection()[this_uuid]
        return None

    def _update_model(self):
        self._update_qt_model()
        for update_func in self._update_model_funcs:
            update_func()

    def _get_qt_row_values(self, item):
        return (item.get_application_value('name', 'No Name'),)

    def _update_qt_model(self):
        if self._qt_modelview is None:
            return
        modelview = self._qt_modelview
        selected_uuids = [item.get_id() for item in self.get_selected(force_list=True)]
        modelview.blockSignals(True)
        modelview.setRowCount(0)
        values = tuple(self.get_collection())
        for row, item in enumerate(values):
            row_values = self._get_qt_row_values(item)
            modelview.insertRow(row)
            for column, value in enumerate(row_values):
                table_item = self._qtwidgets.QTableWidgetItem(str(value))
                if column == 0:
                    table_item.setData(self._qtcore.Qt.ItemDataRole.UserRole, item.get_id())
                modelview.setItem(row, column, table_item)
        modelview.blockSignals(False)
        self._select_qt([item for item in values if item.get_id() in selected_uuids])
        if not selected_uuids and values:
            self._select_qt([values[0]])

    def register_model_update(self, func):
        self._update_model_funcs.append(func)

    def unregister_model_update(self, func):
        if func in self._update_model_funcs:
            self._update_model_funcs.remove(func)

    def get_collection(self):
        return self.COLLECTION_ITEM_TYPE.get_collection()

    def _qt_list_action(self, action):
        paths = self.get_selected(index=True, force_list=True)
        paths.sort()
        if action in (self.ACTION_DOWN, self.ACTION_DELETE):
            paths.sort(reverse=True)
        collection = self.get_collection()
        new_selection = []
        if action == self.ACTION_CLEAR:
            collection.clear()
        else:
            for index in paths:
                if action == self.ACTION_UP:
                    if index > 0:
                        collection.swap_by_index(index, index - 1)
                        new_selection.append(index - 1)
                elif action == self.ACTION_DOWN:
                    if index < len(collection) - 1:
                        collection.swap_by_index(index, index + 1)
                        new_selection.append(index + 1)
                elif action == self.ACTION_DELETE:
                    del collection[index]
                    if collection:
                        new_selection.append(min(index, len(collection) - 1))
        self._update_model()
        self._qt_modelview.clearSelection()
        for index in new_selection:
            self._qt_modelview.selectRow(index)

    def _update_qt_list_action_button_state(self, action, button):
        paths = self.get_selected(index=True, force_list=True)
        if action == self.ACTION_CLEAR:
            button.setEnabled(len(self.get_collection()) > 0)
        elif not paths:
            button.setEnabled(False)
        elif action == self.ACTION_UP:
            button.setEnabled(0 not in paths)
        elif action == self.ACTION_DOWN:
            button.setEnabled(len(self.get_collection()) - 1 not in paths)
        else:
            button.setEnabled(True)

    def register_qt_list_action_button(self, action, button):
        modelview = self._qt_modelview
        modelview.itemSelectionChanged.connect(lambda action=action, button=button: self._update_qt_list_action_button_state(action, button))
        button.clicked.connect(lambda checked=False, action=action: self._qt_list_action(action))
        self.register_model_update(lambda action=action, button=button: self._update_qt_list_action_button_state(action, button))
        self._update_qt_list_action_button_state(action, button)

    def get_visible(self):
        return [item for item in self.get_all() if item.get_application_value('visible', True)]

    def get_non_conflicting_name(self, name_template):
        return get_non_conflicting_name(name_template, [item.get_application_value('name') for item in self.get_all()])

class ObjectWithAttributes(dict):

    def __init__(self, node_key=None, attributes=None, **kwargs):
        super().__init__(**kwargs)
        if attributes is not None:
            self.update(attributes)
        self['uuid'] = str(uuid.uuid4())
        self.node_key = node_key

def filter_list(items, *args, **kwargs):
    if len(args) > 1:
        _log.info('This filter accepts only a single unnamed parameter: index(es), but %d parameters were given', len(args))
        return []
    elif len(args) == 1:
        try:
            items = [items[index] for index in args[0]]
        except TypeError:
            try:
                items = [items[args[0]]]
            except (IndexError, TypeError):
                _log.info('Invalid index requested in filter: %s', str(args[0]))
                return []
    else:
        pass
    result = []
    for item in items:
        for filter_key in kwargs:
            try:
                if not item[filter_key] == kwargs[filter_key]:
                    break
            except KeyError:
                _log.info('Tried to filter an unknown attribute: %s', str(filter_key))
                break
        else:
            result.append(item)
    return result

def get_filter(items):
    return lambda *args, **kwargs: filter_list(items, *args, **kwargs)
