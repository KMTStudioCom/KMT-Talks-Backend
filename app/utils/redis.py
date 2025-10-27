import redis
from hashlib import sha256
import json
from app.utils.config import config

from app.utils.logger import logger
from app.utils import errors as general_errors

# Define prefix constants to make the code more maintainable
BLACKLIST_PREFIX = "blacklisted:"
PORTFOLIO_PREFIX = "portfolio:"

redis_instance = redis.Redis(
    host=config.REDIS_HOST,
    port=config.REDIS_PORT,
    password=config.REDIS_PASSWORD,
    ssl=config.REDIS_SSL,
)

redis_logger = logger.getChild("redis")


def add_blacklist_token(token: str) -> bool:
    """Add JWT token to the blacklist"""
    token = sha256(token.encode()).hexdigest()

    try:
        redis_instance.set(
            f"{BLACKLIST_PREFIX}{token}", "true", ex=config.JWT_EXPIRE_MINUTES * 60
        )
        return True
    except Exception as e:
        redis_logger.error(f"Error adding token to blacklist: {e}")
        raise general_errors.RedisError


def is_token_blacklisted(token: str) -> bool:
    """Check if JWT token is in the blacklist"""
    token = sha256(token.encode()).hexdigest()

    try:
        return redis_instance.exists(f"{BLACKLIST_PREFIX}{token}") == 1
    except Exception as e:
        redis_logger.error(f"Error checking token in blacklist: {e}")
        raise general_errors.RedisError


def add_portfolio_cache(uid: str, data: dict) -> bool:
    """Add user portfolio data to the cache"""
    try:
        redis_instance.set(
            f"{PORTFOLIO_PREFIX}{uid}",
            json.dumps(data),
            ex=config.REDIS_CACHE_EXPIRE_MINUTES * 60,
        )
        return True
    except Exception as e:
        redis_logger.error(f"Error adding portfolio cache for user {uid}: {e}")
        raise general_errors.RedisError


def get_portfolio_cache(uid: str) -> dict | None:
    """Get user portfolio cache data, return None if it doesn't exist"""
    try:
        data = redis_instance.get(f"{PORTFOLIO_PREFIX}{uid}")
        if data is None:
            return None
        return json.loads(data)
    except json.JSONDecodeError as e:
        redis_logger.error(f"Error decoding portfolio cache for user {uid}: {e}")
        return None
    except Exception as e:
        redis_logger.error(f"Error getting portfolio cache for user {uid}: {e}")
        raise general_errors.RedisError


def delete_portfolio_cache(uid: str) -> bool:
    """Delete user portfolio cache data"""
    try:
        redis_instance.delete(f"{PORTFOLIO_PREFIX}{uid}")
        return True
    except Exception as e:
        redis_logger.error(f"Error deleting portfolio cache for user {uid}: {e}")
        raise general_errors.RedisError


def flush_all_cache() -> bool:
    """Clear all cache data, use only in development or testing environments"""
    try:
        redis_instance.flushall()
        return True
    except Exception as e:
        redis_logger.error(f"Error flushing all cache: {e}")
        raise general_errors.RedisError
