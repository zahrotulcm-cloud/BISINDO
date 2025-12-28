"""
Secure Configuration Module for Production
================================================
This module handles secure configuration loading with:
- Environment-specific settings
- Secrets management
- Configuration validation
- Security best practices
"""

from pydantic_settings import BaseSettings
from pydantic import Field, validator
from pathlib import Path
from typing import Optional, List
import os
import logging

logger = logging.getLogger(__name__)


class SecuritySettings(BaseSettings):
    """Security-specific settings"""
    
    # Debug mode - ALWAYS False in production
    debug: bool = Field(default=False, description="Debug mode - MUST be False in production")
    
    # CORS Configuration
    cors_allow_origins: List[str] = Field(
        default=["https://yourdomain.com"],
        description="Allowed origins for CORS - MUST be specific domains"
    )
    force_https: bool = Field(default=True, description="Force HTTPS redirect")
    ssl_redirect: bool = Field(default=True, description="Redirect HTTP to HTTPS")
    
    # Security Headers
    hsts_max_age: int = Field(default=31536000, description="HSTS max age in seconds (1 year)")
    x_frame_options: str = Field(default="DENY", description="X-Frame-Options header")
    x_content_type_options: str = Field(default="nosniff", description="X-Content-Type-Options")
    x_xss_protection: str = Field(default="1; mode=block", description="X-XSS-Protection")
    
    # JWT Configuration
    jwt_secret_key: str = Field(
        default="change-me-in-production",
        description="JWT secret key - MUST be changed and kept secure"
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expiration_hours: int = Field(default=24, description="JWT token expiration in hours")
    
    # API Keys
    admin_api_key: str = Field(
        default="change-me-in-production",
        description="Admin API key for bypass rate limiting"
    )
    
    @validator('debug')
    def validate_debug_mode(cls, v):
        """Ensure debug is False in production"""
        if v and os.getenv('ENVIRONMENT') == 'production':
            raise ValueError("DEBUG must be False in production environment")
        return v
    
    @validator('cors_allow_origins')
    def validate_cors_origins(cls, v):
        """Ensure CORS origins are not wildcards"""
        if not v or v == ["*"]:
            raise ValueError("CORS origins must be specific domains, not '*'")
        for origin in v:
            if not origin.startswith(('http://', 'https://')):
                raise ValueError(f"Invalid CORS origin format: {origin}")
        return v
    
    @validator('jwt_secret_key')
    def validate_jwt_secret(cls, v):
        """Ensure JWT secret is strong"""
        if v == "change-me-in-production" and os.getenv('ENVIRONMENT') == 'production':
            raise ValueError("JWT_SECRET_KEY must be changed in production")
        if len(v) < 32 and os.getenv('ENVIRONMENT') == 'production':
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class DatabaseSettings(BaseSettings):
    """Database configuration with security"""
    
    database_url: str = Field(
        default="sqlite:///./bisindo.db",
        description="Database connection URL"
    )
    database_pool_size: int = Field(default=20, description="Connection pool size")
    database_max_overflow: int = Field(default=10, description="Max overflow connections")
    database_pool_recycle: int = Field(default=3600, description="Recycle connections after N seconds")
    database_pool_pre_ping: bool = Field(default=True, description="Test connection before use")
    
    @validator('database_url')
    def validate_database_url(cls, v):
        """Validate database URL format"""
        if not v:
            raise ValueError("DATABASE_URL is required")
        
        # Ensure not using default SQLite in production
        if os.getenv('ENVIRONMENT') == 'production':
            if 'sqlite' in v and 'bisindo.db' in v:
                logger.warning("⚠️ Using SQLite in production - consider MySQL/PostgreSQL")
            if '@' not in v and 'mysql' in v:
                raise ValueError("Database URL must not contain passwords - use environment variables")
        
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class RateLimitSettings(BaseSettings):
    """Rate limiting configuration"""
    
    rate_limit_default: int = Field(default=10, description="Default rate limit per minute")
    rate_limit_free: int = Field(default=10, description="Free tier rate limit per minute")
    rate_limit_standard: int = Field(default=30, description="Standard tier rate limit")
    rate_limit_premium: int = Field(default=100, description="Premium tier rate limit")
    database_write_limit: int = Field(default=50, description="Database writes per hour")
    
    @validator('rate_limit_default', 'rate_limit_free', 'rate_limit_standard', 'rate_limit_premium')
    def validate_rate_limits(cls, v):
        """Ensure rate limits are reasonable"""
        if v < 1:
            raise ValueError("Rate limits must be >= 1")
        if os.getenv('ENVIRONMENT') == 'production' and v > 1000:
            logger.warning(f"⚠️ Rate limit {v} seems very high for production")
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class LoggingSettings(BaseSettings):
    """Logging configuration"""
    
    log_level: str = Field(default="INFO", description="Logging level")
    log_dir: Path = Field(default=Path("logs"), description="Log directory")
    log_file: str = Field(default="bisindo_api.log", description="Log filename")
    log_max_bytes: int = Field(default=10*1024*1024, description="Max log file size (bytes)")
    log_backup_count: int = Field(default=5, description="Number of backup log files")
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Ensure valid log level"""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        
        # Ensure DEBUG is not used in production
        if v == 'DEBUG' and os.getenv('ENVIRONMENT') == 'production':
            logger.warning("⚠️ DEBUG log level in production - consider INFO or WARNING")
        
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class ModelSettings(BaseSettings):
    """ML Model configuration"""
    
    artifacts_dir: Path = Field(default=Path("artifacts"), description="Artifacts directory")
    model_path: Path = Field(default=Path("artifacts/mlp_model.onnx"), description="ONNX model path")
    scaler_path: Path = Field(default=Path("artifacts/scaler.pkl"), description="Scaler pickle path")
    label_map_path: Path = Field(default=Path("artifacts/label_map.json"), description="Label map path")
    model_cache_enabled: bool = Field(default=True, description="Enable model caching")
    model_cache_ttl: int = Field(default=3600, description="Model cache TTL in seconds")
    
    @validator('model_path', 'scaler_path', 'label_map_path')
    def validate_artifact_paths(cls, v):
        """Ensure artifact files exist"""
        if not v.exists() and os.getenv('ENVIRONMENT') == 'production':
            logger.warning(f"⚠️ Artifact not found: {v}")
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class ComplianceSettings(BaseSettings):
    """GDPR and compliance settings"""
    
    gdpr_enabled: bool = Field(default=True, description="Enable GDPR compliance")
    data_retention_days: int = Field(default=90, description="Data retention period (days)")
    enable_data_export: bool = Field(default=True, description="Allow user data export")
    enable_data_delete: bool = Field(default=True, description="Allow user data deletion")
    privacy_policy_url: Optional[str] = Field(default=None, description="Privacy policy URL")
    terms_url: Optional[str] = Field(default=None, description="Terms of service URL")
    
    @validator('data_retention_days')
    def validate_retention(cls, v):
        """Ensure reasonable retention period"""
        if v < 1:
            raise ValueError("Data retention must be >= 1 day")
        if v > 2555:  # ~7 years
            logger.warning(f"⚠️ Long data retention period: {v} days")
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


class Settings(BaseSettings):
    """Main settings class combining all configurations"""
    
    # Environment
    environment: str = Field(default="development", description="Environment: development, staging, production")
    app_name: str = Field(default="BISINDO API", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    
    # Server
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    workers: int = Field(default=1, description="Number of workers")
    
    # Sub-configurations
    security: SecuritySettings = SecuritySettings()
    database: DatabaseSettings = DatabaseSettings()
    rate_limit: RateLimitSettings = RateLimitSettings()
    logging: LoggingSettings = LoggingSettings()
    model: ModelSettings = ModelSettings()
    compliance: ComplianceSettings = ComplianceSettings()
    
    def __init__(self, **data):
        super().__init__(**data)
        self._validate_environment()
    
    def _validate_environment(self):
        """Validate environment-specific settings"""
        if self.environment == 'production':
            # Check critical settings
            if self.security.debug:
                raise ValueError("DEBUG must be False in production")
            
            if '*' in str(self.security.cors_allow_origins):
                raise ValueError("CORS wildcard not allowed in production")
            
            if self.security.jwt_secret_key == "change-me-in-production":
                raise ValueError("JWT_SECRET_KEY not configured for production")
            
            logger.info("✅ Production environment validated successfully")
        
        logger.info(f"🚀 Configuration loaded: {self.environment}")
    
    class Config:
        env_file = ".env.production"
        case_sensitive = False


# Singleton instance
settings = Settings()

# Export useful functions
def get_settings() -> Settings:
    """Get settings instance"""
    return settings


def validate_settings() -> bool:
    """Validate all settings are correct"""
    try:
        settings._validate_environment()
        logger.info("✅ All settings validated")
        return True
    except Exception as e:
        logger.error(f"❌ Settings validation failed: {e}")
        return False


def print_settings_summary():
    """Print configuration summary (without sensitive values)"""
    logger.info("=" * 60)
    logger.info("CONFIGURATION SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Debug Mode: {settings.security.debug}")
    logger.info(f"Database: {settings.database.database_url[:50]}...")
    logger.info(f"CORS Origins: {', '.join(settings.security.cors_allow_origins)}")
    logger.info(f"Rate Limit (Default): {settings.rate_limit.rate_limit_default}/min")
    logger.info(f"Log Level: {settings.logging.log_level}")
    logger.info("=" * 60)
