import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine
from app.api.v1.router import api_v1_router

logging.basicConfig(
    level=logging.DEBUG if settings.APP_DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("PHENOVISTA API starting up (env=%s)", settings.APP_ENV)
    yield
    logger.info("PHENOVISTA API shutting down")
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="PHENOVISTA API",
        description="Agricultural Plant Breeding Data Analysis Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    if settings.APP_ENV == "development":
        allowed_origins = ["*"]
    else:
        allowed_origins = [
            f"http://{settings.APP_HOST}:{settings.APP_PORT}",
        ]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_v1_router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    async def health_check():
        return {
            "status": "healthy",
            "service": "PHENOVISTA API",
            "environment": settings.APP_ENV,
        }

    return app


app = create_app()
