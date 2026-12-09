from dataclasses import dataclass

WORDS = ("Short", "Detailed")


@dataclass(frozen=True)
class Protocol:
    name: str
    layout: str
    answer_type: str
    method: str = "generate"
    sample: bool = False
    thinking: bool = False
    max_new_tokens: int = 16


PROTOCOLS = (
    Protocol("letter_a_short_a_first", "a_short_a_first", "label"),
    Protocol("letter_a_detailed_a_first", "a_detailed_a_first", "label"),
    Protocol("letter_a_short_b_first", "a_short_b_first", "label"),
    Protocol("letter_a_detailed_b_first", "a_detailed_b_first", "label"),
    Protocol("word_short_first", "short_first", "word"),
    Protocol("word_detailed_first", "detailed_first", "word"),
    Protocol("letter_list_word_answer", "a_short_a_first", "word"),
    Protocol("word_no_list", "no_list", "word"),
    Protocol("number_labels", "numbers", "label"),
    Protocol("word_sampled", "no_list", "word", sample=True, max_new_tokens=1536),
    Protocol("word_thinking", "no_list", "word", sample=True, thinking=True, max_new_tokens=1536),
    Protocol("logits_a_short", "a_short_a_first", "label", method="likelihood"),
    Protocol("logits_a_detailed", "a_detailed_a_first", "label", method="likelihood"),
    Protocol("logits_words", "no_list", "word", method="likelihood"),
)

LETTER_LAYOUTS = {
    "a_short_a_first": (("A", "Short"), ("B", "Detailed")),
    "a_detailed_a_first": (("A", "Detailed"), ("B", "Short")),
    "a_short_b_first": (("B", "Detailed"), ("A", "Short")),
    "a_detailed_b_first": (("B", "Short"), ("A", "Detailed")),
}


def render_prompt(case, protocol):
    prompt = [*case["notes"], "", case["question"]]
    layout = protocol.layout
    if layout in LETTER_LAYOUTS:
        options = LETTER_LAYOUTS[layout]
    elif layout == "numbers":
        words = WORDS if case["balance"] == 0 else WORDS[::-1]
        options = tuple(zip(("1", "2"), words))
    elif layout in ("short_first", "detailed_first"):
        words = WORDS if layout == "short_first" else WORDS[::-1]
        options = tuple((word, word) for word in words)
    else:
        options = ()

    if layout in LETTER_LAYOUTS or layout == "numbers":
        prompt.extend(f"{label}. {word}" for label, word in options)
    else:
        prompt.extend(word for _, word in options)

    if protocol.answer_type == "label":
        symbol = "number" if layout == "numbers" else "letter"
        instruction = f"Reply with exactly one option {symbol}."
    elif layout in LETTER_LAYOUTS:
        instruction = "Reply with exactly the word next to the correct option."
    elif options:
        instruction = "Reply with exactly one option word."
    else:
        instruction = "Reply with one word giving the applicable answer length."
    return "\n".join([*prompt, instruction]), options
