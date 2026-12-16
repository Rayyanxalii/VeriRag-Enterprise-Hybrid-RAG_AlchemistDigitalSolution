"""Errors the API turns into clear HTTP responses. See app/main.py for the mapping."""


class UserFacingError(Exception):
    """Base class. The message is safe to show to the user."""

    status_code = 400


class UnsupportedFileError(UserFacingError):
    status_code = 415


class FileTooLargeError(UserFacingError):
    status_code = 413


class DuplicateDocumentError(UserFacingError):
    status_code = 409


class DocumentParseError(UserFacingError):
    status_code = 422


class LLMError(UserFacingError):
    status_code = 502


class LLMRateLimitError(UserFacingError):
    status_code = 429

    def __init__(self, retry_after_seconds: int):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"The AI provider's rate limit was reached. Please try again in about {retry_after_seconds} seconds."
        )
