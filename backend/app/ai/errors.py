class AIError(Exception):
    """Public safe error: never include provider messages or request content."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)
