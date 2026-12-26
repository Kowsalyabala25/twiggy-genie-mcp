"""FastAPI application entrypoint for Twiggy Genie API and remote MCP server."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.chat import router as chat_router
from app.api.orders import router as orders_router
from app.api.restaurants import router as restaurants_router
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.mcp.server import create_mcp_asgi_app, mcp_server
from app.seed import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

def create_app() -> FastAPI:
    """Create and configure a FastAPI application instance with mounted MCP server."""
    mcp_asgi_app = create_mcp_asgi_app()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        """Create tables, seed competition dataset idempotently, and run MCP session manager."""
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            stats = seed_database(db)
            logger.info("Startup dataset check: %s", stats)
        except FileNotFoundError as exc:
            logger.warning(
                "Startup dataset seeding skipped (%s). Ensure external PostgreSQL is pre-seeded before serving requests.",
                exc,
            )
        finally:
            db.close()

        async with mcp_server.session_manager.run():
            yield

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["mcp-session-id"],
    )

    application.include_router(auth_router)
    application.include_router(restaurants_router)
    application.include_router(cart_router)
    application.include_router(orders_router)
    application.include_router(chat_router)

    @application.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        """Liveness probe for Render and local verification."""
        return {"status": "ok", "service": settings.app_name, "version": settings.app_version}

    # Mount the Streamable HTTP MCP server at root so /mcp handles GET/POST/DELETE without 307 redirects
    application.mount("/", mcp_asgi_app)
    return application


app = create_app()
