# When Does a Preference Expire?
## Matched Deadline Edits Expose a Year-Blind Shortcut

Xristopher Aliferis · University of Waterloo · CS 886, Fall 2026

[Read the paper (PDF)](paper/paper.pdf) · [Worked example](docs/example-prompt.txt) · [Figure and table reproduction guide](docs/paper-results.md) · [Raw outputs](https://github.com/XitoAliferis/preference-expiry/releases/tag/v1.2.0)

A user usually wants detailed answers, but asks for short replies through January 25. On February 1, the standing preference applies again. Change only the deadline to February 7 and the answer flips. This project tests whether four Qwen3 checkpoints make that switch with both instructions visible.

A rule that ignores the year passes every main history. Changing just the expiry month or year exposes the shortcut. Thinking-enabled Qwen3-8B still passes 80.5% of year-only histories.

| All 12 answers correct | Main histories (768) | Month-only edits (128) | Year-only edits (128) |
|---|---:|---:|---:|
| Year-blind rule | 100.0% | 0.0% | 0.0% |
| Qwen3-4B, thinking enabled | 70.0% | 62.5% | 56.0% |
| Qwen3-8B, thinking enabled | 92.1% | 89.1% | 80.5% |

Each history crosses two deadlines, three query dates, and two note orders. Model rates average three decoding seeds. The model names the applicable reply length. A separate wording study tests whether including or excluding the cutoff day changes the result and how much the output-token ceiling matters. [Data and scoring](docs/data.md)

## Reproduce the results

From the repository root, use Python 3.10 or later on macOS or Linux. The CPU replay uses the Python standard library. With a fresh clone, you can inspect the shipped results and run the tests immediately.

```sh
python3 -m preference_expiry results
python3 -m unittest discover -s tests
```

To regrade the saved responses, download the three raw archives using GitHub CLI while signed in with an account that has repository access. You can also download the three `.tar.gz` assets from the [v1.2.0 release](https://github.com/XitoAliferis/preference-expiry/releases/tag/v1.2.0) and place them in `data/raw/`.

```sh
gh release download v1.2.0 --pattern '*.tar.gz' --dir data/raw
python3 -m preference_expiry reproduce
python3 -m preference_expiry results --reports build/reports
```

Once the files are downloaded, replay works offline without a GPU. Allow about 1.2 GB of additional disk space. The command verifies the archive checksums, grades the saved responses, and checks the regenerated reports against the shipped results. Use `python3 -m preference_expiry reproduce --study wording` for the paired wording test alone. [Study-by-study guide](docs/paper-results.md)

## Repository guide

| Location | Contents |
|---|---|
| [Paper](paper/) | Final PDF, editable LaTeX, bibliography, figure, and build instructions |
| [Experiments](experiments/) | Frozen protocols, prompts, model runs, and pilot studies |
| [Runtime and replay](preference_expiry/) | Model configuration, grading, verification, and command-line entry points |
| [Results](results/) and [analysis](analysis/) | Reported values and the scripts for computing figures, intervals, and diagnostic comparisons |
| [GPU generation guide](docs/generation.md) | Pinned checkpoints, software versions, and Slurm instructions for generating fresh completions |
| [Citation metadata](CITATION.cff) | Project title, author, repository, and release version |
