# Loaded inside the administrator helper; all commands are Skydive-specific.
$script:sessionPath=Join-Path $PSScriptRoot 'session.json'
$script:session=$null
if (Test-Path $script:sessionPath) {
    $script:session=Get-Content -Raw $script:sessionPath | ConvertFrom-Json
}
function Get-SessionTime { return [DateTime]::UtcNow }
function Set-SessionField([string]$name, $value) {
    $script:session | Add-Member -NotePropertyName $name -NotePropertyValue $value -Force
}
function Test-HelperIdleExit([int]$idleSeconds) {
    $now=Get-SessionTime
    if (Test-ActiveSession) { $script:lastActivity=$now; return $false }
    return (($now - $script:lastActivity).TotalSeconds -ge $idleSeconds)
}
function Save-Session {
    $temp=$script:sessionPath+'.tmp'
    $script:session | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 $temp
    Move-Item -Force $temp $script:sessionPath
}
function Test-ActiveSession { return ($null -ne $script:session -and $script:session.phase -ne 'closed') }
function Get-OwnedApp {
    if (-not $script:session.pid) { return $null }
    $app=Get-Process -Id $script:session.pid -ErrorAction SilentlyContinue
    if ($null -eq $app) { return $null }
    if ($app.ProcessName -ne 'Skydive' -or $app.StartTime.ToUniversalTime().ToString('o') -ne $script:session.started -or $app.Path -ne $script:session.path) { throw 'Process identity changed; refusing to control it.' }
    return $app
}
function Close-Session([string]$reason) {
    if (-not (Test-ActiveSession)) { return }
    $script:session.phase='closing'
    Set-SessionField 'cleanup_reason' $reason
    Save-Session
    try {
        if ($script:session.owned) {
            if (-not $script:session.pid) {
                # Legacy records have no attempt marker: absence is not proof of no launch.
                if ($script:session.launch_attempted -ceq $false) {
                    $script:session.cleanup='no_launch_attempted'
                } else {
                    $script:session.cleanup='launch_unconfirmed'
                    Set-SessionField 'cleanup_warning' 'No process identity was recorded. Skydive may still be open; inspect it manually. No process was killed.'
                }
            } else {
                $app=Get-OwnedApp
                if ($null -ne $app) {
                    # Stop only the exact recorded process, never ChatGPT or a replacement.
                    $app.Kill()
                    if (-not $app.WaitForExit(5000)) { throw 'Owned Skydive process did not exit.' }
                }
                $script:session.cleanup='owned_process_exited'
            }
        } else { $script:session.cleanup='borrowed_process_preserved' }
        Set-SessionField 'cleanup_error' $null
        Set-SessionField 'cleanup_retry_at' $null
        $script:session.phase='closed'; $script:session.end_reason=$reason
        Save-Session
    } catch {
        Set-SessionField 'cleanup_error' $_.Exception.Message
        Set-SessionField 'cleanup_retry_at' (Get-SessionTime).AddSeconds(30).ToString('o')
        Save-Session
        throw
    }
}
function Expire-Session {
    if (-not (Test-ActiveSession)) { return }
    $now=Get-SessionTime
    if ($script:session.phase -ne 'closing' -and $now -lt [DateTime]::Parse($script:session.expires_at).ToUniversalTime()) { return }
    if ($script:session.cleanup_retry_at -and $now -lt [DateTime]::Parse($script:session.cleanup_retry_at).ToUniversalTime()) { return }
    $reason=if ($script:session.cleanup_reason) { [string]$script:session.cleanup_reason } else { 'lease_expired' }
    try { Close-Session $reason } catch {
        # Close-Session retains the reservation and durable error for health/end.
        # A disk failure is also reported, without taking the helper offline.
        Write-Warning ('Lease cleanup failed: ' + $_.Exception.Message)
    }
}
function Invoke-Lifecycle($request) {
    if ($request.action -notin @('health','end')) { Expire-Session }
    if ($request.action -eq 'health') {
        return @{ok=$true;status='ready';session=$script:session;protocol=1;helper_version='0.2.0rc1'}
    }
    if ($request.action -eq 'begin') {
        if (Test-ActiveSession) { throw 'Another Skydive task is reserved. Inspect its status; do not retry submission.' }
        if ([string]$request.task_id -notmatch '^[a-f0-9]{32}$') { throw 'Invalid task ID.' }
        $ttl=[int]$request.ttl_seconds
        if ($ttl -lt 30 -or $ttl -gt 1800) { throw 'Task lease must be 30 to 1800 seconds.' }
        $apps=@(Get-Process -Name Skydive -ErrorAction SilentlyContinue)
        if ($apps.Count -gt 1) { throw 'Multiple Skydive instances; cannot select safely.' }
        if ($apps.Count -eq 1 -and $request.reuse_existing -ne $true) { throw 'Skydive is already open. Preserve it or explicitly request reuse_existing.' }
        $package=Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1
        if ($null -eq $package) { throw 'Installed ChatGPT package not found.' }
        $expected=Join-Path $package.InstallLocation 'app\resources\skydive\Skydive.exe'
        if ($apps.Count -eq 1 -and $apps[0].Path -ne $expected) { throw 'Running Skydive path does not match installed package.' }
        $owned=($apps.Count -eq 0)
        $script:session=[pscustomobject]@{task_id=[string]$request.task_id;phase='starting';owned=$owned;pid=$null;started=$null;path=$null;expires_at=(Get-SessionTime).AddSeconds($ttl).ToString('o');cleanup=$null;end_reason=$null;launch_attempted=$false;cleanup_error=$null;cleanup_retry_at=$null}
        Save-Session
        if ($owned) {
            $launcher=Join-Path $package.InstallLocation 'app\ChatGPT.exe'
            if (-not (Test-Path $launcher)) { throw 'Installed ChatGPT launcher missing.' }
            $script:session.launch_attempted=$true; Save-Session
            Start-Process -FilePath $launcher -ArgumentList '--open-skydive' | Out-Null
            for ($n=0;$n -lt 60;$n++) {
                Start-Sleep -Milliseconds 100
                $apps=@(Get-Process -Name Skydive -ErrorAction SilentlyContinue)
                if ($apps.Count -eq 1) { break }
            }
            if ($apps.Count -ne 1) { throw 'Skydive launch outcome unknown. Inspect before retrying.' }
        }
        $app=$apps[0]
        if ($app.Path -ne $expected) { throw 'Launched process does not match installed Skydive.' }
        $script:session.pid=$app.Id; $script:session.started=$app.StartTime.ToUniversalTime().ToString('o'); $script:session.path=$app.Path
        Save-Session
        for ($n=0;$n -lt 20;$n++) {
            $view=(& $handler -RequestJson '{"action":"inspect"}') | ConvertFrom-Json
            $controls=@($view.nodes | Where-Object { $_.automation_id -in @('Rest','TaskText') -and -not $_.offscreen })
            if ($view.ok -and $controls.Count -gt 0) { break }
            Start-Sleep -Milliseconds 150
        }
        if (-not $view.ok -or $controls.Count -eq 0) { throw 'Skydive did not expose a ready composer; reservation retained.' }
        $script:session.phase='ready'; Save-Session
        return @{ok=$true;session=$script:session}
    }
    if (-not (Test-ActiveSession) -or $script:session.task_id -cne [string]$request.task_id) { throw 'No matching active Skydive reservation.' }
    if ($request.action -eq 'end') {
        Close-Session ([string]$request.reason)
        return @{ok=$true;session=$script:session;remote_completion='unknown'}
    }
    if ($script:session.phase -eq 'closing') { throw 'Cleanup pending; inspect health and retry end. Submission is forbidden.' }
    $app=Get-OwnedApp
    if ($null -eq $app) { throw 'Reserved Skydive process has exited.' }
    if ($request.action -eq 'run') {
        if ($script:session.phase -ne 'ready') { throw 'Task has already been attempted; automatic resubmission is forbidden.' }
        $script:session.phase='submission_unknown'; Save-Session
        $result=(& $handler -RequestJson ($request | ConvertTo-Json -Depth 8 -Compress)) | ConvertFrom-Json
        if ($result.ok) { $script:session.phase='submitted_unknown'; Save-Session }
        return $result
    }
    if ($request.action -eq 'inspect') {
        return ((& $handler -RequestJson ($request | ConvertTo-Json -Compress)) | ConvertFrom-Json)
    }
    if ($request.action -in @('capture_targets','capture')) {
        if (-not ('SkydiveCapture' -as [type])) {
            Add-Type -AssemblyName System.Drawing
            Add-Type -Path (Join-Path $PSScriptRoot 'CaptureNative.cs') -ReferencedAssemblies System.Drawing
        }
        if ($request.action -eq 'capture_targets') {
            return @{ok=$true;windows=@([SkydiveCapture]::Windows());coordinate_space='physical_screen_pixels'}
        }
        $mode=[string]$request.capture_mode
        if ([string]::IsNullOrEmpty($mode)) { throw 'Capture mode must be explicit; full-monitor fallback is disabled.' }
        $handle=[long]0; $targetPid=[uint32]0; $started=''; $left=0; $top=0; $width=0; $height=0
        if ($mode -eq 'window') {
            if ($null -eq $request.window) { throw 'Select a window target from capture_targets first.' }
            $handle=[long]$request.window.handle; $targetPid=[uint32]$request.window.pid; $started=[string]$request.window.started
        } elseif ($mode -eq 'region') {
            if ($null -eq $request.region) { throw 'Region coordinates are required.' }
            $left=[int]$request.region.left; $top=[int]$request.region.top; $width=[int]$request.region.width; $height=[int]$request.region.height
        } elseif ($mode -eq 'monitor') {
            $view=(& $handler -RequestJson '{"action":"inspect"}') | ConvertFrom-Json
            if (-not $view.ok) { throw $view.error }
            $node=@($view.nodes | Where-Object { $_.automation_id -in @('Rest','TaskText','Mic') -and -not $_.offscreen -and $null -ne $_.bounds } | Select-Object -First 1)
            if ($node.Count -ne 1) { throw 'Cannot locate Skydive monitor for capture.' }
            $left=[int]$node[0].bounds.left; $top=[int]$node[0].bounds.top
        } else { throw 'Unknown capture mode.' }
        $capture=[SkydiveCapture]::Take($mode,$handle,$targetPid,$started,$left,$top,$width,$height)
        return @{ok=$true;image=$capture.image;mime_type=$capture.mime_type;captured_at=$capture.captured_at;bounds=$capture.bounds;capture_mode=$capture.mode;window=$capture.window;clipped=$capture.clipped;pixels=$capture.pixels;coordinate_space='physical_screen_pixels';completion='unknown'}
    }
    throw 'Unsupported lifecycle action.'
}
