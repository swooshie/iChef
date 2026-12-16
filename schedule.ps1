$ErrorActionPreference = 'Stop'
$name = 'iChef - Daily grocery receipts'
$python = (Resolve-Path "$PSScriptRoot\.venv\Scripts\pythonw.exe").Path
$script = (Resolve-Path "$PSScriptRoot\gmail_scan.py").Path
$action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $script + '" scan') -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At 9pm
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Check approved Gmail accounts for grocery receipts. Queue items for review only.'
