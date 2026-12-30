"""Errors shared by the MCP lifecycle and platform backends."""
class BridgeError(Exception):
    def __init__(self, message, code='outcome_unknown'):
        super().__init__(message)
        self.code = code
