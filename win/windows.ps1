param([string]$RequestJson)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try {
    if (-not (Get-Command Test-SkydiveDraft -ErrorAction SilentlyContinue)) { . "$PSScriptRoot\text-common.ps1" }
    if (-not $RequestJson) { $RequestJson = [Console]::In.ReadToEnd() }
    $request = $RequestJson | ConvertFrom-Json
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    if (-not ('SkydiveNativeWindows' -as [type])) {
        Add-Type @'
using System;using System.Collections.Generic;using System.Runtime.InteropServices;using System.Text;
public class SkydiveNativeWindows {
 public class Window { public long handle; public string title; public bool visible; public int left,top,width,height; }
 [StructLayout(LayoutKind.Sequential)] struct RECT {public int L,T,R,B;}
 delegate bool EnumProc(IntPtr h,IntPtr p);
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb,IntPtr p);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out RECT r);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
 [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT {public ushort vk,scan;public uint flags,time;public UIntPtr extra;}
 [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT {public int dx,dy;public uint mouseData,flags,time;public UIntPtr extra;}
 [StructLayout(LayoutKind.Sequential)] struct POINT {public int X,Y;public POINT(int x,int y){X=x;Y=y;}}
 [StructLayout(LayoutKind.Explicit,Size=32)] struct INPUTUNION {[FieldOffset(0)]public KEYBDINPUT keyboard;[FieldOffset(0)]public MOUSEINPUT mouse;}
 [StructLayout(LayoutKind.Sequential)] struct INPUT {public uint type;public INPUTUNION data;}
 [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint n,INPUT[] inputs,int size);
 [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(POINT point);
 [DllImport("user32.dll")] static extern int GetSystemMetrics(int index);
 public static void Click(uint pid,int x,int y) {
  uint owner;GetWindowThreadProcessId(WindowFromPoint(new POINT(x,y)),out owner);
  if(owner!=pid)throw new InvalidOperationException("Skydive control is obscured; reveal it before opening.");
  int left=GetSystemMetrics(76),top=GetSystemMetrics(77),width=GetSystemMetrics(78),height=GetSystemMetrics(79);
  var inputs=new INPUT[3];
  inputs[0].data.mouse.dx=(int)Math.Round((x-left)*65535.0/(width-1));inputs[0].data.mouse.dy=(int)Math.Round((y-top)*65535.0/(height-1));
  inputs[0].data.mouse.flags=0xC001;inputs[1].data.mouse.flags=2;inputs[2].data.mouse.flags=4;
  if(SendInput(3,inputs,Marshal.SizeOf(typeof(INPUT)))!=3)throw new InvalidOperationException("Composer click incomplete; inspect before retrying.");
 }
 public static void Enter(uint pid) {
  uint owner;GetWindowThreadProcessId(GetForegroundWindow(),out owner);
  if(owner!=pid)throw new InvalidOperationException("Skydive does not own the foreground window.");
  foreach(int vk in new[]{0x10,0x11,0x12,0x5B,0x5C})if((GetAsyncKeyState(vk)&0x8000)!=0)throw new InvalidOperationException("Release modifier keys before submission.");
  var inputs=new INPUT[2];
  inputs[0].type=1;inputs[0].data.keyboard.vk=0x0D;
  inputs[1].type=1;inputs[1].data.keyboard.vk=0x0D;inputs[1].data.keyboard.flags=2;
  if(SendInput(2,inputs,Marshal.SizeOf(typeof(INPUT)))!=2)throw new InvalidOperationException("Enter injection incomplete; outcome unknown. Inspect before retrying.");
 }
 public static Window[] Get(uint pid) {
  var result=new List<Window>();
  EnumWindows((h,p)=>{uint owner;GetWindowThreadProcessId(h,out owner);if(owner==pid){RECT r;GetWindowRect(h,out r);var s=new StringBuilder(256);GetWindowText(h,s,256);result.Add(new Window{handle=h.ToInt64(),title=s.ToString(),visible=IsWindowVisible(h),left=r.L,top=r.T,width=r.R-r.L,height=r.B-r.T});}return true;},IntPtr.Zero);
  return result.ToArray();
 }
}
'@
    }
    $processes = @(Get-Process -Name Skydive -ErrorAction SilentlyContinue)
    if ($processes.Count -ne 1) { throw "Expected one running Skydive process; found $($processes.Count)." }
    $app = $processes[0]
    $nativeWindows = @([SkydiveNativeWindows]::Get($app.Id))
    $roots = @($nativeWindows | Where-Object { $_.visible } | ForEach-Object { [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]::new($_.handle)) })
    $walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
    $queue = [System.Collections.Generic.Queue[object]]::new()
    foreach ($root in $roots) { $queue.Enqueue($root) }
    $elements = @{}
    $nodes = [System.Collections.Generic.List[object]]::new()
    while ($queue.Count -gt 0 -and $nodes.Count -lt 200) {
        $element = $queue.Dequeue()
        $current = $element.Current
        $id = $element.GetRuntimeId() -join '.'
        $elements[$id] = $element
        $nodes.Add([pscustomobject]@{
            id = $id; name = $current.Name; automation_id = $current.AutomationId
            help = $current.HelpText
            bounds = $(if (-not $current.BoundingRectangle.IsEmpty) { @{left=$current.BoundingRectangle.Left;top=$current.BoundingRectangle.Top;width=$current.BoundingRectangle.Width;height=$current.BoundingRectangle.Height} } else { $null })
            type = $current.ControlType.ProgrammaticName; enabled = $current.IsEnabled
            offscreen = $current.IsOffscreen; process_id = $current.ProcessId
            patterns = @($element.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName })
        })
        $child = $walker.GetFirstChild($element)
        while ($null -ne $child) {
            $queue.Enqueue($child)
            $child = $walker.GetNextSibling($child)
        }
    }
    if ($request.action -eq 'inspect') {
        $edits = @($nodes | Where-Object { $_.type -eq 'ControlType.Edit' -and $_.enabled -and -not $_.offscreen -and $_.patterns -contains 'ValuePatternIdentifiers.Pattern' })
        [pscustomobject]@{
            ok = $true; pid = $app.Id; title = $app.MainWindowTitle
            window_handle = $app.MainWindowHandle.ToInt64(); nodes = @($nodes.ToArray())
            windows = $nativeWindows
            truncated = ($queue.Count -gt 0); editable_inputs = $edits.Count
            completion = 'unknown'
        } | ConvertTo-Json -Depth 8 -Compress
        return
    }
    if ($request.action -eq 'open') {
        $openButtons = @($nodes | Where-Object { $_.automation_id -eq 'Rest' -and $_.name -eq 'Control computer' -and $_.enabled -and -not $_.offscreen })
        if ($openButtons.Count -ne 1) { throw 'Expected one Skydive Control computer button. Inspect the current UI.' }
        $bounds = $elements[$openButtons[0].id].Current.BoundingRectangle
        if ($bounds.IsEmpty -or $bounds.Width -le 0 -or $bounds.Height -le 0) { throw 'Skydive button has no visible bounds.' }
        [SkydiveNativeWindows]::Click($app.Id,[int]($bounds.Left+$bounds.Width/2),[int]($bounds.Top+$bounds.Height/2))
        @{ok=$true;status='composer_clicked';submitted=$false} | ConvertTo-Json -Compress
        return
    }
    if ($request.action -eq 'run') {
        $prompt = [string]$request.prompt
        if ([string]::IsNullOrWhiteSpace($prompt) -or $prompt.Length -gt 8000) { throw 'Prompt must contain 1 to 8000 characters.' }
        $busy = @($nodes | Where-Object { $_.enabled -and -not $_.offscreen -and ($_.name -eq 'Stop Skydive' -or $_.name -eq 'Expand voice input') })
        if ($busy.Count -gt 0) { throw 'Skydive already has an active task or voice session.' }
        $fields = @($nodes | Where-Object { $_.automation_id -eq 'TaskText' -and $_.type -eq 'ControlType.Edit' })
        if ($fields.Count -eq 0) {
            $buttons = @($nodes | Where-Object { $_.automation_id -eq 'Rest' -and $_.name -eq 'Control computer' -and $_.enabled -and -not $_.offscreen })
            if ($buttons.Count -ne 1) { throw 'Skydive composer is not available.' }
            $rect = $elements[$buttons[0].id].Current.BoundingRectangle
            if ($rect.IsEmpty -or $rect.Width -le 0) { throw 'Skydive composer has no visible bounds.' }
            [SkydiveNativeWindows]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
        }
        $condition = [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::AutomationIdProperty,'TaskText')
        $inputFields = @()
        for ($attempt=0; $attempt -lt 15; $attempt++) {
            $inputFields = @($roots | ForEach-Object { $_.FindAll([System.Windows.Automation.TreeScope]::Descendants,$condition) } | Where-Object { $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::Edit -and -not $_.Current.IsOffscreen })
            if ($inputFields.Count -eq 1) { break }
            Start-Sleep -Milliseconds 100
        }
        if ($inputFields.Count -ne 1) { throw 'No unique Skydive task input appeared.' }
        $inputElement = $inputFields[0]
        if ($inputElement.Current.HelpText -notlike '*Enter to share your screen and send*') { throw 'Skydive input submission contract changed.' }
        $value = $inputElement.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
        if ($value.Current.IsReadOnly) { throw 'Skydive input is read-only; nothing was typed or submitted.' }
        if (-not [string]::IsNullOrEmpty($value.Current.Value)) { throw ('Existing Skydive draft preserved (' + $value.Current.Value.Length + ' UTF-16 units); nothing was typed or submitted. Clear it manually before a new task.') }
        $inputElement.SetFocus()
        $value.SetValue($prompt)
        Start-Sleep -Milliseconds 150
        if (-not (Test-SkydiveDraft $value.Current.Value $prompt)) { throw 'Draft verification failed; not submitted.' }
        $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
        if (($focused.GetRuntimeId() -join '.') -ne ($inputElement.GetRuntimeId() -join '.')) { throw 'Input focus changed; draft preserved without submission.' }
        if ($request.draft_only -eq $true) {
            @{ok=$true;status='draft_verified';submitted=$false;input_id=($inputElement.GetRuntimeId() -join '.')} | ConvertTo-Json -Compress
            return
        }
        [SkydiveNativeWindows]::Enter($app.Id)
        @{ok=$true;status='submitted_unknown';completion='unknown';retry_safe=$false;pid=$app.Id;started=$app.StartTime.ToUniversalTime().ToString('o')} | ConvertTo-Json -Compress
        return
    }
    if ($request.action -notin @('draft', 'submit')) { throw 'Unsupported action.' }
    $inputElement = $elements[[string]$request.input_id]
    if ($null -eq $inputElement) { throw 'Input element is stale or missing; inspect again.' }
    $inputCurrent = $inputElement.Current
    if ($inputCurrent.ProcessId -ne $app.Id -or $inputCurrent.ControlType -ne [System.Windows.Automation.ControlType]::Edit -or -not $inputCurrent.IsEnabled -or $inputCurrent.IsOffscreen) { throw 'Selected element is not an enabled visible Skydive input.' }
    $value = $inputElement.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    if ($value.Current.IsReadOnly) { throw 'Input is read-only.' }
    if ($request.action -eq 'draft') {
        if (-not [string]::IsNullOrEmpty($value.Current.Value)) { throw 'Existing draft preserved; clear it yourself before sending a new task.' }
        $prompt = [string]$request.prompt
        if ([string]::IsNullOrWhiteSpace($prompt) -or $prompt.Length -gt 8000) { throw 'Prompt must contain 1 to 8000 characters.' }
        $value.SetValue($prompt)
        if (-not (Test-SkydiveDraft $value.Current.Value $prompt)) { throw 'Draft verification failed; nothing was submitted.' }
        [pscustomobject]@{ok=$true; status='draft_verified'; submitted=$false} | ConvertTo-Json -Compress
        return
    }
    if ([string]::IsNullOrWhiteSpace([string]$request.expected_prompt) -or -not (Test-SkydiveDraft $value.Current.Value ([string]$request.expected_prompt))) { throw 'Draft changed or is empty; submission cancelled.' }
    if ([string]::IsNullOrEmpty([string]$request.submit_id)) {
        if ($inputCurrent.Name -ne 'Control computer' -or $inputCurrent.HelpText -notlike '*Enter to share your screen and send*') { throw 'This input does not advertise the known Skydive Enter submission action.' }
        $inputElement.SetFocus()
        $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
        if (($focused.GetRuntimeId() -join '.') -ne [string]$request.input_id) { throw 'Input focus could not be verified.' }
        if (-not (Test-SkydiveDraft $value.Current.Value ([string]$request.expected_prompt))) { throw 'Draft changed while focusing; submission cancelled.' }
        [SkydiveNativeWindows]::Enter($app.Id)
        [pscustomobject]@{ok=$true;status='enter_injected';completion='unknown';retry_safe=$false} | ConvertTo-Json -Compress
        return
    }
    $button = $elements[[string]$request.submit_id]
    if ($null -eq $button) { throw 'Submit button is stale or missing; inspect again.' }
    $bc = $button.Current
    if ($bc.ProcessId -ne $app.Id -or $bc.ControlType -ne [System.Windows.Automation.ControlType]::Button -or -not $bc.IsEnabled -or $bc.IsOffscreen) { throw 'Selected element is not an enabled visible Skydive button.' }
    if ($bc.Name -notmatch '^(Send|Submit|Send message|Send prompt|보내기|전송|메시지 보내기)$') { throw 'Selected button is not a recognized submit button.' }
    $invoke = $button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $invoke.Invoke()
    [pscustomobject]@{ok=$true;status='submit_invoked';completion='unknown';retry_safe=$false} | ConvertTo-Json -Compress
} catch {
    [pscustomobject]@{ok=$false;error=$_.Exception.Message} | ConvertTo-Json -Compress
    return
}
