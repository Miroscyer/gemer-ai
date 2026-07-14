from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.core.config import get_settings
from src.core.database import init_db, close_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    await init_db()
    # Seed built-in personas
    try:
        from src.engines.content.persona_mgr import get_persona_manager
        pm = get_persona_manager()
        await pm.init_builtin_personas()
    except Exception as e:
        import logging
        logging.warning(f"Failed to seed personas: {e}")
    yield
    await close_db()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
    }


# Register API routers
from src.api import accounts, posts, automation

app.include_router(accounts.router, prefix="/api", tags=["Accounts & Personas"])
app.include_router(posts.router, prefix="/api", tags=["Posts"])
app.include_router(automation.router, prefix="/api", tags=["Automation"])
