# Real PowerShell, simulated processes and clock; never controls the desktop.
param([string]$Root=$PSScriptRoot)
$ErrorActionPreference='Stop'
. (Join-Path $Root 'lifecycle.ps1')
$originalGetOwnedApp=${function:Get-OwnedApp}
$originalSaveSession=${function:Save-Session}
$script:clock=[DateTime]::UtcNow
function Get-SessionTime { return $script:clock }
function Save-Session { $script:saved=$script:session | ConvertTo-Json -Depth 8 }
function New-TestSession {
    $script:session=[pscustomobject]@{task_id=('a'*32);phase='starting';owned=$true;pid=$null;started=$null;path=$null;expires_at=$script:clock.AddSeconds(60).ToString('o');cleanup=$null;end_reason=$null;launch_attempted=$true;cleanup_error=$null;cleanup_retry_at=$null}
}
function Assert($condition,[string]$message) { if (-not $condition) { throw $message } }
$count=0
New-TestSession
Close-Session 'cancelled'
Assert ($script:session.cleanup -eq 'launch_unconfirmed') 'Unknown launch must not claim a process exited.'
$count++
New-TestSession
$script:session.launch_attempted=$false
Close-Session 'cancelled'
Assert ($script:session.cleanup -eq 'no_launch_attempted') 'Known pre-launch failure must be distinguished.'
$count++
New-TestSession
$script:session.PSObject.Properties.Remove('launch_attempted')
Close-Session 'cancelled'
Assert ($script:session.cleanup -eq 'launch_unconfirmed') 'Old sessions must be treated as uncertain.'
$count++
New-TestSession
$script:session.owned=$false
Close-Session 'cancelled'
Assert ($script:session.cleanup -eq 'borrowed_process_preserved') 'Borrowed process must be preserved.'
$count++
# Identity failures must remain inspectable, with bounded automatic retries.
New-TestSession
$script:session.pid=123
$script:session.expires_at=$script:clock.AddSeconds(-1).ToString('o')
$script:attempts=0
function Get-OwnedApp { $script:attempts++; throw 'SIMULATED_IDENTITY_FAILURE' }
Expire-Session
Assert ($script:session.phase -eq 'closing') 'Failed cleanup must retain reservation.'
Assert ($script:session.cleanup_error -eq 'SIMULATED_IDENTITY_FAILURE') 'Cleanup failure must be recorded.'
$health=Invoke-Lifecycle @{action='health'}
Assert ($health.ok -and $health.session.cleanup_error) 'Health must remain available during cleanup failure.'
Expire-Session
Assert ($script:attempts -eq 1) 'Automatic cleanup must be rate limited.'
$count++
$script:clock=$script:clock.AddSeconds(31)
Expire-Session
Assert ($script:attempts -eq 2) 'Cleanup must retry after its backoff.'
$count++
$failed=$false
try { Invoke-Lifecycle @{action='end';task_id=('a'*32);reason='cancelled'} } catch { $failed=$true }
Assert ($failed -and $script:attempts -eq 3) 'Explicit end must retry immediately, without pretending success.'
$count++
function Get-OwnedApp { return $null }
$result=Invoke-Lifecycle @{action='end';task_id=('a'*32);reason='cancelled'}
Assert ($result.ok -and $script:session.cleanup -eq 'owned_process_exited' -and -not $script:session.cleanup_error) 'A later successful cleanup must clear the error.'
$count++
# A helper older than its idle budget must not truncate a new or failed task.
$script:lastActivity=$script:clock.AddMinutes(-31)
New-TestSession
Assert (-not (Test-HelperIdleExit 60)) 'Active lease must keep an old helper alive.'
$script:session.phase='closing'
$script:clock=$script:clock.AddMinutes(31)
Assert (-not (Test-HelperIdleExit 60)) 'Pending cleanup must keep the recovery helper alive.'
$script:session.phase='closed'
Assert (-not (Test-HelperIdleExit 60)) 'Idle countdown must start after the active task.'
$script:clock=$script:clock.AddSeconds(61)
Assert (Test-HelperIdleExit 60) 'Inactive helper must exit after idle timeout.'
$count++
# Failed explicit cancellation retries even before its original lease expires.
New-TestSession
$script:session.pid=42; $script:session.expires_at=$script:clock.AddMinutes(20).ToString('o')
$script:attempts=0
function Get-OwnedApp { $script:attempts++; throw 'SIMULATED_TERMINATION_FAILURE' }
try { $null=Invoke-Lifecycle @{action='end';task_id=('a'*32);reason='cancelled'} } catch {}
Expire-Session
Assert ($script:attempts -eq 1) 'Explicit failure must also obey automatic backoff.'
$script:clock=$script:clock.AddSeconds(31)
function Get-OwnedApp { $script:attempts++; return $null }
Expire-Session
Assert ($script:attempts -eq 2 -and $script:session.phase -eq 'closed' -and $script:session.end_reason -eq 'cancelled') 'Cancellation cleanup must retry before lease expiry and preserve its reason.'
$count++
# Check the real identity validator without touching any process.
${function:Get-OwnedApp}=$originalGetOwnedApp
New-TestSession
$script:session.pid=42; $script:session.started=$script:clock.ToString('o'); $script:session.path='C:\Expected\Skydive.exe'
$script:fakeApp=[pscustomobject]@{Id=42;ProcessName='Skydive';StartTime=$script:clock;Path=$script:session.path}
function Get-Process { return $script:fakeApp }
function Get-SkydiveImagePath([int]$processId) { return $script:fakeApp.Path }
Assert ((Get-OwnedApp).Id -eq 42) 'Matching identity should resolve.'
$script:fakeApp.StartTime=$script:clock.AddSeconds(1)
$rejected=$false
try { $null=Get-OwnedApp } catch { $rejected=$true }
Assert $rejected 'Reused PID must be refused.'
$count++
# Fail the actual begin launch. The attempt must already be durable.
$script:session=$null
function Get-Process { }
function Get-AppxPackage { return [pscustomobject]@{InstallLocation='C:\SimulatedPackage'} }
function Test-Path { return $true }
function Start-Process {
    Assert (($script:saved | ConvertFrom-Json).launch_attempted -eq $true) 'Launch intent must be persisted BEFORE starting.'
    throw 'SIMULATED_START_FAILURE'
}
$rejected=$false
try { $null=Invoke-Lifecycle @{action='begin';task_id=('b'*32);ttl_seconds=60} } catch { $rejected=$_.Exception.Message -eq 'SIMULATED_START_FAILURE' }
Assert ($rejected -and $script:session.launch_attempted) 'Start failure must retain uncertain launch state.'
$count++
Close-Session 'cancelled'
Assert ($script:session.cleanup -eq 'launch_unconfirmed') 'Start failure must not claim process termination.'
$count++
# A lost send response must not allow a second submission.
New-TestSession
$script:session.phase='ready'; $script:session.pid=42
function Get-OwnedApp { return [pscustomobject]@{Id=42} }
$script:sends=0
$handler={ param($RequestJson)
    Assert (($script:saved | ConvertFrom-Json).phase -eq 'submission_unknown') 'Submit intent must be persisted BEFORE delivery.'
    $script:sends++; throw 'SIMULATED_SEND_TIMEOUT'
}
foreach ($attempt in 1..2) {
    try { $null=Invoke-Lifecycle @{action='run';task_id=('a'*32);prompt='simulation'} } catch {}
}
Assert ($script:sends -eq 1 -and $script:session.phase -eq 'submission_unknown') 'Uncertain delivery must never be sent twice.'
$count++
# Exercise the real JSON writer with synthetic data in an isolated directory.
$testDirectory=Join-Path ([IO.Path]::GetTempPath()) ('skydive-state-test-'+[Guid]::NewGuid().ToString('N'))
$null=[IO.Directory]::CreateDirectory($testDirectory)
try {
    New-TestSession
    $script:session.phase='closing'; $script:session.cleanup_error='SIMULATED_ERROR'
    $script:session.cleanup_retry_at=$script:clock.AddSeconds(30).ToString('o')
    $script:sessionPath=Join-Path $testDirectory 'session.json'
    & $originalSaveSession
    $restored=[IO.File]::ReadAllText($script:sessionPath) | ConvertFrom-Json
    Assert ($restored.phase -eq 'closing' -and $restored.cleanup_error -eq 'SIMULATED_ERROR' -and $restored.launch_attempted -eq $true -and $restored.cleanup_retry_at -eq $script:session.cleanup_retry_at) 'Recovery metadata must survive real JSON persistence.'
    $count++
} finally { [IO.Directory]::Delete($testDirectory,$true) }
@{ok=$true;lifecycle_cases=$count;desktop_actions=0} | ConvertTo-Json -Compress
