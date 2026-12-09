"""Hand-scored examples for the main paper's history and matched-pair endpoints."""
from itertools import product
import unittest

from experiments.main.scoring import paired_row, score_group
from preference_expiry.runtime.verification import Condition, Observation


CONDITION = Condition("main", "4b", "on", 886, 1536)


class MainScoringTests(unittest.TestCase):
    def test_one_wrong_switch_and_one_truncated_flank(self):
        cases = []
        answers = []
        errors = {
            ("A", "q2", "early", "chronological"): Observation(False, "valid", 3, False),
            ("B", "q3", "late", "reversed"): Observation(False, "thinking_truncated", 1536, True),
        }
        for history, query, expiry, order in product(
            ("A", "B"), ("q1", "q2", "q3"), ("early", "late"), ("chronological", "reversed")
        ):
            cases.append(dict(history_id=history, query_variant=query, expiry_variant=expiry, order=order))
            answers.append(errors.get((history, query, expiry, order), Observation(True, "valid", 3, False)))

        # A passes the flanks and B passes the switch. Only B can recover a full pass
        # under the bound that grants credit for every invalid answer.
        for endpoint, prompts, strict, upper_bound in (
            ("target", 8, 1, 1), ("flanks", 16, 1, 2), ("all", 24, 0, 1),
        ):
            with self.subTest(endpoint=endpoint):
                score = score_group(CONDITION, cases, answers, "all", "all", endpoint)
                self.assertEqual(score["prompts"], prompts)
                self.assertEqual(score["histories"], 2)
                self.assertEqual(score["history_passes"], strict)
                self.assertEqual(score["passes_if_all_invalid_credited"], upper_bound)

    def test_paired_difference_uses_history_ids_and_right_minus_left(self):
        left = {"A": True, "B": True, "C": False, "D": False, "E": False}
        right = {"D": True, "C": True, "E": False, "B": False, "A": True}
        score = paired_row("calendar minus ordinary", CONDITION, "all", left, right)
        self.assertEqual(score["histories"], 5)
        self.assertEqual(score["left_passes"], 2)
        self.assertEqual(score["right_passes"], 3)
        self.assertEqual(score["both"], 1)
        self.assertEqual(score["left_only"], 1)
        self.assertEqual(score["right_only"], 2)
        self.assertEqual(score["right_minus_left"], 1 / 5)
