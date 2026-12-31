# Synthetic process/desktop cases plus a read-only native query of this PowerShell.
param([string]$Root=$PSScriptRoot)
$ErrorActionPreference='Stop'
. (Join-Path $Root 'lifecycle.ps1')
function Assert($condition,[string]$message) { if (-not $condition) { throw $message } }
function Save-Session {}
$count=0
$expected='C:\Expected\Skydive.exe'
$started=[DateTime]::UtcNow
$script:fakeApp=[pscustomobject]@{Id=42;ProcessName='Skydive';Path=$null;StartTime=$started;SessionId=1}
$script:session=[pscustomobject]@{pid=42;started=$started.ToString('o');path=$expected}
function Get-Process { return $script:fakeApp }
function Get-SkydiveImagePath([int]$processId) { return 'C:\Expected\Skydive.exe' }
# Get-Process.Path can be null even though the native image query succeeds.
Assert ((Get-OwnedApp).Id -eq 42) 'Native verified identity must work with a null .NET Path.'
$count++
function Get-SkydiveImagePath([int]$processId) { return 'C:\Different\Skydive.exe' }
$refused=$false
try { $null=Get-OwnedApp } catch { $refused=$true }
Assert $refused 'An actual path mismatch must still be refused.'
$count++
function Get-SkydiveImagePath([int]$processId) { throw 'SIMULATED_QUERY_DENIED' }
$refused=$false
try { $null=Get-OwnedApp } catch { $refused=$true }
Assert $refused 'A missing path must never be replaced with the expected path.'
$count++
function Get-HelperSessionId { return 1 }
function Start-Sleep {}
$script:queries=0
function Get-SkydiveImagePath([int]$processId) {
    $script:queries++
    if ($script:queries -lt 3) { throw 'SIMULATED_STARTUP_NOT_READY' }
    return 'C:\Expected\Skydive.exe'
}
$found=Wait-SkydiveIdentity $expected
Assert ($found.app.Id -eq 42 -and $script:queries -eq 3) 'Transient identity lookup must wait, without relaunching or sending.'
$count++
function Get-SkydiveImagePath([int]$processId) { return 'C:\Different\Skydive.exe' }
$refused=$false
try { $null=Wait-SkydiveIdentity $expected } catch { $refused=$_.Exception.Message -like '*path mismatch*' }
Assert $refused 'A readable wrong path must not be accepted after waiting.'
$count++
function Get-SkydiveImagePath([int]$processId) { return 'C:\Expected\Skydive.exe' }
$script:fakeApp.SessionId=2
$refused=$false
try { $null=Wait-SkydiveIdentity $expected } catch { $refused=$_.Exception.Message -like '*desktop session*' }
Assert $refused 'A helper in another Windows session must not control the app.'
$count++
$script:fakeApp.SessionId=1
function Get-Process { return @($script:fakeApp,$script:fakeApp) }
$refused=$false
try { $null=Wait-SkydiveIdentity $expected } catch { $refused=$_.Exception.Message -like '*Multiple*' }
Assert $refused 'Multiple app instances must remain ambiguous.'
$count++
function Get-Process { return $script:fakeApp }
$script:queries=0
function Get-SkydiveImagePath([int]$processId) { $script:queries++; throw 'SIMULATED_QUERY_DENIED' }
$refused=$false
try { $null=Wait-SkydiveIdentity $expected } catch { $refused=$_.Exception.Message -like '*identity unavailable*' }
Assert ($refused -and $script:queries -eq 60 -and $script:identityDiagnostic.query_error) 'Persistent failure must stop at its budget with diagnostic evidence.'
$count++
# Exercise the complete cold-start begin flow with a null .NET Path.
$script:session=$null; $script:launches=0
$script:expectedImage='C:\TestPackage\app\resources\skydive\Skydive.exe'
function Get-Process { if ($script:launches -gt 0) { return $script:fakeApp } }
function Get-AppxPackage { return [pscustomobject]@{InstallLocation='C:\TestPackage'} }
function Test-Path { return $true }
function Start-Process { $script:launches++ }
function Get-SkydiveImagePath([int]$processId) { return $script:expectedImage }
$handler={param($RequestJson) return '{"ok":true,"nodes":[{"automation_id":"Rest","offscreen":false}]}' }
$result=Invoke-Lifecycle @{action='begin';task_id=('c'*32);ttl_seconds=60}
Assert ($result.ok -and $result.session.phase -eq 'ready' -and $script:launches -eq 1 -and $result.session.path -eq $script:expectedImage -and $null -eq $script:fakeApp.Path) 'Cold start must resolve native identity and launch exactly once.'
$count++
# Exercise real native image lookup without inspecting another app or sending input.
$path=[SkydiveProcessImage]::Read($PID)
Assert ($path -like '*\powershell.exe') 'Native query must resolve this real PowerShell process.'
$count++
@{ok=$true;identity_cases=$count;desktop_actions=0} | ConvertTo-Json -Compress
