import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.dependencies import WorkspaceContainer
from backend.api.error_handlers import register_exception_handlers
from backend.api.routes import audio, chat, exports, health, sources
from backend.core.config import Settings, get_settings


def create_app(
    settings: Optional[Settings] = None,
    container: Optional[WorkspaceContainer] = None,
) -> FastAPI:
    """Create and configure the FastAPI application with lifespan DI and routers."""
    cfg = settings or (container.settings if container is not None else get_settings())

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        active_container = container or WorkspaceContainer.from_settings(cfg)
        app_instance.state.container = active_container
        try:
            yield
        finally:
            active_container.close()

    app_instance = FastAPI(
        title="Autonomous Study & Research Workspace API",
        description=(
            "Multimodal AI Agent Backend powered by LangGraph, Groq, "
            "ChromaDB Parent-Child RAG, EasyOCR, and Whisper."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app_instance.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )

    @app_instance.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response

    register_exception_handlers(app_instance)

    app_instance.include_router(health.router)
    app_instance.include_router(sources.router)
    app_instance.include_router(audio.router)
    app_instance.include_router(chat.router)
    app_instance.include_router(exports.router)

    frontend_dist = cfg.BASE_DIR / "frontend" / "dist"
    index_html = frontend_dist / "index.html"
    if index_html.is_file():
        assets_dir = frontend_dist / "assets"
        if assets_dir.is_dir():
            app_instance.mount(
                "/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets"
            )

        @app_instance.get("/", include_in_schema=False)
        async def serve_spa_root():
            return FileResponse(str(index_html))

    return app_instance


app = create_app()
