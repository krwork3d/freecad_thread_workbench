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

# Two face diameters closer than this are the same nominal size.
#
# The value is a tenth of a millimetre because the diameter is restored
# into a QDoubleSpinBox, not kept at full precision: the metric spinbox
# carries two decimals (worst-case round-trip 0.005 mm) and the inch one
# four (0.0013 mm).  A tighter tolerance would classify the re-selected
# face as a different size and let the suggestion overwrite the restored
# pitch.  Standard diameters are at least 0.5 mm apart, so 0.01 mm can
# never merge two distinct nominal sizes.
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


def should_suggest(previous_diameter_mm, detected_diameter_mm,
                   tolerance=DIAMETER_TOLERANCE_MM):
    """Decide whether the selected face may override diameter and pitch.

    ``previous_diameter_mm`` is the diameter the panel currently targets —
    restored from settings, or the one a previous suggestion applied.
    ``None`` means nothing is known yet, so the face wins (the historical
    behaviour).

    Selecting the same nominal size again must NOT overwrite what the user
    just chose; selecting a different size should re-suggest.
    """
    if previous_diameter_mm is None:
        return True
    return abs(previous_diameter_mm - detected_diameter_mm) > tolerance
