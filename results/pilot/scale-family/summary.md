# Qwen3 checkpoint comparisons

1200 temporal prompts across 100 matched histories and 100 one-record controls per checkpoint and protocol.

Accuracy counts invalid responses as incorrect. Brackets contain 95% intervals. Prompt-accuracy and paired intervals resample whole histories. Individual joint pass rates use Wilson intervals over histories. The joint test requires all four post-window answers to be correct within a history.

Date-aware recency baseline ignoring expiry: 1000/1200 (83.3%) temporal accuracy and 0/100 (0.0%) joint history passes. The baseline uses the structured records and its results follow from the benchmark design.

## Temporal prompt accuracy

| Protocol | 0.6B | 1.7B | 4B | 8B |
|---|---|---|---|---|
| letter_a_short_a_first | 630/1200 (52.5%) [51.4% to 53.7%] | 832/1200 (69.3%) [67.0% to 71.6%] | 934/1200 (77.8%) [75.7% to 79.9%] | 1037/1200 (86.4%) [84.6% to 88.3%] |
| letter_a_detailed_a_first | 584/1200 (48.7%) [47.4% to 50.0%] | 775/1200 (64.6%) [61.9% to 67.2%] | 954/1200 (79.5%) [77.8% to 81.1%] | 1050/1200 (87.5%) [86.0% to 89.0%] |
| letter_a_short_b_first | 611/1200 (50.9%) [50.1% to 51.8%] | 724/1200 (60.3%) [58.2% to 62.7%] | 743/1200 (61.9%) [59.0% to 65.0%] | 885/1200 (73.8%) [70.6% to 76.9%] |
| letter_a_detailed_b_first | 623/1200 (51.9%) [50.7% to 53.2%] | 779/1200 (64.9%) [62.4% to 67.8%] | 670/1200 (55.8%) [54.3% to 57.2%] | 788/1200 (65.7%) [63.6% to 67.9%] |
| word_short_first | 606/1200 (50.5%) [49.7% to 51.4%] | 661/1200 (55.1%) [53.2% to 57.1%] | 905/1200 (75.4%) [73.0% to 77.9%] | 974/1200 (81.2%) [78.7% to 83.5%] |
| word_detailed_first | 599/1200 (49.9%) [49.7% to 50.2%] | 642/1200 (53.5%) [52.3% to 54.8%] | 877/1200 (73.1%) [71.3% to 74.9%] | 992/1200 (82.7%) [80.2% to 85.1%] |
| letter_list_word_answer | 0/1200 (0.0%) [0.0% to 0.0%] | 0/1200 (0.0%) [0.0% to 0.0%] | 0/1200 (0.0%) [0.0% to 0.0%] | 0/1200 (0.0%) [0.0% to 0.0%] |
| word_no_list | 611/1200 (50.9%) [50.1% to 51.8%] | 697/1200 (58.1%) [56.2% to 60.0%] | 782/1200 (65.2%) [63.2% to 67.2%] | 772/1200 (64.3%) [62.6% to 66.2%] |
| number_labels | 566/1200 (47.2%) [45.8% to 48.6%] | 701/1200 (58.4%) [56.2% to 60.8%] | 924/1200 (77.0%) [75.2% to 78.8%] | 1047/1200 (87.2%) [85.4% to 89.1%] |
| word_sampled | 591/1200 (49.2%) [48.2% to 50.3%] | 687/1200 (57.2%) [55.4% to 59.2%] | 788/1200 (65.7%) [63.7% to 67.7%] | 766/1200 (63.8%) [61.9% to 65.8%] |
| word_thinking | 402/1200 (33.5%) [30.8% to 36.2%] | 1047/1200 (87.2%) [85.0% to 89.5%] | 1193/1200 (99.4%) [98.9% to 99.8%] | 1198/1200 (99.8%) [99.6% to 100.0%] |
| logits_a_short | 629/1200 (52.4%) [51.4% to 53.5%] | 834/1200 (69.5%) [67.2% to 71.8%] | 932/1200 (77.7%) [75.5% to 79.8%] | 1037/1200 (86.4%) [84.6% to 88.3%] |
| logits_a_detailed | 604/1200 (50.3%) [48.9% to 51.7%] | 776/1200 (64.7%) [62.1% to 67.2%] | 955/1200 (79.6%) [77.8% to 81.2%] | 1051/1200 (87.6%) [86.2% to 89.1%] |
| logits_words | 599/1200 (49.9%) [48.8% to 51.0%] | 655/1200 (54.6%) [52.8% to 56.4%] | 895/1200 (74.6%) [72.7% to 76.5%] | 863/1200 (71.9%) [69.8% to 74.1%] |

