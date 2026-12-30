# -*- coding: utf-8 -*-
# ***************************************************************************
# *   Thread Workbench for FreeCAD                                          *
# *   Copyright (c) 2025                                                    *
# *                                                                         *
# *   This program is free software: you can redistribute it and/or modify  *
# *   it under the terms of the GNU General Public License as published by  *
# *   the Free Software Foundation, either version 3 of the License, or     *
# *   (at your option) any later version.                                   *
# *                                                                         *
# *   This program is distributed in the hope that it will be useful,       *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU General Public License for more details.                          *
# *                                                                         *
# *   You should have received a copy of the GNU General Public License     *
# *   along with this program.  If not, see <http://www.gnu.org/licenses/>. *
# ***************************************************************************

"""Task panel for thread creation — thin orchestrator.

All UI logic is delegated to mixins in the ``ui`` package:
  - PreviewMixin      — live Coin3D preview
  - ScanningMixin     — face scanning and edge detection
  - CreationMixin     — thread feature creation
  - PresetsMixin      — preset selection and custom parameters
  - RunoutMixin       — runout availability rules
  - SelectionMixin    — auto-tracking selection changes
"""

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets, QtCore

from freecad.ThreadWorkbench.geometry import FaceAnalysis, ThreadPreview
from freecad.ThreadWorkbench.settings import ThreadSettings, remember_last_enabled
from freecad.ThreadWorkbench.thread_presets import profile_id_for_type
from freecad.ThreadWorkbench.ui import (
    setup_ui,
    PreviewMixin,
    ScanningMixin,
    CreationMixin,
    PresetsMixin,
    RunoutMixin,
    SelectionMixin,
)


