from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.devices import router as devices_router
from app.api.geospatial import router as geospatial_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.health import router as health_router
from app.api.system import router as system_router
from app.api.readings import router as readings_router
from app.api.stations import router as stations_router
from app.api.satellite import router as satellite_router
from app.api.telemetry import router as telemetry_router
from app.api.processing import router as processing_router
from app.api.environmental_intelligence import router as environmental_intelligence_router
from app.core.config import settings
from app.middleware import RequestSizeLimitMiddleware

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    RequestSizeLimitMiddleware,
    max_bytes=settings.max_request_bytes,
    max_geojson_bytes=settings.max_geojson_bytes,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(devices_router)
app.include_router(stations_router)
app.include_router(readings_router)
app.include_router(telemetry_router)
app.include_router(geospatial_router)
app.include_router(satellite_router)
app.include_router(processing_router)
app.include_router(environmental_intelligence_router)
app.include_router(system_router)
