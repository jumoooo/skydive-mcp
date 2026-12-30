"""macOS APIs for one bounded operation. Imported only on macOS.

UI selectors and the signing requirement were checked against gulbaki/skydive-mcp.
No native completion API exists. Every mutation targets one verified process.
"""
import base64
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from bridge_common import BridgeError
from mac.policy import chunks, region, validate_prompt

BUNDLE = 'com.openai.sky.dive'
REQUIREMENT = 'anchor apple generic and identifier "com.openai.sky.dive" and certificate leaf[subject.OU] = "2DC432GLL2"'


def frameworks():
    global AppKit, AX, Quartz, Security, Foundation, CoreFoundation
    import AppKit
    import ApplicationServices as AX
    import Quartz
    import Security
    import Foundation
    import CoreFoundation


def require(condition, message, code='native_failed'):
    if not condition:
        raise BridgeError(message, code)


def number(value):
    # PyObjC returns window bounds as a float subclass; shared validation wants plain floats.
    require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value), 'Invalid native coordinate.')
    return float(value)


def pause(seconds):
    Foundation.NSRunLoop.currentRunLoop().runUntilDate_(Foundation.NSDate.dateWithTimeIntervalSinceNow_(seconds))


def signing_requirement():
    status, requirement = Security.SecRequirementCreateWithString(REQUIREMENT, 0, None)
    require(status == 0, 'Unable to construct the Skydive signing requirement.')
    return requirement


def trusted(app):
    require(app is not None and not app.isTerminated() and app.bundleIdentifier() == BUNDLE, 'Skydive process is unavailable.')
    status, code = Security.SecCodeCopyGuestWithAttributes(None, {Security.kSecGuestAttributePid: app.processIdentifier()}, 0, None)
    require(status == 0 and Security.SecCodeCheckValidity(code, 0, signing_requirement()) == 0,
            'Skydive process signature did not match OpenAI.', 'untrusted_skydive')


def identity(app):
    require(app.launchDate() is not None and app.executableURL() is not None, 'Cannot establish process identity.')
    return {'pid': int(app.processIdentifier()), 'started': format(app.launchDate().timeIntervalSince1970(), '.6f'),
            'path': str(app.executableURL().URLByResolvingSymlinksInPath().path())}


def target(session, absent_ok=False):
    app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(int(session['pid']))
    if absent_ok and (app is None or app.isTerminated()):
        return None
    require(app is not None and not app.isTerminated(), 'Owned process has exited.')
    current = identity(app)
    require(all(current[k] == session[k] for k in ('pid', 'started', 'path')), 'Process identity changed; refusing to control it.')
    trusted(app)
    return app


def running():
    apps = list(AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE))
    require(len(apps) <= 1, 'Multiple Skydive instances; cannot select one.')
    for app in apps:
        trusted(app)
    return apps


def screen_recording():
    require(Quartz.CGPreflightScreenCaptureAccess(), 'Grant Screen Recording permission to the app launching this Python bridge, then restart it.', 'screen_recording_required')


def preflight(reuse_existing=False):
    require(AX.AXIsProcessTrusted(), 'Grant Accessibility permission to the app launching this Python bridge, then restart it.', 'accessibility_required')
    require(Quartz.CGPreflightPostEventAccess(), 'Grant permission to post input events, then restart the client.', 'input_permission_required')
    screen_recording()  # Checked before submission: a result that cannot be captured cannot be verified.
    require(not running() or reuse_existing, 'Skydive is already open; preserve it or explicitly reuse it.')
    url = AppKit.NSWorkspace.sharedWorkspace().URLForApplicationWithBundleIdentifier_(BUNDLE)
    require(url is not None, 'Skydive is not registered with Launch Services. Open it from ChatGPT once.', 'skydive_unavailable')
    status, code = Security.SecStaticCodeCreateWithPath(url, 0, None)
    require(status == 0 and Security.SecStaticCodeCheckValidity(code, 0, signing_requirement()) == 0,
            'Installed Skydive signature did not match OpenAI.', 'untrusted_skydive')
    return url


