"""Small CPU regressions for the pilot's dates, scoring units and saved records."""
import unittest

from experiments.pilot.calendar import components
from experiments.pilot.calendar.run import prepare_cell, verify
from experiments.pilot.paths import NEW_PREDICTIONS, PILOT, PREDICTIONS, prediction_directory


class PilotHistoryTests(unittest.TestCase):
    def test_recorded_and_new_run_ids_use_separate_directories(self):
        self.assertEqual(prediction_directory("scale-4b-886"), PREDICTIONS / "scale-4b-886")
        self.assertEqual(prediction_directory("fresh-dev"), NEW_PREDICTIONS / "fresh-dev")

    def test_single_field_edits_expose_the_expected_shortcuts(self):
        rows = components.build()
        scores = components.baselines(rows)
        self.assertEqual(len(rows), 64)
        self.assertEqual(scores["full_inclusive_date"]["all"]["all_four"], 16)
        self.assertEqual(scores["day_number_only"]["all"]["all_four"], 0)
        self.assertEqual(scores["month_day_only"]["year"]["all_four"], 0)

    def test_recorded_calendar_cell_regrades_with_shared_runtime(self):
        root = PILOT / "calendar"
        cases, protocol, settings = prepare_cell(root / "component.jsonl", "4b", "off", 886)
        self.assertEqual(len(cases), 64)
        verify(root / "component-runs" / "4b-off-886", settings, cases, protocol)
