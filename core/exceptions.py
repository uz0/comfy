"""
Custom exceptions for uz0/comfy nodes
"""


class UZ0Error(Exception):
    """Base exception for uz0/comfy nodes"""

    pass


class APIError(UZ0Error):
    """Exception raised for API-related errors"""

    def __init__(
        self, message: str, status_code: int = None, response_data: dict = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data or {}


class ValidationError(UZ0Error):
    """Exception raised for input validation errors"""

    pass


class ConfigurationError(UZ0Error):
    """Exception raised for configuration errors"""

    pass


class RateLimitError(APIError):
    """Exception raised when API rate limit is exceeded"""

    def __init__(self, message: str, retry_after: float = None):
        super().__init__(message)
        self.retry_after = retry_after


class AuthenticationError(APIError):
    """Exception raised for authentication errors"""

    pass


class ContentFilterError(UZ0Error):
    """Exception raised when content is filtered by safety systems"""

    def __init__(self, message: str, filter_level: int = None):
        super().__init__(message)
        self.filter_level = filter_level