def begin(request):
    url = preflight(request.get('reuse_existing') is True)
    from mac.helper import save
    apps = running()
    owned = not apps
    require(owned or request.get('reuse_existing') is True, 'An existing Skydive session appeared; refusing to borrow it.')
    if owned:
        # Native synchronous API returns the actual launched process. The receipt is
        # stored before composer preparation, which can fail or outlive the caller.
        save(Path(request['receipt']).with_suffix('.attempt'), {'task_id': request['session']['task_id']})
        launch_started = time.time()
        app, error = AppKit.NSWorkspace.sharedWorkspace().launchApplicationAtURL_options_configuration_error_(url, 0, {}, None)
        require(app is not None and error is None, 'Launch failed or is uncertain.')
        # Launch Services can return an existing app if it appeared during startup.
        if app.launchDate() is not None and app.launchDate().timeIntervalSince1970() < launch_started:
            owned = False
    else:
        app = apps[0]
    trusted(app)
    value = {**identity(app), 'owned': owned, 'task_id': request['session']['task_id']}
    save(Path(request['receipt']), value)
    require(owned or request.get('reuse_existing') is True, 'An existing app was returned by Launch Services; it is preserved.')
    return {'ok': True, 'identity': value}


startup_deadline = 0  # Launch can stall Accessibility; only prepare() extends read retries.


def attr(element, name):
    # Retry policy adapted from gulbaki/skydive-mcp: repeat timed-out reads, never actions.
    attempt = 0
    while True:
        code, value = AX.AXUIElementCopyAttributeValue(element, name, None)
        starting = time.monotonic() < startup_deadline
        if code != AX.kAXErrorCannotComplete or (attempt >= 2 and not starting):
            break
        attempt += 1
        pause(.45 if starting else .12)
    if code in (AX.kAXErrorAttributeUnsupported, AX.kAXErrorNoValue):
        return None
    require(code == 0, 'Accessibility read failed: ' + name + ' (' + str(code) + ').', 'ax_read_failed')
    return value


def walk(root):
    pending, result = [(root, 0)], []
    while pending:
        node, depth = pending.pop()
        require(len(result) < 1024, 'Accessibility tree limit exceeded.')
        result.append(node)
        children = list(attr(node, 'AXChildren') or [])
        require(not children or depth < 24, 'Accessibility tree depth exceeded.')
        require(len(result) + len(pending) + len(children) <= 1024, 'Accessibility tree limit exceeded.')
        pending.extend((child, depth + 1) for child in reversed(children))
    return result


