from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, network, railway_info, timetables
from app.core.config import get_settings
from app.core.database import ensure_database_initialized


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_database_initialized()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Railway Timetable Planning & Analysis Platform for study and planning exercises. "
            "All conflict checks are planning checks only based on user-entered assumptions."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    def health_check():
        return {
            "status": "ok",
            "environment": settings.ENVIRONMENT,
            "disclaimer": settings.PLANNING_DISCLAIMER,
        }

    app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
    app.include_router(network.router, prefix=settings.API_V1_PREFIX)
    app.include_router(timetables.router, prefix=settings.API_V1_PREFIX)
    app.include_router(railway_info.router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