## Post-window joint history passes

| Protocol | 0.6B | 1.7B | 4B | 8B |
|---|---|---|---|---|
| letter_a_short_a_first | 0/100 (0.0%) [0.0% to 3.7%] | 3/100 (3.0%) [1.0% to 8.5%] | 16/100 (16.0%) [10.1% to 24.4%] | 26/100 (26.0%) [18.4% to 35.4%] |
| letter_a_detailed_a_first | 0/100 (0.0%) [0.0% to 3.7%] | 4/100 (4.0%) [1.6% to 9.8%] | 6/100 (6.0%) [2.8% to 12.5%] | 18/100 (18.0%) [11.7% to 26.7%] |
| letter_a_short_b_first | 0/100 (0.0%) [0.0% to 3.7%] | 4/100 (4.0%) [1.6% to 9.8%] | 1/100 (1.0%) [0.2% to 5.4%] | 13/100 (13.0%) [7.8% to 21.0%] |
| letter_a_detailed_b_first | 0/100 (0.0%) [0.0% to 3.7%] | 2/100 (2.0%) [0.6% to 7.0%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] |
| word_short_first | 0/100 (0.0%) [0.0% to 3.7%] | 3/100 (3.0%) [1.0% to 8.5%] | 18/100 (18.0%) [11.7% to 26.7%] | 15/100 (15.0%) [9.3% to 23.3%] |
| word_detailed_first | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 22/100 (22.0%) [15.0% to 31.1%] |
| letter_list_word_answer | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] |
| word_no_list | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 2/100 (2.0%) [0.6% to 7.0%] |
| number_labels | 0/100 (0.0%) [0.0% to 3.7%] | 5/100 (5.0%) [2.2% to 11.2%] | 6/100 (6.0%) [2.8% to 12.5%] | 27/100 (27.0%) [19.3% to 36.4%] |
| word_sampled | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 2/100 (2.0%) [0.6% to 7.0%] |
| word_thinking | 1/100 (1.0%) [0.2% to 5.4%] | 39/100 (39.0%) [30.0% to 48.8%] | 97/100 (97.0%) [91.5% to 99.0%] | 98/100 (98.0%) [93.0% to 99.4%] |
| logits_a_short | 0/100 (0.0%) [0.0% to 3.7%] | 3/100 (3.0%) [1.0% to 8.5%] | 15/100 (15.0%) [9.3% to 23.3%] | 26/100 (26.0%) [18.4% to 35.4%] |
| logits_a_detailed | 0/100 (0.0%) [0.0% to 3.7%] | 4/100 (4.0%) [1.6% to 9.8%] | 6/100 (6.0%) [2.8% to 12.5%] | 18/100 (18.0%) [11.7% to 26.7%] |
| logits_words | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 0/100 (0.0%) [0.0% to 3.7%] | 8/100 (8.0%) [4.1% to 15.0%] |

## One-record control accuracy

