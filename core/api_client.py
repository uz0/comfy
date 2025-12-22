"""
Robust API client with retry logic, rate limiting, and timeout handling.
"""

import asyncio
import functools
import inspect
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import aiohttp

from .exceptions import APIError
from .trouble import trouble


@dataclass
class RetryConfig:
    """Retry behavior configuration."""

    max_retries: int = 5
    base_delay: float = 1.0
    max_delay: float = 60.0
    backoff_factor: float = 2.0
    retry_on_status: tuple = (429, 500, 502, 503, 504)


class RateLimiter:
    """Token bucket rate limiter."""

    def __init__(self, requests_per_minute: int = 60):
        self.rpm = requests_per_minute
        self.tokens = float(requests_per_minute)
        self.last_update = time.time()
        self._lock = asyncio.Lock()

    async def acquire(self):
        """Wait for rate limit token."""
        async with self._lock:
            now = time.time()
            elapsed = now - self.last_update
            self.tokens = min(
                self.rpm, self.tokens + elapsed * (self.rpm / 60)
            )
            self.last_update = now

            if self.tokens < 1:
                wait_time = (1 - self.tokens) * (60 / self.rpm)
                trouble.info(f"Rate limit: waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                self.tokens = 1

            self.tokens -= 1


def run_async(coro):
    """Run async coroutine in sync context (for ComfyUI nodes)."""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    if loop.is_running():
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result()
    else:
        return loop.run_until_complete(coro)


class APIClient:
    """
    Async HTTP client with retry and rate limiting.

    Features:
    - Exponential backoff on failures
    - 429 rate limit detection with Retry-After
    - Configurable timeout
    - Request logging
    """

    def __init__(
        self,
        base_url: str = "",
        headers: Optional[Dict[str, str]] = None,
        retry_config: Optional[RetryConfig] = None,
        timeout: int = 120,
        rate_limiter: Optional[RateLimiter] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.headers = headers or {}
        self.retry_config = retry_config or RetryConfig()
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.rate_limiter = rate_limiter

    def _get_delay(
        self, attempt: int, retry_after: Optional[float] = None
    ) -> float:
        """Calculate delay for retry attempt."""
        if retry_after:
            return retry_after
        delay = self.retry_config.base_delay * (
            self.retry_config.backoff_factor**attempt
        )
        return min(delay, self.retry_config.max_delay)

    async def request(
        self,
        method: str,
        endpoint: str,
        json: Optional[Dict] = None,
        data: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Make HTTP request with retry logic."""

        url = (
            f"{self.base_url}/{endpoint.lstrip('/')}"
            if self.base_url
            else endpoint
        )
        merged_headers = {**self.headers, **(headers or {})}
        req_timeout = (
            aiohttp.ClientTimeout(total=timeout) if timeout else self.timeout
        )

        last_exception = None

        for attempt in range(self.retry_config.max_retries):
            try:
                if self.rate_limiter:
                    await self.rate_limiter.acquire()

                async with aiohttp.ClientSession(
                    timeout=req_timeout
                ) as session:
                    async with session.request(
                        method,
                        url,
                        json=json,
                        data=data,
                        headers=merged_headers,
                    ) as response:

                        # Rate limited
                        if response.status == 429:
                            retry_after = response.headers.get("Retry-After")
                            delay = (
                                float(retry_after)
                                if retry_after
                                else self._get_delay(attempt)
                            )
                            trouble.warning(
                                f"Rate limited (429). Retry in {delay:.1f}s"
                            )
                            await asyncio.sleep(delay)
                            continue

                        # Server error - retry
                        if (
                            response.status
                            in self.retry_config.retry_on_status
                        ):
                            delay = self._get_delay(attempt)
                            trouble.warning(
                                f"Server error {response.status}. Retry {attempt+1} in {delay:.1f}s"
                            )
                            await asyncio.sleep(delay)
                            continue

                        # Client error - don't retry
                        if 400 <= response.status < 500:
                            error_text = await response.text()
                            trouble.error(
                                f"Client error {response.status}: {error_text[:200]}"
                            )
                            raise APIError(
                                f"Client error {response.status}",
                                status_code=response.status,
                                response_data={"error": error_text[:500]},
                            )

                        response.raise_for_status()
                        return await response.json()

            except asyncio.TimeoutError as e:
                last_exception = e
                trouble.warning(
                    f"Timeout. Retry {attempt+1}/{self.retry_config.max_retries}"
                )
                await asyncio.sleep(self._get_delay(attempt))

            except aiohttp.ClientError as e:
                last_exception = e
                trouble.warning(f"Connection error: {e}. Retry {attempt+1}")
                await asyncio.sleep(self._get_delay(attempt))

        trouble.error(f"All {self.retry_config.max_retries} retries exhausted")
        raise last_exception or APIError("Max retries exceeded")

    async def get(self, endpoint: str, **kwargs) -> Dict:
        return await self.request("GET", endpoint, **kwargs)

    async def post(self, endpoint: str, **kwargs) -> Dict:
        return await self.request("POST", endpoint, **kwargs)


# Decorators for use in other modules
def retry_on_failure(max_retries: int = 3, delay: float = 1.0):
    """Decorator to retry function calls on failure with exponential backoff."""
    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        wait_time = delay * (2 ** attempt)
                        print(f"[uz0] Retrying in {wait_time:.1f}s (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    # If we're on the last attempt, break and raise after the loop

            raise last_exception or Exception("Max retries exceeded")

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        wait_time = delay * (2 ** attempt)
                        print(f"[uz0] Retrying in {wait_time:.1f}s (attempt {attempt + 1}/{max_retries})")
                        time.sleep(wait_time)
                    # If we're on the last attempt, break and raise after the loop

            raise last_exception or Exception("Max retries exceeded")

        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def validate_input(**validators):
    """Decorator to validate function inputs.

    Args:
        **validators: Dict mapping parameter names to validation functions
    """
    def decorator(func):
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Get function signature to map args to parameter names
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()

            # Validate each parameter
            for param_name, validator in validators.items():
                if param_name in bound_args.arguments:
                    value = bound_args.arguments[param_name]
                    result = validator(value)
                    # Handle two cases: boolean return (validation only) vs transformed value
                    if isinstance(result, bool):
                        if not result:
                            raise ValueError(f"Invalid value for {param_name}: {value}")
                    else:
                        # Assume transformed value, preserve it
                        bound_args.arguments[param_name] = result

            # Call original function
            return func(*args, **kwargs)

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Get function signature to map args to parameter names
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()

            # Validate each parameter
            for param_name, validator in validators.items():
                if param_name in bound_args.arguments:
                    value = bound_args.arguments[param_name]
                    result = validator(value)
                    # Handle two cases: boolean return (validation only) vs transformed value
                    if isinstance(result, bool):
                        if not result:
                            raise ValueError(f"Invalid value for {param_name}: {value}")
                    else:
                        # Assume transformed value, preserve it
                        bound_args.arguments[param_name] = result

            # Call original async function
            return await func(*args, **kwargs)

        # Return appropriate wrapper based on function type
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
