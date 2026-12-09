# Data, units and provenance

Each main-study prompt shows both the standing preference and its temporary override. The notes are in English. Each fixture row records the notes, question, gold label, history ID and experimental factors. The model selects the answer-length label **Short** or **Detailed**. [Example prompt](example-prompt.txt)

| Study | Inputs and unit |
|---|---|
| Main | One prompt per row. Includes field edits, inclusive/exclusive cutoffs, status cues and the legacy cap comparison. [Fixtures](../experiments/main/fixtures/) · [Protocol](../experiments/main/PROTOCOL.txt) |
| Wording | 96 fresh histories × 2 phrasings × 2 meanings × 2 orders × 3 query dates. [Fixtures](../experiments/wording/fixtures/) · [Protocol](../experiments/wording/PROTOCOL.txt) |
| Higher-cap wording | Repeats the cutoff day for the same 96 histories, phrasings, meanings and orders, at three seeds with thinking-enabled 8B. [Protocol](../experiments/wording_cap/PROTOCOL.txt) · [Results](../results/wording-cap/summary.json) |
| Pilots | Development and held-out decisions and metadata keyed by prompt ID and protocol. [Predictions](../data/pilot/predictions/) · [Reports](../results/pilot/) |

The main suite has 384 matched pairs of ordinary and calendar-boundary histories. Each history crosses two inclusive expiries, two note orders and three query dates. Changing the expiry flips the label at the middle query. A switch requires all four middle-query prompts correct. A full pass requires all 12. Decoding seeds are 886, 1886 and 2886. The legacy cap comparison uses two seeds.

The shared grader reads the first nonblank final-answer line. It ignores case, strips enclosing bold markup and trailing periods, and requires a closing thinking marker when thinking is enabled. A label at the token ceiling can qualify. [Grader](../preference_expiry/runtime/grade.py)

The three raw archives retain original prompts, output text, grades, batch manifests and hash-pinned source under their historical paths. Each prediction belongs to a checkpoint, mode, seed and token ceiling. CPU replay checks the saved generations. Fresh samples can vary by hardware. [Archive checksums](../data/raw/SHA256SUMS)
