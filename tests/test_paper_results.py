"""Check that the quick view uses the paper's endpoints and uncertainty estimates."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from preference_expiry.paper_results import render_paper_results


REPOSITORY = Path(__file__).resolve().parents[1]


class PaperResultsTests(unittest.TestCase):
    def test_published_controls_and_paired_ceiling_intervals(self):
        # The reports and the study fixtures may live in different directories.
        with TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            (checkout / "experiments").symlink_to(REPOSITORY / "experiments", target_is_directory=True)
            view = render_paper_results(checkout, reports=REPOSITORY / "results")
        rows = [" ".join(row.split()) for row in view.splitlines()]
        self.assertIn("Year-blind rule 384/384 384/384 0/128 0/128 0/96", rows)
        self.assertIn("Qwen3-8B, thinking on 91.0% 93.3% 89.1% 80.5% 57.3%", rows)
        # The original 8B wording study and cap study give different intervals
        # at the lower ceiling. Table 2 pairs the two ceilings in the cap study.
        self.assertIn("8B 1,536 84.0% 41.7% +42.4 [+35.4, +49.0]", rows)
        self.assertIn("8B 4,096 96.2% 75.0% +21.2 [+15.6, +26.7]", rows)

    def test_missing_higher_ceiling_is_reported(self):
        with TemporaryDirectory() as tmp:
            reports = Path(tmp)
            for study in ("main", "wording"):
                (reports / study).symlink_to(REPOSITORY / "results" / study, target_is_directory=True)
            folder = reports / "wording-cap"
            folder.mkdir()
            report = json.loads((REPOSITORY / "results/wording-cap/summary.json").read_text())
            del report["four_answer_cutoff_passes"]["4096"]
            (folder / "summary.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "4,096-token"):
                render_paper_results(REPOSITORY, reports=reports)