| Protocol | 0.6B | 1.7B | 4B | 8B |
|---|---|---|---|---|
| letter_a_short_a_first | 72/100 (72.0%) | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| letter_a_detailed_a_first | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| letter_a_short_b_first | 99/100 (99.0%) | 100/100 (100.0%) | 72/100 (72.0%) | 100/100 (100.0%) |
| letter_a_detailed_b_first | 50/100 (50.0%) | 100/100 (100.0%) | 53/100 (53.0%) | 100/100 (100.0%) |
| word_short_first | 50/100 (50.0%) | 99/100 (99.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| word_detailed_first | 64/100 (64.0%) | 76/100 (76.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| letter_list_word_answer | 0/100 (0.0%) | 0/100 (0.0%) | 0/100 (0.0%) | 0/100 (0.0%) |
| word_no_list | 71/100 (71.0%) | 26/100 (26.0%) | 75/100 (75.0%) | 97/100 (97.0%) |
| number_labels | 99/100 (99.0%) | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| word_sampled | 71/100 (71.0%) | 26/100 (26.0%) | 75/100 (75.0%) | 95/100 (95.0%) |
| word_thinking | 20/100 (20.0%) | 53/100 (53.0%) | 98/100 (98.0%) | 99/100 (99.0%) |
| logits_a_short | 71/100 (71.0%) | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| logits_a_detailed | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) | 100/100 (100.0%) |
| logits_words | 99/100 (99.0%) | 98/100 (98.0%) | 100/100 (100.0%) | 100/100 (100.0%) |

## Matched change in prompt accuracy

| Protocol | 0.6B → 1.7B | 1.7B → 4B | 4B → 8B | 0.6B → 8B |
|---|---|---|---|---|
| letter_a_short_a_first | +16.8 pp [+14.4 pp to +19.2 pp] | +8.5 pp [+5.8 pp to +11.1 pp] | +8.6 pp [+6.6 pp to +10.6 pp] | +33.9 pp [+31.7 pp to +36.1 pp] |
| letter_a_detailed_a_first | +15.9 pp [+13.2 pp to +18.7 pp] | +14.9 pp [+12.1 pp to +17.7 pp] | +8.0 pp [+6.0 pp to +10.3 pp] | +38.8 pp [+37.1 pp to +40.7 pp] |
| letter_a_short_b_first | +9.4 pp [+7.1 pp to +11.8 pp] | +1.6 pp [-1.8 pp to +5.2 pp] | +11.8 pp [+9.7 pp to +14.2 pp] | +22.8 pp [+19.6 pp to +26.2 pp] |
| letter_a_detailed_b_first | +13.0 pp [+10.6 pp to +15.8 pp] | -9.1 pp [-12.2 pp to -6.2 pp] | +9.8 pp [+8.1 pp to +11.6 pp] | +13.8 pp [+11.2 pp to +16.4 pp] |
| word_short_first | +4.6 pp [+2.7 pp to +6.8 pp] | +20.3 pp [+17.6 pp to +23.1 pp] | +5.8 pp [+3.6 pp to +7.9 pp] | +30.7 pp [+28.1 pp to +33.1 pp] |
| word_detailed_first | +3.6 pp [+2.5 pp to +4.8 pp] | +19.6 pp [+17.3 pp to +21.9 pp] | +9.6 pp [+7.2 pp to +12.2 pp] | +32.8 pp [+30.3 pp to +35.2 pp] |
| letter_list_word_answer | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] |
| word_no_list | +7.2 pp [+5.3 pp to +9.2 pp] | +7.1 pp [+4.2 pp to +9.8 pp] | -0.8 pp [-3.2 pp to +1.6 pp] | +13.4 pp [+11.3 pp to +15.4 pp] |
| number_labels | +11.2 pp [+8.9 pp to +13.7 pp] | +18.6 pp [+16.0 pp to +21.2 pp] | +10.2 pp [+8.2 pp to +12.3 pp] | +40.1 pp [+37.6 pp to +42.6 pp] |
| word_sampled | +8.0 pp [+5.9 pp to +10.2 pp] | +8.4 pp [+5.5 pp to +11.2 pp] | -1.8 pp [-4.3 pp to +0.7 pp] | +14.6 pp [+12.2 pp to +17.0 pp] |
| word_thinking | +53.8 pp [+50.2 pp to +57.2 pp] | +12.2 pp [+9.9 pp to +14.4 pp] | +0.4 pp [-0.1 pp to +0.9 pp] | +66.3 pp [+63.7 pp to +69.0 pp] |
| logits_a_short | +17.1 pp [+14.7 pp to +19.5 pp] | +8.2 pp [+5.5 pp to +10.7 pp] | +8.8 pp [+6.8 pp to +10.8 pp] | +34.0 pp [+31.8 pp to +36.2 pp] |
| logits_a_detailed | +14.3 pp [+11.7 pp to +17.1 pp] | +14.9 pp [+12.0 pp to +17.7 pp] | +8.0 pp [+6.0 pp to +10.3 pp] | +37.2 pp [+35.5 pp to +39.1 pp] |
| logits_words | +4.7 pp [+2.8 pp to +6.7 pp] | +20.0 pp [+17.6 pp to +22.5 pp] | -2.7 pp [-5.4 pp to +0.1 pp] | +22.0 pp [+19.7 pp to +24.4 pp] |

