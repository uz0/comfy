"""
Custom exceptions for uz0/comfy nodes
"""

from typing import Optional


class UZ0Error(Exception):
    """Base exception for uz0/comfy nodes"""

    pass


class APIError(UZ0Error):
    """Exception raised for API-related errors"""

    def __init__(
        self, message: str, status_code: Optional[int] = None, response_data: Optional[dict] = None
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

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_data: Optional[dict] = None,
        retry_after: Optional[float] = None
    ):
        super().__init__(message, status_code=status_code, response_data=response_data)
        self.retry_after = retry_after


class AuthenticationError(APIError):
    """Exception raised for authentication errors"""

    pass


class ContentFilterError(UZ0Error):
    """Exception raised when content is filtered by safety systems"""

    def __init__(self, message: str, filter_level: Optional[int] = None):
        super().__init__(message)
        self.filter_level = filter_level
