from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    app_name: str = "AquaSentinel AI"
    app_env: str = "development"
    database_url: SecretStr | None = None
    admin_api_token: SecretStr | None = None
    telemetry_ws_dev_token: SecretStr | None = None
    web_origin: str = "http://127.0.0.1:5173"
    device_online_seconds: int = 15
    device_stale_seconds: int = 60
    max_request_bytes: int = 16_384
    max_geojson_bytes: int = 2_097_152
    session_cookie_name: str = "aquasentinel_session"
    csrf_cookie_name: str = "aquasentinel_csrf"
    session_duration_hours: int = 12
    session_cookie_secure: bool = False
    copernicus_stac_base_url: str = "https://stac.dataspace.copernicus.eu/v1/"
    copernicus_request_timeout_seconds: float = 15.0
    copernicus_cache_ttl_seconds: int = 900
    copernicus_search_max_results: int = 100
    copernicus_max_aoi_area_km2: float = 250_000.0
    cdse_username: SecretStr | None = None
    cdse_password: SecretStr | None = None
    cdse_identity_url: str = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
    cdse_odata_catalogue_url: str = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    cdse_odata_download_url: str = "https://download.dataspace.copernicus.eu/odata/v1/Products"
    aquasentinel_storage_root: str = "./var/aquasentinel"
    aquasentinel_max_download_bytes: int = 20_000_000_000
    aquasentinel_max_upload_bytes: int = 5_000_000_000
    aquasentinel_max_processing_area_km2: float = 500.0
    aquasentinel_raster_retention_days: int = 365
    processing_worker_lease_seconds: int = 120
    processing_worker_poll_seconds: float = 3.0
    processing_worker_id: str = "local-raster-worker"
    snap_gpt_path: str | None = None
    snap_dem_name: str = "Copernicus 90m Global DEM"
    chirps_base_url: str = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/"
    ai_provider: str = "none"
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-5-mini"
    ai_request_timeout_seconds: float = 20.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        parsed = make_url(value.get_secret_value())
        if parsed.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use the postgresql+psycopg driver")
        return value

    @field_validator(
        "device_online_seconds", "device_stale_seconds", "max_request_bytes", "max_geojson_bytes", "session_duration_hours"
    )
    @classmethod
    def validate_positive_limits(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("configured thresholds and limits must be positive")
        return value

    @property
    def secure_session_cookies(self) -> bool:
        return self.session_cookie_secure or self.app_env.lower() == "production"

    @field_validator("device_stale_seconds")
    @classmethod
    def stale_after_online(cls, value: int, info):
        online = info.data.get("device_online_seconds", 15)
        if value <= online:
            raise ValueError("DEVICE_STALE_SECONDS must exceed DEVICE_ONLINE_SECONDS")
        return value

    @field_validator("admin_api_token", "telemetry_ws_dev_token")
    @classmethod
    def validate_development_credentials(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and value.get_secret_value() and len(value.get_secret_value()) < 32:
            raise ValueError("configured admin and WebSocket credentials must contain at least 32 characters")
        return value

    @field_validator("copernicus_stac_base_url")
    @classmethod
    def validate_copernicus_stac_url(cls, value: str) -> str:
        from urllib.parse import urlparse

        parsed = urlparse(value)
        if parsed.scheme != "https" or parsed.hostname not in {
            "stac.dataspace.copernicus.eu",
            "stac.opensearch.dataspace.copernicus.eu",
        } or parsed.port not in (None, 443) or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path.rstrip("/") != "/v1":
            raise ValueError("Copernicus STAC URL must use HTTPS and an approved CDSE host")
        return value.rstrip("/") + "/"

    @field_validator(
        "copernicus_request_timeout_seconds",
        "copernicus_cache_ttl_seconds",
        "copernicus_search_max_results",
        "copernicus_max_aoi_area_km2",
    )
    @classmethod
    def validate_copernicus_limits(cls, value):
        if value <= 0:
            raise ValueError("Copernicus configuration limits must be positive")
        return value

    @field_validator("cdse_identity_url", "cdse_odata_catalogue_url", "cdse_odata_download_url", "chirps_base_url")
    @classmethod
    def validate_external_service_urls(cls, value: str) -> str:
        from urllib.parse import urlparse

        parsed = urlparse(value)
        allowed = {
            "identity.dataspace.copernicus.eu",
            "catalogue.dataspace.copernicus.eu",
            "download.dataspace.copernicus.eu",
            "data.chc.ucsb.edu",
        }
        if parsed.scheme != "https" or parsed.hostname not in allowed or parsed.username or parsed.password:
            raise ValueError("External data service URL must use HTTPS and an approved provider host")
        return value

    @field_validator(
        "aquasentinel_max_download_bytes",
        "aquasentinel_max_upload_bytes",
        "aquasentinel_raster_retention_days",
        "processing_worker_lease_seconds",
        "processing_worker_poll_seconds",
        "aquasentinel_max_processing_area_km2",
    )
    @classmethod
    def validate_processing_limits(cls, value):
        if value <= 0:
            raise ValueError("Processing configuration limits must be positive")
        return value

    @field_validator("ai_provider")
    @classmethod
    def validate_ai_provider(cls, value: str) -> str:
        value = value.lower()
        if value not in {"none", "openai"}:
            raise ValueError("AI_PROVIDER must be none or openai")
        return value


settings = Settings()
