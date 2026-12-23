class AIError(Exception):
    """Public safe error: never include provider messages or request content."""

    def __init__(self, code: str, diagnostic=None):
        self.code = code
        self.diagnostic = diagnostic
        super().__init__(code)


class ReferenceError(ValueError):
    """A bounded diagnostic code; never includes source or provider output."""

    def __init__(self, reason, scene_index=None):
        self.reason, self.scene_index = reason, scene_index
        messages = {"label_not_source": "Labels must be exact source excerpts",
                    "source_order": "Source order differs"}
        super().__init__(messages.get(reason, reason))
