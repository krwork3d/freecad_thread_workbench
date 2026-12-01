"""Unit tests for the FreeCAD-independent persistence policy.

These cover the two pieces of logic that decide whether a remembered
setting survives a face selection: the default table and the
suggest-gating rule.  No FreeCAD, no PySide, no GUI.

Run with: python -m pytest
"""

import pytest

from freecad.ThreadWorkbench.state import (
    DEFAULTS,
    DIAMETER_TOLERANCE_MM,
    mode_defaults,
    should_suggest,
)


class TestShouldSuggest:
    def test_no_previously_used_face_trusts_the_selection(self):
        assert should_suggest(None, 10.0) is True

    def test_same_face_keeps_the_current_settings(self):
        assert should_suggest(10.0, 10.0) is False

    def test_difference_within_tolerance_keeps_the_current_settings(self):
        assert should_suggest(10.0, 10.0 + DIAMETER_TOLERANCE_MM / 2) is False

    def test_different_face_triggers_a_suggestion(self):
        assert should_suggest(6.0, 10.0) is True

    def test_difference_beyond_tolerance_triggers_a_suggestion(self):
        assert should_suggest(10.0, 10.0 + 10 * DIAMETER_TOLERANCE_MM) is True

    def test_sub_tolerance_rounding_is_ignored(self):
        # A recomputed radius must not look like a new workpiece.
        assert should_suggest(9.73, 9.728) is False
        assert should_suggest(0.8263 * 25.4, 0.82634 * 25.4) is False

    def test_force_wins_even_on_the_same_face(self):
        assert should_suggest(10.0, 10.0, force=True) is True

    def test_disabled_preference_blocks_suggestions(self):
        assert should_suggest(None, 10.0, enabled=False) is False
        assert should_suggest(6.0, 10.0, enabled=False) is False

    def test_skip_first_suppresses_one_evaluation(self):
        # Migrating settings that predate FaceDiameter: keep them this once.
        assert should_suggest(6.0, 10.0, skip_first=True) is False

    def test_skip_first_does_not_override_force(self):
        assert should_suggest(10.0, 10.0, skip_first=True, force=True) is True


class TestDefaults:
    @pytest.mark.parametrize("mode", ["metric", "inch", "bsp"])
    def test_every_mode_has_the_full_option_set(self, mode):
        common = {
            "Length",
            "Offset",
            "Clearance",
            "Type",
            "Runout",
            "Reversed",
            "LeftHanded",
            "EdgeToEdge",
            "LivePreview",
        }
        assert common <= set(DEFAULTS[mode])

    def test_metric_stores_pitch_in_mm(self):
        assert DEFAULTS["metric"]["Diameter"] == 10.0
        assert DEFAULTS["metric"]["Pitch"] == 1.5

    @pytest.mark.parametrize("mode", ["inch", "bsp"])
    def test_tpi_modes_store_inch_diameter_and_tpi(self, mode):
        assert "DiameterInch" in DEFAULTS[mode]
        assert "TPI" in DEFAULTS[mode]
        assert "Pitch" not in DEFAULTS[mode]

    def test_mode_defaults_returns_a_copy(self):
        defaults = mode_defaults("metric")
        defaults["Diameter"] = 999.0
        assert DEFAULTS["metric"]["Diameter"] == 10.0

    @pytest.mark.parametrize("mode", ["metric", "inch", "bsp"])
    def test_face_diameter_starts_unknown(self, mode):
        # 0.0 is the "never recorded" sentinel used by the migration path.
        assert DEFAULTS[mode]["FaceDiameter"] == 0.0

    def test_unknown_mode_raises(self):
        with pytest.raises(KeyError):
            mode_defaults("acme")
