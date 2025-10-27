"""
Database operation wrappers with automatic retry functionality.
"""

from typing import Any, Dict, List, Optional, Union
from postgrest import APIResponse
from postgrest.exceptions import APIError
from supabase.client import Client

from app.utils.retry import db_retry, persistent_retry
from app.utils.logger import logger
from app.utils.errors import InvalidUUIDError

db_logger = logger.getChild("database")


def _handle_api_error(e: APIError, table_name: str = None) -> None:
    """Handle APIError and convert UUID validation errors to InvalidUUIDError."""
    error_dict = dict(e) if hasattr(e, "__iter__") else {}

    # Check if it's a UUID validation error
    if error_dict.get(
        "code"
    ) == "22P02" and "invalid input syntax for type uuid" in str(
        error_dict.get("message", "")
    ):
        db_logger.error(f"UUID validation error for table {table_name}: {str(e)}")
        raise InvalidUUIDError

    # Re-raise the original error for other cases
    raise e


class RetryableQueryBuilder:
    """Wrapper for Supabase query builder with automatic retry on execute."""

    def __init__(self, query_builder, table_name: str):
        self._query_builder = query_builder
        self._table_name = table_name

    @db_retry
    def execute(self) -> APIResponse:
        """Execute the query with retry."""
        try:
            return self._query_builder.execute()
        except APIError as e:
            _handle_api_error(e, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Query execution failed for table {self._table_name}: {str(e)}"
            )
            raise

    # Delegate all other methods to the original query builder
    def __getattr__(self, name):
        """Delegate method calls to the original query builder, returning a new RetryableQueryBuilder."""
        attr = getattr(self._query_builder, name)
        if callable(attr):

            def wrapped_method(*args, **kwargs):
                result = attr(*args, **kwargs)
                # If the result is another query builder, wrap it
                if hasattr(result, "execute"):
                    return RetryableQueryBuilder(result, self._table_name)
                return result

            return wrapped_method
        return attr


class RetryableTable:
    """Wrapper for Supabase table operations with automatic retry."""

    def __init__(self, table, table_name: str):
        self._table = table
        self._table_name = table_name

    def select(self, *args, **kwargs) -> RetryableQueryBuilder:
        """Select operation - returns a retryable query builder."""
        try:
            query_builder = self._table.select(*args, **kwargs)
            return RetryableQueryBuilder(query_builder, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Select operation failed for table {self._table_name}: {str(e)}"
            )
            raise

    def insert(self, data: Union[Dict, List[Dict]], **kwargs) -> RetryableQueryBuilder:
        """Insert operation - returns a retryable query builder."""
        try:
            query_builder = self._table.insert(data, **kwargs)
            return RetryableQueryBuilder(query_builder, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Insert operation failed for table {self._table_name}: {str(e)}"
            )
            raise

    def update(self, data: Dict, **kwargs) -> RetryableQueryBuilder:
        """Update operation - returns a retryable query builder."""
        try:
            query_builder = self._table.update(data, **kwargs)
            return RetryableQueryBuilder(query_builder, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Update operation failed for table {self._table_name}: {str(e)}"
            )
            raise

    def delete(self, **kwargs) -> RetryableQueryBuilder:
        """Delete operation - returns a retryable query builder."""
        try:
            query_builder = self._table.delete(**kwargs)
            return RetryableQueryBuilder(query_builder, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Delete operation failed for table {self._table_name}: {str(e)}"
            )
            raise

    def upsert(self, data: Union[Dict, List[Dict]], **kwargs) -> RetryableQueryBuilder:
        """Upsert operation - returns a retryable query builder."""
        try:
            query_builder = self._table.upsert(data, **kwargs)
            return RetryableQueryBuilder(query_builder, self._table_name)
        except Exception as e:
            db_logger.error(
                f"Upsert operation failed for table {self._table_name}: {str(e)}"
            )
            raise

    # Delegate other methods to the original table
    def __getattr__(self, name):
        """Delegate any other method calls to the original table object."""
        attr = getattr(self._table, name)
        if callable(attr):

            def wrapped_method(*args, **kwargs):
                try:
                    result = attr(*args, **kwargs)
                    # If the result has an execute method, wrap it with retry
                    if hasattr(result, "execute"):
                        return RetryableQueryBuilder(result, self._table_name)
                    return result
                except Exception as e:
                    db_logger.error(
                        f"Operation {name} failed for table {self._table_name}: {str(e)}"
                    )
                    raise

            return wrapped_method
        return attr


class RetryableAuth:
    """Wrapper for Supabase auth operations with automatic retry."""

    def __init__(self, auth):
        self._auth = auth

    @db_retry
    def sign_up(self, credentials: Dict) -> Any:
        """Sign up operation with retry."""
        try:
            return self._auth.sign_up(credentials)
        except Exception as e:
            db_logger.error(f"Sign up operation failed: {str(e)}")
            raise

    @db_retry
    def sign_in_with_password(self, credentials: Dict) -> Any:
        """Sign in operation with retry."""
        try:
            return self._auth.sign_in_with_password(credentials)
        except Exception as e:
            db_logger.error(f"Sign in operation failed: {str(e)}")
            raise

    @db_retry
    def refresh_token(self, refresh_token: str) -> Any:
        """Refresh token operation with retry."""
        try:
            return self._auth.refresh_token(refresh_token)
        except Exception as e:
            db_logger.error(f"Refresh token operation failed: {str(e)}")
            raise

    @db_retry
    def get_user(self, jwt: str) -> Any:
        """Get user operation with retry."""
        try:
            return self._auth.get_user(jwt)
        except Exception as e:
            db_logger.error(f"Get user operation failed: {str(e)}")
            raise

    # Delegate other methods to the original auth
    def __getattr__(self, name):
        """Delegate any other method calls to the original auth object."""
        attr = getattr(self._auth, name)
        if callable(attr):

            @db_retry
            def wrapped_method(*args, **kwargs):
                try:
                    return attr(*args, **kwargs)
                except Exception as e:
                    db_logger.error(f"Auth operation {name} failed: {str(e)}")
                    raise

            return wrapped_method
        return attr


class RetryableSupabaseClient:
    """Wrapper for Supabase client with automatic retry for all operations."""

    def __init__(self, client: Client):
        self._client = client
        # Wrap auth with retry functionality
        self.auth = RetryableAuth(client.auth)

    def table(self, table_name: str) -> RetryableTable:
        """Get a table with retry functionality."""
        original_table = self._client.table(table_name)
        return RetryableTable(original_table, table_name)

    @persistent_retry
    def rpc(self, function_name: str, params: Optional[Dict] = None):
        """Remote procedure call with retry. RPC already returns response, no need to execute."""
        try:
            return self._client.rpc(function_name, params)
        except Exception as e:
            db_logger.error(f"RPC call {function_name} failed: {str(e)}")
            raise

    def schema(self, schema_name: str):
        """Get schema - returns a new RetryableSupabaseClient for the schema."""
        schema_client = self._client.schema(schema_name)
        return RetryableSupabaseClient(schema_client)

    # Delegate other methods to the original client
    def __getattr__(self, name):
        """Delegate any other method calls to the original client object."""
        return getattr(self._client, name)


def create_retryable_client(client: Client) -> RetryableSupabaseClient:
    """Create a retryable wrapper around a Supabase client."""
    return RetryableSupabaseClient(client)
