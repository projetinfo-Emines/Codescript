"""FastAPI entrypoint for EMINES / UM6P Attendance & Training Management System."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import agent_vision, auth, pointages, security


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version="2.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^(capacitor://localhost|ionic://localhost|http://localhost(:\d+)?|http://127\.0\.0\.1(:\d+)?|http://192\.168\.\d+\.\d+(:\d+)?|http://10\.\d+\.\d+\.\d+(:\d+)?)$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router, prefix=settings.API_V1_STR)
    app.include_router(security.router, prefix=settings.API_V1_STR)
    app.include_router(pointages.router, prefix=settings.API_V1_STR)
    app.include_router(agent_vision.router, prefix=settings.API_V1_STR)

    return app


app = create_app()
