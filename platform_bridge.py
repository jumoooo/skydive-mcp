"""Select the native bridge without loading another platform's dependencies."""
import sys
from bridge_common import BridgeError

if sys.platform == 'darwin':
    from mac.bridge import call_backend, ensure_helper
    from mac.policy import validate_prompt
elif sys.platform == 'linux':
    from win.bridge import call_backend, ensure_helper
    def validate_prompt(prompt):
        pass
else:
    def validate_prompt(prompt):
        raise BridgeError('Run on macOS or inside WSL on Windows.', 'unsupported_platform')

    async def call_backend(action, **fields):
        raise BridgeError('Run on macOS or inside WSL on Windows.', 'unsupported_platform')

    async def ensure_helper():
        return await call_backend('health')
