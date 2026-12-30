param([switch]$DiagnosticOnly, [int]$LifetimeMinutes = 30)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
. "$PSScriptRoot\pipe-common.ps1"
. "$PSScriptRoot\text-common.ps1"
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$principal=[Security.Principal.WindowsPrincipal]::new($identity)
$admin=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin -and -not $DiagnosticOnly) { throw 'Run this helper as administrator after reviewing the files.' }
# Load the fixed Skydive-only handler once, before serving requests.
$handler=[scriptblock]::Create([IO.File]::ReadAllText("$PSScriptRoot\windows.ps1"))
. "$PSScriptRoot\lifecycle.ps1"
$pipeName='skydive-mcp-' + $identity.User.Value
$security=[IO.Pipes.PipeSecurity]::new()
$security.SetAccessRuleProtection($true,$false)
$security.AddAccessRule([IO.Pipes.PipeAccessRule]::new($identity.User,[IO.Pipes.PipeAccessRights]::FullControl,[Security.AccessControl.AccessControlType]::Allow))
$network=[Security.Principal.SecurityIdentifier]::new('S-1-5-2')
$security.AddAccessRule([IO.Pipes.PipeAccessRule]::new($network,[IO.Pipes.PipeAccessRights]::FullControl,[Security.AccessControl.AccessControlType]::Deny))
# Set only the pipe's integrity label, leaving its user-only DACL intact.
Add-Type @'
using System; using System.ComponentModel; using System.Runtime.InteropServices;
public class SkydivePipeLabel {
 [DllImport("advapi32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool ConvertStringSecurityDescriptorToSecurityDescriptor(string s,uint v,out IntPtr d,out uint n);
 [DllImport("advapi32.dll",SetLastError=true)] static extern bool GetSecurityDescriptorSacl(IntPtr d,out bool present,out IntPtr sacl,out bool defaulted);
 [DllImport("advapi32.dll")] static extern uint SetSecurityInfo(IntPtr h,int type,uint info,IntPtr owner,IntPtr group,IntPtr dacl,IntPtr sacl);
 [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr p);
 public static void Apply(IntPtr h) {
  IntPtr descriptor; uint size;
  if(!ConvertStringSecurityDescriptorToSecurityDescriptor("S:(ML;;NW;;;ME)",1,out descriptor,out size))throw new Win32Exception();
  try {
   bool present,defaulted; IntPtr sacl;
   if(!GetSecurityDescriptorSacl(descriptor,out present,out sacl,out defaulted))throw new Win32Exception();
   uint error=SetSecurityInfo(h,6,0x10,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero,sacl);
   if(error!=0)throw new Win32Exception((int)error);
  } finally {LocalFree(descriptor);}
 }
}
'@
$initialReceipt=$(if ($null -ne $script:session -and $script:session.phase -eq 'closed') { $script:session } else { $null })
$deadline=[DateTime]::UtcNow.AddMinutes([Math]::Min(120,[Math]::Max(1,$LifetimeMinutes)))
Write-Host "Skydive MCP helper: administrator=$admin diagnosticOnly=$DiagnosticOnly"
Write-Host 'Skydive task lifecycle only. A lease limits each owned session.'
try {
while ([DateTime]::UtcNow -lt $deadline) {
    Expire-Session
    if ($null -ne $script:session -and $script:session.end_reason -eq 'lease_expired' -and $script:session -ne $initialReceipt) { return }
    $pipe=[IO.Pipes.NamedPipeServerStream]::new($pipeName,[IO.Pipes.PipeDirection]::InOut,1,[IO.Pipes.PipeTransmissionMode]::Byte,[IO.Pipes.PipeOptions]::Asynchronous,4096,4096,$security)
    try {
        [SkydivePipeLabel]::Apply($pipe.SafePipeHandle.DangerousGetHandle())
        $wait=$pipe.WaitForConnectionAsync()
        while (-not $wait.Wait(1000)) {
            Expire-Session
            if ($null -ne $script:session -and $script:session.end_reason -eq 'lease_expired' -and $script:session -ne $initialReceipt) { return }
            if ([DateTime]::UtcNow -ge $deadline) { return }
        }
        $requestJson=Read-Packet $pipe 65536
        $request=$requestJson | ConvertFrom-Json
        if ($request.action -eq 'shutdown') {
            if (Test-ActiveSession) { throw 'Finish the active session before shutting down the helper.' }
            Write-Packet $pipe (@{ok=$true;status='helper_stopping'} | ConvertTo-Json -Compress)
            return
        }
        if ($DiagnosticOnly) {
            if ($request.action -ne 'inspect') { throw 'Diagnostic helper only permits inspection.' }
            $result=(& $handler -RequestJson $requestJson) | ConvertFrom-Json
        } else {
            $result=Invoke-Lifecycle $request
            $result=[pscustomobject]$result
        }
        $result | Add-Member -NotePropertyName transport -NotePropertyValue 'windows-named-pipe'
        $result | Add-Member -NotePropertyName helper_elevated -NotePropertyValue $admin
        Write-Packet $pipe ($result | ConvertTo-Json -Depth 10 -Compress)
    } catch {
        if ($pipe.IsConnected) {
            try { Write-Packet $pipe (@{ok=$false;error=$_.Exception.Message} | ConvertTo-Json -Compress) } catch {}
        }
        Write-Warning $_.Exception.Message
    } finally { $pipe.Dispose() }
}

} finally { if (-not $DiagnosticOnly) { Close-Session 'helper_exit' } }
