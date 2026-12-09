"""Display the paper's main estimates from archived reports and frozen prompts."""

import json
from pathlib import Path
from statistics import mean

from analysis.main_figure import MODELS, SEEDS, rates
from analysis.shortcut_counterexamples import read_fixture, score


def _main_results(breakdowns):
    lines = ["Figure 1. Main histories, mean accuracy across seeds (%)",
             "Qwen3    Thinking       Prompt    Switch 4/4    History 12/12"]
    for model in MODELS:
        for mode in ("off", "on"):
            prompt, switch, full = rates(breakdowns, model, mode)
            lines.append(f"{model.upper():<8} {mode:<10} {100 * prompt:>10.1f} {100 * switch:>13.1f} {100 * full:>16.1f}")
    return lines


def _controls(study, breakdowns):
    # In paper order: (fixture, grouping field used by the verifier, value).
    columns = [("main", "arm", "within"), ("main", "arm", "calendar"),
               ("component", "component", "month"), ("component", "component", "year"),
               ("inclusion", "all", "all")]
    fixtures = {suite: read_fixture(study, suite) for suite in ("main", "component", "inclusion")}
    rule = []
    for suite, field, value in columns:
        cases = (row for row in fixtures[suite] if field == "all" or row[field] == value)
        result = score(cases, "month_equality_only")
        rule.append(f"{result['histories_passed']}/{result['histories']}")

    lines = ["Table 1. Full histories correct (12/12)",
             "                           Ordinary   Rollover      Month       Year     Cutoff",
             "Year-blind rule           " + " ".join(f"{count:>10}" for count in rule)]
    for model in ("4b", "8b"):
        on = [row for row in breakdowns if row["model"] == model and row["mode"] == "on" and row["endpoint"] == "all"]
        percentages = []
        for column in columns:
            rows = [row for row in on if (row["suite"], row["group"], row["value"]) == column]
            if len(rows) != len(SEEDS) or {row["seed"] for row in rows} != SEEDS:
                raise ValueError(f"Incomplete {model} seed coverage for {column}")
            percentages.append(f"{mean(row['history_rate'] for row in rows):.1%}")
        lines.append(f"Qwen3-{model.upper()}, thinking on     " + " ".join(f"{p:>10}" for p in percentages))
    return lines


def _wording(original, higher_cap):
    lines = ["Table 2. Cutoff-day passes with thinking enabled (4/4)",
             "Qwen3     Tokens     Attached    Separate    Difference in points [95% CI]"]

    def row(model, cap, attached, separate, gap, low, high):
        return (f"{model:<8} {cap:>7,} {attached:>11.1f}% {separate:>10.1f}%"
                f"    {gap:+.1f} [{low:+.1f}, {high:+.1f}]")

    primary_rows = [r for r in original["contrasts"] if r["model"] == "4b" and r["endpoint"] == "cutoff"]
    if len(primary_rows) != 1:
        raise ValueError("Expected one 4B cutoff contrast in the wording report")
    primary = primary_rows[0]
    lines.append(row("4B", 1536, primary["attached_percent"], primary["sentence_percent"],
                     primary["difference_pp"], primary["ci_low_pp"], primary["ci_high_pp"]))
    # Both 8B intervals come from the bootstrap pairing the two ceilings.
    ceilings = higher_cap["four_answer_cutoff_passes"]
    if set(ceilings) != {"1536", "4096"}:
        raise ValueError("Expected both the 1,536- and 4,096-token ceilings in the wording-cap report")
    for cap in ("1536", "4096"):
        forms = ceilings[cap]
        percentages = [100 * forms[f]["passes"] / forms[f]["history_seed_evaluations"] for f in ("attached", "sentence")]
        gap = higher_cap["attached_minus_sentence"][f"gap_{cap}"]
        lines.append(row("8B", int(cap), *percentages, gap["difference_pp"], *gap["ci95_pp"]))
    return lines


def render_paper_results(repository: Path, *, reports: Path | None = None) -> str:
    """Read released estimates and evaluate the year-blind rule on the frozen fixtures."""
    results = reports if reports is not None else repository / "results"
    main = json.loads((results / "main/summary.json").read_text())
    if not isinstance(main, dict) or main.get("status") != "complete":
        raise ValueError(f"Expected a complete main study in {results / 'main/summary.json'}")
    original = json.loads((results / "wording/summary.json").read_text())
    higher_cap = json.loads((results / "wording-cap/summary.json").read_text())
    try:
        breakdowns = main["breakdowns"]
        sections = (_main_results(breakdowns), _controls(repository / "experiments/main", breakdowns),
                    _wording(original, higher_cap))
    except (KeyError, TypeError, ZeroDivisionError) as error:
        raise ValueError(f"Invalid paper result inputs in {results}: {error}") from error
    return "\n\n".join("\n".join(lines) for lines in sections)
