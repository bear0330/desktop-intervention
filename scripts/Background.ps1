param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Install','Remove','Run')]
    [string]$Operation
)

$ErrorActionPreference = 'Stop'
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
$taskName = 'Desktop Intervention-' + $identity.User.Value
$binary = Join-Path $PSScriptRoot 'desktop-intervention.exe'
$stopPath = Join-Path $PSScriptRoot 'stop.request'

if ($Operation -eq 'Run') {
    # Native application stderr is part of the runtime log, not a PowerShell terminating error.
    $ErrorActionPreference = 'Continue'
    $logPath = Join-Path $PSScriptRoot 'runtime.log'
    & $binary api 2>&1 | Out-File -LiteralPath $logPath -Append -Encoding utf8
    exit $LASTEXITCODE
}

function Wait-TaskState {
    param([string]$Expected, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction Stop
        if ([string]$task.State -eq $Expected) { return }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $deadline)
    throw "Desktop Intervention task did not reach $Expected."
}

$existing = Get-ScheduledTask -ErrorAction Stop | Where-Object TaskName -eq $taskName
if ($existing) {
    if ($existing.State -eq 'Running') {
        $action = $existing.Actions | Select-Object -First 1
        $previousStop = Join-Path $action.WorkingDirectory 'stop.request'
        New-Item -ItemType File -Path $previousStop -Force | Out-Null
        Wait-TaskState -Expected Ready
    }
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}

if ($Operation -eq 'Remove') {
    return
}

if (Test-Path -LiteralPath $stopPath) {
    Remove-Item -LiteralPath $stopPath -Force
}

$powershell = Join-Path $PSHOME 'powershell.exe'
$scriptPath = Join-Path $PSScriptRoot 'Background.ps1'
$arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Operation Run' -f $scriptPath
$action = New-ScheduledTaskAction -Execute $powershell -Argument $arguments -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Desktop Intervention API and MCP (interactive user session)' | Out-Null
try {
    Start-ScheduledTask -TaskName $taskName
    $config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw | ConvertFrom-Json
    $port = if ($null -ne $config.api_port) { $config.api_port } else { 8765 }
    $token = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'api-token.txt') -Raw).Trim()
    $deadline = (Get-Date).AddSeconds(30)
    do {
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$port/api/v1/display/effects" -Headers @{Authorization = "Bearer $token"} -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return }
        } catch {
            Write-Verbose $_.Exception.Message
        }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    throw 'Desktop Intervention did not become ready. Check the NegativeScreen path and local API configuration.'
} catch {
    New-Item -ItemType File -Path $stopPath -Force | Out-Null
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    throw
}