class Composer:
    def __init__(self, session):
        self.session = session
        self.app = target(session)
        require(AX.AXIsProcessTrusted(), 'Accessibility permission is required.', 'accessibility_required')
        self.root = AX.AXUIElementCreateApplication(self.app.processIdentifier())
        require(AX.AXUIElementSetMessagingTimeout(AX.AXUIElementCreateSystemWide(), .5) == 0, 'Cannot bound Accessibility calls.')

    def menu(self, name):
        bar = attr(self.root, 'AXMenuBar')
        require(bar is not None, 'Skydive menu bar unavailable.')
        matches = [n for n in walk(bar) if attr(n, 'AXRole') == 'AXMenuItem' and attr(n, 'AXTitle') == name]
        require(len(matches) <= 1, 'Ambiguous menu item.')
        return matches[0] if matches else None

    def enabled(self, name):
        item = self.menu(name)
        value = attr(item, 'AXEnabled') if item is not None else None
        return bool(value) if value is not None else None

    def panels(self):
        return [w for w in list(attr(self.root, 'AXWindows') or []) if attr(w, 'AXTitle') == 'Skydive Launcher']

    def fields(self):
        panels = self.panels()
        require(len(panels) <= 1, 'Multiple Skydive launchers.')
        fields = [] if not panels else [n for n in walk(panels[0]) if attr(n, 'AXRole') == 'AXTextArea' and attr(n, 'AXDescription') == 'Instructions']
        require(len(fields) <= 1, 'Ambiguous instruction field.')
        return fields

    def field(self):
        fields = self.fields()
        require(len(fields) == 1, 'No unique Instructions input. Check the English Skydive interface.')
        return fields[0]

    def idle(self):
        return self.enabled('Stop Skydive') is False and self.enabled('Start Voice') is True and self.enabled('Hide Composer') is True

    def press(self, name):
        target(self.session)
        item = self.menu(name)
        require(item is not None and attr(item, 'AXEnabled') is True, 'Menu action is not available: ' + name)
        require(AX.AXUIElementPerformAction(item, 'AXPress') == 0, 'Menu action outcome unknown; not retrying.')

    def prepare(self):
        global startup_deadline
        startup_deadline = time.monotonic() + 18
        try:
            self.open_composer(startup_deadline)
        finally:
            startup_deadline = 0

    def open_composer(self, deadline):
        if self.session['owned']:
            while not self.app.isFinishedLaunching() and time.monotonic() < deadline:
                target(self.session)
                pause(.2)
            pause(.5)
        used = set()
        while time.monotonic() < deadline:
            target(self.session)
            fields = self.fields()
            if fields:
                require(attr(fields[0], 'AXValue') == '', 'Existing draft preserved.')
            if self.idle() and fields:
                return
            action = None
            if self.enabled('Stop Voice') is True:
                require(self.session['owned'], 'Existing voice session preserved.')
                action = 'Stop Voice'
            elif self.enabled('Stop Skydive') is True:
                require(self.session['owned'], 'Existing active task preserved.')
                if 'Stop Voice' in used and fields and self.enabled('Start Voice') is True:
                    action = 'Stop Skydive'
            elif self.enabled('Show Composer') is True:
                action = 'Show Composer'
            elif not fields and self.enabled('Hide Composer') is True and self.enabled('Start Voice') is True:
                action = 'Hide Composer'
            if action and action not in used:
                used.add(action)
                self.press(action)
            pause(.25)
        raise BridgeError('Composer did not become ready. Inspect the Mac before recovery.', 'panel_not_ready')

    def focused(self, field):
        front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        focused = attr(self.root, 'AXFocusedUIElement')
        window = attr(self.root, 'AXFocusedWindow')
        panels = self.panels()
        return bool(front and front.processIdentifier() == self.session['pid'] and self.app.isActive()
                    and attr(field, 'AXFocused') is True and focused is not None
                    and CoreFoundation.CFEqual(focused, field) and window is not None and len(panels) == 1
                    and CoreFoundation.CFEqual(window, panels[0]))

    def post(self, key, text):
        # Post to the verified PID, never the global keyboard event stream.
        for down in (True, False):
            target(self.session)
            event = Quartz.CGEventCreateKeyboardEvent(None, key, down)
            require(event is not None, 'Cannot create input event.')
            Quartz.CGEventSetFlags(event, 0)
            Quartz.CGEventKeyboardSetUnicodeString(event, len(text.encode('utf-16-le')) // 2, text)
            Quartz.CGEventPostToPid(self.session['pid'], event)
            pause(.04)

    def submit(self, prompt):
        validate_prompt(prompt)
        require(Quartz.CGPreflightPostEventAccess(), 'Input permission required.')
        require(self.idle(), 'Composer is not idle.')
        field = self.field()
        require(attr(field, 'AXValue') == '', 'Existing draft preserved.')
        target(self.session)
        if not self.focused(field):
            require(self.app.activateWithOptions_(0), 'Unable to activate Skydive.')
            pause(.35)
            require(self.app.isActive(), 'Another application retained focus.')
            require(AX.AXUIElementPerformAction(self.panels()[0], 'AXRaise') == 0, 'Raise outcome unknown.')
            require(AX.AXUIElementSetAttributeValue(field, 'AXFocused', True) == 0, 'Focus outcome unknown.')
            pause(.25)
        prefix = ''
        for chunk in chunks(prompt):
            target(self.session)
            require(self.focused(field) and attr(field, 'AXValue') == prefix, 'Typing interrupted; partial draft preserved.')
            flags = Quartz.CGEventSourceFlagsState(Quartz.kCGEventSourceStateCombinedSessionState)
            mask = Quartz.kCGEventFlagMaskShift | Quartz.kCGEventFlagMaskControl | Quartz.kCGEventFlagMaskAlternate | Quartz.kCGEventFlagMaskCommand
            require(not flags & mask, 'Release modifier keys; partial draft preserved.')
            self.post(0, chunk)
            prefix += chunk
            pause(.12)
        pause(.4)
        # Typing can briefly enable Stop Skydive. Wait for it without touching the draft.
        deadline = time.monotonic() + 10
        while not self.idle():
            require(self.focused(field) and attr(field, 'AXValue') == prompt, 'Draft or focus changed. Submission refused.')
            require(time.monotonic() < deadline, 'Composer did not become idle after typing. Draft preserved; Return was not pressed.')
            pause(.35)
        require(self.focused(field) and attr(field, 'AXValue') == prompt and self.idle(), 'Draft or focus changed. Submission refused.')
        require(CoreFoundation.CFEqual(self.field(), field), 'Input field changed.')
        self.post(36, '\r')  # One Return attempt only; no fallback gesture.
        return {'ok': True, 'status': 'submitted_unknown', 'completion': 'unknown', 'retry_safe': False}

    def inspect(self):
        panels = self.panels()
        nodes = []
        for panel in panels:
            for node in walk(panel):
                nodes.append({key: str(attr(node, attribute) or '') for key, attribute in
                              (('role', 'AXRole'), ('title', 'AXTitle'), ('description', 'AXDescription'), ('value', 'AXValue'))})
        return {'ok': True, 'nodes': nodes, 'completion': 'unknown'}


def display_list():
    code, ids, count = Quartz.CGGetActiveDisplayList(32, None, None)
    require(code == 0 and 0 < count < 32, 'Cannot enumerate displays.')
    result = []
    for display in ids[:count]:
        bounds = Quartz.CGDisplayBounds(display)
        mode = Quartz.CGDisplayCopyDisplayMode(display)
        require(mode is not None, 'Display mode unavailable.')
        scale = Quartz.CGDisplayModeGetPixelWidth(mode) / Quartz.CGDisplayModeGetWidth(mode)
        result.append({'id': int(display), 'left': number(bounds.origin.x), 'top': number(bounds.origin.y),
                       'width': number(bounds.size.width), 'height': number(bounds.size.height), 'scale': scale})
    return result


def window_list():
    screen_recording()
    entries = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, 0)
    require(entries is not None, 'Window server unavailable.')
    result = []
    for entry in entries:
        if entry.get(Quartz.kCGWindowLayer, -1) != 0:
            continue
        pid, handle = int(entry[Quartz.kCGWindowOwnerPID]), int(entry[Quartz.kCGWindowNumber])
        app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        if app is None or app.isTerminated() or app.launchDate() is None or app.executableURL() is None:
            continue
        bounds = entry[Quartz.kCGWindowBounds]
        if bounds['Width'] <= 0 or bounds['Height'] <= 0:
            continue
        result.append({'target': {'handle': handle, 'pid': pid, 'started': identity(app)['started']},
                       'title': str(entry.get(Quartz.kCGWindowName, '')), 'process': str(entry.get(Quartz.kCGWindowOwnerName, '')),
                       'bounds': {key: number(bounds[name]) for key, name in
                                  (('left', 'X'), ('top', 'Y'), ('width', 'Width'), ('height', 'Height'))}})
    return result