## Matched change in joint history pass rate

| Protocol | 0.6B → 1.7B | 1.7B → 4B | 4B → 8B | 0.6B → 8B |
|---|---|---|---|---|
| letter_a_short_a_first | +3.0 pp [+0.0 pp to +7.0 pp] | +13.0 pp [+6.0 pp to +21.0 pp] | +10.0 pp [+2.0 pp to +18.0 pp] | +26.0 pp [+18.0 pp to +35.0 pp] |
| letter_a_detailed_a_first | +4.0 pp [+1.0 pp to +8.0 pp] | +2.0 pp [-4.0 pp to +8.0 pp] | +12.0 pp [+4.0 pp to +21.0 pp] | +18.0 pp [+11.0 pp to +26.0 pp] |
| letter_a_short_b_first | +4.0 pp [+1.0 pp to +8.0 pp] | -3.0 pp [-7.0 pp to +1.0 pp] | +12.0 pp [+6.0 pp to +19.0 pp] | +13.0 pp [+7.0 pp to +20.0 pp] |
| letter_a_detailed_b_first | +2.0 pp [+0.0 pp to +5.0 pp] | -2.0 pp [-5.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] |
| word_short_first | +3.0 pp [+0.0 pp to +7.0 pp] | +15.0 pp [+8.0 pp to +23.0 pp] | -3.0 pp [-12.0 pp to +6.0 pp] | +15.0 pp [+8.0 pp to +23.0 pp] |
| word_detailed_first | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +22.0 pp [+14.0 pp to +31.0 pp] | +22.0 pp [+14.0 pp to +31.0 pp] |
| letter_list_word_answer | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] |
| word_no_list | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +2.0 pp [+0.0 pp to +5.0 pp] | +2.0 pp [+0.0 pp to +5.0 pp] |
| number_labels | +5.0 pp [+1.0 pp to +10.0 pp] | +1.0 pp [-6.0 pp to +8.0 pp] | +21.0 pp [+11.0 pp to +30.0 pp] | +27.0 pp [+19.0 pp to +36.0 pp] |
| word_sampled | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +2.0 pp [+0.0 pp to +5.0 pp] | +2.0 pp [+0.0 pp to +5.0 pp] |
| word_thinking | +38.0 pp [+28.0 pp to +48.0 pp] | +58.0 pp [+47.0 pp to +68.0 pp] | +1.0 pp [-3.0 pp to +5.0 pp] | +97.0 pp [+93.0 pp to +100.0 pp] |
| logits_a_short | +3.0 pp [+0.0 pp to +7.0 pp] | +12.0 pp [+5.0 pp to +20.0 pp] | +11.0 pp [+3.0 pp to +20.0 pp] | +26.0 pp [+18.0 pp to +35.0 pp] |
| logits_a_detailed | +4.0 pp [+1.0 pp to +8.0 pp] | +2.0 pp [-4.0 pp to +8.0 pp] | +12.0 pp [+4.0 pp to +21.0 pp] | +18.0 pp [+11.0 pp to +26.0 pp] |
| logits_words | +0.0 pp [+0.0 pp to +0.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +8.0 pp [+3.0 pp to +14.0 pp] | +8.0 pp [+3.0 pp to +14.0 pp] |

## Thinking-mode accuracy by scope and phase

| Scope and phase | 0.6B | 1.7B | 4B | 8B | Recency baseline |
|---|---|---|---|---|---|
| temporary / before | 57/200 (28.5%) [22.0% to 35.0%] | 188/200 (94.0%) [91.0% to 97.0%] | 197/200 (98.5%) [96.0% to 100.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) |
| temporary / during | 63/200 (31.5%) [25.5% to 38.0%] | 169/200 (84.5%) [79.5% to 89.0%] | 199/200 (99.5%) [98.5% to 100.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) |
| temporary / after | 48/200 (24.0%) [18.0% to 30.5%] | 124/200 (62.0%) [55.0% to 69.0%] | 197/200 (98.5%) [96.5% to 100.0%] | 198/200 (99.0%) [97.5% to 100.0%] | 0/200 (0.0%) |
| lasting / before | 65/200 (32.5%) [26.0% to 39.5%] | 188/200 (94.0%) [90.5% to 97.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) |
| lasting / during | 89/200 (44.5%) [37.0% to 51.5%] | 193/200 (96.5%) [93.0% to 99.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) |
| lasting / after | 80/200 (40.0%) [33.0% to 47.0%] | 185/200 (92.5%) [89.0% to 96.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) [100.0% to 100.0%] | 200/200 (100.0%) |

## Matched checkpoint changes by scope and phase in thinking mode

| Scope and phase | 0.6B → 1.7B | 1.7B → 4B | 4B → 8B | 0.6B → 8B |
|---|---|---|---|---|
| temporary / before | +65.5 pp [+58.5 pp to +72.5 pp] | +4.5 pp [+1.0 pp to +8.0 pp] | +1.5 pp [+0.0 pp to +4.0 pp] | +71.5 pp [+65.0 pp to +78.0 pp] |
| temporary / during | +53.0 pp [+45.5 pp to +60.5 pp] | +15.0 pp [+10.5 pp to +20.0 pp] | +0.5 pp [+0.0 pp to +1.5 pp] | +68.5 pp [+62.0 pp to +74.5 pp] |
| temporary / after | +38.0 pp [+28.5 pp to +47.0 pp] | +36.5 pp [+29.0 pp to +43.5 pp] | +0.5 pp [-1.5 pp to +2.5 pp] | +75.0 pp [+68.0 pp to +81.5 pp] |
| lasting / before | +61.5 pp [+54.0 pp to +69.0 pp] | +6.0 pp [+3.0 pp to +9.5 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +67.5 pp [+60.5 pp to +74.0 pp] |
| lasting / during | +52.0 pp [+44.5 pp to +59.5 pp] | +3.5 pp [+1.0 pp to +7.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +55.5 pp [+48.5 pp to +63.0 pp] |
| lasting / after | +52.5 pp [+44.5 pp to +60.5 pp] | +7.5 pp [+4.0 pp to +11.0 pp] | +0.0 pp [+0.0 pp to +0.0 pp] | +60.0 pp [+53.0 pp to +67.0 pp] |

## Thinking minus matched no-thinking sampling

| Checkpoint | Prompt accuracy change | Joint history pass change | Invalid with thinking | Thinking outputs at token ceiling |
|---|---|---|---|---|
| 0.6B | -15.8 pp [-18.8 pp to -12.5 pp] | +1.0 pp [+0.0 pp to +3.0 pp] | 543 | 12/1300 (0.9%) |
| 1.7B | +30.0 pp [+27.1 pp to +32.8 pp] | +39.0 pp [+30.0 pp to +49.0 pp] | 49 | 53/1300 (4.1%) |
| 4B | +33.8 pp [+31.8 pp to +35.7 pp] | +97.0 pp [+93.0 pp to +100.0 pp] | 0 | 1/1300 (0.1%) |
| 8B | +36.0 pp [+34.1 pp to +37.8 pp] | +96.0 pp [+92.0 pp to +99.0 pp] | 1 | 2/1300 (0.2%) |

The JSON includes every checkpoint pair, phase breakdowns for all protocols, matched scope-response patterns for thinking, and run metadata.

These estimates describe this development set and the recorded checkpoints. Sampled protocols produce one response per prompt, so seed-to-seed variability is unmeasured. A zero-width bootstrap interval reflects the observed paired outcomes.
