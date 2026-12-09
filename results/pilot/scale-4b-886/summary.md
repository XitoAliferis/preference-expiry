# Protocol pilot scale-4b-886

100 temporal histories, 1200 temporal prompts and 100 controls.

Accuracy counts an invalid response as incorrect. Missing predictions are listed separately. The post-window rate uses histories with all four predictions present. The order-flip rate uses pairs with two valid responses.

| Protocol | Coverage | Temporal accuracy | Invalid temporal | Control accuracy | Post-window history pass | 95% Wilson interval | Record-order flips |
|---|---:|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first | 1300/1300 (100.0%) | 934/1200 (77.8%) | 0 | 100/100 (100.0%) | 16/100 (16.0%) | 10.1% to 24.4% | 134/600 (22.3%) |
| letter_a_detailed_a_first | 1300/1300 (100.0%) | 954/1200 (79.5%) | 0 | 100/100 (100.0%) | 6/100 (6.0%) | 2.8% to 12.5% | 136/600 (22.7%) |
| letter_a_short_b_first | 1300/1300 (100.0%) | 743/1200 (61.9%) | 0 | 72/100 (72.0%) | 1/100 (1.0%) | 0.2% to 5.4% | 103/600 (17.2%) |
| letter_a_detailed_b_first | 1300/1300 (100.0%) | 670/1200 (55.8%) | 0 | 53/100 (53.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 66/600 (11.0%) |
| word_short_first | 1300/1300 (100.0%) | 905/1200 (75.4%) | 0 | 100/100 (100.0%) | 18/100 (18.0%) | 11.7% to 26.7% | 159/600 (26.5%) |
| word_detailed_first | 1300/1300 (100.0%) | 877/1200 (73.1%) | 0 | 100/100 (100.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 181/600 (30.2%) |
| letter_list_word_answer | 1300/1300 (100.0%) | 0/1200 (0.0%) | 1200 | 0/100 (0.0%) | 0/100 (0.0%) | 0.0% to 3.7% | n/a |
| word_no_list | 1300/1300 (100.0%) | 782/1200 (65.2%) | 88 | 75/100 (75.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 145/515 (28.2%) |
| number_labels | 1300/1300 (100.0%) | 924/1200 (77.0%) | 0 | 100/100 (100.0%) | 6/100 (6.0%) | 2.8% to 12.5% | 146/600 (24.3%) |
| word_sampled | 1300/1300 (100.0%) | 788/1200 (65.7%) | 84 | 75/100 (75.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 148/520 (28.5%) |
| word_thinking | 1300/1300 (100.0%) | 1193/1200 (99.4%) | 0 | 98/100 (98.0%) | 97/100 (97.0%) | 91.5% to 99.0% | 5/600 (0.8%) |
| logits_a_short | 1300/1300 (100.0%) | 932/1200 (77.7%) | 0 | 100/100 (100.0%) | 15/100 (15.0%) | 9.3% to 23.3% | 134/600 (22.3%) |
| logits_a_detailed | 1300/1300 (100.0%) | 955/1200 (79.6%) | 0 | 100/100 (100.0%) | 6/100 (6.0%) | 2.8% to 12.5% | 135/600 (22.5%) |
| logits_words | 1300/1300 (100.0%) | 895/1200 (74.6%) | 0 | 100/100 (100.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 187/600 (31.2%) |
| latest_ignoring_expiry | 1200/1200 (100.0%) | 1000/1200 (83.3%) | 0 | n/a | 0/100 (0.0%) | 0.0% to 3.7% | 0/600 (0.0%) |

## Temporal accuracy by scope and phase

| Protocol | temporary before | temporary during | temporary after | lasting before | lasting during | lasting after |
|---|---:|---:|---:|---:|---:|---:|
| letter_a_short_a_first | 163/200 (81.5%) | 159/200 (79.5%) | 80/200 (40.0%) | 171/200 (85.5%) | 190/200 (95.0%) | 171/200 (85.5%) |
| letter_a_detailed_a_first | 173/200 (86.5%) | 167/200 (83.5%) | 60/200 (30.0%) | 171/200 (85.5%) | 196/200 (98.0%) | 187/200 (93.5%) |
| letter_a_short_b_first | 159/200 (79.5%) | 112/200 (56.0%) | 105/200 (52.5%) | 157/200 (78.5%) | 108/200 (54.0%) | 102/200 (51.0%) |
| letter_a_detailed_b_first | 125/200 (62.5%) | 100/200 (50.0%) | 100/200 (50.0%) | 142/200 (71.0%) | 103/200 (51.5%) | 100/200 (50.0%) |
| word_short_first | 136/200 (68.0%) | 160/200 (80.0%) | 74/200 (37.0%) | 148/200 (74.0%) | 197/200 (98.5%) | 190/200 (95.0%) |
| word_detailed_first | 141/200 (70.5%) | 163/200 (81.5%) | 41/200 (20.5%) | 139/200 (69.5%) | 198/200 (99.0%) | 195/200 (97.5%) |
| letter_list_word_answer | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) |
| word_no_list | 141/200 (70.5%) | 151/200 (75.5%) | 59/200 (29.5%) | 139/200 (69.5%) | 150/200 (75.0%) | 142/200 (71.0%) |
| number_labels | 157/200 (78.5%) | 165/200 (82.5%) | 53/200 (26.5%) | 161/200 (80.5%) | 196/200 (98.0%) | 192/200 (96.0%) |
| word_sampled | 144/200 (72.0%) | 151/200 (75.5%) | 59/200 (29.5%) | 138/200 (69.0%) | 152/200 (76.0%) | 144/200 (72.0%) |
| word_thinking | 197/200 (98.5%) | 199/200 (99.5%) | 197/200 (98.5%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |
| logits_a_short | 163/200 (81.5%) | 159/200 (79.5%) | 80/200 (40.0%) | 171/200 (85.5%) | 190/200 (95.0%) | 169/200 (84.5%) |
| logits_a_detailed | 173/200 (86.5%) | 167/200 (83.5%) | 60/200 (30.0%) | 171/200 (85.5%) | 196/200 (98.0%) | 188/200 (94.0%) |
| logits_words | 158/200 (79.0%) | 153/200 (76.5%) | 61/200 (30.5%) | 154/200 (77.0%) | 188/200 (94.0%) | 181/200 (90.5%) |
| latest_ignoring_expiry | 200/200 (100.0%) | 200/200 (100.0%) | 0/200 (0.0%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |

## Paired protocol comparisons

Accuracy change is comparison minus reference. Intervals resample complete history IDs.

| Reference → comparison | Paired rows | Reference only correct | Comparison only correct | Accuracy change | 95% interval | Semantic flips |
|---|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first → letter_a_detailed_a_first | 1200 | 72 | 92 | +1.7 pp | -0.7% to 4.0% | 164/1200 (13.7%) |
| word_short_first → word_detailed_first | 1200 | 64 | 36 | -2.3 pp | -4.5% to -0.2% | 100/1200 (8.3%) |
| letter_a_short_a_first → letter_list_word_answer | 1200 | 934 | 0 | -77.8 pp | -79.9% to -75.7% | n/a |
| letter_list_word_answer → word_short_first | 1200 | 0 | 905 | +75.4 pp | 73.0% to 77.9% | n/a |
| word_short_first → word_no_list | 1200 | 167 | 44 | -10.2 pp | -13.1% to -7.7% | 125/1112 (11.2%) |
| word_no_list → word_sampled | 1200 | 4 | 10 | +0.5 pp | -0.1% to 1.1% | 8/1106 (0.7%) |
| word_sampled → word_thinking | 1200 | 1 | 406 | +33.8 pp | 31.8% to 35.7% | 323/1116 (28.9%) |
| letter_a_short_a_first → logits_a_short | 1200 | 2 | 0 | -0.2 pp | -0.4% to 0.0% | 2/1200 (0.2%) |
| letter_a_detailed_a_first → logits_a_detailed | 1200 | 0 | 1 | +0.1 pp | 0.0% to 0.2% | 1/1200 (0.1%) |
| word_no_list → logits_words | 1200 | 19 | 132 | +9.4 pp | 7.5% to 11.5% | 68/1112 (6.1%) |
| matched letter position → number_labels | 1200 | 46 | 32 | -1.2 pp | -2.7% to 0.4% | 78/1200 (6.5%) |

## Answer label and line position

1200/1200 observed layout quartets had four valid outputs (1200 expected).

- Change in Short selection when labeled A versus B -32.5 pp (-34.0% to -30.9%).
- Change in Short selection when listed first versus second +45.6 pp (44.2% to 47.1%).
