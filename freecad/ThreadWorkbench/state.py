# -*- coding: utf-8 -*-
"""Persistent thread parameters — defaults and suggestion policy.

This module is deliberately free of FreeCAD and PySide imports so the
data model and the "should the selected face override my settings?" rule
can be unit-tested outside FreeCAD (see ``tests/test_state.py``).

The default table doubles as the schema: every key here is a key that
:mod:`freecad.ThreadWorkbench.settings` reads, so a missing entry would
silently fall back to a hard-coded value.  ``tests/test_state.py`` guards
the required subset.
"""

# Two face diameters closer than this are the same workpiece size.
#
# The faces compared are both measured from the B-rep, so the tolerance
# only has to absorb recompute noise — but 0.01 mm is also far below the
# >= 0.5 mm spacing between standard thread sizes, so it can never merge
# two distinct nominal sizes.
DIAMETER_TOLERANCE_MM = 0.01

_OPTIONS = {
    "Length": 20.0,
    "Offset": 0.0,
    "Clearance": 0.05,
    "Type": 0,              # 0 = external, 1 = internal
    "Runout": "pocket",
    "Reversed": False,
    "LeftHanded": False,
    "EdgeToEdge": False,
    "LivePreview": False,
    # Diameter (mm) of the face the current settings were last used on,
    # or 0.0 when unknown.  Not a user-visible option: it lets the panel
    # tell "same workpiece, keep my thread" from "different workpiece,
    # suggest a new size".
    "FaceDiameter": 0.0,
}

DEFAULTS = {
    "metric": {"Diameter": 10.0, "Pitch": 1.5, **_OPTIONS},
    "inch": {"DiameterInch": 0.25, "TPI": 20, **_OPTIONS},
    "bsp": {"DiameterInch": 0.825, "TPI": 14, **_OPTIONS},
}


def mode_defaults(thread_mode):
    """Return a mutable copy of the defaults for *thread_mode*.

    Raises ``KeyError`` for an unknown mode so a typo in a command name
    fails loudly instead of silently persisting under a stray group.
    """
    return dict(DEFAULTS[thread_mode])


def should_suggest(previous_face_mm, detected_face_mm,
                   tolerance=DIAMETER_TOLERANCE_MM,
                   *, skip_first=False, enabled=True, force=False):
    """Decide whether the selected face may override diameter and pitch.

    ``previous_face_mm`` is the diameter of the face the current settings
    were last used on — *not* the saved thread diameter.  The two differ
    whenever the chosen thread is smaller than the selected surface
    (undersize thread, oversize stock before the pre-cut, or a deliberate
    manual choice), and comparing the thread to the face would replace the
    restore on every open.

    ``skip_first`` suppresses exactly one evaluation, used when settings
    were written by a version that did not record the face diameter.
    ``enabled`` is the "Suggest from face" preference; ``force`` wins over
    everything.
    """
    if force:
        return True
    if skip_first or not enabled:
        return False
    if previous_face_mm is None:
        return True
    return abs(previous_face_mm - detected_face_mm) > tolerance