class ThreadTaskPanel(
    PreviewMixin,
    ScanningMixin,
    CreationMixin,
    PresetsMixin,
    RunoutMixin,
    SelectionMixin,
):
    """Task panel: select a face, set parameters, and build a thread.

    Non-blocking — the user can freely switch selection.

    Parameters
    ----------
    thread_mode : "metric" | "inch"
    """

    def __init__(self, thread_mode="metric"):
        self._thread_mode = thread_mode
        self._profile_id = profile_id_for_type(thread_mode)
        self._settings = ThreadSettings(thread_mode)

        self._updating_ui = False
        self._analysis = FaceAnalysis()
        # Diameter (mm) of the face these settings belong to. None means
        # "no opinion yet"; otherwise a re-selection of the same workpiece
        # must not replace what the user chose.
        self._settings_face_mm = None
        # One-shot guard for settings written before FaceDiameter existed.
        self._skip_first_suggestion = False
        self._last_selection_key = None
        self._widgets = {}
        self._preview = ThreadPreview()
        self._finished = False

        self._setup_ui()
        self._apply_settings()
        self.scan_selection()

        # Timer to poll selection changes
        self._poll_timer = QtCore.QTimer()
        self._poll_timer.setInterval(400)
        self._poll_timer.timeout.connect(self._poll_selection)
        self._poll_timer.start()

    # ═════════════════════════════════════════════════════════════
    # Task Panel protocol
    # ═════════════════════════════════════════════════════════════

    def getStandardButtons(self):
        return int(QtWidgets.QDialogButtonBox.StandardButton.Close.value)

    def clicked(self, bt):
        if bt == QtWidgets.QDialogButtonBox.Close:
            self.finish()

    def accept(self):
        self.finish()

    def reject(self):
        self.finish()

    def finish(self):
        if self._finished:
            return
        self._finished = True
        self._poll_timer.stop()
        try:
            self._save_settings()
        except Exception as exc:
            App.Console.PrintWarning(
                f"[ThreadWorkbench] settings not saved: {exc}\n")
        self._preview.remove()
        Gui.Control.closeDialog()

    # ═════════════════════════════════════════════════════════════
    # Settings persistence
    # ═════════════════════════════════════════════════════════════

    def _apply_settings(self):
        """Push the remembered values into the freshly built widgets.

        Order matters:

        * the thread type goes first, so the runout rules can reject an
          invalid saved pair instead of forcing it;
        * the diameter must be set before the pitch — changing it
          repopulates the pitch combo and resets it to the coarse pitch;
        * the preview checkbox goes last, because toggling it schedules a
          rebuild.
        """
        if not remember_last_enabled():
            return

        s, w = self._settings, self._widgets
        self._updating_ui = True
        try:
            w["chk_reversed"].setChecked(s.get_bool("Reversed"))
            w["chk_left"].setChecked(s.get_bool("LeftHanded"))
            w["chk_e2e"].setChecked(s.get_bool("EdgeToEdge"))
            w["spin_off"].setValue(s.get_float("Offset"))
            w["spin_len"].setValue(s.get_float("Length"))
            w["spin_clearance"].setValue(s.get_float("Clearance"))

            # Clamp: a hand-edited or future-version config must not leave
            # the combo at -1, which _run would read as "internal".
            type_index = s.get_int("Type")
            type_index = max(0, min(w["cb_type"].count() - 1, type_index))
            w["cb_type"].setCurrentIndex(type_index)

            idx = w["cb_runout"].findData(s.get_str("Runout"))
            w["cb_runout"].setCurrentIndex(idx if idx >= 0 else 0)
            # Re-apply the rule: the saved combination may be impossible
            # (e.g. internal + pocket), in which case it is corrected.
            self._on_type_changed(w["cb_type"].currentIndex())

            if self._thread_mode == "metric":
                w["spin_dia"].setValue(s.get_float("Diameter"))
                w["spin_pitch"].setValue(s.get_float("Pitch"))
            else:
                w["spin_dia"].setValue(s.get_float("DiameterInch"))
                w["spin_tpi"].setValue(s.get_int("TPI"))
                self._update_pitch_mm_label()

            self._on_edge_to_edge(w["chk_e2e"].isChecked())

            w["chk_preview"].setChecked(s.get_bool("LivePreview"))

            if s.has_saved():
                face_mm = s.get_float("FaceDiameter")
                if face_mm > 0.0:
                    self._settings_face_mm = face_mm
                else:
                    # Settings written before the face diameter was
                    # recorded. Keep them for this open instead of letting
                    # the first scan replace them; scan_selection records
                    # the face from here on.
                    self._skip_first_suggestion = True
        finally:
            self._updating_ui = False

        # The widget updates above ran with the guard set, so the preset
        # combo never saw them.  Sync it once now that the values are final,
        # otherwise a restored 1/4-20 still reads "— Custom —".
        self._on_custom()

    def _save_settings(self):
        """Remember the current values for the next invocation."""
        if not remember_last_enabled():
            return

        s, w = self._settings, self._widgets
        s.set_bool("Reversed", w["chk_reversed"].isChecked())
        s.set_bool("LeftHanded", w["chk_left"].isChecked())
        s.set_bool("EdgeToEdge", w["chk_e2e"].isChecked())
        s.set_bool("LivePreview", w["chk_preview"].isChecked())
        s.set_float("Offset", w["spin_off"].value())
        s.set_float("Length", w["spin_len"].value())
        s.set_float("Clearance", w["spin_clearance"].value())
        s.set_int("Type", max(0, w["cb_type"].currentIndex()))
        # currentData() is the stable id; currentText() is translated.
        s.set_str("Runout", w["cb_runout"].currentData() or "none")

        if self._thread_mode == "metric":
            s.set_float("Diameter", w["spin_dia"].value())
            s.set_float("Pitch", w["spin_pitch"].value())
        else:
            s.set_float("DiameterInch", w["spin_dia"].value())
            s.set_int("TPI", w["spin_tpi"].value())

        if self._settings_face_mm:
            s.set_float("FaceDiameter", self._settings_face_mm)

        s.mark_saved()
        s.flush()

    # ═════════════════════════════════════════════════════════════
    # UI setup
    # ═════════════════════════════════════════════════════════════

    def _setup_ui(self):
        self.form, self._widgets = setup_ui(
            thread_mode=self._thread_mode,
            on_preset=self._on_preset,
            on_custom=self._on_custom,
            on_edge_to_edge=self._on_edge_to_edge,
            on_create=self._run,
            on_pitch_mm_changed=self._update_pitch_mm_label,
        )

        # Debounce timer.  Must exist before any signal is wired: the
        # parameter connections below schedule preview updates, and a
        # restored setting can change a widget during construction.
        self._preview_timer = QtCore.QTimer()
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(200)
        self._preview_timer.timeout.connect(self._do_preview)

        w = self._widgets
        w["chk_preview"].toggled.connect(self._on_preview_toggled)

        # Connect ALL parameter changes to preview update
        if self._thread_mode == "metric":
            w["cb_diameter"].currentIndexChanged.connect(self._schedule_preview)
            w["spin_dia"].valueChanged.connect(self._schedule_preview)
            w["cb_pitch"].currentTextChanged.connect(self._schedule_preview)
            w["spin_pitch"].valueChanged.connect(self._schedule_preview)
        else:  # inch, bsp — TPI-based
            w["spin_dia"].valueChanged.connect(self._schedule_preview)
            w["spin_tpi"].valueChanged.connect(self._schedule_preview)
            w["spin_tpi"].valueChanged.connect(self._update_pitch_mm_label)

        w["spin_len"].valueChanged.connect(self._schedule_preview)
        w["spin_off"].valueChanged.connect(self._schedule_preview)
        w["spin_clearance"].valueChanged.connect(self._schedule_preview)
        w["cb_type"].currentIndexChanged.connect(self._schedule_preview)
        w["cb_type"].currentIndexChanged.connect(self._on_type_changed)
        w["chk_reversed"].toggled.connect(self._schedule_preview)
        w["chk_left"].toggled.connect(self._schedule_preview)
        w["chk_e2e"].toggled.connect(self._schedule_preview)
        w["cb_runout"].currentIndexChanged.connect(self._schedule_preview)
        w["cb_start_edge"].currentIndexChanged.connect(self._schedule_preview)

        self._on_type_changed(w["cb_type"].currentIndex())

