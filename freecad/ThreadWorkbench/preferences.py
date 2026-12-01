# -*- coding: utf-8 -*-
"""Edit > Preferences page for Thread Workbench.

Registered from ``init_gui.py`` with ``Gui.addPreferencePage``.  FreeCAD
instantiates the class when the page is first shown and calls
``loadSettings()`` / ``saveSettings()`` on open / OK / Apply, which is the
same contract the bundled Assembly and FEM workbenches implement.

Only options that change how the *task panel* behaves belong here.  The
last-used thread values themselves are written by the panel and are not
editable as preferences.
"""

from PySide import QtWidgets

from freecad.ThreadWorkbench.settings import general_group
from freecad.ThreadWorkbench.translations import translate


class ThreadPreferencesPage(QtWidgets.QWidget):
    """Thread Workbench options page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.form = QtWidgets.QWidget(self)
        layout = QtWidgets.QVBoxLayout(self.form)

        self.remember = QtWidgets.QCheckBox(
            translate("Remember last used settings"))
        self.remember.setToolTip(translate(
            "Reuse diameter, pitch, length, offset, runout and direction "
            "the next time the thread task panel is opened."))
        layout.addWidget(self.remember)

        self.suggest = QtWidgets.QCheckBox(
            translate("Suggest diameter and pitch from the selected face"))
        self.suggest.setToolTip(translate(
            "When a face of a different nominal size is selected, replace "
            "diameter and pitch with the matching standard size."))
        layout.addWidget(self.suggest)

        layout.addStretch()

    def loadSettings(self):
        grp = general_group()
        if grp is None:
            self.remember.setChecked(True)
            self.suggest.setChecked(True)
            return
        self.remember.setChecked(grp.GetBool("RememberLast", True))
        self.suggest.setChecked(grp.GetBool("SuggestFromFace", True))

    def saveSettings(self):
        grp = general_group()
        if grp is None:
            return
        grp.SetBool("RememberLast", self.remember.isChecked())
        grp.SetBool("SuggestFromFace", self.suggest.isChecked())
