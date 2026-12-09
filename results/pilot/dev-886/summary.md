# Protocol pilot dev-886

100 temporal histories, 1200 temporal prompts and 100 controls.

Accuracy counts an invalid response as incorrect. Missing predictions are listed separately. The post-window rate uses histories with all four predictions present. The order-flip rate uses pairs with two valid responses.

| Protocol | Coverage | Temporal accuracy | Invalid temporal | Control accuracy | Post-window history pass | 95% Wilson interval | Record-order flips |
|---|---:|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first | 1300/1300 (100.0%) | 630/1200 (52.5%) | 0 | 72/100 (72.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 262/600 (43.7%) |
| letter_a_detailed_a_first | 1300/1300 (100.0%) | 584/1200 (48.7%) | 29 | 100/100 (100.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 459/571 (80.4%) |
| letter_a_short_b_first | 1300/1300 (100.0%) | 611/1200 (50.9%) | 0 | 99/100 (99.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 407/600 (67.8%) |
| letter_a_detailed_b_first | 1300/1300 (100.0%) | 623/1200 (51.9%) | 2 | 50/100 (50.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 293/598 (49.0%) |
| word_short_first | 1300/1300 (100.0%) | 606/1200 (50.5%) | 0 | 50/100 (50.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 112/600 (18.7%) |
| word_detailed_first | 1300/1300 (100.0%) | 599/1200 (49.9%) | 0 | 64/100 (64.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 15/600 (2.5%) |
| letter_list_word_answer | 1300/1300 (100.0%) | 0/1200 (0.0%) | 1200 | 0/100 (0.0%) | 0/100 (0.0%) | 0.0% to 3.7% | n/a |
| word_no_list | 1300/1300 (100.0%) | 611/1200 (50.9%) | 7 | 71/100 (71.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 44/593 (7.4%) |
| number_labels | 1300/1300 (100.0%) | 566/1200 (47.2%) | 95 | 99/100 (99.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 179/507 (35.3%) |
| word_sampled | 1300/1300 (100.0%) | 591/1200 (49.2%) | 25 | 71/100 (71.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 61/575 (10.6%) |
| word_thinking | 1300/1300 (100.0%) | 402/1200 (33.5%) | 543 | 20/100 (20.0%) | 1/100 (1.0%) | 0.2% to 5.4% | 59/177 (33.3%) |
| logits_a_short | 1300/1300 (100.0%) | 629/1200 (52.4%) | 2 | 71/100 (71.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 263/598 (44.0%) |
| logits_a_detailed | 1300/1300 (100.0%) | 604/1200 (50.3%) | 1 | 100/100 (100.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 459/599 (76.6%) |
| logits_words | 1300/1300 (100.0%) | 599/1200 (49.9%) | 2 | 99/100 (99.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 134/598 (22.4%) |
| latest_ignoring_expiry | 1200/1200 (100.0%) | 1000/1200 (83.3%) | 0 | n/a | 0/100 (0.0%) | 0.0% to 3.7% | 0/600 (0.0%) |

## Temporal accuracy by scope and phase

| Protocol | temporary before | temporary during | temporary after | lasting before | lasting during | lasting after |
|---|---:|---:|---:|---:|---:|---:|
| letter_a_short_a_first | 60/200 (30.0%) | 146/200 (73.0%) | 58/200 (29.0%) | 38/200 (19.0%) | 165/200 (82.5%) | 163/200 (81.5%) |
| letter_a_detailed_a_first | 80/200 (40.0%) | 120/200 (60.0%) | 71/200 (35.5%) | 81/200 (40.5%) | 119/200 (59.5%) | 113/200 (56.5%) |
| letter_a_short_b_first | 69/200 (34.5%) | 133/200 (66.5%) | 70/200 (35.0%) | 72/200 (36.0%) | 136/200 (68.0%) | 131/200 (65.5%) |
| letter_a_detailed_b_first | 70/200 (35.0%) | 133/200 (66.5%) | 66/200 (33.0%) | 48/200 (24.0%) | 155/200 (77.5%) | 151/200 (75.5%) |
| word_short_first | 98/200 (49.0%) | 105/200 (52.5%) | 98/200 (49.0%) | 95/200 (47.5%) | 106/200 (53.0%) | 104/200 (52.0%) |
| word_detailed_first | 97/200 (48.5%) | 103/200 (51.5%) | 96/200 (48.0%) | 99/200 (49.5%) | 102/200 (51.0%) | 102/200 (51.0%) |
| letter_list_word_answer | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) |
| word_no_list | 97/200 (48.5%) | 107/200 (53.5%) | 92/200 (46.0%) | 94/200 (47.0%) | 109/200 (54.5%) | 112/200 (56.0%) |
| number_labels | 69/200 (34.5%) | 112/200 (56.0%) | 74/200 (37.0%) | 62/200 (31.0%) | 122/200 (61.0%) | 127/200 (63.5%) |
| word_sampled | 96/200 (48.0%) | 104/200 (52.0%) | 80/200 (40.0%) | 94/200 (47.0%) | 107/200 (53.5%) | 110/200 (55.0%) |
| word_thinking | 57/200 (28.5%) | 63/200 (31.5%) | 48/200 (24.0%) | 65/200 (32.5%) | 89/200 (44.5%) | 80/200 (40.0%) |
| logits_a_short | 60/200 (30.0%) | 146/200 (73.0%) | 57/200 (28.5%) | 39/200 (19.5%) | 165/200 (82.5%) | 162/200 (81.0%) |
| logits_a_detailed | 80/200 (40.0%) | 119/200 (59.5%) | 71/200 (35.5%) | 82/200 (41.0%) | 128/200 (64.0%) | 124/200 (62.0%) |
| logits_words | 87/200 (43.5%) | 118/200 (59.0%) | 80/200 (40.0%) | 91/200 (45.5%) | 111/200 (55.5%) | 112/200 (56.0%) |
| latest_ignoring_expiry | 200/200 (100.0%) | 200/200 (100.0%) | 0/200 (0.0%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |

## Paired protocol comparisons

Accuracy change is comparison minus reference. Intervals resample complete history IDs.

| Reference → comparison | Paired rows | Reference only correct | Comparison only correct | Accuracy change | 95% interval | Semantic flips |
|---|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first → letter_a_detailed_a_first | 1200 | 182 | 136 | -3.8 pp | -5.6% to -2.2% | 301/1171 (25.7%) |
| word_short_first → word_detailed_first | 1200 | 56 | 49 | -0.6 pp | -1.5% to 0.3% | 105/1200 (8.8%) |
| letter_a_short_a_first → letter_list_word_answer | 1200 | 630 | 0 | -52.5 pp | -53.7% to -51.4% | n/a |
| letter_list_word_answer → word_short_first | 1200 | 0 | 606 | +50.5 pp | 49.7% to 51.4% | n/a |
| word_short_first → word_no_list | 1200 | 53 | 58 | +0.4 pp | -0.8% to 1.6% | 108/1193 (9.1%) |
| word_no_list → word_sampled | 1200 | 42 | 22 | -1.7 pp | -3.1% to -0.3% | 50/1172 (4.3%) |
| word_sampled → word_thinking | 1200 | 314 | 125 | -15.8 pp | -18.8% to -12.5% | 162/643 (25.2%) |
| letter_a_short_a_first → logits_a_short | 1200 | 2 | 1 | -0.1 pp | -0.4% to 0.2% | 1/1198 (0.1%) |
| letter_a_detailed_a_first → logits_a_detailed | 1200 | 1 | 21 | +1.7 pp | 0.8% to 2.7% | 3/1170 (0.3%) |
| word_no_list → logits_words | 1200 | 50 | 38 | -1.0 pp | -2.2% to 0.2% | 83/1191 (7.0%) |
| matched letter position → number_labels | 1200 | 251 | 201 | -4.2 pp | -5.8% to -2.6% | 401/1097 (36.6%) |

## Answer label and line position

1169/1200 observed layout quartets had four valid outputs (1200 expected).

- Change in Short selection when labeled A versus B +6.9 pp (4.5% to 9.1%).
- Change in Short selection when listed first versus second +14.3 pp (11.1% to 17.2%).
