"""
FastAPI Application Entry Point for AI Smart Chem Lab.
AI-Powered Digital Twin for Smart Chemistry Laboratory.
Mounts REST API routers under /api, serves static frontend assets,
runs background digital twin simulation loop, and handles startup/shutdown lifecycle.
"""

import asyncio
from contextlib import asynccontextmanager
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.database.connection import init_db, SessionLocal
from backend.services.ai_engine import ai_engine
from backend.services.digital_twin import digital_twin

# Import API Routers
from backend.api.auth import router as auth_router
from backend.api.laboratory import router as laboratory_router
from backend.api.experiments import router as experiments_router
from backend.api.equipment import router as equipment_router
from backend.api.predictions import router as predictions_router
from backend.api.alerts import router as alerts_router
from backend.api.reports import router as reports_router
from backend.api.simulator_api import router as simulator_router

logger = logging.getLogger("smartchem.main")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

simulation_task = None


async def background_simulation_loop():
    """Background task to advance the digital twin simulation periodically."""
    logger.info(f"Digital Twin simulation loop started (Interval: {settings.SIMULATION_INTERVAL_SECONDS}s).")
    while True:
        try:
            await asyncio.sleep(settings.SIMULATION_INTERVAL_SECONDS)
            db = SessionLocal()
            try:
                digital_twin.tick_simulation(db)
            finally:
                db.close()
        except asyncio.CancelledError:
            logger.info("Simulation loop cancelled.")
            break
        except Exception as e:
            logger.error(f"Error in digital twin simulation loop: {e}")
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting AI Smart Chem Lab backend services...")
    init_db()
    ai_engine.load_models()

    # Seed baseline equipment and demo user if empty
    from scripts.generate_demo_data import seed_initial_database
    db = SessionLocal()
    try:
        seed_initial_database(db)
    finally:
        db.close()

    global simulation_task
    simulation_task = asyncio.create_task(background_simulation_loop())

    yield

    # Shutdown
    if simulation_task:
        simulation_task.cancel()
        try:
            await simulation_task
        except asyncio.CancelledError:
            pass
    logger.info("AI Smart Chem Lab services stopped.")


app = FastAPI(
    title="AI-Powered Digital Twin for Smart Chemistry Laboratory",
    description="Unified API for laboratory telemetry, AI reaction outcome forecasting, multivariate anomaly detection, predictive maintenance, and gas monitoring.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers with consistent /api prefix
app.include_router(auth_router, prefix="/api")
app.include_router(laboratory_router, prefix="/api")
app.include_router(experiments_router, prefix="/api")
app.include_router(equipment_router, prefix="/api")
app.include_router(predictions_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(simulator_router, prefix="/api")


# Serve Frontend Web App
if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")

    @app.get("/")
    def serve_frontend():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/health")
    def health_check():
        return {
            "status": "healthy",
            "environment": settings.ENVIRONMENT,
            "ai_models_loaded": ai_engine.is_loaded
        }
else:
    @app.get("/")
    def read_root():
        return {
            "message": "AI-Powered Digital Twin for Smart Chemistry Laboratory API",
            "docs": "/docs"
        }
