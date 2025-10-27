import hmac
import hashlib
import json
from urllib.parse import quote, unquote
from typing import Dict, Any, Tuple
from app.utils.config import config
from app.utils.logger import logger

og_token_logger = logger.getChild("og_token")

# Default secret key for development (should be overridden in production)
DEFAULT_OG_SECRET = "default_og_secret"


def get_og_secret_key() -> str:
    """
    Get the OG secret key from environment or use default.

    Returns:
        The secret key for OG token generation
    """
    # Try to get from config, fallback to default
    secret_key = getattr(config, "OG_SECRET_KEY", None) or DEFAULT_OG_SECRET

    if secret_key == DEFAULT_OG_SECRET:
        og_token_logger.warning(
            "Using default OG secret key. Set OG_SECRET_KEY in production!"
        )

    return secret_key


def generate_og_token(
    course_data: Dict[str, Any], secret_key: str = None
) -> Tuple[str, str]:
    """
    Generate OG token for course data using HMAC-SHA256.

    Args:
        course_data: Dictionary containing course data with keys: title, subtitle, description
        secret_key: Optional secret key. If not provided, uses config or default

    Returns:
        Tuple of (data_string, token) where:
        - data_string: URL-encoded JSON string of course data
        - token: HMAC-SHA256 hex signature

    Raises:
        ValueError: If required fields are missing from course_data
    """
    if secret_key is None:
        secret_key = get_og_secret_key()

    # Validate required fields
    required_fields = ["title", "subtitle", "description"]
    for field in required_fields:
        if field not in course_data:
            raise ValueError(f"Missing required field: {field}")

    try:
        # 1. Serialize and encode data
        json_string = json.dumps(course_data, ensure_ascii=False)
        data_string = quote(json_string)

        # 2. Generate HMAC-SHA256 signature
        # Use the original JSON string (before URL encoding) for signing
        signature = hmac.new(
            secret_key.encode("utf-8"), json_string.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        og_token_logger.debug(
            f"Generated OG token for course: {course_data.get('title', 'Unknown')}"
        )

        return data_string, signature

    except Exception as e:
        og_token_logger.error(f"Failed to generate OG token: {e}")
        raise


def verify_og_token(
    data_string: str, token: str, secret_key: str = None
) -> Dict[str, Any]:
    """
    Verify OG token and return course data.

    Args:
        data_string: URL-encoded JSON string of course data
        token: HMAC-SHA256 hex signature to verify
        secret_key: Optional secret key. If not provided, uses config or default

    Returns:
        Dictionary containing the verified course data

    Raises:
        ValueError: If token verification fails or data is invalid
    """
    if secret_key is None:
        secret_key = get_og_secret_key()

    try:
        # 1. Decode the data string
        json_string = unquote(data_string)
        course_data = json.loads(json_string)

        # 2. Validate required fields
        required_fields = ["title", "subtitle", "description"]
        for field in required_fields:
            if field not in course_data:
                raise ValueError(f"Missing required field: {field}")

        # 3. Generate expected signature
        expected_signature = hmac.new(
            secret_key.encode("utf-8"), json_string.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        # 4. Verify signature using constant-time comparison
        if not hmac.compare_digest(token, expected_signature):
            raise ValueError("Invalid token signature")

        og_token_logger.debug(
            f"Successfully verified OG token for course: {course_data.get('title', 'Unknown')}"
        )

        return course_data

    except json.JSONDecodeError as e:
        og_token_logger.error(f"Invalid JSON in OG data: {e}")
        raise ValueError("Invalid data format")
    except Exception as e:
        og_token_logger.error(f"Failed to verify OG token: {e}")
        raise


def generate_og_url(course_data: Dict[str, Any], frontend_url: str = None) -> str:
    """
    Generate a complete OG URL with data and token parameters.

    Args:
        course_data: Dictionary containing course data
        frontend_url: Optional frontend URL. If not provided, uses config

    Returns:
        Complete OG URL with data and token parameters
    """
    if frontend_url is None:
        frontend_url = config.FRONTEND_URL

    # Generate token
    data_string, token = generate_og_token(course_data)

    # Construct URL
    og_url = f"{frontend_url}/og?data={data_string}&token={token}"

    og_token_logger.info(
        f"Generated OG URL for course: {course_data.get('title', 'Unknown')}"
    )

    return og_url
