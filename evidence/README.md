# Evidence

Screenshots are not required for this assignment. These files, produced by real
runs of the model, serve as evidence:

| Evidence | File | Shows |
|---|---|---|
| Financial results | [`../summary.csv`](../summary.csv) | Every input and result, with its data type (LIVE / MANUAL / CALCULATED, etc.) and source |
| Tesla event study chart | [`../outputs/tesla_event_study.png`](../outputs/tesla_event_study.png) | Cumulative and abnormal returns, built from real Yahoo Finance prices |
| Successful scheduled run | [`../logs/run_20261201_221844.log`](../logs/run_20261201_221844.log) | Run started by Windows Task Scheduler: exit code 0, all three tie-outs TIE |
| Scheduled task status | [`scheduled_task_status.txt`](scheduled_task_status.txt) | Task settings, last run result 0x0, next run time |

`scheduled_task_status.txt` was generated from Windows Task Scheduler on 2026-12-01
(the Windows account name is left out).
