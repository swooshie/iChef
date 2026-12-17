$ErrorActionPreference = 'Stop'
$ts = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
$status = & $ts status --json | ConvertFrom-Json
if ($status.BackendState -ne 'Running') { throw 'Sign in to Tailscale on Windows first.' }
$login = $status.User.([string]$status.Self.UserID).LoginName
$dns = $status.Self.DNSName.TrimEnd('.')
if (!$login -or !$dns -or $status.Self.Tags) { throw 'Use a personal, untagged Tailscale device.' }
$existing = & $ts serve status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $existing.TCP.'443' -or $existing.AllowFunnel) {
    throw 'Check tailscale serve status first. Existing HTTPS or Funnel settings will not be changed.'
}
$access = Join-Path $PSScriptRoot 'data\tailscale.json'
if (Test-Path -LiteralPath $access) {
    $prior = Get-Content -Raw -LiteralPath $access | ConvertFrom-Json
    if ($prior.login -ne $login) { throw 'The configured iChef account differs. Review it first.' }
}
$code = & curl.exe --silent --output NUL --write-out '%{http_code}' http://127.0.0.1:8016/voice/
if ($code -ne '403') { throw 'Start the iChef kitchen task and verify the mobile listener first.' }
@{login=$login;host=$dns} | ConvertTo-Json | Set-Content -LiteralPath $access -Encoding UTF8
& $ts serve --bg http://127.0.0.1:8016
if ($LASTEXITCODE -ne 0) { throw 'Check Tailscale Serve and HTTPS settings.' }
Write-Output "Open https://$dns/voice/ in Safari."
