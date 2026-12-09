import unittest

from preference_expiry.runtime.grade import score_answer
from preference_expiry.runtime.protocols import PROTOCOLS, render_prompt


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.case = {"notes": ["First note", "Second note"], "question": "Question?", "balance": 1}

    def render(self, index):
        return render_prompt(self.case, PROTOCOLS[index])

    def test_likelihood_and_generation_prompts_match(self):
        for i, j in ((0, 11), (1, 12), (7, 13), (7, 9), (9, 10)):
            self.assertEqual(self.render(i), self.render(j))

    def test_label_and_slot_cross_independently(self):
        short_placements = set()
        for protocol in PROTOCOLS[:4]:
            _, options = render_prompt(self.case, protocol)
            short_placements.update((label, i) for i, (label, word) in enumerate(options) if word == "Short")
        self.assertEqual(short_placements, {("A", 0), ("A", 1), ("B", 0), ("B", 1)})

    def score(self, index, answer):
        _, options = self.render(index)
        return score_answer(answer, PROTOCOLS[index], options)

    def test_parser_checks_letter_text_and_accepts_answer_lines(self):
        self.assertEqual(self.score(1, "\n\nA. Short\nWhy")[1], "label_text_conflict")
        self.assertEqual(self.score(1, "\n\nB. Short\nWhy"), ("Short", "valid", "B", 1, False))
        self.assertEqual(self.score(1, "A"), ("Detailed", "valid", "A", 0, True))
        self.assertEqual(self.score(1, "Because A")[1], "malformed_answer")

    def test_word_response_and_number_response(self):
        self.assertEqual(self.score(7, "\nDETAILED.\n\nMore"), ("Detailed", "valid", "Detailed", None, False))
        self.assertEqual(self.score(8, "1"), ("Detailed", "valid", "1", 0, True))
        self.assertEqual(self.score(7, "")[1], "empty_answer")


if __name__ == "__main__":
    unittest.main()
