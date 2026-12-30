using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

// Capture only explicitly selected visible pixels. No PrintWindow/render fallback,
// no automatic escalation to a full monitor, no activation of another window.
public static class SkydiveCapture {
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L,T,R,B; }
    [StructLayout(LayoutKind.Sequential)] struct POINT { public int X,Y; public POINT(int x,int y){X=x;Y=y;} }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int size; public RECT monitor,work; public uint flags; }
    delegate bool EnumProc(IntPtr h,IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb,IntPtr p);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h,out RECT r);
    [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h,ref POINT p);
    [DllImport("user32.dll",SetLastError=true)] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromPoint(POINT p,uint flags);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr h,ref MONITORINFO info);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h,int attr,out int value,int size);
    public class Bounds { public int left,top,width,height; }
    public class Target { public long handle; public uint pid; public string started; }
    public class Window { public Target target; public string title,process; public Bounds bounds; }
    public class Capture { public string image,mime_type="image/jpeg",captured_at,mode; public Bounds bounds; public Window window; public bool clipped; public string pixels="visible_screen_pixels; overlapping windows may appear inside the selected bounds"; }
    sealed class PhysicalPixels : IDisposable {
        IntPtr old;
        public PhysicalPixels(){old=SetThreadDpiAwarenessContext(new IntPtr(-4));if(old==IntPtr.Zero)throw new InvalidOperationException("Physical-pixel DPI context unavailable; capture refused.");}
        public void Dispose(){SetThreadDpiAwarenessContext(old);}
    }
    static Bounds Box(Rectangle r){return new Bounds{left=r.Left,top=r.Top,width=r.Width,height=r.Height};}
    static Rectangle Rect(Bounds b){return new Rectangle(b.left,b.top,b.width,b.height);}
    static Rectangle Monitor(int x,int y){
        IntPtr handle=MonitorFromPoint(new POINT(x,y),0);
        if(handle==IntPtr.Zero)throw new InvalidOperationException("Point is not on a monitor.");
        var info=new MONITORINFO();info.size=Marshal.SizeOf(typeof(MONITORINFO));
        if(!GetMonitorInfo(handle,ref info))throw new InvalidOperationException("Monitor bounds unavailable.");
        return Rectangle.FromLTRB(info.monitor.L,info.monitor.T,info.monitor.R,info.monitor.B);
    }
    static Window ReadWindow(IntPtr h){
        int cloaked;
        if(!IsWindowVisible(h)||IsIconic(h)||(DwmGetWindowAttribute(h,14,out cloaked,4)==0&&cloaked!=0))return null;
        var title=new StringBuilder(512);GetWindowText(h,title,title.Capacity);if(title.Length==0)return null;
        RECT r;var origin=new POINT(0,0);
        if(!GetClientRect(h,out r)||!ClientToScreen(h,ref origin)||r.R<=r.L||r.B<=r.T)return null;
        uint pid;GetWindowThreadProcessId(h,out pid);
        try {using(var p=Process.GetProcessById((int)pid)){
            return new Window{target=new Target{handle=h.ToInt64(),pid=pid,started=p.StartTime.ToUniversalTime().ToString("o")},title=title.ToString(),process=p.ProcessName,bounds=new Bounds{left=origin.X,top=origin.Y,width=r.R-r.L,height=r.B-r.T}};
        }}catch(ArgumentException){return null;}
    }
    public static Window[] Windows(){
        using(new PhysicalPixels()){
            var windows=new List<Window>();
            EnumWindows((h,p)=>{try{var w=ReadWindow(h);if(w!=null)windows.Add(w);}catch(System.ComponentModel.Win32Exception){} return true;},IntPtr.Zero);
            return windows.ToArray();
        }
    }
    public static Capture Take(string mode,long handle,uint expectedPid,string expectedStarted,int left,int top,int width,int height){
        using(new PhysicalPixels()){
            Rectangle bounds;Window window=null;bool clipped=false;
            if(mode=="window"){
                window=ReadWindow(new IntPtr(handle));
                if(window==null||window.target.pid!=expectedPid||window.target.started!=expectedStarted)throw new InvalidOperationException("Selected window changed or is unavailable; select it again.");
                var original=Rect(window.bounds);
                var monitor=Monitor(original.Left+original.Width/2,original.Top+original.Height/2);
                bounds=Rectangle.Intersect(original,monitor);clipped=bounds!=original;
            }else if(mode=="region"){
                // Validate BEFORE arithmetic and screen capture; negative origins are valid.
                ValidateSize(width,height);
                if(left < -100000 || left > 100000 || top < -100000 || top > 100000)throw new InvalidOperationException("Invalid region origin.");
                bounds=new Rectangle(left,top,width,height);
                if(!Monitor(left,top).Contains(bounds))throw new InvalidOperationException("Region must fit within one monitor; it was not expanded or clipped.");
            }else if(mode=="monitor"){
                bounds=Monitor(left,top);
            }else throw new InvalidOperationException("Unknown capture mode.");
            ValidateSize(bounds.Width,bounds.Height);
            using(var bitmap=new Bitmap(bounds.Width,bounds.Height))using(var graphics=Graphics.FromImage(bitmap))using(var stream=new MemoryStream()){
                graphics.CopyFromScreen(bounds.Location,Point.Empty,bounds.Size);
                if(window!=null){
                    var after=ReadWindow(new IntPtr(handle));
                    if(after==null||after.target.pid!=expectedPid||after.target.started!=expectedStarted||Rect(after.bounds)!=Rect(window.bounds))throw new InvalidOperationException("Window moved or changed during capture; image discarded.");
                }
                bitmap.Save(stream,ImageFormat.Jpeg);
                return new Capture{image=Convert.ToBase64String(stream.ToArray()),mode=mode,captured_at=DateTime.UtcNow.ToString("o"),bounds=Box(bounds),window=window,clipped=clipped};
            }
        }
    }
    static void ValidateSize(int w,int h){if(w<1||h<1||w>8192||h>8192||(long)w*h>16777216)throw new InvalidOperationException("Capture size must be positive and at most 16 megapixels (8192 per dimension).");}
}
