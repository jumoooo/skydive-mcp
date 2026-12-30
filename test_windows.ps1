param([string]$Root=$PSScriptRoot)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
. (Join-Path $Root 'text-common.ps1')
$cases=@(
    @{actual="A`r`nB";expected="A`nB";same=$true},
    @{actual="A`rB";expected="A`nB";same=$true},
    @{actual="A`r`n`r`nB`r`n";expected="A`n`nB`n";same=$true},
    @{actual="A`rB";expected="A B";same=$false},
    @{actual="A`nB";expected="a`nB";same=$false},
    @{actual="A `nB";expected="A`nB";same=$false},
    @{actual="A`nB";expected="A`n`nB";same=$false},
    @{actual="A`nB";expected="A`nB`n";same=$false},
    @{actual='changed';expected='original';same=$false}
)
foreach ($case in $cases) {
    if ((Test-SkydiveDraft $case.actual $case.expected) -ne $case.same) { throw 'Draft equality regression.' }
}
Add-Type -AssemblyName System.Drawing
Add-Type -Path (Join-Path $Root 'CaptureNative.cs') -ReferencedAssemblies System.Drawing
$windows=@([SkydiveCapture]::Windows())
if ($windows.Count -eq 0) { throw 'No visible windows found.' }
$invalid=@(
    @('region',0,0,'',0,0,0,1),
    @('region',0,0,'',0,0,8192,8192),
    @('region',0,0,'',100000,100000,1,1),
    @('window',0,0,'',0,0,0,0),
    @('invalid',0,0,'',0,0,0,0)
)
foreach ($caseArgs in $invalid) {
    $rejected=$false
    try { $null=[SkydiveCapture]::Take($caseArgs[0],$caseArgs[1],$caseArgs[2],$caseArgs[3],$caseArgs[4],$caseArgs[5],$caseArgs[6],$caseArgs[7]) } catch { $rejected=$true }
    if (-not $rejected) { throw 'Invalid capture was accepted.' }
}
@{ok=$true;draft_cases=$cases.Count;rejected_capture_cases=$invalid.Count;visible_windows=$windows.Count} | ConvertTo-Json -Compress
