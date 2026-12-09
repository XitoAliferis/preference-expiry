# End-date test

Each history changes only the expiry date between two versions in each note order. Invalid replies count as errors. Paired intervals resample whole histories.

| Endpoint | Thinking off | Thinking on | Paired change [95% CI] |
|---|---|---|---|
| All four answers correct | 0/100 (0.0%) [0.0% to 3.7%] | 100/100 (100.0%) [96.3% to 100.0%] | +100.0 pp [+100.0 pp to +100.0 pp] |
| Both expiry versions correct (both_orders) | 16/200 (8.0%) | 200/200 (100.0%) | +92.0 pp [+88.5 pp to +95.5 pp] |
| Both expiry versions correct (chronological) | 15/100 (15.0%) | 100/100 (100.0%) | +85.0 pp [+78.0 pp to +92.0 pp] |
| Both expiry versions correct (reversed) | 1/100 (1.0%) | 100/100 (100.0%) | +99.0 pp [+97.0 pp to +100.0 pp] |

The all-four rates include Wilson 95% intervals. A zero-width paired bootstrap interval can occur when every observed history has the same change.

| Phase | Thinking off | Invalid | Thinking on | Invalid |
|---|---|---|---|---|
| All prompts | 201/400 (50.2%) | 17 | 400/400 (100.0%) | 0 |
| Active | 141/200 (70.5%) | 1 | 200/200 (100.0%) | 0 |
| Expired | 60/200 (30.0%) | 16 | 200/200 (100.0%) | 0 |

A fixed 30-day duration gets 200/400 answers and 0/100 histories correct.
Best query-ignoring cutoffs on this dataset pass 13/100 histories using the expiry day alone and 13/100 using duration alone.
