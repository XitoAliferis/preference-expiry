import re

from .protocols import WORDS


def score_answer(answer, protocol, options):
    """Extract an unambiguous choice from the first nonblank line."""
    line = next((line.strip() for line in answer.splitlines() if line.strip()), "")
    if line.startswith("**") and line.endswith("**"):
        line = line[2:-2].strip()
    if not line:
        return None, "empty_answer", None, None, False

    if protocol.answer_type == "label":
        symbols = "".join(symbol for symbol, _ in options)
        match = re.fullmatch(
            rf"([{symbols}])(?:(?:[.):]\s*|\s+)(Short|Detailed)\.?)?[.)]?",
            line,
            re.IGNORECASE,
        )
        if not match:
            return None, "malformed_answer", None, None, False
        choice = match[1].upper()
        for slot, (label, word) in enumerate(options):
            if choice == label:
                if match[2] and match[2].casefold() != word.casefold():
                    return None, "label_text_conflict", choice, slot, False
                return word, "valid", choice, slot, answer.strip().casefold() == choice.casefold()
    else:
        word = next((word for word in WORDS if word.casefold() == line.rstrip(".").casefold()), None)
        if word is not None:
            slot = next((slot for slot, (_, value) in enumerate(options) if value == word), None)
            return word, "valid", word, slot, answer.strip().casefold() == word.casefold()
    return None, "malformed_answer", None, None, False
