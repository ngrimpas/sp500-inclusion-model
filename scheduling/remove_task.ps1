# remove_task.ps1 - Delete the daily scheduled task.
#
# HOW TO USE: open PowerShell and paste the line below.
# Logs (logs\) and archived results (results_history\) are NOT deleted.
#
# To pause instead of deleting:
#   Disable-ScheduledTask -TaskName "SP500 Inclusion Model - Daily"
#   Enable-ScheduledTask  -TaskName "SP500 Inclusion Model - Daily"

Unregister-ScheduledTask -TaskName "SP500 Inclusion Model - Daily" -Confirm:$false
