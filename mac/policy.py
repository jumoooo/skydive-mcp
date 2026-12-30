"""Platform-independent macOS input and capture validation."""
import math
import unicodedata
from bridge_common import BridgeError

# Seconds one native call may take. The remaining task lease can only shorten it.
NATIVE_SECONDS = {'preflight': 20, 'begin': 30, 'prepare': 30, 'terminate': 10}
NATIVE_DEFAULT = 50


def reply_timeout(action):
    """Seconds a client waits for the helper, longer than all native calls behind that request."""
    calls = ('preflight', 'begin', 'prepare') if action == 'begin' else (action,)
    return sum(NATIVE_SECONDS.get(call, NATIVE_DEFAULT) for call in calls) + 15


def validate_prompt(text):
    # Native key-event submission has a stricter, explicitly documented envelope.
    if (not isinstance(text, str) or not text.strip() or len(text.encode('utf-16-le')) // 2 > 500
            or any(unicodedata.category(c) == 'Cc' or c in '\u2028\u2029' for c in text)):
        raise BridgeError('macOS currently accepts one line, up to 500 UTF-16 units, without control characters.', 'invalid_prompt')


def chunks(text, maximum=20):
    chunk, units = '', 0
    for char in text:
        size = len(char.encode('utf-16-le')) // 2
        if units + size > maximum:
            yield chunk
            chunk, units = '', 0
        chunk += char
        units += size
    if chunk:
        yield chunk


def region(rect, displays):
    if set(rect) != {'left', 'top', 'width', 'height'} or any(type(v) not in (int, float) or not math.isfinite(v) for v in rect.values()):
        raise BridgeError('Invalid capture rectangle.')
    x, y, w, h = (rect[k] for k in ('left', 'top', 'width', 'height'))
    if w <= 0 or h <= 0 or w > 8192 or h > 8192 or w * h > 16777216:
        raise BridgeError('Capture exceeds dimension limits.')
    for display in displays:
        dx, dy, dw, dh = (display[k] for k in ('left', 'top', 'width', 'height'))
        if x >= dx and y >= dy and x + w <= dx + dw and y + h <= dy + dh:
            scale = display['scale']
            if w * scale > 8192 or h * scale > 8192 or w * h * scale * scale > 16777216:
                raise BridgeError('Retina capture exceeds pixel limits.')
            return display
    raise BridgeError('Capture must fit within one display; no broader fallback.')
