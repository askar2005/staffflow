import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.middleware.request_context import RequestContextMiddleware
from app.services.websocket_manager import ws_manager
from app.workers.tasks import run_scheduler_tick

logger = logging.getLogger("staffflow.main")
settings = get_settings()


async def _embedded_scheduler_loop(stop_event: asyncio.Event) -> None:
    interval = max(5, settings.SCHEDULER_POLL_INTERVAL_SECONDS)
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(run_scheduler_tick)
        except Exception as exc:
            logger.warning("Embedded scheduler tick error: %s", exc)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ws_manager.set_event_loop(asyncio.get_running_loop())
    stop_event = asyncio.Event()
    scheduler_task: asyncio.Task | None = None
    if settings.ENABLE_EMBEDDED_SCHEDULER and settings.ENVIRONMENT != "test":
        scheduler_task = asyncio.create_task(_embedded_scheduler_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        if scheduler_task is not None:
            scheduler_task.cancel()
            try:
                await scheduler_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://staffflow(?:-[a-z0-9-]+)?\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.APP_NAME}
