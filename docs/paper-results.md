# Reproduce the paper’s figures and tables

From the repository root, run `python3 -m preference_expiry reproduce` to populate `build/raw/` and `build/reports/`. The replay uses the standard library. For the optional analyses below, the reference environment used Python 3.10 with these package versions. Run the install command in a virtual environment.

```sh
python3 -m pip install -e '.[analysis]' 'numpy==2.2.6' 'matplotlib==3.10.9'
```

Figure 1 uses the regenerated main report. PDF creation timestamps can differ between runs.

## Figure 1 and the main contrasts

[Figure 1](../results/figure1.pdf) averages three per-seed rates per checkpoint and thinking mode. A switch requires the four middle-query answers correct. A full pass adds all eight surrounding-date answers. [Main summary](../results/main/summary.md)

```sh
python3 -m analysis.main_figure build/reports/main/summary.json build/figure1.pdf
python3 -m analysis.paired_intervals data/raw/verified-study.tar.gz
python3 -m analysis.order_interval build/raw/main
python3 -m analysis.main_paired_uncertainty build/raw/main > build/main-paired-uncertainty.csv
cmp results/supplementary/main-paired-uncertainty.csv build/main-paired-uncertainty.csv
```

For main contrasts, resample the 384 pairs within four calendar strata, retaining both placements and paired seeds. The [paired estimates](../results/supplementary/main-paired-uncertainty.csv) include discordant counts and leave intervals blank for constant bootstrap contrasts. The exploratory 4B thinking-on minus off full-history difference is 70.0 points (95% interval 67.1 to 72.8). The older [paired.csv](../results/main/paired.csv) reports 2,000 draws per seed.

## Table 1 and the shortcut audit

The year-blind rule passes 384/384 histories in each main arm and 0/128 in each isolated month or year control. The fixture audit reproduces Table 1's fixed-duration and day-number baselines. The shortcut analysis scores the year-blind rule from the text of the prompts.

```sh
python3 -m experiments.main.generate_fixtures --verify > build/fixture-check.json
cmp experiments/main/fixture-check.json build/fixture-check.json
python3 -m analysis.shortcut_counterexamples experiments/main --wording-dir experiments/wording
```

Table 1 uses the rule scores and full-history pass rates. Its six control intervals come from `main.full_history_control_rates` in the behavioral diagnostics. The breakdown CSV also contains separate per-seed estimates. All 16,000 final-suite prompts query on or after onset. The development pilot includes pre-start queries. [Fixture checks](../experiments/main/fixture-check.json) · [Breakdowns](../results/main/breakdowns.csv) · [Rebuild the control intervals](#behavioral-diagnostics-and-uncertainty)

## Table 2 and the wording follow-up

At 1,536 tokens, each phrasing has 288 history–seed evaluations (96 histories × 3 seeds). A cutoff-day pass requires both meanings correct in both note orders. At 4B, attached and separate phrasing pass 144 and 43 times. At 8B, they pass 242 and 120. [Cutoff rows](../results/wording/summary.json)

```sh
python3 -m analysis.wording_meaning build/raw/wording
python3 -m analysis.independent_stats build/raw/wording build/reports/wording/summary.json --write build/wording-independent.json
python3 -m analysis.wording_bounds build/raw/wording --write build/wording-bounds.json
cmp results/supplementary/independent-check.json build/wording-independent.json
cmp results/supplementary/invalid-answer-bounds.json build/wording-bounds.json
```

The bootstrap samples histories within three date strata, keeping both forms and all seeds. In the exploratory 4B breakdown, attaching the qualifier helps on inclusive cutoffs and hurts on exclusive ones. The [invalid-answer bounds](../results/supplementary/invalid-answer-bounds.json) apply at the tested ceiling.

## Higher token ceiling

```sh
python3 -m preference_expiry reproduce --study wording-cap
```

This verifies both wording archives and reconstructs every 8B cutoff-day pair. Table 2 takes both 8B **4/4** intervals from the cap report. The exploratory **2/2** intervals by meaning at the original ceiling come from `analysis.wording_meaning`. The cap report also gives per-seed passes, errors by phrasing and exact text matches. [Cap report](../results/wording-cap/summary.json) · [Frozen protocol](../experiments/wording_cap/PROTOCOL.txt)

| Ceiling | Attached passes | Separate passes | Gap in points (95% interval) |
|---|---:|---:|---:|
| 1,536 | 242/288 | 120/288 | +42.4 (+35.4 to +49.0) |
| 4,096 | 277/288 | 216/288 | +21.2 (+15.6 to +26.7) |

The gap changed by −21.2 points (95% interval −26.7 to −15.3). The original 8B replication’s separately frozen bootstrap gave +35.8 to +49.0 at the lower ceiling. All 2,047 below-ceiling texts matched exactly. All 257 ceiling-length texts matched the higher-cap prefix. One answer remained truncated.

## Behavioral diagnostics and uncertainty

```sh
python3 -m analysis.behavioral_diagnostics build/raw/main build/raw/wording --write build/behavioral-diagnostics.json
cmp build/behavioral-diagnostics.json results/supplementary/behavioral-diagnostics.json
```

In the [report](../results/supplementary/behavioral-diagnostics.json), compare thinking-enabled 8B’s year-only errors where the year-blind rule fails and succeeds. At the middle query there are 20/768 versus 13/768 errors (`main.year_shortcut_alignment_middle_query`). Across all query dates there are 43/2,304 versus 62/2,304 (`main.shortcut_alignment`). Both intervals include zero.

Other entries cover invalid-label rates, field-edit and original cutoff-day intervals, and paired changes on the 64 status-cue histories. For the wording study, they compare both-orders-correct rates by meaning, estimate the within-history difference of those effects, and distinguish wrong labels, truncations and other invalid answers. Prompt counts include repeated seeds. Pointwise intervals retain all three seeds within each resampled history.

## Appendix A

```sh
python3 -m analysis.score_sensitivity build/raw/main > build/score-sensitivity.json
python3 -m analysis.cap_labels build/raw/main build/raw/wording
python3 -m analysis.checkpoint_hardware build/raw/main
```

The seed table uses [per-seed](../results/main/conditions.csv) and [across-seed](../results/main/repeated.csv) counts. The hardware check identifies 4B/8B shard pairs on the same GPU class. Of 113 capped outputs with a valid label, five were correct. The [pilot guide](../experiments/pilot/README.md) covers word-list order, cap, field and sampler controls.
