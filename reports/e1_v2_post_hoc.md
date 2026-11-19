# E1-v2 post-hoc: concentration of the plan_width gain (POST-HOC, no verdict)

**POST-HOC.** Added after the E1-v2 report was written, at Harsh's request. It is not part of `PREREG_v2.md`, enters no hypothesis and no verdict, and does not change `reports/e1_v2.md`. Everything is emulated.

Source: the per-task tables of `reports/e1_v2.md` for plan_width vs plan_all at the headline cell (cold start 300 ms, keep-alive 300 s), calls pooled over the 30 seeds, p95 in whole milliseconds as printed there. Difference = p95(plan_width) - p95(plan_all). A task's gain is minus its difference; the total gain is the sum over all tasks that have calls (a task that got worse counts negatively). A task 'changed by 50 ms or more' has a difference of at least 50 in absolute value. Rounding to whole milliseconds is the report's.

## Summary

| workload | tasks with calls | changed by 50 ms or more | of which better / worse | total gain (ms, summed over tasks) | gain carried by those tasks (ms) | share of the total gain |
|---|---|---|---|---|---|---|
| steady | 23 | 3 | 3 / 0 | 840 | 837 | 99.6% |
| sparse | 23 | 7 | 7 / 0 | 2,112 | 2,086 | 98.8% |
| bursty | 23 | 5 | 5 / 0 | 1,461 | 1,445 | 98.9% |

## steady: tasks changed by 50 ms or more

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| research-11 | 27% | 56 | 350 | -295 |
| research-12 | 40% | 54 | 331 | -276 |
| research-15 | 65% | 88 | 354 | -266 |

## sparse: tasks changed by 50 ms or more

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| logs-12 | 50% | 27 | 327 | -300 |
| research-15 | 65% | 80 | 380 | -300 |
| logs-14 | 33% | 36 | 334 | -299 |
| logs-15 | 60% | 45 | 344 | -299 |
| logs-13 | 38% | 44 | 339 | -296 |
| logs-16 | 67% | 48 | 344 | -296 |
| report-15 | 55% | 48 | 344 | -296 |

## bursty: tasks changed by 50 ms or more

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| logs-12 | 50% | 27 | 325 | -298 |
| research-11 | 27% | 56 | 350 | -295 |
| logs-14 | 33% | 36 | 327 | -291 |
| research-9 | 31% | 53 | 340 | -287 |
| research-15 | 65% | 85 | 358 | -274 |
