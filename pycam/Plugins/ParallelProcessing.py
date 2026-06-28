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
import random
import string
import pycam.Plugins
from pycam.Utils.events import get_mainloop
import pycam.Utils.threading

class ParallelProcessing(pycam.Plugins.PluginBase):
    CATEGORIES = ['System']

    def setup(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self._setup_qt()
        return True

    def teardown(self):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.enable_parallel_processes.setChecked(False)
            self.process_pool_window.hide()
            self.unregister_qt_action('view_menu', self.toggle_action)
            self.core.unregister_ui('preferences_general', self.settings_box)

    def _setup_qt(self):
        self.settings_box = self._qtwidgets.QWidget()
        layout = self._qtwidgets.QFormLayout(self.settings_box)
        self.disabled_label = self._qtwidgets.QLabel('Multiprocessing is not available.')
        layout.addRow(self.disabled_label)
        self.enable_parallel_processes = self._qtwidgets.QCheckBox('Enable parallel processes')
        layout.addRow(self.enable_parallel_processes)
        self.number_of_processes = self._qtwidgets.QSpinBox()
        self.number_of_processes.setRange(0, 999)
        self.number_of_processes.setValue(pycam.Utils.threading.get_number_of_processes())
        layout.addRow('Local processes', self.number_of_processes)
        cpu_cores = pycam.Utils.threading.get_number_of_cores()
        self.available_cores_label = self._qtwidgets.QLabel(str(cpu_cores or 'unknown'))
        layout.addRow('Available cores', self.available_cores_label)
        self.enable_server_mode = self._qtwidgets.QCheckBox('Enable server mode')
        layout.addRow(self.enable_server_mode)
        self.remote_host_obj = self._qtwidgets.QLineEdit()
        layout.addRow('Remote host', self.remote_host_obj)
        self.server_port_local_obj = self._qtwidgets.QSpinBox()
        self.server_port_local_obj.setRange(1, 65535)
        self.server_port_local_obj.setValue(1250)
        layout.addRow('Local port', self.server_port_local_obj)
        self.server_port_remote_obj = self._qtwidgets.QSpinBox()
        self.server_port_remote_obj.setRange(1, 65535)
        self.server_port_remote_obj.setValue(1250)
        layout.addRow('Remote port', self.server_port_remote_obj)
        password_row = self._qtwidgets.QHBoxLayout()
        self.auth_key_obj = self._qtwidgets.QLineEdit()
        self.auth_key_obj.setEchoMode(self._qtwidgets.QLineEdit.EchoMode.Password)
        generate_button = self._qtwidgets.QPushButton('Generate')
        show_password = self._qtwidgets.QCheckBox('Show')
        generate_button.clicked.connect(self.generate_random_server_password)
        show_password.toggled.connect(self.update_parallel_processes_settings)
        password_row.addWidget(self.auth_key_obj)
        password_row.addWidget(generate_button)
        password_row.addWidget(show_password)
        self.show_password_obj = show_password
        layout.addRow('Password', password_row)
        self.zero_processes_warning = self._qtwidgets.QLabel('Zero local processes will only use remote workers.')
        layout.addRow(self.zero_processes_warning)
        self.core.register_ui('preferences_general', 'Parallel processing', self.settings_box, 60)
        if pycam.Utils.threading.is_multiprocessing_available():
            self.disabled_label.hide()
            if not pycam.Utils.threading.is_server_mode_available():
                self.enable_server_mode.hide()
                self.remote_host_obj.hide()
                self.server_port_local_obj.hide()
                self.server_port_remote_obj.hide()
                self.auth_key_obj.hide()
                generate_button.hide()
                show_password.hide()
        else:
            self.enable_parallel_processes.hide()
            self.number_of_processes.hide()
        self.enable_parallel_processes.toggled.connect(self.handle_parallel_processes_settings)
        self.number_of_processes.valueChanged.connect(self.handle_parallel_processes_settings)
        self.enable_server_mode.toggled.connect(self.initialize_multiprocessing)
        self.process_pool_window = self._qtwidgets.QDialog(self.core.get('main_window'))
        self.process_pool_window.setWindowTitle('Process Pool')
        self.process_pool_window.resize(500, 400)
        pool_layout = self._qtwidgets.QVBoxLayout(self.process_pool_window)
        pool_top = self._qtwidgets.QHBoxLayout()
        pool_layout.addLayout(pool_top)
        pool_top.addWidget(self._qtwidgets.QLabel('Refresh interval'))
        self.process_pool_refresh_interval = self._qtwidgets.QSpinBox()
        self.process_pool_refresh_interval.setRange(1, 3600)
        self.process_pool_refresh_interval.setValue(3)
        pool_top.addWidget(self.process_pool_refresh_interval)
        pool_top.addStretch(1)
        self.process_pool_disabled_label = self._qtwidgets.QLabel('Process pool is not available.')
        pool_layout.addWidget(self.process_pool_disabled_label)
        self.process_pool_model = self._qtwidgets.QTableWidget()
        self.process_pool_model.setColumnCount(4)
        self.process_pool_model.setHorizontalHeaderLabels(('Name', 'Tasks', 'Time', 'Status'))
        self.process_pool_model.horizontalHeader().setStretchLastSection(True)
        pool_layout.addWidget(self.process_pool_model)
        self.process_pool_connected_workers = self._qtwidgets.QLabel('0')
        self.process_pool_details = self._qtwidgets.QLabel('')
        self.process_pool_details.setWordWrap(True)
        pool_layout.addWidget(self.process_pool_connected_workers)
        pool_layout.addWidget(self.process_pool_details)
        close_button = self._qtwidgets.QPushButton('Close')
        close_button.clicked.connect(lambda checked=False: self.toggle_process_pool_window(value=False))
        pool_layout.addWidget(close_button)
        self.process_pool_window.finished.connect(lambda result=0: self.toggle_process_pool_window(value=False))
        self.toggle_action = self._qtgui.QAction('Process Pool', self.core.get('main_window'))
        self.toggle_action.setCheckable(True)
        self.toggle_action.toggled.connect(lambda checked=False: self.toggle_process_pool_window(value=checked))
        self.register_qt_action('view_menu', self.toggle_action, 'Process Pool', 40)
        self.enable_parallel_processes.setChecked(pycam.Utils.threading.is_multiprocessing_enabled())
        self.update_parallel_processes_settings()

    def toggle_process_pool_window(self, widget=None, value=None, action=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            checkbox_state = self.process_pool_window.isVisible()
            if value is None:
                new_state = checkbox_state
            elif action is None:
                new_state = value
            else:
                new_state = action
            self.toggle_action.blockSignals(True)
            self.toggle_action.setChecked(bool(new_state))
            self.toggle_action.blockSignals(False)
            if new_state:
                is_available = pycam.Utils.threading.is_pool_available()
                self.process_pool_disabled_label.setVisible(not is_available)
                self.process_pool_model.setVisible(is_available)
                if is_available:
                    interval = int(max(1, self.process_pool_refresh_interval.value()))
                    self.update_process_pool_statistics(interval)
                self.process_pool_window.show()
                self.process_pool_window.raise_()
            else:
                self.process_pool_window.hide()
            return True
        checkbox_state = toggle_process_pool_checkbox.get_active()
        if value is None:
            new_state = checkbox_state
        elif action is None:
            new_state = value
        else:
            new_state = action
        toggle_process_pool_checkbox.set_active(new_state)
        return True

    def update_process_pool_statistics(self, original_interval):
        stats = pycam.Utils.threading.get_pool_statistics()
        model = self.process_pool_model
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            model.setRowCount(0)
            for row_values in stats:
                row = model.rowCount()
                model.insertRow(row)
                for column, value in enumerate(row_values):
                    if column >= model.columnCount():
                        model.insertColumn(column)
                    model.setItem(row, column, self._qtwidgets.QTableWidgetItem(str(value)))
            self.process_pool_connected_workers.setText('Connected workers: %s' % len(stats))
            details = pycam.Utils.threading.get_task_statistics()
            self.process_pool_details.setText(os.linesep.join(['%s: %s' % (key, value) for key, value in details.items()]))
            current_interval = int(max(1, self.process_pool_refresh_interval.value()))
            if original_interval != current_interval:
                self._qtcore.QTimer.singleShot(current_interval * 1000, lambda: self.update_process_pool_statistics(current_interval))
                return False
            if self.toggle_action.isChecked():
                self._qtcore.QTimer.singleShot(current_interval * 1000, lambda: self.update_process_pool_statistics(current_interval))
            return False
        model.clear()
        for item in stats:
            model.append(item)
        details = pycam.Utils.threading.get_task_statistics()
        detail_text = os.linesep.join(['%s: %s' % (key, value) for key, value in details.items()])

    def generate_random_server_password(self, widget=None):
        all_characters = string.ascii_letters + string.digits
        random_pw = ''.join([random.choice(all_characters) for i in range(12)])
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            self.auth_key_obj.setText(random_pw)

    def update_parallel_processes_settings(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            hide_password = self.show_password_obj.isChecked()
            self.auth_key_obj.setEchoMode(self._qtwidgets.QLineEdit.EchoMode.Normal if hide_password else self._qtwidgets.QLineEdit.EchoMode.Password)
            self.zero_processes_warning.setVisible(self.number_of_processes.value() == 0 and self.enable_parallel_processes.isChecked())
            settings_enabled = self.enable_parallel_processes.isChecked()
            for widget in (self.number_of_processes, self.enable_server_mode, self.remote_host_obj, self.server_port_local_obj, self.server_port_remote_obj, self.auth_key_obj):
                widget.setEnabled(settings_enabled)
            if not settings_enabled:
                self.enable_server_mode.setChecked(False)
            self.core.emit_event('parallel-processing-changed')
            return
        self.auth_key_obj.set_visibility(hide_password)
        if self.enable_parallel_processes.get_active():
            parallel_settings.set_sensitive(True)
            if server_enabled.get_active():
                server_mode_settings.set_sensitive(False)
            else:
                server_mode_settings.set_sensitive(True)
        else:
            parallel_settings.set_sensitive(False)
            server_enabled.set_active(False)
        self.core.emit_event('parallel-processing-changed')

    def handle_parallel_processes_settings(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            new_num_of_processes = self.number_of_processes.value()
            new_enable_parallel = self.enable_parallel_processes.isChecked()
        old_num_of_processes = pycam.Utils.threading.get_number_of_processes()
        old_enable_parallel = pycam.Utils.threading.is_multiprocessing_enabled()
        if old_num_of_processes != new_num_of_processes or old_enable_parallel != new_enable_parallel:
            self.initialize_multiprocessing()

    def initialize_multiprocessing(self, widget=None):
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            complete_area = self.settings_box
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            complete_area.setEnabled(False)
        get_mainloop(use_qt=self.core.get('gui_backend') == 'qt').update()
        if self.core.get('gui_backend') == 'qt' and self._qtwidgets:
            enable_parallel = self.enable_parallel_processes.isChecked()
            enable_server_obj = self.enable_server_mode
            enable_server = enable_server_obj.isChecked()
            remote_host = self.remote_host_obj.text()
        if remote_host:
            remote_port = int(self.server_port_remote_obj.value() if self.core.get('gui_backend') == 'qt' else self.server_port_remote_obj.get_value())
            remote = '%s:%s' % (remote_host, remote_port)
        else:
            remote = None
        local_port = int(self.server_port_local_obj.value() if self.core.get('gui_backend') == 'qt' else self.server_port_local_obj.get_value())
        auth_key = self.auth_key_obj.text() if self.core.get('gui_backend') == 'qt' else self.auth_key_obj.get_text()
        auth_key = None if auth_key is None else auth_key.encode('utf-8')
        if not auth_key and enable_parallel and enable_server:
            self.log.error('You need to provide a password for this connection.')
            if self.core.get('gui_backend') == 'qt':
                enable_server_obj.setChecked(False)
        elif enable_parallel:
            if enable_server and pycam.Utils.get_platform() == pycam.Utils.OSPlatform.WINDOWS:
                current_process_count = self.number_of_processes.value() if self.core.get('gui_backend') == 'qt' else self.number_of_processes.get_value()
                if current_process_count > 0:
                    self.log.warn('Mixed local and remote processes are currently not available on the Windows platform. Setting the number of local processes to zero.')
                    if self.core.get('gui_backend') == 'qt':
                        self.number_of_processes.setValue(0)
                if self.core.get('gui_backend') == 'qt':
                    self.number_of_processes.setEnabled(False)
            elif self.core.get('gui_backend') == 'qt':
                self.number_of_processes.setEnabled(True)
            num_of_processes = int(self.number_of_processes.value() if self.core.get('gui_backend') == 'qt' else self.number_of_processes.get_value())
            error = pycam.Utils.threading.init_threading(number_of_processes=num_of_processes, enable_server=enable_server, remote=remote, server_credentials=auth_key, local_port=local_port)
            if error:
                self.log.error('Failed to start server: %s', error)
                pycam.Utils.threading.cleanup()
                if self.core.get('gui_backend') == 'qt':
                    enable_server_obj.setChecked(False)
        else:
            pycam.Utils.threading.cleanup()
            self.log.info('Multiprocessing disabled')
        if self.core.get('gui_backend') == 'qt':
            complete_area.setEnabled(True)
            self.update_parallel_processes_settings()
            return
        enable_server_obj.set_label(info.label)
        complete_area.set_sensitive(True)
        self.update_parallel_processes_settings()
