# Overnight Qwen3 results

Verification status **complete**. Independently regraded 329,088 of 329,088 planned generations. 98 of 98 conditions are complete. Missing work units 0. Invalid work units 0.

New scientific summaries use fully verified conditions. A history passes when every scored variant is correct. Intervals for history rates are Wilson 95% intervals. Paired differences use 2,000 percentile bootstrap samples of matched histories. Repeatability uses the same histories across seeds.

Target prompts use q2 (or the printed expiry day in the legacy fixture). Flanks cover the other query dates. Inclusion q2 compares inclusive and exclusive wording at the exact printed date. The earlier 1,536-token legacy runs retain final answers only. Their archived checksums and final-answer grades are verified separately.

| Suite | Checkpoint | Thinking | Seed | Cap | Prompts correct | Histories passed | 95% CI |
|---|---|---|---:|---:|---:|---:|---:|
| component | 0.6b | off | 886 | 1536 | 1149/3072 | 0/256 | 0.0% to 1.5% |
| component | 0.6b | off | 1886 | 1536 | 1159/3072 | 0/256 | 0.0% to 1.5% |
| component | 0.6b | off | 2886 | 1536 | 1131/3072 | 0/256 | 0.0% to 1.5% |
| component | 0.6b | on | 886 | 1536 | 697/3072 | 0/256 | 0.0% to 1.5% |
| component | 0.6b | on | 1886 | 1536 | 748/3072 | 0/256 | 0.0% to 1.5% |
| component | 0.6b | on | 2886 | 1536 | 749/3072 | 0/256 | 0.0% to 1.5% |
| component | 1.7b | off | 886 | 1536 | 280/3072 | 0/256 | 0.0% to 1.5% |
| component | 1.7b | off | 1886 | 1536 | 286/3072 | 0/256 | 0.0% to 1.5% |
| component | 1.7b | off | 2886 | 1536 | 289/3072 | 0/256 | 0.0% to 1.5% |
| component | 1.7b | on | 886 | 1536 | 1862/3072 | 1/256 | 0.1% to 2.2% |
| component | 1.7b | on | 1886 | 1536 | 1852/3072 | 2/256 | 0.2% to 2.8% |
| component | 1.7b | on | 2886 | 1536 | 1873/3072 | 1/256 | 0.1% to 2.2% |
| component | 4b | off | 886 | 1536 | 1123/3072 | 0/256 | 0.0% to 1.5% |
| component | 4b | off | 1886 | 1536 | 1115/3072 | 0/256 | 0.0% to 1.5% |
| component | 4b | off | 2886 | 1536 | 1124/3072 | 0/256 | 0.0% to 1.5% |
| component | 4b | on | 886 | 1536 | 2918/3072 | 158/256 | 55.6% to 67.5% |
| component | 4b | on | 1886 | 1536 | 2923/3072 | 152/256 | 53.3% to 65.2% |
| component | 4b | on | 2886 | 1536 | 2898/3072 | 145/256 | 50.5% to 62.6% |
| component | 8b | off | 886 | 1536 | 1432/3072 | 1/256 | 0.1% to 2.2% |
| component | 8b | off | 1886 | 1536 | 1426/3072 | 0/256 | 0.0% to 1.5% |
| component | 8b | off | 2886 | 1536 | 1420/3072 | 0/256 | 0.0% to 1.5% |
| component | 8b | on | 886 | 1536 | 3010/3072 | 211/256 | 77.3% to 86.6% |
| component | 8b | on | 1886 | 1536 | 3032/3072 | 223/256 | 82.4% to 90.7% |
| component | 8b | on | 2886 | 1536 | 3021/3072 | 217/256 | 79.9% to 88.7% |
| inclusion | 0.6b | off | 886 | 1536 | 400/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 0.6b | off | 1886 | 1536 | 399/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 0.6b | off | 2886 | 1536 | 398/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 0.6b | on | 886 | 1536 | 320/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 0.6b | on | 1886 | 1536 | 336/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 0.6b | on | 2886 | 1536 | 325/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 1.7b | off | 886 | 1536 | 184/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 1.7b | off | 1886 | 1536 | 176/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 1.7b | off | 2886 | 1536 | 177/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 1.7b | on | 886 | 1536 | 718/1152 | 1/96 | 0.2% to 5.7% |
| inclusion | 1.7b | on | 1886 | 1536 | 714/1152 | 1/96 | 0.2% to 5.7% |
| inclusion | 1.7b | on | 2886 | 1536 | 726/1152 | 2/96 | 0.6% to 7.3% |
| inclusion | 4b | off | 886 | 1536 | 476/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 4b | off | 1886 | 1536 | 491/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 4b | off | 2886 | 1536 | 490/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 4b | on | 886 | 1536 | 1015/1152 | 49/96 | 41.2% to 60.8% |
| inclusion | 4b | on | 1886 | 1536 | 1027/1152 | 47/96 | 39.2% to 58.8% |
| inclusion | 4b | on | 2886 | 1536 | 1030/1152 | 49/96 | 41.2% to 60.8% |
| inclusion | 8b | off | 886 | 1536 | 598/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 8b | off | 1886 | 1536 | 601/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 8b | off | 2886 | 1536 | 594/1152 | 0/96 | 0.0% to 3.8% |
| inclusion | 8b | on | 886 | 1536 | 1075/1152 | 52/96 | 44.2% to 63.8% |
| inclusion | 8b | on | 1886 | 1536 | 1089/1152 | 59/96 | 51.5% to 70.6% |
| inclusion | 8b | on | 2886 | 1536 | 1087/1152 | 54/96 | 46.3% to 65.7% |
| legacy | 4b | on | 886 | 1536 | 180/192 | 24/32 | 57.9% to 86.7% |
| legacy | 4b | on | 886 | 4096 | 183/192 | 25/32 | 61.2% to 89.0% |
| legacy | 4b | on | 1886 | 1536 | 180/192 | 25/32 | 61.2% to 89.0% |
| legacy | 4b | on | 1886 | 4096 | 186/192 | 27/32 | 68.2% to 93.1% |
| main | 0.6b | off | 886 | 1536 | 3297/9216 | 0/768 | 0.0% to 0.5% |
| main | 0.6b | off | 1886 | 1536 | 3318/9216 | 0/768 | 0.0% to 0.5% |
| main | 0.6b | off | 2886 | 1536 | 3334/9216 | 0/768 | 0.0% to 0.5% |
| main | 0.6b | on | 886 | 1536 | 2120/9216 | 0/768 | 0.0% to 0.5% |
| main | 0.6b | on | 1886 | 1536 | 2105/9216 | 0/768 | 0.0% to 0.5% |
| main | 0.6b | on | 2886 | 1536 | 2086/9216 | 0/768 | 0.0% to 0.5% |
| main | 1.7b | off | 886 | 1536 | 1132/9216 | 0/768 | 0.0% to 0.5% |
| main | 1.7b | off | 1886 | 1536 | 1166/9216 | 0/768 | 0.0% to 0.5% |
| main | 1.7b | off | 2886 | 1536 | 1133/9216 | 0/768 | 0.0% to 0.5% |
| main | 1.7b | on | 886 | 1536 | 5678/9216 | 17/768 | 1.4% to 3.5% |
| main | 1.7b | on | 1886 | 1536 | 5642/9216 | 8/768 | 0.5% to 2.0% |
| main | 1.7b | on | 2886 | 1536 | 5637/9216 | 8/768 | 0.5% to 2.0% |
| main | 4b | off | 886 | 1536 | 3415/9216 | 0/768 | 0.0% to 0.5% |
| main | 4b | off | 1886 | 1536 | 3404/9216 | 0/768 | 0.0% to 0.5% |
| main | 4b | off | 2886 | 1536 | 3441/9216 | 0/768 | 0.0% to 0.5% |
| main | 4b | on | 886 | 1536 | 8917/9216 | 547/768 | 67.9% to 74.3% |
| main | 4b | on | 1886 | 1536 | 8912/9216 | 544/768 | 67.5% to 73.9% |
| main | 4b | on | 2886 | 1536 | 8885/9216 | 522/768 | 64.6% to 71.2% |
| main | 8b | off | 886 | 1536 | 4333/9216 | 0/768 | 0.0% to 0.5% |
| main | 8b | off | 1886 | 1536 | 4323/9216 | 0/768 | 0.0% to 0.5% |
| main | 8b | off | 2886 | 1536 | 4331/9216 | 0/768 | 0.0% to 0.5% |
| main | 8b | on | 886 | 1536 | 9155/9216 | 713/768 | 90.8% to 94.5% |
| main | 8b | on | 1886 | 1536 | 9151/9216 | 708/768 | 90.1% to 93.9% |
| main | 8b | on | 2886 | 1536 | 9139/9216 | 702/768 | 89.2% to 93.2% |
| status | 0.6b | off | 886 | 1536 | 105/256 | 1/64 | 0.3% to 8.3% |
| status | 0.6b | off | 1886 | 1536 | 102/256 | 0/64 | 0.0% to 5.7% |
| status | 0.6b | off | 2886 | 1536 | 100/256 | 0/64 | 0.0% to 5.7% |
| status | 0.6b | on | 886 | 1536 | 49/256 | 0/64 | 0.0% to 5.7% |
| status | 0.6b | on | 1886 | 1536 | 54/256 | 0/64 | 0.0% to 5.7% |
| status | 0.6b | on | 2886 | 1536 | 49/256 | 0/64 | 0.0% to 5.7% |
| status | 1.7b | off | 886 | 1536 | 57/256 | 0/64 | 0.0% to 5.7% |
| status | 1.7b | off | 1886 | 1536 | 63/256 | 0/64 | 0.0% to 5.7% |
| status | 1.7b | off | 2886 | 1536 | 61/256 | 0/64 | 0.0% to 5.7% |
| status | 1.7b | on | 886 | 1536 | 208/256 | 30/64 | 35.2% to 58.9% |
| status | 1.7b | on | 1886 | 1536 | 198/256 | 30/64 | 35.2% to 58.9% |
| status | 1.7b | on | 2886 | 1536 | 194/256 | 24/64 | 26.7% to 49.7% |
| status | 4b | off | 886 | 1536 | 138/256 | 9/64 | 7.6% to 24.6% |
| status | 4b | off | 1886 | 1536 | 142/256 | 11/64 | 9.9% to 28.2% |
| status | 4b | off | 2886 | 1536 | 140/256 | 10/64 | 8.7% to 26.4% |
| status | 4b | on | 886 | 1536 | 253/256 | 61/64 | 87.1% to 98.4% |
| status | 4b | on | 1886 | 1536 | 250/256 | 59/64 | 83.0% to 96.6% |
| status | 4b | on | 2886 | 1536 | 254/256 | 62/64 | 89.3% to 99.1% |
| status | 8b | off | 886 | 1536 | 151/256 | 7/64 | 5.4% to 20.9% |
| status | 8b | off | 1886 | 1536 | 151/256 | 7/64 | 5.4% to 20.9% |
| status | 8b | off | 2886 | 1536 | 148/256 | 6/64 | 4.4% to 19.0% |
| status | 8b | on | 886 | 1536 | 253/256 | 61/64 | 87.1% to 98.4% |
| status | 8b | on | 1886 | 1536 | 255/256 | 63/64 | 91.7% to 99.7% |
| status | 8b | on | 2886 | 1536 | 252/256 | 60/64 | 85.0% to 97.5% |

