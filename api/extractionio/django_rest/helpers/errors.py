class ExtractionError(Exception):
    """Extraction failed; `retryable` tells the task whether trying again can help."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable
