$ErrorActionPreference = 'Stop'
$python = (Resolve-Path "$PSScriptRoot\.venv\Scripts\pythonw.exe").Path
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 5)
foreach ($period in 'morning','evening') {
    $hour = if ($period -eq 'morning') { 6 } else { 20 }
    $trigger = New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours($hour))
    $action = New-ScheduledTaskAction -Execute $python -Argument "-m ichef.notifications $period" -WorkingDirectory $PSScriptRoot
    Register-ScheduledTask -TaskName "iChef - $period briefing" -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Send a generic briefing alert to enrolled iPhones.'
}
