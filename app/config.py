"""应用配置。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "FreightFlow ERP"
    DEBUG: bool = True

    # CORS (comma-separated origins; defaults to localhost for dev safety)
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # Database (use sqlite:///:memory: for tests via env var)
    DATABASE_URL: str = "sqlite:///./freightflow.db"
    
    # JWT — must be set via environment variable in production
    SECRET_KEY: str = "dev-secret-key-change-me-in-production-xyz123"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours
    
    # Currency
    DEFAULT_CURRENCY: str = "CNY"
    SUPPORTED_CURRENCIES: list = ["CNY", "USD", "EUR", "JPY", "GBP", "HKD", "SGD"]
    
    # Business
    DEFAULT_TAX_RATE: float = 0.06  # 6% VAT
    
    model_config = {
        'env_file': '.env',
    }

    @property
    def is_production(self) -> bool:
        return not self.DEBUG


settings = Settings()

# Warn if using default dev key in production
if settings.is_production and settings.SECRET_KEY == "dev-secret-key-change-me-in-production-xyz123":
    import warnings
    warnings.warn(
        "WARNING: Using default SECRET_KEY in production! "
        "Set SECRET_KEY environment variable. "
        "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(32))\"",
        RuntimeWarning,
    )
if len(settings.SECRET_KEY) < 32:
    import warnings
    warnings.warn(f"SECRET_KEY is only {len(settings.SECRET_KEY)} chars, recommend at least 32.", RuntimeWarning)
