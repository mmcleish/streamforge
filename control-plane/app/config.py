from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_SECRET_KEY: str = "changeme_in_production"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://streamforge:changeme@localhost:5432/streamforge"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # SRT Configuration
    SRT_BASE_PORT: int = 9000
    SRT_HOST: str = "0.0.0.0"
    
    # Storage Paths
    STREAM_OUTPUT_PATH: str = "/mnt/streams"
    MEZZANINE_OUTPUT_PATH: str = "/mnt/mezzanine"
    
    # Worker Limits
    MAX_INGEST_WORKERS: int = 50
    MAX_ENCODING_WORKERS: int = 100
    
    # DRM - Widevine Test Configuration
    WIDEVINE_KEY_SERVER: str = "https://license.uat.widevine.com/cenc/getcontentkey/widevine_test"
    WIDEVINE_CONTENT_ID: str = "7465737420636f6e74656e74206964"
    WIDEVINE_SIGNER: str = "widevine_test"
    WIDEVINE_AES_KEY: str = "1ae8ccd0e7985cc0b6203a55855a1034afc252980e970ca90e5202689f947ab9"
    WIDEVINE_AES_IV: str = "d58ce954203b7c9a9a9d467f59839249"
    
    # DRM - PlayReady Test Configuration
    PLAYREADY_TEST_SERVER: str = "https://test.playready.microsoft.com/service/rightsmanager.asmx"
    PLAYREADY_CONTENT_KEY: str = "Yle9uN/z4fA9IC2BXCcVIg=="
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
