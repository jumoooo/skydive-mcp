$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
. "$PSScriptRoot\pipe-common.ps1"
Add-Type @'
using System;using System.Runtime.InteropServices;
public class SkydivePipeServerId {
 [DllImport("kernel32.dll",SetLastError=true)] public static extern bool GetNamedPipeServerProcessId(IntPtr pipe,out uint pid);
}
'@
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$pipe=[IO.Pipes.NamedPipeClientStream]::new('.','skydive-mcp-' + $identity.User.Value,[IO.Pipes.PipeDirection]::InOut,[IO.Pipes.PipeOptions]::Asynchronous)
$sent=$false
try {
    $pipe.Connect(1500)
    $request=[Console]::In.ReadToEnd()
    $sent=$true
    Write-Packet $pipe $request
    $result=(Read-Packet $pipe) | ConvertFrom-Json
    $serverProcessId=[uint32]0
    if ([SkydivePipeServerId]::GetNamedPipeServerProcessId($pipe.SafePipeHandle.DangerousGetHandle(),[ref]$serverProcessId)) {
        $result | Add-Member -NotePropertyName helper_pid -NotePropertyValue $serverProcessId
    }
    $result | ConvertTo-Json -Depth 10 -Compress
} catch {
    $failure=$_.Exception.GetBaseException()
    $code=if ($sent) {'outcome_unknown'} elseif ($failure -is [TimeoutException]) {'helper_unavailable'} else {'helper_connection_error'}
    @{ok=$false;code=$code;error=$failure.Message} | ConvertTo-Json -Compress
} finally { $pipe.Dispose() }
