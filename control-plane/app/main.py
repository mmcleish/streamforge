from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.config import settings
from app.api import sources, streams, profiles, nodes

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info("Starting StreamForge Control Plane")
    logger.info(f"Database URL: {settings.DATABASE_URL}")
    logger.info(f"SRT Base Port: {settings.SRT_BASE_PORT}")
    
    # Startup tasks could go here (e.g., check database connection)
    
    yield
    
    # Shutdown tasks
    logger.info("Shutting down StreamForge Control Plane")


app = FastAPI(
    title="StreamForge Control Plane",
    description="API for managing ABR test streams with multi-encoder support",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for web dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your dashboard URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(sources.router, prefix="/api/sources", tags=["sources"])
app.include_router(streams.router, prefix="/api/streams", tags=["streams"])
app.include_router(profiles.router, prefix="/api/profiles", tags=["encoding-profiles"])
app.include_router(nodes.router, prefix="/api/nodes", tags=["encoder-nodes"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "StreamForge Control Plane",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=True
    )
