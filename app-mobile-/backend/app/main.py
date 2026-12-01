import os
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings
from app.database import get_db, engine, Base
from app.routers import auth, formations, participants, pointages, vision_ocr

# Create tables if not existing
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="UM6P - EMINES Attendance & Training Management API",
    description="Production-grade API for Training & Attendance Management with Role-Based Access Control & AI Vision OCR",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration to allow Android devices, emulators, Flutter, and web previews
cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
if not cors_origins or "*" in cors_origins:
    cors_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(formations.router, prefix=settings.API_V1_STR)
app.include_router(participants.router, prefix=settings.API_V1_STR)
app.include_router(pointages.router, prefix=settings.API_V1_STR)
app.include_router(vision_ocr.router, prefix=settings.API_V1_STR)

@app.get(f"{settings.API_V1_STR}/config")
def get_public_config():
    return {
        "project_name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "api_prefix": settings.API_V1_STR,
        "gemini_ocr_active": bool(settings.GEMINI_API_KEY),
        "ocr_model": settings.GEMINI_MODEL,
        "host": settings.API_HOST,
        "port": settings.API_PORT
    }

@app.get("/download/app-debug.apk")
def download_apk():
    apk_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "mobile_flutter", "build", "app", "outputs", "flutter-apk", "app-debug.apk"))
    if os.path.exists(apk_path):
        return FileResponse(
            apk_path,
            media_type="application/vnd.android.package-archive",
            filename="UM6P-Attendance.apk"
        )
    return {"error": "APK file not found"}

# Mount frontend static directory
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/app.css")
def get_app_css():
    css_path = os.path.join(frontend_dir, "app.css")
    if os.path.exists(css_path):
        return FileResponse(css_path, media_type="text/css")
    return {"error": "Not found"}

@app.get("/app.js")
def get_app_js():
    js_path = os.path.join(frontend_dir, "app.js")
    if os.path.exists(js_path):
        return FileResponse(js_path, media_type="application/javascript")
    return {"error": "Not found"}

@app.get("/")
def root():
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {
        "institution": "EMINES / UM6P - University Mohammed VI Polytechnic",
        "app": "Gestion des Formations et des Présences",
        "version": "1.0.0",
        "status": "online",
        "docs": "/docs"
    }

@app.get("/app")
def app_view():
    index_path = os.path.join(frontend_dir, "index.html")
    return FileResponse(index_path)

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"
        
    return {
        "status": "healthy",
        "database": db_status,
        "engine": "PostgreSQL 16",
        "ai_vision_agent": "ready"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
