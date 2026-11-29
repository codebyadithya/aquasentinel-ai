from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.database.readiness import DatabaseNotReady, check_database_readiness

router = APIRouter()


@router.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"application": settings.app_name, "status": "healthy"}


@router.get("/ready", tags=["health"])
def readiness() -> dict[str, str]:
    try:
        postgis_version = check_database_readiness()
    except DatabaseNotReady as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "application": settings.app_name,
                "status": "unavailable",
                "dependency": "postgresql_postgis",
            },
        ) from exc
    return {
        "application": settings.app_name,
        "status": "ready",
        "database": "postgresql",
        "postgis": postgis_version,
    }
