param([switch]$EnableBootRecovery)

$ErrorActionPreference = 'Stop'
$watchdogName = 'Signal Forge Keep Alive'
$anchorName = 'Signal Forge WSL Anchor'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if ($EnableBootRecovery -and -not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Boot recovery must be installed from PowerShell running as administrator under the WSL owner account.'
}

$root = Join-Path $env:LOCALAPPDATA 'SignalForge'
$watchdog = Get-ScheduledTask -TaskName $watchdogName
$anchor = Get-ScheduledTask -TaskName $anchorName
$pythonw = $watchdog.Actions.Execute
if (-not $pythonw -or (Split-Path $pythonw -Leaf) -ne 'pythonw.exe' -or -not (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
    throw 'The existing Keep Alive task must point to an installed pythonw.exe.'
}

$backup = Join-Path $root ('task-backup-' + [DateTimeOffset]::Now.ToString('yyyyMMdd-HHmmss-fff'))
New-Item -Path $backup -ItemType Directory | Out-Null
Export-ScheduledTask -TaskName $watchdogName | Set-Content -LiteralPath (Join-Path $backup 'watchdog.xml') -Encoding Unicode
Export-ScheduledTask -TaskName $anchorName | Set-Content -LiteralPath (Join-Path $backup 'anchor.xml') -Encoding Unicode
$launcher = Join-Path $root 'paper-desktop.py'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'paper-desktop.py') -Destination $launcher
$python = Join-Path (Split-Path $pythonw -Parent) 'python.exe'
$null = & $python $launcher check-chrome
if ($LASTEXITCODE -ne 0) { throw 'The installed desktop launcher could not find Chrome.' }
$watchdogArgs = '"{0}" watch' -f $launcher
$chromeArgs = '"{0}" open' -f $launcher
$action = New-ScheduledTaskAction -Execute $pythonw -Argument $watchdogArgs

if ($EnableBootRecovery) {
    # Prove that the same Windows account can reach its WSL distro and the
    # local API from a non-interactive task before replacing task principals.
    $bootPrincipal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType S4U -RunLevel Limited
    $probeName = 'Signal Forge Boot Readiness Probe'
    $proofPath = Join-Path $backup 'boot-probe.json'
    $probeArgs = $watchdogArgs + (' --probe "{0}"' -f $proofPath)
    $probeAction = New-ScheduledTaskAction -Execute $pythonw -Argument $probeArgs
    $probeTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(10)
    Register-ScheduledTask -TaskName $probeName -Action $probeAction -Principal $bootPrincipal -Trigger $probeTrigger | Out-Null
    try {
        Start-ScheduledTask -TaskName $probeName
        $deadline = (Get-Date).AddSeconds(35)
        while ((Get-Date) -lt $deadline -and -not (Test-Path -LiteralPath $proofPath)) {
            Start-Sleep -Seconds 1
        }
        if (-not (Test-Path -LiteralPath $proofPath)) {
            $result = (Get-ScheduledTaskInfo -TaskName $probeName).LastTaskResult
            throw "The non-interactive boot probe did not report readiness (task result $result). Existing tasks were kept."
        }
        $proof = Get-Content -LiteralPath $proofPath -Raw | ConvertFrom-Json
        if (-not $proof.Healthy -or $proof.SessionId -ne 0) {
            throw 'The non-interactive boot probe could not verify WSL and the Paper Console. Existing tasks were kept.'
        }
    } finally {
        Unregister-ScheduledTask -TaskName $probeName -Confirm:$false
    }

    $anchorBoot = New-ScheduledTaskTrigger -AtStartup
    $anchorBoot.Delay = 'PT10S'
    $watchdogBoot = New-ScheduledTaskTrigger -AtStartup
    $watchdogBoot.Delay = 'PT20S'
    $anchorTriggers = @($anchor.Triggers | Where-Object { $_.CimClass.CimClassName -ne 'MSFT_TaskBootTrigger' }) + $anchorBoot
    $watchdogTriggers = @($watchdog.Triggers | Where-Object { $_.CimClass.CimClassName -ne 'MSFT_TaskBootTrigger' }) + $watchdogBoot
    Set-ScheduledTask -TaskName $anchorName -Principal $bootPrincipal -Trigger $anchorTriggers | Out-Null
    try {
        Set-ScheduledTask -TaskName $watchdogName -Principal $bootPrincipal -Action $action -Trigger $watchdogTriggers | Out-Null
    } catch {
        $previous = Get-Content -LiteralPath (Join-Path $backup 'anchor.xml') -Raw
        Register-ScheduledTask -TaskName $anchorName -Xml $previous -Force | Out-Null
        throw
    }
} else {
    Set-ScheduledTask -TaskName $watchdogName -Action $action | Out-Null
}

$startup = [Environment]::GetFolderPath('Startup')
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
foreach ($path in @((Join-Path $startup 'Signal Forge Paper Study.lnk'), (Join-Path $desktop 'Signal Forge and Keep Alive.lnk'))) {
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = $chromeArgs
    $shortcut.Description = 'Open the local Paper Console and Keep Alive status in Chrome'
    $shortcut.WorkingDirectory = $root
    $shortcut.Save()
}
$statusUri = ([Uri](Join-Path $root 'keep-alive.html')).AbsoluteUri
Set-Content -LiteralPath (Join-Path $desktop 'Signal Forge Keep Alive.url') -Value @('[InternetShortcut]', "URL=$statusUri") -Encoding ASCII
Start-ScheduledTask -TaskName $watchdogName
Write-Output "Task definitions saved in $backup"
