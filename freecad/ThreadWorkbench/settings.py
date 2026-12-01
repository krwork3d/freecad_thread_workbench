# -*- coding: utf-8 -*-
"""Last-used thread parameters, persisted in FreeCAD's user configuration.

FreeCAD exposes workbench preferences through ``App.ParamGet()``; the
values are written to ``user.cfg`` and survive restarts.  This is the
mechanism the bundled workbenches use (see ``Assembly/Preferences.py``
and ``Fem/fempreferencepages/dlg_settings_netgen.py`` in the FreeCAD
tree), and it is what makes the settings resettable and portable instead
of hiding them in the Windows registry via QSettings.

Every accessor degrades to the defaults from :mod:`state` when the
parameter store is unavailable, so an unwritable configuration can never
stop the task panel from opening.
"""

import FreeCAD as App

from freecad.ThreadWorkbench.state import mode_defaults

PARAM_PREFIX = "User parameter:BaseApp/Preferences/Mod/ThreadWorkbench"
SCHEMA_VERSION = 1

_warned = set()


def _group(path):
    """Return the parameter group at *path*, or ``None`` if unavailable."""
    try:
        return App.ParamGet(f"{PARAM_PREFIX}/{path}")
    except Exception as exc:  # pragma: no cover - unreachable inside FreeCAD
        if path not in _warned:
            _warned.add(path)
            App.Console.PrintWarning(
                f"[ThreadWorkbench] parameter group {path!r} unavailable, "
                f"using defaults: {exc}\n")
        return None


class ThreadSettings:
    """Typed view over the parameter group belonging to one thread mode.

    The three modes keep separate groups because their widgets differ:
    metric stores a pitch in mm, while inch and BSP store TPI and an inch
    diameter.  Sharing one group would let a metric pitch masquerade as a
    TPI value.
    """

    def __init__(self, thread_mode):
        self.mode = thread_mode
        self._defaults = mode_defaults(thread_mode)  # KeyError on a bad mode
        self._grp = _group(thread_mode)

    # ── Typed reads ────────────────────────────────────────────────

    def get_bool(self, key):
        if self._grp is None:
            return self._defaults[key]
        return self._grp.GetBool(key, self._defaults[key])

    def get_int(self, key):
        if self._grp is None:
            return self._defaults[key]
        return self._grp.GetInt(key, self._defaults[key])

    def get_float(self, key):
        if self._grp is None:
            return self._defaults[key]
        return self._grp.GetFloat(key, self._defaults[key])

    def get_str(self, key):
        if self._grp is None:
            return self._defaults[key]
        return self._grp.GetString(key, self._defaults[key])

    # ── Typed writes ───────────────────────────────────────────────

    def set_bool(self, key, value):
        if self._grp is not None:
            self._grp.SetBool(key, bool(value))

    def set_int(self, key, value):
        if self._grp is not None:
            self._grp.SetInt(key, int(value))

    def set_float(self, key, value):
        if self._grp is not None:
            self._grp.SetFloat(key, float(value))

    def set_str(self, key, value):
        if self._grp is not None:
            self._grp.SetString(key, str(value))

    # ── Lifecycle ──────────────────────────────────────────────────

    def has_saved(self):
        """True once this mode has written at least one set of values."""
        if self._grp is None:
            return False
        return self._grp.GetInt("Schema", 0) > 0

    def mark_saved(self):
        """Stamp the schema version so future migrations have a base."""
        if self._grp is not None:
            self._grp.SetInt("Schema", SCHEMA_VERSION)

    def flush(self):
        """Persist to user.cfg now, so a crash cannot lose the settings."""
        try:
            App.saveParameter()
        except Exception as exc:  # pragma: no cover
            App.Console.PrintWarning(
                f"[ThreadWorkbench] could not save parameters: {exc}\n")


def general_group():
    """The parameter group holding cross-mode options (or ``None``)."""
    return _group("General")


def _general_flag(key, default):
    grp = general_group()
    if grp is None:
        return default
    return grp.GetBool(key, default)


def remember_last_enabled():
    """Whether the panel should persist and restore last-used parameters."""
    return _general_flag("RememberLast", True)


def suggest_from_face_enabled():
    """Whether selecting a face may override diameter and pitch."""
    return _general_flag("SuggestFromFace", True)