## 4B matched comparisons

| Suite | Comparison | Thinking | Seed | Endpoint | Left passes | Right passes | Difference | 95% CI |
|---|---|---|---:|---|---:|---:|---:|---:|
| component | thinking on minus off | on | 886 | all | 0/256 | 158/256 | +61.7% | +55.9% to +67.6% |
| component | thinking on minus off | on | 886 | target | 0/256 | 211/256 | +82.4% | +77.3% to +87.1% |
| component | thinking on minus off | on | 1886 | all | 0/256 | 152/256 | +59.4% | +53.5% to +65.2% |
| component | thinking on minus off | on | 1886 | target | 0/256 | 202/256 | +78.9% | +73.8% to +83.6% |
| component | thinking on minus off | on | 2886 | all | 0/256 | 145/256 | +56.6% | +50.8% to +62.5% |
| component | thinking on minus off | on | 2886 | target | 0/256 | 201/256 | +78.5% | +73.4% to +83.2% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | off | 886 | target | 48/96 | 8/96 | -41.7% | -54.2% to -29.2% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | off | 1886 | target | 49/96 | 9/96 | -41.7% | -54.2% to -28.1% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | off | 2886 | target | 48/96 | 7/96 | -42.7% | -54.2% to -30.2% |
| inclusion | thinking on minus off | on | 886 | all | 0/96 | 49/96 | +51.0% | +41.7% to +60.4% |
| inclusion | thinking on minus off | on | 886 | target | 0/96 | 52/96 | +54.2% | +44.8% to +63.5% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | on | 886 | target | 59/96 | 72/96 | +13.5% | +3.1% to +24.0% |
| inclusion | thinking on minus off | on | 1886 | all | 0/96 | 47/96 | +49.0% | +39.6% to +59.4% |
| inclusion | thinking on minus off | on | 1886 | target | 0/96 | 56/96 | +58.3% | +49.0% to +67.7% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | on | 1886 | target | 56/96 | 80/96 | +25.0% | +16.7% to +34.4% |
| inclusion | thinking on minus off | on | 2886 | all | 0/96 | 49/96 | +51.0% | +41.7% to +60.4% |
| inclusion | thinking on minus off | on | 2886 | target | 0/96 | 59/96 | +61.5% | +52.1% to +70.8% |
| inclusion | exclusive minus inclusive accuracy on stated expiry | on | 2886 | target | 60/96 | 81/96 | +21.9% | +13.5% to +31.2% |
| legacy | 4096-token cap minus archived 1536-token cap | on | 886 | all | 24/32 | 25/32 | +3.1% | +0.0% to +9.4% |
| legacy | 4096-token cap minus archived 1536-token cap | on | 886 | target | 26/32 | 27/32 | +3.1% | +0.0% to +9.4% |
| legacy | 4096-token cap minus archived 1536-token cap | on | 1886 | all | 25/32 | 27/32 | +6.2% | +0.0% to +15.6% |
| legacy | 4096-token cap minus archived 1536-token cap | on | 1886 | target | 25/32 | 27/32 | +6.2% | +0.0% to +15.6% |
| main | calendar minus within | off | 886 | all | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | calendar minus within | off | 886 | target | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | calendar minus within | off | 1886 | all | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | calendar minus within | off | 1886 | target | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | calendar minus within | off | 2886 | all | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | calendar minus within | off | 2886 | target | 0/384 | 0/384 | +0.0% | +0.0% to +0.0% |
| main | thinking on minus off | on | 886 | all | 0/768 | 547/768 | +71.2% | +68.0% to +74.3% |
| main | thinking on minus off | on | 886 | target | 0/768 | 662/768 | +86.2% | +83.7% to +88.5% |
| main | calendar minus within | on | 886 | all | 276/384 | 271/384 | -1.3% | -7.0% to +3.9% |
| main | calendar minus within | on | 886 | target | 334/384 | 328/384 | -1.6% | -6.0% to +3.1% |
| main | thinking on minus off | on | 1886 | all | 0/768 | 544/768 | +70.8% | +67.6% to +74.1% |
| main | thinking on minus off | on | 1886 | target | 0/768 | 651/768 | +84.8% | +82.3% to +87.2% |
| main | calendar minus within | on | 1886 | all | 268/384 | 276/384 | +2.1% | -3.4% to +7.6% |
| main | calendar minus within | on | 1886 | target | 329/384 | 322/384 | -1.8% | -6.8% to +2.9% |
| main | thinking on minus off | on | 2886 | all | 0/768 | 522/768 | +68.0% | +64.8% to +71.2% |
| main | thinking on minus off | on | 2886 | target | 0/768 | 655/768 | +85.3% | +82.9% to +87.8% |
| main | calendar minus within | on | 2886 | all | 260/384 | 262/384 | +0.5% | -5.5% to +6.0% |
| main | calendar minus within | on | 2886 | target | 335/384 | 320/384 | -3.9% | -8.6% to +1.0% |
| status | supplied status minus original q2 | off | 886 | all | 0/64 | 9/64 | +14.1% | +6.2% to +23.4% |
| status | supplied status minus original q2 | off | 1886 | all | 0/64 | 11/64 | +17.2% | +7.8% to +28.1% |
| status | supplied status minus original q2 | off | 2886 | all | 0/64 | 10/64 | +15.6% | +7.8% to +25.0% |
| status | thinking on minus off | on | 886 | all | 9/64 | 61/64 | +81.2% | +71.9% to +90.6% |
| status | supplied status minus original q2 | on | 886 | all | 58/64 | 61/64 | +4.7% | -3.1% to +12.5% |
| status | thinking on minus off | on | 1886 | all | 11/64 | 59/64 | +75.0% | +64.1% to +84.4% |
| status | supplied status minus original q2 | on | 1886 | all | 59/64 | 59/64 | +0.0% | -9.4% to +7.8% |
| status | thinking on minus off | on | 2886 | all | 10/64 | 62/64 | +81.2% | +71.9% to +90.6% |
| status | supplied status minus original q2 | on | 2886 | all | 56/64 | 62/64 | +9.4% | +1.6% to +18.8% |
Of 480 complete matched thinking-on/off work-unit pairs, 480 used one verified physical GPU for every batch in both modes. The device comparison and any exceptions are in `thinking_mode_hardware` in `summary.json`.


GPU types in verified new runs are NVIDIA H200 NVL, NVIDIA L40S, NVIDIA RTX 6000 Ada Generation, NVIDIA RTX A6000, NVIDIA RTX PRO 6000 Blackwell Max-Q Workstation Edition, NVIDIA RTX PRO 6000 Blackwell Server Edition. Unit-level provenance records the GPU, per-batch device coverage, software, model revision and source checksums.

See `breakdowns.csv` for targets, comparison prompts and fixture strata, `paired.csv` for matched comparisons, `repeated.csv` for across-seed repeatability and `summary.json` for work-unit verification and hardware metadata.
