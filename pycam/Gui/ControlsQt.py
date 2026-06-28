"""
Qt control helpers for the PySide6 user interface.

These classes provide the small parameter-control API used by the plugin layer.
"""

import collections

from PySide6 import QtCore, QtWidgets

import pycam.Utils.log


_log = pycam.Utils.log.get_logger()


ParameterSectionWidget = collections.namedtuple("ParameterSectionWidget",
                                                ("widget", "label", "weight"))


def _input_conversion(func):
    def _input_conversion_wrapper(self, value):
        if hasattr(self, "_input_converter") and self._input_converter:
            new_value = self._input_converter(value)
        else:
            new_value = value
        return func(self, new_value)
    return _input_conversion_wrapper


def _output_conversion(func):
    def _output_conversion_wrapper(self):
        result = func(self)
        if not (result is None) and hasattr(self, "_output_converter") and \
                self._output_converter:
            result = self._output_converter(result)
        return result
    return _output_conversion_wrapper


class WidgetBaseClass:

    def get_widget(self):
        return self.control

    def set_visible(self, state):
        self.get_widget().setVisible(state)

    def is_visible(self):
        return self.get_widget().isVisible()


class InputBaseClass(WidgetBaseClass):

    SIGNAL_MAP = {
        "changed": "textChanged",
        "clicked": "clicked",
        "toggled": "toggled",
        "value-changed": "valueChanged",
    }

    def connect(self, signal, handler, control=None):
        if not handler:
            return
        if control is None:
            control = self.get_widget()
        signal_name = self.SIGNAL_MAP.get(signal, signal)
        qt_signal = getattr(control, signal_name)
        if not hasattr(self, "_signal_connections"):
            self._signal_connections = []
        qt_signal.connect(handler)
        self._signal_connections.append((qt_signal, handler))

    def destroy(self):
        while hasattr(self, "_signal_connections") and self._signal_connections:
            qt_signal, handler = self._signal_connections.pop()
            try:
                qt_signal.disconnect(handler)
            except (RuntimeError, TypeError):
                pass
        if getattr(self, "destroy_widget", True):
            self.get_widget().deleteLater()

    def set_conversion(self, set_conv=None, get_conv=None):
        self._input_converter = set_conv
        self._output_converter = get_conv

    def set_enable_destroy(self, do_destroy):
        self.destroy_widget = do_destroy


class InputNumber(InputBaseClass):

    def __init__(self, digits=0, start=0, lower=-999999, upper=999999, increment=1,
                 change_handler=None):
        if digits:
            self.control = QtWidgets.QDoubleSpinBox()
            self.control.setDecimals(digits)
        else:
            self.control = QtWidgets.QSpinBox()
        self.control.setRange(lower, upper)
        self.control.setSingleStep(increment)
        self.control.setValue(start)
        self.connect("value-changed", change_handler)

    @_output_conversion
    def get_value(self):
        return self.control.value()

    @_input_conversion
    def set_value(self, value):
        self.control.setValue(value)


class InputString(InputBaseClass):

    def __init__(self, start="", max_length=32, change_handler=None):
        self.control = QtWidgets.QLineEdit()
        self.control.setMaxLength(max_length)
        self.control.setText(start)
        self.connect("changed", change_handler)

    @_output_conversion
    def get_value(self):
        return self.control.text()

    @_input_conversion
    def set_value(self, value):
        self.control.setText(value)


class InputChoice(InputBaseClass):

    def __init__(self, choices, start=None, change_handler=None):
        self.control = QtWidgets.QComboBox()
        self._values = []
        self.update_choices(choices, select=False)
        if start is None:
            self.control.setCurrentIndex(0 if self._values else -1)
        else:
            self.set_value(start)
        self.connect("currentIndexChanged", change_handler)

    @_output_conversion
    def get_value(self):
        index = self.control.currentIndex()
        if index < 0:
            return None
        return self._values[index]

    @_input_conversion
    def set_value(self, value):
        if value is None:
            self.control.setCurrentIndex(0 if self._values else -1)
        elif value in self._values:
            self.control.setCurrentIndex(self._values.index(value))
        else:
            _log.debug2("Unknown value: %s (expected: %s)", value, self._values)

    def update_choices(self, choices, select=True):
        selected = self.get_value() if select else None
        self.control.blockSignals(True)
        self.control.clear()
        self._values = []
        for label, value in choices:
            self.control.addItem(label)
            self._values.append(value)
        self.control.blockSignals(False)
        if select:
            self.set_value(selected)


class InputTable(InputChoice):

    def __init__(self, choices, change_handler=None):
        self.control = QtWidgets.QListWidget()
        self.control.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.MultiSelection)
        self._values = []
        self.update_choices(choices, select=False)
        self.connect("itemSelectionChanged", change_handler)

    def get_value(self):
        result = []
        for row in range(self.control.count()):
            item = self.control.item(row)
            if item.isSelected():
                result.append(self._values[row])
        return result

    def set_value(self, items):
        if items is None:
            items = []
        self.control.blockSignals(True)
        for row, value in enumerate(self._values):
            self.control.item(row).setSelected(value in items)
        self.control.blockSignals(False)

    def update_choices(self, choices, select=True):
        selected = self.get_value() if select else []
        self.control.blockSignals(True)
        self.control.clear()
        self._values = []
        for label, value in choices:
            self.control.addItem(label)
            self._values.append(value)
        self.control.blockSignals(False)
        if select:
            self.set_value(selected)


class InputCheckBox(InputBaseClass):

    def __init__(self, start=False, change_handler=None):
        self.control = QtWidgets.QCheckBox()
        self.control.setChecked(start)
        self.connect("toggled", change_handler)

    @_output_conversion
    def get_value(self):
        return self.control.isChecked()

    @_input_conversion
    def set_value(self, value):
        self.control.setChecked(value)


class ParameterSection(WidgetBaseClass):

    def __init__(self):
        self._widgets = []
        self.control = QtWidgets.QWidget()
        self._layout = QtWidgets.QFormLayout(self.control)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setFieldGrowthPolicy(
            QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.update_widgets()

    def add_widget(self, widget, label, weight=None):
        if weight is None:
            if self._widgets:
                weight = max([item.weight for item in self._widgets]) + 1
            else:
                weight = 50
        self._widgets.append(ParameterSectionWidget(widget, label, weight))
        self.update_widgets()

    def clear_widgets(self):
        self._widgets = []
        self.update_widgets()

    def update_widgets(self):
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        widgets = sorted(self._widgets, key=lambda item: item.weight)
        for item in widgets:
            widget = item.widget
            if isinstance(widget, WidgetBaseClass):
                widget = widget.get_widget()
            if isinstance(widget, QtWidgets.QCheckBox):
                widget.setText(item.label)
                self._layout.addRow(widget)
            elif item.label:
                self._layout.addRow("%s:" % item.label, widget)
            else:
                self._layout.addRow(widget)
        self.control.setVisible(any(self._is_widget_visible(item.widget) for item in widgets))

    def _is_widget_visible(self, widget):
        if isinstance(widget, WidgetBaseClass):
            widget = widget.get_widget()
        return widget.isVisible()