def capture(request):
    mode = request.get('capture_mode')
    windows, displays = window_list(), display_list()
    selected = None
    if mode == 'window':
        matches = [w for w in windows if w['target'] == request.get('window')]
        require(len(matches) == 1, 'Selected window changed or is unavailable.')
        selected = matches[0]
        bounds = selected['bounds']
        region(bounds, displays)  # Refuse a spanning window rather than widening scope.
        options = ['-l', str(selected['target']['handle']), '-o']
    elif mode == 'region':
        bounds = request.get('region', {})
        region(bounds, displays)
        options = ['-R', ','.join(str(int(bounds[k])) for k in ('left', 'top', 'width', 'height'))]
    elif mode == 'monitor':
        owned = [w for w in windows if w['target']['pid'] == request['session']['pid']]
        require(len(owned) == 1, 'Cannot select a unique Skydive monitor; choose a window or region.')
        b = owned[0]['bounds']
        x, y = b['left'] + b['width']/2, b['top'] + b['height']/2
        matches = [d for d in displays if d['left'] <= x < d['left'] + d['width'] and d['top'] <= y < d['top'] + d['height']]
        require(len(matches) == 1, 'Cannot select a unique display.')
        bounds = {k: matches[0][k] for k in ('left', 'top', 'width', 'height')}
        region(bounds, displays)
        options = ['-R', ','.join(str(int(bounds[k])) for k in ('left', 'top', 'width', 'height'))]
    else:
        raise BridgeError('Explicit window, region or monitor capture required.')
    with tempfile.TemporaryDirectory(prefix='skydive-capture-', dir=os.environ.get('SKYDIVE_NATIVE_TMP')) as directory:
        path = Path(directory) / 'capture.jpg'
        result = subprocess.run(['/usr/sbin/screencapture', '-x', '-t', 'jpg', *options, str(path)], capture_output=True, timeout=12)
        require(result.returncode == 0 and path.exists(), 'Scoped screenshot failed; no fallback.', 'capture_failed')
        require(0 < path.stat().st_size <= 32 * 1024 * 1024, 'Screenshot size outside allowed bounds.')
        bitmap = AppKit.NSBitmapImageRep.imageRepWithContentsOfFile_(str(path))
        require(bitmap is not None, 'Invalid screenshot image.')
        width, height = int(bitmap.pixelsWide()), int(bitmap.pixelsHigh())
        require(0 < width <= 8192 and 0 < height <= 8192 and width * height <= 16777216, 'Screenshot exceeds pixel limits.')
        if selected:
            after = [w for w in window_list() if w['target'] == selected['target']]
            require(len(after) == 1 and after[0]['bounds'] == bounds, 'Selected window moved; image discarded.')
        require(display_list() == displays, 'Display layout changed; image discarded.')
        image = base64.b64encode(path.read_bytes()).decode()
    return {'ok': True, 'image': image, 'mime_type': 'image/jpeg', 'capture_mode': mode,
            'bounds': bounds, 'pixel_size': {'width': width, 'height': height}, 'coordinate_space': 'macos_screen_points',
            'pixels': 'selected_window_without_shadow' if selected else 'visible_screen_pixels', 'completion': 'unknown'}


