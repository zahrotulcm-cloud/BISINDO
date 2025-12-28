"""
Authentication & Authorization Module
================================================
JWT token-based authentication and API key validation
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthCredentials, APIKeyHeader
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import logging
from app.secure_config import settings

logger = logging.getLogger(__name__)

security = HTTPBearer()
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class TokenPayload:
    """JWT token payload"""
    def __init__(self, user_id: str, tier: str = "free", scope: str = "predict"):
        self.user_id = user_id
        self.tier = tier  # free, standard, premium
        self.scope = scope  # predict, admin
        self.iat = datetime.utcnow()
        self.exp = self.iat + timedelta(hours=settings.security.jwt_expiration_hours)


def create_access_token(user_id: str, tier: str = "free") -> str:
    """Create JWT access token"""
    payload = TokenPayload(user_id=user_id, tier=tier)
    
    to_encode = {
        "user_id": payload.user_id,
        "tier": payload.tier,
        "scope": payload.scope,
        "iat": int(payload.iat.timestamp()),
        "exp": int(payload.exp.timestamp()),
    }
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.security.jwt_secret_key,
        algorithm=settings.security.jwt_algorithm
    )
    
    logger.info(f"✅ Token created for user: {user_id}")
    return encoded_jwt


def verify_token(token: str) -> Dict[str, Any]:
    """Verify and decode JWT token"""
    try:
        payload = jwt.decode(
            token,
            settings.security.jwt_secret_key,
            algorithms=[settings.security.jwt_algorithm]
        )
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except JWTError as e:
        logger.warning(f"⚠️ Invalid token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(credentials: HTTPAuthCredentials = Depends(security)) -> Dict[str, Any]:
    """Dependency to get current authenticated user"""
    token = credentials.credentials
    return verify_token(token)


async def get_current_user_optional(credentials: Optional[HTTPAuthCredentials] = Depends(security)) -> Optional[Dict[str, Any]]:
    """Optional authentication - returns None if no token provided"""
    if not credentials:
        return None
    token = credentials.credentials
    try:
        return verify_token(token)
    except HTTPException:
        return None


def validate_api_key(api_key: Optional[str] = Depends(api_key_header)) -> Optional[str]:
    """Validate API key from header"""
    if not api_key:
        return None
    
    # Check admin API key
    if api_key == settings.security.admin_api_key:
        logger.info("✅ Admin API key used")
        return "admin"
    
    # Check configured API keys (format: key1:tier1,key2:tier2)
    api_keys_env = os.getenv("API_KEYS", "")
    if api_keys_env:
        for key_tier in api_keys_env.split(","):
            if ":" in key_tier:
                stored_key, tier = key_tier.split(":")
                if api_key == stored_key:
                    logger.info(f"✅ API key validated for tier: {tier}")
                    return tier
    
    logger.warning(f"⚠️ Invalid API key attempt")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key"
    )


class RateLimitData:
    """Rate limit info for user"""
    def __init__(self, tier: str = "free"):
        self.tier = tier
        
        if tier == "admin":
            self.limit = 10000  # Unlimited
        elif tier == "premium":
            self.limit = settings.rate_limit.rate_limit_premium
        elif tier == "standard":
            self.limit = settings.rate_limit.rate_limit_standard
        else:  # free
            self.limit = settings.rate_limit.rate_limit_free


def get_user_tier(
    token_payload: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    api_key_tier: Optional[str] = Depends(validate_api_key)
) -> str:
    """Get user tier for rate limiting"""
    if api_key_tier:
        return api_key_tier
    
    if token_payload:
        return token_payload.get("tier", "free")
    
    return "free"


# Additional imports for API key validation
import os
