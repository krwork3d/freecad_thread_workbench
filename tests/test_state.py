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
    def test_no_known_diameter_trusts_the_face(self):
        assert should_suggest(None, 10.0) is True

    def test_same_diameter_keeps_the_restored_value(self):
        assert should_suggest(10.0, 10.0) is False

    def test_difference_within_tolerance_keeps_the_restored_value(self):
        assert should_suggest(10.0, 10.0 + DIAMETER_TOLERANCE_MM / 2) is False

    def test_different_diameter_triggers_a_new_suggestion(self):
        assert should_suggest(6.0, 10.0) is True

    def test_difference_beyond_tolerance_triggers_a_new_suggestion(self):
        assert should_suggest(10.0, 10.0 + 10 * DIAMETER_TOLERANCE_MM) is True

    def test_metric_spinbox_rounding_does_not_trigger_a_resuggestion(self):
        # A 9.728 mm face is restored into a two-decimal spinbox as 9.73.
        # That rounding must not be mistaken for a different nominal size.
        assert should_suggest(9.73, 9.728) is False

    def test_inch_spinbox_rounding_does_not_trigger_a_resuggestion(self):
        # Four decimals in inches is ~0.0013 mm of round-trip error.
        assert should_suggest(0.8263 * 25.4, 0.82634 * 25.4) is False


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

    def test_unknown_mode_raises(self):
        with pytest.raises(KeyError):
            mode_defaults("acme")