def dispatch(request):
    action = request.get('action')
    if action == 'preflight':
        preflight(request.get('reuse_existing') is True)
        return {'ok': True}
    if action == 'begin':
        return begin(request)
    session = request['session']
    if action == 'terminate':
        app = target(session, absent_ok=True)
        if app is not None:
            require(app.terminate(), 'Skydive termination request refused.')
            deadline = time.monotonic() + 4
            while not app.isTerminated() and time.monotonic() < deadline:
                pause(.1)
            if not app.isTerminated():
                target(session)
                require(app.forceTerminate(), 'Owned Skydive did not terminate.')
                pause(.3)
            require(app.isTerminated(), 'Owned Skydive exit is unconfirmed.')
        return {'ok': True}
    target(session)
    if action == 'capture_targets':
        return {'ok': True, 'windows': window_list(), 'coordinate_space': 'macos_screen_points'}
    if action == 'capture':
        return capture(request)
    composer = Composer(session)
    if action == 'prepare':
        composer.prepare()
        return {'ok': True}
    if action == 'inspect':
        return composer.inspect()
    if action == 'run':
        return composer.submit(request['prompt'])
    raise BridgeError('Unsupported native action.')


if __name__ == '__main__':
    try:
        require(sys.platform == 'darwin', 'Native adapter requires macOS.', 'unsupported_platform')
        frameworks()
        request = json.loads(sys.stdin.buffer.readline(128 * 1024))
        result = dispatch(request)
    except Exception as exc:
        result = {'ok': False, 'error': str(exc), 'code': getattr(exc, 'code', 'native_failed')}
    print(json.dumps(result, ensure_ascii=True))
