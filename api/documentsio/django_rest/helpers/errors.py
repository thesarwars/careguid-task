class DocumentProcessingError(Exception):
    """Base class: message is safe to show to end users."""

    retryable = False


class UnsupportedFileError(DocumentProcessingError):
    pass


class CorruptedFileError(DocumentProcessingError):
    pass


class EncryptedFileError(DocumentProcessingError):
    pass


class EmptyDocumentError(DocumentProcessingError):
    pass


class OCRUnavailableError(DocumentProcessingError):
    retryable = True
