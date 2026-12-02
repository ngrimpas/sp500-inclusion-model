# check_task.ps1 - Show the scheduled task's status and the latest log.
#
# HOW TO USE: open PowerShell, cd into the PROJECT folder, then paste the
# lines below. Read-only: changes nothing.

$name = "SP500 Inclusion Model - Daily"
$info = Get-ScheduledTaskInfo -TaskName $name
"Task:            $name ($((Get-ScheduledTask -TaskName $name).State))"
"Last run time:   $($info.LastRunTime)"
"Last run result: 0x{0:X}  (0x0 = success)" -f $info.LastTaskResult
"Next run time:   $($info.NextRunTime)"
"Missed runs:     $($info.NumberOfMissedRuns)"
$latest = Get-ChildItem logs\run_*.log | Sort-Object Name | Select-Object -Last 1
"Latest log:      logs\$($latest.Name)"
Get-Content $latest.FullName -TotalCount 7

# To run the task immediately (for testing), also paste:
#   Start-ScheduledTask -TaskName "SP500 Inclusion Model - Daily"
