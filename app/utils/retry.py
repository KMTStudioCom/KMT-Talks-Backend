import time
import asyncio
from functools import wraps
from typing import Any, Callable, Type, Union, Tuple
from postgrest import APIError as PostgrestAPIError
import logging

from app.utils.config import config

logger = logging.getLogger(__name__)


def _is_uuid_validation_error(e: Exception) -> bool:
    """Check if the exception is a UUID validation error that should not be retried."""
    if isinstance(e, PostgrestAPIError):
        error_dict = dict(e) if hasattr(e, "__iter__") else {}
        return error_dict.get(
            "code"
        ) == "22P02" and "invalid input syntax for type uuid" in str(
            error_dict.get("message", "")
        )
    return False


# Define retryable exceptions
RETRYABLE_EXCEPTIONS = (
    PostgrestAPIError,
    ConnectionError,
    TimeoutError,
    OSError,  # Network-related errors
)


def with_retry(
    max_attempts: int = None,
    delay: float = None,
    backoff_factor: float = None,
    max_delay: float = None,
    exceptions: Tuple[Type[Exception], ...] = RETRYABLE_EXCEPTIONS,
    on_retry: Callable[[Exception, int], None] = None,
):
    """
    Decorator that adds retry functionality to database operations.

    Args:
        max_attempts: Maximum number of retry attempts (default from config)
        delay: Initial delay between retries in seconds (default from config)
        backoff_factor: Factor to multiply delay by after each attempt (default from config)
        max_delay: Maximum delay between retries in seconds (default from config)
        exceptions: Tuple of exception types to retry on
        on_retry: Optional callback function called on each retry
    """
    # Use config defaults if not specified
    max_attempts = max_attempts or config.DB_RETRY_ATTEMPTS
    delay = delay or config.DB_RETRY_DELAY
    backoff_factor = backoff_factor or config.DB_RETRY_BACKOFF_FACTOR
    max_delay = max_delay or config.DB_RETRY_MAX_DELAY

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay

            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    # Check if this is a UUID validation error (non-retryable)
                    if _is_uuid_validation_error(e):
                        logger.error(
                            f"Function {func.__name__} failed with UUID validation error: {str(e)}"
                        )
                        raise e

                    if attempt == max_attempts - 1:
                        # Last attempt failed, raise the exception
                        logger.error(
                            f"Function {func.__name__} failed after {max_attempts} attempts. "
                            f"Last error: {str(e)}"
                        )
                        raise e

                    # Log the retry attempt
                    logger.warning(
                        f"Function {func.__name__} failed on attempt {attempt + 1}/{max_attempts}. "
                        f"Error: {str(e)}. Retrying in {current_delay} seconds..."
                    )

                    # Call the retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1)

                    # Wait before retrying
                    time.sleep(current_delay)

                    # Increase delay for next attempt with backoff
                    current_delay = min(current_delay * backoff_factor, max_delay)
                except Exception as e:
                    # Non-retryable exception, raise immediately
                    logger.error(
                        f"Function {func.__name__} failed with non-retryable error: {str(e)}"
                    )
                    raise e

            # This should never be reached, but just in case
            if last_exception:
                raise last_exception

        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay

            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    # Check if this is a UUID validation error (non-retryable)
                    if _is_uuid_validation_error(e):
                        logger.error(
                            f"Async function {func.__name__} failed with UUID validation error: {str(e)}"
                        )
                        raise e

                    if attempt == max_attempts - 1:
                        # Last attempt failed, raise the exception
                        logger.error(
                            f"Async function {func.__name__} failed after {max_attempts} attempts. "
                            f"Last error: {str(e)}"
                        )
                        raise e

                    # Log the retry attempt
                    logger.warning(
                        f"Async function {func.__name__} failed on attempt {attempt + 1}/{max_attempts}. "
                        f"Error: {str(e)}. Retrying in {current_delay} seconds..."
                    )

                    # Call the retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1)

                    # Wait before retrying
                    await asyncio.sleep(current_delay)

                    # Increase delay for next attempt with backoff
                    current_delay = min(current_delay * backoff_factor, max_delay)
                except Exception as e:
                    # Non-retryable exception, raise immediately
                    logger.error(
                        f"Async function {func.__name__} failed with non-retryable error: {str(e)}"
                    )
                    raise e

            # This should never be reached, but just in case
            if last_exception:
                raise last_exception

        # Return the appropriate wrapper based on whether the function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# Convenience decorators with predefined settings
def db_retry(func: Callable = None, **kwargs) -> Callable:
    """Standard database retry decorator with default settings."""
    if func is None:
        return lambda f: with_retry(**kwargs)(f)
    return with_retry(**kwargs)(func)


def quick_retry(func: Callable = None) -> Callable:
    """Quick retry with fewer attempts and shorter delays."""
    return with_retry(max_attempts=2, delay=0.5, backoff_factor=1.5, max_delay=2.0)(
        func
    )


def persistent_retry(func: Callable = None) -> Callable:
    """Persistent retry with more attempts for critical operations."""
    return with_retry(max_attempts=5, delay=2.0, backoff_factor=2.0, max_delay=30.0)(
        func
    )
