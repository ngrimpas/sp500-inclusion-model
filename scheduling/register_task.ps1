# register_task.ps1 - Create the daily 6:00 PM (Eastern) scheduled task.
#
# HOW TO USE: open PowerShell, cd into the PROJECT folder (the one containing
# main.py), then copy and paste the lines below into the window.
# (Pasting avoids changing PowerShell's script execution policy.)
#
# Requirements: the project's virtual environment exists (.venv), see README.
# No administrator rights needed. Runs as you, only while you are signed in.
# If your computer is NOT on Eastern Time, change 6:00PM to the local time
# that equals 6 PM Eastern (check with: Get-TimeZone).

$project = (Resolve-Path .).Path
$action = New-ScheduledTaskAction -Execute "$project\.venv\Scripts\pythonw.exe" -Argument "scheduled_run.py" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00PM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "SP500 Inclusion Model - Daily" -Description "Runs the S&P 500 inclusion model daily at 6:00 PM Eastern" -Action $action -Trigger $trigger -Settings $settings -Principal $principal
