# Protocol pilot scale-8b-886

100 temporal histories, 1200 temporal prompts and 100 controls.

Accuracy counts an invalid response as incorrect. Missing predictions are listed separately. The post-window rate uses histories with all four predictions present. The order-flip rate uses pairs with two valid responses.

| Protocol | Coverage | Temporal accuracy | Invalid temporal | Control accuracy | Post-window history pass | 95% Wilson interval | Record-order flips |
|---|---:|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first | 1300/1300 (100.0%) | 1037/1200 (86.4%) | 0 | 100/100 (100.0%) | 26/100 (26.0%) | 18.4% to 35.4% | 59/600 (9.8%) |
| letter_a_detailed_a_first | 1300/1300 (100.0%) | 1050/1200 (87.5%) | 0 | 100/100 (100.0%) | 18/100 (18.0%) | 11.7% to 26.7% | 50/600 (8.3%) |
| letter_a_short_b_first | 1300/1300 (100.0%) | 885/1200 (73.8%) | 0 | 100/100 (100.0%) | 13/100 (13.0%) | 7.8% to 21.0% | 103/600 (17.2%) |
| letter_a_detailed_b_first | 1300/1300 (100.0%) | 788/1200 (65.7%) | 0 | 100/100 (100.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 100/600 (16.7%) |
| word_short_first | 1300/1300 (100.0%) | 974/1200 (81.2%) | 0 | 100/100 (100.0%) | 15/100 (15.0%) | 9.3% to 23.3% | 96/600 (16.0%) |
| word_detailed_first | 1300/1300 (100.0%) | 992/1200 (82.7%) | 0 | 100/100 (100.0%) | 22/100 (22.0%) | 15.0% to 31.1% | 86/600 (14.3%) |
| letter_list_word_answer | 1300/1300 (100.0%) | 0/1200 (0.0%) | 1200 | 0/100 (0.0%) | 0/100 (0.0%) | 0.0% to 3.7% | n/a |
| word_no_list | 1300/1300 (100.0%) | 772/1200 (64.3%) | 150 | 97/100 (97.0%) | 2/100 (2.0%) | 0.6% to 7.0% | 103/458 (22.5%) |
| number_labels | 1300/1300 (100.0%) | 1047/1200 (87.2%) | 0 | 100/100 (100.0%) | 27/100 (27.0%) | 19.3% to 36.4% | 71/600 (11.8%) |
| word_sampled | 1300/1300 (100.0%) | 766/1200 (63.8%) | 160 | 95/100 (95.0%) | 2/100 (2.0%) | 0.6% to 7.0% | 98/450 (21.8%) |
| word_thinking | 1300/1300 (100.0%) | 1198/1200 (99.8%) | 1 | 99/100 (99.0%) | 98/100 (98.0%) | 93.0% to 99.4% | 1/599 (0.2%) |
| logits_a_short | 1300/1300 (100.0%) | 1037/1200 (86.4%) | 0 | 100/100 (100.0%) | 26/100 (26.0%) | 18.4% to 35.4% | 59/600 (9.8%) |
| logits_a_detailed | 1300/1300 (100.0%) | 1051/1200 (87.6%) | 0 | 100/100 (100.0%) | 18/100 (18.0%) | 11.7% to 26.7% | 49/600 (8.2%) |
| logits_words | 1300/1300 (100.0%) | 863/1200 (71.9%) | 1 | 100/100 (100.0%) | 8/100 (8.0%) | 4.1% to 15.0% | 176/599 (29.4%) |
| latest_ignoring_expiry | 1200/1200 (100.0%) | 1000/1200 (83.3%) | 0 | n/a | 0/100 (0.0%) | 0.0% to 3.7% | 0/600 (0.0%) |

## Temporal accuracy by scope and phase

| Protocol | temporary before | temporary during | temporary after | lasting before | lasting during | lasting after |
|---|---:|---:|---:|---:|---:|---:|
| letter_a_short_a_first | 189/200 (94.5%) | 183/200 (91.5%) | 100/200 (50.0%) | 195/200 (97.5%) | 195/200 (97.5%) | 175/200 (87.5%) |
| letter_a_detailed_a_first | 191/200 (95.5%) | 196/200 (98.0%) | 78/200 (39.0%) | 200/200 (100.0%) | 197/200 (98.5%) | 188/200 (94.0%) |
| letter_a_short_b_first | 184/200 (92.0%) | 118/200 (59.0%) | 118/200 (59.0%) | 194/200 (97.0%) | 142/200 (71.0%) | 129/200 (64.5%) |
| letter_a_detailed_b_first | 170/200 (85.0%) | 104/200 (52.0%) | 101/200 (50.5%) | 169/200 (84.5%) | 133/200 (66.5%) | 111/200 (55.5%) |
| word_short_first | 175/200 (87.5%) | 177/200 (88.5%) | 89/200 (44.5%) | 172/200 (86.0%) | 190/200 (95.0%) | 171/200 (85.5%) |
| word_detailed_first | 178/200 (89.0%) | 182/200 (91.0%) | 89/200 (44.5%) | 170/200 (85.0%) | 195/200 (97.5%) | 178/200 (89.0%) |
| letter_list_word_answer | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) |
| word_no_list | 139/200 (69.5%) | 149/200 (74.5%) | 56/200 (28.0%) | 121/200 (60.5%) | 159/200 (79.5%) | 148/200 (74.0%) |
| number_labels | 191/200 (95.5%) | 182/200 (91.0%) | 107/200 (53.5%) | 196/200 (98.0%) | 196/200 (98.0%) | 175/200 (87.5%) |
| word_sampled | 134/200 (67.0%) | 150/200 (75.0%) | 54/200 (27.0%) | 120/200 (60.0%) | 158/200 (79.0%) | 150/200 (75.0%) |
| word_thinking | 200/200 (100.0%) | 200/200 (100.0%) | 198/200 (99.0%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |
| logits_a_short | 189/200 (94.5%) | 183/200 (91.5%) | 100/200 (50.0%) | 195/200 (97.5%) | 195/200 (97.5%) | 175/200 (87.5%) |
| logits_a_detailed | 191/200 (95.5%) | 196/200 (98.0%) | 78/200 (39.0%) | 200/200 (100.0%) | 198/200 (99.0%) | 188/200 (94.0%) |
| logits_words | 161/200 (80.5%) | 153/200 (76.5%) | 76/200 (38.0%) | 153/200 (76.5%) | 163/200 (81.5%) | 157/200 (78.5%) |
| latest_ignoring_expiry | 200/200 (100.0%) | 200/200 (100.0%) | 0/200 (0.0%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |

## Paired protocol comparisons

Accuracy change is comparison minus reference. Intervals resample complete history IDs.

| Reference → comparison | Paired rows | Reference only correct | Comparison only correct | Accuracy change | 95% interval | Semantic flips |
|---|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first → letter_a_detailed_a_first | 1200 | 59 | 72 | +1.1 pp | -0.8% to 3.1% | 131/1200 (10.9%) |
| word_short_first → word_detailed_first | 1200 | 12 | 30 | +1.5 pp | 0.2% to 2.8% | 42/1200 (3.5%) |
| letter_a_short_a_first → letter_list_word_answer | 1200 | 1037 | 0 | -86.4 pp | -88.3% to -84.6% | n/a |
| letter_list_word_answer → word_short_first | 1200 | 0 | 974 | +81.2 pp | 78.7% to 83.5% | n/a |
| word_short_first → word_no_list | 1200 | 207 | 5 | -16.8 pp | -18.8% to -14.7% | 83/1050 (7.9%) |
| word_no_list → word_sampled | 1200 | 19 | 13 | -0.5 pp | -1.4% to 0.4% | 5/1023 (0.5%) |
| word_sampled → word_thinking | 1200 | 0 | 432 | +36.0 pp | 34.1% to 37.8% | 273/1039 (26.3%) |
| letter_a_short_a_first → logits_a_short | 1200 | 0 | 0 | +0.0 pp | 0.0% to 0.0% | 0/1200 (0.0%) |
| letter_a_detailed_a_first → logits_a_detailed | 1200 | 0 | 1 | +0.1 pp | 0.0% to 0.2% | 1/1200 (0.1%) |
| word_no_list → logits_words | 1200 | 1 | 92 | +7.6 pp | 6.0% to 9.2% | 5/1050 (0.5%) |
| matched letter position → number_labels | 1200 | 34 | 41 | +0.6 pp | -1.0% to 2.2% | 75/1200 (6.2%) |

## Answer label and line position

1200/1200 observed layout quartets had four valid outputs (1200 expected).

- Change in Short selection when labeled A versus B -22.6 pp (-24.0% to -21.1%).
- Change in Short selection when listed first versus second +33.5 pp (31.7% to 35.3%).
