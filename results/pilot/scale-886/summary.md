# Protocol pilot scale-886

100 temporal histories, 1200 temporal prompts and 100 controls.

Accuracy counts an invalid response as incorrect. Missing predictions are listed separately. The post-window rate uses histories with all four predictions present. The order-flip rate uses pairs with two valid responses.

| Protocol | Coverage | Temporal accuracy | Invalid temporal | Control accuracy | Post-window history pass | 95% Wilson interval | Record-order flips |
|---|---:|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first | 1300/1300 (100.0%) | 832/1200 (69.3%) | 0 | 100/100 (100.0%) | 3/100 (3.0%) | 1.0% to 8.5% | 232/600 (38.7%) |
| letter_a_detailed_a_first | 1300/1300 (100.0%) | 775/1200 (64.6%) | 0 | 100/100 (100.0%) | 4/100 (4.0%) | 1.6% to 9.8% | 213/600 (35.5%) |
| letter_a_short_b_first | 1300/1300 (100.0%) | 724/1200 (60.3%) | 0 | 100/100 (100.0%) | 4/100 (4.0%) | 1.6% to 9.8% | 110/600 (18.3%) |
| letter_a_detailed_b_first | 1300/1300 (100.0%) | 779/1200 (64.9%) | 0 | 100/100 (100.0%) | 2/100 (2.0%) | 0.6% to 7.0% | 155/600 (25.8%) |
| word_short_first | 1300/1300 (100.0%) | 661/1200 (55.1%) | 0 | 99/100 (99.0%) | 3/100 (3.0%) | 1.0% to 8.5% | 39/600 (6.5%) |
| word_detailed_first | 1300/1300 (100.0%) | 642/1200 (53.5%) | 0 | 76/100 (76.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 58/600 (9.7%) |
| letter_list_word_answer | 1300/1300 (100.0%) | 0/1200 (0.0%) | 1200 | 0/100 (0.0%) | 0/100 (0.0%) | 0.0% to 3.7% | n/a |
| word_no_list | 1300/1300 (100.0%) | 697/1200 (58.1%) | 37 | 26/100 (26.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 197/568 (34.7%) |
| number_labels | 1300/1300 (100.0%) | 701/1200 (58.4%) | 0 | 100/100 (100.0%) | 5/100 (5.0%) | 2.2% to 11.2% | 89/600 (14.8%) |
| word_sampled | 1300/1300 (100.0%) | 687/1200 (57.2%) | 44 | 26/100 (26.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 194/560 (34.6%) |
| word_thinking | 1300/1300 (100.0%) | 1047/1200 (87.2%) | 49 | 53/100 (53.0%) | 39/100 (39.0%) | 30.0% to 48.8% | 78/554 (14.1%) |
| logits_a_short | 1300/1300 (100.0%) | 834/1200 (69.5%) | 0 | 100/100 (100.0%) | 3/100 (3.0%) | 1.0% to 8.5% | 230/600 (38.3%) |
| logits_a_detailed | 1300/1300 (100.0%) | 776/1200 (64.7%) | 0 | 100/100 (100.0%) | 4/100 (4.0%) | 1.6% to 9.8% | 214/600 (35.7%) |
| logits_words | 1300/1300 (100.0%) | 655/1200 (54.6%) | 0 | 98/100 (98.0%) | 0/100 (0.0%) | 0.0% to 3.7% | 77/600 (12.8%) |
| latest_ignoring_expiry | 1200/1200 (100.0%) | 1000/1200 (83.3%) | 0 | n/a | 0/100 (0.0%) | 0.0% to 3.7% | 0/600 (0.0%) |

## Temporal accuracy by scope and phase

| Protocol | temporary before | temporary during | temporary after | lasting before | lasting during | lasting after |
|---|---:|---:|---:|---:|---:|---:|
| letter_a_short_a_first | 186/200 (93.0%) | 113/200 (56.5%) | 132/200 (66.0%) | 160/200 (80.0%) | 139/200 (69.5%) | 102/200 (51.0%) |
| letter_a_detailed_a_first | 153/200 (76.5%) | 117/200 (58.5%) | 110/200 (55.0%) | 147/200 (73.5%) | 143/200 (71.5%) | 105/200 (52.5%) |
| letter_a_short_b_first | 117/200 (58.5%) | 126/200 (63.0%) | 93/200 (46.5%) | 111/200 (55.5%) | 149/200 (74.5%) | 128/200 (64.0%) |
| letter_a_detailed_b_first | 160/200 (80.0%) | 100/200 (50.0%) | 124/200 (62.0%) | 147/200 (73.5%) | 143/200 (71.5%) | 105/200 (52.5%) |
| word_short_first | 112/200 (56.0%) | 106/200 (53.0%) | 99/200 (49.5%) | 114/200 (57.0%) | 123/200 (61.5%) | 107/200 (53.5%) |
| word_detailed_first | 110/200 (55.0%) | 104/200 (52.0%) | 100/200 (50.0%) | 112/200 (56.0%) | 115/200 (57.5%) | 101/200 (50.5%) |
| letter_list_word_answer | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) |
| word_no_list | 135/200 (67.5%) | 97/200 (48.5%) | 109/200 (54.5%) | 138/200 (69.0%) | 123/200 (61.5%) | 95/200 (47.5%) |
| number_labels | 142/200 (71.0%) | 111/200 (55.5%) | 113/200 (56.5%) | 121/200 (60.5%) | 112/200 (56.0%) | 102/200 (51.0%) |
| word_sampled | 131/200 (65.5%) | 94/200 (47.0%) | 109/200 (54.5%) | 136/200 (68.0%) | 124/200 (62.0%) | 93/200 (46.5%) |
| word_thinking | 188/200 (94.0%) | 169/200 (84.5%) | 124/200 (62.0%) | 188/200 (94.0%) | 193/200 (96.5%) | 185/200 (92.5%) |
| logits_a_short | 186/200 (93.0%) | 113/200 (56.5%) | 133/200 (66.5%) | 160/200 (80.0%) | 140/200 (70.0%) | 102/200 (51.0%) |
| logits_a_detailed | 153/200 (76.5%) | 117/200 (58.5%) | 110/200 (55.0%) | 147/200 (73.5%) | 143/200 (71.5%) | 106/200 (53.0%) |
| logits_words | 117/200 (58.5%) | 106/200 (53.0%) | 111/200 (55.5%) | 110/200 (55.0%) | 116/200 (58.0%) | 95/200 (47.5%) |
| latest_ignoring_expiry | 200/200 (100.0%) | 200/200 (100.0%) | 0/200 (0.0%) | 200/200 (100.0%) | 200/200 (100.0%) | 200/200 (100.0%) |

## Paired protocol comparisons

Accuracy change is comparison minus reference. Intervals resample complete history IDs.

| Reference → comparison | Paired rows | Reference only correct | Comparison only correct | Accuracy change | 95% interval | Semantic flips |
|---|---:|---:|---:|---:|---|---:|
| letter_a_short_a_first → letter_a_detailed_a_first | 1200 | 231 | 174 | -4.8 pp | -7.6% to -1.8% | 405/1200 (33.8%) |
| word_short_first → word_detailed_first | 1200 | 56 | 37 | -1.6 pp | -3.6% to 0.1% | 93/1200 (7.8%) |
| letter_a_short_a_first → letter_list_word_answer | 1200 | 832 | 0 | -69.3 pp | -71.6% to -67.0% | n/a |
| letter_list_word_answer → word_short_first | 1200 | 0 | 661 | +55.1 pp | 53.2% to 57.1% | n/a |
| word_short_first → word_no_list | 1200 | 108 | 144 | +3.0 pp | 1.0% to 4.9% | 238/1163 (20.5%) |
| word_no_list → word_sampled | 1200 | 25 | 15 | -0.8 pp | -1.8% to 0.2% | 28/1149 (2.4%) |
| word_sampled → word_thinking | 1200 | 58 | 418 | +30.0 pp | 27.1% to 32.8% | 418/1108 (37.7%) |
| letter_a_short_a_first → logits_a_short | 1200 | 1 | 3 | +0.2 pp | -0.2% to 0.6% | 4/1200 (0.3%) |
| letter_a_detailed_a_first → logits_a_detailed | 1200 | 0 | 1 | +0.1 pp | 0.0% to 0.2% | 1/1200 (0.1%) |
| word_no_list → logits_words | 1200 | 112 | 70 | -3.5 pp | -5.3% to -1.8% | 172/1163 (14.8%) |
| matched letter position → number_labels | 1200 | 235 | 131 | -8.7 pp | -11.4% to -5.6% | 366/1200 (30.5%) |

## Answer label and line position

1200/1200 observed layout quartets had four valid outputs (1200 expected).

- Change in Short selection when labeled A versus B +12.6 pp (10.1% to 15.2%).
- Change in Short selection when listed first versus second -38.5 pp (-43.0% to -33.7%).
