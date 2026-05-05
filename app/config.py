"""应用配置。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "FreightFlow ERP"
    DEBUG: bool = True

    # CORS (comma-separated origins, empty = allow all for dev)
    ALLOWED_ORIGINS: str = ""

    # Database (use sqlite:///:memory: for tests via env var)
    DATABASE_URL: str = "sqlite:///./freightflow.db"
    
    # JWT
    SECRET_KEY: str = "dev-secret-key-change-me-in-production-xyz123"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours
    
    # Currency
    DEFAULT_CURRENCY: str = "CNY"
    SUPPORTED_CURRENCIES: list = ["CNY", "USD", "EUR", "JPY", "GBP", "HKD", "SGD"]
    
    # Business
    DEFAULT_TAX_RATE: float = 0.06  # 6% VAT
    
    class Config:
        env_file = ".env"


settings = Settings()
