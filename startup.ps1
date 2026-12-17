$ErrorActionPreference = 'Stop'
$name = 'iChef - Kitchen'
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$python = (Resolve-Path "$PSScriptRoot\.venv\Scripts\pythonw.exe").Path
$action = New-ScheduledTaskAction -Execute $python -Argument '-m ichef.server' -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Run iChef locally with a separate private Tailscale listener at sign-in.'
