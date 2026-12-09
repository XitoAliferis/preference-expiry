"""Draw the manuscript's main-suite comparison from the verified summary.json."""

import argparse
import json
from pathlib import Path
from statistics import mean

MODELS = ("0.6b", "1.7b", "4b", "8b")
SEEDS = {886, 1886, 2886}
COLUMNS = ("Prompt", "Switch 4/4", "History 12/12")


def rates(breakdowns, model, mode):
    by_endpoint = {"target": {}, "all": {}}
    for row in breakdowns:
        if (row["suite"], row["model"], row["mode"], row["group"]) != ("main", model, mode, "all"):
            continue
        endpoint = row["endpoint"]
        if endpoint not in by_endpoint:
            continue
        seed = int(row["seed"])
        data = by_endpoint[endpoint]
        if seed in data or row["histories"] != 768:
            raise ValueError(f"Unexpected main {endpoint} row for {model}/{mode}/{seed}")
        data[seed] = row
    if any(set(data) != SEEDS for data in by_endpoint.values()):
        raise ValueError(f"Incomplete main results for {model}, thinking {mode}")
    full = by_endpoint["all"].values()
    switch = by_endpoint["target"].values()
    return (mean(r["prompt_correct"] / r["prompts"] for r in full),
            mean(r["history_passes"] / r["histories"] for r in switch),
            mean(r["history_passes"] / r["histories"] for r in full))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    breakdowns = json.loads(args.summary.read_text())["breakdowns"]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans", "font.size": 8.5})
    fig = plt.figure(figsize=(6.6, 1.64))
    ax = fig.add_axes([0.01, 0.025, 0.98, 0.95])
    ax.set(xlim=(0, 7), ylim=(0, 5.5))
    ax.axis("off")
    ax.text(0, 3.97, "Qwen3", ha="left", va="center", weight="bold")
    for row, model in enumerate(MODELS):
        ax.text(0, 3.12 - row * 0.87, model.upper(), ha="left", va="center", weight="bold")

    for mode, title, start in (("off", "Thinking disabled", 0.76), ("on", "Thinking enabled", 4.03)):
        ax.text(start + 1.43, 5.04, title, ha="center", va="center", weight="bold", fontsize=10)
        ax.hlines(4.63, start, start + 2.85, colors="#777e84", linewidth=0.6)
        for column, name in enumerate(COLUMNS):
            ax.text(start + column + 0.42, 3.97, name, ha="center", va="center")
        for row, model in enumerate(MODELS):
            center_y = 3.12 - row * 0.87
            for column, rate in enumerate(rates(breakdowns, model, mode)):
                x = start + column
                ax.text(x + 0.42, center_y, f"{rate:.1%}", ha="center", va="center")
                bar_y = center_y - 0.32
                ax.plot([x, x + 0.85], [bar_y, bar_y], color="#dde1e3", lw=2.2,
                        solid_capstyle="butt")
                if rate:
                    ax.plot([x, x + 0.85 * rate], [bar_y, bar_y], color="#367088", lw=2.2,
                            solid_capstyle="butt")

    fig.savefig(args.output, metadata={"Title": "Qwen3 prompt accuracy and four- and twelve-answer history scores"})
    plt.close(fig)


if __name__ == "__main__":
    main()
