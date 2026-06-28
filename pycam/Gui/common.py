"""
Copyright 2010 Lars Kruse <devel@sumpfralle.de>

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
# Tkinter is used for "EmergencyDialog" below - but we will try to import it
# carefully.
# import Tkinter
import sys

import pycam.Utils.log

log = pycam.Utils.log.get_logger()


DEPENDENCY_DESCRIPTION = {
    "pyside6": ("Python bindings for Qt",
                "Install the package 'PySide6'",
                "Install the package 'PySide6'"),
    "opengl": ("Python bindings for OpenGL",
               "Install the package 'python-opengl'",
               "Install the package 'PyOpenGL'"),
    "gl": ("OpenGL support of graphic driver",
           "Your current graphic driver does not seem to support OpenGL.",
           ""),
}

REQUIREMENTS_LINK = "http://pycam.sourceforge.net/requirements"

def requirements_details_qt():
    result = {}
    try:
        import PySide6  # noqa F401
        result["pyside6"] = True
    except ImportError as err_msg:
        log.error("Failed to import PySide6: %s", str(err_msg))
        result["pyside6"] = False
    return result


def recommends_details_qt():
    result = {}
    try:
        import OpenGL  # noqa F401
        result["opengl"] = True
    except ImportError as err_msg:
        log.warn("Failed to import OpenGL: %s", str(err_msg))
        result["opengl"] = False


def check_dependencies(details):
    """you can feed this function with the output of
    '(requirements|recommends)_details_*'.
    The result is True if all dependencies are met.
    """
    failed = [key for (key, state) in details.items() if not state]
    return len(failed) == 0


def get_dependency_report(details, prefix=""):
    result = []
    columns = {"description": 0, "advice": 1}
    if sys.platform.startswith("win"):
        columns["advice"] = 2
    for key, state in details.items():
        text = "%s%s: " % (prefix, DEPENDENCY_DESCRIPTION[key][columns["description"]])
        if state:
            text += "OK"
        else:
            text += "MISSING (%s)" % DEPENDENCY_DESCRIPTION[key][columns["advice"]]
        result.append(text)
    return os.linesep.join(result)


def set_parent_controls_sensitivity(widget, new_state):
    """ go through all widgets above the given one and change their
    "sensitivity" state. This effects everything besides the single
    given widget, its direct line of ancestors and all attached
    labels (e.g for notebook tabs).
    Useful for disabling the screen while an action is going on.
    """
    def disable_if_different(obj, extra_args):
        parent, active = extra_args
        if hasattr(parent, "get_tab_label") and (obj is parent.get_tab_label(active)):
            # skip the label of the current tab (in a notebook)
            return
        if obj is not active:
            obj.set_sensitive(new_state)
    child = widget
    parent = widget.get_parent()
    while parent:
        # Use "forall" instead of "foreach" - this also catches all tab labels.
        parent.forall(disable_if_different, (parent, child))
        child = parent
        parent = parent.get_parent()


class EmergencyDialog:
    """ This graphical message window requires no external dependencies.
    The Tk interface package is part of the main python distribution.
    Use this class for displaying dependency errors (especially on Windows).
    """

    def __init__(self, title, message):
        try:
            import tkinter
        except ImportError:
            # tk is not installed
            log.warn("Failed to show error dialog due to a missing Tkinter Python package.")
            return
        try:
            root = tkinter.Tk()
        except tkinter.TclError as err_msg:
            log.info("Failed to create error dialog window (%s). Probably you are running PyCAM "
                     "from a terminal.", err_msg)
            return
        root.title(title)
        root.bind("<Return>", self.finish)
        root.bind("<Escape>", self.finish)
        root.minsize(300, 100)
        self.root = root
        frame = tkinter.Frame(root)
        frame.pack()
        # add text output as label
        message = tkinter.Message(root, text=message)
        # we need some space for the dependency report
        message["width"] = 800
        message.pack()
        # add the "close" button
        close = tkinter.Button(root, text="Close")
        close["command"] = self.finish
        close.pack(side=tkinter.BOTTOM)
        root.mainloop()

    def finish(self, *args):
        self.root.quit()
